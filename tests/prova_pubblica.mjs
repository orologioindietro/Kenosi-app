// 1.8.2 — Prova dello script che pubblica il servizio (servizio/pubblica.mjs) con un Cloudflare FINTO.
// Il registro delle Actions è pubblico: si controlla che non mostri numeri di telefoni, orari, identificativi
// dell'account, email o chiavi, e che le chiavi (Effie) finiscano nei segreti del Worker.
// Uso: node tests/prova_pubblica.mjs   (nessun servizio vero, nessun dato vero)
import http from 'node:http';
import { spawn } from 'node:child_process';
import assert from 'node:assert/strict';

const CONTO = '0123456789abcdef0123456789abcdef';            // identificativo finto (32 cifre esadecimali)
const CHIAVE_FINTA = 'sk-ant-finta-di-prova-1234567890';
const ricevuti = [];
const server = http.createServer((req, res) => {
  let corpo = '';
  req.on('data', d => { corpo += d; });
  req.on('end', () => {
    ricevuti.push({ m: req.method, u: req.url, corpo });
    const ok = result => { res.writeHead(200, { 'content-type': 'application/json' }); res.end(JSON.stringify({ success: true, result })); };
    if (req.url.startsWith('/accounts?')) return ok([{ id: CONTO }]);
    if (req.url === '/accounts/' + CONTO + '/workers/scripts') return ok([{ id: 'kenosis-sync' }]);
    if (req.url.endsWith('/settings')) return ok({ bindings: [{ type: 'd1', name: 'DB', id: 'fedcba9876543210fedcba9876543210' }, { type: 'secret_text', name: 'VAPID' }], compatibility_date: '2024-11-01' });
    if (req.url.endsWith('/schedules')) return ok(req.method === 'GET' ? { schedules: [{ cron: '* * * * *' }] } : {});
    if (req.url.endsWith('/secrets')) return ok({});
    if (req.url.includes('/d1/database/')) {
      const sql = JSON.parse(corpo).sql;
      if (/COUNT/.test(sql)) return ok([{ results: [{ telefoni: 7, conAvvisi: 5, ultimoOrologio: '2026-12-21T11:59:00Z' }] }]);
      return ok([{ results: [] }]);
    }
    if (req.method === 'PUT' && req.url === '/accounts/' + CONTO + '/workers/scripts/kenosis-sync') return ok({});
    res.writeHead(404, { 'content-type': 'application/json' }); res.end(JSON.stringify({ success: false, errors: [{ message: 'non trovato ' + req.url }] }));
  });
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const porta = server.address().port;

const registro = await new Promise((risolvi, rifiuta) => {
  const p = spawn('node', ['--no-warnings', new URL('../servizio/pubblica.mjs', import.meta.url).pathname], {
    env: Object.assign({}, process.env, { CF_API: 'http://127.0.0.1:' + porta, CLOUDFLARE_API_TOKEN: 'token-finto', CLAUDE_API_KEY: CHIAVE_FINTA }) });
  let out = '';
  p.stdout.on('data', d => { out += d; }); p.stderr.on('data', d => { out += d; });
  p.on('close', codice => codice === 0 ? risolvi(out) : rifiuta(new Error('uscita ' + codice + '\n' + out)));
});
server.close();

const ok = m => console.log('ok ' + m);
assert.match(registro, /Codice pubblicato\./); assert.match(registro, /Fatto\./);
ok('lo script pubblica il servizio (Cloudflare finto)');
assert.ok(ricevuti.some(r => r.u.endsWith('/secrets') && JSON.parse(r.corpo).name === 'CLAUDE_KEY' && JSON.parse(r.corpo).text === CHIAVE_FINTA));
ok('la chiave di Effie va nei segreti del Worker');
for (const vietato of [CHIAVE_FINTA, 'sk-ant', CONTO, 'fedcba9876543210', 'cs.effata@gmail.com', '7', '5', '2026-12-21', '* * * * *', 'VAPID', 'DB']) {
  assert.ok(!registro.includes(vietato), 'nel registro pubblico c\'è «' + vietato + '»:\n' + registro);
}
assert.match(registro, /Controllo del database: ok\./);
ok('nel registro pubblico: niente chiavi, identificativi, email, numeri di telefoni, orari né nomi dei collegamenti');
console.log('3 prove superate');
