// Pubblica il servizio Kenosis su Cloudflare e accende l'orologio degli avvisi.
// Parte da sola dopo ogni push su main che tocca il servizio (vedi .github/workflows/servizio.yml).
// Gira da solo su GitHub (Actions) ogni volta che cambia servizio/kenosis-worker.js.
// Serve un solo segreto nel repository: CLOUDFLARE_API_TOKEN (vedi servizio/LEGGIMI-avvisi.txt).
// Non stampa mai dati della comunità: solo nomi tecnici e numeri.

import { readFile } from 'node:fs/promises';

const NOME = process.env.KENOSIS_WORKER || 'kenosis-sync';
const OROLOGIO = '* * * * *';
const CONTATTO = 'mailto:cs.effata@gmail.com';
const TOKEN = (process.env.CLOUDFLARE_API_TOKEN || '').trim();
const API = process.env.CF_API || 'https://api.cloudflare.com/client/v4';

// 1.8.2: il registro è pubblico: dai messaggi d'errore si tolgono identificativi, email e chiavi
const pulisci = m => String(m || '').replace(/sk-[A-Za-z0-9_-]+/g, '…').replace(/\b[0-9a-f]{32}\b/gi, '…').replace(/[\w.+-]+@[\w-]+\.[\w.-]+/g, '…');
if (!TOKEN) {
  console.log('Manca il segreto CLOUDFLARE_API_TOKEN: niente da fare.');
  console.log('Istruzioni: servizio/LEGGIMI-avvisi.txt, parte A.');
  process.exit(0);
}

async function cf(metodo, percorso, corpo, tipo) {
  const headers = { Authorization: 'Bearer ' + TOKEN };
  if (corpo !== undefined && !tipo) headers['Content-Type'] = 'application/json';
  const r = await fetch(API + percorso, { method: metodo, headers, body: corpo === undefined ? undefined : (tipo ? corpo : JSON.stringify(corpo)) });
  const j = await r.json().catch(() => ({}));
  if (!r.ok || j.success === false) {
    const e = new Error(metodo + ' ' + percorso.replace(/[0-9a-f]{32}/g, '…') + ' → ' + r.status + ' ' + JSON.stringify(j.errors || j).slice(0, 300));
    e.status = r.status;
    throw e;
  }
  return j.result;
}

const conti = await cf('GET', '/accounts?per_page=50');
let conto = null;
for (const a of conti) {
  const script = await cf('GET', '/accounts/' + a.id + '/workers/scripts').catch(() => []);
  if (script.some(s => s.id === NOME)) { conto = a; break; }
}
if (!conto) {
  console.log('Non trovo il servizio "' + NOME + '" in nessun account Cloudflare raggiungibile con questo token.');
  process.exit(1);
}
const base = '/accounts/' + conto.id + '/workers/scripts/' + NOME;
console.log('Servizio trovato: ' + NOME);

// 1) il codice nuovo, tenendo i collegamenti che ci sono già (database, segreti)
const impostazioni = await cf('GET', base + '/settings');
// i segreti restano dove sono (keep_bindings); CONTATTO si riscrive giusto
const legami = (impostazioni.bindings || [])
  .filter(b => b.type !== 'secret_text' && b.type !== 'secret_key' && !(b.name === 'CONTATTO'))
  .concat([{ type: 'plain_text', name: 'CONTATTO', text: CONTATTO }]);
console.log('Collegamenti tenuti: ' + legami.length + '.');   // 1.8.2: nel registro pubblico solo il numero
const metadata = {
  main_module: 'kenosis-worker.js',
  compatibility_date: impostazioni.compatibility_date || '2024-11-01',
  compatibility_flags: impostazioni.compatibility_flags || [],
  bindings: legami,
  keep_bindings: ['secret_text', 'secret_key']
};
const codice = await readFile(new URL('./kenosis-worker.js', import.meta.url), 'utf8');
const form = new FormData();
form.append('metadata', new Blob([JSON.stringify(metadata)], { type: 'application/json' }));
form.append('kenosis-worker.js', new Blob([codice], { type: 'application/javascript+module' }), 'kenosis-worker.js');
await cf('PUT', base, form, 'multipart');
console.log('Codice pubblicato.');

// 2) l'orologio: ogni minuto il servizio controlla se c'è un avviso da mandare
await cf('PUT', base + '/schedules', [{ cron: OROLOGIO }]);
const orologi = await cf('GET', base + '/schedules');
console.log('Orologio: ' + ((orologi.schedules || orologi || []).length ? 'impostato.' : 'NON impostato!'));

const db = legami.find(b => b.type === 'd1');
const dbId = db ? (db.id || db.database_id) : null;
const query = async sql => { const q = await cf('POST', '/accounts/' + conto.id + '/d1/database/' + dbId + '/query', { sql }); return (q[0] && q[0].results) || []; };

// 3) la chiave privata degli avvisi: dal database a un segreto del Worker (stessa chiave, i telefoni non se ne accorgono)
if (dbId) {
  try {
    const giaSegreto = (impostazioni.bindings || []).some(b => b.name === 'VAPID' && (b.type === 'secret_text' || b.type === 'secret_key'));
    const riga = (await query("SELECT v FROM config WHERE k = 'vapid'"))[0];
    if (riga && riga.v) {
      if (!giaSegreto) {
        await cf('PUT', base + '/secrets', { name: 'VAPID', text: riga.v, type: 'secret_text' });
        console.log('Chiave degli avvisi spostata in un segreto del Worker.');
      }
      await query("DELETE FROM config WHERE k = 'vapid'");
      console.log('Chiave degli avvisi tolta dal database.');
    } else console.log('Chiave degli avvisi: ' + (giaSegreto ? 'già nel segreto.' : 'non ancora creata.'));
  } catch (e) {
    console.log('Chiave degli avvisi non spostata (si riprova al prossimo giro): ' + pulisci(e.message));
  }
}

// 3b) 1.8: la chiave di Claude per Effie. Sta solo nei segreti: nel repository di GitHub (CLAUDE_API_KEY)
// e, da qui, nel Worker (CLAUDE_KEY). Non si stampa mai.
const CHIAVE_CLAUDE = (process.env.CLAUDE_API_KEY || '').trim();
const giaClaude = (impostazioni.bindings || []).some(b => b.name === 'CLAUDE_KEY');
if (CHIAVE_CLAUDE) {
  try {
    await cf('PUT', base + '/secrets', { name: 'CLAUDE_KEY', text: CHIAVE_CLAUDE, type: 'secret_text' });
    console.log('Chiave di Effie messa nel servizio.');
  } catch (e) { console.log('Chiave di Effie non messa (si riprova al prossimo giro): ' + pulisci(e.message)); }
} else console.log('Chiave di Effie: ' + (giaClaude ? 'già nel servizio.' : 'non c\'è ancora (Effie resta spenta). Vedi servizio/LEGGIMI-effie.txt.'));

// 4) un controllo: quanti telefoni sono pronti a ricevere gli avvisi (solo numeri)
if (db) {
  try {
    const r = (await query("SELECT (SELECT COUNT(*) FROM dispositivo) AS telefoni, (SELECT COUNT(*) FROM dispositivo WHERE sub IS NOT NULL) AS conAvvisi, (SELECT v FROM config WHERE k = 'ultimoCron') AS ultimoOrologio"))[0] || {};
    // 1.8.2: il registro delle Actions è pubblico: niente numeri di telefoni né orari, solo se va tutto bene
    console.log('Controllo del database: ' + (r.telefoni > 0 ? 'ok.' : 'nessun telefono collegato.') + (r.ultimoOrologio ? '' : ' L\'orologio non è ancora passato.'));
  } catch (e) {
    console.log('Controllo del database non riuscito (al token manca il permesso D1?): ' + pulisci(e.message));
  }
}
console.log('Fatto.');
