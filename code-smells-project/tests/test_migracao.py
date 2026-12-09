import sqlite3
from contextlib import closing

from database import conectar
from models import pedidos
from models.esquema import MigracaoInvalida, inicializar
from tests.servidor import LojaHTTP


class Migracao(LojaHTTP):
    def legado(self):
        with closing(sqlite3.connect(self.banco)) as db:
            db.executescript("""
                CREATE TABLE usuarios(id INTEGER PRIMARY KEY AUTOINCREMENT,nome TEXT,email TEXT,senha TEXT,
                                      tipo TEXT DEFAULT 'cliente',criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
                CREATE TABLE produtos(id INTEGER PRIMARY KEY AUTOINCREMENT,nome TEXT,descricao TEXT,preco REAL,
                                      estoque INTEGER,categoria TEXT,ativo INTEGER DEFAULT 1,
                                      criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
                CREATE TABLE pedidos(id INTEGER PRIMARY KEY AUTOINCREMENT,usuario_id INTEGER,status TEXT,
                                     total REAL,criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
                CREATE TABLE itens_pedido(id INTEGER PRIMARY KEY AUTOINCREMENT,pedido_id INTEGER,produto_id INTEGER,
                                          quantidade INTEGER,preco_unitario REAL);
            """)
            db.executemany(
                "INSERT INTO usuarios(id,nome,email,senha,tipo,criado_em) VALUES(?,?,?,?,?,?)",
                [
                    (8, "Exemplo", "admin@loja.com", self.senha, "admin", "2020-01-01"),
                    (
                        14,
                        "Titular",
                        " TITULAR@EXAMPLE.TEST ",
                        self.senha,
                        "cliente",
                        "2020-01-02",
                    ),
                ],
            )
            db.execute(
                "INSERT INTO produtos VALUES(2, 'Antigo', '', 1.235, 3, 'geral', 1, '2020-01-02')"
            )
            db.execute(
                "INSERT INTO pedidos VALUES(3, 14, 'aprovado', 1.235, '2020-01-03')"
            )
            db.execute("INSERT INTO itens_pedido VALUES(7, 3, 2, 1, 1.235)")
            db.execute("UPDATE sqlite_sequence SET seq=52 WHERE name='pedidos'")
            db.commit()

    def test_migracao_reinicio_login_historico_e_consultas(self):
        self.legado()
        self.iniciar()
        self.chamar(
            self.anon,
            "POST",
            "/login",
            401,
            {"email": "admin@loja.com", "senha": self.senha},
        )
        self.cliente, self.uid = self.entrar("titular@example.test")
        self.assertEqual(self.uid, 14)
        self.assertEqual(
            self.sql("SELECT id,email,criado_em FROM usuarios ORDER BY id"),
            [
                (8, "admin@loja.com", "2020-01-01"),
                (14, "titular@example.test", "2020-01-02"),
            ],
        )
        self.assertEqual(
            self.sql("SELECT id,preco_centavos,estoque FROM produtos"), [(2, 124, 3)]
        )
        self.assertEqual(self.sql("SELECT id,total_centavos FROM pedidos"), [(3, 124)])
        self.assertEqual(
            self.sql(
                "SELECT id,pedido_id,produto_id,quantidade,preco_unitario_centavos FROM itens_pedido"
            ),
            [(7, 3, 2, 1, 124)],
        )
        self.assertEqual(self.sql("PRAGMA foreign_key_check"), [])
        self.assertEqual(self.sql("PRAGMA user_version"), [(1,)])
        self.assertNotIn(
            "senha", {r[1] for r in self.sql("PRAGMA table_info(usuarios)")}
        )
        self.assertEqual(
            self.sql("SELECT senha_hash FROM usuarios WHERE id=8"), [(None,)]
        )
        self.assertEqual(self.pedido(2), 53)
        self.cli(
            "redefinir-senha",
            "--email",
            "admin@loja.com",
            entrada=f"{self.senha}x\n{self.senha}x\n",
        )
        self.chamar(
            self.anon,
            "POST",
            "/login",
            200,
            {"email": "admin@loja.com", "senha": self.senha + "x"},
        )
        antes = self.sql("SELECT id,senha_hash FROM usuarios")
        with closing(conectar(self.banco)) as db:
            inicializar(db)
            self.assertEqual(db.execute("PRAGMA foreign_keys").fetchone()[0], 1)
            for titular in (None, self.uid):
                consultas = []
                db.set_trace_callback(consultas.append)
                lista = pedidos.listar(db, (-1, 0), titular)
                db.set_trace_callback(None)
                self.assertEqual(len(consultas), 1)
                self.assertEqual([p["id"] for p in lista], [3, 53])
            self.assertEqual(lista[0]["itens"][0]["preco_unitario"], 1.24)
        self.assertEqual(antes, self.sql("SELECT id,senha_hash FROM usuarios"))

    def test_orfao_duplicata_e_rollback_da_migracao(self):
        self.legado()
        with closing(conectar(self.banco)) as db:
            db.execute(
                "INSERT INTO usuarios(nome,email,senha,tipo) VALUES('Outra','titular@example.test',?,'cliente')",
                (self.senha,),
            )
            db.execute(
                "INSERT INTO pedidos(usuario_id,status,total) VALUES(123,'pendente',0)"
            )
            with self.assertRaises(MigracaoInvalida) as falha:
                inicializar(db)
            self.assertIn("duplicado", str(falha.exception))
            self.assertIn("sem referência", str(falha.exception))
            self.assertEqual(self.sql("PRAGMA user_version"), [(0,)])
            self.assertEqual(self.sql("SELECT COUNT(*) FROM usuarios"), [(3,)])
            db.execute(
                "UPDATE usuarios SET email=? WHERE nome='Outra'",
                ("outra@example.test",),
            )
            db.execute("UPDATE pedidos SET usuario_id=? WHERE usuario_id=?", (14, 123))
            db.execute("UPDATE itens_pedido SET quantidade=0 WHERE id=7")
            with self.assertRaisesRegex(MigracaoInvalida, "itens_pedido id=7"):
                inicializar(db)
            self.assertEqual(self.sql("SELECT COUNT(*) FROM usuarios"), [(3,)])
            self.assertEqual(
                self.sql("SELECT id,quantidade FROM itens_pedido"), [(7, 0)]
            )
            self.assertEqual(self.sql("PRAGMA user_version"), [(0,)])
            self.assertEqual(
                self.sql(
                    "SELECT COUNT(*) FROM sqlite_schema WHERE name LIKE 'antigo_%'"
                ),
                [(0,)],
            )
            db.execute("UPDATE itens_pedido SET quantidade=1 WHERE id=7")
            inicializar(db)
            self.assertEqual(self.sql("SELECT COUNT(*) FROM pedidos"), [(2,)])
            self.assertEqual(self.sql("PRAGMA foreign_key_check"), [])

    def test_limites_de_desconto_por_http(self):
        self.preparar()
        from decimal import Decimal

        anterior = Decimal(0)
        for valor, desconto in (
            ("1000", 0),
            ("1000.01", 20),
            ("5000", 100),
            ("5000.01", 250),
            ("10000", 500),
            ("10000.01", 1000),
        ):
            bruto = Decimal(valor)
            produto_id = self.produto(float(bruto - anterior), 1)
            self.status(self.pedido(produto_id), "aprovado")
            relatorio = self.chamar(self.admin, "GET", "/relatorios/vendas", 200)[
                "dados"
            ]
            self.assertEqual(relatorio["desconto_aplicavel"], desconto)
            self.assertEqual(relatorio["faturamento_bruto"], float(bruto))
            self.assertEqual(relatorio["faturamento_liquido"], float(bruto - desconto))
            anterior = bruto
