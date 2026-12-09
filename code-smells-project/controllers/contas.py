import secrets

from flask import current_app, request, session

from controllers.http import corpo, protegido, sucesso
from database import get_db
from models import usuarios
from models.regras import pagina


@protegido(admin=True)
def listar_usuarios():
    return sucesso(usuarios.listar(get_db(), pagina(request.args)))


@protegido(titular=True)
def buscar_usuario(usuario_id):
    return sucesso(usuarios.obter(get_db(), usuario_id))


def criar_usuario():
    usuario_id = usuarios.cadastrar(get_db(), corpo())
    current_app.logger.info("Cadastro concluído usuario_id=%d", usuario_id)
    return sucesso({"id": usuario_id}, "Usuário criado", 201)


def login():
    usuario, revisao = usuarios.autenticar(get_db(), corpo())
    session.clear()
    session.update(
        uid=usuario["id"],
        tipo=usuario["tipo"],
        revisao=revisao,
        csrf=secrets.token_urlsafe(32),
    )
    resposta, status = sucesso(usuario, "Login OK")
    resposta.headers["X-CSRF-Token"] = session["csrf"]
    resposta.headers["Cache-Control"] = "no-store"
    current_app.logger.info("Login concluído usuario_id=%d", usuario["id"])
    return resposta, status
