from contextlib import closing
from decimal import Decimal, InvalidOperation

import click
from flask import Flask, jsonify
from flask.json.provider import DefaultJSONProvider
from werkzeug.exceptions import HTTPException

from config import configurar
from controllers.http import verificar_ids
from database import conectar, fechar_db, get_db
from models import demo, usuarios
from models.esquema import inicializar
from models.regras import ErroLoja
from views.routes import api


class JSONLoja(DefaultJSONProvider):
    def loads(self, s, **kwargs):
        kwargs.setdefault("parse_float", Decimal)
        try:
            return super().loads(s, **kwargs)
        except InvalidOperation as erro:
            raise ValueError("Número inválido") from erro


def create_app():
    app = Flask(__name__, static_folder=None)
    app.json = JSONLoja(app)
    caminho = configurar(app)
    if not caminho.exists():
        caminho.touch(mode=0o600)
    with closing(conectar(app.config["DATABASE_URI"])) as db:
        inicializar(db)
    app.teardown_appcontext(fechar_db)
    app.register_blueprint(api)
    app.before_request(verificar_ids)

    @app.errorhandler(ErroLoja)
    def erro_loja(erro):
        if erro.status == 503:
            return jsonify(status="erro"), 503
        return jsonify(erro=str(erro), sucesso=False), erro.status

    @app.errorhandler(HTTPException)
    def erro_http(erro):
        resposta = erro.get_response()
        resposta.data = app.json.dumps({"erro": erro.name, "sucesso": False})
        resposta.content_type = "application/json"
        return resposta

    @app.errorhandler(Exception)
    def erro_interno(erro):
        app.logger.exception("Falha interna")
        return jsonify(erro="Erro interno", sucesso=False), 500

    @app.cli.command("criar-admin")
    @click.option("--nome", prompt=True)
    @click.option("--email", prompt=True)
    @click.password_option(prompt="Senha")
    def criar_admin(nome, email, password):
        try:
            usuarios.cadastrar(
                get_db(),
                {"nome": nome, "email": email, "senha": password},
                tipo="admin",
            )
        except ErroLoja as erro:
            raise click.ClickException(str(erro)) from erro

    @app.cli.command("redefinir-senha")
    @click.option("--email", prompt=True)
    @click.password_option(prompt="Nova senha")
    def redefinir(email, password):
        try:
            usuarios.redefinir(get_db(), email, password)
        except ErroLoja as erro:
            raise click.ClickException(str(erro)) from erro

    @app.cli.command("seed-demo")
    def seed():
        demo.carregar(get_db())

    return app


app = create_app()

if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=app.config["PORT"],
        debug=False,
        use_reloader=False,
    )
