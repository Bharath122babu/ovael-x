// Loopback server for testing a built frontend, including through a local tunnel.
// Public production hosting uses the existing Caddy/Docker deployment.
import { createServer, request } from 'node:http';
import { createReadStream } from 'node:fs';
import { realpath, stat } from 'node:fs/promises';
import { dirname, extname, isAbsolute, relative, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { createGzip } from 'node:zlib';
import { pipeline } from 'node:stream';

const here = dirname(fileURLToPath(import.meta.url));
const types = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.json': 'application/json', '.svg': 'image/svg+xml',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp',
  '.ico': 'image/x-icon', '.woff2': 'font/woff2', '.woff': 'font/woff', '.ttf': 'font/ttf', '.mp4': 'video/mp4' };
const security = {
  'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'no-referrer', 'X-Frame-Options': 'DENY',
  'Content-Security-Policy': "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:; connect-src 'self'; worker-src 'self' blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'",
};
const apiPath = /^\/(?:v1(?:\/|$)|mcp(?:\/|$)|health(?:\/|$)|readyz(?:\/|$))/;
function acceptsGzip(value = '') {
  return value.split(',').some(entry => {
    const [encoding, ...parameters] = entry.trim().split(';');
    const quality = parameters.find(p => p.trim().startsWith('q='));
    return encoding === 'gzip' && (!quality || Number(quality.trim().slice(2)) > 0);
  });
}
function end(res, status, message) {
  res.writeHead(status, { ...security, 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store' });
  res.end(message);
}
function proxy(req, res, backend) {
  // Stream uploads, SSE/MCP, and responses; preserve Set-Cookie as separate headers.
  const headers = { ...req.headers, host: backend.host };
  for (const name of ['connection', 'keep-alive', 'proxy-authorization', 'proxy-connection',
    'te', 'trailer', 'transfer-encoding', 'upgrade', ...(req.headers.connection || '').split(',').map(s => s.trim().toLowerCase())]) delete headers[name];
  const upstream = request({ hostname: backend.hostname, port: backend.port,
    method: req.method, path: req.url, headers }, incoming => {
    res.writeHead(incoming.statusCode || 502, { ...incoming.headers, 'Cache-Control': 'no-store' });
    pipeline(incoming, res, () => {});
  });
  upstream.on('error', () => {
    if (!res.headersSent) end(res, 502, 'Backend unavailable. Start the API on 127.0.0.1:8000.');
    else res.destroy();
  });
  req.on('aborted', () => upstream.destroy());
  res.on('close', () => { if (!res.writableEnded) upstream.destroy(); });
  req.pipe(upstream);
}

export async function createBuiltServer({ root = resolve(here, '../dist'), backend = 'http://127.0.0.1:8000' } = {}) {
  const base = await realpath(root);
  await stat(resolve(base, 'index.html')); // Fail clearly before binding without a build.
  const target = new URL(backend);
  if (target.protocol !== 'http:' || !['127.0.0.1', 'localhost'].includes(target.hostname)) {
    throw new Error('The local test proxy requires a loopback HTTP backend.');
  }
  const server = createServer(async (req, res) => {
    if (apiPath.test((req.url || '').split('?')[0])) return proxy(req, res, target);
    if (!['GET', 'HEAD'].includes(req.method)) return end(res, 405, 'Method not allowed');
    try {
      const pathname = decodeURIComponent((req.url || '/').split('?')[0]);
      if (!pathname.startsWith('/') || /[\\:\0]/.test(pathname) || pathname.split('/').some(s => s === '..' || s.startsWith('.'))) {
        return end(res, 400, 'Invalid path');
      }
      let file = resolve(base, '.' + pathname);
      // Only extensionless document routes fall back to the SPA, never missing assets/API.
      if (!extname(pathname) && !pathname.startsWith('/assets/')) file = resolve(base, 'index.html');
      file = await realpath(file);
      const within = relative(base, file);
      if (within.startsWith('..') || isAbsolute(within)) return end(res, 404, 'Not found');
      const info = await stat(file);
      if (!info.isFile()) return end(res, 404, 'Not found');
      const extension = extname(file);
      const etag = `W/"${info.size.toString(16)}-${Math.trunc(info.mtimeMs).toString(16)}"`;
      const immutable = /^\/assets\/[^/]+-[\w-]{8,}\.[\w]+$/.test(pathname);
      const headers = { ...security, 'Content-Type': types[extension] || 'application/octet-stream',
        'Cache-Control': immutable ? 'public, max-age=31536000, immutable' : 'no-cache',
        'Vary': 'Accept-Encoding', 'ETag': etag };
      if (req.headers['if-none-match'] === etag) { res.writeHead(304, headers); return res.end(); }
      const gzip = info.size > 1024 && acceptsGzip(req.headers['accept-encoding']) && ['.html', '.js', '.css', '.json', '.svg'].includes(extension);
      if (gzip) headers['Content-Encoding'] = 'gzip';
      else headers['Content-Length'] = info.size;
      res.writeHead(200, headers);
      if (req.method === 'HEAD') return res.end();
      const source = createReadStream(file);
      if (gzip) pipeline(source, createGzip(), res, () => {});
      else pipeline(source, res, () => {});
    } catch (error) {
      if (res.headersSent) return res.destroy();
      end(res, error instanceof URIError ? 400 : 404, 'Not found');
    }
  });
  server.on('upgrade', (_req, socket) => socket.end('HTTP/1.1 426 Upgrade Required\r\nConnection: close\r\n\r\n'));
  return server;
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  const server = await createBuiltServer();
  const port = Number(process.env.PORT || 5173);
  server.listen(port, '127.0.0.1', () => console.log(`Built OVAEL-X: http://127.0.0.1:${port} (API: 127.0.0.1:8000)`));
}
