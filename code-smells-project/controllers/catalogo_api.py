from flask import request

from controllers.http import corpo, protegido, sucesso
from database import get_db
from models import catalogo
from models.regras import pagina


def listar_produtos():
    return sucesso(catalogo.listar(get_db(), {}, pagina(request.args)))


def buscar_produtos():
    dados = catalogo.listar(get_db(), request.args, pagina(request.args))
    return sucesso(dados, total=len(dados))


def buscar_produto(produto_id):
    return sucesso(catalogo.obter(get_db(), produto_id))


@protegido(admin=True)
def criar_produto():
    produto_id = catalogo.salvar(get_db(), corpo())
    return sucesso({"id": produto_id}, "Produto criado", 201)


@protegido(admin=True)
def atualizar_produto(produto_id):
    catalogo.salvar(get_db(), corpo(), produto_id)
    return sucesso(mensagem="Produto atualizado")


@protegido(admin=True)
def deletar_produto(produto_id):
    catalogo.excluir(get_db(), produto_id)
    return sucesso(mensagem="Produto deletado")
