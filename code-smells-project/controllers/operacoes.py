from flask import current_app, jsonify, session

from controllers.http import protegido, sucesso
from database import disponibilidade, get_db, resetar
from models.regras import ErroLoja


def index():
    return jsonify(
        mensagem="Bem-vindo à API da Loja",
        versao=current_app.config["VERSAO"],
        endpoints={
            "produtos": "/produtos",
            "usuarios": "/usuarios",
            "pedidos": "/pedidos",
            "login": "/login",
            "relatorios": "/relatorios/vendas",
            "health": "/health",
        },
    )


def health_check():
    disponibilidade()
    return jsonify(status="ok")


def executar_query():
    raise ErroLoja(410, "Consulta administrativa removida")


def reset_database():
    if not current_app.config["RESET_DESCARTAVEL"]:
        raise ErroLoja(404, "Recurso não encontrado")
    return reset_autorizado()


@protegido(admin=True)
def reset_autorizado():
    resetar(get_db())
    session.clear()
    return sucesso(mensagem="Banco de dados resetado")
