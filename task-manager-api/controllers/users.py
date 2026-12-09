import re

from flask import abort, g

from controllers.common import (
    allow_owner,
    body,
    issue_token,
    require_admin,
    required,
    text,
)
from database import db
from models.reports import users_with_counts
from models.task import Task
from models.user import User


def get_users():
    require_admin()
    return [
        dict(user.to_dict(), task_count=count) for user, count in users_with_counts()
    ]


def get_user(user_id):
    allow_owner(user_id)
    user = required(User, user_id)
    return dict(user.to_dict(), tasks=[t.to_dict() for t in user.tasks])


def apply_fields(user, data, creating=False):
    for field, limit in [("name", 100), ("email", 150)]:
        if creating or field in data:
            value = text(data.get(field), field, limit)
            if field == "email" and not re.fullmatch(
                r"[a-zA-Z0-9+_.-]+@[a-zA-Z0-9.-]+", value
            ):
                abort(400, "Email inválido")
            setattr(user, field, value)
    if creating or "password" in data:
        password = data.get("password")
        if not isinstance(password, str) or not 4 <= len(password) <= 1024:
            abort(400, "Senha inválida")
        user.set_password(password)


def create_user():
    data = body()
    role = data.get("role", "user")
    if role not in ("user", "manager", "admin"):
        abort(400, "Papel inválido")
    if role != "user" or "active" in data:
        abort(403, "Cadastro público limitado a usuários comuns")
    user = User(role="user")
    apply_fields(user, data, creating=True)
    db.session.add(user)
    db.session.commit()
    return user.to_dict(), 201


def update_user(user_id):
    if user_id != g.user.id:
        require_admin()
    user = required(User, user_id)
    data = body()
    if "role" in data or "active" in data:
        require_admin()
    if "role" in data:
        if data["role"] not in ("user", "manager", "admin"):
            abort(400, "Papel inválido")
        user.role = data["role"]
    if "active" in data:
        if type(data["active"]) is not bool:
            abort(400, "active inválido")
        user.active = data["active"]
    apply_fields(user, data)
    db.session.commit()
    return user.to_dict()


def delete_user(user_id):
    require_admin()
    user = required(User, user_id)
    db.session.execute(db.delete(Task).where(Task.user_id == user_id))
    db.session.delete(user)
    db.session.commit()
    return {"message": "Usuário deletado com sucesso"}


def get_user_tasks(user_id):
    allow_owner(user_id)
    user = required(User, user_id)
    fields = {
        "id",
        "title",
        "description",
        "status",
        "priority",
        "created_at",
        "due_date",
    }
    return [
        dict(
            {k: v for k, v in task.to_dict().items() if k in fields},
            overdue=task.is_overdue(),
        )
        for task in user.tasks
    ]


def login():
    data = body()
    email = text(data.get("email"), "email", 150)
    password = data.get("password")
    if not isinstance(password, str) or not 1 <= len(password) <= 1024:
        abort(400, "Senha obrigatória")
    user = db.session.scalar(db.select(User).filter_by(email=email))
    if not user or not user.check_password(password):
        abort(401, "Credenciais inválidas")
    if not user.active:
        abort(403, "Usuário inativo")
    db.session.commit()
    return {
        "message": "Login realizado com sucesso",
        "user": user.to_dict(),
        "token": issue_token(user),
    }
