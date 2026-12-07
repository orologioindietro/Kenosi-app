// Prova del service worker (nuova/sw.js): tre messaggi scritti di fila = tre avvisi, ognuno con la sua etichetta.
// Prima avevano tutti l'etichetta «kenosis-msg» e su iPhone il secondo sostituiva il primo senza suonare.
// Gira in Node, con un piccolo archivio finto al posto di IndexedDB e un servizio finto al posto di Cloudflare.
// node tests/prova_avvisi_chat.mjs
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';
import assert from 'node:assert/strict';
const RADICE = fileURLToPath(new URL('..', import.meta.url));

// --- un IndexedDB minimo: solo quello che usa il service worker
function finto() {
  const dati = { kv: new Map(), voci: new Map(), eventi: new Map(), ospiti: new Map(), servizi: new Map() };
  const req = (fn) => { const r = {}; queueMicrotask(() => { try { r.result = fn(); r.onsuccess && r.onsuccess(); } catch (e) { r.error = e; r.onerror && r.onerror(); } }); return r; };
  const db = {
    objectStoreNames: { contains: s => dati[s] !== undefined },
    transaction(store) {
      const t = { objectStore: s => ({ get: id => req(() => dati[s].get(id)), put: o => { dati[s].set(o.id, o); queueMicrotask(() => t.oncomplete && t.oncomplete()); } }) };
      return t;
    }
  };
  return { dati, indexedDB: { open: () => req(() => db) } };
}

const chiave = await crypto.subtle.generateKey({ name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
const cifra = async (o, id) => {
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const c = new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv, additionalData: new TextEncoder().encode(id) }, chiave, new TextEncoder().encode(JSON.stringify(o))));
  const b = new Uint8Array(12 + c.length); b.set(iv); b.set(c, 12);
  return Buffer.from(b).toString('base64');
};

const { dati, indexedDB } = finto();
dati.kv.set('sync', { id: 'sync', v: { url: 'https://servizio.prova', ultimo: 0 } });
dati.kv.set('syncToken', { id: 'syncToken', v: 'tok' });
dati.kv.set('syncChiave', { id: 'syncChiave', v: chiave });
dati.kv.set('utente', { id: 'utente', v: 'Michele' });

const ora = Date.now();
const msg = (id, testo, min) => ({ s: 'messaggi', o: { id, tipo: 'msg', da: 'Rita', testo, quando: new Date(ora - min * 60000).toISOString() } });
const record = [];
for (const [i, m] of [msg('msguno001', 'Primo messaggio', 3), msg('msgdue002', 'Secondo messaggio', 2), msg('msgtre003', 'Terzo messaggio', 1)].entries())
  record.push({ id: m.o.id, ver: i + 1, dati: await cifra(m, m.o.id) });

const mostrate = [];
const ascolta = {};
const self = {
  addEventListener: (t, f) => { ascolta[t] = f; },
  registration: { showNotification: async (titolo, opz) => { mostrate.push({ titolo, tag: opz.tag, body: opz.body, quando: Date.now() }); }, getNotifications: async () => [] },
  clients: { matchAll: async () => [], claim: async () => {} }, skipWaiting: () => {}, location: { origin: 'https://prova' }
};
let lento = 0;   // millisecondi: un servizio che risponde tardi
const fetch = async (url) => {
  if (lento) { await new Promise(r => setTimeout(r, lento)); return new Response(JSON.stringify({ record: [], ultimo: 0, altri: false })); }
  const u = new URL(url);
  if (u.pathname === '/api/cambi') { const da = Number(u.searchParams.get('da')); const l = record.filter(r => r.ver > da); return new Response(JSON.stringify({ record: l, ultimo: l.length ? l[l.length - 1].ver : da, altri: false })); }
  if (u.pathname === '/api/arrivi-conta') return new Response(JSON.stringify({ n: 0 }));
  return new Response('{}', { status: 404 });
};
const ctx = vm.createContext({ self, indexedDB, fetch, crypto, atob, TextEncoder, TextDecoder, AbortSignal, URL, Response, console, queueMicrotask, setTimeout, Date, JSON, Math, Promise, Set, Map, Array, String, Number, Object, Uint8Array, caches: {} });
vm.runInContext(readFileSync(RADICE + 'nuova/sw.js', 'utf8'), ctx);
const push = async (d) => { let p; ascolta.push({ data: { json: () => d }, waitUntil: x => { p = x; } }); await p; };

let ok = 0;
// primo campanello: i tre messaggi sono già sul servizio → tre avvisi, tre etichette diverse
await push({ k: 'chat', r: 'msguno001' });
assert.equal(mostrate.length, 3, 'tre messaggi, tre avvisi: ' + JSON.stringify(mostrate));
assert.equal(new Set(mostrate.map(m => m.tag)).size, 3, 'ogni avviso con la sua etichetta');
assert.deepEqual(mostrate.map(m => m.body), ['Primo messaggio', 'Secondo messaggio', 'Terzo messaggio']);
assert.ok(mostrate.every(m => m.titolo === '💬 Rita, a tutti'), 'il titolo dice il tipo (💬) e chi scrive: ' + mostrate.map(m => m.titolo));
ok++; console.log('ok tre messaggi di fila: tre avvisi separati');

// il campanello del secondo messaggio arriva dopo: niente doppione, si rimostra lo stesso avviso (stessa etichetta)
mostrate.length = 0;
await push({ k: 'chat', r: 'msgdue002' });
assert.equal(mostrate.length, 1);
assert.equal(mostrate[0].tag, 'kenosis-msg-msgdue002');
assert.equal(mostrate[0].body, 'Secondo messaggio');
ok++; console.log('ok il campanello di un messaggio già mostrato non crea un doppione');

// un messaggio nuovo dopo: avviso nuovo, etichetta nuova
record.push({ id: 'msgqua004', ver: 4, dati: await cifra(msg('msgqua004', 'Quarto messaggio', 0), 'msgqua004') });
mostrate.length = 0;
await push({ k: 'chat', r: 'msgqua004' });
assert.equal(mostrate.length, 1);
assert.equal(mostrate[0].tag, 'kenosis-msg-msgqua004');
ok++; console.log('ok un messaggio successivo ha il suo avviso');

// Le scelte del telefono (Impostazioni → Notifiche) valgono anche qui: un campanello della chat
// trova anche una cosa segnata, ma se «Cose segnate» è spenta non la mostra.
const fatto = (id, nome) => ({ s: 'eventi', o: { id, tipo: 'fatto', chi: 'Rita', nome, data: '2026-12-03', creato: new Date().toISOString() } });
record.push({ id: 'evtcin005', ver: 5, dati: await cifra(fatto('evtcin005', 'Pulizie della cucina'), 'evtcin005') });
record.push({ id: 'msgcin005', ver: 6, dati: await cifra(msg('msgcin005', 'Quinto messaggio', 0), 'msgcin005') });
dati.kv.set('sync', { id: 'sync', v: { url: 'https://servizio.prova', ultimo: 0, novita: false } });
mostrate.length = 0;
await push({ k: 'chat', r: 'msgcin005' });
assert.deepEqual(mostrate.map(m => m.titolo), ['💬 Rita, a tutti'], 'con «Cose segnate» spenta, solo il messaggio: ' + JSON.stringify(mostrate));
ok++; console.log('ok «Cose segnate» spenta: il campanello della chat non mostra le cose fatte');

// e al contrario: messaggi spenti, cose segnate accese
record.push({ id: 'msgsei006', ver: 7, dati: await cifra(msg('msgsei006', 'Sesto messaggio', 0), 'msgsei006') });
record.push({ id: 'evtsei006', ver: 8, dati: await cifra(fatto('evtsei006', 'Spesa fatta'), 'evtsei006') });
dati.kv.set('sync', { id: 'sync', v: { url: 'https://servizio.prova', ultimo: 0, novita: true, avvisiChat: false } });
mostrate.length = 0;
await push({ k: 'novita' });
assert.equal(mostrate.length, 1, JSON.stringify(mostrate));
assert.ok(mostrate[0].titolo.startsWith('✅ ') && !mostrate.some(m => m.titolo.startsWith('💬')), 'con i messaggi spenti, niente 💬: ' + JSON.stringify(mostrate));
ok++; console.log('ok messaggi spenti: niente avvisi della chat');
// 1.6: il servizio risponde dopo 6 secondi. iOS vuole un avviso per ogni campanello, e presto:
// dopo 4 secondi deve partire comunque l'avviso generico del tipo giusto (prima si aspettava fino a 32 secondi).
dati.kv.set('sync', { id: 'sync', v: { url: 'https://servizio.prova', ultimo: 0 } });
lento = 6000; mostrate.length = 0;
const t0 = Date.now();
await push({ k: 'chat', r: 'msglento07' });
assert.equal(mostrate.length, 1, JSON.stringify(mostrate));
assert.ok(mostrate[0].titolo.includes('Nuovo messaggio'), mostrate[0].titolo);
assert.ok(mostrate[0].quando - t0 < 4600, 'avviso generico entro 4 secondi e mezzo: ' + (mostrate[0].quando - t0) + ' ms');
lento = 0;
ok++; console.log('ok servizio lento: l\'avviso generico parte dopo 4 secondi (' + (mostrate[0].quando - t0) + ' ms)');
console.log(ok + ' prove superate');
