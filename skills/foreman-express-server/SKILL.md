---
name: foreman-express-server
description: Build and verify the Express + SQLite server in server/ (register/login, node --test, e2e.sh) without native packages. Use for gates G1_install_server, G7_server_tests and G8_e2e.
---

# foreman-express-server

All files go under `server/`. Use the Write tool for every file (never echo or heredoc in a shell). Run every command in the foreground.

1. `server/package.json` (valid JSON): `{"name":"server","version":"1.0.0","private":true,"main":"index.js","scripts":{"test":"node --test test/"}}`. Then in `server/` run `npm install express` (picks a real version) so package-lock.json exists. No better-sqlite3 (it will not build); use the built-in `node:sqlite` (`const { DatabaseSync } = require('node:sqlite')`, `new DatabaseSync(':memory:')`, `db.exec(...)`, `db.prepare(sql).run(a,b)` / `.get(a)`).
2. `server/index.js`: `const express = require('express'); const app = express(); app.use(express.json());` routes `GET /health` -> `{status:'ok'}`, `POST /register` (username, password; 201 on success, 409 if taken), `POST /login` (200 on match, 401 otherwise). Hash with `node:crypto` sha256. End the file with `module.exports = { app }; if (require.main === module) { const port = process.env.PORT || 3000; app.listen(port, () => console.log('Listening on ' + port)); }`
3. `server/test/api.test.js`: `const test = require('node:test'); const assert = require('node:assert'); const { app } = require('../index.js');` start with `const server = app.listen(0)`, port = `server.address().port`, use `fetch('http://127.0.0.1:' + port + '/health')` etc., and call `server.close()` in `test.after`.
4. `server/test/e2e.sh` (Write tool, then `chmod +x`):
```
#!/bin/bash
export PORT=3199
node server/index.js > /dev/null 2>&1 &
PID=$!
trap 'kill $PID 2>/dev/null' EXIT
for i in $(seq 1 20); do curl -sf "http://127.0.0.1:$PORT/health" > /dev/null && break; sleep 1; done
curl -sf "http://127.0.0.1:$PORT/health" > /dev/null || { echo "health failed" >&2; exit 1; }
H='Content-Type: application/json'
B='{"username":"u1","password":"p1"}'
curl -sf -H "$H" -d "$B" "http://127.0.0.1:$PORT/register" > /dev/null || { echo "register failed" >&2; exit 1; }
curl -sf -H "$H" -d "$B" "http://127.0.0.1:$PORT/login" > /dev/null || { echo "login failed" >&2; exit 1; }
echo "e2e ok"
```
5. Verify in this order: `cd server && npm install express`, `node --test "test/*.test.js"`, then from the folder root `bash server/test/e2e.sh`. Fix errors until all three exit 0.
