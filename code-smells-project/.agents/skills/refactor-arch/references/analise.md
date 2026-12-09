# Análise de projeto

Parta do diretório selecionado. Conte os arquivos de código próprios que inspecionou, informando se incluiu testes, inicializadores e seeds. Exclua dependências instaladas, artefatos gerados e a própria skill.

| Pergunta | Evidência que resolve |
|---|---|
| Qual é a stack? | Cruze extensões, manifesto e imports do ponto de entrada. Distinga requisito declarado de versão resolvida no lock ou ambiente. |
| Como a aplicação inicia? | Siga o comando de boot até a composição de rotas, conexão e criação do esquema. |
| Qual é o domínio? | Relacione operações públicas às entidades alteradas. Confira nomes de tabelas, modelos, fixtures e exemplos locais. |
| Quem faz o quê? | Trace uma leitura e uma escrita da rota até o banco e de volta à resposta. Nome de diretório sozinho não comprova separação. |
| Qual é o contrato? | Liste método, caminho, parâmetros, corpo, códigos de resposta e efeitos persistidos. Identifique recursos externos e como isolá-los. |

Imprima linguagem, framework, dependências relevantes, persistência, domínio, arquitetura observada, escopo contado e pontos de entrada. Indique incertezas.
