import sqlite3
from contextlib import contextmanager

from flask import current_app, g

from models.regras import ErroLoja


def conectar(caminho):
    db = sqlite3.connect(caminho, isolation_level=None, timeout=10, uri=True)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db


def get_db():
    if "db" not in g:
        # O processo HTTP só abre o banco inicializado, inclusive no diagnóstico.
        g.db = conectar(current_app.config["DATABASE_URI"])
    return g.db


def fechar_db(_erro):
    db = g.pop("db", None)
    if db is not None:
        db.close()


@contextmanager
def transacao(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


def disponibilidade():
    try:
        get_db().execute("SELECT id FROM produtos LIMIT 1").fetchone()
    except sqlite3.Error as erro:
        raise ErroLoja(503, "Banco indisponível") from erro


def resetar(db):
    with transacao(db):
        for tabela in ("itens_pedido", "pedidos", "produtos", "usuarios"):
            db.execute(f"DELETE FROM {tabela}")
