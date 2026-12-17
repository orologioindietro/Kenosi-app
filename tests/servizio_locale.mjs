// Il Worker di Kenosis in locale, con D1 simulato su SQLite: per provare due «telefoni» insieme.
import http from 'node:http';
import { DatabaseSync } from 'node:sqlite';
import { readFileSync, copyFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
const RADICE = fileURLToPath(new URL('..', import.meta.url));
import os from 'node:os';
const COPIA = os.tmpdir() + '/kenosis-worker-prova.mjs';
copyFileSync(RADICE + 'servizio/kenosis-worker.js', COPIA);
const w = (await import(COPIA)).default;
const db = new DatabaseSync(':memory:');
db.exec(readFileSync(RADICE + 'servizio/kenosis-tabelle.sql', 'utf8'));
const conv = a => a.map(x => typeof x === 'boolean' ? (x ? 1 : 0) : x);
let coda = Promise.resolve();
const D1 = { prepare(sql) { let args = []; const st = {
  bind(...a) { args = conv(a); return st; },
  async first() { return db.prepare(sql).get(...args) || null; },
  async all() { return { results: db.prepare(sql).all(...args) }; },
  async run() { const r = db.prepare(sql).run(...args); return { meta: { changes: r.changes } }; } }; return st; },
  batch(l) { const go = async () => { db.exec('BEGIN'); try { const out = []; for (const s of l) out.push(await s.run()); db.exec('COMMIT'); return out; } catch (e) { db.exec('ROLLBACK'); throw e; } }; const p = coda.then(go, go); coda = p.catch(() => {}); return p; } };
const env = { DB: D1 };
// 1.8: per provare Effie con un Claude finto (mai quello vero nelle prove)
if (process.env.CLAUDE_KEY) env.CLAUDE_KEY = process.env.CLAUDE_KEY;
if (process.env.CLAUDE_URL) env.CLAUDE_URL = process.env.CLAUDE_URL;
const PORTA = +(process.env.PORTA || 8787), PORTA_SQL = +(process.env.PORTA_SQL || 8788);
const ctx = { waitUntil: p => p.catch(e => console.log('BG', e.message)) };
http.createServer(async (req, res) => {
  let body = []; for await (const c of req) body.push(c);
  const r = await w.fetch(new Request('http://127.0.0.1:' + PORTA + req.url, { method: req.method, headers: Object.assign({}, req.headers, { 'cf-connecting-ip': '127.0.0.1' }), body: ['GET', 'HEAD', 'OPTIONS'].includes(req.method) ? undefined : Buffer.concat(body) }), env, ctx);
  res.writeHead(r.status, Object.fromEntries(r.headers));
  res.end(Buffer.from(await r.arrayBuffer()));
}).listen(PORTA, () => console.log('servizio locale su ' + PORTA));
// un'interrogazione per le prove
http.createServer((req, res) => { const q = decodeURIComponent(req.url.slice(1)); try { res.end(JSON.stringify(db.prepare(q).all())); } catch (e) { res.end('ERR ' + e.message); } }).listen(PORTA_SQL);
