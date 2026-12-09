# MVC para aplicações HTTP

| Camada | Responsabilidade | Fronteira observável |
|---|---|---|
| View/Routes | Associar método e caminho a um controller. Adaptar representação HTTP ou renderizar a view quando necessário. | Sem acesso a banco ou regra de negócio. |
| Controller | Coordenar entrada validada, operações dos models e resposta. | Delega SQL, transações e políticas do domínio. |
| Model | Representar entidades, invariantes, consultas e unidades de trabalho. | Independente de request e response. |
| Composição | Carregar configuração, conectar infraestrutura, montar rotas e instalar o tratamento comum de erros. | Um ponto de entrada inicializa a aplicação na ordem correta. |

No Flask, aproveite blueprints e o ciclo de contexto da aplicação. No Express, aproveite routers e middleware de erro. Em outra stack, identifique os mecanismos equivalentes. Agrupe por domínio quando existirem mudanças independentes. Preserve formato de dados, migrations, paths e status públicos, documentando ajustes necessários para fechar falhas de segurança. Projete a compatibilidade com registros existentes antes de mudar formato de armazenamento.
