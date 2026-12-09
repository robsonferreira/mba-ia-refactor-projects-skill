from flask import current_app, request, session

from controllers.http import corpo, protegido, sucesso
from database import get_db
from models import pedidos, relatorios
from models.regras import pagina


@protegido
def criar_pedido():
    pedido = pedidos.criar(get_db(), session["uid"], corpo())
    current_app.logger.info("Pedido criado pedido_id=%d", pedido["pedido_id"])
    return sucesso(pedido, "Pedido criado com sucesso", 201)


@protegido(titular=True)
def listar_pedidos_usuario(usuario_id):
    return sucesso(pedidos.listar(get_db(), pagina(request.args), usuario_id))


@protegido(admin=True)
def listar_todos_pedidos():
    return sucesso(pedidos.listar(get_db(), pagina(request.args)))


@protegido(admin=True)
def atualizar_status_pedido(pedido_id):
    pedidos.atualizar_status(get_db(), pedido_id, corpo().get("status"))
    return sucesso(mensagem="Status atualizado")


@protegido(admin=True)
def relatorio_vendas():
    return sucesso(relatorios.vendas(get_db()))
