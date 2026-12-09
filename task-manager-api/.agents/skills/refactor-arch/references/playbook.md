# Playbook de transformação

Os trechos comparam a operação anterior à substituição. Adapte o placeholder de parâmetro ao driver e o escopo da transação ao ciclo de vida da conexão.

| Padrão | Antes | Depois | Como conferir |
|---|---|---|---|
| Credencial na resposta ou log | `log(cartao, chave)` | `log("pagamento confirmado", pagamento.id)` | A resposta e o log contêm só os campos públicos esperados. |
| SQL montado com dados | `db.execute(sql_com_nome)` | `db.execute("SELECT id FROM users WHERE name = ?", (nome,))` | Um nome com apóstrofo é tratado como dado. |
| Senha armazenada diretamente | `user.password = senha` | `user.password = generate_password_hash(senha)` | Verifique a senha com a função da biblioteca e planeje migração de registros antigos. |
| Rotas e persistência acopladas | `app.post('/orders', manager.insertAndReply)` | `router.post('/orders', orders.create)` com `order = await model.place(items)` no controller | Importe o model sem iniciar HTTP. |
| Escritas sem atomicidade | `enroll(); charge()` com commits individuais | `with transaction(): enroll(); charge()` para lançamentos locais | Uma falha intermediária desfaz todas as gravações locais. Para gateway remoto use idempotência e reconciliação. |
| Conexão global | `db = shared_connection` | `db = request_context.connection()` | Leituras concorrentes e rollback de uma requisição preservam as demais. |
| Consulta por item | `[users.get(t.user_id) for t in tasks]` | `select(Task).options(selectinload(Task.user))` | Verifique o número de consultas e os casos sem relação. |
| Conversão desprotegida | `priority = int(raw)` | `try: priority = int(raw)` com `except ValueError: raise InvalidPriority()` | A entrada inválida recebe erro de cliente pelo handler comum. |
| Falha ignorada | `db.run(sql, () => res.send("ok"))` | `await repository.remove(id)` antes de `res.send("ok")` | Uma rejeição segue ao middleware de erro. |
| API de consulta legada | `User.query.get(id)` | `db.session.get(User, id)` | Confira lookup existente e ausente na versão instalada do ORM. |
| Política duplicada | `len(title) > 200` em dois handlers | `validate_title(title)` usando `MAX_TITLE_LENGTH` | Criação e atualização tratam o mesmo limite igualmente. |
| Sigla interna opaca | `let e = req.body.eml` | `const { eml: email } = req.body` | O cliente continua enviando a chave original. |
