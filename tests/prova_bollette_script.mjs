// 1.7.1 — Prova dello script sulle bollette in PDF (dati inventati).
// Caso vero da cui nasce: «Documento contabile per la fornitura di gas…» con il PDF che dice
// «TOTALE DA PAGARE ENTRO IL gg/mm/aaaa : importo €» e, più sotto, «Data di scadenza delle condizioni economiche».
import fs from 'fs';
const src = fs.readFileSync(process.argv[2], 'utf8');
const finti = 'const Utilities={}, GmailApp={}, PropertiesService={}, LockService={}, UrlFetchApp={}, Session={}, ScriptApp={}, DriveApp={}, DocumentApp={}, Drive={};';
const f = new Function(finti + src + '; return { leggiAvviso_, leggiData_, leggiMessaggio_, nomeMittente_, PAROLE_PAGAMENTO_ };')();
const ok = (c, m) => { if (!c) { console.error('FALLITA: ' + m); process.exit(1); } console.log('ok ' + m); };

const oggetto = 'Documento contabile per la fornitura di gas emessa da Energia Esempio s.r.l. DIC 2026';
const corpo = 'Gentile cliente,\ncon la presente Le anticipiamo una copia di cortesia del documento.\nCordiali saluti';
const pdf = 'Energia Esempio srl\nFornitura di gas naturale\nDocumento N° 999X del 07/12/2026\n' +
  'TOTALE DA PAGARE ENTRO IL 29/12/2026 : 123,45 € Per maggiori dettagli si veda la pagina seguente\n' +
  'Data di scadenza delle condizioni economiche: 30/11/2027\n' +
  'Quota per consumi 100,00 Smc 1,000000 €/Smc 100,00 €\nAccise e IVA 23,45 €\nTotale bolletta 123,45 €';
const base = { oggetto, mittente: 'fatture <fatture@energiaesempio.it>', ricevuto: '2026-12-11T17:50:00.000Z' };

ok(f.PAROLE_PAGAMENTO_.test(oggetto + ' ' + corpo), 'la mail «documento contabile per la fornitura di gas» passa il primo controllo');
ok(!f.PAROLE_PAGAMENTO_.test('Auguri di buone feste ' + 'Vi aspettiamo alla cena di Natale'), 'una mail qualsiasi non passa');
ok(f.leggiData_('Data di scadenza delle condizioni economiche: 30/11/2027\nScadenza: 10/01/2027', ['data di scadenza', 'scadenza']) === '2027-01-10', 'la scadenza «delle condizioni economiche» viene saltata');
ok(f.leggiData_('Data di scadenza: 15/01/2027', ['data di scadenza']) === '2027-01-15', 'una scadenza normale si legge come prima');
ok(f.nomeMittente_('fatture <fatture@energiaesempio.it>') === 'Energiaesempio', 'il fornitore non si chiama «fatture»: ' + f.nomeMittente_('fatture <fatture@energiaesempio.it>'));

// La mail intera, con un PDF finto: leggiMessaggio_ usa testoPdf_, qui sostituito da una funzione che restituisce il testo.
const allegato = { getName: () => 'F999-X.pdf', getSize: () => 300000 };
const msg = { getSubject: () => oggetto, getFrom: () => base.mittente, getDate: () => new Date(base.ricevuto), getPlainBody: () => corpo,
  getAttachments: () => [allegato], getId: () => 'esempio123' };
const src2 = src.replace(/function testoPdf_\(/, 'function testoPdf_vero_(') + '\nfunction testoPdf_() { return ' + JSON.stringify(pdf) + '; }';
const g = new Function(finti + src2 + '; return { leggiMessaggio_ };')();
const r = g.leggiMessaggio_(msg);
ok(r.length === 1, 'la mail produce un avviso (prima: nessuno)');
const d = r[0].dati;
ok(d.importo === 123.45, 'importo dal PDF: ' + d.importo);
ok(d.scadenza === '2026-12-29', 'scadenza = da pagare entro, non le condizioni economiche: ' + d.scadenza);
ok(d.fornitore === 'Energiaesempio', 'fornitore: ' + d.fornitore);
ok(r[0].impronta === 'm|esempio123', 'impronta della mail');
