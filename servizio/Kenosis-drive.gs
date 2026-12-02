/*
 * KENOSIS — L'ARCHIVIO SUL DRIVE
 * ==============================
 * Questo script gira sul Drive di generale@kasakenosis.it (100 TB).
 * L'app Kenosis gli manda le foto dei documenti, le bollette, i referti:
 * lui li mette nella cartella «App Kenosis», in sottocartelle ordinate:
 *   App Kenosis / Pagamenti / 2026 / Luce / 2026-12-01 Bolletta.pdf
 *   App Kenosis / Ospiti / Mario Rossi / 2026-11-20 Referto.jpg
 *   App Kenosis / Casa / 2026 / …
 * Quando un telefono vuole vedere un file, lo chiede a lui.
 *
 * Solo l'app che conosce la chiave può caricare o leggere: la chiave la sceglie
 * l'app la prima volta che si collega, e da lì in poi vale solo quella. Il primo
 * collegamento è possibile solo nei 30 minuti dopo «apriCollegamento», che si esegue
 * dall'editor e quindi solo con l'account generale@: chi trovasse l'indirizzo prima
 * non può prendersi lo script.
 * Lo script vede e tocca solo la cartella «App Kenosis».
 *
 * COME SI ATTIVA (una volta sola, dal computer, 5 minuti):
 *   1. Apri script.google.com con l'account generale@kasakenosis.it → «Nuovo progetto».
 *   2. Cancella quello che c'è e incolla tutto questo file. In alto, al posto di
 *      «Progetto senza titolo», scrivi «Kenosis Drive». Salva (icona del dischetto).
 *   3. In alto, accanto a «Esegui», scegli la funzione «apriCollegamento» e premi «Esegui».
 *      Google chiede i permessi: «Rivedi autorizzazioni» → generale@kasakenosis.it → «Avanzate» →
 *      «Vai a Kenosis Drive (non sicuro)» → «Consenti». (È «non sicuro» solo perché lo script
 *      l'avete scritto voi.) Da qui hai 30 minuti per collegare l'app (punto 5).
 *   3b. In alto a destra: «Esegui il deployment» → «Nuovo deployment».
 *      Ingranaggio accanto a «Seleziona tipo» → «App web».
 *        - Esegui come: «Me (generale@kasakenosis.it)»
 *        - Chi ha accesso: «Chiunque»
 *      → «Esegui il deployment».
 *   4. Copia l'«URL» dell'app web (finisce con /exec).
 *   5. Nell'app Kenosis: Impostazioni → Collegamenti → Archivio sul Drive →
 *      incolla l'indirizzo → «Collega». Fatto: gli altri telefoni si collegano da soli.
 *
 * Per aggiornarlo: incolla il codice nuovo, salva, poi «Esegui il deployment» →
 * «Gestisci deployment» → matita → Versione: «Nuova versione» → «Esegui il deployment».
 * (Così l'indirizzo resta lo stesso.)
 */

const CARTELLA = 'App Kenosis';
const MAX_MB = 45;

// Da eseguire dall'editor (quindi solo con l'account): per 30 minuti l'app può collegarsi.
// Se l'app era già collegata, la vecchia chiave smette di valere: ci si ricollega con una nuova.
function apriCollegamento() {
  const pr = PropertiesService.getScriptProperties();
  pr.deleteProperty('chiave');
  pr.setProperty('aperto', String(Date.now()));
  radice_();
  console.log('Aperto per 30 minuti: nell\'app tocca «Collega il Drive». Cartella: ' + CARTELLA);
}

function doGet() {
  return ContentService.createTextOutput('Kenosis Drive è acceso. Questo indirizzo va incollato nell\'app Kenosis.');
}

function doPost(e) {
  try {
    const q = JSON.parse((e && e.postData && e.postData.contents) || '{}');
    const pr = PropertiesService.getScriptProperties();
    let chiave = pr.getProperty('chiave');
    if (q.az === 'collega' && !chiave) {
      if (!/^[0-9a-f]{64}$/.test(q.k || '')) return esci_({ errore: 'chiave' });
      if (Date.now() - Number(pr.getProperty('aperto') || 0) > 30 * 60 * 1000) return esci_({ errore: 'chiuso' });
      const lock = LockService.getScriptLock();
      lock.waitLock(10000);
      try {
        chiave = pr.getProperty('chiave');
        if (!chiave) { pr.setProperty('chiave', q.k); chiave = q.k; }
      } finally { lock.releaseLock(); }
    }
    if (!chiave || !uguali_(String(q.k || ''), chiave)) return esci_({ errore: 'chiave' });

    if (q.az === 'collega' || q.az === 'stato') {
      const r = radice_();
      return esci_({ ok: true, cartella: r.getUrl(), nome: CARTELLA, usato: DriveApp.getStorageUsed(), limite: DriveApp.getStorageLimit(), account: Session.getEffectiveUser().getEmail() });
    }
    if (q.az === 'carica') {
      const dati = Utilities.base64Decode(String(q.dati || ''));
      if (dati.length > MAX_MB * 1024 * 1024) return esci_({ errore: 'troppo grande' });
      const dir = percorso_(String(q.cartella || 'Varie'));
      const f = dir.createFile(Utilities.newBlob(dati, String(q.mime || 'application/octet-stream'), nome_(q.nome)));
      if (q.descrizione) f.setDescription(String(q.descrizione).slice(0, 500));
      return esci_({ ok: true, id: f.getId(), url: f.getUrl() });
    }
    if (q.az === 'leggi') {
      const f = fileNostro_(q.id);
      const b = f.getBlob();
      return esci_({ ok: true, nome: f.getName(), mime: b.getContentType(), dati: Utilities.base64Encode(b.getBytes()) });
    }
    if (q.az === 'togli') {
      fileNostro_(q.id).setTrashed(true);
      return esci_({ ok: true });
    }
    return esci_({ errore: 'azione sconosciuta' });
  } catch (err) {
    return esci_({ errore: String(err && err.message || err).slice(0, 200) });
  }
}

/* ---------------------------------------------------------------- cartelle */

function radice_() {
  const pr = PropertiesService.getScriptProperties();
  const id = pr.getProperty('radice');
  if (id) { try { const f = DriveApp.getFolderById(id); if (!f.isTrashed()) return f; } catch (e) { /* rifatta sotto */ } }
  const lock = LockService.getScriptLock();
  lock.waitLock(20000);
  try {
    const it = DriveApp.getRootFolder().getFoldersByName(CARTELLA);
    const f = it.hasNext() ? it.next() : DriveApp.getRootFolder().createFolder(CARTELLA);
    pr.setProperty('radice', f.getId());
    return f;
  } finally { lock.releaseLock(); }
}

// «Pagamenti/2026/Luce» → la cartella, creandola se manca.
function percorso_(p) {
  let dir = radice_();
  const pezzi = p.split('/').map(nome_).filter(Boolean).slice(0, 5);
  if (!pezzi.length) return dir;
  const lock = LockService.getScriptLock();
  lock.waitLock(20000);
  try {
    for (const n of pezzi) {
      const it = dir.getFoldersByName(n);
      dir = it.hasNext() ? it.next() : dir.createFolder(n);
    }
  } finally { lock.releaseLock(); }
  return dir;
}

// Solo i file dentro «App Kenosis» (fino a 6 livelli sotto).
function fileNostro_(id) {
  const f = DriveApp.getFileById(String(id || ''));
  const r = radice_().getId();
  let livello = [f.getParents()];
  for (let i = 0; i < 7; i++) {
    const prossimo = [];
    for (const it of livello) while (it.hasNext()) {
      const p = it.next();
      if (p.getId() === r) return f;
      prossimo.push(p.getParents());
    }
    if (!prossimo.length) break;
    livello = prossimo;
  }
  throw new Error('file fuori dalla cartella');
}

function nome_(n) {
  return String(n || '').replace(/[\\/:*?"<>|\u0000-\u001f]+/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 120);
}
function uguali_(a, b) {
  if (a.length !== b.length) return false;
  let d = 0;
  for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return d === 0;
}
function esci_(o) {
  return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);
}
