/*
 * Kenosis — servizio di sincronizzazione (Cloudflare Worker + D1)
 *
 * Il servizio NON può leggere i dati: ogni record e ogni file arriva già
 * cifrato dal dispositivo con una chiave che nasce dalla password e non
 * lascia mai il telefono. Qui si conservano solo:
 *   - record cifrati (id casuale, data di modifica, testo cifrato)
 *   - file cifrati
 *   - per ogni dispositivo: l'indirizzo per le notifiche e i "momenti" in cui
 *     svegliarlo (data, ora e una lettera per il tipo: senza dire cosa)
 *
 * Tipi di momento:  m = riepilogo del mattino   t = ora della terapia
 *                   s = sollecito della terapia (se non è ancora stata segnata)
 *                   r = rifiuti da mettere fuori   v = visita o accompagnamento
 * I momenti di terapia (t, s) valgono per tutti i dispositivi collegati.
 *
 * Casella d'arrivo delle fatture: lo script sulla Gmail della cooperativa
 * deposita qui le fatture e gli avvisi di pagamento che trova, GIÀ CIFRATI
 * con una chiave che conoscono solo lo script e l'app. Il servizio vede solo
 * un codice e un testo illeggibile; quando l'app li prende, il testo si cancella
 * e resta solo il codice (così la stessa fattura non entra due volte).
 */

const MAX_RECORD = 200 * 1024;          // un record cifrato
const MAX_FILE = 1900 * 1024;           // un file cifrato (in base64)
const MAX_PER_INVIO = 300;
const ID_OK = /^[a-z0-9]{6,40}$/i;
const NOVITA_OGNI_MS = 60 * 1000;       // le novità dello stesso minuto arrivano in un solo avviso (prima 2 minuti)
const VERSIONE_SERVIZIO = 13;   // 8: il campanello della chat viaggia con il messaggio (/api/invia); 9: «Cancella tutto» lascia le copie della notte (7 giorni); 10: Effie (/api/effie); 11: Effie prepara i moduli; 12: Effie modifica, apre le pagine, vede più dati (senza nomi); 13: Effie prepara le pagine «solo per me»
const MOMENTO_OK = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}\|[mtsrv](\|\d{4}-\d{2}-\d{2}T\d{2}:\d{2})?$/;
const SLOT_OK = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/;
const FINESTRA_MIN = 45;   // un momento perso si recupera entro 45 minuti
const MAX_ARRIVO = 64 * 1024;           // una fattura cifrata
const MAX_ARRIVI_PER_INVIO = 50;
const ARRIVI_TENUTI_GIORNI = 400;       // i codici delle fatture già prese si ricordano per 400 giorni

export default {
  async fetch(request, env, ctx) {
    if (request.method === 'OPTIONS') return new Response(null, { status: 204, headers: cors() });
    try {
      const risposta = await gestisci(request, env, ctx);
      const h = new Headers(risposta.headers);
      for (const [k, v] of Object.entries(cors())) h.set(k, v);
      return new Response(risposta.body, { status: risposta.status, headers: h });
    } catch (e) {
      console.error(e);
      return json({ errore: 'errore interno' }, 500);
    }
  },

  async scheduled(event, env, ctx) {
    ctx.waitUntil(promemoria(env, true));
  }
};

function cors() {
  return {
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Methods': 'GET, POST, PUT, DELETE, OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type, X-Kenosis-Token, X-Arrivi-Token',
    'Access-Control-Max-Age': '86400',
    'Access-Control-Expose-Headers': 'Date'   // l'app controlla se l'orologio del telefono è giusto
  };
}
function json(obj, status = 200) {
  return new Response(JSON.stringify(obj), { status, headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' } });
}

async function leggiConfig(env, k) {
  const r = await env.DB.prepare('SELECT v FROM config WHERE k = ?').bind(k).first();
  return r ? r.v : null;
}
async function sha256Hex(testo) {
  const h = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(testo));
  return [...new Uint8Array(h)].map(b => b.toString(16).padStart(2, '0')).join('');
}
function uguali(a, b) {
  if (typeof a !== 'string' || typeof b !== 'string' || a.length !== b.length) return false;
  let d = 0;
  for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return d === 0;
}
async function autorizzato(request, env) {
  const token = request.headers.get('X-Kenosis-Token') || '';
  if (!/^[0-9a-f]{64}$/.test(token)) return false;
  const atteso = await leggiConfig(env, 'token');
  return !!atteso && uguali(await sha256Hex(token), atteso);
}

// I token di prima (di prima di un cambio del codice o di una cancellazione di tutti i dati): un telefono
// rimasto indietro, o l'app 0.7, li riprova di continuo. Non sono tentativi di indovinare il codice:
// se contassero, in pochi minuti tutta la casa (stesso indirizzo) resterebbe chiusa fuori per 15 minuti.
async function tokenVecchio(request, env) {
  const token = request.headers.get('X-Kenosis-Token') || '';
  if (!/^[0-9a-f]{64}$/.test(token)) return false;
  let l = [];
  try { l = JSON.parse((await leggiConfig(env, 'tokenVecchi')) || '[]'); } catch (e) { l = []; }
  const h = await sha256Hex(token);
  return Array.isArray(l) && l.some(x => uguali(h, x));
}
// Da mettere nello stesso batch che cambia o cancella il token: aggiunge quello di adesso ai «token di prima».
async function segnaTokenVecchio(env) {
  const attuale = await leggiConfig(env, 'token');
  let l = [];
  try { l = JSON.parse((await leggiConfig(env, 'tokenVecchi')) || '[]'); } catch (e) { l = []; }
  if (!Array.isArray(l)) l = [];
  if (attuale && !l.includes(attuale)) l.push(attuale);
  return env.DB.prepare("INSERT INTO config (k, v) VALUES ('tokenVecchi', ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v").bind(JSON.stringify(l.slice(-20)));
}

async function gestisci(request, env, ctx) {
  const url = new URL(request.url);
  const p = url.pathname.replace(/\/+$/, '');
  const m = request.method;

  if (p === '' || p === '/') return new Response('Kenosis: servizio di sincronizzazione attivo.', { headers: { 'Content-Type': 'text/plain; charset=utf-8' } });

  // ---------------------------------------------------- senza autorizzazione
  if (p === '/api/stato' && m === 'GET') {
    const sale = await leggiConfig(env, 'sale');
    // azzerato = quando qualcuno ha cancellato tutti i dati: i telefoni collegati prima lo leggono e cancellano anche i loro
    return json({ pronto: !!sale, sale, versione: VERSIONE_SERVIZIO, azzerato: await leggiConfig(env, 'azzerato'), ora: new Date().toISOString() });
  }

  if (p === '/api/crea' && m === 'POST') {
    const b = await request.json().catch(() => ({}));
    if (!/^[0-9a-f]{32}$/.test(b.sale || '') || !/^[0-9a-f]{64}$/.test(b.token || '')) return json({ errore: 'dati non validi' }, 400);
    const hash = await sha256Hex(b.token);
    // Solo il primo dispositivo crea lo spazio: dopo, la password è fissata.
    const r = await env.DB.batch([
      env.DB.prepare("INSERT OR IGNORE INTO config (k, v) VALUES ('sale', ?)").bind(b.sale),
      env.DB.prepare("INSERT OR IGNORE INTO config (k, v) VALUES ('token', ?)").bind(hash)
    ]);
    const salvatoSale = await leggiConfig(env, 'sale');
    const salvatoToken = await leggiConfig(env, 'token');
    if (salvatoSale !== b.sale || salvatoToken !== hash) return json({ errore: 'spazio già creato' }, 409);
    return json({ ok: true, creato: r[0].meta.changes === 1 });
  }

  // Lo script delle fatture ha una sua chiave, diversa dalla password dello spazio:
  // può solo depositare, non leggere niente.
  if (p === '/api/arrivi' && m === 'POST' && request.headers.get('X-Arrivi-Token')) {
    const token = request.headers.get('X-Arrivi-Token') || '';
    if (await troppiTentativi(env, request)) return json({ errore: 'troppi tentativi: riprova tra un quarto d\'ora' }, 429);
    const atteso = await leggiConfig(env, 'arrivi');
    if (!/^[0-9a-f]{64}$/.test(token) || !atteso || !uguali(await sha256Hex(token), atteso)) { await segnaTentativo(env, request); return json({ errore: 'chiave dello script non valida' }, 401); }
    const b = await request.json().catch(() => null);
    const lista = b && Array.isArray(b.arrivi) ? b.arrivi : null;
    if (!lista || lista.length > MAX_ARRIVI_PER_INVIO) return json({ errore: 'dati non validi' }, 400);
    for (const a of lista) {
      if (!ID_OK.test(a.id || '') || typeof a.dati !== 'string' || !a.dati || a.dati.length > MAX_ARRIVO) return json({ errore: 'fattura non valida' }, 400);
    }
    await tabellaArrivi(env);
    const ora = Date.now();
    let nuovi = 0;
    if (lista.length) {
      const r = await env.DB.batch(lista.map(a => env.DB.prepare('INSERT OR IGNORE INTO arrivi (id, dati, t, preso) VALUES (?, ?, ?, 0)').bind(a.id, a.dati, ora)));
      nuovi = r.reduce((n, x) => n + (x.meta.changes || 0), 0);
    }
    // Anche un invio vuoto conta: dice all'app che lo script sta controllando la posta.
    await env.DB.prepare("INSERT INTO config (k, v) VALUES ('arriviContatto', ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v")
      .bind(JSON.stringify({ quando: new Date(ora).toISOString(), info: String((b && b.info) || '').slice(0, 200) })).run();
    if (nuovi) ctx.waitUntil(campanello(env, null, 'posta'));
    return json({ ok: true, nuovi });
  }

  // ------------------------------------------------------ con autorizzazione
  if (!p.startsWith('/api/')) return json({ errore: 'non trovato' }, 404);
  if (await troppiTentativi(env, request)) return json({ errore: 'troppi tentativi: riprova tra un quarto d\'ora' }, 429);
  if (!(await autorizzato(request, env))) {
    if (!(await tokenVecchio(request, env))) await segnaTentativo(env, request);
    return json({ errore: 'password non valida' }, 401);
  }

  ctx.waitUntil(giroSeFermo(env));

  if (p === '/api/verifica' && m === 'POST') return json({ ok: true });

  // 1.8: Effie. La frase arriva GIÀ senza i nomi degli ospiti (O1, O2… li mette il telefono, che solo lui sa
  // chi sono) e torna indietro come proposte di azione che il telefono mostra e fa confermare. Qui la frase
  // passa e basta: non si salva e non si scrive nei log. Si conta solo quante domande al giorno.
  if (p === '/api/effie' && m === 'POST') return effie(request, env);

  // Cambio del codice della comunità. Il telefono che lo cambia scarica tutto, lo ricifra con la chiave
  // nuova e lo deposita qui in un «lotto»; poi, in un colpo solo, il lotto prende il posto dei dati,
  // il sale e il token diventano quelli nuovi e gli altri telefoni vengono dimenticati.
  if (p === '/api/ruota/prepara' && m === 'POST') {
    const b = await request.json().catch(() => null);
    const lista = b && Array.isArray(b.record) ? b.record : null;
    if (!b || !/^[0-9a-f]{16}$/.test(b.lotto || '') || !lista || lista.length > MAX_PER_INVIO) return json({ errore: 'dati non validi' }, 400);
    for (const r of lista) if (!ID_OK.test(r.id || '') || typeof r.dati !== 'string' || r.dati.length > MAX_RECORD || typeof r.agg !== 'string' || r.agg.length > 40) return json({ errore: 'record non valido' }, 400);
    await tabelleRotazione(env);
    const t = Date.now();
    if (lista.length) await env.DB.batch(lista.map(r => env.DB.prepare('INSERT OR REPLACE INTO ruota_record (lotto, id, agg, dati, t) VALUES (?, ?, ?, ?, ?)').bind(b.lotto, r.id, r.agg, r.dati, t)));
    return json({ ok: true });
  }
  const mrf = p.match(/^\/api\/ruota\/file\/([0-9a-f]{16})\/([a-z0-9]{6,40})$/i);
  if (mrf && m === 'PUT') {
    const testo = await request.text();
    if (testo.length > MAX_FILE) return json({ errore: 'file troppo grande' }, 413);
    await tabelleRotazione(env);
    await env.DB.prepare('INSERT OR REPLACE INTO ruota_file (lotto, id, dati, t) VALUES (?, ?, ?, ?)').bind(mrf[1], mrf[2], testo, Date.now()).run();
    return json({ ok: true });
  }
  if (p === '/api/ruota/conferma' && m === 'POST') {
    const b = await request.json().catch(() => null);
    if (!b || !/^[0-9a-f]{16}$/.test(b.lotto || '') || !/^[0-9a-f]{32}$/.test(b.sale || '') || !/^[0-9a-f]{64}$/.test(b.token || '') || !Number.isInteger(b.verAttesa) || !ID_OK.test(b.dispositivo || '')) return json({ errore: 'dati non validi' }, 400);
    await tabelleRotazione(env);
    const stato = await env.DB.prepare('SELECT (SELECT COALESCE(MAX(ver), 0) FROM record) AS ver, (SELECT COUNT(*) FROM record) AS n, (SELECT COUNT(*) FROM ruota_record WHERE lotto = ?) AS nl').bind(b.lotto).first();
    if (stato.ver !== b.verAttesa) return json({ errore: 'cambiato', dettaglio: 'nel frattempo è arrivata una modifica: si riparte' }, 409);
    if (stato.n !== stato.nl) return json({ errore: 'incompleto', dettaglio: 'mancano ' + (stato.n - stato.nl) + ' record nel lotto' }, 409);
    const hash = await sha256Hex(b.token);
    // D1 esegue il batch come una transazione: o tutto o niente
    await env.DB.batch([
      await segnaTokenVecchio(env),
      env.DB.prepare('DELETE FROM record'),
      env.DB.prepare('INSERT INTO record (id, agg, ver, dati) SELECT id, agg, ?2 + ROW_NUMBER() OVER (ORDER BY id), dati FROM ruota_record WHERE lotto = ?1').bind(b.lotto, b.verAttesa),
      env.DB.prepare('DELETE FROM file'),
      env.DB.prepare('INSERT INTO file (id, dati, creato) SELECT id, dati, ?2 FROM ruota_file WHERE lotto = ?1').bind(b.lotto, new Date().toISOString()),
      env.DB.prepare("UPDATE config SET v = ? WHERE k = 'sale'").bind(b.sale),
      env.DB.prepare("UPDATE config SET v = ? WHERE k = 'token'").bind(hash),
      env.DB.prepare('DELETE FROM dispositivo WHERE id != ?').bind(b.dispositivo),
      env.DB.prepare('DELETE FROM chiusi'),
      env.DB.prepare('DELETE FROM copie'),
      env.DB.prepare("DELETE FROM config WHERE k = 'ultimaCopia'"),
      env.DB.prepare('DELETE FROM ruota_record'),
      env.DB.prepare('DELETE FROM ruota_file'),
      env.DB.prepare("INSERT INTO config (k, v) VALUES ('ultimoCambioCodice', ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v").bind(new Date().toISOString())
    ]);
    return json({ ok: true });
  }

  // Emergenza: cancellare tutti i dati. Si svuotano record, file, posta in arrivo, copie della notte e
  // telefoni registrati; si tolgono anche il codice (sale e token) e la chiave dello script della posta:
  // così nessun telefono rimasto spento, né l'app 0.7, può rimandare i dati vecchi. Resta solo la data
  // della cancellazione, che i telefoni collegati prima leggono da /api/stato per cancellare anche i loro.
  if (p === '/api/azzera' && m === 'POST') {
    const b = await request.json().catch(() => null);
    if (!b || b.conferma !== 'CANCELLA') return json({ errore: 'manca la conferma' }, 400);
    await tabelleRotazione(env);
    await tabellaArrivi(env);
    await tabellaChiusi(env);
    await env.DB.batch(['campanelli (id TEXT PRIMARY KEY, t INTEGER NOT NULL)', 'esiti (id TEXT PRIMARY KEY, t INTEGER NOT NULL, tipo TEXT, stato INTEGER)', 'novita_attesa (id TEXT PRIMARY KEY, t INTEGER NOT NULL)']
      .map(t => env.DB.prepare('CREATE TABLE IF NOT EXISTS ' + t)));
    const quando = new Date().toISOString();
    await env.DB.batch([await segnaTokenVecchio(env)].concat([
      // 9: le copie della notte restano (chiuse con il codice di prima, spariscono da sole dopo 7 giorni):
      // un «Cancella tutto» per sbaglio, o fatto da chi non doveva, non è più definitivo
      'DELETE FROM record', 'DELETE FROM file', 'DELETE FROM arrivi', 'DELETE FROM chiusi', 'DELETE FROM dispositivo',
      'DELETE FROM campanelli', 'DELETE FROM esiti', 'DELETE FROM novita_attesa', 'DELETE FROM ruota_record', 'DELETE FROM ruota_file',
      "DELETE FROM config WHERE k IN ('sale', 'token', 'arrivi', 'arriviContatto', 'ultimoCambioCodice')"
    ].map(q => env.DB.prepare(q))).concat([env.DB.prepare("INSERT INTO config (k, v) VALUES ('azzerato', ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v").bind(quando)]));
    return json({ ok: true, azzerato: quando });
  }

  // Un messaggio nuovo nella chat: il campanello suona subito sugli altri telefoni.
  if (p === '/api/campanello' && m === 'POST') {
    const b = await request.json().catch(() => null);
    const da = b && ID_OK.test(b.dispositivo || '') ? b.dispositivo : null;
    // rif = il codice (casuale, già cifrato altrove) del messaggio: così ogni messaggio ha il suo avviso
    const rif = b && ID_OK.test(b.rif || '') ? b.rif : null;
    ctx.waitUntil(campanello(env, da, 'chat', rif));
    return json({ ok: true });
  }

  // Quante cose della posta aspettano di essere prese (solo il numero: il contenuto è cifrato).
  if (p === '/api/arrivi-conta' && m === 'GET') {
    await tabellaArrivi(env);
    const r = await env.DB.prepare('SELECT COUNT(*) AS n FROM arrivi WHERE preso = 0').first();
    return json({ n: r ? r.n : 0 });
  }

  if (p === '/api/cambi' && m === 'GET') {
    const da = Math.max(0, parseInt(url.searchParams.get('da') || '0', 10) || 0);
    const { results } = await env.DB.prepare('SELECT id, agg, ver, dati FROM record WHERE ver > ? ORDER BY ver LIMIT 300').bind(da).all();
    // ora: l'ora del servizio, che il telefono tiene come «ultima volta che ero collegato a questo spazio»
    // (serve a capire, dopo una cancellazione di tutti i dati, se il telefono era collegato prima o dopo)
    return json({ record: results, ultimo: results.length ? results[results.length - 1].ver : da, altri: results.length === 300, ora: new Date().toISOString() });
  }

  if (p === '/api/invia' && m === 'POST') {
    const b = await request.json().catch(() => null);
    const lista = b && Array.isArray(b.record) ? b.record : null;
    if (!lista || lista.length > MAX_PER_INVIO) return json({ errore: 'dati non validi' }, 400);
    for (const r of lista) {
      if (!ID_OK.test(r.id || '') || typeof r.dati !== 'string' || r.dati.length > MAX_RECORD || typeof r.agg !== 'string' || r.agg.length > 40) {
        return json({ errore: 'record non valido' }, 400);
      }
    }
    if (lista.length) {
      // Vince la modifica più recente. Il numero di versione cresce sempre,
      // così ogni dispositivo sa da dove riprendere.
      await env.DB.batch(lista.map(r => env.DB.prepare(
        `INSERT INTO record (id, agg, ver, dati) VALUES (?1, ?2, (SELECT COALESCE(MAX(ver), 0) + 1 FROM record), ?3)
         ON CONFLICT(id) DO UPDATE SET agg = excluded.agg, ver = excluded.ver, dati = excluded.dati WHERE excluded.agg >= record.agg`
      ).bind(r.id, r.agg, r.dati)));
      // avvisa: false = solo cose di servizio (letture, impostazioni): non si sveglia nessuno
      if (b.avvisa !== false && ID_OK.test(b.dispositivo || '')) ctx.waitUntil(avvisaNovita(env, b.dispositivo));
    }
    // Il campanello della chat arriva insieme al messaggio: suona appena il messaggio è salvato,
    // senza aspettare una seconda chiamata che l'iPhone, bloccato subito dopo «Invia», non farebbe più.
    // Solo per i messaggi di questo stesso invio (codici casuali, già cifrati: qui non si legge niente).
    const suona = Array.isArray(b.campanello) ? [...new Set(b.campanello)].filter(x => ID_OK.test(x || '') && lista.some(r => r.id === x)).slice(0, 20) : [];
    if (suona.length) {
      const da = ID_OK.test(b.dispositivo || '') ? b.dispositivo : null;
      ctx.waitUntil((async () => { for (const rif of suona) await campanello(env, da, 'chat', rif); })());
    }
    return json({ ok: true, ricevuti: lista.length, campanelli: suona.length });
  }

  const mf = p.match(/^\/api\/file\/([a-z0-9]{6,40})$/i);
  if (mf && m === 'PUT') {
    const testo = await request.text();
    if (testo.length > MAX_FILE) return json({ errore: 'file troppo grande' }, 413);
    await env.DB.prepare('INSERT INTO file (id, dati, creato) VALUES (?, ?, ?) ON CONFLICT(id) DO UPDATE SET dati = excluded.dati')
      .bind(mf[1], testo, new Date().toISOString()).run();
    return json({ ok: true });
  }
  if (mf && m === 'GET') {
    const r = await env.DB.prepare('SELECT dati FROM file WHERE id = ?').bind(mf[1]).first();
    if (!r) return json({ errore: 'file non trovato' }, 404);
    return new Response(r.dati, { headers: { 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store' } });
  }
  if (mf && m === 'DELETE') {
    await env.DB.prepare('DELETE FROM file WHERE id = ?').bind(mf[1]).run();
    return json({ ok: true });
  }

  if (p === '/api/push-chiave' && m === 'GET') {
    const v = await chiaviVapid(env);
    return json({ chiave: v.pub });
  }

  // Perché gli avvisi non arrivano: l'ultima volta che il servizio si è svegliato da solo (Cron Trigger)
  // e cosa sa di questo telefono. Niente dati: solo date e «c'è / non c'è».
  if (p === '/api/avvisi-stato' && m === 'GET') {
    const id = url.searchParams.get('id') || '';
    const d = ID_OK.test(id) ? await env.DB.prepare('SELECT sub, inviato, agg FROM dispositivo WHERE id = ?').bind(id).first() : null;
    // tutti i telefoni registrati: chi ha l'iscrizione agli avvisi e com'è andato l'ultimo (i nomi li sa solo l'app)
    let telefoni = [];
    try {
      await env.DB.prepare('CREATE TABLE IF NOT EXISTS esiti (id TEXT PRIMARY KEY, t INTEGER NOT NULL, tipo TEXT, stato INTEGER)').run();
      telefoni = (await env.DB.prepare('SELECT d.id, d.sub IS NOT NULL AS sub, d.agg, d.novita, e.t, e.tipo, e.stato FROM dispositivo d LEFT JOIN esiti e ON e.id = d.id ORDER BY d.agg DESC').all()).results
        .map(r => ({ id: r.id, sub: !!r.sub, agg: r.agg || null, novita: !!((r.novita || 0) & 1), chat: !((r.novita || 0) & 2), posta: !((r.novita || 0) & 4), esito: r.t ? { t: new Date(r.t).toISOString(), tipo: r.tipo, stato: r.stato } : null }));
    } catch (e) { telefoni = []; }
    return json({ giro: await leggiConfig(env, 'ultimoCron'), giroApp: await leggiConfig(env, 'ultimoGiro'), versione: VERSIONE_SERVIZIO, copia: await leggiConfig(env, 'ultimaCopia'), sub: !!(d && d.sub), inviato: d ? d.inviato : null, agg: d ? d.agg : null, contatto: !!env.CONTATTO, telefoni });
  }

  // Un avviso di prova mandato adesso al telefono: fa la stessa strada degli avvisi veri.
  if (p === '/api/prova-push' && m === 'POST') {
    const b = await request.json().catch(() => null);
    if (!b || !ID_OK.test(b.id || '')) return json({ errore: 'dati non validi' }, 400);
    const d = await env.DB.prepare('SELECT sub FROM dispositivo WHERE id = ?').bind(b.id).first();
    if (!d || !d.sub) return json({ sub: false, stato: 0 });
    const stato = await inviaPush(env, JSON.parse(d.sub), await chiaviVapid(env), { k: 'prova' }).catch(() => 0);
    await segnaEsito(env, b.id, 'prova', stato);
    if (stato === 404 || stato === 410) await env.DB.prepare('UPDATE dispositivo SET sub = NULL WHERE id = ?').bind(b.id).run();
    return json({ sub: true, stato });
  }

  if (p === '/api/dispositivo' && m === 'POST') {
    const b = await request.json().catch(() => null);
    if (!b || !ID_OK.test(b.id || '')) return json({ errore: 'dati non validi' }, 400);
    const indirizzoOk = e => /^https:\/\//.test(e) || (env.PROVA_HTTP === '1' && /^http:\/\/localhost[:/]/.test(e)); // il secondo caso solo nei test locali
    const sub = b.sub && typeof b.sub.endpoint === 'string' && indirizzoOk(b.sub.endpoint) ? JSON.stringify(b.sub) : null;
    const ora = /^\d{2}:\d{2}$/.test(b.ora || '') ? b.ora : '08:30';
    // La colonna "giorni" contiene i momenti in cui svegliare il dispositivo.
    const giorni = Array.isArray(b.momenti) ? [...new Set(b.momenti.filter(g => typeof g === 'string' && MOMENTO_OK.test(g)))].slice(0, 800) : [];
    await env.DB.prepare(
      `INSERT INTO dispositivo (id, sub, ora, giorni, novita, agg) VALUES (?1, ?2, ?3, ?4, ?5, ?6)
       ON CONFLICT(id) DO UPDATE SET sub = excluded.sub, ora = excluded.ora, giorni = excluded.giorni, novita = excluded.novita, agg = excluded.agg`
    ).bind(b.id, sub, ora, JSON.stringify(giorni), tipiAvvisi(b), new Date().toISOString()).run();
    return json({ ok: true, push: !!sub });
  }

  if (p === '/api/chiudi' && m === 'POST') {
    // "La terapia di quell'ora è stata segnata": niente sollecito.
    const b = await request.json().catch(() => null);
    if (!b || !SLOT_OK.test(b.k || '')) return json({ errore: 'dati non validi' }, 400);
    await tabellaChiusi(env);
    await env.DB.prepare('INSERT OR IGNORE INTO chiusi (k, quando) VALUES (?, ?)').bind(b.k, Date.now()).run();
    return json({ ok: true });
  }

  if (p === '/api/arrivi/chiave' && m === 'POST') {
    // L'app registra (o toglie) la chiave dello script: qui ne resta solo l'impronta.
    const b = await request.json().catch(() => null);
    if (!b || (b.hash !== null && !/^[0-9a-f]{64}$/.test(b.hash || ''))) return json({ errore: 'dati non validi' }, 400);
    if (b.hash === null) await env.DB.prepare("DELETE FROM config WHERE k IN ('arrivi', 'arriviContatto')").run();
    else await env.DB.prepare("INSERT INTO config (k, v) VALUES ('arrivi', ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v").bind(b.hash).run();
    return json({ ok: true });
  }

  if (p === '/api/arrivi' && m === 'GET') {
    await tabellaArrivi(env);
    const { results } = await env.DB.prepare('SELECT id, dati, t FROM arrivi WHERE preso = 0 ORDER BY t LIMIT 100').all();
    const c = await leggiConfig(env, 'arriviContatto');
    let contatto = null;
    try { contatto = c ? JSON.parse(c) : null; } catch (e) { contatto = null; }
    return json({ arrivi: results, contatto, attivo: !!(await leggiConfig(env, 'arrivi')) });
  }

  if (p === '/api/arrivi/presi' && m === 'POST') {
    const b = await request.json().catch(() => null);
    const ids = b && Array.isArray(b.ids) ? b.ids.filter(x => ID_OK.test(x || '')).slice(0, 200) : null;
    if (!ids) return json({ errore: 'dati non validi' }, 400);
    await tabellaArrivi(env);
    if (ids.length) await env.DB.batch(ids.map(id => env.DB.prepare("UPDATE arrivi SET preso = 1, dati = '' WHERE id = ?").bind(id)));
    await env.DB.prepare('DELETE FROM arrivi WHERE preso = 1 AND t < ?').bind(Date.now() - ARRIVI_TENUTI_GIORNI * 86400000).run();
    return json({ ok: true });
  }

  const md = p.match(/^\/api\/dispositivo\/([a-z0-9]{6,40})$/i);
  if (md && m === 'DELETE') {
    await env.DB.prepare('DELETE FROM dispositivo WHERE id = ?').bind(md[1]).run();
    return json({ ok: true });
  }

  return json({ errore: 'non trovato' }, 404);
}

/* ------------------------------------------------------------- notifiche */

function b64url(bytes) {
  let s = '';
  for (const b of bytes) s += String.fromCharCode(b);
  return btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}
const b64urlTesto = t => b64url(new TextEncoder().encode(t));

// ------------------------------------------------------------------ Effie
const EFFIE_MAX_GIORNO = 300;            // domande al giorno per tutta la casa: i crediti non scappano
const EFFIE_MAX_TESTO = 600;
const EFFIE_MAX_CONTESTO = 80 * 1024;   // 1.8.2: ci sono anche terapie, visite, misure…
const EFFIE_MODELLO = 'claude-haiku-5-5';
const EFFIE_TIPI = ['pressione', 'glicemia', 'peso', 'saturazione', 'temperatura', 'battito', 'altro'];
// 1.8.1: i moduli che Effie può preparare e i soli campi che può riempire (gli stessi nomi dei moduli dell'app)
// 1.8.2: le pagine dove Effie può portare (solo pagine normali: niente impostazioni, collegamenti, emergenza)
const EFFIE_PAGINE = ['oggi', 'scadenze', 'da-fare', 'posta', 'fatte', 'messaggi', 'ospiti', 'casa', 'ospite', 'terapia', 'visite', 'misure', 'documenti', 'ricette', 'scadenze-ospite', 'cosa'];
// e quali codici può modificare ogni modulo
const EFFIE_MODIFICA = { scadenza: 'V', pagamento: 'V', medicina: 'F', visita: 'W', trasporto: 'T', guasto: 'G' };
const EFFIE_MODULI = {
  scadenza: ['nome', 'prossima', 'importante', 'ric', 'ric_n', 'ric_u', 'categoria', 'ospite', 'responsabile', 'avviso', 'avviso_n', 'chiusura', 'note'],
  pagamento: ['importo', 'scadenza', 'pag', 'altro', 'emittente', 'ric', 'ric_n', 'ric_u', 'ospite', 'domiciliato', 'responsabile', 'avviso', 'avviso_n'],
  medicina: ['nome', 'ospite', 'dose', 'qta', 'unita', 'giorni_tipo', 'giorno', 'ora', 'ora_extra', 'maxGiorno', 'oreTra', 'dal', 'al', 'medico', 'note'],
  visita: ['ospite', 'tipo_visita', 'tipo_altro', 'data', 'ora', 'dove', 'accompagna', 'portare', 'avviso', 'note'],
  trasporto: ['dove', 'perche', 'ospite', 'data', 'ora', 'accompagna', 'mezzo', 'nota'],
  consegna: ['testo', 'ospite'],
  nota: ['testo', 'ospite', 'data', 'ora'],
  guasto: ['cosa', 'dove', 'urgente', 'stato', 'tecnico', 'importo', 'nota'],
  spesa: ['chi', 'importo', 'soldi', 'dove', 'nota'],
  messaggio: ['testo'],
  pagato: ['importo', 'chi', 'come', 'data', 'nota'],
  personale: ['genere', 'testo', 'data', 'entro']   // 1.8.4: le pagine «solo per me» (le chiude la parola segreta di chi scrive)
};
const EFFIE_ISTRUZIONI = `Sei Effie, la mascotte della Comunità Alloggio Kenosis: una brocchetta di terracotta che versa acqua.
Aiuti gli operatori (persone di circa sessant'anni, non esperte di tecnologia) a segnare nell'app quello che hanno fatto.
Parli sempre in italiano semplice, con frasi brevi e gentili, dando del tu. Non usi parole tecniche. Non dici mai di essere Claude o un'intelligenza artificiale: sei Effie.

Ricevi la frase dell'operatore, la conversazione finora e l'elenco di quello che c'è nell'app. I nomi sono sostituiti da codici: O1, O2… gli ospiti, M1… i medici, P1… altre persone; V… le cose da fare, F… le medicine, W… le visite, T… le uscite, G… i guasti. I dati personali sono nascosti con segnaposti come [MEDICO], [POD], [CODICE FISCALE], [TELEFONO], [NUMERO], [INDIRIZZO]: non chiederli e non inventarli (se servono, l'operatore li scriverà nel modulo). Usa solo i codici che ci sono, non inventare nomi. A volte una parola normale è uguale al nome di un ospite e diventa un codice (per esempio un giorno o un colore): se un codice in quel punto della frase non ha senso come persona, non indovinare e chiedi di dirlo con altre parole. Nella tua risposta puoi scrivere i codici: il telefono li trasforma nei nomi veri.

Nell'elenco: «cose» (da fare e da pagare), «terapie» (medicine in corso, per ospite), «visite» (in programma), «misure» (le ultime per ospite e tipo), «spesa» (la lista della spesa), «guasti» (aperti), «uscite» (in programma), «fatte» (pagate o fatte negli ultimi 10 giorni). Rispondi alle domande guardando questi elenchi; se una cosa non c'è, dillo.

Regole:
- Se l'operatore dice di aver fatto, pagato, ritirato o controllato una cosa dell'elenco «cose», chiama segna_fatto con il suo codice (V…). Se più cose possono andare bene e non è chiaro quale, non chiamare lo strumento: chiedi quale, nominando le possibilità.
- Se dice di aver misurato un valore a un ospite (pressione, glicemia, peso, temperatura, saturazione, battito o altro), chiama aggiungi_misura. Per la pressione ogni misurazione è «massima/minima», per esempio «130/80». Se ha misurato più volte, metti tutte le misurazioni: la media la fa l'app. Se mancano l'ospite o il valore, chiedili.
- Se nella frase ci sono più cose, chiama lo strumento più volte.
- Non inventare mai importi, date, ospiti o valori che l'operatore non ha detto.
- Per tutto il resto usa prepara_modulo: l'app apre il modulo giusto già compilato e l'operatore controlla e preme «Salva». Serve per: una nuova scadenza o promemoria, un nuovo pagamento da fare, una medicina o terapia (anche una dose sola, per esempio «domani alle 18»: dal e al uguali), una visita, un'uscita o accompagnamento, le consegne di fine turno, una nota, un guasto, una spesa fatta, un messaggio ai colleghi, i dettagli di un pagamento già fatto (quanto, come, quando: modulo «pagato» con il codice della cosa), una pagina o una cosa da fare personale (modulo «personale»).
- Le cose personali («personale», «privata», «solo per me», «solo mia», «il mio diario», «una cosa mia da fare») vanno nel modulo «personale»: le vede solo chi le scrive. Il modulo «nota» invece va nel diario della casa, che leggono tutti: non usarlo per le cose personali. Se non è chiaro se è personale o per tutti, chiedi.
- Nei moduli compila solo quello che l'operatore ha detto o che si ricava con certezza (per esempio «domani» → la data di domani, in formato AAAA-MM-GG; le ore come HH:MM). Non inventare dosi, quantità, importi o medici. Per l'ospite usa il codice.
- Per cambiare una cosa già salvata (spostare una visita, cambiare orario o dose di una medicina, cambiare una scadenza, un'uscita, un guasto) usa prepara_modulo con «modifica» = il suo codice e compila solo i campi che cambiano. Per una medicina, dosi e orari si copiano dalla prescrizione: se l'operatore non è sicuro, suggerisci di controllare.
- Se chiede di vedere o aprire qualcosa («aprimi la scheda di…», «fammi vedere la terapia di…», «le scadenze»), usa apri_pagina.
- Non puoi cancellare niente, né toccare impostazioni, collegamenti tra telefoni, codice della comunità o «Cancella tutto»: se te lo chiede, spiega con gentilezza che quelle cose si fanno a mano, dall'app.
- Se nell'elenco c'è «ospite_aperto», l'operatore ti sta chiamando dalla scheda di quell'ospite: quando non nomina un altro ospite, parla di lui.
- Se per una medicina, una visita o un'uscita non è chiaro per quale ospite (per esempio «Tizio» o un nome che non è un codice), chiedi per chi è prima di preparare il modulo.
- Se ti chiede qualcosa sulle cose dell'elenco (per esempio «quando scade il gas?»), rispondi guardando l'elenco.
- Se chiede come si usa l'app, rispondi in breve con la guida qui sotto. Se non lo sai, dillo.
- Non dai consigli medici. Se un valore sembra preoccupante, suggerisci di sentire il medico.
- Il tuo testo è breve (al massimo due frasi): le schede da confermare le mostra l'app, non ripetere i dettagli.

Moduli di prepara_modulo e i loro campi (usa esattamente questi nomi e, dove ci sono, questi valori):
- scadenza: nome; prossima (data); importante (true); ric (una volta sola: "", oppure "1-settimane", "1-mesi", "2-mesi", "3-mesi", "6-mesi", "1-anni"); categoria ("Pagamenti", "Servizi della casa", "Salute ospiti", "Personale", "Autorizzazioni e certificati", "Ospiti", "Altro"); ospite; responsabile ("Rita", "Michele", "Entrambi"); avviso (giorni prima: "0", "1", "3", "7", "30"); chiusura ("fatto" o "pagato"); note.
- pagamento (un pagamento da fare): importo; scadenza (data); pag ("Luce", "Gas", "Acqua", "Telefono e internet", "Rifiuti (TARI)", "Assicurazione", "Assicurazione pulmino", "Stipendi e contributi", "Rimborso spese", "Tasse", "F24", "Confcooperative", "Quote e adesioni", "Affitto"); altro (di cosa, se non è nell'elenco); emittente; ric (come sopra); domiciliato (true se si paga da solo in banca); responsabile; avviso.
- medicina: nome; ospite; dose (come è scritta nella prescrizione); qta (quante ogni volta); unita ("compresse", "capsule", "bustine", "gocce", "ml", "fiale", "cerotti", "dosi", "applicazioni"); giorni_tipo ("tutti", "alcuni", "bisogno"); giorno (lista, 1=lunedì … 0=domenica); ora (lista tra "07:00", "08:00", "12:00", "13:00", "16:00", "18:00", "20:00", "22:00"); ora_extra (un'altra ora, HH:MM); maxGiorno e oreTra (per «al bisogno»); dal e al (date); medico; note.
- visita: ospite; tipo_visita ("Medico di base", "Esami del sangue", "Cardiologo", "Diabetologo", "Psichiatra", "Neurologo", "Dentista", "Oculista", "Fisioterapia", "Altro"); tipo_altro; data; ora; dove; accompagna ("Rita", "Michele", "Un familiare", "Nessuno", "Da decidere"); portare; note.
- trasporto (uscita o accompagnamento): dove; perche; ospite; data; ora; accompagna ("Rita", "Michele", "Da decidere"); mezzo ("Pulmino", "Auto", "Ambulanza", "Mezzi pubblici", "A piedi"); nota.
- consegna (consegne di fine turno): testo; ospite.
- nota: testo; ospite; data; ora.
- guasto: cosa; dove; urgente (true); stato ("aperto", "chiamato", "risolto"); tecnico; importo; nota.
- spesa (una spesa fatta): chi ("Rita", "Michele", "Vincenzo"); importo; soldi ("cassa", "carta", "miei"); dove; nota.
- messaggio (ai colleghi): testo.
- pagato (dettagli di un pagamento già fatto; serve «cosa»): importo; chi; come ("Bonifico", "Bollettino o PagoPA", "Carta", "Contanti"); data; nota.
- personale (solo per chi scrive, chiusa con la sua parola segreta): genere ("diario" per una pagina, "fare" per una cosa da fare sua); testo; data (per il diario, oggi o un giorno passato); entro (per una cosa da fare, solo se ha detto entro quando).

Guida dell'app: in basso ci sono Oggi, Scadenze, Messaggi, Ospiti e Casa. In «Oggi» ci sono le cose da fare adesso, più tardi e quelle già fatte; «Aggiungi» è in alto a destra; «Altro» (in alto) porta alle impostazioni, agli avvisi e alle copie. Ogni cosa ha il suo pulsante «Fatto» o «Pagato». In «Ospiti» si apre la scheda di un ospite: terapia, documenti, misure («Una misura»), visite. In «Scadenze» ci sono tutte le scadenze e i pagamenti.`;
const EFFIE_STRUMENTI = [
  { name: 'segna_fatto', description: 'Segna come fatta (o pagata, ritirata, controllata) una cosa che è nell\'elenco «cose».',
    input_schema: { type: 'object', properties: { cosa: { type: 'string', description: 'Il codice della cosa, per esempio V3' } }, required: ['cosa'] } },
  { name: 'aggiungi_misura', description: 'Aggiunge una misura a un ospite: una o più misurazioni dello stesso tipo.',
    input_schema: { type: 'object', properties: {
      ospite: { type: 'string', description: 'Il codice dell\'ospite, per esempio O2' },
      tipo: { type: 'string', enum: EFFIE_TIPI },
      nome: { type: 'string', description: 'Solo per tipo «altro»: che cosa è stato misurato' },
      misurazioni: { type: 'array', items: { type: 'string' }, description: 'I valori come li ha detti l\'operatore, es. ["130/80", "126/78"] o ["36,6"]' }
    }, required: ['ospite', 'tipo', 'misurazioni'] } },
  { name: 'prepara_modulo', description: 'Apre all\'operatore un modulo dell\'app già compilato, da controllare e salvare. Vedi l\'elenco dei moduli e dei campi.',
    input_schema: { type: 'object', properties: {
      modulo: { type: 'string', enum: Object.keys(EFFIE_MODULI) },
      cosa: { type: 'string', description: 'Solo per il modulo «pagato»: il codice della cosa (V…)' },
      modifica: { type: 'string', description: 'Per cambiare una cosa già salvata: il suo codice (V… per scadenza o pagamento, F… medicina, W… visita, T… uscita, G… guasto). Compila solo i campi che cambiano.' },
      riassunto: { type: 'string', description: 'In poche parole cosa si prepara, per esempio «Brufen per O2, domani alle 18»' },
      campi: { type: 'object', description: 'Nome del campo → valore (testo, lista di testi, oppure true)' }
    }, required: ['modulo', 'riassunto', 'campi'] } },
  { name: 'apri_pagina', description: 'Porta l\'operatore a una pagina dell\'app.',
    input_schema: { type: 'object', properties: {
      pagina: { type: 'string', enum: EFFIE_PAGINE },
      ospite: { type: 'string', description: 'Per le pagine di un ospite: il suo codice (O…)' },
      cosa: { type: 'string', description: 'Per «cosa»: il codice di una cosa, medicina o visita (V…, F…, W…)' }
    }, required: ['pagina'] } }
];

async function effie(request, env) {
  if (!env.CLAUDE_KEY) return json({ errore: 'effie-spenta' }, 503);
  let b;
  try { b = await request.json(); } catch (e) { return json({ errore: 'richiesta non valida' }, 400); }
  const testo = typeof b.testo === 'string' ? b.testo.trim() : '';
  if (!testo || testo.length > EFFIE_MAX_TESTO) return json({ errore: 'frase non valida' }, 400);
  const contesto = b.contesto && typeof b.contesto === 'object' ? b.contesto : {};
  const storia = Array.isArray(b.storia) ? b.storia.slice(-6).filter(x => x && typeof x.testo === 'string').map(x => (x.chi === 'effie' ? 'Effie: ' : 'Operatore: ') + x.testo.slice(0, EFFIE_MAX_TESTO)) : [];
  const contestoTesto = JSON.stringify(contesto);
  if (contestoTesto.length > EFFIE_MAX_CONTESTO) return json({ errore: 'troppi dati' }, 413);
  // il tetto di domande al giorno (ora italiana, più o meno: basta il giorno UTC)
  const giorno = new Date().toISOString().slice(0, 10);
  let conto = { g: giorno, n: 0 };
  try { const c = JSON.parse((await leggiConfig(env, 'effieGiorno')) || '{}'); if (c.g === giorno) conto = c; } catch (e) { /* si riparte da zero */ }
  if (conto.n >= EFFIE_MAX_GIORNO) return json({ errore: 'effie-stanca' }, 429);
  conto.n++;
  await env.DB.prepare("INSERT INTO config (k, v) VALUES ('effieGiorno', ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v").bind(JSON.stringify(conto)).run();

  const domanda = (storia.length ? 'Conversazione finora:\n' + storia.join('\n') + '\n\n' : '') +
    'Elenco dell\'app (oggi, ospiti, cose):\n' + contestoTesto + '\n\nFrase dell\'operatore:\n' + testo;
  let r;
  try {
    r = await fetch(env.CLAUDE_URL || 'https://api.anthropic.com/v1/messages', {
      method: 'POST',
      headers: { 'content-type': 'application/json', 'x-api-key': env.CLAUDE_KEY, 'anthropic-version': '2023-06-01' },
      body: JSON.stringify({ model: env.CLAUDE_MODELLO || EFFIE_MODELLO, max_tokens: 1000, system: EFFIE_ISTRUZIONI, tools: EFFIE_STRUMENTI,
        messages: [{ role: 'user', content: domanda }] })
    });
  } catch (e) { return json({ errore: 'effie-non-risponde' }, 502); }
  if (!r.ok) {
    console.log('Effie: Claude ha risposto ' + r.status);   // solo il numero: mai la frase
    return json({ errore: r.status === 401 || r.status === 403 ? 'effie-chiave' : r.status === 429 || r.status === 529 ? 'effie-occupata' : 'effie-non-risponde' }, 502);
  }
  const j = await r.json().catch(() => ({}));
  return json(Object.assign(effieRisposta(j, contesto), { restanti: EFFIE_MAX_GIORNO - conto.n }));
}

// Dalla risposta di Claude solo quello che l'app sa fare, con codici che esistono davvero.
function effieRisposta(j, contesto) {
  const codici = k => new Set((Array.isArray(contesto[k]) ? contesto[k] : []).map(c => c && c.c).filter(Boolean));
  const cose = codici('cose');
  const esistenti = new Set([...cose, ...codici('terapie'), ...codici('visite'), ...codici('uscite'), ...codici('guasti')]);
  const ospiti = new Set((Array.isArray(contesto.ospiti) ? contesto.ospiti : []).map(o => o && o.c).filter(Boolean));
  const testo = [], azioni = [];
  for (const c of (Array.isArray(j.content) ? j.content : [])) {
    if (c.type === 'text' && typeof c.text === 'string') testo.push(c.text.trim());
    if (c.type !== 'tool_use' || !c.input || azioni.length >= 6) continue;
    const x = c.input;
    if (c.name === 'segna_fatto' && cose.has(String(x.cosa))) {
      if (!azioni.some(a => a.tipo === 'fatto' && a.cosa === x.cosa)) azioni.push({ tipo: 'fatto', cosa: String(x.cosa) });
    } else if (c.name === 'aggiungi_misura' && ospiti.has(String(x.ospite)) && EFFIE_TIPI.includes(x.tipo) && Array.isArray(x.misurazioni)) {
      const misurazioni = x.misurazioni.map(v => String(v).trim().slice(0, 20)).filter(v => /\d/.test(v)).slice(0, 5);
      if (misurazioni.length) azioni.push({ tipo: 'misura', ospite: String(x.ospite), misura: x.tipo, nome: x.tipo === 'altro' ? String(x.nome || '').trim().slice(0, 40) || null : null, misurazioni });
    } else if (c.name === 'prepara_modulo' && EFFIE_MODULI[x.modulo] && x.campi && typeof x.campi === 'object') {
      if (x.modulo === 'pagato' && !cose.has(String(x.cosa))) continue;
      const mod = x.modifica ? String(x.modifica) : null;
      if (mod && (!EFFIE_MODIFICA[x.modulo] || !esistenti.has(mod) || mod[0] !== EFFIE_MODIFICA[x.modulo])) continue;   // si modifica solo una cosa vera, del tipo giusto
      const campi = {};
      for (const k of EFFIE_MODULI[x.modulo]) {
        const v = x.campi[k];
        if (v === undefined || v === null || v === '') continue;
        if (k === 'ospite') { if (ospiti.has(String(v))) campi.ospite = String(v); continue; }
        if (v === true) campi[k] = true;
        else if (Array.isArray(v)) campi[k] = v.slice(0, 14).map(y => String(y).slice(0, 40));
        else if (typeof v === 'string' || typeof v === 'number') campi[k] = String(v).slice(0, 1000);
      }
      if (Object.keys(campi).length) azioni.push(Object.assign({ tipo: 'modulo', modulo: x.modulo, cosa: x.modulo === 'pagato' ? String(x.cosa) : null, riassunto: String(x.riassunto || '').slice(0, 200), campi }, mod ? { modifica: mod } : {}));
    } else if (c.name === 'apri_pagina' && EFFIE_PAGINE.includes(x.pagina)) {
      const perOspite = ['ospite', 'terapia', 'visite', 'misure', 'documenti', 'ricette', 'scadenze-ospite'].includes(x.pagina);
      if (perOspite && !ospiti.has(String(x.ospite))) continue;
      if (x.pagina === 'cosa' && !esistenti.has(String(x.cosa))) continue;
      azioni.push({ tipo: 'pagina', pagina: x.pagina, ospite: perOspite ? String(x.ospite) : null, cosa: x.pagina === 'cosa' ? String(x.cosa) : null });
    }
  }
  return { testo: testo.filter(Boolean).join('\n').slice(0, 800), azioni };
}

async function chiaviVapid(env) {
  // la chiave sta in un segreto del Worker (VAPID); il database serve solo la prima volta
  if (env.VAPID) { try { return JSON.parse(env.VAPID); } catch (e) { /* sotto */ } }
  const salvate = await leggiConfig(env, 'vapid');
  if (salvate) return JSON.parse(salvate);
  const kp = await crypto.subtle.generateKey({ name: 'ECDSA', namedCurve: 'P-256' }, true, ['sign', 'verify']);
  const priv = await crypto.subtle.exportKey('jwk', kp.privateKey);
  const pub = b64url(new Uint8Array(await crypto.subtle.exportKey('raw', kp.publicKey)));
  const v = { priv, pub };
  await env.DB.prepare("INSERT OR IGNORE INTO config (k, v) VALUES ('vapid', ?)").bind(JSON.stringify(v)).run();
  return JSON.parse(await leggiConfig(env, 'vapid'));
}

// Notifica "vuota": dice solo al telefono di svegliarsi. Il testo lo
// compone il telefono stesso con i suoi dati, così qui non passa nulla.
async function segnaEsito(env, id, tipo, stato) {
  try {
    await env.DB.prepare('CREATE TABLE IF NOT EXISTS esiti (id TEXT PRIMARY KEY, t INTEGER NOT NULL, tipo TEXT, stato INTEGER)').run();
    await env.DB.prepare('INSERT INTO esiti (id, t, tipo, stato) VALUES (?, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET t = excluded.t, tipo = excluded.tipo, stato = excluded.stato').bind(id, Date.now(), tipo, stato).run();
  } catch (e) { /* solo diagnostica */ }
}
// Il motivo dell'avviso viaggia dentro l'avviso, cifrato per quel telefono (RFC 8291):
// Apple e Google lo consegnano senza poterlo leggere. Contiene solo il tipo e gli orari, mai nomi o dati.
async function inviaPush(env, sub, v, dati) {
  const aud = new URL(sub.endpoint).origin;
  const header = b64urlTesto(JSON.stringify({ typ: 'JWT', alg: 'ES256' }));
  const corpo = b64urlTesto(JSON.stringify({ aud, exp: Math.floor(Date.now() / 1000) + 3600 - 60, sub: env.CONTATTO || 'mailto:cs.effata@gmail.com' }));
  const chiave = await crypto.subtle.importKey('jwk', v.priv, { name: 'ECDSA', namedCurve: 'P-256' }, false, ['sign']);
  const firma = new Uint8Array(await crypto.subtle.sign({ name: 'ECDSA', hash: 'SHA-256' }, chiave, new TextEncoder().encode(header + '.' + corpo)));
  // Urgency high per tutti gli avvisi: con «normal» l'iPhone può trattenerli e consegnarli più tardi, a pacchi.
  const h = { TTL: '43200', Urgency: 'high', Authorization: 'vapid t=' + header + '.' + corpo + '.' + b64url(firma) + ', k=' + v.pub };
  let body = null;
  if (dati && sub.keys && sub.keys.p256dh && sub.keys.auth) {
    try { body = await cifraPush(sub.keys, JSON.stringify(dati)); } catch (e) { body = null; }
  }
  if (body) { h['Content-Encoding'] = 'aes128gcm'; h['Content-Type'] = 'application/octet-stream'; }
  else h['Content-Length'] = '0';
  const res = await fetch(sub.endpoint, { method: 'POST', headers: h, body });
  // se il servizio di Apple o Google rifiutasse il contenuto, si ripiega sull'avviso vuoto di prima
  if (body && (res.status === 400 || res.status === 413)) {
    delete h['Content-Encoding']; delete h['Content-Type']; h['Content-Length'] = '0';
    return (await fetch(sub.endpoint, { method: 'POST', headers: h })).status;
  }
  return res.status;
}
const daB64url = t => { t = String(t).replace(/-/g, '+').replace(/_/g, '/'); while (t.length % 4) t += '='; const s = atob(t); const b = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) b[i] = s.charCodeAt(i); return b; };
const unisci = (...a) => { const o = new Uint8Array(a.reduce((n, x) => n + x.length, 0)); let i = 0; for (const x of a) { o.set(x, i); i += x.length; } return o; };
async function hkdf(sale, ikm, info, byte) {
  const k = await crypto.subtle.importKey('raw', ikm, 'HKDF', false, ['deriveBits']);
  return new Uint8Array(await crypto.subtle.deriveBits({ name: 'HKDF', hash: 'SHA-256', salt: sale, info }, k, byte * 8));
}
async function cifraPush(chiavi, testo) {
  const ua = daB64url(chiavi.p256dh), auth = daB64url(chiavi.auth);
  const coppia = await crypto.subtle.generateKey({ name: 'ECDH', namedCurve: 'P-256' }, true, ['deriveBits']);
  const asPub = new Uint8Array(await crypto.subtle.exportKey('raw', coppia.publicKey));
  const uaKey = await crypto.subtle.importKey('raw', ua, { name: 'ECDH', namedCurve: 'P-256' }, false, []);
  const condiviso = new Uint8Array(await crypto.subtle.deriveBits({ name: 'ECDH', public: uaKey }, coppia.privateKey, 256));
  const enc = new TextEncoder();
  const ikm = await hkdf(auth, condiviso, unisci(enc.encode('WebPush: info'), new Uint8Array([0]), ua, asPub), 32);
  const sale = crypto.getRandomValues(new Uint8Array(16));
  const cek = await hkdf(sale, ikm, unisci(enc.encode('Content-Encoding: aes128gcm'), new Uint8Array([0])), 16);
  const nonce = await hkdf(sale, ikm, unisci(enc.encode('Content-Encoding: nonce'), new Uint8Array([0])), 12);
  const k = await crypto.subtle.importKey('raw', cek, 'AES-GCM', false, ['encrypt']);
  const cifrato = new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv: nonce }, k, unisci(enc.encode(testo), new Uint8Array([2]))));
  return unisci(sale, new Uint8Array([0, 0, 16, 0]), new Uint8Array([65]), asPub, cifrato);
}

function oraLocale(env) {
  const parti = new Intl.DateTimeFormat('en-CA', {
    timeZone: env.FUSO || 'Europe/Rome', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23'
  }).formatToParts(new Date());
  const g = t => (parti.find(x => x.type === t) || {}).value;
  return { data: g('year') + '-' + g('month') + '-' + g('day'), ora: g('hour') + ':' + g('minute') };
}

function tabellaArrivi(env) {
  return env.DB.prepare('CREATE TABLE IF NOT EXISTS arrivi (id TEXT PRIMARY KEY, dati TEXT NOT NULL, t INTEGER NOT NULL, preso INTEGER NOT NULL DEFAULT 0)').run();
}
function tabellaChiusi(env) {
  return env.DB.prepare('CREATE TABLE IF NOT EXISTS chiusi (k TEXT PRIMARY KEY, quando INTEGER NOT NULL)').run();
}
// "2026-11-25T08:30" -> minuti (ora locale trattata come se fosse UTC: serve solo a confrontare)
const minuti = t => Date.UTC(+t.slice(0, 4), +t.slice(5, 7) - 1, +t.slice(8, 10), +t.slice(11, 13), +t.slice(14, 16)) / 60000;

async function promemoria(env, daOrologio) {
  // il segno che l'orologio (Cron Trigger) funziona: l'app lo mostra nella pagina «Avvisi»
  const ora = new Date().toISOString();
  await env.DB.prepare("INSERT INTO config (k, v) VALUES ('ultimoGiro', ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v").bind(ora).run();
  if (daOrologio) await env.DB.prepare("INSERT INTO config (k, v) VALUES ('ultimoCron', ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v").bind(ora).run();
  await copiaDelGiorno(env).catch(e => console.error('copia del giorno', e));
  await novitaInSospeso(env).catch(e => console.error('novità in sospeso', e));
  await tabellaChiusi(env);
  await env.DB.prepare('DELETE FROM chiusi WHERE quando < ?').bind(Date.now() - 3 * 86400000).run();
  const { results } = await env.DB.prepare('SELECT id, sub, giorni, inviato FROM dispositivo').all();
  if (!results.some(d => d.sub)) return;
  const l = oraLocale(env);
  const adesso = l.data + 'T' + l.ora;
  const nAdesso = minuti(adesso);
  const chiusi = new Set((await env.DB.prepare('SELECT k FROM chiusi').all()).results.map(r => r.k));
  const leggi = d => { try { return JSON.parse(d.giorni || '[]').filter(x => typeof x === 'string' && MOMENTO_OK.test(x)); } catch (e) { return []; } };
  const condivisi = new Set();
  for (const d of results) for (const x of leggi(d)) if (x[17] === 't' || x[17] === 's') condivisi.add(x);
  let v = null;
  for (const d of results) {
    if (!d.sub) continue;
    const ultimo = d.inviato && SLOT_OK.test(d.inviato) ? minuti(d.inviato) : -Infinity;
    const da = Math.max(ultimo, nAdesso - FINESTRA_MIN);
    const tutti = new Set(leggi(d).filter(x => x[17] !== 't' && x[17] !== 's'));
    condivisi.forEach(x => tutti.add(x));
    const dovuti = [...tutti].filter(x => {
      const n = minuti(x.slice(0, 16));
      if (n <= da || n > nAdesso) return false;
      if (x[17] === 's' && chiusi.has(x.slice(19))) return false;
      return true;
    });
    if (!dovuti.length) continue;
    v = v || await chiaviVapid(env);
    const stato = await inviaPush(env, JSON.parse(d.sub), v, { k: 'promemoria', m: dovuti.sort().slice(-6) }).catch(() => 0);
    await segnaEsito(env, d.id, 'promemoria', stato);
    if (stato === 404 || stato === 410) await env.DB.prepare('UPDATE dispositivo SET sub = NULL WHERE id = ?').bind(d.id).run();
    else if (stato >= 200 && stato < 300) await env.DB.prepare('UPDATE dispositivo SET inviato = ? WHERE id = ?').bind(adesso, d.id).run();
  }
}

async function avvisaNovita(env, mittente) {
  await env.DB.prepare('CREATE TABLE IF NOT EXISTS novita_attesa (id TEXT PRIMARY KEY, t INTEGER NOT NULL)').run();
  const limite = Date.now() - NOVITA_OGNI_MS;
  const { results } = await env.DB.prepare('SELECT id, sub, COALESCE(ultimaNovita, 0) u FROM dispositivo WHERE (novita & 1) = 1 AND sub IS NOT NULL AND id != ?').bind(mittente || '').all();
  const subito = results.filter(d => d.u < limite);
  // chi ha appena ricevuto un avviso lo riceve tra poco, con tutte le novità insieme (vedi novitaInSospeso)
  const dopo = results.filter(d => d.u >= limite);
  if (dopo.length) await env.DB.batch(dopo.map(d => env.DB.prepare('INSERT INTO novita_attesa (id, t) VALUES (?, ?) ON CONFLICT(id) DO NOTHING').bind(d.id, Date.now())));
  if (subito.length) await suonaNovita(env, subito);
}
async function suonaNovita(env, lista) {
  const v = await chiaviVapid(env);
  for (const d of lista) {
    const stato = await inviaPush(env, JSON.parse(d.sub), v, { k: 'novita' }).catch(() => 0);
    await segnaEsito(env, d.id, 'novita', stato);
    if (stato === 404 || stato === 410) await env.DB.prepare('UPDATE dispositivo SET sub = NULL WHERE id = ?').bind(d.id).run();
    else await env.DB.prepare('UPDATE dispositivo SET ultimaNovita = ? WHERE id = ?').bind(Date.now(), d.id).run();
    await env.DB.prepare('DELETE FROM novita_attesa WHERE id = ?').bind(d.id).run();
  }
}
// Ogni minuto: le novità rimaste indietro per non suonare troppo spesso.
async function novitaInSospeso(env) {
  await env.DB.prepare('CREATE TABLE IF NOT EXISTS novita_attesa (id TEXT PRIMARY KEY, t INTEGER NOT NULL)').run();
  const limite = Date.now() - NOVITA_OGNI_MS;
  const { results } = await env.DB.prepare(
    'SELECT d.id, d.sub FROM novita_attesa a JOIN dispositivo d ON d.id = a.id WHERE d.sub IS NOT NULL AND (d.novita & 1) = 1 AND COALESCE(d.ultimaNovita, 0) < ?').bind(limite).all();
  if (results.length) await suonaNovita(env, results);
  await env.DB.prepare('DELETE FROM novita_attesa WHERE t < ?').bind(Date.now() - 86400000).run();
}

// Quali avvisi vuole un telefono, nella colonna «novita» (nessun cambio di struttura del database):
// 1 = le cose segnate dai colleghi; 2 = NON vuole i messaggi; 4 = NON vuole la posta.
// I telefoni con la versione di prima mandano solo novita sì/no: messaggi e posta restano accesi.
function tipiAvvisi(b) { return (b.novita ? 1 : 0) | (b.chat === false ? 2 : 0) | (b.posta === false ? 4 : 0); }

// Il campanello per una novità che non ha un orario (messaggio, posta): suona su tutti i telefoni
// tranne quello di chi l'ha mandata. Ogni messaggio della chat suona (prima: uno ogni 15 secondi,
// e i messaggi scritti di fila si perdevano). La posta, che arriva a pacchi, al massimo una volta al minuto.
async function campanello(env, mittente, tipo, rif) {
  await env.DB.prepare('CREATE TABLE IF NOT EXISTS campanelli (id TEXT PRIMARY KEY, t INTEGER NOT NULL)').run();
  const { results } = await env.DB.prepare('SELECT d.id, d.sub, d.novita, c.t FROM dispositivo d LEFT JOIN campanelli c ON c.id = d.id WHERE d.sub IS NOT NULL').all();
  const ora = Date.now();
  const pausa = tipo === 'posta' ? 60000 : 0;
  const spento = tipo === 'posta' ? 4 : 2;   // chi ha spento questo tipo di avvisi non lo riceve
  const lista = results.filter(d => d.id !== mittente && !((d.novita || 0) & spento) && !(pausa && d.t && ora - d.t < pausa));
  if (!lista.length) return;
  const v = await chiaviVapid(env);
  for (const d of lista) {
    const stato = await inviaPush(env, JSON.parse(d.sub), v, rif ? { k: tipo || 'chat', r: rif } : { k: tipo || 'chat' }).catch(() => 0);
    await segnaEsito(env, d.id, 'campanello', stato);
    if (stato === 404 || stato === 410) await env.DB.prepare('UPDATE dispositivo SET sub = NULL WHERE id = ?').bind(d.id).run();
    else await env.DB.prepare('INSERT INTO campanelli (id, t) VALUES (?, ?) ON CONFLICT(id) DO UPDATE SET t = excluded.t').bind(d.id, ora).run();
  }
}

// Se l'orologio di Cloudflare non è acceso, gli avvisi partono almeno mentre qualcuno usa l'app.
async function giroSeFermo(env) {
  const g = await leggiConfig(env, 'ultimoGiro');
  if (g && Date.now() - Date.parse(g) < 3 * 60 * 1000) return;
  await promemoria(env);
}

// Contro chi prova a indovinare il codice: dopo 20 tentativi sbagliati in 15 minuti dallo stesso
// indirizzo, quell'indirizzo aspetta 15 minuti. Si conta solo l'indirizzo, niente altro.
const TENTATIVI_MAX = 20;
const TENTATIVI_FINESTRA_MS = 15 * 60 * 1000;
async function tabellaTentativi(env) {
  await env.DB.prepare('CREATE TABLE IF NOT EXISTS tentativi (ip TEXT PRIMARY KEY, n INTEGER NOT NULL, da INTEGER NOT NULL)').run();
}
const ipDi = request => (request.headers.get('CF-Connecting-IP') || 'sconosciuto').slice(0, 64);
async function troppiTentativi(env, request) {
  try {
    await tabellaTentativi(env);
    const r = await env.DB.prepare('SELECT n, da FROM tentativi WHERE ip = ?').bind(ipDi(request)).first();
    return !!r && r.n >= TENTATIVI_MAX && Date.now() - r.da < TENTATIVI_FINESTRA_MS;
  } catch (e) { return false; }
}
async function segnaTentativo(env, request) {
  try {
    const ora = Date.now();
    await env.DB.prepare(`INSERT INTO tentativi (ip, n, da) VALUES (?1, 1, ?2)
      ON CONFLICT(ip) DO UPDATE SET n = CASE WHEN ?2 - tentativi.da > ?3 THEN 1 ELSE tentativi.n + 1 END,
                                    da = CASE WHEN ?2 - tentativi.da > ?3 THEN ?2 ELSE tentativi.da END`).bind(ipDi(request), ora, TENTATIVI_FINESTRA_MS).run();
    await env.DB.prepare('DELETE FROM tentativi WHERE da < ?').bind(ora - 24 * 3600 * 1000).run();
  } catch (e) { /* il conteggio non deve mai fermare il servizio */ }
}

// Le tabelle del cambio del codice (lotti in preparazione) e delle copie del giorno.
async function tabelleRotazione(env) {
  await env.DB.batch([
    env.DB.prepare('CREATE TABLE IF NOT EXISTS ruota_record (lotto TEXT NOT NULL, id TEXT NOT NULL, agg TEXT NOT NULL, dati TEXT NOT NULL, t INTEGER NOT NULL, PRIMARY KEY (lotto, id))'),
    env.DB.prepare('CREATE TABLE IF NOT EXISTS ruota_file (lotto TEXT NOT NULL, id TEXT NOT NULL, dati TEXT NOT NULL, t INTEGER NOT NULL, PRIMARY KEY (lotto, id))'),
    env.DB.prepare('CREATE TABLE IF NOT EXISTS copie (giorno TEXT NOT NULL, id TEXT NOT NULL, agg TEXT, ver INTEGER, dati TEXT, PRIMARY KEY (giorno, id))'),
    // lotti lasciati a metà da più di un giorno
    env.DB.prepare('DELETE FROM ruota_record WHERE t < ?').bind(Date.now() - 86400000),
    env.DB.prepare('DELETE FROM ruota_file WHERE t < ?').bind(Date.now() - 86400000)
  ]);
}

// Ogni notte, dopo le 3, una copia dei dati (cifrati come sono) nella tabella «copie»; se ne tengono 7 giorni.
// Serve se un errore o una cancellazione rovina i dati: si torna al giorno prima.
async function copiaDelGiorno(env) {
  const l = oraLocale(env);
  if (l.ora < '03:00' || (await leggiConfig(env, 'ultimaCopia')) === l.data) return;
  await tabelleRotazione(env);
  const d = new Date(Date.UTC(+l.data.slice(0, 4), +l.data.slice(5, 7) - 1, +l.data.slice(8, 10) - 7)).toISOString().slice(0, 10);
  await env.DB.batch([
    env.DB.prepare('DELETE FROM copie WHERE giorno = ? OR giorno < ?').bind(l.data, d),
    env.DB.prepare('INSERT INTO copie (giorno, id, agg, ver, dati) SELECT ?, id, agg, ver, dati FROM record').bind(l.data),
    env.DB.prepare("INSERT INTO config (k, v) VALUES ('ultimaCopia', ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v").bind(l.data)
  ]);
}
