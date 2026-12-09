# Refatoração arquitetural com a skill `refactor-arch`

Este repositório acompanha a auditoria de três APIs legadas pelo OpenAI Codex. As fases 1 e 2 produziram um inventário HTTP e um relatório por projeto. A fase 3 começa após a revisão e a aprovação das mudanças propostas.

Os resultados abaixo usam os fontes da revisão `6d1ce62`. [Enunciado original e critérios de aceite](https://github.com/robsonferreira/mba-ia-refactor-projects-skill/blob/6d1ce6248c3e956801010a89d8bdaab48029bf30/README.md)

## Análise Manual

A numeração das linhas abaixo corresponde à revisão inicial `6d1ce62`. Para consultar o trecho depois da refatoração, use `git show 6d1ce62:caminho/do/arquivo | nl -ba`. Cada caminho na tabela é relativo ao diretório do projeto.

| Projeto | Severidade | Arquivo e linhas | Problema e impacto |
|---|---|---|---|
| code-smells-project | CRITICAL | `models.py:72-87` | A listagem de usuários serializa a senha armazenada. Qualquer consumidor dessa resposta recebe uma credencial. |
| code-smells-project | MEDIUM | `models.py:187-193` | A listagem consulta itens por pedido e produtos por item. O volume de consultas cresce com o resultado. |
| code-smells-project | MEDIUM | `controllers.py:118-126` | Um preço inválido na busca cai no tratamento genérico e retorna 500 para um erro de entrada. |
| code-smells-project | LOW | `models.py:256-262` | Faixas e percentuais de desconto aparecem como literais. A regra comercial fica difícil de conferir. |
| code-smells-project | LOW | `controllers.py:208-210` | O log anuncia envios de mensagens sem que o sistema os tenha realizado. Isso prejudica o diagnóstico de um pedido. |
| ecommerce-api-legacy | CRITICAL | `src/AppManager.js:43-46` | O checkout escreve os dados de cartão e a chave do gateway no log. Os operadores do log passam a ter acesso a dados de pagamento. |
| ecommerce-api-legacy | MEDIUM | `src/AppManager.js:89-106` | O relatório financeiro busca matrículas por curso e depois aluno e pagamento por matrícula. O custo da leitura cresce com o histórico. |
| ecommerce-api-legacy | MEDIUM | `src/AppManager.js:131-136` | A exclusão ignora o erro do banco e devolve sucesso mesmo se a operação falhar. |
| ecommerce-api-legacy | LOW | `src/AppManager.js:29-35` | Variáveis como `u`, `e` e `p` dificultam distinguir os campos do checkout. As chaves públicas podem ser mantidas com aliases internos descritivos. |
| ecommerce-api-legacy | LOW | `src/utils.js:10,25` | O módulo exporta um total de receita inicializado em zero e nunca atualizado. A exportação sugere uma segunda fonte de receita, embora o relatório calcule o valor por outro caminho. |
| task-manager-api | CRITICAL | `models/user.py:16-32` | A representação pública do usuário inclui o verificador de senha, gerado com MD5 sem salt. A resposta expõe material que facilita a descoberta de senhas. |
| task-manager-api | MEDIUM | `routes/report_routes.py:53-57` | O relatório faz uma consulta de tarefas por usuário para obter totais. Cada usuário adicional exige outra ida ao banco. |
| task-manager-api | MEDIUM | `routes/task_routes.py:260-264` | Os filtros numéricos são convertidos sem tratamento. Um valor inválido interrompe a busca. |
| task-manager-api | LOW | `routes/task_routes.py:96-100,166-170` | Os limites de tamanho do título são repetidos na criação e na atualização, o que facilita divergências. |
| task-manager-api | LOW | `app.py:7` | O ponto de entrada importa três módulos sem uso junto com o módulo de data. Isso dificulta identificar suas dependências reais. |

## Construção da Skill

O `SKILL.md` coordena três decisões. Primeiro identifica o projeto e inventaria o contrato HTTP. Em seguida confronta o código com o catálogo, apresenta os achados e pede aprovação. Com o escopo aprovado, a terceira fase reorganiza as responsabilidades em MVC e exercita as rotas originais. As três APIs receberam cópias da mesma skill em `.agents/skills/refactor-arch/`. [Instruções da skill](code-smells-project/.agents/skills/refactor-arch/SKILL.md)

| Referência | Decisão de design |
|---|---|
| [Análise de projeto](code-smells-project/.agents/skills/refactor-arch/references/analise.md) | Cruzar manifesto, imports, ponto de entrada e esquema. Seguir uma leitura e uma escrita até o banco para descobrir quem toma cada decisão. |
| [Catálogo](code-smells-project/.agents/skills/refactor-arch/references/catalogo.md) | Usar sinais observáveis e graduar o impacto. Um acesso dentro de um laço, por exemplo, só caracteriza N+1 se causar consultas adicionais. |
| [Modelo de relatório](code-smells-project/.agents/skills/refactor-arch/references/relatorio.md) | Registrar revisão, inventário, contagem, local, evidência, impacto e correção. Assim é possível voltar ao código e decidir sobre cada mudança de contrato. |
| [Regras de MVC](code-smells-project/.agents/skills/refactor-arch/references/mvc.md) | Definir limites entre roteamento, coordenação, domínio e persistência. A implementação pode aproveitar um blueprint Flask ou um router Express. |
| [Playbook](code-smells-project/.agents/skills/refactor-arch/references/playbook.md) | Ligar cada padrão a um exemplo antes/depois e a uma verificação de comportamento. O agente adapta o exemplo ao driver, ORM e ciclo de vida da requisição. |

O catálogo cobre 12 padrões. A severidade final depende do trecho e do efeito confirmado.

| Severidade típica | Padrões incluídos | Por que procurá-los |
|---|---|---|
| CRITICAL | Exposição de segredo, SQL arbitrário ou concatenado, armazenamento inseguro de senha, God Class | Os três primeiros comprometem dados ou credenciais. Uma God Class reúne responsabilidades a ponto de acoplar alterações no HTTP, no domínio e no banco. |
| HIGH | Escrita parcial, estado mutável compartilhado | Um checkout incompleto pode deixar uma matrícula sem pagamento. Uma conexão compartilhada pode misturar transações de requisições diferentes. |
| MEDIUM | N+1, entrada sem validação, tratamento de erro inconsistente, API obsoleta | Esses padrões encarecem leituras, produzem respostas incorretas ou dificultam atualizar dependências. |
| LOW | Literais de negócio sem nome, nomenclatura ou código morto | Limites sem significado explícito e símbolos sem uso dificultam conferir regras e identificar dependências reais. |

Um desafio foi reconhecer o mesmo problema em formas distintas. O Express encadeia callbacks com SQL explícito. No Task Manager, acessar uma relação do ORM também pode disparar uma consulta. Seguir o fluxo até o banco permitiu identificar os dois casos. Outro desafio foi a primeira auditoria da loja cobrir quatro das cinco observações manuais. O catálogo passou a incluir faixas de negócio escritas uma única vez, e o roteiro passou a exigir a conferência de cada observação manual contra os fontes.

## Resultados

Cada relatório registra os arquivos e as linhas na revisão auditada, os efeitos, as propostas de correção e o pedido de confirmação. As contagens agrupam ocorrências que compartilham a mesma causa.

| Projeto e relatório | Stack detectada | Fontes | Pares método/rota | CRITICAL | HIGH | MEDIUM | LOW | Total |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| [1 · Loja](reports/audit-project-1.md) | Python, Flask 3.1.1, SQLite | 4 | 19 | 6 | 8 | 8 | 4 | 26 |
| [2 · LMS](reports/audit-project-2.md) | Node.js, Express 4.22.1, SQLite | 3 | 3 | 4 | 3 | 4 | 2 | 13 |
| [3 · Task Manager](reports/audit-project-3.md) | Python, Flask 3.0.0, Flask-SQLAlchemy 3.1.1, SQLite | 15 | 22 | 3 | 3 | 7 | 2 | 15 |

As versões Flask vêm dos manifestos e a versão Express vem do lockfile. A contagem de fontes inclui inicializadores e seeds do projeto e exclui a skill e as dependências instaladas.

### Execuções e iterações

Na loja, a primeira execução registrou 25 achados e cobriu quatro das cinco observações manuais. Após o ajuste do catálogo, uma segunda execução conferiu as cinco contra o código e acrescentou F26, sobre os limites de desconto. O relatório conserva a primeira saída e o adendo, com os mesmos IDs para os achados anteriores. [Saída das duas execuções](reports/audit-project-1.md)

No LMS, uma execução identificou os cinco problemas manuais, incluindo os dados de pagamento nos logs e as consultas por matrícula. No Task Manager, uma execução confirmou os cinco, mesmo com models e blueprints já separados. O relatório identificou também o uso legado de `Query.get()` e indicou `db.session.get()` como substituto.

### Estrutura antes e depois

| Projeto | Antes, observado nos fontes | Depois |
|---|---|---|
| Loja | `app.py`, `controllers.py`, `models.py` e `database.py`. As rotas administrativas e o diagnóstico acessam SQLite diretamente. | Pendente da fase 3. |
| LMS | `src/app.js` inicia o servidor. `AppManager.js` concentra esquema, checkout, relatório e rotas. `utils.js` mantém estado de processo. | Pendente da fase 3. |
| Task Manager | `models/`, `routes/`, `services/` e `utils/`. Os handlers dos blueprints ainda validam, consultam, gravam e montam o JSON. | Pendente da fase 3. |

### Checklist por projeto

| Verificação | Loja | LMS | Task Manager |
|---|---|---|---|
| 1 · Linguagem e framework confirmados nos fontes e no manifesto | ✓ | ✓ | ✓ |
| 1 · Domínio identificado | Catálogo, pedidos e estoque | Cursos, matrículas e checkout | Tarefas, usuários e categorias |
| 1 · Quantidade de fontes conferida no repositório | 4 | 3 | 15 |
| 2 · Relatório inclui inventário, totais, evidência, impacto e proposta de correção | ✓ | ✓ | ✓ |
| 2 · Achados têm arquivo e linhas e estão ordenados por severidade | ✓ | ✓ | ✓ |
| 2 · Pelo menos cinco achados, incluindo um CRITICAL ou HIGH | ✓ | ✓ | ✓ |
| 2 · APIs obsoletas | Sem ocorrência confirmada | Sem ocorrência confirmada | F12 e F13, com ressalva de versão do Python |
| 2 · Execução encerrou com pedido de confirmação | ✓ | ✓ | ✓ |
| 3 · Diretórios MVC, Models, Views/Routes e Controllers com responsabilidades separadas | Pendente | Pendente | Pendente |
| 3 · Configuração extraída, tratamento de erros centralizado e ponto de entrada claro | Pendente | Pendente | Pendente |
| 3 · Boot real, todos os endpoints funcionando e log pós-refatoração | Pendente | Pendente | Pendente |

Os três projetos atingiram os mínimos das fases 1 e 2. Cada um teve a stack confirmada, pelo menos cinco achados e pelo menos um CRITICAL ou HIGH. O aceite da fase 3 segue pendente nos três. A evidência disponível até aqui é a saída da auditoria estática. Os logs de boot e das requisições serão registrados após a refatoração.

## Como Executar

Na raiz do repositório, use o OpenAI Codex CLI instalado e autenticado. Confira com `codex --version` e `codex login status`. A auditoria lê os fontes diretamente. Para a validação de runtime, os dois projetos Flask usam Python com as dependências de seus respectivos `requirements.txt`. O LMS usa Node.js, npm e o `package-lock.json`.

1. Leia os fontes e registre a análise manual antes de usar a skill.
2. Confira o `SKILL.md` e as cinco referências em cada projeto.
3. Rode as fases 1 e 2 abaixo. As aspas simples preservam o nome literal `$refactor-arch`. A opção `-o` salva a última resposta, por isso o pedido inclui o resumo e o relatório na mesma saída. Para comparar uma nova execução com as já documentadas, escolha outro nome para o arquivo de saída.

```bash
mkdir -p reports
pedido='Use $refactor-arch deste projeto. Execute as fases 1 e 2. Inclua o resumo e o relatório completo em Markdown na última resposta. Pare para confirmação.'
codex exec -s read-only -C code-smells-project -o "$PWD/reports/audit-project-1.md" "$pedido"
codex exec -s read-only -C ecommerce-api-legacy -o "$PWD/reports/audit-project-2.md" "$pedido"
codex exec -s read-only -C task-manager-api -o "$PWD/reports/audit-project-3.md" "$pedido"
```

4. Compare cada relatório à análise manual e aos mínimos da tabela. Se houver uma lacuna, ajuste a referência responsável, sincronize as três cópias e execute a skill novamente no projeto afetado. Registre o que mudou e qual saída comprovou a correção. As duas a quatro iterações mencionadas pelo enunciado são uma estimativa. O critério para encerrar é a evidência de aceite de cada projeto.
5. Revise as mudanças de contrato e confirme explicitamente as correções autorizadas. Para executar a fase 3, abra o Codex no diretório da API e invoque `$refactor-arch` com o relatório correspondente e o escopo aprovado.
6. Inicie cada aplicação em ambiente isolado com banco descartável. Exercite todos os pares método/rota do inventário e confira status, corpo e efeitos persistidos. Na loja, encadeie criação de pedido, leitura de itens e consulta de estoque. No LMS, encadeie checkout e relatório e verifique a recusa de pagamento. No Task Manager, cubra tarefas, usuários, categorias, login e relatórios. Registre comando de boot, respostas e eventuais falhas por projeto, preencha o checklist da fase 3 e repita a validação após cada correção.

Os projetos documentam seus comandos de inicialização. Execute os dois Flask separadamente quando usarem a mesma porta. O seed do Task Manager apaga dados, portanto use-o apenas no banco descartável de validação. [Loja](code-smells-project/README.md) · [LMS](ecommerce-api-legacy/README.md) · [Task Manager](task-manager-api/README.md)
