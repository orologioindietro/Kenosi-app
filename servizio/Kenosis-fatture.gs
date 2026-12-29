/*
 * KENOSIS — FATTURE CHE ARRIVANO DA SOLE
 * ======================================
 * Questo script gira sulla Gmail della cooperativa (cs.effata@gmail.com).
 * Ogni 10 minuti guarda la posta nuova e cerca:
 *   - le fatture elettroniche (file .xml, .xml.p7m o .zip, anche girate da Tieni il Conto)
 *   - gli avvisi di Tieni il Conto / Zucchetti ("è arrivata una fattura")
 *   - le bollette e gli avvisi di pagamento scritti nell'email (PagoPA, F24, premi…)
 *   - le fatture della lavanderia (coopsocialelibera@gmail.com), anche solo in PDF
 *   - le PEC inoltrate qui dalle caselle PEC (della cooperativa, di Rita, di Michele):
 *     legge il messaggio originale e riconosce solleciti, diffide e avvisi di pagamento
 *   - le ricette elettroniche del medico ("Notifica avvenuto invio Promemoria"): numero della ricetta,
 *     data e prime lettere del codice fiscale; l'app le abbina all'ospite (1.7)
 *   - una bolletta che si riconosce ma di cui non si leggono importo o scadenza (PDF chiuso, «è disponibile
 *     nell'area clienti»…) arriva lo stesso, da completare a mano: prima si perdeva in silenzio (1.8.6)
 *   - le mail dei medici, anche quando non sono ricette: chi ha già mandato una ricetta, chi si firma «Dott.» o
 *     «Dott.ssa», e i medici scritti nelle schede degli ospiti e delle medicine (1.8.6)
 * e li manda all'app Kenosis, dove diventano scadenze da pagare o avvisi da leggere.
 *
 * Tutto parte già CIFRATO: il servizio online non può leggere niente.
 * Lo script non può leggere i dati dell'app (ospiti, terapie): può solo depositare.
 *
 * COME SI ATTIVA (una volta sola, dal computer):
 *   1. Apri script.google.com con l'account cs.effata@gmail.com → "Nuovo progetto".
 *   2. Cancella quello che c'è e incolla tutto questo file. Salva (icona del dischetto).
 *   3. Nell'app Kenosis: Altro → Fatture automatiche → "Prepara il collegamento"
 *      → "Copia la chiave". Incollala qui sotto al posto di INCOLLA-QUI-LA-CHIAVE
 *      (tra i due apici ' '). Non è il codice della comunità: è un'altra cosa.
 *      AGGIORNARE: nell'app c'è «Copia lo script aggiornato»: ha già la chiave dentro.
 *      Si seleziona tutto il codice vecchio, si incolla il nuovo, si salva e si esegue "avvia".
 *   4. In alto scegli la funzione "avvia" e premi "Esegui". Google chiede i permessi:
 *      "Avanzate" → "Vai a … (non sicuro)" → "Consenti". (È "non sicuro" solo perché
 *      lo script l'avete scritto voi e non è passato dal controllo di Google.)
 *   5. Fatto. Nell'app, in Altro, vedrai "Lo script ha controllato la posta …".
 *
 * PER LEGGERE LE BOLLETTE IN PDF: a sinistra "Servizi" → "+" → "Drive API" → "Aggiungi".
 * Poi di nuovo "avvia" → "Esegui". Senza, le bollette in PDF arrivano nell'app ma importo e
 * scadenza vanno scritti a mano (l'app lo dice in Altro → Collegamenti).
 *
 * Per spegnerlo: funzione "ferma" → "Esegui".
 */

const CHIAVE = 'INCOLLA-QUI-LA-CHIAVE';
// I cognomi dei medici scritti nell'app: li mette «Copia lo script». Qui nel repository, che è pubblico, resta vuoto.
// A mano si aggiungono così, in minuscolo: [['rossi'], ['maria', 'bianchi']]
const MEDICI = [];

const PRIMA_VOLTA_GIORNI = 400;   // alla prima accensione guarda le email degli ultimi 400 giorni
const OGNI_MINUTI = 10;
const VERSIONE_ = '2';
// Il numero di questo script: lo manda all'app, che dice se quello incollato su Google è rimasto indietro (1.8.6).
// Va alzato insieme a SCRIPT_POSTA in nuova/index.html ogni volta che lo script cambia.
const SCRIPT_ = 3;
// Alla prima accensione di questa versione: rilegge le fatture della lavanderia e le PEC degli ultimi 120 giorni.
const RECUPERO_ = '{from:coopsocialelibera@gmail.com subject:"posta certificata" filename:postacert.eml}';
const RECUPERO_GIORNI = 120;
const LAVANDERIA_ = /coopsocialelibera@gmail\.com/i;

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
    MEDICI_NOTI_ = mediciNoti_(pr, io);

    // Una volta sola: le fatture della lavanderia e le PEC già arrivate (le vecchie versioni non le leggevano).
    if (pr.getProperty('versione') !== VERSIONE_) {
      const limite = Date.now() - RECUPERO_GIORNI * 864e5;
      for (const t of GmailApp.search(RECUPERO_ + ' newer_than:' + RECUPERO_GIORNI + 'd -in:spam -in:trash -in:sent', 0, 300)) {
        for (const msg of t.getMessages()) {
          if (Date.now() - inizio > 3 * 60 * 1000 || msg.getDate().getTime() < limite) continue;
          const trovati = leggiMessaggio_(msg);
          trovate += trovati.length;
          for (const x of trovati) pacco.push({ id: idArrivo_(ch, x.impronta), dati: cifra_(ch, x.dati) });
          if (pacco.length >= 40) manda_(ch, pacco.splice(0, pacco.length), '');
        }
      }
      pr.setProperty('versione', VERSIONE_);
    }

    // 1.7.1, una volta sola: le bollette in PDF dell'ultimo mese che dicono «documento contabile» o «fornitura di gas/luce»
    // invece di «bolletta» o «fattura» (le versioni di prima le scartavano). Se una era già arrivata, l'app non la doppia.
    if (pr.getProperty('bollette171') !== '1') {
      for (const t of GmailApp.search('filename:pdf ("documento contabile" OR "fornitura di gas" OR "fornitura di energia" OR "fornitura di luce" OR "fornitura di acqua") newer_than:30d -in:spam -in:trash -in:sent', 0, 50)) {
        for (const msg of t.getMessages()) {
          if (Date.now() - inizio > 3 * 60 * 1000) continue;
          const trovati = leggiMessaggio_(msg);
          trovate += trovati.length;
          for (const x of trovati) pacco.push({ id: idArrivo_(ch, x.impronta), dati: cifra_(ch, x.dati) });
          if (pacco.length >= 40) manda_(ch, pacco.splice(0, pacco.length), '');
        }
      }
      pr.setProperty('bollette171', '1');
    }

    // 1.7, una volta sola: le ricette dell'ultima settimana (le versioni di prima le saltavano). Quelle più vecchie
    // sono già state ritirate: l'app comunque non mette in Oggi ricette di più di 10 giorni fa.
    if (pr.getProperty('ricette') !== '1') {
      for (const t of GmailApp.search('subject:"avvenuto invio Promemoria" newer_than:7d -in:spam -in:trash -in:sent', 0, 100)) {
        for (const msg of t.getMessages()) {
          const base = { oggetto: String(msg.getSubject() || '').slice(0, 140), mittente: String(msg.getFrom() || '').slice(0, 120), ricevuto: msg.getDate().toISOString() };
          const corpo = String(msg.getPlainBody() || '').slice(0, 20000);
          if (!eRicetta_(base.oggetto, corpo)) continue;
          const trovati = leggiRicetta_(corpo, base);
          trovate += trovati.length;
          for (const x of trovati) pacco.push({ id: idArrivo_(ch, x.impronta), dati: cifra_(ch, x.dati) });
        }
      }
      pr.setProperty('ricette', '1');
    }

    // 1.8.6, una volta sola: rilegge gli ultimi 10 giorni, per ritrovare le bollette e le mail dei medici che le versioni di prima scartavano
    // senza dirlo. Quello che era già arrivato ha lo stesso codice: il servizio e l'app non lo prendono due volte.
    if (pr.getProperty('bollette186') !== '1') {
      const letti = new Set(JSON.parse(pr.getProperty('letti186') || '[]'));   // se il tempo non basta, si riprende da qui
      let finito = true;
      for (const t of GmailApp.search(filtro_() + ' newer_than:10d -in:spam -in:trash -in:chats -in:sent', 0, 200)) {
        for (const msg of t.getMessages()) {
          if (Date.now() - inizio > 3 * 60 * 1000) { finito = false; continue; }
          if (letti.has(msg.getId()) || msg.getDate().getTime() < Date.now() - 10 * 864e5 || (io && String(msg.getFrom()).toLowerCase().includes(io))) continue;
          letti.add(msg.getId());
          const trovati = leggiMessaggio_(msg);
          trovate += trovati.length;
          for (const x of trovati) pacco.push({ id: idArrivo_(ch, x.impronta), dati: cifra_(ch, x.dati) });
          if (pacco.length >= 40) manda_(ch, pacco.splice(0, pacco.length), '');
        }
      }
      if (pacco.length) manda_(ch, pacco.splice(0, pacco.length), '');
      if (finito) { pr.setProperty('bollette186', '1'); pr.deleteProperty('letti186'); }
      else pr.setProperty('letti186', JSON.stringify([...letti].slice(-400)));
    }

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
    const info = 'controllate ' + messaggi + ' email, trovate ' + trovate + ' fatture, avvisi, ricette o mail dei medici · script n. ' + SCRIPT_ + ' · pdf ' + (pdfAcceso_() ? 'sì' : 'no');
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

const FILTRO_ = '{has:attachment fattura fatture bolletta bollette "avviso di pagamento" pagopa f24 scadenza "da pagare" premio zucchetti "tieni il conto" from:coopsocialelibera@gmail.com subject:"posta certificata"}';

// Il filtro con i medici (1.8.6)
const filtro_ = () => FILTRO_.slice(0, -1) + ' from:dott from:dottoressa from:dottore from:dottor from:dottssa from:dr' +
  [...MEDICI_NOTI_].map(a => ' from:' + a).join('') + MEDICI.filter(m => m.length).map(m => ' from:(' + m.join(' ') + ')').join('') + '}';

// Le email tra A e B (in millisecondi), dalla più vecchia. null = troppe, serve una finestra più piccola.
function cercaMessaggi_(A, B) {
  const q = filtro_() + ' after:' + Math.floor(A / 1000) + ' before:' + Math.ceil(B / 1000) + ' -in:spam -in:trash -in:chats -in:sent';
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
  if (ePec_(base, msg)) return leggiPec_(msg, base);
  // 1.7: le ricette elettroniche del medico («Notifica avvenuto invio Promemoria»): numero, data, prime lettere del CF
  const corpoRicetta = String(msg.getPlainBody() || '').slice(0, 20000);
  if (eRicetta_(base.oggetto, corpoRicetta)) {
    const ricette = leggiRicetta_(corpoRicetta, base);
    return ricette.length ? ricette : leggiMailMedico_(msg, base);   // 1.8.6: una ricetta scritta in un altro modo non si perde
  }
  if (!eMedico_(msg, base)) return leggiPagamento_(msg, base);
  // 1.8.6: un medico può mandare anche la sua fattura; tutto il resto è una mail da leggere
  const paga = leggiPagamento_(msg, base).filter(x => x.dati.tipo === 'fattura' || (x.dati.importo != null && x.dati.scadenza));
  return paga.length ? paga : leggiMailMedico_(msg, base);
}

// Fatture, bollette e avvisi di pagamento.
function leggiPagamento_(msg, base) {
  const lav = LAVANDERIA_.test(base.mittente);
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
  if (out.length) {
    if (lav) out.forEach(o => { o.dati.pag = 'Lavanderia'; });
    return out;
  }

  // Niente fattura elettronica: guardo il testo dell'email (e il PDF, se si può).
  let testo = String(msg.getPlainBody() || '').slice(0, 20000);
  const notifica = eNotificaZucchetti_(base.mittente, base.oggetto, testo);
  if (lav) {
    if (!pdf && !/fattur|importo|pagament|totale/i.test(base.oggetto + ' ' + testo.slice(0, 3000))) return [];   // per esempio «passiamo domani per i sacchi»
    if (pdf) { const t = testoPdf_(pdf); if (t) testo += '\n' + t.slice(0, 20000); }
    return [{ impronta: 'l|' + msg.getId(), dati: leggiLavanderia_(testo, base) }];
  }
  if (!notifica && !PAROLE_PAGAMENTO_.test(base.oggetto + ' ' + testo.slice(0, 3000) + ' ' + (pdf ? String(pdf.getName() || '').replace(/[_-]+/g, ' ') : ''))) return [];
  let pdfLetto = false;
  if (pdf) {
    const t = testoPdf_(pdf);
    pdfLetto = String(t || '').trim().length > 20;
    if (t) testo += '\n' + t.slice(0, 20000);
  }
  const a = leggiAvviso_(testo, base, notifica) || bollettaDaLeggere_(testo, base, pdf, pdfLetto);
  if (a) out.push({ impronta: 'm|' + msg.getId(), dati: a });
  return out;
}

/* ---------------------------------------------- le mail dei medici (1.8.6) */

// Una mail del medico che non è una ricetta (una terapia, un certificato, una risposta) prima si perdeva: lo script
// cercava solo fatture e ricette. Chi è un medico: chi ha già mandato una ricetta alla cooperativa (lo impara da solo),
// chi si firma «Dott.», e i cognomi scritti nell'app. Meglio una mail in più da segnare «Letta» che una persa.
let MEDICI_NOTI_ = new Set();
const indirizzo_ = m => ((String(m).match(/[\w.+-]+@[\w.-]+/g) || []).pop() || '').toLowerCase();
const norm_ = s => String(s || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9]+/g, ' ').trim();
function mediciNoti_(pr, io) {
  let c = {};
  try { c = JSON.parse(pr.getProperty('medici') || '{}'); } catch (e) { c = {}; }
  if (c.t && Date.now() - c.t < 864e5) return new Set(c.l);
  const l = new Set(c.l || []);
  try {
    for (const t of GmailApp.search('subject:"avvenuto invio Promemoria" newer_than:365d -in:spam -in:trash -in:sent', 0, 60)) {
      for (const msg of t.getMessages()) {
        const a = indirizzo_(msg.getFrom());
        // quelle inoltrate da un collega non fanno di lui un medico
        if (a && a !== io && /^\s*notifica avvenuto invio promemoria/i.test(String(msg.getSubject() || ''))) l.add(a);
      }
    }
    pr.setProperty('medici', JSON.stringify({ t: Date.now(), l: [...l].slice(-20) }));
  } catch (e) { console.warn('Medici: ' + e); }
  return new Set([...l].slice(-20));
}
function eMedico_(msg, base) {
  const a = indirizzo_(base.mittente);
  if (MEDICI_NOTI_.has(a)) return true;
  const nome = ' ' + norm_(String(base.mittente).replace(/<[^>]*>/g, ' ')) + ' ', casella = a.split('@')[0];
  if (MEDICI.some(m => m.length && (m.every(p => nome.includes(' ' + p + ' ')) || m.every(p => p.length >= 4 && casella.includes(p))))) return true;
  return / (?:dott|dottssa|dottoressa|dottore|dottor|dr|drssa) /.test(nome) && !diMassa_(msg);
}
// Pubblicità e newsletter («Dott. … ti invita al webinar») hanno il pulsante per cancellarsi.
function diMassa_(msg) {
  try { return !!msg.getHeader('List-Unsubscribe'); } catch (e) { return false; }
}
function leggiMailMedico_(msg, base) {
  let t = String(msg.getPlainBody() || '').replace(/\r/g, '');
  const intera = t;
  const taglio = t.search(/\n\s*(?:Il|On)\s[^\n]{0,160}(?:\n[^\n]{0,80})?(?:ha scritto|wrote):|\n-{2,}\s*(?:Messaggio originale|Original message)/i);   // la risposta, non la mail di prima
  if (taglio >= 0) t = t.slice(0, taglio);
  t = t.split('\n').filter(x => !/^\s*>/.test(x)).join('\n').replace(/[ \t]+/g, ' ').replace(/\n\s*\n\s*\n+/g, '\n\n').trim();
  if (!t) t = intera.trim();
  const allegati = msg.getAttachments({ includeInlineImages: false }).map(x => String(x.getName() || '').slice(0, 100)).filter(Boolean).slice(0, 8);
  return [{ impronta: 'd|' + msg.getId(), dati: Object.assign({}, base, {
    v: 1, tipo: 'mail', attendibile: false, fonte: 'email', fornitore: nomeMittente_(base.mittente).replace(/\.$/, ''), piva: '', numero: '',
    data: base.ricevuto.slice(0, 10), scadenza: null, stimata: false, importo: null, testo: t.length > 1500 ? t.slice(0, 1499) + '…' : t, allegati, descrizione: ''
  }) }];
}

/* ---------------------------------------------- le bollette che non si leggono (1.8.6) */

// Una bolletta riconosciuta di cui non si trovano importo o scadenza entra lo stesso: l'app avvisa e li chiede a chi
// la apre. Meglio una mail in più da mettere da parte («Non serve») che una bolletta persa senza saperlo.
// daLeggere = il motivo: 'pdf' (allegato che non si è potuto aprire), 'dati' (aperto, ma manca qualcosa), 'link' (non è allegata).
const BOLLETTA_ = /bollett|fattura\b|fatture\b|documento contabile|fornitura di (?:gas|energia|luce|acqua)|avviso di pagamento|importo dovuto|da pagare|\bf24\b|pago\s?pa|premio (?:assicurativ|di polizza|annu)|quietanzamento/i;
const NON_BOLLETTA_ = /offert|scont[oi]\b|promo|risparmi|newsletter|webinar|black friday|auguri|ricevuta|quietanza\b|pagamento (?:ricevuto|effettuato|eseguito|riuscito|confermato|completato|andato)|(?:conferma|avvenuto) (?:di |del |dell['’])?(?:avvenuto )?pagamento|grazie per/i;
function bollettaDaLeggere_(testo, base, pdf, pdfLetto) {
  if (NON_BOLLETTA_.test(base.oggetto)) return null;
  const inizio = String(testo).slice(0, 3000);
  const nome = pdf ? String(pdf.getName() || '').replace(/[_-]+/g, ' ') : '';
  const si = pdf
    ? BOLLETTA_.test(base.oggetto) || BOLLETTA_.test(nome) || /(?:la|una) (?:sua|tua|vostra|copia (?:di cortesia )?della|nuova) (?:bolletta|fattura)|documento contabile|avviso di pagamento/i.test(inizio)
    : /bollett|fattura\b|fatture\b|documento contabile|avviso di pagamento/i.test(base.oggetto) && /disponibil|scaric|consult|visualizz|area (?:clienti|riservata|personale)|emess[ao]/i.test(base.oggetto + ' ' + inizio);
  if (!si) return null;
  const tutto = base.oggetto + '\n' + String(testo).replace(/\u00a0/g, ' ').replace(/[ \t]+/g, ' ');
  return Object.assign({}, base, {
    v: 1, tipo: 'avviso', attendibile: false, fonte: 'email', daLeggere: pdf ? (pdfLetto ? 'dati' : 'pdf') : 'link',
    fornitore: nomeMittente_(base.mittente), piva: '', numero: '', data: base.ricevuto.slice(0, 10),
    scadenza: leggiData_(tutto, SCADENZE_), stimata: false, importo: leggiImporto_(tutto),
    domiciliata: DOMICILIATA_.test(tutto), pagopa: /pago\s?pa/i.test(tutto), f24: /\bf24\b/i.test(tutto), descrizione: base.oggetto
  });
}

/* ================================================================ Ricette (1.7) */

// La mail del sistema delle ricette elettroniche: «la sua ricetta elettronica: n. 160A… del 09/12/2026 relativa al
// CF: ABCD* …». Il nome dell'ospite non c'è: ci sono solo le prime lettere del codice fiscale. L'app, sul telefono,
// le confronta con le schede degli ospiti. Il PDF non si legge (e non viaggia): in farmacia bastano numero e tessera.
const RICETTA_NRE_ = /ricetta\s+elettronica\s*:?\s*n\.?\s*([0-9A-Z]{10,20})/i;
function eRicetta_(oggetto, testo) {
  return /avvenuto invio promemoria/i.test(oggetto) || RICETTA_NRE_.test(String(testo).slice(0, 6000));
}
function leggiRicetta_(testo, base) {
  const t = String(testo).replace(/\r/g, '');
  const trovate = [...t.matchAll(new RegExp(RICETTA_NRE_.source, 'gi'))];   // 1.8.6: in una mail ce ne può essere più di una
  if (!trovate.length) return [];
  // il medico: il nome di chi manda (o, se l'ha inoltrata un collega, quello scritto nella mail inoltrata)
  const nomeDi = s => String(s || '').replace(/<[^>]*>/g, '').replace(/"/g, '').trim().replace(/\.$/, '');
  let medico = /dott/i.test(base.mittente) ? nomeDi(base.mittente) : '';
  if (!medico) { const m = t.match(/(?:Da|From)\s*:\s*"?((?:Dott|Dr)[^<\n"]{2,60})/i); if (m) medico = nomeDi(m[1]); }
  const visti = new Set();
  return trovate.map((n, i) => {
    const nre = n[1].toUpperCase();
    if (visti.has(nre)) return null;
    visti.add(nre);
    const dopo = t.slice(n.index, Math.min(n.index + 400, trovate[i + 1] ? trovate[i + 1].index : Infinity));
    const d = dopo.match(/\bdel\s+(\d{1,2})[\/.-](\d{1,2})[\/.-](\d{4})/i);
    const data = d ? d[3] + '-' + ('0' + d[2]).slice(-2) + '-' + ('0' + d[1]).slice(-2) : base.ricevuto.slice(0, 10);
    const c = dopo.match(/\bCF\s*:?\s*([A-Z0-9]{3,16})\s*\*?/i);
    const cf = c ? c[1].toUpperCase() : '';
    return { impronta: 'r|' + nre, dati: Object.assign({}, base, {
      v: 1, tipo: 'ricetta', fonte: 'email', nre, data, cf: cf.slice(0, 16), medico: medico.slice(0, 80)
    }) };
  }).filter(Boolean);
}

// Testo di un PDF con il riconoscimento di Google Drive (solo se "Drive API" è attivo).
function pdfAcceso_() { return typeof Drive !== 'undefined' && !!Drive.Files && !!Drive.Files.create; }
function testoPdf_(allegato) {
  if (!pdfAcceso_()) return '';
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

// 1.7.1: anche «Documento contabile per la fornitura di gas» (Free Energy), che non dice mai «bolletta» né «fattura».
const PAROLE_PAGAMENTO_ = /bollett|fattur|avviso di pagamento|pago\s?pa|\bf24\b|premio|\brata\b|da pagare|importo dovuto|addebit|documento contabile|fornitura di (?:gas|energia|luce|acqua)/i;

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
  // 1.7.1: «Data di scadenza delle condizioni economiche: 30/11/2027» non è la scadenza della bolletta.
  const NON_PAGAMENTO = /condizion|offert|contratt|validit|listino|prezz/i;
  for (const k of chiavi) {
    for (const m of t.matchAll(new RegExp(k + '([^\\d\\n]{0,30})' + D, 'gi'))) {
      if (!NON_PAGAMENTO.test(m[1])) return dataIt_(+m[2], +m[3], +m[4]);
    }
    for (const m of t.matchAll(new RegExp(k + '([^\\d\\n]{0,30})' + L, 'gi'))) {
      if (!NON_PAGAMENTO.test(m[1])) return dataIt_(+m[2], MESI_.indexOf(m[3].toLowerCase()) + 1, +m[4]);
    }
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
  if (nome && !/@/.test(nome) && !/^(no-?reply|noreply|info|notifiche?|fatture|fatturazione|bollette|amministrazione)$/i.test(nome)) return nome.slice(0, 80);
  const dom = (String(m).match(/@([a-z0-9.-]+)/i) || [])[1] || '';
  const parte = dom.split('.').slice(-2, -1)[0] || dom;
  return parte ? parte.charAt(0).toUpperCase() + parte.slice(1) : '';
}

const SCADENZE_ = ['data di scadenza', 'scadenza', 'scade il', 'scadente il', 'da pagare entro', 'pagare entro', 'entro il', 'termine di pagamento', 'entro e non oltre il'];
const DOMICILIATA_ = /addebit\w* (?:diretto|automatico|su(?:l)? (?:suo |vostro )?conto|in conto)|domiciliazion|domiciliat[ao]|\bsdd\b|\brid\b/i;
function leggiAvviso_(testo, base, notifica) {
  const t = String(testo).replace(/ /g, ' ').replace(/[ \t]+/g, ' ');
  const tutto = base.oggetto + '\n' + t;
  const importo = leggiImporto_(tutto);
  const scadenza = leggiData_(tutto, SCADENZE_);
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
    domiciliata: DOMICILIATA_.test(t),
    pagopa: /pago\s?pa/i.test(tutto), f24: /\bf24\b/i.test(tutto),
    descrizione: base.oggetto
  });
}


/* ---------------------------------------------- la lavanderia (coopsocialelibera@gmail.com) */

// Una fattura della lavanderia entra sempre: se l'importo non si legge, l'app chiede di scriverlo.
function leggiLavanderia_(testo, base) {
  const t = String(testo).replace(/\u00a0/g, ' ').replace(/[ \t]+/g, ' ');
  const tutto = base.oggetto + '\n' + t;
  const importo = leggiImporto_(tutto);
  const n = tutto.match(/fattura\s*(?:n\.?|nr\.?|numero|n°)\s*[:.]?\s*([A-Za-z0-9][A-Za-z0-9\/_.\-]{0,20})/i);
  const data = leggiData_(tutto, ['data fattura', 'data documento', 'fattura del', 'del']) || base.ricevuto.slice(0, 10);
  let scadenza = leggiData_(tutto, ['data di scadenza', 'scadenza', 'scade il', 'da pagare entro', 'pagare entro', 'entro il', 'termine di pagamento']);
  const stimata = !scadenza;
  if (!scadenza) scadenza = piuGiorni_(data, 30);
  let fornitore = nomeMittente_(base.mittente);
  if (!fornitore || /^gmail$/i.test(fornitore)) fornitore = 'Cooperativa Sociale Libera';
  return Object.assign({}, base, {
    v: 1, tipo: importo != null ? 'fattura' : 'avviso', attendibile: importo != null, fonte: 'email', pag: 'Lavanderia',
    fornitore, piva: '', numero: n ? n[1].replace(/[.]+$/, '') : '', data, scadenza, stimata, importo,
    domiciliata: false, pagopa: /pago\s?pa/i.test(tutto), f24: false, descrizione: base.oggetto
  });
}

/* ---------------------------------------------- le PEC inoltrate */

const RICEVUTA_PEC_ = /^(accettazione|non accettazione|presa in carico|avvenuta consegna|consegna|errore di consegna|preavviso di errore di consegna|rilevazione virus|mancata consegna)\s*:/i;

function ePec_(base, msg) {
  if (/^(posta certificata|anomalia messaggio)\s*:/i.test(base.oggetto) || RICEVUTA_PEC_.test(base.oggetto)) return true;
  if (/posta-certificata@|per conto di\s*:/i.test(base.mittente)) return true;
  return msg.getAttachments({ includeInlineImages: false }).some(a => /^(postacert\.eml|daticert\.xml)$/i.test(String(a.getName() || '')));
}

function leggiPec_(msg, base) {
  if (RICEVUTA_PEC_.test(base.oggetto)) return [];   // le ricevute delle PEC mandate da noi non servono
  const allegati = msg.getAttachments({ includeInlineImages: false });
  let casella = '';
  const dc = allegati.find(a => /^daticert\.xml$/i.test(String(a.getName() || '')));
  if (dc) {
    const x = dc.getDataAsString('UTF-8');
    const m = x.match(/<destinatari[^>]*tipo="certificato"[^>]*>([^<]+)</i) || x.match(/<destinatari[^>]*>([^<]+)</i);
    if (m) casella = m[1].trim();
  }
  if (!casella) casella = (String(msg.getTo() || '').match(/[\w.+-]+@[\w.-]+/) || [''])[0];
  const pc = allegati.find(a => /^postacert\.eml$/i.test(String(a.getName() || '')) || /message\/rfc822/i.test(String(a.getContentType() || '')));
  let orig = null;
  if (pc) { try { orig = leggiEml_(pc.getBytes()); } catch (e) { console.warn('PEC non letta: ' + e); } }
  const busta = String(msg.getPlainBody() || '');
  const oggetto = orig && orig.oggetto ? orig.oggetto : base.oggetto.replace(/^(posta certificata|anomalia messaggio)\s*:\s*/i, '');
  const mittente = orig && orig.da ? orig.da : ((busta.match(/inviato da\s*"?([^"\n\s]+@[^"\s\n]+)"?/i) || [])[1] || base.mittente);
  const testo = orig && orig.testo ? orig.testo : busta;
  let pdfTesto = '';
  const nomi = orig ? orig.allegati.map(a => a.nome) : [];
  if (orig) {
    for (const a of orig.allegati) {
      if (!/\.pdf$/i.test(a.nome) || a.dati.length > 8e6 || pdfTesto.length > 20000) continue;
      pdfTesto += '\n' + testoPdf_(Utilities.newBlob(a.dati, 'application/pdf', a.nome));
    }
  }
  const tutto = oggetto + '\n' + testo + '\n' + pdfTesto;
  const categoria = /sollecit|messa in mora|diffida|ingiunzion|decreto ingiuntivo|precetto|ultimo avviso|preavviso di (?:distacco|sospensione|risoluzione)|recupero credit|insolut|morosit|pignorament/i.test(tutto) ? 'sollecito'
    : /avviso di pagamento|cartella|pago\s?pa|\bf24\b|importo dovuto|da pagare|fattur|bollett|\brata\b/i.test(tutto) ? 'pagamento' : 'comunicazione';
  const importo = categoria === 'comunicazione' ? null : leggiImporto_(tutto);
  const scadenza = categoria === 'comunicazione' ? null : leggiData_(tutto, ['data di scadenza', 'scadenza', 'scade il', 'entro e non oltre il', 'da pagare entro', 'pagare entro', 'entro il', 'termine di']);
  const sintesi = String(testo).replace(/\r/g, '').replace(/[ \t]+/g, ' ').replace(/\n[ \t]*\n[\s\n]*/g, '\n\n').trim().slice(0, 1500);
  return [{ impronta: 'p|' + msg.getId(), dati: Object.assign({}, base, {
    v: 1, tipo: 'pec', fonte: 'pec', attendibile: false, casella: casella.slice(0, 120), mittente: String(mittente).slice(0, 120),
    oggetto: String(oggetto).slice(0, 200), categoria, importo, scadenza, sintesi, allegati: nomi.slice(0, 8), fornitore: nomeMittente_(mittente)
  }) }];
}

// Un messaggio email completo (il postacert.eml dentro la PEC): mittente, oggetto, testo, allegati.
function leggiEml_(bytes) {
  const radice = parteMime_(latin1_(u8_(bytes)));
  const out = { da: intestazione_(radice.h.from || ''), oggetto: intestazione_(radice.h.subject || ''), testo: '', allegati: [] };
  let html = '';
  (function giro(p, prof) {
    if (prof > 6) return;
    const ctRaw = p.h['content-type'] || 'text/plain';
    const ct = ctRaw.toLowerCase();
    if (/^multipart\//.test(ct)) {
      const b = (ctRaw.match(/boundary="?([^";]+)"?/i) || [])[1];
      if (b) dividiMime_(p.corpo, b).forEach(x => giro(parteMime_(x), prof + 1));
      return;
    }
    const nome = intestazione_((((p.h['content-disposition'] || '') + ';' + ctRaw).match(/(?:file)?name\*?="?([^";]+)"?/i) || [])[1] || '');
    const dati = corpoMime_(p.corpo, (p.h['content-transfer-encoding'] || '').toLowerCase());
    if (nome || /attachment/i.test(p.h['content-disposition'] || '')) { out.allegati.push({ nome: nome || 'allegato', dati: s8_(dati) }); return; }
    const cs = (ct.match(/charset="?([^";]+)"?/) || [])[1] || 'utf-8';
    let t = '';
    try { t = Utilities.newBlob(s8_(dati)).getDataAsString(cs); } catch (e) { t = latin1_(dati); }
    if (/^text\/plain/.test(ct) && !out.testo) out.testo = t;
    else if (/^text\/html/.test(ct) && !html) html = t;
  })(radice, 0);
  if (!out.testo && html) {
    out.testo = ent_(html.replace(/<(style|script)[\s\S]*?<\/\1>/gi, '').replace(/<br\s*\/?>|<\/(p|div|tr|li|h\d)>/gi, '\n').replace(/<[^>]+>/g, ' ').replace(/&nbsp;/gi, ' '));
  }
  return out;
}
function parteMime_(raw) {
  const m = raw.match(/\r?\n\r?\n/);
  const i = m ? m.index : -1;
  const testa = i < 0 ? raw : raw.slice(0, i);
  const corpo = i < 0 ? '' : raw.slice(i + m[0].length);
  const h = {};
  testa.replace(/\r?\n[ \t]+/g, ' ').split(/\r?\n/).forEach(r => {
    const k = r.indexOf(':');
    if (k > 0) { const n = r.slice(0, k).trim().toLowerCase(); if (!(n in h)) h[n] = r.slice(k + 1).trim(); }
  });
  return { h, corpo };
}
function dividiMime_(corpo, b) {
  const pezzi = corpo.split('--' + b);
  return pezzi.slice(1).filter(x => !/^--/.test(x)).map(x => x.replace(/^\r?\n/, ''));
}
function corpoMime_(s, enc) {
  if (enc === 'base64') return u8_(Utilities.base64Decode(s.replace(/[^A-Za-z0-9+/=]/g, '')));
  if (enc === 'quoted-printable') {
    const q = s.replace(/=\r?\n/g, '');
    const out = [];
    for (let i = 0; i < q.length; i++) {
      if (q[i] === '=' && /^[0-9A-F]{2}$/i.test(q.substr(i + 1, 2))) { out.push(parseInt(q.substr(i + 1, 2), 16)); i += 2; }
      else out.push(q.charCodeAt(i) & 255);
    }
    return out;
  }
  return Array.from(s, c => c.charCodeAt(0) & 255);
}
// «=?UTF-8?B?...?=» e «=?iso-8859-1?Q?...?=» delle intestazioni, in testo normale.
function intestazione_(v) {
  return String(v).replace(/\?=\s+=\?/g, '?==?').replace(/=\?([^?]+)\?([bq])\?([^?]*)\?=/gi, (t, cs, e, x) => {
    try {
      const b = e.toLowerCase() === 'b' ? Utilities.base64Decode(x) : s8_(corpoMime_(x.replace(/_/g, ' '), 'quoted-printable'));
      return Utilities.newBlob(b).getDataAsString(cs);
    } catch (err) { return x; }
  }).replace(/\s+/g, ' ').trim();
}
