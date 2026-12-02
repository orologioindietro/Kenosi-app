/* Kenosis 1.0 (versione di prova, cartella nuova/) — service worker
   1) tiene l'app disponibile anche senza rete;
   2) mostra gli avvisi. Il testo lo prepara l'app (sul telefono) e lo lascia qui:
      dal servizio online arriva solo un "campanello" vuoto, all'ora giusta.
      Senza sincronizzazione, Chrome lo sveglia una o due volte al giorno. */

const CACHE = 'kenosis-nuova-v3';
const FILE = ['./', './index.html', './manifest.webmanifest', '../icon-192.png', '../icon-512.png', '../icon-maskable-512.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(FILE)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys()
      .then(chiavi => Promise.all(chiavi.filter(k => k.startsWith('kenosis-nuova-') && k !== CACHE).map(k => caches.delete(k))))   // solo le proprie: le altre sono dell'app di sempre
      .then(() => self.clients.claim())
  );
});
self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET' || new URL(req.url).origin !== location.origin) return;
  if (req.mode === 'navigate') {
    // Prima la rete, così gli aggiornamenti arrivano; senza rete, la copia salvata.
    e.respondWith(
      // "no-cache": chiede sempre al sito se c'è una versione nuova (senza aspettare i 10 minuti di GitHub)
      fetch(req.url, { cache: 'no-cache', credentials: 'same-origin' })
        .then(res => { if (!res.ok) throw new Error('HTTP ' + res.status); const copia = res.clone(); caches.open(CACHE).then(c => c.put('./index.html', copia)); return res; })
        .catch(() => caches.match('./index.html'))
    );
    return;
  }
  e.respondWith(caches.match(req, { ignoreSearch: true }).then(r => r || fetch(req)));
});

/* ------------------------------------------------ avvisi */

const STORES = ['voci', 'eventi', 'ospiti', 'documenti', 'farmaci', 'servizi', 'somministrazioni', 'visite', 'parametri', 'lista', 'kv', 'coda'];
const pad = n => String(n).padStart(2, '0');
const iso = d => d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate());
const momentoDi = d => iso(d) + 'T' + pad(d.getHours()) + ':' + pad(d.getMinutes());

function apriDB() {
  return new Promise((resolve, reject) => {
    const r = indexedDB.open('kenosis', 3);
    r.onupgradeneeded = () => {
      STORES.forEach(s => { if (!r.result.objectStoreNames.contains(s)) r.result.createObjectStore(s, { keyPath: 'id' }); });
    };
    r.onsuccess = () => { const db = r.result; db.onversionchange = () => db.close(); resolve(db); };
    r.onerror = () => reject(r.error);
  });
}
function leggi(db, id) {
  return new Promise((resolve, reject) => {
    const req = db.transaction('kv', 'readonly').objectStore('kv').get(id);
    req.onsuccess = () => resolve(req.result ? req.result.v : undefined);
    req.onerror = () => reject(req.error);
  });
}
function scrivi(db, id, v) {
  return new Promise((resolve, reject) => {
    const t = db.transaction('kv', 'readwrite');
    t.objectStore('kv').put({ id, v });
    t.oncomplete = () => resolve();
    t.onerror = () => reject(t.error);
  });
}

// I momenti già passati (fino a 40 minuti fa) e non ancora mostrati.
async function daMostrare(db, finestraMin) {
  const elenco = (await leggi(db, 'momenti')) || [];
  const mostrati = new Set((await leggi(db, 'mostrati')) || []);
  const ora = new Date();
  const da = momentoDi(new Date(ora.getTime() - finestraMin * 60000));
  const a = momentoDi(new Date(ora.getTime() + 2 * 60000));
  return { elenco: elenco.filter(m => m.t > da && m.t <= a && !mostrati.has(m.t + m.x)), mostrati };
}
async function mostra(db, lista, mostrati) {
  if (!lista.length) return false;
  // il più importante prima: terapia, poi solleciti, poi il resto
  const peso = { p: 0, t: 0, s: 1, v: 2, m: 3, r: 4 };
  lista.sort((x, y) => (peso[x.x] ?? 9) - (peso[y.x] ?? 9));
  const titolo = lista[0].x === 't' || lista[0].x === 's' ? 'Kenosis · Medicine' : lista[0].x === 'p' ? 'Kenosis · Prova' : 'Kenosis';
  const corpo = lista.map(m => m.testo).join('\n');
  await self.registration.showNotification(titolo, {
    body: corpo, icon: '../icon-192.png', badge: '../icon-192.png', tag: 'kenosis-' + lista[0].x, renotify: true,
    data: { url: lista[0].x === 't' || lista[0].x === 's' ? './#/oggi' : './' }
  });
  lista.forEach(m => mostrati.add(m.t + m.x));
  await scrivi(db, 'mostrati', [...mostrati].slice(-300));
  return true;
}

self.addEventListener('push', e => { e.waitUntil(suCampanello()); });
async function suCampanello() {
  let fatto = false;
  try {
    const db = await apriDB();
    const { elenco, mostrati } = await daMostrare(db, 45);
    fatto = await mostra(db, elenco, mostrati);
    if (!fatto) fatto = await novitaDalServizio(db);
  } catch (err) { /* sotto, comunque una notifica */ }
  if (!fatto) {
    await self.registration.showNotification('Kenosis', {
      body: 'C\'è qualcosa da vedere: apri l\'app.', icon: '../icon-192.png', badge: '../icon-192.png', tag: 'kenosis-novita', data: { url: './' }
    });
  }
}

// Un campanello senza orario: un messaggio nella chat o posta nuova (fattura, PEC).
// Il telefono chiede al servizio le novità, le apre con la sua chiave e scrive l'avviso.
function daB64(t) { const s = atob(t); const b = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) b[i] = s.charCodeAt(i); return b; }
async function apri(chiave, testo, id) {
  const b = daB64(testo);
  const p = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: b.subarray(0, 12), additionalData: new TextEncoder().encode(id) }, chiave, b.subarray(12));
  return JSON.parse(new TextDecoder().decode(p));
}
// Una richiesta che non risponde non deve bloccare l'avviso: dopo 8 secondi si lascia perdere.
const conTempo = ms => (typeof AbortSignal !== 'undefined' && AbortSignal.timeout ? AbortSignal.timeout(ms) : undefined);
async function novitaDalServizio(db) {
  const sync = await leggi(db, 'sync');
  const token = await leggi(db, 'syncToken');
  const chiave = await leggi(db, 'syncChiave');
  if (!sync || !sync.url || !token || !chiave) return false;
  const io = await leggi(db, 'utente');
  const h = { 'X-Kenosis-Token': token };
  const visti = new Set((await leggi(db, 'msgMostrati')) || []);
  const nuovi = [];
  try {
    const r = await fetch(sync.url + '/api/cambi?da=' + (sync.ultimo || 0), { headers: h, cache: 'no-store', signal: conTempo(8000) });
    if (r.ok) {
      for (const rec of (await r.json()).record || []) {
        try {
          const p = await apri(chiave, rec.dati, rec.id);
          if (p.s === 'messaggi' && p.o && p.o.tipo === 'msg' && p.o.da !== io && !visti.has(p.o.id)) nuovi.push(p.o);
        } catch (e) { /* non è per noi */ }
      }
    }
  } catch (e) { /* senza rete */ }
  if (nuovi.length) {
    nuovi.sort((a, b) => (a.quando || '').localeCompare(b.quando || ''));
    const u = nuovi[nuovi.length - 1];
    // «avvisi discreti»: sullo schermo bloccato solo chi ha scritto, non cosa
    const discreti = !!(await leggi(db, 'avvisiDiscreti'));
    const corpo = discreti ? (nuovi.length === 1 ? 'Ti ha scritto un messaggio: apri l\'app per leggerlo.' : 'Hanno scritto ' + [...new Set(nuovi.map(m => m.da))].join(', ') + '.')
      : nuovi.length === 1 ? u.testo : nuovi.slice(-4).map(m => m.da + ': ' + m.testo).join('\n');
    await self.registration.showNotification(nuovi.length === 1 ? u.da + ' · Kenosis' : 'Kenosis · ' + nuovi.length + ' messaggi nuovi', {
      body: String(corpo).slice(0, 400), icon: '../icon-192.png', badge: '../icon-192.png', tag: 'kenosis-msg', renotify: true, data: { url: './#/messaggi' }
    });
    nuovi.forEach(m => visti.add(m.id));
    await scrivi(db, 'msgMostrati', [...visti].slice(-300));
    return true;
  }
  try {
    const r = await fetch(sync.url + '/api/arrivi-conta', { headers: h, cache: 'no-store', signal: conTempo(6000) });
    const n = r.ok ? (await r.json()).n || 0 : 0;
    if (n > 0) {
      await self.registration.showNotification('Kenosis · Dalla posta', {
        body: n === 1 ? 'È arrivata una cosa nuova (fattura o PEC): apri l\'app per vederla.' : 'Sono arrivate ' + n + ' cose nuove (fatture o PEC): apri l\'app per vederle.',
        icon: '../icon-192.png', badge: '../icon-192.png', tag: 'kenosis-posta', renotify: true, data: { url: './#/mail' }
      });
      return true;
    }
  } catch (e) { /* senza rete */ }
  return false;
}

// Senza sincronizzazione: quando Chrome lo permette, il riepilogo di oggi.
self.addEventListener('periodicsync', e => {
  if (e.tag === 'kenosis-avvisi') e.waitUntil(riepilogoDiOggi());
});
async function riepilogoDiOggi() {
  const db = await apriDB();
  const oggi = iso(new Date());
  const elenco = (await leggi(db, 'momenti')) || [];
  const mostrati = new Set((await leggi(db, 'mostrati')) || []);
  const m = elenco.find(x => x.x === 'm' && x.t.startsWith(oggi) && !mostrati.has(x.t + x.x));
  if (m) await mostra(db, [m], mostrati);
}

self.addEventListener('notificationclick', e => {
  e.notification.close();
  const url = (e.notification.data && e.notification.data.url) || './';
  e.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(finestre => {
      for (const f of finestre) if ('focus' in f) { if ('navigate' in f && url !== './') f.navigate(url).catch(() => {}); return f.focus(); }
      return self.clients.openWindow(url);
    })
  );
});
