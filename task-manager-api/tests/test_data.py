import hashlib
import secrets
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from sqlalchemy import event

from app import create_app
from controllers.common import issue_token
from database import DEMO_VERIFIERS, db, initialize
from models.category import Category
from models.reports import summary
from models.task import Task
from models.user import User
from seed import seed_data
from services.notification_service import NotificationService


class DataContracts(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "test.db"
        self.app = create_app(
            {"SQLALCHEMY_DATABASE_URI": "sqlite:///" + str(self.path)}
        )
        context = self.app.app_context()
        context.push()
        self.addCleanup(context.pop)
        initialize()
        self.addCleanup(db.engine.dispose)
        self.addCleanup(db.session.remove)

    def test_legacy_schema_dates_tags_and_password(self):
        password = secrets.token_urlsafe()
        user = User(
            name="Legado",
            email="legacy@example.test",
            password=hashlib.md5(password.encode(), usedforsecurity=False).hexdigest(),
        )
        task = Task(title="Antiga", status="done", tags="antiga,legado", user=user)
        db.session.add_all([user, task])
        db.session.commit()
        tid = task.id
        db.session.remove()
        with db.engine.begin() as conn:
            for column in ("completed_at", "tags_json"):
                conn.exec_driver_sql(f"ALTER TABLE tasks DROP COLUMN {column}")
        initialize()
        initialize()
        task = db.session.get(Task, tid)
        self.assertEqual(task.to_dict()["tags"], ["antiga", "legado"])
        self.assertIsNone(task.completed_at)
        report = summary()
        self.assertEqual(report["tasks_by_status"]["done"], 1)
        self.assertEqual(report["recent_activity"]["tasks_completed_last_7_days"], 0)
        with self.app.test_client() as client:
            data = client.post(
                "/login", json={"email": "legacy@example.test", "password": password}
            )
            self.assertEqual(data.status_code, 200)
        db.session.expire_all()
        self.assertTrue(db.session.get(Task, tid).user.password.startswith("scrypt:"))

    def test_concurrent_signup(self):
        password = secrets.token_urlsafe()

        def signup(_):
            with self.app.test_client() as client:
                return client.post(
                    "/users",
                    json={
                        "email": "race@example.test",
                        "name": "Teste",
                        "password": password,
                    },
                ).status_code

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(signup, range(2))), [201, 409])
        self.assertEqual(db.session.scalar(db.select(db.func.count(User.id))), 1)

    def test_expiration(self):
        user = User(name="Pessoa", email="expiry@example.test")
        user.set_password(secrets.token_urlsafe())
        db.session.add(user)
        db.session.commit()
        with patch("itsdangerous.timed.time.time", return_value=1_000_000):
            token = issue_token(user)
        headers = {"Authorization": "Bearer " + token}
        expiry = 1_000_000 + self.app.config["TOKEN_MAX_AGE"]
        with self.app.test_client() as client:
            with patch("itsdangerous.timed.time.time", return_value=expiry):
                self.assertEqual(client.get("/tasks", headers=headers).status_code, 200)
            with patch("itsdangerous.timed.time.time", return_value=expiry + 1):
                self.assertEqual(client.get("/tasks", headers=headers).status_code, 401)

    def test_demo_migration_preserves_account_and_tasks(self):
        email, old = next(iter(DEMO_VERIFIERS.items()))
        user = User(name="Demo", email=email, password=old, role="admin")
        task = Task(title="Histórico", user=user)
        db.session.add(task)
        db.session.commit()
        uid, tid = user.id, task.id
        db.session.remove()
        initialize()
        replacement = db.session.get(User, uid).password
        self.assertTrue(replacement.startswith("scrypt:"))
        db.session.remove()
        initialize()
        self.assertTrue(db.session.get(User, uid).password == replacement)
        self.assertEqual(db.session.get(Task, tid).user_id, uid)

    def test_fixed_query_count(self):
        statements = []

        def count(_conn, _cursor, statement, _params, _ctx, _many):
            if statement.lstrip().upper().startswith("SELECT"):
                statements.append(statement)

        event.listen(db.engine, "before_cursor_execute", count)
        self.addCleanup(event.remove, db.engine, "before_cursor_execute", count)
        summary()
        before = len(statements)
        for index in range(8):
            db.session.add(
                User(name="Usuário", password="unused", email=f"{index}@example.test")
            )
        db.session.commit()
        statements.clear()
        result = summary()
        self.assertEqual(len(result["user_productivity"]), 8)
        self.assertEqual(len(statements), before)

    def test_seed_rollback_and_preservation(self):
        with db.engine.begin() as conn:
            conn.exec_driver_sql(
                "CREATE TRIGGER unavailable BEFORE INSERT ON tasks BEGIN SELECT RAISE(ABORT,'unavailable'); END"
            )
        from sqlalchemy.exc import IntegrityError

        with self.assertRaises(IntegrityError):
            seed_data(self.path)
        for model in [User, Category, Task]:
            self.assertEqual(db.session.scalar(db.select(db.func.count(model.id))), 0)
        db.session.remove()
        with db.engine.begin() as conn:
            conn.exec_driver_sql("DROP TRIGGER unavailable")
        seed_data(self.path)
        with self.assertRaises(ValueError):
            seed_data(self.path)
        self.assertEqual(db.session.scalar(db.select(db.func.count(Task.id))), 10)

    def test_notification_records_only_confirmed_delivery(self):
        service = NotificationService()
        user = SimpleNamespace(id=1, name="Pessoa", email="p@example.test")
        task = SimpleNamespace(id=2, title="Entrega")
        with (
            patch.dict(
                "os.environ",
                SMTP_HOST="example.test",
                SMTP_USER="n@example.test",
                SMTP_PASSWORD="fixture",
            ),
            patch("smtplib.SMTP") as smtp,
        ):
            server = smtp.return_value.__enter__.return_value
            server.send_message.side_effect = OSError("offline")
            self.assertFalse(service.notify_task_assigned(user, task))
            self.assertEqual(service.get_notifications(user.id), [])
            server.send_message.side_effect = None
            self.assertTrue(service.notify_task_assigned(user, task))
            self.assertEqual(len(NotificationService().get_notifications(user.id)), 1)
            self.assertEqual(smtp.return_value.__exit__.call_count, 2)
