import os
import secrets


def settings():
    return {
        "SQLALCHEMY_DATABASE_URI": os.getenv("DATABASE_URL", "sqlite:///tasks.db"),
        "SECRET_KEY": os.getenv("SECRET_KEY") or secrets.token_hex(32),
        "TOKEN_MAX_AGE": 3600,
        "MAX_CONTENT_LENGTH": 1024 * 1024,
        "CORS_ORIGINS": os.getenv("CORS_ORIGINS", "").split(","),
    }
