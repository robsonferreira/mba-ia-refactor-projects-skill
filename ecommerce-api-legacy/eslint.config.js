module.exports = [{
    files: ['**/*.js'],
    languageOptions: { ecmaVersion: 2022, sourceType: 'commonjs', globals: {
        process: 'readonly', Buffer: 'readonly', console: 'readonly', fetch: 'readonly',
    } },
    rules: {
        'no-undef': 'error', 'no-unused-vars': ['error', { argsIgnorePattern: '^_' }],
        'no-unreachable': 'error', 'no-dupe-keys': 'error', 'eqeqeq': 'error',
    },
}];
