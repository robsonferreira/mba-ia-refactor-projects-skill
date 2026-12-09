const { Router } = require('express');

function routes(controller) {
    const router = Router();
    const handle = fn => (req, res, next) => fn(req, res).catch(next);
    router.post('/checkout', handle(controller.checkout));
    router.get('/admin/financial-report', controller.requireAdmin, handle(controller.financialReport));
    router.delete('/users/:id', controller.requireAdmin, handle(controller.removeUser));
    return router;
}

module.exports = { routes };
