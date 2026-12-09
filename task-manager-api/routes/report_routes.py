from flask import Blueprint

from controllers import reports

report_bp = Blueprint("reports", __name__)

report_bp.add_url_rule(
    "/reports/summary", view_func=reports.summary_report, methods=["GET"]
)
report_bp.add_url_rule(
    "/reports/user/<int:user_id>", view_func=reports.user_report, methods=["GET"]
)
