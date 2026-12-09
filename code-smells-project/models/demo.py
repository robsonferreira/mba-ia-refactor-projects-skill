from database import transacao

PRODUTOS = (
    ("Notebook Gamer", "Notebook potente para jogos", 599999, 10, "informatica"),
    ("Mouse Wireless", "Mouse sem fio ergonômico", 8990, 50, "informatica"),
    ("Teclado Mecânico", "Teclado mecânico RGB", 29990, 30, "informatica"),
    ("Monitor 27''", "Monitor 27 polegadas 144hz", 189990, 15, "informatica"),
    ("Headset Gamer", "Headset com microfone", 19990, 25, "informatica"),
    ("Cadeira Gamer", "Cadeira ergonômica", 129990, 8, "moveis"),
    ("Webcam HD", "Webcam 1080p", 24990, 20, "informatica"),
    ("Hub USB", "Hub USB 3.0 7 portas", 7990, 40, "informatica"),
    ("SSD 1TB", "SSD NVMe 1TB", 44990, 35, "informatica"),
    ("Camiseta Dev", "Camiseta estampa código", 5990, 100, "vestuario"),
)


def carregar(db):
    with transacao(db):
        db.executemany(
            """INSERT INTO produtos(nome,descricao,preco_centavos,estoque,categoria)
               SELECT ?,?,?,?,? WHERE NOT EXISTS (SELECT 1 FROM produtos WHERE nome=?)""",
            ((*produto, produto[0]) for produto in PRODUTOS),
        )
