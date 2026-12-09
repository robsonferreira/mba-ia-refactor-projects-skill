from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

MAX_INTEIRO = 2**63 - 1
CATEGORIAS = ("informatica", "moveis", "vestuario", "geral", "eletronicos", "livros")
TRANSICOES = {
    "pendente": ("aprovado", "cancelado"),
    "aprovado": ("enviado", "cancelado"),
    "enviado": ("entregue",),
    "entregue": (),
    "cancelado": (),
}


class ErroLoja(Exception):
    def __init__(self, status, mensagem):
        super().__init__(mensagem)
        self.status = status


def texto(valor, campo, permite_vazio=False):
    if (
        not isinstance(valor, str)
        or (not permite_vazio and not valor.strip())
        or "\x00" in valor
    ):
        raise ErroLoja(400, f"{campo} inválido")
    try:
        valor.encode("utf-8")
    except UnicodeEncodeError:
        raise ErroLoja(400, f"{campo} inválido") from None
    return valor


def inteiro(valor, campo, minimo=0):
    if type(valor) is not int or not minimo <= valor <= MAX_INTEIRO:
        raise ErroLoja(400, f"{campo} inválido")
    return valor


def decimal_monetario(valor):
    try:
        numero = Decimal(str(valor))
    except (InvalidOperation, ValueError):
        raise ErroLoja(400, "Valor monetário inválido") from None
    if not numero.is_finite() or numero < 0 or numero > Decimal(MAX_INTEIRO) / 100:
        raise ErroLoja(400, "Valor monetário fora da faixa")
    return numero


def centavos(valor):
    return int(
        decimal_monetario(valor).quantize(Decimal(".01"), rounding=ROUND_HALF_UP) * 100
    )


def reais(valor):
    return valor / 100


def pagina(parametros):
    if "page" not in parametros and "per_page" not in parametros:
        return -1, 0
    try:
        numero = int(parametros.get("page", "1"))
        tamanho = int(parametros.get("per_page", "50"))
    except ValueError:
        raise ErroLoja(400, "Paginação inválida") from None
    if numero < 1 or not 1 <= tamanho <= 100:
        raise ErroLoja(400, "Paginação inválida")
    return tamanho, inteiro((numero - 1) * tamanho, "Página")
