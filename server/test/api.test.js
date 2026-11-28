const test = require('node:test');
const assert = require('node:assert');
const { app } = require('../index.js');

const server = app.listen(0);
const port = server.address().port;

test('GET /health', async () => {
  const response = await fetch(`http://127.0.0.1:${port}/health`);
  assert.strictEqual(response.status, 200);
});

server.close();