import sqlite3
from secrets import token_urlsafe

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event, inspect, text
from sqlalchemy.engine import Engine
from werkzeug.security import generate_password_hash

db = SQLAlchemy()

# Match only the publicly distributed legacy demo credentials.
DEMO_VERIFIERS = {
    "joao@email.com": "81dc9bdb52d04dc20036dbd8313ed055",
    "maria@email.com": "e2fc714c4727ee9395f324cd2e7f331f",
    "pedro@email.com": "1a1dc91c907325c69271ddf0c944bc72",
}


@event.listens_for(Engine, "connect")
def foreign_keys(connection, _record):
    if isinstance(connection, sqlite3.Connection):
        connection.execute("PRAGMA foreign_keys=ON")


def initialize():
    """Upgrade the original SQLite schema, including older completed tasks."""
    with db.engine.connect() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        try:
            db.metadata.create_all(connection)
            columns = {c["name"] for c in inspect(connection).get_columns("tasks")}
            if "completed_at" not in columns:
                connection.exec_driver_sql(
                    "ALTER TABLE tasks ADD COLUMN completed_at DATETIME"
                )
            if "tags_json" not in columns:
                connection.exec_driver_sql(
                    "ALTER TABLE tasks ADD COLUMN tags_json JSON"
                )
            for email, verifier in DEMO_VERIFIERS.items():
                params = {"email": email, "verifier": verifier}
                if connection.scalar(
                    text(
                        "SELECT id FROM users WHERE email=:email AND password=:verifier"
                    ),
                    params,
                ):
                    connection.execute(
                        text(
                            "UPDATE users SET password=:replacement WHERE email=:email AND password=:verifier"
                        ),
                        dict(
                            params,
                            replacement=generate_password_hash(token_urlsafe(32)),
                        ),
                    )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
