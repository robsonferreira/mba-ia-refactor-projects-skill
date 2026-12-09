from flask import Blueprint

from controllers import categories

category_bp = Blueprint("categories", __name__)

category_bp.add_url_rule(
    "/categories", view_func=categories.get_categories, methods=["GET"]
)
category_bp.add_url_rule(
    "/categories", view_func=categories.create_category, methods=["POST"]
)
category_bp.add_url_rule(
    "/categories/<int:cat_id>", view_func=categories.update_category, methods=["PUT"]
)
category_bp.add_url_rule(
    "/categories/<int:cat_id>", view_func=categories.delete_category, methods=["DELETE"]
)
