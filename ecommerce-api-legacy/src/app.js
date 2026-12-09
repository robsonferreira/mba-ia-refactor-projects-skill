const express = require('express');
const { loadConfig } = require('./config');
const { createDatabase } = require('./models/database');
const { createLms } = require('./models/lms');
const { createControllers } = require('./controllers/lms');
const { routes } = require('./routes/lms');
const { errorHandler } = require('./errors');

function createApp(database, config) {
    const app = express();
    app.use(express.json());
    app.use('/api', routes(createControllers(createLms(database), config)));
    app.use(errorHandler);
    return app;
}

async function start() {
    const config = loadConfig();
    const database = await createDatabase(config);
    const server = createApp(database, config).listen(config.port, config.host, () => {
        console.log(`LMS em http://${config.host}:${server.address().port}`);
    });
    server.on('close', () => database.close().catch(() => { process.exitCode = 1; }));
    for (const signal of ['SIGINT', 'SIGTERM']) process.once(signal, () => server.close());
}

if (require.main === module) start().catch(error => {
    console.error('Falha ao iniciar LMS', error.code || error.name);
    process.exitCode = 1;
});

module.exports = { createApp };
