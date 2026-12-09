from controllers.common import allow_owner, require_manager, required
from models.reports import summary, user_statistics
from models.user import User


def summary_report():
    require_manager()
    return summary()


def user_report(user_id):
    allow_owner(user_id)
    user = required(User, user_id)
    return {
        "user": {"id": user.id, "name": user.name, "email": user.email},
        "statistics": user_statistics(user_id),
    }
