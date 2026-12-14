// Prova delle funzioni dello script sulle ricette (dati inventati)
import fs from 'fs';
const src = fs.readFileSync(process.argv[2], 'utf8');
const pezzo = src.slice(src.indexOf('const RICETTA_NRE_'), src.indexOf('// Testo di un PDF'));
const f = new Function(pezzo + '; return { eRicetta_, leggiRicetta_ };')();
const ok = (c, m) => { if (!c) { console.error('FALLITA: ' + m); process.exit(1); } console.log('ok ' + m); };
const base = { oggetto: 'Notifica avvenuto invio Promemoria (invio del: 09-12-2026 10:30:04)', mittente: '"Dott.ssa Maria ESEMPIO." <ricette@esempio.it>', ricevuto: '2026-12-09T09:30:04.000Z' };
const corpo = 'Gentile assistito,\r\nla sua ricetta elettronica: n. 160A12345678901 del 09/12/2026 relativa al CF: ABCD* Per il ritiro del farmaco può recarsi in farmacia';
ok(f.eRicetta_(base.oggetto, corpo), 'riconosce la mail dall\'oggetto');
ok(f.eRicetta_('Fwd: qualcosa', corpo), 'riconosce la mail inoltrata dal testo');
ok(!f.eRicetta_('Fattura n. 12', 'In allegato la fattura elettronica'), 'una fattura non è una ricetta');
const r = f.leggiRicetta_(corpo, base);
ok(r.length === 1 && r[0].impronta === 'r|160A12345678901', 'impronta = numero della ricetta (una sola volta anche se arriva due volte)');
const d = r[0].dati;
ok(d.tipo === 'ricetta' && d.nre === '160A12345678901' && d.data === '2026-12-09' && d.cf === 'ABCD', 'numero, data e lettere del CF: ' + JSON.stringify([d.nre, d.data, d.cf]));
ok(d.medico === 'Dott.ssa Maria ESEMPIO', 'medico dal mittente: ' + d.medico);
const fw = f.leggiRicetta_('---------- Forwarded message ---------\nDa: Dott.ssa Maria ESEMPIO. <ricette@esempio.it>\nla sua ricetta elettronica: n. 160A12345678901 del 9/12/2026 relativa al CF: ABCD*', { oggetto: 'Fwd: Notifica', mittente: 'Rita <rita@esempio.it>', ricevuto: '2026-12-10T08:00:00.000Z' });
ok(fw[0].impronta === 'r|160A12345678901' && fw[0].dati.medico.startsWith('Dott.ssa Maria ESEMPIO') && fw[0].dati.data === '2026-12-09', 'inoltrata da Rita: stessa ricetta, medico dal testo');
ok(f.leggiRicetta_('Nessun numero qui', base).length === 0, 'senza numero non manda niente');
