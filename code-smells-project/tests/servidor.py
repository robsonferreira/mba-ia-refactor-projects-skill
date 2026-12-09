import atexit
import http.client
import json
import os
import re
import secrets
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from collections import defaultdict
from contextlib import closing
from http.cookies import SimpleCookie
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
OBSERVADOS = defaultdict(set)
SEM_CORPO = object()


@atexit.register
def resumo_http():
    for (metodo, caminho), status in sorted(OBSERVADOS.items()):
        print(metodo, caminho, "/".join(map(str, sorted(status))), file=sys.stderr)


class Cliente:
    def __init__(self, porta):
        self.porta = porta
        self.cookie = ""
        self.csrf = ""

    def http(
        self,
        metodo,
        caminho,
        dados=SEM_CORPO,
        *,
        csrf=True,
        bruto=None,
        media="application/json",
        origem=None,
    ):
        headers = {"Origin": origem} if origem else {}
        if self.cookie:
            headers["Cookie"] = self.cookie
        if csrf and self.csrf:
            headers["X-CSRF-Token"] = self.csrf
        if dados is not SEM_CORPO:
            bruto = json.dumps(dados)
        if bruto is not None:
            headers["Content-Type"] = media
        with closing(
            http.client.HTTPConnection("127.0.0.1", self.porta, timeout=15)
        ) as conexao:
            conexao.request(metodo, caminho, body=bruto, headers=headers)
            resposta = conexao.getresponse()
            corpo = json.loads(resposta.read())
            if cookie := resposta.getheader("Set-Cookie"):
                self.cookie = SimpleCookie(cookie).output(header="", attrs=[]).strip()
            if token := resposta.getheader("X-CSRF-Token"):
                self.csrf = token
            rota = re.sub(r"/\d+(?=/|$)", "/<id>", caminho.split("?")[0])
            OBSERVADOS[metodo, rota].add(resposta.status)
            return resposta.status, corpo, dict(resposta.getheaders())


class LojaHTTP(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.banco = self.pasta / "loja.db"
        self.senha = secrets.token_urlsafe(24)
        self.env = {
            **os.environ,
            "LOJA_DB": str(self.banco),
            "LOJA_ENV": "descartavel",
            "LOJA_ALLOW_RESET": "1",
            "LOJA_SECRET_KEY": secrets.token_urlsafe(48),
            "LOJA_ORIGINS": "",
        }

    def cli(self, *args, entrada=None):
        resultado = subprocess.run(
            [sys.executable, "-m", "flask", "--app", "app", *args],
            cwd=RAIZ,
            env=self.env,
            input=entrada,
            text=True,
            capture_output=True,
            timeout=20,
            check=False,
        )
        self.assertEqual(resultado.returncode, 0, "Falha na CLI " + args[0])

    def admin_cli(self):
        self.cli(
            "criar-admin",
            "--nome",
            "Gestora",
            "--email",
            "admin@example.test",
            entrada=f"{self.senha}\n{self.senha}\n",
        )

    def iniciar(self):
        log = self.enterContext(tempfile.NamedTemporaryFile(dir=self.pasta))
        processo = subprocess.Popen(
            [sys.executable, "app.py"],
            cwd=RAIZ,
            env={**self.env, "LOJA_PORT": "0"},
            stdout=log,
            stderr=log,
        )

        def parar():
            processo.terminate()
            processo.wait(timeout=10)

        self.addCleanup(parar)
        prazo = time.monotonic() + 12
        while time.monotonic() < prazo and processo.poll() is None:
            porta = re.search(
                rb"Running on http://127\.0\.0\.1:(\d+)", Path(log.name).read_bytes()
            )
            if not porta:
                time.sleep(0.04)
                continue
            self.porta = int(porta[1])
            self.anon = Cliente(self.porta)
            try:
                if self.anon.http("GET", "/health")[0] == 200:
                    return processo
            except OSError:
                pass
            time.sleep(0.04)
        diagnostico = Path(log.name).read_text(errors="replace").splitlines()
        motivo = diagnostico[-1] if diagnostico else f"código {processo.poll()}"
        self.fail(f"O servidor não iniciou pelo app.py: {motivo}")

    def sql(self, consulta, valores=()):
        with closing(sqlite3.connect(self.banco)) as db:
            return db.execute(consulta, valores).fetchall()

    def chamar(self, cliente, metodo, rota, status, dados=SEM_CORPO, **opcoes):
        recebido, corpo, _ = cliente.http(metodo, rota, dados, **opcoes)
        self.assertEqual(recebido, status, f"{metodo} {rota}")
        if status >= 400 and rota != "/health":
            self.assertEqual(set(corpo), {"erro", "sucesso"})
            self.assertFalse(corpo["sucesso"])
        elif "sucesso" in corpo:
            self.assertTrue(corpo["sucesso"])
        return corpo

    def entrar(self, email):
        cliente = Cliente(self.porta)
        resposta = self.chamar(
            cliente, "POST", "/login", 200, {"email": email, "senha": self.senha}
        )
        self.assertEqual(set(resposta["dados"]), {"id", "nome", "email", "tipo"})
        self.assertTrue(cliente.cookie and cliente.csrf)
        return cliente, resposta["dados"]["id"]

    def cadastrar(self, email):
        return self.chamar(
            self.anon,
            "POST",
            "/usuarios",
            201,
            {"email": email, "nome": "D'Ávila", "senha": self.senha},
        )["dados"]["id"]

    def preparar(self):
        self.admin_cli()
        self.iniciar()
        self.admin, _ = self.entrar("admin@example.test")
        self.cadastrar("a@example.test")
        self.cliente, self.uid = self.entrar("a@example.test")

    def produto(self, preco=10, estoque=8, nome="Produto"):
        return self.chamar(
            self.admin,
            "POST",
            "/produtos",
            201,
            {"preco": preco, "estoque": estoque, "nome": nome},
        )["dados"]["id"]

    def saldo(self, produto_id):
        return self.sql("SELECT estoque FROM produtos WHERE id=?", (produto_id,))[0][0]

    def pedido(self, produto_id, quantidade=1):
        corpo = {
            "usuario_id": self.uid,
            "itens": [{"produto_id": produto_id, "quantidade": quantidade}],
        }
        return self.chamar(self.cliente, "POST", "/pedidos", 201, corpo)["dados"][
            "pedido_id"
        ]

    def status(self, pedido_id, estado, esperado=200):
        self.chamar(
            self.admin,
            "PUT",
            f"/pedidos/{pedido_id}/status",
            esperado,
            {"status": estado},
        )
