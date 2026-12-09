const { randomBytes, scrypt, timingSafeEqual } = require('node:crypto');
const { promisify } = require('node:util');

const derive = promisify(scrypt);

async function hashPassword(password) {
    const salt = randomBytes(16).toString('hex');
    const hash = await derive(password, salt, 64);
    return [salt, hash.toString('hex')].join(':');
}

async function verifyPassword(password, stored) {
    const [salt, hash] = stored.split(':');
    const expected = Buffer.from(hash || '', 'hex');
    return expected.length === 64 && timingSafeEqual(expected, await derive(password, salt, 64));
}

module.exports = { hashPassword, verifyPassword };
