const { test } = require('node:test');
const assert = require('node:assert/strict');
const { randomUUID } = require('node:crypto');
const { spawn } = require('node:child_process');
const { once } = require('node:events');
const { createInterface } = require('node:readline');

test('boot real, checkout e relatório por HTTP', { timeout: 15000 }, async t => {
    const token = randomUUID();
    const reader = randomUUID();
    const proc = spawn('npm', ['--silent', 'start'], {
        detached: true,
        env: { ...process.env, PORT: '0', HOST: '127.0.0.1', ADMIN_TOKEN: token, READER_TOKEN: reader },
        stdio: ['ignore', 'pipe', 'pipe'],
    });
    const closed = once(proc, 'close');
    t.after(async () => {
        if (proc.exitCode === null && proc.signalCode === null) process.kill(-proc.pid, 'SIGTERM');
        await closed;
    });
    const logs = [];
    proc.stderr.on('data', data => logs.push(data.toString()));
    const lines = createInterface({ input: proc.stdout });
    lines.on('line', line => logs.push(line));
    const [boot] = await Promise.race([once(lines, 'line'), closed.then(() => { throw new Error('Falha no boot'); })]);
    assert.match(boot, /^LMS em http:\/\/127\.0\.0\.1:\d+$/);
    const base = boot.split(' ').pop() + '/api';
    console.log('Boot confirmado no ponto de entrada de npm start');
    const password = randomUUID();
    const checkout = { usr: 'Aluno', eml: 'aluno@example.test', pwd: password, c_id: 2, card: '4000000000000002' };
    const declinedCard = '5000000000000000';
    t.after(() => {
        for (const secret of [token, reader, password, checkout.card, declinedCard]) {
            assert.ok(!logs.join('\n').includes(secret), 'Logs devem omitir credenciais e cartões');
        }
        const events = logs.filter(line => line.startsWith('Checkout '));
        for (const event of events) assert.match(event, /^Checkout [0-9a-f-]{36} \d{3}$/);
        assert.deepEqual(events.map(line => Number(line.split(' ')[2])), [400, 400, 404, 200, 401, 401, 400]);
    });
    const send = async (method, path, expected, data, auth) => {
        const response = await fetch(base + path, { method, body: data && JSON.stringify(data),
            headers: { 'Content-Type': 'application/json', ...(auth && { Authorization: 'Bearer ' + auth }) } });
        assert.equal(response.status, expected);
        console.log(method, '/api' + path, response.status);
        return response;
    };
    await send('POST', '/checkout', 400, { ...checkout, pwd: undefined });
    await send('POST', '/checkout', 400, { ...checkout, card: 1234 });
    await send('POST', '/checkout', 404, { ...checkout, c_id: 999 });
    const created = await (await send('POST', '/checkout', 200, checkout)).json();
    assert.deepEqual(Object.keys(created).sort(), ['enrollment_id', 'msg']);
    assert.equal(created.msg, 'Sucesso');
    assert.ok(Number.isSafeInteger(created.enrollment_id) && created.enrollment_id > 0);
    await send('POST', '/checkout', 401, { ...checkout, pwd: undefined });
    await send('POST', '/checkout', 401, { ...checkout, pwd: randomUUID() });
    await send('POST', '/checkout', 400, { ...checkout, card: declinedCard });
    await send('GET', '/admin/financial-report', 401);
    await send('GET', '/admin/financial-report', 403, undefined, reader);
    const report = await (await send('GET', '/admin/financial-report', 200, undefined, token)).json();
    assert.deepEqual(report[1], { course: 'Docker', revenue: 497, students: [{ student: 'Aluno', paid: 497 }] });
    await send('DELETE', '/users/2', 401);
    await send('DELETE', '/users/2', 403, undefined, reader);
    await send('DELETE', '/users/2', 409, undefined, token);
    assert.deepEqual(await (await send('GET', '/admin/financial-report', 200, undefined, token)).json(), report);
});
