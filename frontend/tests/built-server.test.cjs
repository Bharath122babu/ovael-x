const test = require('node:test');
const assert = require('node:assert/strict');
const { mkdtemp, writeFile, mkdir, rm, symlink } = require('node:fs/promises');
const { tmpdir } = require('node:os');
const { join } = require('node:path');
const { createServer, request } = require('node:http');
const { once } = require('node:events');
const { gunzipSync } = require('node:zlib');

function get(server, path, options = {}) {
  return new Promise((resolve, reject) => {
    const req = request({ hostname: '127.0.0.1', port: server.address().port, path, ...options }, res => {
      const chunks = [];
      res.on('data', chunk => chunks.push(chunk));
      res.on('end', () => resolve({ status: res.statusCode, headers: res.headers, body: Buffer.concat(chunks) }));
    });
    req.on('error', reject);
    req.end(options.body);
  });
}
async function listen(server) { server.listen(0, '127.0.0.1'); await once(server, 'listening'); }
async function close(server) { server.closeAllConnections(); await new Promise(resolve => server.close(resolve)); }

test('built server compresses assets, revalidates HTML, and preserves authenticated proxy responses', async t => {
  const { createBuiltServer } = await import('../scripts/serve-built.mjs');
  const temp = await mkdtemp(join(tmpdir(), 'ovael-built-'));
  const root = join(temp, 'dist');
  await mkdir(join(root, 'assets'), { recursive: true });
  await writeFile(join(root, 'index.html'), '<h1>Workspace</h1>');
  const script = 'console.log("built asset");\n'.repeat(100);
  await writeFile(join(root, 'assets', 'index-aB123456.js'), script);
  await writeFile(join(temp, 'private.txt'), 'private material');
  let finishStream;
  const backend = createServer(async (req, res) => {
    if (req.url === '/mcp') {
      res.writeHead(200, { 'Content-Type': 'text/event-stream' });
      res.write('data: first event\n\n');
      await new Promise(resolve => { finishStream = resolve; });
      return res.end('data: finished\n\n');
    }
    const chunks = [];
    for await (const chunk of req) chunks.push(chunk);
    res.writeHead(201, { 'Content-Type': 'application/json',
      'Set-Cookie': ['ovael_session=synthetic; HttpOnly; Path=/', 'ovael_csrf=synthetic; Path=/'] });
    res.end(JSON.stringify({ path: req.url, cookie: req.headers.cookie, csrf: req.headers['x-csrf-token'],
      key: req.headers['idempotency-key'], body: Buffer.concat(chunks).toString() }));
  });
  await listen(backend);
  const server = await createBuiltServer({ root, backend: `http://127.0.0.1:${backend.address().port}` });
  await listen(server);
  try {
    const route = await get(server, '/learn');
    assert.equal(route.status, 200);
    assert.match(route.body.toString(), /Workspace/);
    assert.equal(route.headers['cache-control'], 'no-cache');
    assert.equal((await get(server, '/learn', { headers: { 'If-None-Match': route.headers.etag } })).status, 304);
    const asset = await get(server, '/assets/index-aB123456.js', { headers: { 'Accept-Encoding': 'gzip;q=0.5' } });
    assert.equal(asset.headers['content-encoding'], 'gzip');
    assert.equal(gunzipSync(asset.body).toString(), script);
    assert.ok(asset.body.length < Buffer.byteLength(script));
    assert.match(asset.headers['cache-control'], /immutable/);
    assert.equal((await get(server, '/assets/index-aB123456.js', { method: 'HEAD' })).body.length, 0);
    assert.equal((await get(server, '/assets/index-aB123456.js', { headers: { 'Accept-Encoding': 'gzip;q=0' } })).headers['content-encoding'], undefined);
    assert.equal((await get(server, '/assets/missing.js')).status, 404);
    assert.equal((await get(server, '/src/main.tsx')).status, 404);
    assert.equal((await get(server, '/%2e%2e/private.txt')).status, 400);
    assert.equal((await get(server, '/%5c..%5cprivate.txt')).status, 400);
    const response = await get(server, '/v1/study-courses?test=1', { method: 'POST', body: '{"source":"synthetic"}',
      headers: { Cookie: 'ovael_session=synthetic', 'X-CSRF-Token': 'csrf-test', 'Idempotency-Key': 'retry-same-key' } });
    assert.equal(response.status, 201);
    assert.equal(response.headers['set-cookie'].length, 2);
    assert.equal(response.headers['cache-control'], 'no-store');
    assert.deepEqual(JSON.parse(response.body), { path: '/v1/study-courses?test=1', cookie: 'ovael_session=synthetic',
      csrf: 'csrf-test', key: 'retry-same-key', body: '{"source":"synthetic"}' });
    await t.test('MCP event reaches the client before the backend finishes', async () => {
      await new Promise((resolve, reject) => {
        const timer = setTimeout(() => { finishStream?.(); reject(new Error('MCP stream was buffered')); }, 3000);
        const req = request({ hostname: '127.0.0.1', port: server.address().port, path: '/mcp' }, res => {
          res.once('data', chunk => {
            try { assert.match(chunk.toString(), /first event/); finishStream(); }
            catch (error) { reject(error); }
          });
          res.on('end', () => { clearTimeout(timer); resolve(); });
        });
        req.on('error', error => { clearTimeout(timer); reject(error); });
        req.end();
      });
    });
    await t.test('does not follow directory junctions outside the build', async () => {
      await symlink(temp, join(root, 'escape'), process.platform === 'win32' ? 'junction' : 'dir');
      assert.equal((await get(server, '/escape/private.txt')).status, 404);
    });
    await close(backend);
    assert.equal((await get(server, '/v1/health')).status, 502);
  } finally {
    await close(server);
    if (backend.listening) await close(backend);
    await rm(temp, { recursive: true, force: true });
  }
});
