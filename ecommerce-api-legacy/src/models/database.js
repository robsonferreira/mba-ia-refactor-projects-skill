const sqlite3 = require('sqlite3');
const { randomBytes } = require('node:crypto');
const { hashPassword } = require('./passwords');

async function createDatabase({ seedPassword } = {}) {
    const handle = await new Promise((resolve, reject) => {
        const db = new sqlite3.Database(':memory:', error => error ? reject(error) : resolve(db));
    });
    const connection = {
        run(sql, params = []) {
            return new Promise((resolve, reject) => {
                handle.run(sql, params, function (error) {
                    if (error) return reject(error);
                    resolve({ id: this.lastID, changes: this.changes });
                });
            });
        },
        all(sql, params = []) {
            return new Promise((resolve, reject) => {
                handle.all(sql, params, (error, rows) => error ? reject(error) : resolve(rows));
            });
        },
    };

    // SQLite transactions belong to the connection. Queue whole operations so
    // another checkout or report never runs inside a pending transaction.
    let pending = Promise.resolve();
    function read(operation) {
        const result = pending.then(() => operation(connection));
        pending = result.catch(() => {});
        return result;
    }
    function write(operation) {
        return read(async db => {
            await db.run('BEGIN IMMEDIATE');
            try {
                const result = await operation(db);
                await db.run('COMMIT');
                return result;
            } catch (error) {
                await db.run('ROLLBACK');
                throw error;
            }
        });
    }
    function close() {
        return read(() => new Promise((resolve, reject) => {
            handle.close(error => error ? reject(error) : resolve());
        }));
    }
    try {
        await connection.run('PRAGMA foreign_keys = ON');
        const password = await hashPassword(seedPassword || randomBytes(32).toString('hex'));
        await write(async db => {
            await db.run('CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE COLLATE NOCASE, pass TEXT NOT NULL)');
            await db.run('CREATE TABLE courses (id INTEGER PRIMARY KEY, title TEXT NOT NULL, price REAL NOT NULL, active INTEGER NOT NULL)');
            await db.run('CREATE TABLE enrollments (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), course_id INTEGER NOT NULL REFERENCES courses(id))');
            await db.run('CREATE TABLE payments (id INTEGER PRIMARY KEY, enrollment_id INTEGER NOT NULL REFERENCES enrollments(id), amount REAL NOT NULL, status TEXT NOT NULL)');
            await db.run('CREATE TABLE audit_logs (id INTEGER PRIMARY KEY, action TEXT NOT NULL, created_at DATETIME DEFAULT CURRENT_TIMESTAMP)');
            const user = await db.run('INSERT INTO users (name,email,pass) VALUES (?,?,?)', ['Leonan', 'leonan@fullcycle.com.br', password]);
            await db.run('INSERT INTO courses (title,price,active) VALUES (?,?,1),(?,?,1)', ['Clean Architecture', 997, 'Docker', 497]);
            const enrollment = await db.run('INSERT INTO enrollments (user_id,course_id) VALUES (?,1)', [user.id]);
            await db.run("INSERT INTO payments (enrollment_id,amount,status) VALUES (?,997,'PAID')", [enrollment.id]);
        });
    } catch (error) {
        await close();
        throw error;
    }
    return { read, write, close };
}

module.exports = { createDatabase };
