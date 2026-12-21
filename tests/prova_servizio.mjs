// Prova del Worker con un database SQLite vero (node:sqlite, Node 22): tentativi, cambio del codice, copie.
// node --no-warnings tests/prova_servizio.mjs
import { DatabaseSync } from 'node:sqlite';
import { readFileSync, copyFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
import os from 'node:os';
const RADICE = fileURLToPath(new URL('..', import.meta.url));
const COPIA = os.tmpdir() + '/kenosis-worker-prova-servizio.mjs';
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
const fondo = [];
const ctx = { waitUntil: p => fondo.push(p.catch(e => { throw new Error('lavoro in sottofondo: ' + e.message); })) };
const sha = async t => [...new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(t)))].map(b => b.toString(16).padStart(2, '0')).join('');
const T1 = 'a'.repeat(64), T2 = 'b'.repeat(64), SBAGLIATO = 'f'.repeat(64);
db.prepare("INSERT INTO config (k, v) VALUES ('sale', ?), ('token', ?)").run('c'.repeat(32), await sha(T1));
for (let i = 0; i < 5; i++) db.prepare('INSERT INTO record (id, agg, ver, dati) VALUES (?, ?, ?, ?)').run('rec00' + i, '2026-12-0' + (i + 1), i + 1, 'vecchio' + i);
db.prepare("INSERT INTO file (id, dati, creato) VALUES ('rec001', 'filevecchio', 'x')").run();
db.prepare("INSERT INTO dispositivo (id) VALUES ('telmio1'), ('telperso')").run();
const call = async (m, path, body, tok = T1, ip = '10.0.0.1', testo = false) => {
  const r = await w.fetch(new Request('https://x.dev' + path, { method: m, headers: { 'X-Kenosis-Token': tok, 'Content-Type': testo ? 'text/plain' : 'application/json', 'CF-Connecting-IP': ip }, body: body === undefined ? undefined : (testo ? body : JSON.stringify(body)) }), env, ctx);
  return { s: r.status, j: await r.json().catch(() => null), h: r.headers };
};
let ok = 0;
const prova = async (nome, fn) => { await fn(); ok++; console.log('ok', nome); };

await prova('download con la data della modifica', async () => {
  const r = await call('GET', '/api/cambi?da=0');
  assert.equal(r.s, 200); assert.equal(r.j.record.length, 5); assert.equal(typeof r.j.record[0].agg, 'string');
  assert.ok(r.h.get('Access-Control-Expose-Headers').includes('Date'));
});
await prova('blocco dopo 20 tentativi sbagliati, solo per quell\'indirizzo', async () => {
  for (let i = 0; i < 20; i++) assert.equal((await call('POST', '/api/verifica', {}, SBAGLIATO, '6.6.6.6')).s, 401);
  assert.equal((await call('POST', '/api/verifica', {}, SBAGLIATO, '6.6.6.6')).s, 429);
  assert.equal((await call('POST', '/api/verifica', {}, T1, '6.6.6.6')).s, 429);
  assert.equal((await call('POST', '/api/verifica', {}, T1, '10.0.0.1')).s, 200);
});
const lotto = '0123456789abcdef';
await prova('cambio del codice: lotto incompleto rifiutato', async () => {
  assert.equal((await call('POST', '/api/ruota/prepara', { lotto, record: [0, 1, 2, 3].map(i => ({ id: 'rec00' + i, agg: '2026-12-0' + (i + 1), dati: 'nuovo' + i })) })).s, 200);
  const r = await call('POST', '/api/ruota/conferma', { lotto, sale: 'd'.repeat(32), token: T2, verAttesa: 5, dispositivo: 'telmio1' });
  assert.equal(r.s, 409); assert.equal(r.j.errore, 'incompleto');
});
await prova('cambio del codice: dati cambiati nel frattempo', async () => {
  assert.equal((await call('POST', '/api/ruota/prepara', { lotto, record: [{ id: 'rec004', agg: '2026-12-05', dati: 'nuovo4' }] })).s, 200);
  assert.equal((await call('PUT', '/api/ruota/file/' + lotto + '/rec001', 'filenuovo', T1, '10.0.0.1', true)).s, 200);
  const r = await call('POST', '/api/ruota/conferma', { lotto, sale: 'd'.repeat(32), token: T2, verAttesa: 4, dispositivo: 'telmio1' });
  assert.equal(r.s, 409); assert.equal(r.j.errore, 'cambiato');
});
await prova('cambio del codice riuscito', async () => {
  assert.equal((await call('POST', '/api/ruota/conferma', { lotto, sale: 'd'.repeat(32), token: T2, verAttesa: 5, dispositivo: 'telmio1' })).s, 200);
  const rec = db.prepare('SELECT id, ver, dati FROM record ORDER BY id').all();
  assert.deepEqual(rec.map(r => r.dati), ['nuovo0', 'nuovo1', 'nuovo2', 'nuovo3', 'nuovo4']);
  assert.ok(rec.every(r => r.ver > 5));
  assert.equal(db.prepare('SELECT dati FROM file').get().dati, 'filenuovo');
  assert.deepEqual(db.prepare('SELECT id FROM dispositivo').all().map(r => r.id), ['telmio1']);
  assert.equal((await call('POST', '/api/verifica', {}, T1)).s, 401);
  assert.equal((await call('POST', '/api/verifica', {}, T2)).s, 200);
  assert.equal((await call('GET', '/api/stato')).j.sale, 'd'.repeat(32));
});
await prova('copia del giorno (dopo le 3)', async () => {
  await w.scheduled({}, env, ctx);
  await Promise.all(fondo);
  const ora = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Rome', hour: '2-digit', hourCycle: 'h23' }).format(new Date());
  const n = db.prepare('SELECT COUNT(*) AS n FROM copie').get().n;
  if (Number(ora) >= 3) assert.equal(n, 5); else assert.equal(n, 0);
});
// 1.5 — notifiche: tre messaggi scritti di fila devono dare tre avvisi (prima, uno ogni 15 secondi: gli altri si perdevano),
// ognuno con il codice del suo messaggio; lo stato degli avvisi dice quali telefoni hanno l'iscrizione.
await prova('tre messaggi di fila: tre avvisi, ognuno col suo messaggio', async () => {
  await Promise.all(fondo); fondo.length = 0;
  const inviati = [];
  const fetchVero = globalThis.fetch;
  globalThis.fetch = async (url, opz) => { if (String(url).startsWith('https://push.prova/')) { inviati.push({ url: String(url), corpo: opz && opz.body }); return new Response(null, { status: 201 }); } return fetchVero(url, opz); };
  try {
    for (const id of ['telmio1', 'telrita1']) assert.equal((await call('POST', '/api/dispositivo', { id, sub: { endpoint: 'https://push.prova/' + id }, ora: '08:30', momenti: [], novita: true }, T2)).s, 200);
    for (const rif of ['msguno001', 'msgdue002', 'msgtre003']) assert.equal((await call('POST', '/api/campanello', { dispositivo: 'telmio1', rif }, T2)).s, 200);
    await Promise.all(fondo); fondo.length = 0;
    const aRita = inviati.filter(x => x.url.endsWith('/telrita1'));
    assert.equal(aRita.length, 3, 'Rita deve ricevere 3 avvisi, non ' + aRita.length);
    assert.equal(inviati.filter(x => x.url.endsWith('/telmio1')).length, 0, 'chi scrive non riceve il suo avviso');
    const st = await call('GET', '/api/avvisi-stato?id=telrita1', undefined, T2);
    assert.equal(st.j.versione, 13);
    assert.ok(Array.isArray(st.j.telefoni) && st.j.telefoni.some(t => t.id === 'telrita1' && t.sub === true), 'lo stato degli avvisi elenca i telefoni con l\'iscrizione');
  } finally { globalThis.fetch = fetchVero; }
});
// 1.5 — avvisi per tipo: chi spegne i messaggi non riceve i campanelli della chat; i telefoni di prima
// (che mandano solo novita sì/no) continuano a riceverli.
await prova('avvisi per tipo: chi spegne i messaggi non li riceve, i telefoni vecchi sì', async () => {
  await Promise.all(fondo); fondo.length = 0;
  const inviati = [];
  const fetchVero = globalThis.fetch;
  globalThis.fetch = async (url, opz) => { if (String(url).startsWith('https://push.prova/')) { inviati.push(String(url)); return new Response(null, { status: 201 }); } return fetchVero(url, opz); };
  try {
    await call('POST', '/api/dispositivo', { id: 'telzitto1', sub: { endpoint: 'https://push.prova/telzitto1' }, ora: '08:30', momenti: [], novita: true, chat: false, posta: true }, T2);
    await call('POST', '/api/dispositivo', { id: 'telvecchio1', sub: { endpoint: 'https://push.prova/telvecchio1' }, ora: '08:30', momenti: [], novita: false }, T2);
    assert.equal((await call('POST', '/api/campanello', { dispositivo: 'telmio1', rif: 'msgcinque5' }, T2)).s, 200);
    await Promise.all(fondo); fondo.length = 0;
    assert.ok(!inviati.some(u => u.endsWith('/telzitto1')), 'messaggi spenti: niente campanello');
    assert.ok(inviati.some(u => u.endsWith('/telvecchio1')), 'telefono con la versione di prima: i messaggi arrivano');
    const st = await call('GET', '/api/avvisi-stato?id=telzitto1', undefined, T2);
    const z = st.j.telefoni.find(t => t.id === 'telzitto1');
    assert.deepEqual([z.novita, z.chat, z.posta], [true, false, true]);
  } finally { globalThis.fetch = fetchVero; }
});
// 1.6 — il campanello viaggia con il messaggio: una sola chiamata, subito. Prima il telefono suonava
// dopo aver scaricato le novità, e se l'iPhone si bloccava a metà il campanello partiva ore dopo o mai.
await prova('1.6: il campanello parte con il messaggio, urgente, solo per i messaggi di quell\'invio', async () => {
  await Promise.all(fondo); fondo.length = 0;
  const inviati = [];
  const fetchVero = globalThis.fetch;
  globalThis.fetch = async (url, opz) => { if (String(url).startsWith('https://push.prova/')) { inviati.push({ url: String(url), h: (opz && opz.headers) || {} }); return new Response(null, { status: 201 }); } return fetchVero(url, opz); };
  try {
    const r = await call('POST', '/api/invia', { dispositivo: 'telmio1', avvisa: false, campanello: ['msgsei0006', 'nonce0000x', 'x'], record: [{ id: 'msgsei0006', agg: '2026-12-04T19:00:00.000Z', dati: 'cifrato' }, { id: 'lettomio01', agg: '2026-12-04T19:00:00.000Z', dati: 'cifrato' }] }, T2);
    assert.equal(r.s, 200);
    assert.equal(r.j.campanelli, 1, 'suona solo il messaggio che è davvero in questo invio');
    await Promise.all(fondo); fondo.length = 0;
    assert.ok(inviati.some(x => x.url.endsWith('/telrita1')), 'Rita riceve il campanello');
    assert.ok(!inviati.some(x => x.url.endsWith('/telmio1')), 'chi scrive non riceve il suo avviso');
    assert.ok(!inviati.some(x => x.url.endsWith('/telzitto1')), 'chi ha spento i messaggi non lo riceve');
    assert.equal(inviati.filter(x => x.url.endsWith('/telrita1')).length, 1, 'un avviso per messaggio, non per il «letto»');
    assert.ok(inviati.every(x => x.h.Urgency === 'high'), 'gli avvisi sono urgenti: l\'iPhone non li trattiene');
    // il messaggio è già sul servizio quando il campanello suona: il telefono di Rita lo trova subito
    assert.equal(db.prepare("SELECT COUNT(*) AS n FROM record WHERE id = 'msgsei0006'").get().n, 1);
    // un invio senza campanello (le app di prima, le cose di servizio) non suona
    inviati.length = 0;
    const r2 = await call('POST', '/api/invia', { dispositivo: 'telmio1', avvisa: false, record: [{ id: 'lettomio01', agg: '2026-12-04T19:00:01.000Z', dati: 'cifrato' }] }, T2);
    assert.equal(r2.j.campanelli, 0);
    await Promise.all(fondo); fondo.length = 0;
    assert.equal(inviati.length, 0);
  } finally { globalThis.fetch = fetchVero; }
});
// 1.5 — emergenza: «Cancella tutti i dati». Senza la conferma non fa niente; con la conferma svuota tutto,
// toglie il codice (il token di prima non apre più niente) e lascia solo la data, che /api/stato mostra.
// 10: Effie. Un Claude finto al posto di quello vero: si guarda cosa riceve e cosa torna al telefono.
await prova('Effie: senza chiave è spenta, con la chiave propone solo azioni con codici veri, senza salvare la frase', async () => {
  const contesto = { oggi: '2026-12-17', ospiti: [{ c: 'O1' }, { c: 'O2' }], cose: [{ c: 'V1', nome: 'Bolletta della luce', quando: '2026-12-20', importo: 80.5, pagamento: true }, { c: 'V2', nome: 'Ricetta da ritirare', quando: '2026-12-17' }] };
  const corpo = { testo: 'ho pagato la bolletta della luce e la pressione di O2 130/80 e 126/78', contesto, storia: [{ chi: 'tu', testo: 'ciao' }, { chi: 'effie', testo: 'Ciao! Dimmi pure.' }] };
  assert.equal((await call('POST', '/api/effie', corpo, SBAGLIATO, '10.7.7.7')).s, 401, 'senza il codice della comunità: niente');
  const spenta = await call('POST', '/api/effie', corpo, T2);
  assert.equal(spenta.s, 503); assert.equal(spenta.j.errore, 'effie-spenta');
  const veroFetch = globalThis.fetch;
  let arrivato = null, risposta = null;
  globalThis.fetch = async (url, opz) => { arrivato = { url: String(url), h: opz.headers, b: JSON.parse(opz.body) }; return risposta(); };
  env.CLAUDE_KEY = 'chiave-di-prova'; env.CLAUDE_URL = 'https://claude.finto/v1/messages';
  try {
    risposta = () => new Response(JSON.stringify({ content: [
      { type: 'text', text: 'Fatto! Controlla e conferma.' },
      { type: 'tool_use', name: 'segna_fatto', input: { cosa: 'V1' } },
      { type: 'tool_use', name: 'segna_fatto', input: { cosa: 'V1' } },                 // doppione: una volta sola
      { type: 'tool_use', name: 'segna_fatto', input: { cosa: 'V99' } },                // codice inventato: via
      { type: 'tool_use', name: 'aggiungi_misura', input: { ospite: 'O2', tipo: 'pressione', misurazioni: ['130/80', '126/78'] } },
      { type: 'tool_use', name: 'aggiungi_misura', input: { ospite: 'O9', tipo: 'pressione', misurazioni: ['120/70'] } },   // ospite che non c'è
      { type: 'tool_use', name: 'cancella_tutto', input: {} }                                 // strumento che non esiste
    ] }), { status: 200 });
    const r = await call('POST', '/api/effie', corpo, T2);
    assert.equal(r.s, 200);
    assert.deepEqual(r.j.azioni, [{ tipo: 'fatto', cosa: 'V1' }, { tipo: 'misura', ospite: 'O2', misura: 'pressione', nome: null, misurazioni: ['130/80', '126/78'] }]);
    assert.equal(r.j.testo, 'Fatto! Controlla e conferma.');
    assert.equal(arrivato.url, 'https://claude.finto/v1/messages');
    assert.equal(arrivato.h['x-api-key'], 'chiave-di-prova');
    assert.equal(arrivato.b.model, 'claude-haiku-5-5');
    assert.ok(arrivato.b.tools.length === 4 && /Sei Effie/.test(arrivato.b.system));
    assert.ok(arrivato.b.messages[0].content.includes('ho pagato la bolletta') && arrivato.b.messages[0].content.includes('Effie: Ciao! Dimmi pure.'));
    // la frase non resta da nessuna parte nel database
    const tutto = JSON.stringify(db.prepare('SELECT * FROM config').all()) + JSON.stringify(db.prepare('SELECT * FROM record').all());
    assert.ok(!tutto.includes('bolletta della luce') && !tutto.includes('130/80'), 'la frase non si salva');
    // 11: i moduli da preparare. Passano solo moduli e campi che esistono, e ospiti/cose con codici veri.
    risposta = () => new Response(JSON.stringify({ content: [
      { type: 'tool_use', name: 'prepara_modulo', input: { modulo: 'medicina', riassunto: 'Brufen per O2, domani alle 18',
        campi: { nome: 'Brufen', ospite: 'O2', giorni_tipo: 'tutti', ora: ['18:00'], dal: '2026-12-18', al: '2026-12-18', segreto: 'x', inCasa: '' } } },
      { type: 'tool_use', name: 'prepara_modulo', input: { modulo: 'visita', riassunto: 'visita', campi: { ospite: 'O9', data: '2026-12-20' } } },   // ospite inventato: il campo resta vuoto
      { type: 'tool_use', name: 'prepara_modulo', input: { modulo: 'pagato', cosa: 'V77', riassunto: 'x', campi: { importo: '82' } } },        // cosa inventata: via
      { type: 'tool_use', name: 'prepara_modulo', input: { modulo: 'pagato', cosa: 'V1', riassunto: 'luce', campi: { importo: '82', come: 'Bonifico' } } },
      { type: 'tool_use', name: 'prepara_modulo', input: { modulo: 'cancella', riassunto: 'x', campi: { tutto: true } } },                     // modulo che non esiste: via
      { type: 'tool_use', name: 'prepara_modulo', input: { modulo: 'nota', riassunto: 'x', campi: { boh: 'x' } } }                              // nessun campo valido: via
    ] }), { status: 200 });
    const mod = await call('POST', '/api/effie', corpo, T2);
    assert.deepEqual(mod.j.azioni, [
      { tipo: 'modulo', modulo: 'medicina', cosa: null, riassunto: 'Brufen per O2, domani alle 18', campi: { nome: 'Brufen', ospite: 'O2', giorni_tipo: 'tutti', ora: ['18:00'], dal: '2026-12-18', al: '2026-12-18' } },
      { tipo: 'modulo', modulo: 'visita', cosa: null, riassunto: 'visita', campi: { data: '2026-12-20' } },
      { tipo: 'modulo', modulo: 'pagato', cosa: 'V1', riassunto: 'luce', campi: { importo: '82', come: 'Bonifico' } }]);
    assert.ok(arrivato.b.tools.some(t => t.name === 'prepara_modulo') && /Moduli di prepara_modulo/.test(arrivato.b.system));
    // 12: modificare cose esistenti e aprire pagine, solo con codici veri e del tipo giusto
    const ctx2 = Object.assign({}, contesto, { terapie: [{ c: 'F1', ospite: 'O2', nome: 'Brufen' }], visite: [{ c: 'W1', ospite: 'O1', tipo: 'Dentista', data: '2026-12-22' }] });
    risposta = () => new Response(JSON.stringify({ content: [
      { type: 'tool_use', name: 'prepara_modulo', input: { modulo: 'visita', modifica: 'W1', riassunto: 'sposto a venerdì', campi: { data: '2026-12-26' } } },
      { type: 'tool_use', name: 'prepara_modulo', input: { modulo: 'medicina', modifica: 'F1', riassunto: 'alle 20', campi: { ora: ['20:00'] } } },
      { type: 'tool_use', name: 'prepara_modulo', input: { modulo: 'visita', modifica: 'F1', riassunto: 'tipo sbagliato', campi: { data: '2026-12-26' } } },   // una medicina nel modulo visita: via
      { type: 'tool_use', name: 'prepara_modulo', input: { modulo: 'medicina', modifica: 'F9', riassunto: 'inventata', campi: { ora: ['20:00'] } } },          // codice che non c'è: via
      { type: 'tool_use', name: 'prepara_modulo', input: { modulo: 'nota', modifica: 'V1', riassunto: 'le note non si modificano', campi: { testo: 'x' } } },   // via
      { type: 'tool_use', name: 'apri_pagina', input: { pagina: 'terapia', ospite: 'O2' } },
      { type: 'tool_use', name: 'apri_pagina', input: { pagina: 'cosa', cosa: 'W1' } },
      { type: 'tool_use', name: 'apri_pagina', input: { pagina: 'terapia', ospite: 'O7' } },          // ospite che non c'è: via
      { type: 'tool_use', name: 'apri_pagina', input: { pagina: 'impostazioni' } },                   // pagina non permessa: via
      { type: 'tool_use', name: 'apri_pagina', input: { pagina: 'scadenze' } }
    ] }), { status: 200 });
    const mod2 = await call('POST', '/api/effie', Object.assign({}, corpo, { contesto: ctx2 }), T2);
    assert.deepEqual(mod2.j.azioni, [
      { tipo: 'modulo', modulo: 'visita', cosa: null, riassunto: 'sposto a venerdì', campi: { data: '2026-12-26' }, modifica: 'W1' },
      { tipo: 'modulo', modulo: 'medicina', cosa: null, riassunto: 'alle 20', campi: { ora: ['20:00'] }, modifica: 'F1' },
      { tipo: 'pagina', pagina: 'terapia', ospite: 'O2', cosa: null },
      { tipo: 'pagina', pagina: 'cosa', ospite: null, cosa: 'W1' },
      { tipo: 'pagina', pagina: 'scadenze', ospite: null, cosa: null }]);
    assert.ok(/Non puoi cancellare niente/.test(arrivato.b.system) && arrivato.b.tools.some(t => t.name === 'apri_pagina'));
    // 13 (1.8.4): le pagine «solo per me»: solo genere, testo, data, entro; non si modificano da Effie
    risposta = () => new Response(JSON.stringify({ content: [
      { type: 'tool_use', name: 'prepara_modulo', input: { modulo: 'personale', riassunto: 'una pagina del tuo diario', campi: { genere: 'diario', testo: 'Oggi giornata lunga', data: '2026-12-21', ospite: 'O1', chi: 'Rita' } } },
      { type: 'tool_use', name: 'prepara_modulo', input: { modulo: 'personale', modifica: 'V1', riassunto: 'non si modifica', campi: { testo: 'x' } } }   // via
    ] }), { status: 200 });
    const mod3 = await call('POST', '/api/effie', corpo, T2);
    assert.deepEqual(mod3.j.azioni, [{ tipo: 'modulo', modulo: 'personale', cosa: null, riassunto: 'una pagina del tuo diario', campi: { genere: 'diario', testo: 'Oggi giornata lunga', data: '2026-12-21' } }]);
    assert.ok(/modulo «personale»/.test(arrivato.b.system) && /diario della casa, che leggono tutti/.test(arrivato.b.system), 'Effie sa che le cose personali non vanno nel diario di tutti');
    assert.ok(/non ha senso come persona/.test(arrivato.b.system), 'Effie sa che un codice può essere una parola normale');
    assert.ok(arrivato.b.tools.find(t => t.name === 'prepara_modulo').input_schema.properties.modulo.enum.includes('personale'));
    // Claude occupato o chiave sbagliata: un errore chiaro, niente azioni
    risposta = () => new Response('{}', { status: 529 });
    assert.equal((await call('POST', '/api/effie', corpo, T2)).j.errore, 'effie-occupata');
    risposta = () => new Response('{}', { status: 401 });
    assert.equal((await call('POST', '/api/effie', corpo, T2)).j.errore, 'effie-chiave');
    // frasi troppo lunghe o vuote
    assert.equal((await call('POST', '/api/effie', { testo: 'x'.repeat(700), contesto }, T2)).s, 400);
    assert.equal((await call('POST', '/api/effie', { testo: '  ', contesto }, T2)).s, 400);
    // il tetto di domande al giorno
    risposta = () => new Response(JSON.stringify({ content: [{ type: 'text', text: 'Ciao' }] }), { status: 200 });
    db.prepare("INSERT INTO config (k, v) VALUES ('effieGiorno', ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v").run(JSON.stringify({ g: new Date().toISOString().slice(0, 10), n: 299 }));
    const ultima = await call('POST', '/api/effie', corpo, T2);
    assert.equal(ultima.s, 200); assert.equal(ultima.j.restanti, 0);
    const stanca = await call('POST', '/api/effie', corpo, T2);
    assert.equal(stanca.s, 429); assert.equal(stanca.j.errore, 'effie-stanca');
    db.prepare("DELETE FROM config WHERE k = 'effieGiorno'").run();
  } finally { globalThis.fetch = veroFetch; delete env.CLAUDE_KEY; delete env.CLAUDE_URL; }
});

await prova('cancella tutti i dati: servizio vuoto, codice tolto, data visibile ai telefoni', async () => {
  await Promise.all(fondo); fondo.length = 0;
  assert.equal((await call('POST', '/api/azzera', { conferma: 'CANCELLA' })).s, 401, 'senza token: niente');
  assert.equal((await call('POST', '/api/azzera', { conferma: 'si' }, T2)).s, 400, 'senza la parola: niente');
  const prima = await call('GET', '/api/cambi?da=0', undefined, T2);
  assert.ok(prima.j.record.length > 0, 'prima ci sono dati');
  // 9: le copie della notte restano dopo «Cancella tutto»
  await env.DB.prepare('CREATE TABLE IF NOT EXISTS copie (giorno TEXT NOT NULL, id TEXT NOT NULL, agg TEXT, ver INTEGER, dati TEXT, PRIMARY KEY (giorno, id))').run();
  await env.DB.prepare("INSERT OR REPLACE INTO copie (giorno, id, agg, ver, dati) VALUES ('2026-12-01', 'copiaprova1', '', 1, 'cifrato')").run();
  const copiePrima = (await env.DB.prepare('SELECT COUNT(*) AS n FROM copie').first()).n;
  const r = await call('POST', '/api/azzera', { conferma: 'CANCELLA' }, T2);
  assert.equal(r.s, 200);
  assert.equal((await env.DB.prepare('SELECT COUNT(*) AS n FROM copie').first()).n, copiePrima, 'le copie della notte restano');
  const st = await call('GET', '/api/stato');
  assert.equal(st.j.pronto, false);
  assert.equal(st.j.azzerato, r.j.azzerato);
  assert.equal((await call('GET', '/api/cambi?da=0', undefined, T2)).s, 401, 'il codice di prima non apre più niente');
  const n = await env.DB.prepare("SELECT (SELECT COUNT(*) FROM record) + (SELECT COUNT(*) FROM file) + (SELECT COUNT(*) FROM arrivi) + (SELECT COUNT(*) FROM dispositivo) AS n").first();
  assert.equal(n.n, 0, 'servizio vuoto');
  // un telefono rimasto indietro (o l'app 0.7) riprova di continuo con il token di prima: non deve chiudere fuori la casa
  for (let i = 0; i < 30; i++) assert.equal((await call('GET', '/api/cambi?da=0', undefined, T2, '10.9.9.9')).s, 401);
  assert.equal((await call('GET', '/api/cambi?da=0', undefined, SBAGLIATO, '10.9.9.9')).s, 401, 'il token di prima non conta come tentativo sbagliato');
  // chi invece prova codici a caso viene fermato come prima
  for (let i = 0; i < 20; i++) await call('GET', '/api/cambi?da=0', undefined, (i + 10).toString(16).padStart(2, '0').repeat(32), '10.9.9.8');
  assert.equal((await call('GET', '/api/cambi?da=0', undefined, SBAGLIATO, '10.9.9.8')).s, 429, 'i codici a caso contano');
  const st2 = await call('GET', '/api/stato');
  assert.ok(typeof st2.j.ora === 'string' && st2.j.ora > st2.j.azzerato, 'il servizio dice la sua ora');
});
await Promise.all(fondo);
console.log(ok + ' prove superate');
