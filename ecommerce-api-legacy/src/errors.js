class ApplicationError extends Error {
    constructor(status, message) {
        super(message);
        this.status = status;
    }
}

function errorHandler(error, _req, res, next) {
    if (res.headersSent) return next(error);
    if (error instanceof ApplicationError) return res.status(error.status).send(error.message);
    if (error.type === 'entity.parse.failed') return res.status(400).send('JSON inválido');
    if (error.type === 'entity.too.large') return res.status(413).send('Corpo muito grande');
    console.error('Erro interno no LMS', error.code || error.name);
    return res.status(500).send('Erro interno');
}

module.exports = { ApplicationError, errorHandler };
