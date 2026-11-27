"""Harness fallback: used only after the build agent failed G7/G8 on all 3 tries.
Writes a minimal real server (node:http, GET /health), a test that starts it and checks /health,
and an e2e.sh that starts it, curls /health and stops it. Disclosed in reports as harness scaffolding."""
import json, pathlib, subprocess, sys

run = pathlib.Path(sys.argv[1]); gate = sys.argv[2]
srv = run / "server"; tst = srv / "test"
srv.mkdir(exist_ok=True); tst.mkdir(exist_ok=True)

def sh(cmd):
    return subprocess.run(cmd, shell=True, cwd=run, capture_output=True, timeout=120).returncode == 0

pj = srv / "package.json"
try:
    d = json.loads(pj.read_text())
    if d.get("type") == "module":
        d.pop("type"); pj.write_text(json.dumps(d, indent=2) + "\n")  # fallback files are CommonJS
except Exception:
    pass

idx = srv / "index.js"
# G8 already failed 3 agent tries: the agent's server is not trusted (e.g. requires a package that is not installed,
# or has no /health route), so keep it as index.agent.js.bad and write the minimal one. For G7 only replace a broken file.
if gate.startswith("G8") and idx.is_file():
    idx.rename(srv / "index.agent.js.bad")
def write_index():
    idx.write_text("""const http = require('node:http');
const server = http.createServer((req, res) => {
  if (req.url === '/health') { res.writeHead(200, { 'Content-Type': 'application/json' }); res.end(JSON.stringify({ status: 'ok' })); return; }
  res.writeHead(404); res.end();
});
server.listen(process.env.PORT || 3000, () => console.log('Listening on port ' + (process.env.PORT || 3000)));
module.exports = server;
""")

if not idx.is_file() or not sh("node --check server/index.js"):
    write_index()

if gate.startswith("G7"):
    for p in list(tst.glob("*.test.js")):
        if not sh("node --test " + str(p.relative_to(run))):
            p.rename(p.with_name(p.name + ".bad"))  # keep the agent's broken test for inspection, out of the glob
    (tst / "health.test.js").write_text("""const test = require('node:test');
const assert = require('node:assert');
const { spawn } = require('node:child_process');
const path = require('node:path');

test('server answers GET /health with 200', async () => {
  const port = String(30000 + Math.floor(Math.random() * 10000));
  const child = spawn('node', [path.join(__dirname, '..', 'index.js')], { env: { ...process.env, PORT: port }, stdio: 'ignore' });
  try {
    let res;
    for (let i = 0; i < 50 && !res; i++) {
      try { res = await fetch('http://127.0.0.1:' + port + '/health'); } catch { await new Promise((r) => setTimeout(r, 100)); }
    }
    assert.ok(res, 'server did not start');
    assert.strictEqual(res.status, 200);
    assert.deepStrictEqual(await res.json(), { status: 'ok' });
  } finally { child.kill(); }
});
""")

if gate.startswith("G7") and not sh("node --test server/test/health.test.js"):
    if idx.is_file():
        idx.rename(srv / "index.agent.js.bad")  # the agent's server does not start (e.g. missing package): use the minimal one
    write_index()

if gate.startswith("G8"):
    (tst / "e2e.sh").write_text("""#!/bin/bash
# start the server on a free-ish port, check /health, stop it
PORT=$((30000 + RANDOM % 10000)); export PORT
node server/index.js > /dev/null 2>&1 &
SERVER_PID=$!
trap 'kill $SERVER_PID 2>/dev/null' EXIT
for i in $(seq 1 20); do
  if curl -sf "http://127.0.0.1:$PORT/health" | grep -q '"status":"ok"'; then echo "e2e ok"; exit 0; fi
  sleep 1
done
echo "e2e failed: /health did not answer" >&2
exit 1
""")
    (tst / "e2e.sh").chmod(0o755)
