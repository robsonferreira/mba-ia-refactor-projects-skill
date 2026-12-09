from datetime import timedelta

from database import db
from models.category import Category
from models.task import STATUSES, TERMINAL, Task
from models.user import User
from utils.helpers import percentage, utc_now


def overdue():
    return db.and_(Task.due_date < utc_now(), Task.status.not_in(TERMINAL))


def status_counts(owner=None):
    query = db.select(Task.status, db.func.count()).group_by(Task.status)
    late = db.select(db.func.count(Task.id)).where(overdue())
    if owner is not None:
        query = query.where(Task.user_id == owner)
        late = late.where(Task.user_id == owner)
    states = dict.fromkeys(STATUSES, 0)
    states.update(dict(db.session.execute(query).all()))
    total = sum(states.values())
    return dict(
        states,
        total=total,
        overdue=db.session.scalar(late),
        completion_rate=percentage(states["done"], total),
    )


def users_with_counts():
    return db.session.execute(
        db.select(User, db.func.count(Task.id))
        .outerjoin(Task)
        .group_by(User.id)
        .order_by(User.id)
    )


def categories_with_counts(owner):
    relation = Task.category_id == Category.id
    if owner is not None:
        relation = db.and_(relation, Task.user_id == owner)
    return db.session.execute(
        db.select(Category, db.func.count(Task.id))
        .outerjoin(Task, relation)
        .group_by(Category.id)
        .order_by(Category.id)
    )


def summary():
    now = utc_now()
    cutoff = now - timedelta(days=7)
    stats = status_counts()
    priority = dict(
        db.session.execute(
            db.select(Task.priority, db.func.count()).group_by(Task.priority)
        ).all()
    )
    names = ("critical", "high", "medium", "low", "minimal")
    late = [
        {
            "id": t.id,
            "title": t.title,
            "due_date": str(t.due_date),
            "days_overdue": (now - t.due_date).days,
        }
        for t in db.session.scalars(db.select(Task).where(overdue()).order_by(Task.id))
    ]
    completed = db.func.sum(db.case((Task.status == "done", 1), else_=0))
    productivity = [
        {
            "user_id": uid,
            "user_name": name,
            "total_tasks": total,
            "completed_tasks": done,
            "completion_rate": percentage(done, total),
        }
        for uid, name, total, done in db.session.execute(
            db.select(User.id, User.name, db.func.count(Task.id), completed)
            .outerjoin(Task)
            .group_by(User.id)
            .order_by(User.id)
        )
    ]
    recent = db.select(db.func.count(Task.id))
    return {
        "generated_at": str(now),
        "overview": {
            "total_tasks": stats["total"],
            "total_users": len(productivity),
            "total_categories": db.session.scalar(
                db.select(db.func.count(Category.id))
            ),
        },
        "tasks_by_status": {key: stats[key] for key in STATUSES},
        "tasks_by_priority": {
            name: priority.get(i, 0) for i, name in enumerate(names, 1)
        },
        "overdue": {"count": len(late), "tasks": late},
        "recent_activity": {
            "tasks_created_last_7_days": db.session.scalar(
                recent.where(Task.created_at >= cutoff)
            ),
            "tasks_completed_last_7_days": db.session.scalar(
                recent.where(Task.status == "done", Task.completed_at >= cutoff)
            ),
        },
        "user_productivity": productivity,
    }


def user_statistics(user_id):
    stats = status_counts(user_id)
    stats["total_tasks"] = stats.pop("total")
    stats["high_priority"] = db.session.scalar(
        db.select(db.func.count(Task.id)).where(
            Task.user_id == user_id, Task.priority <= 2
        )
    )
    return stats
