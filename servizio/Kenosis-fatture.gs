/*
 * KENOSIS — FATTURE CHE ARRIVANO DA SOLE
 * ======================================
 * Questo script gira sulla Gmail della cooperativa (cs.effata@gmail.com).
 * Ogni 10 minuti guarda la posta nuova e cerca:
 *   - le fatture elettroniche (file .xml, .xml.p7m o .zip, anche girate da Tieni il Conto)
 *   - gli avvisi di Tieni il Conto / Zucchetti ("è arrivata una fattura")
 *   - le bollette e gli avvisi di pagamento scritti nell'email (PagoPA, F24, premi…)
 * e li manda all'app Kenosis, dove diventano scadenze da pagare.
 *
 * Tutto parte già CIFRATO: il servizio online non può leggere niente.
 * Lo script non può leggere i dati dell'app (ospiti, terapie): può solo depositare.
 *
 * COME SI ATTIVA (una volta sola, dal computer):
 *   1. Apri script.google.com con l'account cs.effata@gmail.com → "Nuovo progetto".
 *   2. Cancella quello che c'è e incolla tutto questo file. Salva (icona del dischetto).
 *   3. Nell'app Kenosis: Impostazioni → Fatture automatiche → "Prepara il collegamento"
 *      → "Copia la chiave". Incollala qui sotto al posto di INCOLLA-QUI-LA-CHIAVE
 *      (tra i due apici ' '). Non è il codice della comunità: è un'altra cosa.
 *   4. In alto scegli la funzione "avvia" e premi "Esegui". Google chiede i permessi:
 *      "Avanzate" → "Vai a … (non sicuro)" → "Consenti". (È "non sicuro" solo perché
 *      lo script l'avete scritto voi e non è passato dal controllo di Google.)
 *   5. Fatto. Nell'app, in Impostazioni, vedrai "Lo script ha controllato la posta …".
 *
 * FACOLTATIVO, per leggere anche le bollette in PDF: a sinistra "Servizi" → "+" →
 * "Drive API" → "Aggiungi". Poi di nuovo "avvia" → "Esegui".
 *
 * Per spegnerlo: funzione "ferma" → "Esegui".
 */

const CHIAVE = 'INCOLLA-QUI-LA-CHIAVE';

const PRIMA_VOLTA_GIORNI = 400;   // alla prima accensione guarda le email degli ultimi 400 giorni
const OGNI_MINUTI = 10;

/* ================================================================ comandi */

function avvia() {
  ferma();
  ScriptApp.newTrigger('controllaPosta').timeBased().everyMinutes(OGNI_MINUTI).create();
  const esito = controllaPosta();
  console.log('Acceso: controllerò la posta ogni ' + OGNI_MINUTI + ' minuti. ' + (esito || ''));
}

function ferma() {
  ScriptApp.getProjectTriggers().forEach(t => { if (t.getHandlerFunction() === 'controllaPosta') ScriptApp.deleteTrigger(t); });
}

// Ricomincia da capo (rilegge gli ultimi 400 giorni). Le fatture già entrate non entrano due volte.
function ricomincia() {
  PropertiesService.getScriptProperties().deleteAllProperties();
  console.log('Fatto: al prossimo giro rileggo la posta degli ultimi ' + PRIMA_VOLTA_GIORNI + ' giorni.');
}

function controllaPosta() {
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(5000)) return 'Un altro controllo è già in corso.';
  try {
    const ch = chiavi_();
    const pr = PropertiesService.getScriptProperties();
    const inizio = Date.now();
    const io = (Session.getEffectiveUser().getEmail() || '').toLowerCase();
    let ultimo = Number(pr.getProperty('ultimo')) || (Date.now() - PRIMA_VOLTA_GIORNI * 864e5);
    let visti = JSON.parse(pr.getProperty('visti') || '[]');
    const giaVisti = new Set(visti);
    const pacco = [];
    let messaggi = 0, trovate = 0;

    while (true) {
      const A = ultimo;
      let B = Math.min(Date.now() - 60 * 1000, A + 30 * 864e5);
      if (B <= A) break;
      let lista = cercaMessaggi_(A, B);
      while (lista === null) { B = A + Math.max(36e5, (B - A) / 4); lista = cercaMessaggi_(A, B); }   // troppe email: finestra più piccola
      let fermato = false;
      for (const msg of lista) {
        if (Date.now() - inizio > 4 * 60 * 1000) { fermato = true; ultimo = Math.max(ultimo, msg.getDate().getTime() - 1); break; }
        const id = msg.getId();
        if (giaVisti.has(id)) continue;
        giaVisti.add(id); visti.push(id);
        messaggi++;
        if (io && String(msg.getFrom()).toLowerCase().includes(io)) continue;   // email mandate da noi
        const trovati = leggiMessaggio_(msg);
        trovate += trovati.length;
        for (const t of trovati) pacco.push({ id: idArrivo_(ch, t.impronta), dati: cifra_(ch, t.dati) });
        if (pacco.length >= 40) manda_(ch, pacco.splice(0, pacco.length), '');
      }
      if (fermato) break;
      ultimo = Math.max(ultimo, B - 60 * 60 * 1000);   // un'ora di margine: Gmail a volte indicizza in ritardo
      if (B >= Date.now() - 2 * 60 * 1000) break;
    }
    const info = 'controllate ' + messaggi + ' email, trovate ' + trovate + ' fatture o avvisi';
    manda_(ch, pacco, info);   // anche vuoto: dice all'app che lo script è vivo
    if (visti.length > 400) visti = visti.slice(-400);
    pr.setProperties({ ultimo: String(ultimo), visti: JSON.stringify(visti) });
    console.log(info);
    return info;
  } finally {
    lock.releaseLock();
  }
}

/* ================================================================ Gmail */

const FILTRO_ = '{has:attachment fattura fatture bolletta bollette "avviso di pagamento" pagopa f24 scadenza "da pagare" premio zucchetti "tieni il conto"}';

// Le email tra A e B (in millisecondi), dalla più vecchia. null = troppe, serve una finestra più piccola.
function cercaMessaggi_(A, B) {
  const q = FILTRO_ + ' after:' + Math.floor(A / 1000) + ' before:' + Math.ceil(B / 1000) + ' -in:spam -in:trash -in:chats -in:sent';
  const thread = GmailApp.search(q, 0, 400);
  if (thread.length >= 400 && B - A > 36e5) return null;
  const out = [];
  for (const t of thread) for (const m of t.getMessages()) {
    const d = m.getDate().getTime();
    if (d >= A && d < B) out.push(m);
  }
  return out.sort((x, y) => x.getDate().getTime() - y.getDate().getTime());
}

function leggiMessaggio_(msg) {
  const base = {
    oggetto: String(msg.getSubject() || '').slice(0, 140),
    mittente: String(msg.getFrom() || '').slice(0, 120),
    ricevuto: msg.getDate().toISOString()
  };
  const out = [];
  let pdf = null;
  for (const a of msg.getAttachments({ includeInlineImages: false })) {
    const nome = String(a.getName() || '').toLowerCase();
    try {
      if (/\.zip$/.test(nome)) {
        for (const b of Utilities.unzip(a.copyBlob())) out.push(...fattureDaFile_(b.getBytes(), base, 'zip'));
      } else if (/\.(xml|p7m)$/.test(nome)) {
        out.push(...fattureDaFile_(a.getBytes(), base, 'xml'));
      } else if (/\.pdf$/.test(nome) && !pdf && a.getSize() < 8e6) {
        pdf = a;
      }
    } catch (e) { console.warn('Allegato non letto: ' + nome + ' — ' + e); }
  }
  if (out.length) return out;

  // Niente fattura elettronica: guardo il testo dell'email (e il PDF, se si può).
  let testo = String(msg.getPlainBody() || '').slice(0, 20000);
  const notifica = eNotificaZucchetti_(base.mittente, base.oggetto, testo);
  if (!notifica && !PAROLE_PAGAMENTO_.test(base.oggetto + ' ' + testo.slice(0, 3000))) return [];
  if (pdf) {
    const t = testoPdf_(pdf);
    if (t) testo += '\n' + t.slice(0, 20000);
  }
  const a = leggiAvviso_(testo, base, notifica);
  if (a) out.push({ impronta: 'm|' + msg.getId(), dati: a });
  return out;
}

// Testo di un PDF con il riconoscimento di Google Drive (solo se "Drive API" è attivo).
function testoPdf_(allegato) {
  if (typeof Drive === 'undefined' || !Drive.Files || !Drive.Files.create) return '';
  let id = null;
  try {
    const f = Drive.Files.create({ name: 'kenosis-lettura-temporanea', mimeType: 'application/vnd.google-apps.document' }, allegato.copyBlob(), { ocrLanguage: 'it' });
    id = f.id;
    return DocumentApp.openById(id).getBody().getText();
  } catch (e) {
    console.warn('PDF non letto: ' + e);
    return '';
  } finally {
    if (id) { try { Drive.Files.remove(id); } catch (e) { try { DriveApp.getFileById(id).setTrashed(true); } catch (e2) { /* pazienza */ } } }
  }
}

/* ================================================================ invio cifrato */

function chiavi_() {
  const c = String(CHIAVE || '').trim();
  if (!/^KNS1\.[A-Za-z0-9_-]+$/.test(c)) throw new Error('Manca la chiave dell\'app: incollala in alto, al posto di INCOLLA-QUI-LA-CHIAVE.');
  const j = JSON.parse(Utilities.newBlob(Utilities.base64DecodeWebSafe(c.slice(5))).getDataAsString());
  const K = Utilities.base64Decode(j.k);
  const t = s => Utilities.newBlob(s).getBytes();
  const h = s => Utilities.computeHmacSha256Signature(t(s), K);
  return { url: String(j.u).replace(/\/+$/, ''), enc: h('kenosis-arrivi-cifra'), mac: h('kenosis-arrivi-firma'), id: h('kenosis-arrivi-id'), token: hex_(h('kenosis-arrivi-accesso')) };
}

function manda_(ch, lista, info) {
  const r = UrlFetchApp.fetch(ch.url + '/api/arrivi', {
    method: 'post', contentType: 'application/json', muteHttpExceptions: true,
    headers: { 'X-Arrivi-Token': ch.token },
    payload: JSON.stringify({ arrivi: lista, info })
  });
  const st = r.getResponseCode();
  if (st === 401) throw new Error('La chiave non è più valida: nell\'app rifai "Prepara il collegamento" e incolla la chiave nuova.');
  if (st !== 200) throw new Error('Il servizio ha risposto ' + st + ': riprovo al prossimo giro.');
}

const u8_ = b => Array.from(b, x => x & 255);
const s8_ = a => a.map(x => (x > 127 ? x - 256 : x));
const hex_ = b => u8_(b).map(x => (x < 16 ? '0' : '') + x.toString(16)).join('');

function idArrivo_(ch, impronta) {
  return 'fa' + hex_(Utilities.computeHmacSha256Signature(Utilities.newBlob(impronta).getBytes(), ch.id)).slice(0, 30);
}

// Cifratura: flusso HMAC-SHA256 in modalità contatore + firma HMAC (cifra-poi-firma).
// La stessa che l'app sa aprire con le funzioni crittografiche del browser.
function cifra_(ch, oggetto) {
  const P = u8_(Utilities.newBlob(JSON.stringify(oggetto)).getBytes());
  const N = u8_(Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, Utilities.getUuid() + Utilities.getUuid() + Date.now())).slice(0, 16);
  const C = new Array(P.length);
  for (let i = 0; i * 32 < P.length; i++) {
    const blocco = u8_(Utilities.computeHmacSha256Signature(s8_(N.concat([(i >>> 24) & 255, (i >>> 16) & 255, (i >>> 8) & 255, i & 255])), ch.enc));
    for (let j = 0; j < 32 && i * 32 + j < P.length; j++) C[i * 32 + j] = P[i * 32 + j] ^ blocco[j];
  }
  const firma = u8_(Utilities.computeHmacSha256Signature(s8_([97, 49].concat(N, C)), ch.mac));
  return 'a1.' + Utilities.base64Encode(s8_(N.concat(C, firma)));
}

/* ================================================================
 * Da qui in giù: lettura delle fatture e degli avvisi. Non serve toccare.
 * ================================================================ */

const PAROLE_PAGAMENTO_ = /bollett|fattur|avviso di pagamento|pago\s?pa|\bf24\b|premio|\brata\b|da pagare|importo dovuto|addebit/i;

function fattureDaFile_(bytes, base, fonte) {
  const testo = testoFattura_(u8_(bytes));
  if (!testo) return [];
  const out = [];
  for (const f of leggiFatturaPA_(testo)) {
    if (/effat/i.test(f.fornitore)) continue;   // fattura emessa da noi
    const rate = f.rate.filter(r => r.scadenza || r.importo != null);
    const lista = rate.length ? rate : [{ modalita: f.rate[0] ? f.rate[0].modalita : '', scadenza: null, importo: null }];
    lista.forEach((r, i) => {
      const scadenza = r.scadenza || (f.data ? piuGiorni_(f.data, 30) : null);
      const dati = Object.assign({}, base, {
        v: 1, tipo: f.tipoDoc === 'TD04' ? 'nota' : 'fattura', attendibile: true, fonte,
        fornitore: f.fornitore, piva: f.piva, numero: f.numero, data: f.data, tipoDoc: f.tipoDoc,
        scadenza, stimata: !r.scadenza, importo: r.importo != null ? r.importo : (lista.length === 1 ? f.totale : null),
        totale: f.totale, rata: lista.length > 1 ? (i + 1) + '/' + lista.length : null,
        modalita: r.modalita || '', domiciliata: /^MP(19|20|21)$/.test(r.modalita || ''), pagopa: r.modalita === 'MP23',
        descrizione: f.descrizione
      });
      out.push({ impronta: 'f|' + (f.piva || f.fornitore) + '|' + f.numero + '|' + f.data + '|' + (dati.rata || ''), dati });
    });
  }
  return out;
}

function piuGiorni_(data, n) {
  const d = new Date(Date.UTC(+data.slice(0, 4), +data.slice(5, 7) - 1, +data.slice(8, 10) + n));
  return d.toISOString().slice(0, 10);
}

// Dai byte di un file (.xml, .xml.p7m firmato, anche in base64) al testo della fattura.
function testoFattura_(b) {
  if (!b.length) return '';
  let x = b;
  const inizio = latin1_(b.slice(0, 40)).replace(/\s/g, '');
  if (/^MI[A-Za-z0-9+/]/.test(inizio)) x = daBase64_(latin1_(b).replace(/[^A-Za-z0-9+/=]/g, ''));
  if (x[0] === 0x30) x = contenutoP7m_(x) || [];
  if (!x.length) return '';
  const t = decodifica_(x);
  return /FatturaElettronica/.test(t) ? t : '';
}

function latin1_(a) {
  let s = '';
  for (let i = 0; i < a.length; i += 8192) s += String.fromCharCode.apply(null, a.slice(i, i + 8192));
  return s;
}

function daBase64_(s) {
  const A = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
  const out = [];
  let buf = 0, n = 0;
  for (const c of s) {
    if (c === '=') break;
    const v = A.indexOf(c);
    if (v < 0) continue;
    buf = (buf << 6) | v; n += 6;
    if (n >= 8) { n -= 8; out.push((buf >> n) & 255); }
  }
  return out;
}

// Busta firmata (CAdES / PKCS#7): tiro fuori il contenuto, cioè l'XML.
function contenutoP7m_(b) {
  let migliore = null;
  const unisci = nodo => nodo.val ? b.slice(nodo.val[0], nodo.val[1]) : [].concat(...(nodo.figli || []).map(unisci));
  function leggi(pos, fine, prof) {
    const nodi = [];
    while (pos < b.length && (fine < 0 ? !(b[pos] === 0 && b[pos + 1] === 0) : pos < fine)) {
      const tag = b[pos++];
      if ((tag & 0x1f) === 0x1f) while (b[pos++] & 0x80) { /* tag lungo */ }
      let len = b[pos++];
      const indef = len === 0x80;
      if (!indef && len & 0x80) { const n = len & 0x7f; len = 0; for (let i = 0; i < n; i++) len = len * 256 + b[pos++]; }
      if (!indef && pos + len > b.length) throw new Error('busta rovinata');
      const nodo = { tag };
      if ((tag & 0x20) && prof < 40) {
        const r = leggi(pos, indef ? -1 : pos + len, prof + 1);
        nodo.figli = r.nodi;
        pos = indef ? r.pos + 2 : pos + len;
      } else if (indef) {
        throw new Error('busta non valida');
      } else {
        nodo.val = [pos, pos + len];
        pos += len;
      }
      if ((tag & 0x1f) === 4) {
        const c = unisci(nodo);
        if (c.length > 60 && (!migliore || c.length > migliore.length)) {
          const t = latin1_(c.slice(0, 4000));
          if (/</.test(t) && /FatturaElettronica/.test(t)) migliore = c;
        }
      }
      nodi.push(nodo);
    }
    return { nodi, pos };
  }
  try { leggi(0, b.length, 0); } catch (e) { /* uso quello che ho trovato */ }
  return migliore;
}

function decodifica_(b) {
  let x = b;
  if (x[0] === 0xef && x[1] === 0xbb && x[2] === 0xbf) x = x.slice(3);
  const testa = latin1_(x.slice(0, 200));
  const enc = (testa.match(/encoding\s*=\s*["']([^"']+)/i) || [])[1] || 'utf-8';
  if (/utf-?8/i.test(enc)) {
    const t = utf8_(x);
    if (t !== null) return t;
  }
  const W = { 128: 8364, 130: 8218, 132: 8222, 133: 8230, 145: 8216, 146: 8217, 147: 8220, 148: 8221, 150: 8211, 151: 8212 };
  let s = '';
  for (const c of x) s += String.fromCharCode(W[c] || c);
  return s;
}
function utf8_(b) {
  let s = '';
  for (let i = 0; i < b.length;) {
    const c = b[i];
    let cp, n;
    if (c < 0x80) { cp = c; n = 1; }
    else if (c >= 0xc2 && c < 0xe0) { cp = c & 0x1f; n = 2; }
    else if (c >= 0xe0 && c < 0xf0) { cp = c & 0x0f; n = 3; }
    else if (c >= 0xf0 && c < 0xf5) { cp = c & 0x07; n = 4; }
    else return null;
    for (let k = 1; k < n; k++) {
      if ((b[i + k] & 0xc0) !== 0x80) return null;
      cp = (cp << 6) | (b[i + k] & 0x3f);
    }
    s += String.fromCodePoint(cp);
    i += n;
  }
  return s;
}

// FatturaPA (tracciato dell'Agenzia delle Entrate): uguale per tutti i fornitori.
function leggiFatturaPA_(xml) {
  const s = xml.replace(/<(\/?)[A-Za-z_][\w.-]*:/g, '<$1').replace(/<!--[\s\S]*?-->/g, '');
  const re = t => new RegExp('<' + t + '(?:\\s[^>]*)?>([\\s\\S]*?)</' + t + '\\s*>', 'g');
  const blocchi = (x, t) => { const o = []; let m; const r = re(t); while (x && (m = r.exec(x))) o.push(m[1]); return o; };
  const blocco = (x, t) => blocchi(x, t)[0] || '';
  const valore = (x, t) => ent_(blocco(x, t).replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g, '$1').trim());
  const num = v => { const n = parseFloat(String(v || '').replace(',', '.')); return isNaN(n) ? null : Math.round(n * 100) / 100; };

  const testa = blocco(s, 'FatturaElettronicaHeader');
  const ced = blocco(testa, 'CedentePrestatore');
  const anag = blocco(ced, 'Anagrafica');
  const fornitore = (valore(anag, 'Denominazione') || [valore(anag, 'Nome'), valore(anag, 'Cognome')].filter(Boolean).join(' ')).replace(/\s+/g, ' ').slice(0, 120);
  const iva = blocco(ced, 'IdFiscaleIVA');
  const piva = (valore(iva, 'IdCodice') ? valore(iva, 'IdPaese') + valore(iva, 'IdCodice') : valore(ced, 'CodiceFiscale')).slice(0, 30);

  return blocchi(s, 'FatturaElettronicaBody').map(body => {
    const dg = blocco(body, 'DatiGeneraliDocumento');
    let totale = num(valore(dg, 'ImportoTotaleDocumento'));
    if (totale == null) {
      const r = blocchi(body, 'DatiRiepilogo');
      if (r.length) totale = Math.round(r.reduce((a, x) => a + (num(valore(x, 'ImponibileImporto')) || 0) + (num(valore(x, 'Imposta')) || 0), 0) * 100) / 100;
    }
    const rate = blocchi(body, 'DettaglioPagamento').map(d => ({
      modalita: valore(d, 'ModalitaPagamento'),
      scadenza: /^\d{4}-\d{2}-\d{2}/.test(valore(d, 'DataScadenzaPagamento')) ? valore(d, 'DataScadenzaPagamento').slice(0, 10) : null,
      importo: num(valore(d, 'ImportoPagamento'))
    }));
    const linee = blocchi(body, 'DettaglioLinee').map(l => valore(l, 'Descrizione')).filter(Boolean);
    const descrizione = (linee.slice(0, 3).join(' · ') || valore(dg, 'Causale')).replace(/\s+/g, ' ').slice(0, 220);
    return {
      fornitore, piva,
      tipoDoc: valore(dg, 'TipoDocumento'),
      data: (valore(dg, 'Data') || '').slice(0, 10),
      numero: valore(dg, 'Numero').slice(0, 40),
      totale, rate, descrizione
    };
  });
}
function ent_(t) {
  return t.replace(/&#x([0-9a-f]+);/gi, (_, h) => String.fromCodePoint(parseInt(h, 16))).replace(/&#(\d+);/g, (_, d) => String.fromCodePoint(+d))
    .replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&apos;/g, "'").replace(/&amp;/g, '&');
}

/* ---------------------------------------------- avvisi scritti nell'email */

// "È arrivata una fattura" da Tieni il Conto / Digital Hub (non gli avvisi sulle fatture che mandiamo noi).
function eNotificaZucchetti_(mittente, oggetto, testo) {
  const t = oggetto + ' ' + testo.slice(0, 2000);
  return /zucchetti|digital ?hub|tieni il conto/i.test(mittente + ' ' + t) && /fattur/i.test(t) &&
    /ricevut|nuov[ao] fattur|passiv|acquist|arrivat|disponibil|fornitor/i.test(t) && !/scartat|rifiutat|errat|non consegnat|consegnata al|inviata al/i.test(t);
}

const MESI_ = ['gennaio', 'febbraio', 'marzo', 'aprile', 'maggio', 'giugno', 'luglio', 'agosto', 'settembre', 'ottobre', 'novembre', 'dicembre'];

function leggiImporto_(t) {
  const N = '(\\d{1,3}(?:[.\\s]\\d{3})+,\\d{2}|\\d+,\\d{2}|\\d+\\.\\d{2}(?!\\d))';
  const chiavi = ['totale da pagare', 'importo da pagare', 'totale da versare', 'importo totale', 'totale bolletta', 'totale fattura', 'totale documento', 'importo dovuto', 'da pagare', 'importo', 'totale', 'premio'];
  for (const k of chiavi) {
    const m = t.match(new RegExp(k + '[^\\d€\\n]{0,40}(?:€|eur(?:o)?)?\\s*' + N, 'i')) || t.match(new RegExp(k + '[^\\d\\n]{0,40}' + N + '\\s*(?:€|eur)', 'i'));
    if (m) return numeroIt_(m[1]);
  }
  const m = t.match(new RegExp('€\\s*' + N)) || t.match(new RegExp(N + '\\s*(?:€|euro\\b)', 'i'));
  return m ? numeroIt_(m[1]) : null;
}
function numeroIt_(x) {
  let s = String(x).replace(/\s/g, '');
  if (/^\d+\.\d{2}$/.test(s)) return parseFloat(s);
  s = s.replace(/\./g, '').replace(',', '.');
  const n = parseFloat(s);
  return isNaN(n) ? null : n;
}
function leggiData_(t, chiavi) {
  const D = '(\\d{1,2})[/.\\-](\\d{1,2})[/.\\-](\\d{2,4})';
  const L = '(\\d{1,2})\\s+(' + MESI_.join('|') + ')\\s+(\\d{4})';
  for (const k of chiavi) {
    let m = t.match(new RegExp(k + '[^\\d\\n]{0,30}' + D, 'i'));
    if (m) return dataIt_(+m[1], +m[2], +m[3]);
    m = t.match(new RegExp(k + '[^\\d\\n]{0,30}' + L, 'i'));
    if (m) return dataIt_(+m[1], MESI_.indexOf(m[2].toLowerCase()) + 1, +m[3]);
  }
  return null;
}
function dataIt_(g, m, a) {
  if (a < 100) a += 2000;
  if (m < 1 || m > 12 || g < 1 || g > 31 || a < 2000 || a > 2100) return null;
  return a + '-' + String(m).padStart(2, '0') + '-' + String(g).padStart(2, '0');
}
function nomeMittente_(m) {
  const nome = String(m).replace(/<[^>]*>/, '').replace(/["']/g, '').trim();
  if (nome && !/@/.test(nome) && !/^(no-?reply|noreply|info|notifiche?)$/i.test(nome)) return nome.slice(0, 80);
  const dom = (String(m).match(/@([a-z0-9.-]+)/i) || [])[1] || '';
  const parte = dom.split('.').slice(-2, -1)[0] || dom;
  return parte ? parte.charAt(0).toUpperCase() + parte.slice(1) : '';
}

function leggiAvviso_(testo, base, notifica) {
  const t = String(testo).replace(/ /g, ' ').replace(/[ \t]+/g, ' ');
  const tutto = base.oggetto + '\n' + t;
  const importo = leggiImporto_(tutto);
  const scadenza = leggiData_(tutto, ['data di scadenza', 'scadenza', 'scade il', 'scadente il', 'da pagare entro', 'pagare entro', 'entro il', 'termine di pagamento', 'entro e non oltre il']);
  let fornitore = '', numero = '';
  if (notifica) {
    const f = t.match(/(?:fornitore|cedente(?:\/prestatore)?|emessa da|mittente|da parte di)\s*[:\-]?\s*([^\n]{2,80}?)(?:\s+(?:p\.?\s?iva|partita|numero|n\.|del\b)|\n|$)/i);
    fornitore = f ? f[1].replace(/[,;:]+$/, '').trim() : '';
    const n = t.match(/(?:numero(?: fattura)?|fattura n\.?|n\.)\s*[:\-]?\s*([A-Za-z0-9][A-Za-z0-9/_.\-]{0,30})/i);
    numero = n ? n[1].replace(/[.]+$/, '') : '';
  }
  if (!notifica && (importo == null || !scadenza)) return null;
  return Object.assign({}, base, {
    v: 1, tipo: notifica ? 'notifica' : 'avviso', attendibile: false, fonte: 'email',
    fornitore: fornitore || nomeMittente_(base.mittente), piva: '', numero,
    data: base.ricevuto.slice(0, 10), scadenza, stimata: false, importo,
    domiciliata: /addebit\w* (?:diretto|automatico|su(?:l)? (?:suo |vostro )?conto|in conto)|domiciliazion|domiciliat[ao]|\bsdd\b|\brid\b/i.test(t),
    pagopa: /pago\s?pa/i.test(tutto), f24: /\bf24\b/i.test(tutto),
    descrizione: base.oggetto
  });
}
