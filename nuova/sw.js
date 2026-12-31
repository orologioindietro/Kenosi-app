/* Kenosis 1.5 (versione di prova, cartella nuova/) — service worker
   1) tiene l'app disponibile anche senza rete;
   2) mostra gli avvisi. Il testo lo prepara l'app (sul telefono) e lo lascia qui:
      dal servizio online arriva solo un "campanello" vuoto, all'ora giusta.
      Senza sincronizzazione, Chrome lo sveglia una o due volte al giorno. */

const CACHE = 'kenosis-nuova-v22';
const FILE = ['./', './index.html', './effie.js', './manifest.webmanifest', '../icon-192.png', '../icon-512.png', '../icon-maskable-512.png'];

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
// Il titolo dice di cosa si tratta; il testo, i dettagli. (Il nome dell'app lo scrive già il telefono.)
// Ogni tipo di avviso ha il suo segno all'inizio del titolo, così si riconosce a colpo d'occhio
// sullo schermo bloccato: messaggi, cose segnate dai colleghi, posta, promemoria.
const SEGNO = { msg: '💬', fatti: '✅', posta: '📩', medicine: '💊', giorno: '📋', rifiuti: '🗑️', poco: '⏰', prova: '🔔' };
function titoloDi(m) {
  const ora = x => x ? x.slice(11, 16) : '';
  return { t: SEGNO.medicine + ' Medicine delle ' + ora(m.t), s: SEGNO.medicine + ' Medicine delle ' + ora(m.k || m.t) + ' da segnare', m: SEGNO.giorno + ' Il programma di oggi', r: SEGNO.rifiuti + ' Rifiuti stasera',
    v: SEGNO.poco + ' Tra poco', p: SEGNO.prova + ' Avviso di prova' }[m.x] || SEGNO.poco + ' Promemoria';
}
const maiuscola = t => t ? t.charAt(0).toUpperCase() + t.slice(1) : t;
async function mostra(db, lista, mostrati) {
  if (!lista.length) return false;
  // il più importante prima: terapia, poi solleciti, poi il resto
  const peso = { p: 0, t: 0, s: 1, v: 2, m: 3, r: 4 };
  lista.sort((x, y) => (peso[x.x] ?? 9) - (peso[y.x] ?? 9));
  const titolo = titoloDi(lista[0]);
  const corpo = lista.map((m, i) => maiuscola(i === 0 ? String(m.testo).replace(/^Medicine delle \d\d:\d\d: /, '') : m.testo)).join('\n');
  // etichetta diversa per ogni orario: su iPhone un avviso con la stessa etichetta sostituisce il precedente senza suonare
  await self.registration.showNotification(titolo, {
    body: corpo, icon: '../icon-192.png', badge: '../icon-192.png', tag: 'kenosis-' + lista[0].x + '-' + lista[0].t, renotify: true,
    data: { url: lista[0].x === 't' || lista[0].x === 's' ? './#/oggi' : './' }
  });
  lista.forEach(m => mostrati.add(m.t + m.x));
  await scrivi(db, 'mostrati', [...mostrati].slice(-300));
  return true;
}

self.addEventListener('push', e => {
  let d = null;
  try { d = e.data ? e.data.json() : null; } catch (x) { d = null; }
  e.waitUntil(suPush(d));
});
// 1.6: iOS vuole un avviso per ogni campanello, e presto: se un campanello finisce senza avviso, dopo qualche
// volta toglie l'iscrizione e il telefono non riceve più niente. Se i dettagli tardano (rete lenta, servizio che
// non risponde) dopo 4 secondi parte l'avviso generico del tipo giusto; se poi i dettagli arrivano, prendono il suo posto.
async function suPush(d) {
  const k = d && d.k;
  const etichetta = 'kenosis-attesa-' + (k || 'novita') + '-' + Date.now();
  const lavoro = suCampanello(d).catch(() => false);
  const primo = await Promise.race([lavoro, new Promise(r => setTimeout(() => r('tempo'), 4000))]);
  if (primo === true) return;
  await mostraGenerico(k, etichetta);
  if (primo === 'tempo' && await lavoro) {
    try { (await self.registration.getNotifications({ tag: etichetta })).forEach(n => n.close()); } catch (x) { /* resta anche il generico */ }
  }
}
function mostraGenerico(k, tag) {
  // il telefono non è riuscito a leggere i dettagli (senza rete, servizio lento, app mai aperta): almeno il motivo
  const t = { chat: [SEGNO.msg + ' Nuovo messaggio', 'Apri Kenosis per leggerlo.', './#/messaggi'], novita: [SEGNO.fatti + ' Un collega ha segnato qualcosa', 'Apri Kenosis per vedere cosa.', './'],
    posta: [SEGNO.posta + ' Dalla posta: qualcosa da vedere', 'Apri Kenosis per controllarla.', './#/scadenze?vista=posta'], prova: [SEGNO.prova + ' Avviso di prova', 'È arrivato dal servizio: gli avvisi funzionano.', './'],
    promemoria: [SEGNO.poco + ' Promemoria', 'C\'è qualcosa in programma adesso: apri Kenosis.', './#/oggi'] }[k] || ['Novità in Kenosis', 'Apri l\'app per vederle.', './'];
  return self.registration.showNotification(t[0], { body: t[1], icon: '../icon-192.png', badge: '../icon-192.png', tag, data: { url: t[2] } });
}
// d = il motivo, mandato dal servizio dentro l'avviso: { k: 'promemoria' | 'chat' | 'novita' | 'posta' | 'prova', m: ['2026-12-02T20:00|t', …] }
async function suCampanello(d) {
  const k = d && d.k;
  let fatto = false;
  try {
    const db = await apriDB();
    if (!k || k === 'promemoria' || k === 'prova') {
      const { elenco, mostrati } = await daMostrare(db, 45);
      fatto = await mostra(db, elenco, mostrati);
      if (!fatto && d && Array.isArray(d.m)) fatto = await mostraDalServizio(db, d.m, mostrati);
    }
    if (!fatto) fatto = await novitaDalServizio(db, d && d.r, k);
  } catch (err) { /* l'avviso generico lo mostra suPush */ }
  return fatto;
}
// Il promemoria che il servizio ha mandato ma che questo telefono non aveva in lista
// (succede con le medicine, che suonano su tutti i telefoni): il testo si scrive da qui.
async function mostraDalServizio(db, lista, mostrati) {
  const ore = t => t.slice(11, 16);
  const voci = lista.map(x => String(x).split('|')).filter(p => p[0] && p[1] && !mostrati.has(p[0] + p[1]))
    .map(([t, x, k]) => ({ t, x, k, testo: x === 't' ? 'Medicine delle ' + ore(t) + ': da dare e segnare.'
      : x === 's' ? 'Medicine delle ' + ore(k || t) + ': qualcosa non è ancora segnato.'
      : x === 'm' ? 'Apri Kenosis per vedere le cose di oggi.'
      : x === 'r' ? 'Stasera ci sono i rifiuti da portare fuori.'
      : x === 'v' ? 'Tra poco c\'è una visita o un accompagnamento.'
      : x === 'p' ? 'È arrivato dal servizio: gli avvisi funzionano.' : 'Apri Kenosis.' }));
  return mostra(db, voci, mostrati);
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
function leggiDa(db, store, id) {
  return new Promise(resolve => {
    try {
      if (!db.objectStoreNames.contains(store)) return resolve(null);
      const req = db.transaction(store, 'readonly').objectStore(store).get(id);
      req.onsuccess = () => resolve(req.result || null);
      req.onerror = () => resolve(null);
    } catch (e) { resolve(null); }
  });
}
const euro = n => (Math.round(Number(n) * 100) / 100).toFixed(2).replace('.', ',') + ' €';
const corto = (t, n = 70) => { t = String(t || '').replace(/\s+/g, ' ').trim(); return t.length > n ? t.slice(0, n - 1) + '…' : t; };
const elenco = l => l.length < 2 ? l.join('') : l.slice(0, -1).join(', ') + ' e ' + l[l.length - 1];

// Cosa ha fatto un collega, in una riga: «Pagato: Luce — Enel · 120,00 €».
async function descrivi(db, p, nuovi) {
  const o = p.o;
  const cerca = async (store, id) => id ? (nuovi[store] && nuovi[store].get(id)) || await leggiDa(db, store, id) : null;
  const nomeOspite = async id => { const x = await cerca('ospiti', id); return x ? x.nome : ''; };
  // solo le cose nuove: una modifica a una cosa già vista (una lettura, una correzione) non suona
  if (await leggiDa(db, p.s, o.id)) return null;
  switch (p.s) {
    case 'eventi': {
      const v = await cerca('voci', o.voceId);
      const sv = await cerca('servizi', o.servizio);
      const os = await nomeOspite(o.ospiteId);
      const imp = o.importo != null ? euro(o.importo) : '';
      switch (o.tipo) {
        case 'pagato': return { t: (o.come === 'Addebito in banca' ? 'Addebito controllato: ' : 'Pagato: ') + (v ? v.nome : o.nome || o.nota || 'un pagamento'), d: [imp, os].filter(Boolean).join(' · '), url: './#/scadenze' };
        case 'fatto': return { t: 'Fatto: ' + (v ? v.nome : o.nome || (sv ? sv.nome : 'una cosa')), d: [o.nota, os].filter(Boolean).join(' · '), url: './#/fatto' };
        case 'consegna': return { t: 'Consegne di fine turno', d: corto(o.testo || o.riepilogo || '', 120), url: './#/oggi' };
        case 'nota': return { t: 'Nota nel diario' + (os ? ' per ' + os : ''), d: corto(o.testo, 120), url: './#/fatto' };
        case 'spesa': return { t: 'Spesa fatta', d: [o.articoli && o.articoli.length ? corto(o.articoli.join(', ')) : '', imp].filter(Boolean).join(' · '), url: './#/fatto' };
        case 'lavanderia': return { t: 'Lavanderia', d: os || 'della casa', url: './#/fatto' };
        case 'pulizia': return { t: 'Pulizie: ' + (o.zona || ''), d: '', url: './#/fatto' };
        case 'rifiuti': return { t: 'Rifiuti portati fuori', d: o.nota || '', url: './#/fatto' };
        case 'guasto': return { t: (o.urgente ? 'Guasto urgente: ' : 'Guasto: ') + (o.cosa || ''), d: o.dove || '', url: './#/casa' };
        case 'trasporto': return { t: (o.fatto ? 'Accompagnamento fatto: ' : 'Accompagnamento in programma: ') + (o.dove || ''), d: os, url: './#/oggi' };
        case 'farmacia': return { t: corto(o.nota || 'Farmacia'), d: '', url: './#/oggi' };
        case 'terapia': return { t: 'Terapia cambiata' + (os ? ': ' + os : ''), d: corto(o.nota), url: './#/ospiti' };
        case 'correzione': return null;
      }
      return { t: (sv ? sv.nome : 'Diario') + (o.nota ? ': ' + corto(o.nota) : ''), d: os, url: './#/fatto' };
    }
    case 'somministrazioni':
      if (o.bisogno) return { t: 'Medicina al bisogno', d: await nomeOspite(o.ospiteId), url: './#/oggi', k: 'med' + o.data + o.ora };
      return { t: 'Medicine delle ' + (o.ora || '') + ' segnate', d: '', url: './#/oggi', k: 'med' + o.data + o.ora };
    case 'voci':
      if (o.proposta) return null;
      return { t: 'Nuova scadenza: ' + o.nome, d: [o.importo != null ? euro(o.importo) : '', o.prossima ? 'per il ' + o.prossima.split('-').reverse().slice(0, 2).join('/') : ''].filter(Boolean).join(' · '), url: './#/scadenze' };
    case 'visite':
      return { t: 'Nuova visita: ' + (o.tipo || ''), d: [await nomeOspite(o.ospiteId), o.data ? 'il ' + o.data.split('-').reverse().slice(0, 2).join('/') : ''].filter(Boolean).join(' · '), url: './#/oggi' };
    case 'ospiti':
      return { t: 'Nuovo ospite: ' + o.nome, d: '', url: './#/ospiti' };
    case 'farmaci':
      return { t: 'Nuova medicina: ' + o.nome, d: await nomeOspite(o.ospiteId), url: './#/ospiti' };
    case 'documenti':
      return { t: 'Nuovo documento: ' + corto(o.nome || 'senza nome'), d: '', url: './' };
    case 'lista':
      return { t: 'Lista della spesa: ' + corto(o.nome || o.testo || ''), d: '', url: './#/casa' };
  }
  return null;
}

// Un campanello senza orario: messaggio, cosa segnata da un collega, posta nuova.
// Il telefono chiede al servizio le novità, le apre con la sua chiave e scrive l'avviso.
// Gli ultimi avvisi mostrati, per rimostrare lo stesso (stessa etichetta: lo sostituisce, non lo raddoppia)
// quando un campanello arriva per un messaggio che un campanello precedente aveva già raccontato.
async function ricorda(db, chiave, titolo, opz) {
  const m = (await leggi(db, 'avvisiMostrati')) || [];
  const nuovi = m.filter(x => x.k !== chiave).concat([{ k: chiave, titolo, body: opz.body, url: opz.data && opz.data.url, tag: opz.tag }]).slice(-40);
  await scrivi(db, 'avvisiMostrati', nuovi);
}
async function mostraERicorda(db, chiave, titolo, opz) {
  await self.registration.showNotification(titolo, opz);
  await ricorda(db, chiave, titolo, opz);
}
async function rimostra(db, chiave) {
  const m = ((await leggi(db, 'avvisiMostrati')) || []).find(x => x.k === chiave);
  if (!m) return false;
  await self.registration.showNotification(m.titolo, { body: m.body, icon: '../icon-192.png', badge: '../icon-192.png', tag: m.tag, data: { url: m.url || './' } });
  return true;
}
async function novitaDalServizio(db, rif, tipo) {
  const sync = await leggi(db, 'sync');
  const token = await leggi(db, 'syncToken');
  const chiave = await leggi(db, 'syncChiave');
  if (!sync || !sync.url || !token || !chiave) return false;
  const io = await leggi(db, 'utente');
  const h = { 'X-Kenosis-Token': token };
  const visti = new Set((await leggi(db, 'msgMostrati')) || []);
  const discreti = !!(await leggi(db, 'avvisiDiscreti'));
  const partenza = Math.max(sync.ultimo || 0, (await leggi(db, 'swVisto')) || 0);
  const tutti = [];
  let da = partenza;
  try {
    // 1.6: al massimo 2 pagine, 3,5 secondi l'una: l'avviso non può aspettare (il resto lo scarica l'app quando si apre)
    for (let g = 0; g < 2; g++) {
      const r = await fetch(sync.url + '/api/cambi?da=' + da, { headers: h, cache: 'no-store', signal: conTempo(3500) });
      if (!r.ok) break;
      const j = await r.json();
      for (const rec of j.record || []) {
        try { tutti.push(await apri(chiave, rec.dati, rec.id)); } catch (e) { /* non è per noi */ }
      }
      da = j.ultimo;
      if (!j.altri) break;
    }
  } catch (e) { /* senza rete */ }
  if (da > partenza) await scrivi(db, 'swVisto', da);
  // la prima volta non si racconta tutta la storia: solo le ultime 12 ore
  const recente = Date.now() - 12 * 3600 * 1000;
  const fresco = o => { const t = Date.parse(o.quando || o.creato || o.agg || ''); return !isNaN(t) && t > recente; };
  const nuovi = {};
  for (const p of tutti) if (p.o && p.o.id && !p.x) { (nuovi[p.s] = nuovi[p.s] || new Map()).set(p.o.id, p.o); }

  const chat = [], fatti = [], chiavi = new Set();
  const posta = [];
  for (const p of tutti) {
    if (p.x || !p.o) continue;
    const o = p.o;
    if (p.s === 'messaggi') {
      if (o.tipo === 'msg' && o.da !== io && !visti.has(o.id) && (!o.a || !o.a.length || o.a.includes(io)) && fresco(o)) chat.push(o);
      continue;
    }
    if (p.s === 'voci' && o.proposta && !o.scartata && fresco(o) && !(await leggiDa(db, 'voci', o.id))) {
      posta.push(o); continue;
    }
    const autore = o.chi || o.da || '';
    if (autore && autore === io) continue;
    if (!fresco(o)) continue;
    const x = await descrivi(db, p, nuovi).catch(() => null);
    if (!x) continue;
    const k = x.k || p.s + o.id;
    if (chiavi.has(k)) continue;
    chiavi.add(k);
    x.chi = autore;
    fatti.push(x);
  }
  // Le scelte di questo telefono (Impostazioni → Notifiche): il servizio manda il campanello solo per i tipi
  // accesi, ma un campanello della chat trova anche le cose segnate e la posta: qui si mostrano solo quelle volute.
  const vuoleChat = sync.avvisiChat !== false, vuoleFatti = !!sync.novita, vuolePosta = sync.avvisiPosta !== false && !(await leggi(db, 'postaNo'));   // 1.9: la posta suona solo a chi se ne occupa
  if (!vuoleChat) chat.length = 0;
  if (!vuoleFatti) fatti.length = 0;
  if (!vuolePosta) posta.length = 0;
  let fatto = false;
  if (chat.length) {
    // Un avviso per ogni messaggio, ognuno con la sua etichetta: prima avevano tutti la stessa
    // e su iPhone il secondo sostituiva il primo senza suonare («arriva solo il primo»).
    // Se ne arrivano più di 4 insieme, i più vecchi finiscono in un avviso solo.
    chat.sort((a, b) => (a.quando || '').localeCompare(b.quando || ''));
    const singoli = chat.slice(-4), vecchi = chat.slice(0, -4);
    if (vecchi.length) {
      const chi = [...new Set(vecchi.map(m => m.da))];
      await mostraERicorda(db, 'msg' + vecchi[vecchi.length - 1].id, SEGNO.msg + ' ' + plurale(vecchi.length, 'altro messaggio', 'altri messaggi') + ' da ' + elenco(chi), {
        body: discreti ? 'Apri Kenosis per leggere.' : vecchi.slice(-3).map(m => m.da + ': ' + corto(m.testo, 80)).join('\n'),
        icon: '../icon-192.png', badge: '../icon-192.png', tag: 'kenosis-msg-' + vecchi[vecchi.length - 1].id, data: { url: './#/messaggi' } });
    }
    for (const u of singoli) {
      const privato = u.a && u.a.length;
      await mostraERicorda(db, 'msg' + u.id, SEGNO.msg + ' ' + u.da + (privato ? ', solo a te' : ', a tutti'), {
        body: discreti ? 'Apri Kenosis per leggere.' : String(u.testo).slice(0, 400), icon: '../icon-192.png', badge: '../icon-192.png',
        tag: 'kenosis-msg-' + u.id, data: { url: './#/messaggi' + (privato ? '?con=' + encodeURIComponent(u.da) : '') } });
    }
    chat.forEach(m => visti.add(m.id));
    await scrivi(db, 'msgMostrati', [...visti].slice(-300));
    fatto = true;
  }
  // Il campanello di un messaggio che un avviso precedente ha già mostrato: si rimostra quello (non si raddoppia)
  if (!fatto && rif && tipo === 'chat' && visti.has(rif) && await rimostra(db, 'msg' + rif)) return true;
  if (fatti.length) {
    const chi = [...new Set(fatti.map(x => x.chi).filter(Boolean))];
    const da2 = chi.length ? ' da ' + elenco(chi) : '';
    let titolo, corpo;
    if (fatti.length === 1) {
      titolo = fatti[0].t;
      corpo = [fatti[0].d, fatti[0].chi ? 'Segnato da ' + fatti[0].chi : ''].filter(Boolean).join('\n') || 'Apri Kenosis per vederlo.';
    } else {
      titolo = plurale(fatti.length, 'cosa segnata', 'cose segnate') + da2;
      corpo = fatti.slice(0, 5).map(x => x.t + (x.d ? ' · ' + x.d : '')).join('\n') + (fatti.length > 5 ? '\n…e altre ' + (fatti.length - 5) : '');
    }
    if (discreti) { titolo = 'Novità' + da2; corpo = plurale(fatti.length, 'cosa segnata', 'cose segnate') + ': apri Kenosis per vederle.'; }
    await mostraERicorda(db, 'novita', SEGNO.fatti + ' ' + titolo, {
      body: corpo, icon: '../icon-192.png', badge: '../icon-192.png', tag: 'kenosis-fatti-' + Date.now(), data: { url: fatti[0].url || './' }
    });
    fatto = true;
  }
  if (posta.length) {
    const u = posta[posta.length - 1];
    const forn = (u.auto && (u.auto.fornitore || u.auto.oggetto)) || u.nome || '';
    const pec = u.auto && u.auto.tipo === 'pec', mail = u.auto && u.auto.tipo === 'mail';
    await mostraERicorda(db, 'posta', SEGNO.posta + ' ' + (posta.length === 1 ? (mail ? (discreti ? 'Arrivata una mail' : 'Mail da ' + corto(forn, 40)) : pec ? 'Arrivata una PEC' : u.auto && u.auto.daLeggere ? 'Arrivata una bolletta' : 'Arrivata una fattura') : 'Dalla posta: ' + plurale(posta.length, 'cosa nuova', 'cose nuove')), {
      body: discreti || (mail && posta.length === 1) ? 'Apri Kenosis per ' + (mail && posta.length === 1 ? 'leggerla.' : 'controllarla.') : posta.length === 1 ? [corto(forn, 60), u.importo != null ? euro(u.importo) : '', u.auto && u.auto.daLeggere ? 'da completare a mano' : 'da controllare'].filter(Boolean).join(' · ') : posta.slice(-4).map(x => corto((x.auto && x.auto.fornitore) || x.nome || '', 40) + (x.importo != null ? ' · ' + euro(x.importo) : '')).join('\n'),
      icon: '../icon-192.png', badge: '../icon-192.png', tag: 'kenosis-posta-' + u.id, data: { url: './#/scadenze?vista=posta' }
    });
    fatto = true;
  }
  if (fatto) return true;
  // niente di nuovo da raccontare (un avviso precedente aveva già preso tutto): si rimostra l'ultimo dello stesso tipo
  if (tipo === 'novita' && await rimostra(db, 'novita')) return true;
  try {
    const r = await fetch(sync.url + '/api/arrivi-conta', { headers: h, cache: 'no-store', signal: conTempo(3500) });
    const n = r.ok ? (await r.json()).n || 0 : 0;
    if (n > 0) {
      await self.registration.showNotification(SEGNO.posta + ' ' + (n === 1 ? 'Dalla posta: una cosa nuova' : 'Dalla posta: ' + n + ' cose nuove'), {
        body: 'Una fattura, una ricetta, una PEC o una mail del medico: apri Kenosis.',
        icon: '../icon-192.png', badge: '../icon-192.png', tag: 'kenosis-posta-' + n, data: { url: './#/scadenze?vista=posta' }
      });
      return true;
    }
  } catch (e) { /* senza rete */ }
  return false;
}
const plurale = (n, uno, tanti) => n + ' ' + (n === 1 ? uno : tanti);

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
