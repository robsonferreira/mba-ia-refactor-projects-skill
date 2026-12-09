import secrets
from functools import wraps

from flask import jsonify, request, session

from database import get_db
from models import usuarios
from models.regras import MAX_INTEIRO, ErroLoja


def corpo():
    dados = request.get_json()
    if not isinstance(dados, dict):
        raise ErroLoja(400, "Informe um objeto JSON")
    return dados


def sucesso(dados=None, mensagem=None, status=200, **extras):
    resposta = {"sucesso": True, **extras}
    if dados is not None:
        resposta["dados"] = dados
    if mensagem is not None:
        resposta["mensagem"] = mensagem
    return jsonify(resposta), status


def protegido(func=None, *, admin=False, titular=False):
    def decorar(handler):
        @wraps(handler)
        def executar(**caminho):
            if "uid" not in session:
                raise ErroLoja(401, "Autenticação necessária")
            if admin and session.get("tipo") != "admin":
                raise ErroLoja(403, "Acesso restrito")
            papel = usuarios.identidade(get_db(), session["uid"], session["revisao"])
            if papel != "admin" and (
                admin or (titular and session["uid"] != caminho["usuario_id"])
            ):
                raise ErroLoja(403, "Acesso restrito")
            if request.method not in ("GET", "HEAD", "OPTIONS"):
                enviado = request.headers.get("X-CSRF-Token", "")
                if not enviado.isascii() or not secrets.compare_digest(
                    enviado, session["csrf"]
                ):
                    raise ErroLoja(403, "CSRF inválido")
            return handler(**caminho)

        return executar

    return decorar(func) if func else decorar


def verificar_ids():
    if any(
        v > MAX_INTEIRO for v in (request.view_args or {}).values() if type(v) is int
    ):
        raise ErroLoja(404, "Recurso não encontrado")
