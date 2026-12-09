# Relatório de auditoria — `ecommerce-api-legacy`

A revisão estática dos três fontes em `6d1ce62` confirmou **13 achados agrupados**, incluindo os **cinco** documentados na Análise Manual do README da raiz. Os riscos mais graves são a exposição de dados de pagamento nos logs, o armazenamento inseguro de senhas e a ausência de controle de acesso a operações sobre dados de terceiros.

| CRITICAL | HIGH | MEDIUM | LOW | Total |
|---:|---:|---:|---:|---:|
| 4 | 3 | 4 | 2 | 13 |

## Fase 1 — Projeto e contrato HTTP

API de cursos em JavaScript/Node.js. O manifesto declara Express `^4.18.2` e `sqlite3` `^5.1.6`. O lockfile resolve `4.22.1` e `5.1.7`, respectivamente. `npm start` executa `src/app.js`. O `AppManager` abre um SQLite em memória, enfileira a criação e os seeds de cinco tabelas e registra as três rotas. A aplicação escuta na porta 3000. A análise incluiu o inicializador e os seeds embutidos. O manifesto define apenas o script `start`. [Ponto de entrada](https://github.com/robsonferreira/mba-ia-refactor-projects-skill/blob/6d1ce6248c3e956801010a89d8bdaab48029bf30/ecommerce-api-legacy/src/app.js#L1) · [Manifesto](https://github.com/robsonferreira/mba-ia-refactor-projects-skill/blob/6d1ce6248c3e956801010a89d8bdaab48029bf30/ecommerce-api-legacy/package.json) · [Lockfile](https://github.com/robsonferreira/mba-ia-refactor-projects-skill/blob/6d1ce6248c3e956801010a89d8bdaab48029bf30/ecommerce-api-legacy/package-lock.json)

| Método e rota | Entrada | Resposta e efeito atuais, conforme o fonte |
|---|---|---|
| `POST /api/checkout` | JSON com `usr`, `eml`, `c_id`, `card` e `pwd` opcional | `200` com `{msg: "Sucesso", enrollment_id}`. Localiza ou cria usuário e grava matrícula, pagamento e auditoria. `400` para campo obrigatório ausente ou pagamento recusado, `404` para curso ausente ou inativo e `500` em parte das falhas de banco. Uma recusa pode deixar um usuário criado. |
| `GET /api/admin/financial-report` | Sem parâmetros ou credencial | `200` com lista de `{course, revenue, students: [{student, paid}]}`. Inclui cursos sem matrícula e soma à receita apenas pagamentos `PAID`. A leitura inicial pode devolver `500`. |
| `DELETE /api/users/:id` | `id` no caminho, sem credencial | Tenta excluir apenas o usuário. Devolve `200` em texto inclusive para ID inexistente ou erro de banco. Matrículas e pagamentos associados permanecem. |

## Fase 2 — Achados

As linhas abaixo são relativas a `src/`. **Manual** identifica a correspondência exata com as linhas 18–22 do [README da raiz](../README.md#análise-manual).

| ID | Severidade | Arquivo e linhas | Evidência | Impacto | Correção proposta |
|---|---|---|---|---|---|
| F01 | CRITICAL | `utils.js:1–6`, `AppManager.js:43–48` | Credenciais fixas no fonte. O checkout registra o cartão completo e a chave antes de decidir o pagamento. **Manual L18.** | Repositório e logs expõem dados sensíveis, inclusive em recusas. | Remover credenciais embutidas e registrar somente identificador e resultado da operação. |
| F02 | CRITICAL | `AppManager.js:18,66–71`, `utils.js:17–23` | Seed com senha em claro, senha padrão no cadastro e verificador obtido repetindo os mesmos dois caracteres de Base64. | Senhas distintas geram o mesmo verificador. As 10 mil iterações também ocupam o processo. | Exigir senha no cadastro, usar `scrypt` com salt individual e gerar o seed pelo mesmo mecanismo. Exigir redefinição para verificadores legados. |
| F03 | CRITICAL | `app.js:5–10`, `AppManager.js:40–43,66–80,131–136` | O checkout aceita o e-mail como identidade de uma conta existente. Relatório e exclusão estão abertos. | Um terceiro pode atribuir matrículas a outro usuário, ler nomes e valores ou apagar contas. | Verificar a identidade no checkout de conta existente e exigir autorização administrativa no relatório e na exclusão. |
| F04 | CRITICAL | `AppManager.js:4–25,28–137` | Uma classe cria conexão, esquema e seeds, registra rotas, decide pagamentos, executa SQL e monta respostas. | Alterar uma regra de matrícula exige mexer no componente que também controla HTTP e persistência. | Separar composição, rotas, controllers e models. Isolar a decisão de pagamento para testá-la. |
| F05 | HIGH | `AppManager.js:12–16,40–75` | Cadastro, matrícula, pagamento e auditoria são escritas independentes. O e-mail consultado antes do cadastro não tem `UNIQUE`. | Recusa pode criar conta, falha pode deixar matrícula sem pagamento e cadastros concorrentes podem duplicar identidade. | Garantir unicidade do e-mail e executar as escritas do checkout numa transação isolada, com rollback integral. |
| F06 | HIGH | `AppManager.js:12–16,131–136` | O esquema não declara chaves estrangeiras e o `DELETE` remove o usuário mesmo com matrículas. | O histórico financeiro perde o vínculo com o titular. | Ativar e declarar as chaves estrangeiras. Preservar o histórico recusando exclusão de usuário com matrícula. |
| F07 | HIGH | `utils.js:9–15,25`, `AppManager.js:57–60` | Cada checkout grava o último curso por usuário em um cache global exportado, sem leitor, expiração ou remoção. | A memória cresce com o número de usuários e retém dados após a exclusão. | Remover o cache e sua escrita no checkout. |
| F08 | MEDIUM | `AppManager.js:83–121` | O relatório faz uma consulta inicial, uma por curso e duas por matrícula. **Manual L19.** O campo `paid` também usa o valor de qualquer pagamento encontrado, mesmo com status diferente de `PAID`. | O custo cresce com o histórico. O valor por aluno pode divergir do critério da receita. | Consultar em conjunto com `LEFT JOIN`, incluir cursos vazios e aplicar o critério `PAID` aos dois valores. |
| F09 | MEDIUM | `app.js:8–12`, `AppManager.js:10–22,37–41,57–60,92–114,131–136` | O boot abre a porta sem confirmar o seed. Erro na busca do curso vira `404`. Auditoria, consultas internas do relatório e exclusão ignoram erros. O `DELETE` tampouco verifica linhas afetadas. **Manual L20.** | Há sucesso falso, relatório incorreto ou exceção ao acessar `enrollments.length`. | Aguardar o banco no boot, propagar falhas, devolver `500` em erro interno e distinguir recurso ausente por resultado ou contagem de linhas. |
| F10 | MEDIUM | `AppManager.js:28–46,66–69,131–133` | O checkout verifica apenas se os campos têm valor. Um cartão numérico alcança `startsWith` em callback assíncrono. O ID de exclusão também carece de validação. | Entrada inválida pode interromper o processo ou produzir resposta enganosa. | Validar tipos, e-mail, senha de cadastro e IDs inteiros positivos antes do SQL. Devolver `400` para entrada inválida. |
| F11 | MEDIUM | `AppManager.js:43–54` | O prefixo do cartão decide sozinho se o sistema grava `PAID`. | O relatório contabiliza uma aprovação simulada como receita. | Tornar a simulação explícita e injetável. Em operação com cobrança real, gravar `PAID` somente após confirmação do provedor. |
| F12 | LOW | `AppManager.js:29–35` | `u`, `e`, `p`, `cid` e `cc` ocultam o significado dos campos. **Manual L21.** | É fácil confundir dados pessoais, credenciais e dados de cobrança ao alterar o fluxo. | Manter as chaves públicas do JSON e usar nomes descritivos internamente. |
| F13 | LOW | `utils.js:1–6,10,25`, `AppManager.js:2,108–110` | `totalRevenue` é exportado e importado, permanece zero e não participa do cálculo. Há opções de configuração sem consumidor. **Manual L22.** | O código sugere uma segunda fonte de receita e dependências inexistentes. | Remover o total, o import e as opções sem uso. |

## Mudanças de contrato para aprovação

| Operação | Comportamento proposto |
|---|---|
| Checkout | Preservar as chaves públicas e o `200` de sucesso. Exigir `pwd` para conta nova (`400` se ausente) e comprovação de identidade para conta existente (`401` se inválida ou ausente). Preservar `400` na recusa e `404` para curso ausente ou inativo. Recusas e falhas devem deixar as quatro tabelas de escrita intactas. |
| Relatório | Exigir autenticação (`401`) e permissão administrativa (`403`). Para administrador, preservar o formato e os cursos vazios. Erro em qualquer leitura deve devolver `500`. |
| Exclusão | Exigir a mesma autorização administrativa. Proposta de preservação do histórico financeiro: `400` para ID inválido, `404` para usuário ausente, `409` para usuário com matrícula e `204` para exclusão concluída. |

A validação da fase 3 deve iniciar a aplicação pelo `npm start` com SQLite descartável, encadear checkout e relatório, conferir as quatro tabelas após recusa e falha de escrita, testar cadastro concorrente e verificar que os logs omitem cartão e chave. Para as rotas administrativas, deve exercitar acesso anônimo, sem permissão e autorizado, além de conferir o histórico após tentativa de exclusão.

A auditoria foi somente de leitura. A skill `refactor-arch` exige confirmação explícita antes de salvar o relatório e iniciar a refatoração. **Você aprova a fase 3 com as mudanças de contrato propostas?**
