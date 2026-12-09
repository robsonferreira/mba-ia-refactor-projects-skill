import json
from collections import Counter

from database import transacao
from models.regras import MAX_INTEIRO, TRANSICOES, ErroLoja, inteiro, reais


def criar(db, titular, dados):
    if inteiro(dados.get("usuario_id", titular), "Usuário", 1) != titular:
        raise ErroLoja(403, "Pedido deve pertencer ao titular")
    itens = dados.get("itens")
    if not isinstance(itens, list) or not itens:
        raise ErroLoja(400, "Informe os itens do pedido")
    quantidades = Counter()
    linhas = []
    for item in itens:
        if not isinstance(item, dict):
            raise ErroLoja(400, "Item inválido")
        produto_id = inteiro(item.get("produto_id"), "Produto", 1)
        quantidade = inteiro(item.get("quantidade"), "Quantidade", 1)
        quantidades[produto_id] += quantidade
        linhas.append((produto_id, quantidade))

    with transacao(db):
        if not db.execute("SELECT 1 FROM usuarios WHERE id=?", (titular,)).fetchone():
            raise ErroLoja(401, "Sessão inválida")
        precos = dict(
            db.execute(
                "SELECT id,preco_centavos FROM produtos WHERE ativo=1 AND id IN (SELECT value FROM json_each(?))",
                (json.dumps(list(quantidades)),),
            )
        )
        if len(precos) != len(quantidades):
            raise ErroLoja(400, "Produto indisponível")
        total = inteiro(sum(precos[p] * q for p, q in quantidades.items()), "Total")
        pedido_id = db.execute(
            "INSERT INTO pedidos(usuario_id,total_centavos) VALUES(?,?)",
            (titular, total),
        ).lastrowid
        db.executemany(
            "INSERT INTO itens_pedido(pedido_id,produto_id,quantidade,preco_unitario_centavos) VALUES(?,?,?,?)",
            ((pedido_id, p, q, precos[p]) for p, q in linhas),
        )
        for produto_id, quantidade in quantidades.items():
            if (
                quantidade > MAX_INTEIRO
                or not db.execute(
                    "UPDATE produtos SET estoque=estoque-? WHERE id=? AND ativo=1 AND estoque>=?",
                    (quantidade, produto_id, quantidade),
                ).rowcount
            ):
                raise ErroLoja(409, "Estoque insuficiente")
    return {"pedido_id": pedido_id, "total": reais(total)}


def listar(db, limites, usuario_id=None):
    filtro, parametros = (
        ("", ()) if usuario_id is None else ("WHERE usuario_id=?", (usuario_id,))
    )
    linhas = db.execute(
        f"""
        WITH pagina AS (SELECT * FROM pedidos {filtro} ORDER BY id LIMIT ? OFFSET ?)
        SELECT p.*, i.produto_id, i.quantidade, i.preco_unitario_centavos, c.nome AS produto_nome
        FROM pagina p LEFT JOIN itens_pedido i ON i.pedido_id=p.id
        LEFT JOIN produtos c ON c.id=i.produto_id ORDER BY p.id,i.id
    """,
        (*parametros, *limites),
    )
    pedidos = []
    for linha in linhas:
        if not pedidos or pedidos[-1]["id"] != linha["id"]:
            pedido = {k: linha[k] for k in ("id", "usuario_id", "status", "criado_em")}
            pedidos.append(dict(pedido, total=reais(linha["total_centavos"]), itens=[]))
        if linha["produto_id"] is not None:
            item = {k: linha[k] for k in ("produto_id", "produto_nome", "quantidade")}
            item["preco_unitario"] = reais(linha["preco_unitario_centavos"])
            pedidos[-1]["itens"].append(item)
    return pedidos


def atualizar_status(db, pedido_id, status):
    if not isinstance(status, str) or status not in TRANSICOES:
        raise ErroLoja(400, "Status inválido")
    with transacao(db):
        atual = db.execute(
            "SELECT status FROM pedidos WHERE id=?", (pedido_id,)
        ).fetchone()
        if atual is None:
            raise ErroLoja(404, "Pedido não encontrado")
        if atual[0] == status:
            return
        if status not in TRANSICOES[atual[0]]:
            raise ErroLoja(409, "Transição de status incompatível")
        if status == "cancelado":
            for produto_id, quantidade in db.execute(
                "SELECT produto_id,quantidade FROM itens_pedido WHERE pedido_id=?",
                (pedido_id,),
            ):
                if not db.execute(
                    "UPDATE produtos SET estoque=estoque+? WHERE id=? AND estoque<=?",
                    (quantidade, produto_id, MAX_INTEIRO - quantidade),
                ).rowcount:
                    raise ErroLoja(409, "Reposição excede o limite de estoque")
        db.execute("UPDATE pedidos SET status=? WHERE id=?", (status, pedido_id))
