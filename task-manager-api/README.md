# Task Manager API

Na pasta do projeto, use Python 3.11 ou posterior com SQLite. Crie o ambiente, escolha o banco e cadastre uma conta administrativa. O comando de cadastro solicita a senha pelo terminal.

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL="sqlite:///tasks.db"
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
flask --app app create-admin admin@example.test
python app.py
```

O ponto de entrada prepara o esquema antes de escutar em `127.0.0.1:5000`. Configure `HOST`, `PORT` e `CORS_ORIGINS` conforme o ambiente. Mantenha uma `SECRET_KEY` estável entre processos para preservar a validade dos tokens. Para iniciar por outro servidor WSGI, prepare o banco com `flask --app app init-db`.

### Identidade e permissões

`POST /users` cria uma conta comum. Envie `name`, `email` e `password`. Em `POST /login`, envie `email` e `password` e use o campo `token` como `Authorization: Bearer <token>`. O token expira em uma hora. Alterar a senha invalida tokens anteriores. As representações públicas omitem o verificador da senha.

| Papel | Acesso |
|---|---|
| Usuário | Gerencia as próprias tarefas e os dados básicos do seu perfil. Lê as categorias e seu relatório pessoal. |
| Manager | Gerencia tarefas e categorias, lê perfis e relatórios de produtividade. |
| Admin | Pode também listar, alterar e excluir contas e atribuir papéis. A exclusão remove as tarefas do titular na mesma transação. |

O resumo semanal usa a data da transição para `done`. Uma edição posterior preserva essa data. Uma tarefa reaberta recebe nova data quando voltar a ser concluída. As tarefas antigas sem data conhecida continuam nas contagens por estado. Tags novas aceitam vírgulas dentro de cada item. As tags antigas continuam legíveis no formato original.

### Banco e validação

O endereço SQLite do exemplo abre `instance/tasks.db`, o mesmo arquivo usado pela versão anterior. Para migrar outro arquivo, configure `DATABASE_URL` com seu caminho absoluto. O boot atualiza o esquema em uma transação. Datas do SQLite e timestamps da API representam UTC e preservam o formato legado. Contas legadas com MD5 migram ao autenticar com sucesso. As senhas públicas do antigo seed são invalidadas. Um operador pode definir uma nova senha com `flask --app app reset-password EMAIL`.

Para dados fictícios, use `python seed.py /caminho/para/demo.db` com um banco vazio. O seed insere os dados em uma transação e recusa um banco já populado. As senhas de demonstração são aleatórias.

Os blueprints de `routes/` registram os endpoints. `controllers/` aplica permissões e coordena cada operação. `models/` concentra persistência, cálculo de estatísticas e estado das tarefas. Execute `python -m unittest discover -s tests -v` para testar o boot e os contratos HTTP em banco temporário.
