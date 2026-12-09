from flask import Blueprint

from controllers import catalogo_api, contas, operacoes, vendas

api = Blueprint("loja", __name__)
ROTAS = (
    ("GET", "/", operacoes.index),
    ("GET", "/produtos", catalogo_api.listar_produtos),
    ("GET", "/produtos/busca", catalogo_api.buscar_produtos),
    ("GET", "/produtos/<int:produto_id>", catalogo_api.buscar_produto),
    ("POST", "/produtos", catalogo_api.criar_produto),
    ("PUT", "/produtos/<int:produto_id>", catalogo_api.atualizar_produto),
    ("DELETE", "/produtos/<int:produto_id>", catalogo_api.deletar_produto),
    ("GET", "/usuarios", contas.listar_usuarios),
    ("GET", "/usuarios/<int:usuario_id>", contas.buscar_usuario),
    ("POST", "/usuarios", contas.criar_usuario),
    ("POST", "/login", contas.login),
    ("POST", "/pedidos", vendas.criar_pedido),
    ("GET", "/pedidos", vendas.listar_todos_pedidos),
    ("GET", "/pedidos/usuario/<int:usuario_id>", vendas.listar_pedidos_usuario),
    ("PUT", "/pedidos/<int:pedido_id>/status", vendas.atualizar_status_pedido),
    ("GET", "/relatorios/vendas", vendas.relatorio_vendas),
    ("GET", "/health", operacoes.health_check),
    ("POST", "/admin/reset-db", operacoes.reset_database),
    ("POST", "/admin/query", operacoes.executar_query),
)
for metodo, rota, controller in ROTAS:
    api.add_url_rule(rota, view_func=controller, methods=[metodo])
