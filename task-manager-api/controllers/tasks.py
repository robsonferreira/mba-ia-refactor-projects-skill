from datetime import date, datetime, time

from flask import abort, g, request

from controllers.common import allow_owner, body, management, required, text
from database import db
from models.category import Category
from models.reports import status_counts
from models.task import (
    MAX_PRIORITY,
    MAX_TITLE,
    MIN_PRIORITY,
    MIN_TITLE,
    STATUSES,
    Task,
    find_tasks,
)
from models.user import User


def scope():
    return None if management() else g.user.id


def get_tasks():
    return [
        dict(
            t.to_dict(),
            user_name=t.user.name if t.user else None,
            category_name=t.category.name if t.category else None,
            overdue=t.is_overdue(),
        )
        for t in find_tasks(scope(), with_names=True)
    ]


def visible_task(task_id):
    task = required(Task, task_id)
    allow_owner(task.user_id)
    return task


def get_task(task_id):
    task = visible_task(task_id)
    return dict(task.to_dict(), overdue=task.is_overdue())


def apply_fields(task, data, creating=False):
    if creating or "title" in data:
        task.title = text(data.get("title"), "title", MAX_TITLE, MIN_TITLE)
    if "description" in data:
        if not isinstance(data["description"], str):
            abort(400, "Descrição inválida")
        task.description = data["description"]
    if "priority" in data:
        value = data["priority"]
        if type(value) is not int or not MIN_PRIORITY <= value <= MAX_PRIORITY:
            abort(400, "Prioridade inválida")
        task.priority = value
    if "status" in data:
        if data["status"] not in STATUSES:
            abort(400, "Status inválido")
        task.set_status(data["status"])
    for field, model in [("user_id", User), ("category_id", Category)]:
        if field not in data:
            continue
        value = data[field]
        if value is not None and (type(value) is not int or not 0 < value < 2**63):
            abort(400, f"{field} inválido")
        if field == "user_id":
            allow_owner(value)
        if value is not None:
            required(model, value)
        setattr(task, field, value)
    if "tags" in data:
        tags = data["tags"]
        if isinstance(tags, str):
            tags = tags.split(",") if tags else []
        if not isinstance(tags, list) or any(not isinstance(tag, str) for tag in tags):
            abort(400, "Tags inválidas")
        task.tags_json = tags
    if "due_date" in data:
        value = data["due_date"]
        if value is None or value == "":
            task.due_date = None
        else:
            try:
                parsed = date.fromisoformat(value)
                if parsed.isoformat() != value:
                    raise ValueError
                task.due_date = datetime.combine(parsed, time.min)
            except (TypeError, ValueError):
                abort(400, "Data inválida, use YYYY-MM-DD")


def create_task():
    task = Task(description="", user_id=scope())
    apply_fields(task, body(), creating=True)
    db.session.add(task)
    db.session.commit()
    return task.to_dict(), 201


def update_task(task_id):
    task = visible_task(task_id)
    apply_fields(task, body())
    db.session.commit()
    return task.to_dict()


def delete_task(task_id):
    db.session.delete(visible_task(task_id))
    db.session.commit()
    return {"message": "Task deletada com sucesso"}


def search_tasks():
    filters = {
        "term": request.args.get("q") or None,
        "status": request.args.get("status") or None,
    }
    if filters["status"] is not None and filters["status"] not in STATUSES:
        abort(400, "Status inválido")
    for key in ("priority", "user_id"):
        raw = request.args.get(key)
        if raw:
            maximum = MAX_PRIORITY if key == "priority" else 2**63 - 1
            if (
                len(raw) > 19
                or not raw.isascii()
                or not raw.isdecimal()
                or not 0 < int(raw) <= maximum
            ):
                abort(400, f"{key} inválido")
            filters[key] = int(raw)
    return [task.to_dict() for task in find_tasks(scope(), **filters)]


def task_stats():
    return status_counts(scope())
