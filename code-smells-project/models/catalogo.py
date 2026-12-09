from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal

from database import transacao
from models.regras import (
    CATEGORIAS,
    ErroLoja,
    centavos,
    decimal_monetario,
    inteiro,
    reais,
    texto,
)


def campos(dados):
    nome = texto(dados.get("nome"), "Nome")
    descricao = texto(dados.get("descricao", ""), "Descrição", permite_vazio=True)
    categoria = dados.get("categoria", "geral")
    if not 2 <= len(nome) <= 200 or categoria not in CATEGORIAS:
        raise ErroLoja(400, "Nome, descrição ou categoria inválida")
    preco = dados.get("preco")
    if type(preco) not in (int, float, Decimal):
        raise ErroLoja(400, "Preço inválido")
    return (
        nome,
        descricao,
        centavos(preco),
        inteiro(dados.get("estoque"), "Estoque"),
        categoria,
    )


def salvar(db, dados, produto_id=None):
    valores = campos(dados)
    with transacao(db):
        if produto_id is None:
            return db.execute(
                "INSERT INTO produtos(nome,descricao,preco_centavos,estoque,categoria) VALUES(?,?,?,?,?)",
                valores,
            ).lastrowid
        if not db.execute(
            "UPDATE produtos SET nome=?,descricao=?,preco_centavos=?,estoque=?,categoria=? WHERE id=? AND ativo=1",
            (*valores, produto_id),
        ).rowcount:
            raise ErroLoja(404, "Produto não encontrado")


def excluir(db, produto_id):
    with transacao(db):
        obter(db, produto_id)
        vendido = db.execute(
            "SELECT 1 FROM itens_pedido WHERE produto_id=? LIMIT 1", (produto_id,)
        ).fetchone()
        if vendido:
            db.execute("UPDATE produtos SET ativo=0 WHERE id=?", (produto_id,))
        else:
            db.execute("DELETE FROM produtos WHERE id=?", (produto_id,))


def produto(linha):
    dados = dict(linha)
    dados["preco"] = reais(dados.pop("preco_centavos"))
    return dados


def obter(db, produto_id):
    linha = db.execute(
        "SELECT * FROM produtos WHERE ativo=1 AND id=?", (produto_id,)
    ).fetchone()
    if not linha:
        raise ErroLoja(404, "Produto não encontrado")
    return produto(linha)


def listar(db, filtros, limites):
    clausulas = ["ativo=1"]
    valores = []
    if termo := filtros.get("q"):
        clausulas.append("(nome LIKE ? OR descricao LIKE ?)")
        valores.extend([f"%{termo}%"] * 2)
    if categoria := filtros.get("categoria"):
        clausulas.append("categoria=?")
        valores.append(categoria)
    minimo = decimal_monetario(filtros["preco_min"]) if "preco_min" in filtros else None
    maximo = decimal_monetario(filtros["preco_max"]) if "preco_max" in filtros else None
    if minimo is not None and maximo is not None and minimo > maximo:
        raise ErroLoja(400, "Intervalo de preço invertido")
    if minimo is not None:
        clausulas.append("preco_centavos>=?")
        valores.append(
            int(minimo.quantize(Decimal(".01"), rounding=ROUND_CEILING) * 100)
        )
    if maximo is not None:
        clausulas.append("preco_centavos<=?")
        valores.append(int(maximo.quantize(Decimal(".01"), rounding=ROUND_FLOOR) * 100))
    sql = (
        "SELECT * FROM produtos WHERE "
        + " AND ".join(clausulas)
        + " ORDER BY id LIMIT ? OFFSET ?"
    )
    return [produto(r) for r in db.execute(sql, (*valores, *limites))]
