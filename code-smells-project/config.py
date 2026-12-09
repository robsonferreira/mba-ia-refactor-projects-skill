import os
import re
from pathlib import Path
from urllib.parse import urlsplit

from flask_cors import CORS


def configurar(app):
    chave = os.environ.get("LOJA_SECRET_KEY", "")
    if len(chave) < 32:
        raise RuntimeError(
            "Configure LOJA_SECRET_KEY com pelo menos 32 caracteres aleatórios"
        )
    ambiente = os.environ.get("LOJA_ENV", "producao")
    if ambiente not in {"local", "descartavel", "producao"}:
        raise RuntimeError("LOJA_ENV inválido")
    caminho = Path(os.environ.get("LOJA_DB", "loja.db")).resolve()
    app.config.update(
        SECRET_KEY=chave,
        PORT=int(os.environ.get("LOJA_PORT", "5000")),
        MAX_CONTENT_LENGTH=1024 * 1024,
        VERSAO="1.0.0",
        DEBUG=False,
        DATABASE_URI=caminho.as_uri() + "?mode=rw",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SECURE=ambiente == "producao",
        SESSION_COOKIE_SAMESITE="Strict",
        RESET_DESCARTAVEL=ambiente == "descartavel"
        and os.environ.get("LOJA_ALLOW_RESET") == "1",
    )
    origens = [
        s.strip() for s in os.environ.get("LOJA_ORIGINS", "").split(",") if s.strip()
    ]
    if origens:
        for origem in origens:
            url = urlsplit(origem)
            if (
                url.scheme not in {"http", "https"}
                or not url.hostname
                or url.username is not None
                or url.path
                or url.query
                or url.fragment
                or "*" in origem
            ):
                raise RuntimeError("Use origens HTTP(S) exatas em LOJA_ORIGINS")
        # Flask-CORS aceita expressões regulares. Ancorar e escapar cada origem.
        CORS(
            app,
            origins=[re.compile("^" + re.escape(o) + "$") for o in origens],
            supports_credentials=True,
            expose_headers=["X-CSRF-Token"],
        )
    return caminho
