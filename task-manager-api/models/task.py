from sqlalchemy.orm import joinedload

from database import db
from utils.helpers import utc_now

STATUSES = ("pending", "in_progress", "done", "cancelled")
TERMINAL = ("done", "cancelled")
MIN_TITLE, MAX_TITLE = 3, 200
MIN_PRIORITY, MAX_PRIORITY = 1, 5


class Task(db.Model):
    __tablename__ = "tasks"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(MAX_TITLE), nullable=False)
    description = db.Column(db.Text)
    status = db.Column(db.String(50), default="pending")
    priority = db.Column(db.Integer, default=3)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"))
    created_at = db.Column(db.DateTime, default=utc_now)
    updated_at = db.Column(db.DateTime, default=utc_now, onupdate=utc_now)
    completed_at = db.Column(db.DateTime)
    due_date = db.Column(db.DateTime)
    tags = db.Column(db.String(500))
    tags_json = db.Column(db.JSON)
    user = db.relationship("User", backref="tasks")
    category = db.relationship("Category", backref="tasks")

    def set_status(self, value):
        if value != self.status:
            self.completed_at = utc_now() if value == "done" else None
            self.status = value

    def is_overdue(self):
        return bool(
            self.due_date and self.due_date < utc_now() and self.status not in TERMINAL
        )

    def to_dict(self):
        tags = self.tags_json
        if tags is None:
            tags = self.tags.split(",") if self.tags else []
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "status": self.status,
            "priority": self.priority,
            "user_id": self.user_id,
            "category_id": self.category_id,
            "created_at": str(self.created_at),
            "updated_at": str(self.updated_at),
            "due_date": str(self.due_date) if self.due_date else None,
            "tags": tags,
        }


def find_tasks(
    owner=None, *, term=None, status=None, priority=None, user_id=None, with_names=False
):
    query = db.select(Task).order_by(Task.id)
    if owner is not None:
        query = query.where(Task.user_id == owner)
    if term:
        query = query.where(
            db.or_(Task.title.contains(term), Task.description.contains(term))
        )
    if status is not None:
        query = query.where(Task.status == status)
    if priority is not None:
        query = query.where(Task.priority == priority)
    if user_id is not None:
        query = query.where(Task.user_id == user_id)
    if with_names:
        query = query.options(joinedload(Task.user), joinedload(Task.category))
    return db.session.scalars(query)
