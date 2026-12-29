// 1.8.6 — Lo script della posta non perde più le bollette che non riesce a leggere, né le mail dei medici (dati inventati, Gmail finta).
// Uso: node tests/prova_posta_script.mjs servizio/Kenosis-fatture.gs            → le prove
//      node tests/prova_posta_script.mjs servizio/Kenosis-fatture.gs --arrivi   → le bollette finte come le manda lo script (le usa prova_186.py)
import fs from 'fs';
import crypto from 'crypto';
const src = fs.readFileSync(process.argv[2], 'utf8');
const ok = (c, m) => { if (!c) { console.error('FALLITA: ' + m); process.exit(1); } console.log('ok ' + m); };
const ORA = Date.now(), GIORNO = 864e5;

// ------------------------------------------------ Google finto
const byte = x => Buffer.from(typeof x === 'string' ? Buffer.from(x, 'utf8') : Buffer.from(x.map(b => b & 255)));
const firmati = b => [...b].map(x => (x > 127 ? x - 256 : x));
function google({ posta = [], pdf = null, drive = true, prop = {}, medici = '[]' }) {
  const mandati = [], ricerche = [], proprieta = Object.assign({}, prop);
  const blob = d => ({ getBytes: () => firmati(byte(d)), getDataAsString: () => byte(d).toString('utf8') });
  const G = {
    console: { log() {}, warn() {} },
    Utilities: {
      DigestAlgorithm: { SHA_256: 'sha256' }, newBlob: blob, getUuid: () => crypto.randomUUID(),
      base64DecodeWebSafe: s => firmati(Buffer.from(s, 'base64url')), base64Decode: s => firmati(Buffer.from(s, 'base64')), base64Encode: b => byte(b).toString('base64'),
      computeDigest: (_, s) => firmati(crypto.createHash('sha256').update(s).digest()),
      computeHmacSha256Signature: (v, k) => firmati(crypto.createHmac('sha256', byte(k)).update(byte(v)).digest())
    },
    GmailApp: { search: q => { ricerche.push(q); const giorni = (q.match(/newer_than:(\d+)d/) || [])[1]; const a = (q.match(/after:(\d+)/) || [])[1], b = (q.match(/before:(\d+)/) || [])[1];
      if (/newer_than:365d/.test(q)) return posta.filter(m => /avvenuto invio promemoria/i.test(m.getSubject())).map(m => ({ getMessages: () => [m] }));
      if (/avvenuto invio Promemoria"|"posta certificata" filename|filename:pdf/.test(q)) return [];
      return posta.filter(m => { const t = m.getDate().getTime(); return giorni ? t > ORA - giorni * GIORNO : t / 1000 >= a && t / 1000 <= b; }).map(m => ({ getMessages: () => [m] })); } },
    PropertiesService: { getScriptProperties: () => ({ getProperty: k => (k in proprieta ? proprieta[k] : null), setProperty: (k, v) => { proprieta[k] = v; }, deleteProperty: k => { delete proprieta[k]; }, setProperties: o => Object.assign(proprieta, o) }) },
    LockService: { getScriptLock: () => ({ tryLock: () => true, releaseLock() {} }) },
    Session: { getEffectiveUser: () => ({ getEmail: () => 'cooperativa@esempio.invalid' }) },
    UrlFetchApp: { fetch: (u, o) => { mandati.push(JSON.parse(o.payload)); return { getResponseCode: () => 200 }; } },
    ScriptApp: {}, DriveApp: {}, DocumentApp: { openById: () => ({ getBody: () => ({ getText: () => pdf || '' }) }) },
    Drive: drive ? { Files: { create: () => { if (pdf === null) throw new Error('non si apre'); return { id: 'x' }; }, remove() {} } } : undefined
  };
  const chiave = 'KNS1.' + Buffer.from(JSON.stringify({ u: 'http://localhost', k: Buffer.alloc(32, 7).toString('base64') })).toString('base64url');
  const f = new Function(...Object.keys(G), src.replace('INCOLLA-QUI-LA-CHIAVE\'', chiave + '\'').replace('const MEDICI = [];', 'const MEDICI = ' + medici + ';') + '; return { controllaPosta, leggiMessaggio_, SCRIPT_, idArrivo_, chiavi_, mediciNoti_, filtro_ };')(...Object.values(G));
  return Object.assign(f, { mandati, ricerche, proprieta });
}
let n = 0;
const mail = (oggetto, corpo, { allegato = null, da = 'fatture <fatture@energiaesempio.it>', giorni = 1, massa = false } = {}) => { const id = 'msg' + (++n); return {
  getId: () => id, getSubject: () => oggetto, getFrom: () => da, getTo: () => 'cooperativa@esempio.invalid', getDate: () => new Date(ORA - giorni * GIORNO), getPlainBody: () => corpo,
  getHeader: h => (massa && h === 'List-Unsubscribe' ? '<https://esempio.invalid/via>' : ''),
  getAttachments: () => allegato ? [{ getName: () => allegato, getSize: () => 300000, copyBlob: () => null, getContentType: () => 'application/pdf' }] : [] }; };
const GAS = ['Documento contabile per la fornitura di gas emessa da Energia Esempio s.r.l. DIC 2026', 'Gentile cliente,\ncon la presente Le anticipiamo una copia di cortesia del documento.\nCordiali saluti'];
const dMeno = g => new Date(ORA + g * GIORNO).toISOString().slice(0, 10).split('-').reverse().join('/');
const leggi = (m, o) => google(o || {}).leggiMessaggio_(m).map(x => x.dati);

if (process.argv[3] === '--arrivi') {
  const pdf = leggi(mail(...GAS, { allegato: 'F1.pdf' }), { drive: false })[0];
  const dati = leggi(mail(...GAS, { allegato: 'F2.pdf' }), { pdf: 'Energia Esempio srl\nTotale da pagare 123,45 €\n' })[0];
  const link = leggi(mail('La tua bolletta è disponibile', 'Accedi all\'area clienti per scaricarla.', { da: 'Acqua Esempio <noreply@acquaesempio.it>' }))[0];
  const medico = leggi(mail('Terapia', 'Buonasera,\nda domani la compressa della sera si sospende.\nCordiali saluti', { da: 'DOTT.SSA ANNA PROVA <anna.prova@esempio.invalid>', allegato: 'terapia.pdf' }))[0];
  console.log(JSON.stringify({ pdf, dati, link, medico }));
  process.exit(0);
}

// ------------------------------------------------ 1) quando si legge, tutto come prima
let d = leggi(mail(...GAS, { allegato: 'F1.pdf' }), { pdf: 'TOTALE DA PAGARE ENTRO IL ' + dMeno(20) + ' : 123,45 €' })[0];
ok(d.importo === 123.45 && d.scadenza && !d.daLeggere, 'PDF letto: importo e scadenza, niente da scrivere a mano');
// ------------------------------------------------ 2) quando non si legge, arriva lo stesso
d = leggi(mail(...GAS, { allegato: 'F1.pdf' }), { drive: false })[0];
ok(d && d.daLeggere === 'pdf' && d.importo === null && d.scadenza === null && d.tipo === 'avviso' && !d.attendibile, 'senza «Drive API»: la bolletta arriva, da completare (prima si perdeva)');
d = leggi(mail(...GAS, { allegato: 'F1.pdf' }), { pdf: null })[0];
ok(d && d.daLeggere === 'pdf', 'PDF rovinato o protetto: arriva lo stesso');
d = leggi(mail(...GAS, { allegato: 'F1.pdf' }), { pdf: 'Energia Esempio srl\nTotale da pagare 123,45 €\n' })[0];
ok(d && d.daLeggere === 'dati' && d.importo === 123.45 && d.scadenza === null, 'manca solo la scadenza: l\'importo letto non si butta via');
d = leggi(mail('La tua bolletta è disponibile', 'Accedi all\'area clienti per scaricarla.'))[0];
ok(d && d.daLeggere === 'link', '«è disponibile nell\'area clienti», senza allegato: arriva');
d = leggi(mail('Invio documento', 'In allegato.', { allegato: 'Bolletta_dicembre.pdf' }), { drive: false })[0];
ok(d && d.daLeggere === 'pdf', 'l\'oggetto non dice niente ma il file si chiama «Bolletta»: arriva');
// ------------------------------------------------ 3) quello che non è una bolletta resta fuori
for (const [o, c, x] of [['Risparmia sulla bolletta: scopri l\'offerta', 'Passa a noi, visualizza i prezzi', {}], ['Ricevuta di pagamento', 'Abbiamo ricevuto il pagamento della fattura', { allegato: 'ricevuta.pdf' }],
  ['Conferma pagamento fattura', 'Il pagamento è andato a buon fine', { allegato: 'conferma.pdf' }], ['Auguri di buone feste', 'Vi aspettiamo', { allegato: 'biglietto.pdf' }], ['Certificato medico', 'In allegato il certificato', { allegato: 'certificato.pdf' }],
  ['Riunione di giovedì', 'Parliamo anche delle bollette da pagare', {}], ['Newsletter: le novità sulle bollette', 'Leggi tutto, scarica la guida', {}]])
  ok(!leggi(mail(o, c, x), { drive: false }).length, 'resta fuori: «' + o + '»');
// ------------------------------------------------ 4) le mail dei medici
const DOTT = { da: 'DOTT.SSA ANNA PROVA <anna.prova@esempio.invalid>' };
d = leggi(mail('Terapia', 'Buonasera,\nda domani la compressa della sera si sospende.\n\nIl giorno mar 22 dic 2026 alle ore 10:00 Comunità <c@esempio.invalid>\nha scritto:\n> domanda di prima', Object.assign({ allegato: 'terapia.pdf' }, DOTT)))[0];
ok(d && d.tipo === 'mail' && d.fornitore === 'DOTT.SSA ANNA PROVA' && /si sospende\.$/.test(d.testo) && d.allegati[0] === 'terapia.pdf' && d.importo === null, 'una mail normale della dottoressa arriva, con il testo (senza la conversazione di prima) e i nomi degli allegati');
ok(leggi(mail('Ricetta', 'Allego la ricetta', Object.assign({ allegato: 'ricetta.pdf' }, DOTT)))[0].tipo === 'mail', 'la ricetta allegata a mano arriva come mail');
ok(leggi(mail('Notifica avvenuto invio Promemoria', 'Testo cambiato, senza numero', DOTT))[0].tipo === 'mail', 'una ricetta del sistema scritta in un altro modo non si perde');
d = leggi(mail('Notifica avvenuto invio Promemoria', 'la sua ricetta elettronica: n. 160A11111111111 del 23/12/2026 relativa al CF: ABCD* e la sua ricetta elettronica: n. 160A22222222222 del 24/12/2026 relativa al CF: EFGH*', DOTT));
ok(d.length === 2 && d.every(x => x.tipo === 'ricetta') && d[1].nre === '160A22222222222' && d[1].cf === 'EFGH' && d[0].data === '2026-12-23', 'due ricette nella stessa mail: due ricette nell\'app');
d = leggi(mail('Avviso di pagamento', 'Importo dovuto 80,00 € scadenza 20/01/2027', DOTT))[0];
ok(d.tipo === 'avviso' && d.importo === 80, 'se il medico manda un conto da pagare, resta un pagamento');
ok(!leggi(mail('Invito al webinar', 'Iscriviti', { da: 'Dott. Pubblicità <news@esempio.invalid>', massa: true })).length, 'le newsletter di un «Dott.» restano fuori');
ok(!leggi(mail('Ciao', 'Ci vediamo domani', { da: 'Mario Prova <mario@esempio.invalid>' })).length, 'le mail di chi non è un medico restano fuori');
ok(leggi(mail('Esami', 'Tutto bene', { da: 'Prova Mario <mprova@esempio.invalid>' }), { medici: '[["mario","prova"]]' })[0].tipo === 'mail', 'un medico scritto nell\'app si riconosce anche senza «Dott.»');
ok(!leggi(mail('Esami', 'Tutto bene', { da: 'Mario Altro <altro@esempio.invalid>' }), { medici: '[["mario","prova"]]' }).length, '…ma non basta il nome di battesimo uguale');
{ // chi ha mandato una ricetta si riconosce dall'indirizzo; il collega che l'ha inoltrata no
  const ric = mail('Notifica avvenuto invio Promemoria (invio del: 01-12-2026)', 'n. x', { da: 'Studio <studio@esempio.invalid>', giorni: 28 }), inol = mail('Fwd: Notifica avvenuto invio Promemoria', 'n. x', { da: 'Rita <rita@esempio.invalid>', giorni: 27 });
  const risposta = mail('Re: esami', 'Venite giovedì', { da: 'Studio <studio@esempio.invalid>', giorni: 6 }), rita = mail('Re: turni', 'Va bene', { da: 'Rita <rita@esempio.invalid>', giorni: 6 });
  const h = google({ posta: [ric, inol, risposta, rita], prop: { versione: '2', bollette171: '1', ricette: '1', ultimo: String(ORA - 3600e3), visti: JSON.stringify([risposta.getId()]) } });
  h.controllaPosta();
  const ids = h.mandati.flatMap(m => m.arrivi.map(a => a.id));
  ok(ids.length === 1 && ids[0] === h.idArrivo_(h.chiavi_(), 'd|' + risposta.getId()), 'chi ha già mandato una ricetta è un medico: ritrovata la sua mail di 6 giorni fa; quelle del collega che l\'ha inoltrata no');
  ok(h.filtro_().includes('from:studio@esempio.invalid') && !h.filtro_().includes('rita@') && h.filtro_().includes('from:dott ') && /\}$/.test(h.filtro_()), 'Gmail cerca anche le mail dei medici');
}
ok(/^const MEDICI = \[\];$/m.test(src), 'nel repository non c\'è nessun nome di medico');
// ------------------------------------------------ 5) il giro intero: numero dello script, PDF, bollette ritrovate
const vecchia = mail(...GAS, { allegato: 'F1.pdf', giorni: 6 }), vecchissima = mail(...GAS, { allegato: 'F1.pdf', giorni: 25 }), nostra = mail(...GAS, { allegato: 'F1.pdf', giorni: 2, da: 'Noi <cooperativa@esempio.invalid>' });
const fatto = { versione: '2', bollette171: '1', ricette: '1', ultimo: String(ORA - 3600e3), visti: JSON.stringify([vecchia.getId(), vecchissima.getId()]) };   // lo script di prima le aveva già viste e scartate
let g = google({ posta: [vecchia, vecchissima, nostra], drive: false, prop: fatto });
g.controllaPosta();
let id = g.mandati.flatMap(m => m.arrivi.map(a => a.id));
ok(id.length === 1 && id[0] === g.idArrivo_(g.chiavi_(), 'm|' + vecchia.getId()), 'dopo l\'aggiornamento ritrova la bolletta di 6 giorni fa che era stata scartata (non quella di 25, non le mail nostre)');
let info = g.mandati[g.mandati.length - 1].info;
ok(info.length <= 200 && info.includes('script n. ' + g.SCRIPT_) && /pdf no$/.test(info), 'dice all\'app che script è e che non apre i PDF: «' + info + '»');
const poi = google({ posta: [vecchia], pdf: 'x', drive: true, prop: g.proprieta });
poi.controllaPosta();
ok(!poi.mandati.flatMap(m => m.arrivi).length && /pdf sì$/.test(poi.mandati[0].info) && !('letti186' in poi.proprieta), 'la rilettura si fa una volta sola; con «Drive API» dice «pdf sì»');
const app = fs.readFileSync(new URL('../nuova/index.html', import.meta.url), 'utf8');
ok(Number(app.match(/const SCRIPT_POSTA = (\d+);/)[1]) === g.SCRIPT_, 'l\'app e lo script hanno lo stesso numero (' + g.SCRIPT_ + ')');
