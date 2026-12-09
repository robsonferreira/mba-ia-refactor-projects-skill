# LMS com checkout simulado

A validação usou Node.js 20.19.1 e npm. O lint também aceita Node.js 22 a partir de 22.13 ou Node.js 24 ou posterior. Na pasta do projeto, instale as dependências e inicie o servidor local com credencial administrativa gerada para a sessão.

```bash
npm ci
export ADMIN_TOKEN="$(node -p "require('node:crypto').randomBytes(32).toString('hex')")"
npm start
```

O servidor escuta em `127.0.0.1:3000`. Configure `HOST` e `PORT` para alterar o endereço. O ponto de entrada aguarda a criação do SQLite em memória e dos registros de demonstração. Reiniciar o processo reinicia os dados. O curso Docker tem ID 2.

| Rota | Contrato |
|---|---|
| `POST /api/checkout` | Envie `usr`, `eml`, `pwd`, `c_id` e `card` de teste. Um cartão fictício iniciado por 4 simula aprovação. O checkout verifica a senha de contas existentes e grava cadastro, matrícula, pagamento e auditoria em uma transação. |
| `GET /api/admin/financial-report` | Envie `Authorization: Bearer <ADMIN_TOKEN>`. O relatório inclui cursos vazios e soma apenas pagamentos `PAID` na receita e no valor por aluno. |
| `DELETE /api/users/:id` | Exige a mesma credencial. Retorna 204 ao excluir, 404 para usuário inexistente e 409 para conta com matrícula. O histórico financeiro permanece íntegro. |

O checkout retorna 200 com `msg` e `enrollment_id`. Cadastro sem senha, dados inválidos e pagamento recusado retornam 400. Para conta existente, senha ausente ou incorreta retorna 401. Curso ausente ou inativo retorna 404. Uma recusa ou falha de escrita desfaz toda a operação. Use apenas dados de cartão fictícios.

Uma requisição sem credencial administrativa válida recebe 401. Uma credencial de leitura configurada em `READER_TOKEN` recebe 403 nas operações administrativas. Mantenha as duas credenciais distintas. Na exclusão, o ID deve ser um inteiro positivo, ou a API retorna 400.

O legado também mantinha o banco em memória. O seed preserva a conta, os cursos, a matrícula e o pagamento de demonstração. No boot, a aplicação deriva a credencial do seed com `scrypt` e salt aleatório a partir de `SEED_PASSWORD` ou de um segredo aleatório. Senhas em claro e verificadores legados não autenticam. Para usar a conta de demonstração, defina uma senha nova em `SEED_PASSWORD` antes de iniciar o processo.

`src/app.js` monta o router, os controllers e o middleware de erros. Os models concentram transações, verificação de senhas e consultas do relatório. Execute `npm run build`, `npm run lint` e `npm test` para validar sintaxe, lint, boot, contratos HTTP e atomicidade.
