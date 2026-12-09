from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Barrier
from unittest.mock import Mock
from urllib.parse import urlencode

from database import conectar, resetar
from models.regras import MAX_INTEIRO
from tests.servidor import Cliente, LojaHTTP


class Contratos(LojaHTTP):
    def test_identidade_permissoes_csrf_e_reset(self):
        self.preparar()
        outra = self.cadastrar("b@example.test")
        self.assertEqual(
            self.chamar(self.anon, "GET", "/", 200)["endpoints"]["pedidos"], "/pedidos"
        )
        self.assertEqual(
            self.chamar(self.anon, "GET", "/health", 200), {"status": "ok"}
        )
        self.chamar(
            self.anon,
            "POST",
            "/login",
            401,
            {"email": "novo@example.test", "senha": self.senha},
        )
        for caminho in ("/login", "/usuarios"):
            self.chamar(self.anon, "POST", caminho, 400, {})
        self.chamar(
            self.anon,
            "POST",
            "/usuarios",
            409,
            {"email": " A@EXAMPLE.TEST ", "senha": self.senha, "nome": "Ana"},
        )
        titulares = (
            ("GET", f"/usuarios/{outra}"),
            ("GET", f"/pedidos/usuario/{outra}"),
        )
        restritas = (
            ("POST", "/produtos"),
            ("PUT", "/produtos/1"),
            ("DELETE", "/produtos/1"),
            ("GET", "/usuarios"),
            ("GET", "/pedidos"),
            ("PUT", "/pedidos/1/status"),
            ("GET", "/relatorios/vendas"),
            ("POST", "/admin/reset-db"),
        )
        for metodo, caminho in (*restritas, *titulares):
            self.chamar(self.anon, metodo, caminho, 401)
            self.chamar(self.cliente, metodo, caminho, 403)
        self.chamar(self.anon, "POST", "/pedidos", 401)
        self.chamar(
            self.cliente, "POST", "/pedidos", 403, {"usuario_id": outra, "itens": []}
        )
        self.chamar(self.cliente, "POST", "/pedidos", 403, {}, csrf=False)
        self.chamar(self.admin, "POST", "/produtos", 403, {}, csrf=False)
        for cliente in (self.anon, self.admin):
            self.chamar(cliente, "POST", "/admin/query", 410, {})
        lista = self.chamar(self.admin, "GET", "/usuarios", 200)["dados"]
        self.assertEqual(len(lista), 3)
        publicos = {"id", "nome", "email", "tipo", "criado_em"}
        self.assertTrue(all(set(u) == publicos for u in lista))
        for cliente in (self.admin, self.cliente):
            detalhes = self.chamar(cliente, "GET", f"/usuarios/{self.uid}", 200)[
                "dados"
            ]
            self.assertEqual(set(detalhes), publicos)
            self.assertEqual(detalhes["email"], "a@example.test")
        self.chamar(self.admin, "GET", "/usuarios/999", 404)
        self.assertEqual(
            self.chamar(self.admin, "GET", f"/pedidos/usuario/{outra}", 200)["dados"],
            [],
        )
        self.assertEqual(
            self.chamar(self.admin, "GET", "/usuarios?page=2&per_page=1", 200)["dados"],
            lista[1:2],
        )
        self.assertNotEqual(
            self.sql("SELECT senha_hash FROM usuarios WHERE id=?", (self.uid,))[0][0],
            self.senha,
        )
        self.pedido(self.produto())
        self.chamar(self.admin, "POST", "/admin/reset-db", 403, csrf=False)
        tabelas = ("usuarios", "produtos", "pedidos", "itens_pedido")
        self.assertEqual(
            [self.sql(f"SELECT COUNT(*) FROM {t}")[0][0] for t in tabelas], [3, 1, 1, 1]
        )
        self.chamar(self.admin, "POST", "/admin/reset-db", 200)
        self.assertEqual(
            [self.sql(f"SELECT COUNT(*) FROM {t}")[0][0] for t in tabelas], [0] * 4
        )
        self.chamar(self.cliente, "GET", f"/usuarios/{self.uid}", 401)

    def test_catalogo_busca_paginacao_e_entradas(self):
        self.preparar()
        primeiro = self.produto()
        produto_id = self.produto(preco=0, nome="Livro d'arte")
        caminho = f"/produtos/{produto_id}"
        dados = self.chamar(self.anon, "GET", caminho, 200)["dados"]
        self.assertEqual(
            set(dados),
            {
                "id",
                "preco",
                "estoque",
                "nome",
                "descricao",
                "categoria",
                "ativo",
                "criado_em",
            },
        )
        self.assertEqual((dados["preco"], dados["nome"]), (0, "Livro d'arte"))
        for filtros in (
            {"q": "d'arte"},
            {"preco_max": 0},
            {"preco_min": 0, "preco_max": 0, "categoria": "geral"},
        ):
            resposta = self.chamar(
                self.anon, "GET", "/produtos/busca?" + urlencode(filtros), 200
            )
            self.assertEqual((resposta["total"], resposta["dados"]), (1, [dados]))
        for query in (
            "preco_min=invalido",
            "preco_max=NaN",
            "preco_min=1&preco_max=0",
            "per_page=101",
            "page=0",
        ):
            self.chamar(self.anon, "GET", "/produtos/busca?" + query, 400)
        base = {"nome": "AB", "estoque": 0, "preco": 0}
        for metodo, rota in (("PUT", caminho), ("POST", "/produtos")):
            for campos in (
                {"nome": "A"},
                {"nome": "A" * 201},
                {"categoria": "nova"},
                {"estoque": False},
                {"preco": -1},
                {"preco": "dez"},
                {"estoque": 1.5},
                {"descricao": []},
                {"nome": None},
            ):
                self.chamar(self.admin, metodo, rota, 400, {**base, **campos})
            self.chamar(self.admin, metodo, rota, 400, [])
            self.chamar(self.admin, metodo, rota, 400, bruto="{")
            self.chamar(
                self.admin, metodo, rota, 415, bruto="produto", media="text/plain"
            )
        self.chamar(
            self.admin, "PUT", caminho, 200, {**base, "nome": "A" * 200, "preco": 1.235}
        )
        self.assertEqual(
            self.sql(
                "SELECT preco_centavos,estoque FROM produtos WHERE id=?", (produto_id,)
            ),
            [(124, 0)],
        )
        lista = self.chamar(self.anon, "GET", "/produtos", 200)["dados"]
        self.assertEqual([p["id"] for p in lista], [primeiro, produto_id])
        self.assertEqual(
            self.chamar(self.anon, "GET", "/produtos?page=2&per_page=1", 200)["dados"],
            lista[1:],
        )
        self.chamar(self.admin, "DELETE", caminho, 200)
        self.chamar(self.anon, "GET", caminho, 404)
        self.chamar(self.admin, "PUT", caminho, 404, base)
        self.chamar(self.admin, "DELETE", caminho, 404)
        self.assertEqual(self.sql("SELECT id FROM produtos ORDER BY id"), [(primeiro,)])

    def test_pedido_rollback_precos_historico_cancelamento(self):
        self.preparar()
        um = self.produto(1.21, 3, "Papel")
        dois = self.produto(4.56, 1, "Livro")

        def item(p, q):
            return {"produto_id": p, "quantidade": q}

        for itens in (
            [],
            [None],
            [item(um, 0)],
            [item(um, -1)],
            [item(um, 0.5)],
            [item(um, True)],
            [item(999, 1)],
            [{"quantidade": 1}],
        ):
            self.chamar(self.cliente, "POST", "/pedidos", 400, {"itens": itens})
        for itens in ([item(um, 2), item(um, 2)], [item(um, 1), item(dois, 2)]):
            self.chamar(self.cliente, "POST", "/pedidos", 409, {"itens": itens})
            self.assertEqual((self.saldo(um), self.saldo(dois)), (3, 1))
            for tabela in ("pedidos", "itens_pedido"):
                self.assertEqual(self.sql(f"SELECT COUNT(*) FROM {tabela}"), [(0,)])
        itens = [item(um, 1), item(dois, 1), item(um, 2)]
        criado = self.chamar(self.cliente, "POST", "/pedidos", 201, {"itens": itens})[
            "dados"
        ]
        pedido_id = criado["pedido_id"]
        self.assertEqual(criado["total"], 8.19)
        self.assertEqual(
            self.sql("SELECT usuario_id,total_centavos,status FROM pedidos"),
            [(self.uid, 819, "pendente")],
        )
        self.assertEqual(
            self.sql(
                "SELECT produto_id,quantidade,preco_unitario_centavos FROM itens_pedido ORDER BY id"
            ),
            [(um, 1, 121), (dois, 1, 456), (um, 2, 121)],
        )
        self.assertEqual((self.saldo(um), self.saldo(dois)), (0, 0))
        self.status(999, "aprovado", 404)
        self.status(pedido_id, "outro", 400)
        self.status(pedido_id, "entregue", 409)
        self.status(pedido_id, "aprovado")
        self.status(pedido_id, "pendente", 409)
        self.chamar(
            self.admin,
            "PUT",
            f"/produtos/{um}",
            200,
            {"nome": "Papel", "preco": 2, "estoque": 0},
        )
        self.chamar(self.admin, "DELETE", f"/produtos/{um}", 200)
        self.chamar(self.anon, "GET", f"/produtos/{um}", 404)
        self.chamar(self.cliente, "POST", "/pedidos", 400, {"itens": [item(um, 1)]})
        self.assertEqual(
            [
                p["id"]
                for p in self.chamar(self.anon, "GET", "/produtos/busca", 200)["dados"]
            ],
            [dois],
        )
        self.status(pedido_id, "cancelado")
        self.status(pedido_id, "cancelado")
        self.assertEqual((self.saldo(um), self.saldo(dois)), (3, 1))
        self.status(pedido_id, "aprovado", 409)
        for cliente, rota in (
            (self.admin, "/pedidos"),
            (self.cliente, f"/pedidos/usuario/{self.uid}"),
        ):
            (pedido,) = self.chamar(cliente, "GET", rota + "?per_page=1", 200)["dados"]
            self.assertEqual(
                set(pedido),
                {"id", "usuario_id", "status", "total", "criado_em", "itens"},
            )
            self.assertEqual(
                (pedido["status"], pedido["total"], pedido["id"]),
                ("cancelado", 8.19, pedido_id),
            )
            self.assertEqual(
                pedido["itens"],
                [
                    dict(i, produto_nome=n, preco_unitario=p)
                    for i, n, p in zip(
                        itens, ["Papel", "Livro", "Papel"], [1.21, 4.56, 1.21]
                    )
                ],
            )

    def test_paginacao_de_pedidos_e_filtro_de_titular(self):
        self.preparar()
        self.cadastrar("b@example.test")
        outro, outro_id = self.entrar("b@example.test")
        produto_id = self.produto(5, 8)
        primeiro = self.pedido(produto_id)
        itens = [{"produto_id": produto_id, "quantidade": 1}] * 2
        segundo = self.chamar(outro, "POST", "/pedidos", 201, {"itens": itens})[
            "dados"
        ]["pedido_id"]
        terceiro = self.pedido(produto_id)
        todos = self.chamar(self.admin, "GET", "/pedidos", 200)["dados"]
        self.assertEqual([p["id"] for p in todos], [primeiro, segundo, terceiro])
        self.assertEqual(len(todos[1]["itens"]), 2)
        for cliente in (outro, self.admin):
            visiveis = self.chamar(cliente, "GET", f"/pedidos/usuario/{outro_id}", 200)[
                "dados"
            ]
            self.assertEqual(visiveis, [todos[1]])
        for cliente, rota, esperado in (
            (self.admin, "/pedidos", segundo),
            (self.cliente, f"/pedidos/usuario/{self.uid}", terceiro),
        ):
            pagina = self.chamar(cliente, "GET", rota + "?page=2&per_page=1", 200)[
                "dados"
            ]
            self.assertEqual(pagina, [p for p in todos if p["id"] == esperado])

    def test_duas_compras_e_cancelamentos_concorrentes(self):
        self.preparar()
        produto_id = self.produto(10, 1)
        self.cadastrar("b@example.test")
        outro, _ = self.entrar("b@example.test")
        barreira = Barrier(2)

        def comprar(cliente):
            barreira.wait(timeout=10)
            return cliente.http(
                "POST",
                "/pedidos",
                {"itens": [{"produto_id": produto_id, "quantidade": 1}]},
            )[0]

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(
                sorted(pool.map(comprar, [self.cliente, outro])), [201, 409]
            )
        self.assertEqual(self.saldo(produto_id), 0)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM itens_pedido"), [(1,)])
        ((pedido_id,),) = self.sql("SELECT id FROM pedidos")
        admin2, _ = self.entrar("admin@example.test")

        def cancelar(cliente):
            barreira.wait(timeout=10)
            return cliente.http(
                "PUT", f"/pedidos/{pedido_id}/status", {"status": "cancelado"}
            )[0]

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(list(pool.map(cancelar, [self.admin, admin2])), [200, 200])
        self.assertEqual(self.saldo(produto_id), 1)
        self.assertEqual(self.sql("SELECT status FROM pedidos"), [("cancelado",)])

    def test_cancelamento_e_reset_desfazem_escritas_intermediarias(self):
        self.preparar()
        um, dois = self.produto(1, 1), self.produto(2, 1)
        itens = [{"produto_id": p, "quantidade": 1} for p in (um, dois)]
        pedido_id = self.chamar(
            self.cliente, "POST", "/pedidos", 201, {"itens": itens}
        )["dados"]["pedido_id"]
        self.chamar(
            self.admin,
            "PUT",
            f"/produtos/{dois}",
            200,
            {"nome": "Cheio", "preco": 2, "estoque": MAX_INTEIRO},
        )
        self.status(pedido_id, "cancelado", 409)
        self.assertEqual((self.saldo(um), self.saldo(dois)), (0, MAX_INTEIRO))
        self.assertEqual(self.sql("SELECT status FROM pedidos"), [("pendente",)])
        with closing(conectar(self.banco)) as db:

            def falha_na_ultima_tabela(sql):
                if sql == "DELETE FROM usuarios":
                    raise OSError("Falha simulada")
                return db.execute(sql)

            conexao = Mock(wraps=db)
            conexao.execute.side_effect = falha_na_ultima_tabela
            with self.assertRaises(OSError):
                resetar(conexao)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM itens_pedido"), [(2,)])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM pedidos"), [(1,)])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM produtos"), [(2,)])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM usuarios"), [(2,)])

    def test_relatorio_cinco_estados(self):
        self.preparar()
        self.assertEqual(
            self.chamar(self.admin, "GET", "/relatorios/vendas", 200)["dados"][
                "ticket_medio"
            ],
            0,
        )
        produto_id = self.produto(200, 20)
        for quantidade, estados in enumerate(
            (
                (),
                ("aprovado",),
                ("aprovado", "enviado"),
                ("aprovado", "enviado", "entregue"),
                ("cancelado",),
            ),
            start=1,
        ):
            pedido_id = self.pedido(produto_id, quantidade)
            for estado in estados:
                self.status(pedido_id, estado)
        self.assertEqual(
            self.chamar(self.admin, "GET", "/relatorios/vendas", 200)["dados"],
            {
                "total_pedidos": 5,
                "pedidos_pendentes": 1,
                "pedidos_aprovados": 1,
                "pedidos_enviados": 1,
                "pedidos_entregues": 1,
                "pedidos_cancelados": 1,
                "faturamento_bruto": 1800,
                "desconto_aplicavel": 36,
                "faturamento_liquido": 1764,
                "ticket_medio": 600,
            },
        )

    def test_producao_reset_diagnostico_e_seed(self):
        self.env["LOJA_ENV"] = "producao"
        self.env["LOJA_ORIGINS"] = "https://loja.example.test"
        self.admin_cli()
        servidor = self.iniciar()
        _, _, headers = self.anon.http(
            "POST", "/login", {"email": "admin@example.test", "senha": self.senha}
        )
        for flag in ("Secure", "HttpOnly", "SameSite=Strict"):
            self.assertTrue(flag in headers["Set-Cookie"], flag)
        for origem in ("https://loja.example.test", "https://outra.example.test"):
            _, _, cors = self.anon.http("GET", "/produtos", origem=origem)
            self.assertEqual(
                cors.get("Access-Control-Allow-Origin"),
                origem if origem == self.env["LOJA_ORIGINS"] else None,
            )
        self.chamar(self.anon, "POST", "/admin/reset-db", 404)
        self.chamar(Cliente(self.porta), "POST", "/admin/reset-db", 404)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM usuarios"), [(1,)])
        servidor.terminate()
        servidor.wait(timeout=10)
        self.iniciar()
        self.assertEqual(self.chamar(self.anon, "GET", "/produtos", 200)["dados"], [])
        self.cli("seed-demo")
        self.cli("seed-demo")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM produtos"), [(10,)])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM usuarios"), [(1,)])
        self.banco.rename(self.pasta / "indisponivel.db")
        self.assertEqual(
            self.chamar(self.anon, "GET", "/health", 503), {"status": "erro"}
        )
        self.chamar(self.anon, "POST", "/admin/query", 410, {})
        self.chamar(self.anon, "POST", "/admin/reset-db", 404)
        self.assertFalse(self.banco.exists())
