"""HTTP pelo app.py real, sempre com um SQLite temporário."""

import json
import os
import secrets
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app import create_app
from database import db, initialize
from models.user import User

ROOT = Path(__file__).resolve().parents[1]


class HttpFlow(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.database = Path(temp.name) / "tasks.db"
        uri = "sqlite:///" + str(self.database)
        self.password = secrets.token_urlsafe()
        app = create_app({"SQLALCHEMY_DATABASE_URI": uri})
        with app.app_context():
            initialize()
            admin = User(email="admin@example.test", name="Admin", role="admin")
            admin.set_password(self.password)
            db.session.add(admin)
            db.session.commit()
            db.session.remove()
            db.engine.dispose()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        self.base = f"http://127.0.0.1:{port}"
        proc = subprocess.Popen(
            [sys.executable, "app.py"],
            cwd=ROOT,
            env={
                **os.environ,
                "HOST": "127.0.0.1",
                "PORT": str(port),
                "DATABASE_URL": uri,
                "SECRET_KEY": secrets.token_hex(),
            },
        )
        self.addCleanup(proc.wait, 5)
        self.addCleanup(proc.terminate)
        for _ in range(150):
            try:
                with urlopen(self.base + "/health", timeout=1):
                    break
            except URLError:
                if proc.poll() is not None:
                    self.fail("Falha no boot")
                time.sleep(0.04)
        else:
            self.fail("Tempo de boot excedido")

    def call(self, method, path, expected, data=None, token=None):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = "Bearer " + token
        payload = None if data is None else json.dumps(data).encode()
        req = Request(self.base + path, data=payload, method=method, headers=headers)
        try:
            response = urlopen(req, timeout=5)
        except HTTPError as exc:
            response = exc
        with response:
            result = json.load(response)
            self.assertEqual(
                response.status,
                expected,
                (method, path, result.get("error") if isinstance(result, dict) else ""),
            )
        print(method, path, expected)
        return result

    def test_business_flow(self):
        self.assertEqual(self.call("GET", "/", 200)["message"], "Task Manager API")
        self.assertEqual(self.call("GET", "/health", 200)["status"], "ok")
        self.call("GET", "/tasks", 401)
        user = {
            "name": "Teste",
            "email": "user@example.test",
            "password": self.password,
        }
        created = self.call("POST", "/users", 201, user)
        uid = created["id"]
        self.assertNotIn("password", created)
        self.call("POST", "/users", 409, user)
        self.call("POST", "/users", 403, dict(user, role="admin"))
        login = self.call("POST", "/login", 200, user)
        self.assertNotIn("password", login["user"])
        customer = login["token"]
        admin = self.call(
            "POST", "/login", 200, dict(user, email="admin@example.test")
        )["token"]
        self.call("GET", "/reports/summary", 403, token=customer)
        self.call("GET", "/users/1", 403, token=customer)
        self.call("PUT", f"/users/{uid}", 403, {"role": "admin"}, customer)
        self.call("PUT", f"/users/{uid}", 200, {"name": "Atualizado"}, customer)
        self.assertEqual(
            self.call("GET", f"/users/{uid}", 200, token=customer)["name"], "Atualizado"
        )
        self.assertTrue(
            any(u["id"] == uid for u in self.call("GET", "/users", 200, token=admin))
        )
        cid = self.call("POST", "/categories", 201, {"name": "Teste"}, admin)["id"]
        self.call("PUT", f"/categories/{cid}", 200, {"color": "#aabbcc"}, admin)
        self.assertEqual(
            self.call("GET", "/categories", 200, token=customer)[0]["color"], "#aabbcc"
        )
        task = {"title": "Tarefa de teste", "category_id": cid, "tags": ["a,b", "c"]}
        tid = self.call("POST", "/tasks", 201, task, customer)["id"]
        self.call("POST", "/tasks", 403, dict(task, user_id=1), customer)
        self.call("PUT", f"/tasks/{tid}", 200, {"status": "done"}, customer)
        detail = self.call("GET", f"/tasks/{tid}", 200, token=customer)
        self.assertEqual(detail["tags"], task["tags"])
        self.assertEqual(detail["status"], "done")
        for path in ["/tasks", "/tasks/search?q=teste", f"/users/{uid}/tasks"]:
            self.assertEqual(self.call("GET", path, 200, token=customer)[0]["id"], tid)
        self.call("GET", "/tasks/search?priority=x", 400, token=customer)
        self.assertEqual(
            self.call("GET", "/tasks/stats", 200, token=customer)["done"], 1
        )
        self.assertEqual(
            self.call("GET", f"/reports/user/{uid}", 200, token=customer)["statistics"][
                "done"
            ],
            1,
        )

        def count_recent():
            report = self.call("GET", "/reports/summary", 200, token=admin)
            return report["recent_activity"]["tasks_completed_last_7_days"]

        self.assertEqual(count_recent(), 1)
        with sqlite3.connect(self.database) as connection:
            connection.execute(
                "UPDATE tasks SET completed_at=datetime('now','-9 days') WHERE id=?",
                (tid,),
            )
        self.call("PUT", f"/tasks/{tid}", 200, {"title": "Título corrigido"}, customer)
        self.assertEqual(count_recent(), 0)
        self.call("DELETE", f"/tasks/{tid}", 200, token=customer)
        self.call("GET", f"/tasks/{tid}", 404, token=customer)
        self.call("DELETE", f"/categories/{cid}", 200, token=admin)
        self.call("DELETE", f"/users/{uid}", 200, token=admin)
        self.call("GET", f"/users/{uid}", 404, token=admin)

    def test_permissions_limits_and_relationships(self):
        account = {"name": "Pessoa", "email": "pessoa@local", "password": self.password}
        self.call("POST", "/users", 400, dict(account, role=[]))
        uid = self.call("POST", "/users", 201, account)["id"]
        member = self.call("POST", "/login", 200, account)["token"]
        admin = self.call(
            "POST", "/login", 200, dict(account, email="admin@example.test")
        )["token"]
        stamp = self.call("GET", "/health", 200)["timestamp"]
        self.assertIsNone(datetime.fromisoformat(stamp).tzinfo)
        cid = self.call("POST", "/categories", 201, {"name": "Categoria"}, admin)["id"]
        self.call("DELETE", f"/categories/{cid}", 403, token=member)
        task = {"title": "abc", "category_id": cid, "due_date": "2000-01-01"}
        for title in ("ab", "a" * 201):
            self.call("POST", "/tasks", 400, dict(task, title=title), member)
        tid = self.call("POST", "/tasks", 201, task, member)["id"]
        path = f"/tasks/{tid}"
        self.assertTrue(self.call("GET", path, 200, token=member)["overdue"])
        for change in ({"title": "ab"}, {"title": "a" * 201}, {"priority": True}):
            self.call("PUT", path, 400, change, member)
        self.call("PUT", path, 404, {"title": "Outro", "category_id": cid + 1}, member)
        self.assertEqual(self.call("GET", path, 200, token=member)["title"], "abc")
        self.call("PUT", path, 200, {"title": "a" * 200, "status": "cancelled"}, member)
        self.assertFalse(self.call("GET", path, 200, token=member)["overdue"])

        other = self.call("POST", "/tasks", 201, {"title": "Outra tarefa"}, admin)["id"]
        self.call("GET", f"/tasks/{other}", 403, token=member)
        self.assertEqual(
            [row["id"] for row in self.call("GET", "/tasks", 200, token=member)], [tid]
        )
        self.call("DELETE", f"/categories/{cid}", 200, token=admin)
        self.assertIsNone(self.call("GET", path, 200, token=member)["category_id"])
        self.assertEqual(self.call("GET", "/categories", 200, token=admin), [])
        updated = self.call(
            "PUT", f"/users/{uid}", 200, {"password": secrets.token_urlsafe()}, member
        )
        self.assertNotIn("password", updated)
        self.call("GET", path, 401, token=member)
        self.call("DELETE", f"/users/{uid}", 200, token=admin)
        self.call("GET", path, 404, token=admin)
        self.assertEqual(
            self.call("GET", f"/tasks/{other}", 200, token=admin)["id"], other
        )
