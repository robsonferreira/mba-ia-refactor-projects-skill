function loadConfig(env = process.env) {
    const port = Number(env.PORT ?? 3000);
    if (!Number.isInteger(port) || port < 0 || port > 65535) {
        throw new Error('PORT inválida');
    }
    if (env.ADMIN_TOKEN && env.ADMIN_TOKEN === env.READER_TOKEN) {
        throw new Error('Credenciais administrativa e de leitura devem ser distintas');
    }
    return {
        host: env.HOST || '127.0.0.1',
        port,
        adminToken: env.ADMIN_TOKEN,
        readerToken: env.READER_TOKEN,
        seedPassword: env.SEED_PASSWORD,
    };
}

module.exports = { loadConfig };
