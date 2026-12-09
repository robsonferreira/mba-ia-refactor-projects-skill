import logging
import os
import smtplib
import ssl
from email.message import EmailMessage

from database import db
from utils.helpers import utc_now

logger = logging.getLogger(__name__)


class Notification(db.Model):
    __tablename__ = "notifications"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False)
    task_id = db.Column(db.Integer, nullable=False)
    type = db.Column(db.String, nullable=False)
    timestamp = db.Column(db.DateTime, default=utc_now)


class NotificationService:
    def send_email(self, to, subject, body):
        message = EmailMessage()
        sender = os.getenv("SMTP_USER")
        host = os.getenv("SMTP_HOST")
        if not sender or not host:
            return False
        message["From"], message["To"], message["Subject"] = sender, to, subject
        message.set_content(body)
        try:
            with smtplib.SMTP(
                host, int(os.getenv("SMTP_PORT", "587")), timeout=10
            ) as server:
                server.starttls(context=ssl.create_default_context())
                server.login(sender, os.environ["SMTP_PASSWORD"])
                server.send_message(message)
        except (OSError, KeyError, ValueError, smtplib.SMTPException):
            logger.warning("Falha na entrega por SMTP")
            return False
        return True

    def notify_task_assigned(self, user, task):
        sent = self.send_email(
            user.email,
            f"Nova task atribuída: {task.title}",
            f"Olá {user.name}, a tarefa {task.title} foi atribuída a você.",
        )
        if sent:
            db.session.add(
                Notification(type="task_assigned", user_id=user.id, task_id=task.id)
            )
            db.session.commit()
        return sent

    def notify_task_overdue(self, user, task):
        return self.send_email(
            user.email,
            f"Task atrasada: {task.title}",
            f"A tarefa {task.title} venceu em {task.due_date}.",
        )

    def get_notifications(self, user_id):
        rows = db.session.scalars(
            db.select(Notification).filter_by(user_id=user_id).order_by(Notification.id)
        )
        return [
            {
                "type": n.type,
                "user_id": n.user_id,
                "task_id": n.task_id,
                "timestamp": n.timestamp,
            }
            for n in rows
        ]
