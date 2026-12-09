# API da Loja

A API Flask mantém catálogo, estoque, usuários, pedidos e relatório de vendas em SQLite. O ponto de entrada é `app.py`. As rotas estão em `views/routes.py`, a adaptação HTTP em `controllers/`, o ciclo das conexões em `database.py` e as regras, consultas e migração em `models/`.

## Executar localmente

Use Python com o módulo SQLite e suporte a tabelas `STRICT` e à função `json_each`. A validação usou Python 3.13.7 e SQLite 3.49.1. Na pasta do projeto, prepare o ambiente e um banco local privado.

```sh
umask 077
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
export LOJA_ENV=local
export LOJA_DB="$PWD/loja.db"
export LOJA_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
python -m flask --app app criar-admin
python app.py
```

O comando `criar-admin` pede nome, e-mail e senha no terminal. Se já houver um banco legado, siga antes o procedimento de migração abaixo. A primeira inicialização de um banco novo cria o esquema vazio. Para carregar os dez produtos de demonstração, execute `python -m flask --app app seed-demo`. A carga consulta cada nome e preserva preço e estoque existentes.

O servidor local escuta em `http://127.0.0.1:5000` com debug desligado. `LOJA_PORT` configura a porta. Em produção, use um servidor WSGI apontando para `app:app`, HTTPS, `LOJA_ENV=producao` (padrão) e um caminho absoluto em `LOJA_DB`. Forneça a mesma `LOJA_SECRET_KEY` a todos os processos por um gerenciador de segredos. Gere uma chave nova na implantação da migração. A rotação invalida sessões anteriores.

## Cadastro, login e sessão

`POST /usuarios` recebe `nome`, `email` e `senha` e cria um cliente. Espaços nas extremidades e diferenças de maiúsculas no e-mail são normalizados. Uma colisão retorna `409`. A senha é protegida com derivação adaptativa e salt individual.

Envie `email` e `senha` em JSON a `POST /login`. No sucesso, o objeto `dados` mantém `id`, `nome`, `email` e `tipo`. Conserve o cookie da sessão e o valor do cabeçalho de resposta `X-CSRF-Token`. Nas escritas autenticadas, envie ambos. Um novo login emite outro token. O exemplo usa um cliente web na mesma origem, com as credenciais do formulário e o produto escolhido pelo titular.

```js
const login = await fetch("/login", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ email, senha })
})
if (!login.ok) throw new Error("Falha no login")

const pedido = await fetch("/pedidos", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-Token": login.headers.get("X-CSRF-Token")
  },
  body: JSON.stringify({ itens: [{ produto_id, quantidade: 1 }] })
})
```

O cookie é `HttpOnly` e `SameSite=Strict`, com `Secure` em produção. Por padrão a interface usa a mesma origem. Para frontends em outra origem do mesmo site, configure `LOJA_ORIGINS` com as origens HTTP(S) exatas separadas por vírgula e use `credentials: "include"`. O acesso administrativo à CLI permite redefinir uma credencial com `python -m flask --app app redefinir-senha`, que também invalida as sessões daquela conta.

| Acesso | Operações |
|---|---|
| Público | Apresentação, saúde, catálogo ativo e busca, cadastro e login |
| Titular ou administrador | Detalhe do usuário e pedidos por usuário |
| Usuário autenticado | Criar pedido próprio. O campo opcional `usuario_id` deve coincidir com o titular |
| Administrador | Escritas do catálogo, lista de usuários, lista global de pedidos, transições e relatório de vendas |

Uma operação protegida exige sessão (`401`). Papel, titularidade ou CSRF incompatíveis retornam `403`. As consultas de usuários retornam somente `id`, `nome`, `email`, `tipo` e `criado_em`.

## Contratos de catálogo e vendas

- POST e PUT de produto usam os mesmos campos. O nome tem de 2 a 200 caracteres, o preço é um número finito não negativo e o estoque é inteiro não negativo. A descrição assume texto vazio e a categoria assume `geral`. Também são aceitas `informatica`, `moveis`, `vestuario`, `eletronicos` e `livros`.
- As coleções mantêm a resposta completa por padrão. Para paginar produtos, busca, usuários ou pedidos, use, por exemplo, `?page=2&per_page=25`. Informar qualquer um dos parâmetros ativa a paginação, com página inicial 1, tamanho padrão 50 e máximo 100. A ordem é por ID crescente. Na busca, `total` é a quantidade em `dados`. Os filtros `q`, `categoria`, `preco_min` e `preco_max` podem ser combinados e aceitam preço zero.
- Cada item exige ID de produto e quantidade inteiros positivos. A compra agrupa a baixa por produto, inclusive em linhas repetidas. Cada linha conserva o preço capturado no pedido. Produto indisponível ou item inválido retorna `400`. Estoque insuficiente retorna `409` e desfaz o pedido inteiro. Preços e totais são armazenados em centavos e enviados em reais.
- O fluxo é `pendente → aprovado → enviado → entregue`. É possível cancelar um pedido pendente ou aprovado. Cancelar repõe o estoque na mesma transação. Repetir o estado atual é idempotente. Transição incompatível retorna `409` e pedido ausente retorna `404`. Excluir produto vendido o retira do catálogo e preserva seu vínculo com os itens.
- O relatório conta os cinco estados. A receita e o denominador do ticket médio incluem pedidos aprovados, enviados e entregues. O desconto incide sobre o bruto reconhecido, pela maior faixa atingida. Acima de R$ 1.000 aplica-se 2%, acima de R$ 5.000 aplica-se 5% e acima de R$ 10.000 aplica-se 10%. Os limites são exclusivos.
- JSON malformado e campos inválidos retornam `400`. Mídia incompatível retorna `415`. `GET /health` publica apenas `status`, com `200` ou `503`. `POST /admin/query` retorna `410`. O reset retorna `404` em produção ou local. Para testes com um banco descartável dedicado, `LOJA_ENV=descartavel` **e** `LOJA_ALLOW_RESET=1` habilitam o reset com sessão administrativa e CSRF. O reset autorizado esvazia as quatro tabelas.

## Migrar um banco legado

1. Pare os processos que usam o banco. Faça uma cópia consistente com o mecanismo de backup do SQLite e restrinja o diretório, o arquivo e o backup ao operador da loja. O backup legado contém as credenciais antigas.
2. Teste primeiro sobre uma cópia. Configure `LOJA_DB` para o caminho escolhido e a chave nova. A inicialização pelo servidor ou pela CLI verifica a versão e converte o esquema legado em uma transação. IDs, sequência de IDs, datas, vínculos, papéis, status e linhas de itens são preservados. Cada preço e total histórico é convertido individualmente para o centavo mais próximo, com meio centavo arredondado para cima.
3. Se houver e-mails que coincidam após normalização ou referências órfãs, a inicialização informa as tabelas e IDs envolvidos. Confirme com o responsável os e-mails distintos e os vínculos corretos, corrija os registros no legado e execute novamente. Valores que violem as restrições interrompem a conversão e identificam o registro. Uma falha desfaz também as mudanças de esquema.
4. Senhas legadas de contas comuns passam pela derivação adaptativa. As três contas do antigo exemplo ficam com login bloqueado até que o operador verifique o titular e use `redefinir-senha`. Confira o histórico e as contagens na cópia antes de repetir o procedimento no banco da loja. A versão registrada dispensa reconversão nos reinícios.

## Reproduzir a validação

Com o ambiente Python ativo e o Ruff disponível, execute na pasta do projeto:

```sh
python -m compileall -q -f app.py config.py database.py controllers views models tests
ruff check --no-cache app.py config.py database.py controllers views models tests
python -m unittest discover -v
```

Os testes iniciam `python app.py` em loopback, usam bancos temporários e verificam respostas e dados persistidos por outra conexão. A saída agrupa os códigos observados por método e rota. Os resultados da fase 3 estão em [validation/phase3.log](validation/phase3.log).
