import secrets
import sqlite3

from werkzeug.security import check_password_hash, generate_password_hash

from database import transacao
from models.regras import ErroLoja, texto

PUBLICOS = "id, nome, email, tipo, criado_em"


def normalizar(email):
    return texto(email, "Email").strip().casefold()


def cadastrar(db, dados, tipo="cliente"):
    nome = texto(dados.get("nome"), "Nome")
    email = normalizar(dados.get("email"))
    senha = texto(dados.get("senha"), "Senha")
    protegida = generate_password_hash(senha)
    with transacao(db):
        try:
            return db.execute(
                "INSERT INTO usuarios(nome,email,senha_hash,tipo) VALUES(?,?,?,?)",
                (nome, email, protegida, tipo),
            ).lastrowid
        except sqlite3.IntegrityError as erro:
            if erro.sqlite_errorname == "SQLITE_CONSTRAINT_UNIQUE":
                raise ErroLoja(409, "Email já cadastrado") from erro
            raise


def autenticar(db, dados):
    email = normalizar(dados.get("email"))
    senha = texto(dados.get("senha"), "Senha")
    conta = db.execute(
        "SELECT id,nome,email,tipo,senha_hash,revisao FROM usuarios WHERE email=?",
        (email,),
    ).fetchone()
    if (
        not conta
        or not conta["senha_hash"]
        or not check_password_hash(conta["senha_hash"], senha)
    ):
        raise ErroLoja(401, "Email ou senha inválidos")
    return {k: conta[k] for k in ("id", "nome", "email", "tipo")}, conta["revisao"]


def redefinir(db, email, senha):
    with transacao(db):
        mudou = db.execute(
            "UPDATE usuarios SET senha_hash=?, revisao=? WHERE email=?",
            (
                generate_password_hash(texto(senha, "Senha")),
                secrets.token_hex(16),
                normalizar(email),
            ),
        )
        if not mudou.rowcount:
            raise ErroLoja(404, "Usuário não encontrado")


def identidade(db, usuario_id, revisao):
    conta = db.execute(
        "SELECT tipo FROM usuarios WHERE id=? AND revisao=?", (usuario_id, revisao)
    ).fetchone()
    if not conta:
        raise ErroLoja(401, "Sessão inválida")
    return conta["tipo"]


def listar(db, limites):
    return [
        dict(r)
        for r in db.execute(
            f"SELECT {PUBLICOS} FROM usuarios ORDER BY id LIMIT ? OFFSET ?", limites
        )
    ]


def obter(db, usuario_id):
    conta = db.execute(
        f"SELECT {PUBLICOS} FROM usuarios WHERE id=?", (usuario_id,)
    ).fetchone()
    if not conta:
        raise ErroLoja(404, "Usuário não encontrado")
    return dict(conta)
