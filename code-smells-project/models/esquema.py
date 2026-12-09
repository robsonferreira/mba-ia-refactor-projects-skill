import sqlite3

from werkzeug.security import generate_password_hash

from database import transacao
from models.regras import CATEGORIAS, TRANSICOES, ErroLoja, centavos
from models.usuarios import normalizar

TABELAS = ("usuarios", "produtos", "pedidos", "itens_pedido")
CONTAS_DE_EXEMPLO = {"admin@loja.com", "joao@email.com", "maria@email.com"}
LEGADO = {
    "usuarios": "id nome email senha tipo criado_em",
    "produtos": "id nome descricao preco estoque categoria ativo criado_em",
    "pedidos": "id usuario_id status total criado_em",
    "itens_pedido": "id pedido_id produto_id quantidade preco_unitario",
}

SCHEMA = (
    """CREATE TABLE usuarios (
        id INTEGER PRIMARY KEY AUTOINCREMENT, nome TEXT NOT NULL CHECK(length(trim(nome))>0),
        email TEXT NOT NULL UNIQUE CHECK(length(trim(email))>0), senha_hash TEXT,
        tipo TEXT NOT NULL DEFAULT 'cliente' CHECK(tipo IN ('cliente','admin')),
        revisao TEXT NOT NULL DEFAULT (lower(hex(randomblob(16)))),
        criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP) STRICT""",
    f"""CREATE TABLE produtos (
        id INTEGER PRIMARY KEY AUTOINCREMENT, nome TEXT NOT NULL CHECK(length(nome) BETWEEN 2 AND 200),
        descricao TEXT NOT NULL DEFAULT '', preco_centavos INTEGER NOT NULL CHECK(preco_centavos>=0),
        estoque INTEGER NOT NULL CHECK(estoque>=0), categoria TEXT NOT NULL CHECK(categoria IN {CATEGORIAS}),
        ativo INTEGER NOT NULL DEFAULT 1 CHECK(ativo IN (0,1)),
        criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP) STRICT""",
    f"""CREATE TABLE pedidos (
        id INTEGER PRIMARY KEY AUTOINCREMENT, usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
        status TEXT NOT NULL DEFAULT 'pendente' CHECK(status IN {tuple(TRANSICOES)}),
        total_centavos INTEGER NOT NULL CHECK(total_centavos>=0),
        criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP) STRICT""",
    """CREATE TABLE itens_pedido (
        id INTEGER PRIMARY KEY AUTOINCREMENT, pedido_id INTEGER NOT NULL REFERENCES pedidos(id),
        produto_id INTEGER NOT NULL REFERENCES produtos(id), quantidade INTEGER NOT NULL CHECK(quantidade>0),
        preco_unitario_centavos INTEGER NOT NULL CHECK(preco_unitario_centavos>=0)) STRICT""",
    "CREATE INDEX pedidos_usuario ON pedidos(usuario_id, id)",
    "CREATE INDEX itens_por_pedido ON itens_pedido(pedido_id, id)",
    "CREATE INDEX itens_por_produto ON itens_pedido(produto_id)",
)


class MigracaoInvalida(ValueError):
    pass


def verificar_legado(db):
    for tabela, colunas in LEGADO.items():
        campos = [r["name"] for r in db.execute(f"PRAGMA table_info({tabela})")]
        if campos != colunas.split():
            raise MigracaoInvalida(f"Estrutura desconhecida em {tabela}")
    emails = {}
    duplicadas = []
    for conta in db.execute("SELECT id,email FROM usuarios ORDER BY id"):
        try:
            email = normalizar(conta["email"])
        except ErroLoja:
            raise MigracaoInvalida(
                f"Email inválido em usuarios id={conta['id']}"
            ) from None
        anterior = emails.setdefault(email, conta["id"])
        if anterior != conta["id"]:
            duplicadas.append((anterior, conta["id"]))
    problemas = (
        [f"IDs de contas com email duplicado: {duplicadas}"] if duplicadas else []
    )
    for tabela, coluna, pai in (
        ("pedidos", "usuario_id", "usuarios"),
        ("itens_pedido", "pedido_id", "pedidos"),
        ("itens_pedido", "produto_id", "produtos"),
    ):
        orfaos = [
            r[0]
            for r in db.execute(
                f"SELECT f.id FROM {tabela} f LEFT JOIN {pai} p ON p.id=f.{coluna} WHERE p.id IS NULL"
            )
        ]
        if orfaos:
            problemas.append(f"{tabela}.{coluna} sem referência nos IDs {orfaos}")
    if problemas:
        raise MigracaoInvalida(". ".join(problemas))


def valores_legados(tabela, linha):
    valores = dict(linha)
    if tabela == "usuarios":
        email = valores["email"] = normalizar(valores["email"])
        senha = valores.pop("senha")
        if not isinstance(senha, str) or not senha.strip():
            raise ValueError("Credencial inválida")
        valores["senha_hash"] = (
            None if email in CONTAS_DE_EXEMPLO else generate_password_hash(senha)
        )
    for campo in ("total", "preco", "preco_unitario"):
        if campo in valores:
            valores[campo + "_centavos"] = centavos(valores.pop(campo))
    return valores


def inicializar(db):
    db.execute("PRAGMA secure_delete=ON")
    with transacao(db):
        versao = db.execute("PRAGMA user_version").fetchone()[0]
        if versao == 1:
            return
        objetos = db.execute(
            "SELECT name FROM sqlite_schema WHERE name NOT GLOB 'sqlite_*'"
        ).fetchall()
        if versao or (objetos and {r[0] for r in objetos} != set(TABELAS)):
            raise MigracaoInvalida("Versão ou estrutura de banco desconhecida")
        sequencias = {}
        if objetos:
            verificar_legado(db)
            sequencias = dict(db.execute("SELECT name,seq FROM sqlite_sequence"))
            for tabela in TABELAS:
                db.execute(f"ALTER TABLE {tabela} RENAME TO antigo_{tabela}")
        for ddl in SCHEMA:
            db.execute(ddl)
        if objetos:
            for tabela in TABELAS:
                for linha in db.execute(f"SELECT * FROM antigo_{tabela}"):
                    try:
                        valores = valores_legados(tabela, linha)
                        campos = ",".join(valores)
                        parametros = ",".join("?" for _ in valores)
                        db.execute(
                            f"INSERT INTO {tabela}({campos}) VALUES({parametros})",
                            tuple(valores.values()),
                        )
                    except (ErroLoja, ValueError, sqlite3.IntegrityError) as erro:
                        raise MigracaoInvalida(
                            f"Registro inválido em {tabela} id={linha['id']}"
                        ) from erro
                if tabela in sequencias:
                    db.execute("DELETE FROM sqlite_sequence WHERE name=?", (tabela,))
                    db.execute(
                        "INSERT INTO sqlite_sequence(name,seq) VALUES(?,?)",
                        (tabela, sequencias[tabela]),
                    )
            for tabela in reversed(TABELAS):
                db.execute(f"DROP TABLE antigo_{tabela}")
        db.execute("PRAGMA user_version=1")
