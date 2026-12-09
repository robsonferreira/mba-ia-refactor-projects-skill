"""Smoke HTTP de produção em loopback, sempre com dados e credenciais descartáveis."""

import argparse
import json
import os
import secrets
import signal
import socket
import ssl
import subprocess
import tempfile
import time
from contextlib import contextmanager
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPCookieProcessor, HTTPSHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def server(project, command, env):
    with tempfile.TemporaryFile() as log:
        proc = subprocess.Popen(
            command,
            cwd=ROOT / project,
            env=env,
            start_new_session=True,
            stdout=log,
            stderr=log,
        )
        try:
            yield proc
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=15)


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class Client:
    def __init__(self, base, context):
        self.base = base
        self.opener = build_opener(
            HTTPSHandler(context=context), HTTPCookieProcessor(CookieJar())
        )
        self.headers = {}

    def call(self, method, path, expected, data=None):
        payload = json.dumps(data).encode() if data is not None else None
        request = Request(
            self.base + path,
            data=payload,
            method=method,
            headers={"Content-Type": "application/json", **self.headers},
        )
        try:
            response = self.opener.open(request, timeout=5)
        except HTTPError as error:
            response = error
        with response:
            assert response.status == expected, (
                method,
                path,
                expected,
                response.status,
            )
            print(method, path, response.status)
            if csrf := response.headers.get("X-CSRF-Token"):
                self.headers["X-CSRF-Token"] = csrf
            return (
                json.load(response)
                if response.headers.get_content_type() == "application/json"
                else None
            )

    def ready(self, proc, path, expected):
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline and proc.poll() is None:
            try:
                self.call("GET", path, expected)
                return
            except (URLError, OSError):
                time.sleep(0.05)
        raise RuntimeError("Falha no boot: " + self.base)


def verify(tmp, loja_python, tasks_python):
    cert, key = tmp / "certificate.pem", tmp / "key.pem"
    subprocess.run(
        [
            "openssl",
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-days",
            "1",
            "-subj",
            "/CN=localhost",
            "-addext",
            "subjectAltName=IP:127.0.0.1",
            "-keyout",
            str(key),
            "-out",
            str(cert),
        ],
        check=True,
        capture_output=True,
    )
    context = ssl.create_default_context(cafile=str(cert))
    password = secrets.token_urlsafe(32)
    env = {
        **os.environ,
        "LOJA_DB": str(tmp / "loja.db"),
        "LOJA_SECRET_KEY": secrets.token_hex(32),
        "LOJA_ENV": "producao",
        "SECRET_KEY": secrets.token_hex(32),
        "DATABASE_URL": "sqlite:///" + str(tmp / "tasks.db"),
    }

    def gunicorn(python, port):
        return [
            python,
            "-m",
            "gunicorn",
            "--bind",
            f"127.0.0.1:{port}",
            "-w",
            "2",
            "--certfile",
            str(cert),
            "--keyfile",
            str(key),
            "app:app",
        ]

    def cli(project, python, args):
        subprocess.run(
            [python, "-m", "flask", "--app", "app", *args],
            cwd=ROOT / project,
            env=env,
            input=f"{password}\n{password}\n",
            text=True,
            check=True,
            capture_output=True,
        )

    cli(
        "code-smells-project",
        loja_python,
        ["criar-admin", "--nome", "Operador", "--email", "admin@example.test"],
    )
    port = free_port()
    store = Client(f"https://127.0.0.1:{port}", context)
    print("Loja | Gunicorn, 2 workers, HTTPS, LOJA_ENV=producao")
    with server("code-smells-project", gunicorn(loja_python, port), env) as proc:
        store.ready(proc, "/health", 200)
        store.call(
            "POST", "/login", 200, {"email": "admin@example.test", "senha": password}
        )
        product = store.call(
            "POST", "/produtos", 201, {"nome": "Produto", "preco": 20, "estoque": 3}
        )["dados"]["id"]
        order = store.call(
            "POST",
            "/pedidos",
            201,
            {"itens": [{"produto_id": product, "quantidade": 2}]},
        )["dados"]["pedido_id"]
        assert (
            store.call("GET", "/relatorios/vendas", 200)["dados"]["faturamento_bruto"]
            == 0
        )
        store.call("PUT", f"/pedidos/{order}/status", 200, {"status": "aprovado"})
        assert (
            store.call("GET", "/relatorios/vendas", 200)["dados"]["faturamento_bruto"]
            == 40
        )
        for _ in range(2):
            store.call("PUT", f"/pedidos/{order}/status", 200, {"status": "cancelado"})
        assert store.call("GET", f"/produtos/{product}", 200)["dados"]["estoque"] == 3
        assert (
            store.call("GET", "/relatorios/vendas", 200)["dados"]["faturamento_bruto"]
            == 0
        )
        store.call("POST", "/admin/reset-db", 404, {})

    port = free_port()
    lms = Client(f"http://127.0.0.1:{port}", context)
    token = secrets.token_hex(32)
    print("LMS | npm start, NODE_ENV=production, SQLite em memória")
    with server(
        "ecommerce-api-legacy",
        ["npm", "start"],
        dict(
            env,
            NODE_ENV="production",
            HOST="127.0.0.1",
            PORT=str(port),
            ADMIN_TOKEN=token,
        ),
    ) as proc:
        lms.ready(proc, "/api/admin/financial-report", 401)
        lms.call(
            "POST",
            "/api/checkout",
            200,
            {
                "usr": "Aluno",
                "eml": "aluno@example.test",
                "pwd": password,
                "c_id": 2,
                "card": "4000000000000002",
            },
        )
        lms.headers["Authorization"] = "Bearer " + token
        report = lms.call("GET", "/api/admin/financial-report", 200)
        assert next(c for c in report if c["course"] == "Docker")["revenue"] == 497
        lms.call("DELETE", "/api/users/2", 409)

    cli("task-manager-api", tasks_python, ["create-admin", "admin@example.test"])
    port = free_port()
    tasks = Client(f"https://127.0.0.1:{port}", context)
    print("Task Manager | Gunicorn, 2 workers, HTTPS")
    with server("task-manager-api", gunicorn(tasks_python, port), env) as proc:
        tasks.ready(proc, "/health", 200)
        auth = tasks.call(
            "POST", "/login", 200, {"email": "admin@example.test", "password": password}
        )
        tasks.headers["Authorization"] = "Bearer " + auth["token"]
        tid = tasks.call("POST", "/tasks", 201, {"title": "Tarefa de prova"})["id"]
        tasks.call("PUT", f"/tasks/{tid}", 200, {"status": "done"})
        assert (
            tasks.call("GET", "/reports/summary", 200)["recent_activity"][
                "tasks_completed_last_7_days"
            ]
            == 1
        )
        tasks.call("DELETE", f"/tasks/{tid}", 200)
        tasks.call("GET", f"/tasks/{tid}", 404)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--loja-python", required=True, type=os.path.abspath)
    parser.add_argument("--tasks-python", required=True, type=os.path.abspath)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        verify(Path(directory), args.loja_python, args.tasks_python)
    print("PASS — três processos iniciados e contratos de negócio conferidos.")
