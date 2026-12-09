import os

import click
from flask import Flask, request
from flask_cors import CORS
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import HTTPException

from config import settings
from controllers.common import authenticate
from database import db, initialize
from models.user import User
from routes.category_routes import category_bp
from routes.report_routes import report_bp
from routes.task_routes import task_bp
from routes.user_routes import user_bp
from utils.helpers import utc_now


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(settings())
    if config:
        app.config.update(config)
    db.init_app(app)
    if any(app.config["CORS_ORIGINS"]):
        CORS(app, origins=app.config["CORS_ORIGINS"])
    for blueprint in (task_bp, user_bp, category_bp, report_bp):
        app.register_blueprint(blueprint)
    app.before_request(authenticate)

    @app.get("/")
    def index():
        return {"message": "Task Manager API", "version": "1.0"}

    @app.get("/health")
    def health():
        return {"status": "ok", "timestamp": str(utc_now())}

    @app.errorhandler(Exception)
    def error(exc):
        db.session.rollback()
        if isinstance(exc, HTTPException):
            return {"error": exc.description}, exc.code
        if isinstance(exc, IntegrityError) and "users.email" in str(exc.orig):
            return {"error": "Email já cadastrado"}, 409
        app.logger.error(
            "Erro interno em %s %s (%s)",
            request.method,
            request.endpoint,
            type(exc).__name__,
        )
        return {"error": "Erro interno"}, 500

    @app.cli.command("init-db")
    def init_command():
        initialize()

    @app.cli.command("create-admin")
    @click.argument("email")
    @click.password_option()
    def create_admin(email, password):
        initialize()
        user = User(name="Administrador", email=email.strip().lower(), role="admin")
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

    @app.cli.command("reset-password")
    @click.argument("email")
    @click.password_option()
    def reset_password(email, password):
        initialize()
        user = db.session.scalar(db.select(User).filter_by(email=email))
        if user is None:
            raise click.ClickException("Usuário não encontrado")
        user.set_password(password)
        db.session.commit()

    return app


app = create_app()

if __name__ == "__main__":
    with app.app_context():
        initialize()
    app.run(host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "5000")))
