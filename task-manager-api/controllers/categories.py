import re

from flask import abort, g

from controllers.common import body, management, require_manager, required, text
from database import db
from models.category import Category
from models.reports import categories_with_counts


def get_categories():
    return [
        dict(item.to_dict(), task_count=count)
        for item, count in categories_with_counts(None if management() else g.user.id)
    ]


def apply_fields(category, data, creating=False):
    if creating or "name" in data:
        category.name = text(data.get("name"), "name", 100)
    if "description" in data:
        category.description = text(data["description"], "description", 300, 0)
    if "color" in data:
        value = data["color"]
        if not isinstance(value, str) or not re.fullmatch(r"#[a-fA-F0-9]{6}", value):
            abort(400, "Cor inválida")
        category.color = value


def create_category():
    require_manager()
    category = Category(description="")
    apply_fields(category, body(), creating=True)
    db.session.add(category)
    db.session.commit()
    return category.to_dict(), 201


def update_category(cat_id):
    require_manager()
    category = required(Category, cat_id)
    apply_fields(category, body())
    db.session.commit()
    return category.to_dict()


def delete_category(cat_id):
    require_manager()
    db.session.delete(required(Category, cat_id))
    db.session.commit()
    return {"message": "Categoria deletada"}
