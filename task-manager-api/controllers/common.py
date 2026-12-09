import hashlib
import hmac

from flask import abort, current_app, g, request
from itsdangerous import BadData, URLSafeTimedSerializer

from database import db
from models.user import User


def body():
    value = request.get_json(silent=True)
    if not isinstance(value, dict) or not value:
        abort(400, "Objeto JSON obrigatório")
    return value


def text(value, field, maximum, minimum=1):
    if not isinstance(value, str) or not minimum <= len(value.strip()) <= maximum:
        abort(400, f"{field} inválido")
    return value.strip()


def required(model, identity):
    if not 0 < identity < 2**63:
        abort(404, "Registro não encontrado")
    obj = db.session.get(model, identity)
    if obj is None:
        abort(404, "Registro não encontrado")
    return obj


def tokens():
    return URLSafeTimedSerializer(current_app.secret_key, salt="task-manager-login")


def signature(user):
    # Tie bearer tokens to the current password without disclosing its hash.
    return hmac.new(
        current_app.secret_key.encode(), user.password.encode(), hashlib.sha256
    ).hexdigest()


def issue_token(user):
    return tokens().dumps([user.id, signature(user)])


def authenticate():
    if (
        request.endpoint
        in ("index", "health", "users.login", "users.create_user", None)
        or request.method == "OPTIONS"
    ):
        return
    auth = request.authorization
    if not auth or auth.type.lower() != "bearer" or not auth.token:
        abort(401, "Autenticação necessária")
    try:
        uid, stamp = tokens().loads(
            auth.token, max_age=current_app.config["TOKEN_MAX_AGE"]
        )
    except BadData:
        abort(401, "Token inválido ou expirado")
    user = db.session.get(User, uid)
    if not user or not hmac.compare_digest(stamp, signature(user)):
        abort(401, "Token inválido")
    if not user.active:
        abort(403, "Usuário inativo")
    g.user = user


def management():
    return g.user.role in ("admin", "manager")


def require_manager():
    if not management():
        abort(403, "Acesso restrito à gestão")


def require_admin():
    if g.user.role != "admin":
        abort(403, "Acesso administrativo necessário")


def allow_owner(owner_id):
    if owner_id != g.user.id and not management():
        abort(403, "Sem acesso a este recurso")
