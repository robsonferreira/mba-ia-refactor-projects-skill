const { createHash, randomUUID, timingSafeEqual } = require('node:crypto');
const { ApplicationError } = require('../errors');

function positiveId(value) {
    const id = typeof value === 'string' && /^\d+$/.test(value) ? Number(value) : value;
    if (!Number.isSafeInteger(id) || id <= 0) throw new ApplicationError(400, 'ID inválido');
    return id;
}

function secretMatches(provided, expected) {
    if (!provided || !expected) return false;
    const digest = value => createHash('sha256').update(value).digest();
    return timingSafeEqual(digest(provided), digest(expected));
}

function createControllers(model, config) {
    function requireAdmin(req, res, next) {
        const token = (req.get('authorization') || '').match(/^Bearer (\S+)$/i)?.[1];
        if (secretMatches(token, config.adminToken)) return next();
        if (secretMatches(token, config.readerToken)) throw new ApplicationError(403, 'Permissão administrativa necessária');
        throw new ApplicationError(401, 'Credencial administrativa necessária');
    }

    async function checkout(req, res) {
        const requestId = randomUUID();
        res.once('finish', () => console.info('Checkout', requestId, res.statusCode));
        const { usr, eml, pwd: password, c_id: rawId, card } = req.body || {};
        const name = typeof usr === 'string' && usr.trim();
        const email = typeof eml === 'string' && eml.trim().toLowerCase();
        if (!name || name.length > 200 || !email || email.length > 254 || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
            throw new ApplicationError(400, 'Nome ou email inválido');
        }
        if (typeof card !== 'string' || !/^\d{12,19}$/.test(card) ||
            (password !== undefined && (typeof password !== 'string' || password.length > 1024))) {
            throw new ApplicationError(400, 'Dados de checkout inválidos');
        }
        const id = await model.checkout({ name, email, password, courseId: positiveId(rawId), card });
        res.json({ msg: 'Sucesso', enrollment_id: id });
    }
    async function financialReport(req, res) {
        res.json(await model.financialReport());
    }
    async function removeUser(req, res) {
        await model.removeUser(positiveId(req.params.id));
        res.status(204).end();
    }
    return { requireAdmin, checkout, financialReport, removeUser };
}

module.exports = { createControllers };
