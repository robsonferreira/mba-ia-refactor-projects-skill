# Catálogo de anti-patterns

Classifique pelo impacto observado. CRITICAL cobre comprometimento de dados ou colapso arquitetural. HIGH indica acoplamento ou perda de integridade grave. MEDIUM cobre erros de entrada, duplicação e custo excessivo. LOW cobre legibilidade e manutenção local.

| Severidade típica | Padrão | Sinal para confirmar no código |
|---|---|---|
| CRITICAL | Exposição de segredo | Credencial real ou simulada alcança repositório, resposta ou log. Omita seu valor no relatório. |
| CRITICAL | SQL arbitrário ou concatenado | Texto externo chega ao comando sem parâmetros ou seleção fechada de operações. |
| CRITICAL | Armazenamento inadequado de senha | Persistência usa texto puro, codificação reversível ou hash rápido sem salt. |
| CRITICAL | God Class | O mesmo componente registra rotas, inicializa banco, executa SQL e decide regras de vários fluxos. |
| HIGH | Escrita parcial | Matrícula e pagamento, por exemplo, são gravados separadamente sem rollback do conjunto. |
| HIGH | Estado compartilhado | Conexão ou cache mutável de processo sobrevive à requisição e interfere em requisições concorrentes. |
| MEDIUM | N+1 | O corpo de um laço dispara outra consulta. Verifique relações lazy e diferencie acesso a coleção já carregada. |
| MEDIUM | Entrada sem validação | Conversão, comparação ou chamada de método pode falhar antes da resposta de domínio. |
| MEDIUM | Tratamento de erro inconsistente | Callback ignora falha ou um catch amplo publica detalhes internos. |
| MEDIUM | API obsoleta | Confira símbolo, biblioteca e versão em documentação oficial ou aviso local. Registre substituto e diferenças de semântica. |
| LOW | Literal de negócio sem nome | Faixas, taxas ou limites embutidos dificultam conferir a política, inclusive quando aparecem uma única vez. Confira também limites repetidos que deveriam evoluir juntos. |
| LOW | Nomenclatura ou código morto | Nome esconde unidade ou papel, import não utilizado, registro de evento que nunca ocorreu. |
