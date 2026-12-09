const { ApplicationError } = require('../errors');
const { hashPassword, verifyPassword } = require('./passwords');

function simulatePayment(card) {
    return card.startsWith('4');
}

function createLms(database, approvePayment = simulatePayment) {
    async function checkout({ name, email, password, courseId, card }) {
        return database.write(async db => {
            const [course] = await db.all('SELECT price FROM courses WHERE id = ? AND active = 1', [courseId]);
            if (!course) throw new ApplicationError(404, 'Curso não encontrado');
            const [user] = await db.all('SELECT id, pass FROM users WHERE email = ?', [email]);
            if (user && (!password || !await verifyPassword(password, user.pass))) {
                throw new ApplicationError(401, 'Credenciais inválidas');
            }
            if (!user && !password) throw new ApplicationError(400, 'Senha obrigatória para cadastro');
            if (!await approvePayment(card)) throw new ApplicationError(400, 'Pagamento recusado');

            const userId = user ? user.id : (await db.run(
                'INSERT INTO users (name,email,pass) VALUES (?,?,?)',
                [name, email, await hashPassword(password)]
            )).id;
            const enrollment = await db.run('INSERT INTO enrollments (user_id,course_id) VALUES (?,?)', [userId, courseId]);
            await db.run("INSERT INTO payments (enrollment_id,amount,status) VALUES (?,?,'PAID')", [enrollment.id, course.price]);
            await db.run('INSERT INTO audit_logs (action) VALUES (?)', [`Checkout curso ${courseId} por ${userId}`]);
            return enrollment.id;
        });
    }

    async function financialReport() {
        const rows = await database.read(db => db.all(`
            SELECT c.id, c.title, e.id AS enrollment, u.name AS student,
                   SUM(CASE WHEN p.status = 'PAID' THEN p.amount ELSE 0 END) AS paid
            FROM courses c
            LEFT JOIN enrollments e ON e.course_id = c.id
            LEFT JOIN users u ON u.id = e.user_id
            LEFT JOIN payments p ON p.enrollment_id = e.id
            GROUP BY c.id, e.id ORDER BY c.id, e.id
        `));
        const courses = new Map();
        for (const row of rows) {
            if (!courses.has(row.id)) courses.set(row.id, { course: row.title, revenue: 0, students: [] });
            if (row.enrollment !== null) {
                const course = courses.get(row.id);
                course.revenue += row.paid;
                course.students.push({ student: row.student, paid: row.paid });
            }
        }
        return [...courses.values()];
    }

    function removeUser(id) {
        return database.write(async db => {
            const [enrollment] = await db.all('SELECT 1 FROM enrollments WHERE user_id = ? LIMIT 1', [id]);
            if (enrollment) throw new ApplicationError(409, 'Usuário possui matrícula');
            const deleted = await db.run('DELETE FROM users WHERE id = ?', [id]);
            if (!deleted.changes) throw new ApplicationError(404, 'Usuário não encontrado');
        });
    }
    return { checkout, financialReport, removeUser };
}

module.exports = { createLms };
