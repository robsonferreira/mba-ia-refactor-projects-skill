---
name: refactor-arch
description: Auditar a arquitetura de uma aplicação existente e refatorá-la para MVC após a revisão dos achados. Use para identificar problemas de separação de responsabilidades, segurança, persistência e manutenção em projetos legados.
---

# Refatoração arquitetural

## 1. Analisar o projeto

Siga [análise](references/analise.md). Imprima o resumo antes de auditar. Trabalhe no projeto selecionado e registre o contrato HTTP que precisará ser preservado.

## 2. Auditar e pedir confirmação

Cruze o código com o [catálogo](references/catalogo.md). Leia o contexto dos indícios e registre também falhas relevantes específicas do domínio. Apresente todos os achados confirmados usando o [modelo](references/relatorio.md). Entregue o relatório como saída da fase 2, inclusive a proposta de mudança de comportamento para cada contrato inseguro. Quando houver análise manual, confira cada observação nos fontes e associe-a a um achado ou explique a divergência. Se houver destino solicitado, registre a saída Markdown nesse arquivo para revisão. **Pare e peça confirmação explícita para executar a fase 3.** Até a resposta, preserve os fontes, as dependências e a configuração da aplicação. Em modo não interativo, termine a execução nesse ponto. Uma recusa encerra o fluxo.

## 3. Refatorar e validar

Após a confirmação, utilize as [regras de MVC](references/mvc.md) e o [playbook](references/playbook.md) para corrigir os achados. Mantenha camadas existentes que já cumprem seu papel. Confira o diff contra cada achado. Inicie a aplicação pelo ponto de entrada real em ambiente isolado, com banco descartável. Exercite cada par método/rota inventariado, verificando status, corpo e efeitos persistidos, inclusive fluxos que encadeiam escrita e leitura. Use somente dados fictícios. Valide rotas administrativas pelo controle de acesso e pelo contrato aprovado. Execute também os testes, build e lint definidos pelo projeto. Registre comandos, resultados, falhas e itens pendentes. Uma resposta HTTP 500 ou um processo que apenas importou o módulo não comprovam o funcionamento da rota.
