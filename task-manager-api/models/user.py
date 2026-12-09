import hashlib
import hmac
import re

from werkzeug.security import check_password_hash, generate_password_hash

from database import db
from utils.helpers import utc_now


class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(50), default="user")
    active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=utc_now)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "role": self.role,
            "active": self.active,
            "created_at": str(self.created_at),
        }

    def set_password(self, value):
        self.password = generate_password_hash(value)

    def check_password(self, value):
        if re.fullmatch(r"[a-f0-9]{32}", self.password):
            legacy = hashlib.md5(value.encode(), usedforsecurity=False).hexdigest()
            if not hmac.compare_digest(legacy, self.password):
                return False
            self.set_password(value)
            return True
        return check_password_hash(self.password, value)
