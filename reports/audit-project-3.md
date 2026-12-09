# Relatório de auditoria — `task-manager-api`

**A API permite alterar contas e excluir usuários com todas as suas tarefas sem autenticação.** O login devolve um token previsível, e quatro operações devolvem o hash da senha. As cinco observações da Análise Manual do README da raiz foram confirmadas nos fontes.

**Revisão e escopo.** `6d1ce62`, com 15 arquivos Python próprios inspecionados, incluindo quatro `__init__.py` e `seed.py`. O projeto não contém arquivos de teste. A análise foi estática, sem subagentes, edição, instalação ou execução da aplicação.

**Arquitetura observada.** `python app.py` configura SQLite (`tasks.db`), registra três blueprints e cria o esquema. O manifesto fixa Flask 3.0.0, Flask-SQLAlchemy 3.1.1 e Flask-CORS 4.0.0, sem fixar a versão de Python. Os modelos representam tarefas, usuários e categorias. Em `GET /tasks`, a rota consulta o ORM, calcula atraso e monta o JSON. Em `POST /tasks`, a rota valida os dados, resolve vínculos, grava e serializa a tarefa. O serviço SMTP existe, mas nenhuma rota o chama. [Ponto de entrada](https://github.com/robsonferreira/mba-ia-refactor-projects-skill/blob/6d1ce6248c3e956801010a89d8bdaab48029bf30/task-manager-api/app.py#L9) · [Manifesto](https://github.com/robsonferreira/mba-ia-refactor-projects-skill/blob/6d1ce6248c3e956801010a89d8bdaab48029bf30/task-manager-api/requirements.txt)

| CRITICAL | HIGH | MEDIUM | LOW | Total agrupado |
|---:|---:|---:|---:|---:|
| 3 | 3 | 7 | 2 | 15 |

## Achados confirmados

| ID | Severidade | Arquivo e linhas | Evidência | Impacto | Correção proposta |
|---|---|---|---|---|---|
| F01 | CRITICAL | `models/user.py:16–32`, `routes/user_routes.py:33–40,85–86,127–129,207–211` | `password` contém MD5 sem salt e sai no detalhe, criação, atualização e login. A listagem monta outra representação. | Expõe o verificador e facilita a descoberta de senhas. | Omitir o campo em toda resposta, usar hash adaptativo com salt e migrar contas existentes por redefinição ou rehash no login válido. |
| F02 | CRITICAL | `routes/user_routes.py:42–86,92–151,185–211`, `app.py:15–20` | O login gera token derivado do ID. As rotas não verificam identidade. Cadastro e edição aceitam `role`, e a exclusão remove também as tarefas do usuário. | Qualquer cliente pode assumir controle de contas, ler dados alheios ou apagá-los. | Emitir e verificar token com expiração, aplicar autorização por recurso e reservar operações administrativas a papéis autorizados. |
| F03 | CRITICAL | `app.py:11–15`, `services/notification_service.py:7–19`, `seed.py:16–35` | Chave Flask, credencial SMTP e senhas de exemplo, inclusive de administrador, estão nos fontes. | Quem recebe o código conhece esses valores, com impacto onde forem usados. | Externalizar segredos, substituir os valores em uso e isolar as credenciais de demonstração. |
| F04 | HIGH | `app.py:11–16,30–34` | Importar a aplicação cria o esquema no banco configurado. A execução direta habilita debug em todas as interfaces e aplica CORS sem restringir origens. | O boot pode alterar o banco durante uma importação e expor diagnóstico de desenvolvimento pela rede. | Configurar banco e origens por ambiente, separar criação do esquema e desabilitar debug por padrão. |
| F05 | HIGH | `seed.py:8–37,63,78–92` | O seed apaga as três tabelas, confirma a exclusão e grava a reposição em etapas. | Uma falha deixa o banco vazio ou parcialmente repovoado. | Usar banco de demonstração explícito e uma transação para toda a reposição. |
| F06 | HIGH | `routes/task_routes.py:85–154,156–223`, `routes/report_routes.py:12–101,157–223` | Handlers concentram validação, regras, consultas, transação e JSON. O blueprint de relatórios também altera categorias. | Mudar uma regra exige revisar vários caminhos HTTP e dificulta testar o domínio isoladamente. | Manter os modelos e blueprints, separar categorias e extrair regras, consultas de relatório e representação JSON. |
| F07 | MEDIUM | `routes/report_routes.py:15–67,157–165`, `routes/task_routes.py:14–59,273–288`, `routes/user_routes.py:12–24` | O resumo consulta tarefas por usuário, categorias fazem uma contagem por item, usuários carregam `tasks` para contar e tarefas buscam vínculos no laço. Estatísticas carregam tarefas inteiras. | Consultas e memória crescem com o volume. | Agregar no banco, carregar vínculos em lote e preservar usuários e categorias com zero tarefas. |
| F08 | MEDIUM | `routes/task_routes.py:92–144,166–213,240–266`, `routes/user_routes.py:98–125`, `routes/report_routes.py:169–205`, `models/task.py:34–35` | Filtros usam `int()` sem tratamento. Tipos inesperados chegam a `len`, comparações e `join`. IDs zero pulam a verificação de vínculo. Tags com vírgula mudam de conteúdo na ida e volta. | Entradas inválidas podem gerar 500, vínculos inconsistentes ou perda de informação. | Validar corpo, tipos, limites e vínculos antes da mutação. Preservar a lista de tags e a leitura dos dados legados. |
| F09 | MEDIUM | `routes/task_routes.py:61–63,146–154`, `routes/user_routes.py:67–90`, `routes/report_routes.py:182–188` | Capturas amplas ocultam a causa. O cadastro verifica e-mail antes do commit, mas uma colisão concorrente na restrição única cai em 500. | O mesmo conflito pode produzir 409 ou 500 e dificultar o diagnóstico. | Tratar a restrição única com rollback e 409. Registrar falhas inesperadas com contexto, sem dados sensíveis. |
| F10 | MEDIUM | `routes/report_routes.py:45–51,94–97`, `routes/task_routes.py:209–220` | “Concluídas nos últimos sete dias” usa `updated_at`. Editar hoje o título de uma tarefa concluída há meses renova essa data. | O relatório atribui conclusões ao período errado. | Registrar a transição para `done` e definir como representar o histórico cuja data de conclusão é desconhecida. |
| F11 | MEDIUM | `services/notification_service.py:5–6,12–36,38–48` | O serviço ignora a falha de envio, registra a atribuição em lista local e só fecha a conexão no caminho de sucesso. | Se usado, pode registrar envio malsucedido e perder o histórico ao reiniciar. | Fechar o SMTP em todos os caminhos e registrar o resultado real. Testar com transporte simulado. |
| F12 | MEDIUM | `requirements.txt:2`, `routes/task_routes.py:65–68`, `routes/user_routes.py:27–31`, `routes/report_routes.py:103–107` | As buscas por chave usam `Query.get()`, legado no SQLAlchemy 2.x. Flask-SQLAlchemy 3.1 elevou o mínimo para 2.0.16. | As rotas dependem de uma interface obsoleta. | Usar `db.session.get(Modelo, id)` e preservar o tratamento de ausência e o JSON 404. [Flask-SQLAlchemy](https://flask-sqlalchemy.palletsprojects.com/en/stable/changes/#version-3-1-0) · [SQLAlchemy](https://docs.sqlalchemy.org/en/20/orm/queryguide/query.html#sqlalchemy.orm.Query.get) |
| F13 | MEDIUM | `models/task.py:15–17,50–53`, `routes/task_routes.py:134–138,215`, `app.py:22–24` | O domínio usa UTC sem fuso e o health usa hora local sem fuso. `utcnow()` está obsoleto desde Python 3.12, cuja adoção pelo projeto não está declarada. | A referência temporal fica ambígua, e uma troca direta pode quebrar comparações com datas antigas do SQLite. | Normalizar UTC na fronteira de persistência, compatibilizar dados antigos e testar o formato HTTP. [Documentação do Python](https://docs.python.org/3/library/datetime.html#datetime.datetime.utcnow) |
| F14 | LOW | `routes/task_routes.py:30–39,71–80,96–113,166–183`, `models/task.py:38–60`, `utils/helpers.py:57–116` | Limites de título, estados, prioridade e cálculo de atraso aparecem em vários lugares, inclusive em helpers que as rotas não usam. | Criação, atualização e relatórios podem aplicar políticas diferentes. | Definir cada regra uma vez e cobrir seus limites e estados terminais. |
| F15 | LOW | `app.py:7`, `routes/task_routes.py:7`, `routes/report_routes.py:7–8`, `utils/helpers.py:1–7` | `app.py` importa `os`, `sys` e `json` sem uso. Outros módulos também importam símbolos ociosos. | Os imports dificultam identificar as dependências reais. | Remover os imports sem uso e verificar com lint. |

**Correspondência com a Análise Manual.** Na ordem das cinco linhas de `task-manager-api` no README da raiz, o verificador MD5 exposto corresponde a **F01**, a consulta por usuário a **F07**, os filtros numéricos a **F08**, os limites duplicados do título a **F14** e os imports de `app.py` a **F15**. As cinco severidades coincidem. [Análise Manual, linhas 23–27](../README.md#análise-manual)

## Inventário do contrato HTTP atual

São **22 pares método/rota explícitos**. Na tabela, `{id}` é inteiro, os corpos de escrita são JSON e `PUT` aceita campos parciais. Os códigos refletem o que os fontes implementam. As falhas de entrada que hoje escapam como 500 estão em F08 e F09.

| Método e caminho | Entrada, retorno e efeito |
|---|---|
| `GET /` · `GET /health` | 200 com mensagem e versão, ou status e timestamp, respectivamente. |
| `GET /tasks` · `GET /tasks/{id}` | 200 com lista ou tarefa. Ambos calculam `overdue`. Só a lista acrescenta nomes de usuário e categoria. Detalhe ausente → 404. |
| `POST /tasks` · `PUT /tasks/{id}` | `title` obrigatório na criação, com 3–200 caracteres. Aceita `description`, `status`, `priority`, `user_id`, `category_id`, `due_date` (`YYYY-MM-DD`) e `tags`. Grava e devolve tarefa, 201/200. Validação → 400, recurso ou vínculo ausente → 404. |
| `DELETE /tasks/{id}` | Exclui tarefa e devolve mensagem, 200. Ausente → 404. |
| `GET /tasks/search` · `GET /tasks/stats` | Busca por `q`, `status`, `priority`, `user_id` e devolve lista, 200. Estatísticas devolvem totais, atrasos e taxa de conclusão, 200. |
| `GET /users` · `GET /users/{id}` · `GET /users/{id}/tasks` | 200 com usuários e contagem, usuário e tarefas, ou lista reduzida de tarefas com atraso, respectivamente. Nas rotas por ID, usuário ausente → 404. |
| `POST /users` · `PUT /users/{id}` | Criação exige `name`, `email`, `password` e aceita `role`. Edição aceita também `active`. Grava e devolve usuário, 201/200. Validação → 400, ausente na edição → 404, e-mail duplicado → 409 no caminho previsto. |
| `DELETE /users/{id}` | Exclui usuário **e suas tarefas** no mesmo commit. Mensagem 200 ou 404. |
| `POST /login` | Recebe `email`, `password`. Sucesso → 200 com mensagem, usuário e token. Campos ausentes → 400, credenciais inválidas → 401, conta inativa com credenciais válidas → 403. |
| `GET /reports/summary` · `GET /reports/user/{id}` | 200 com resumo global ou identificação e estatísticas do usuário. Usuário ausente → 404. |
| `GET /categories` · `POST /categories` | Lista com `task_count`, 200. Criação exige `name`, aceita `description` e `color`, grava e devolve categoria, 201. Corpo ou nome ausente → 400. |
| `PUT /categories/{id}` · `DELETE /categories/{id}` | Atualiza `name`, `description`, `color` e devolve categoria, ou exclui e devolve mensagem, 200. Ausente → 404. O vínculo de categoria da tarefa é anulável. |

## Mudanças de contrato para aprovação

- **Identidade e acesso.** Manter `/`, `/health`, login e cadastro básico públicos. O cadastro público cria apenas `user`. Login mantém a chave `token`, agora com credencial verificável e expiração. Para as demais rotas, propor **401** por credencial ausente ou inválida e **403** por permissão insuficiente. Restringir dados e tarefas ao escopo autorizado e reservar gestão de contas, papéis, categorias e relatórios globais a papéis explicitamente autorizados. A exclusão autorizada de usuário conserva seu efeito sobre as tarefas.
- **Dados e erros.** Retirar `password` de todas as respostas. Manter o campo como entrada de cadastro, troca de senha e login. Responder **400** para corpo, filtro ou tipo inválido, **404** para vínculo inexistente e **409** para duplicidade de e-mail, inclusive sob concorrência.
- **Relatórios.** Manter as chaves JSON e contar conclusões pela transição efetiva. Para tarefas legadas sem data de conclusão confiável, a proposta é excluí-las apenas da métrica temporal e mantê-las nos totais por estado.

**Validação proposta para a fase 3.** Iniciar pelo ponto de entrada real com SQLite descartável e SMTP simulado. Exercitar os 22 pares, verificando status, JSON e releitura após escrita ou exclusão. Cobrir acesso entre usuários, migração de senhas, duplicidade concorrente, datas legadas, contagem de consultas e rollback do seed. O destino de relatório indicado pelo README é `reports/audit-project-3.md`.

**Você aprova a execução da fase 3 com essas mudanças de contrato?**
