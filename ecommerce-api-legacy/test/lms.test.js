const { test } = require('node:test');
const assert = require('node:assert/strict');
const { once } = require('node:events');
const { randomUUID } = require('node:crypto');
const { createDatabase } = require('../src/models/database');
const { createLms } = require('../src/models/lms');
const { createApp } = require('../src/app');
const { verifyPassword } = require('../src/models/passwords');

const payment = { name: 'Aluno', email: 'aluno@example.test', courseId: 2,
    password: randomUUID(), card: '4000000000000002' };

test('checkout concorrente reutiliza a conta e confirma as duas matrículas', async t => {
    const db = await createDatabase();
    t.after(() => db.close());
    const model = createLms(db);
    const ids = await Promise.all([model.checkout(payment), model.checkout(payment)]);
    assert.notEqual(...ids);
    const accounts = await db.read(sql => sql.all('SELECT id,pass FROM users WHERE email = ?', [payment.email]));
    assert.equal(accounts.length, 1);
    assert.notEqual(accounts[0].pass, payment.password);
    assert.deepEqual((await model.financialReport())[1], { course: 'Docker', revenue: 994,
        students: [{ student: payment.name, paid: 497 }, { student: payment.name, paid: 497 }] });
    await assert.rejects(model.checkout({ ...payment, password: 'incorrect' }), { status: 401 });
    await assert.rejects(model.removeUser(accounts[0].id), { status: 409 });
});

test('recusa e falha no último insert desfazem a unidade de trabalho', async t => {
    const db = await createDatabase();
    t.after(() => db.close());
    const model = createLms(db);
    const counts = () => db.read(sql => sql.all(`SELECT (SELECT COUNT(*) FROM users) AS users,
        (SELECT COUNT(*) FROM enrollments) AS enrollments, (SELECT COUNT(*) FROM payments) AS payments,
        (SELECT COUNT(*) FROM audit_logs) AS logs`));
    const before = await counts();
    await assert.rejects(model.checkout({ ...payment, card: '5000000000000000' }), { status: 400 });
    assert.deepEqual(await counts(), before);
    await db.write(sql => sql.run("CREATE TRIGGER offline BEFORE INSERT ON audit_logs BEGIN SELECT RAISE(ABORT, 'offline'); END"));
    await assert.rejects(model.checkout(payment), /offline/);
    assert.deepEqual(await counts(), before);
});

test('relatório ignora valores sem confirmação e inclui cursos vazios', async t => {
    const db = await createDatabase();
    t.after(() => db.close());
    await db.write(sql => sql.run("UPDATE payments SET status = 'DENIED'"));
    const [course, empty] = await createLms(db).financialReport();
    assert.equal(course.revenue, 0);
    assert.equal(course.students[0].paid, 0);
    assert.deepEqual(empty, { course: 'Docker', revenue: 0, students: [] });
});

test('seed preserva os vínculos do legado e verificadores antigos exigem nova senha', async t => {
    const seedPassword = randomUUID();
    const db = await createDatabase({ seedPassword });
    t.after(() => db.close());
    const model = createLms(db);
    const [seed] = await db.read(sql => sql.all('SELECT id, name, email, pass FROM users'));
    assert.equal(seed.id, 1);
    assert.equal(seed.email, 'leonan@fullcycle.com.br');
    assert.ok(await verifyPassword(seedPassword, seed.pass));
    const report = [
        { course: 'Clean Architecture', revenue: 997, students: [{ student: 'Leonan', paid: 997 }] },
        { course: 'Docker', revenue: 0, students: [] },
    ];
    assert.deepEqual(await model.financialReport(), report);
    const oldVerifier = Buffer.from(seedPassword).toString('base64').slice(0, 2).repeat(5);
    for (const stored of [seedPassword, oldVerifier]) {
        await db.write(sql => sql.run('UPDATE users SET pass = ? WHERE id = ?', [stored, seed.id]));
        await assert.rejects(model.checkout({ ...payment, email: seed.email, password: seedPassword }), { status: 401 });
        assert.deepEqual(await model.financialReport(), report);
    }
});

test('HTTP valida entrada, exige autorização e exclui apenas usuário sem matrícula', async t => {
    const db = await createDatabase();
    const config = { adminToken: randomUUID(), readerToken: randomUUID() };
    const server = createApp(db, config).listen(0, '127.0.0.1');
    await once(server, 'listening');
    t.after(async () => {
        await new Promise(resolve => server.close(resolve));
        await db.close();
    });
    const api = 'http://127.0.0.1:' + server.address().port + '/api';
    const admin = { Authorization: 'Bearer ' + config.adminToken };
    const request = (path, options) => fetch(api + path, options);
    assert.equal((await request('/admin/financial-report')).status, 401);
    assert.equal((await request('/admin/financial-report', { headers: { Authorization: 'Bearer ' + config.readerToken } })).status, 403);
    const id = await db.write(sql => sql.run('INSERT INTO users(name,email,pass) SELECT name,?,pass FROM users WHERE id=1', ['unused@example.test']));
    const remove = async rawId => {
        const result = await request('/users/' + rawId, { method: 'DELETE', headers: admin });
        console.log('DELETE', '/api/users/' + rawId, result.status);
        return result;
    };
    assert.equal((await remove('invalid')).status, 400);
    const deleted = await remove(id.id);
    assert.equal(deleted.status, 204);
    assert.equal(await deleted.text(), '');
    assert.equal((await remove(id.id)).status, 404);
    assert.equal((await remove(1)).status, 409);
    const bad = await request('/checkout', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    assert.equal(bad.status, 400);
    await db.write(sql => sql.run('UPDATE courses SET active = 0 WHERE id = ?', [2]));
    const inactive = await request('/checkout', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ usr: payment.name, eml: payment.email, pwd: payment.password, card: payment.card, c_id: 2 }) });
    assert.equal(inactive.status, 404);
    assert.equal(await inactive.text(), 'Curso não encontrado');
});

test('indisponibilidade do banco chega ao HTTP como erro interno nas três rotas', async t => {
    const db = await createDatabase();
    const config = { adminToken: randomUUID() };
    await db.close();
    const server = createApp(db, config).listen(0, '127.0.0.1');
    await once(server, 'listening');
    t.after(() => new Promise(resolve => server.close(resolve)));
    const headers = { Authorization: 'Bearer ' + config.adminToken, 'Content-Type': 'application/json' };
    const body = JSON.stringify({ usr: payment.name, eml: payment.email, pwd: payment.password, card: payment.card, c_id: 2 });
    for (const [method, path] of [['POST', '/checkout'], ['GET', '/admin/financial-report'], ['DELETE', '/users/1']]) {
        const result = await fetch('http://127.0.0.1:' + server.address().port + '/api' + path, {
            method, headers, body: method === 'POST' ? body : undefined,
        });
        assert.equal(result.status, 500);
        assert.equal(await result.text(), 'Erro interno');
        console.log(method, '/api' + path, result.status, '(banco temporário fechado)');
    }
});
