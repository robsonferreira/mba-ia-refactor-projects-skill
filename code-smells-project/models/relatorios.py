from decimal import ROUND_HALF_EVEN, Decimal
from typing import NamedTuple

from models.regras import TRANSICOES, reais


class Faixa(NamedTuple):
    limite_exclusivo_centavos: int
    percentual: int


FAIXAS = (Faixa(1_000_000, 10), Faixa(500_000, 5), Faixa(100_000, 2))
RECONHECIDOS = ("aprovado", "enviado", "entregue")


def vendas(db):
    contagens = dict.fromkeys(TRANSICOES, 0)
    bruto = 0
    for status, total in db.execute("SELECT status,total_centavos FROM pedidos"):
        contagens[status] += 1
        if status in RECONHECIDOS:
            bruto += total
    quantidade = sum(contagens[s] for s in RECONHECIDOS)
    percentual = next(
        (f.percentual for f in FAIXAS if bruto > f.limite_exclusivo_centavos), 0
    )
    desconto = Decimal(bruto) * percentual / 100
    ticket = Decimal(bruto) / quantidade if quantidade else Decimal(0)
    return {
        "total_pedidos": sum(contagens.values()),
        "faturamento_bruto": reais(bruto),
        "faturamento_liquido": reais(
            int((bruto - desconto).to_integral_value(rounding=ROUND_HALF_EVEN))
        ),
        "desconto_aplicavel": reais(
            int(desconto.to_integral_value(rounding=ROUND_HALF_EVEN))
        ),
        "ticket_medio": reais(int(ticket.to_integral_value(rounding=ROUND_HALF_EVEN))),
        **{f"pedidos_{s}s": n for s, n in contagens.items()},
    }
