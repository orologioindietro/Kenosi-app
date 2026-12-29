#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Prova automatica di Kenosis 1.8.6: una bolletta che lo script della posta riconosce ma non riesce a leggere arriva
# lo stesso, con importo e scadenza da scrivere; le mail dei medici arrivano in Oggi; l'app dice se lo script è vecchio.
# Vedi tests/LEGGIMI.md. Le bollette sono inventate e le prepara lo script vero (prova_posta_script.mjs --arrivi).
import os, json, datetime, subprocess
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

CHROME = os.environ.get('CHROME') or None
URL = 'http://localhost:8770/nuova/index.html'
QUI = os.path.dirname(os.path.abspath(__file__))
ROMA = ZoneInfo('Europe/Rome')
ADESSO = datetime.datetime(2026, 12, 17, 16, 5, tzinfo=ROMA)
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1')
CARTELLA = os.path.join(QUI, 'schermate')
os.makedirs(CARTELLA, exist_ok=True)
MAIL = json.loads(subprocess.run(['node', os.path.join(QUI, 'prova_posta_script.mjs'), os.path.join(QUI, '..', 'servizio', 'Kenosis-fatture.gs'), '--arrivi'], capture_output=True, text=True, check=True).stdout)
superate = 0
def bene(t):
    global superate
    superate += 1
    print('ok', t, flush=True)

def apri(b, W=390, H=844, grande=False):
    ctx = b.new_context(viewport={'width': W, 'height': H}, locale='it-IT', timezone_id='Europe/Rome', user_agent=UA)
    pg = ctx.new_page()
    pg.clock.set_system_time(ADESSO)
    pg.add_init_script("Object.defineProperty(navigator, 'standalone', { get: () => true });")
    pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    pg.goto(URL); pg.wait_for_selector('#app main, #app header'); pg.wait_for_timeout(600)
    pg.click('button[data-action=acc-esempio]')
    pg.wait_for_function("() => location.hash.startsWith('#/oggi') && document.querySelector('h1')", timeout=20000)
    pg.wait_for_timeout(800)
    # gli arrivi di esempio si mettono da parte: qui contano solo quelli della prova
    pg.evaluate("async () => { for (const v of proposte()) { v.proposta = false; v.scartata = true; v.attiva = false; await salva('voci', v); } dopoModifica(); render(); }")
    if grande:
        pg.evaluate("async () => { await setKV('grande', true); render(); }"); pg.wait_for_timeout(300)
    return pg

def vai(pg, h, attesa=500):
    pg.evaluate("h => { if (location.hash === h) render(); else location.hash = h; }", h); pg.wait_for_timeout(attesa)

def arriva(pg, n, quale, giorni=0, **cambia):
    d = dict(MAIL[quale], ricevuto=(ADESSO - datetime.timedelta(days=giorni, hours=1)).astimezone(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z'), **cambia)
    i = 'fa' + ('%030x' % n)
    return i, pg.evaluate("async ([id, d]) => { const r = await applicaArrivo(d, id); dopoModifica(); render(); return r; }", [i, d])

def niente_fuori(pg, cosa):
    largo = pg.evaluate("""() => { const w = document.documentElement.clientWidth; const f = [...document.querySelectorAll('#app *')].filter(e => { const r = e.getBoundingClientRect();
      return r.width && r.right > w + 1 && !e.closest('.seg, .conv'); }); return document.documentElement.scrollWidth > innerWidth ? ['pagina'] : f.slice(0, 3).map(e => e.tagName + '.' + e.className); }""")
    assert not largo, cosa + ': esce dallo schermo ' + str(largo)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
    pg = apri(b)

    # 1. arriva in Oggi, e dice cosa manca
    i, r = arriva(pg, 1, 'pdf'); assert r is True
    vai(pg, '#/oggi'); t = pg.inner_text('main')
    assert 'È arrivata una bolletta: Energiaesempio' in t and 'importo e scadenza da scrivere' in t, t[:600]
    assert 'scade oggi' not in t[t.index('Energiaesempio'):][:80]
    bene('la bolletta che lo script non sa leggere è in Oggi: «importo e scadenza da scrivere»')

    vai(pg, '#/arrivo/' + i); t = pg.inner_text('main')
    assert pg.inner_text('h1') == 'È arrivata una bolletta' and 'non sono riuscito ad aprire' in t and 'quanto è e quando scade' in t and 'cs.effata@gmail.com' in t
    assert pg.input_value('#f-importo') == '' and pg.input_value('#f-scadenza') == '', 'la data di oggi non si propone come scadenza'
    pg.click('form[data-form=arrivo] [type=submit]'); pg.wait_for_timeout(400)
    assert 'Scrivi quando scade' in pg.inner_text('#err-scadenza') and pg.evaluate("id => voce(id).proposta", i) is True
    pg.fill('#f-importo', '123,45'); pg.fill('#f-scadenza', '2027-01-10'); pg.click('form[data-form=arrivo] [type=submit]'); pg.wait_for_timeout(700)
    assert pg.evaluate("id => { const v = voce(id); return [v.importo, v.prossima, v.attiva, v.proposta, 'senzaScadenza' in v.auto]; }", i) == [123.45, '2027-01-10', True, False, False]
    vai(pg, '#/scadenze'); assert '123,45' in pg.inner_text('main')
    bene('aprendola spiega cosa fare; senza scadenza non si salva; completata, è tra i pagamenti')

    # 2. manca solo una cosa / la mail rimanda al sito
    i2, r = arriva(pg, 2, 'dati', fornitore='Luce Prova', oggetto='Fattura luce'); vai(pg, '#/oggi'); t = pg.inner_text('main')
    assert '123,45 € · scadenza da scrivere' in t.replace('\u00a0', ' '), t[:600]
    vai(pg, '#/arrivo/' + i2); assert pg.input_value('#f-importo') == '123,45' and pg.input_value('#f-scadenza') == '' and 'guarda quando scade e scrivilo' in pg.inner_text('main')
    i3, r = arriva(pg, 3, 'link'); vai(pg, '#/arrivo/' + i3); assert 'non è allegata' in pg.inner_text('main')
    bene('se manca solo la scadenza chiede solo quella; se la bolletta è sul sito del fornitore lo dice')

    # 3. niente doppioni
    assert arriva(pg, 1, 'pdf')[1] is False
    assert arriva(pg, 4, 'pdf', giorni=12)[1] is False
    pg.evaluate("async () => { await salva('voci', { id: uid(), nome: 'Gas a mano', pag: 'Gas', categoria: 'Pagamenti', chiusura: 'pagato', prossima: '2027-01-08', importo: 80, note: 'Metano Prova, dicembre', attiva: true, avviso: 3, creato: adesso() }); }")
    i5, r = arriva(pg, 5, 'pdf', fornitore='Metanoprova'); vai(pg, '#/arrivo/' + i5); t = pg.inner_text('main')
    assert 'c\'è già Gas a mano' in t and 'Se è la stessa, premi «Non serve»' in t, t[:600]
    pg.click('[data-action=arrivo-scarta]'); pg.wait_for_timeout(500); assert pg.evaluate("id => voce(id).scartata", i5) is True
    bene('la stessa mail entra una volta sola, quelle vecchie no; se l\'avevi già scritta a mano te lo dice')

    fattura = dict(tipo='fattura', attendibile=True, fonte='xml', daLeggere=None, fornitore='Acqua Esempio S.r.l.', piva='IT00000000000', numero='7', importo=50, scadenza='2027-01-20')
    arriva(pg, 6, 'link', **fattura)
    assert pg.evaluate("id => voce(id).scartata", i3) is True, 'arrivata la fattura vera, la bolletta da leggere si toglie'
    assert arriva(pg, 7, 'link')[1] is False
    assert pg.evaluate("[somigliaFornitore({ fornitore: 'Energiaesempio' }, { fornitore: 'Energia Esempio S.r.l.' }), somigliaFornitore({ fornitore: 'Energiaesempio' }, { fornitore: 'Acqua Esempio' }), stessoFornitore({ fornitore: 'Energiaesempio' }, { fornitore: 'Energia Esempio S.r.l.' })]") == [True, False, False]
    bene('se arriva la fattura elettronica vera, quella da completare sparisce (e non torna)')

    # 4. un motivo sconosciuto non rompe niente, e una mail normale resta com'era
    i8, r = arriva(pg, 8, 'dati', daLeggere='constructor', fornitore='Strana Prova', scadenza='2027-01-15', importo=61.5); assert 'daLeggere' not in pg.evaluate("id => voce(id).auto", i8)
    vai(pg, '#/arrivo/' + i8); assert pg.input_value('#f-scadenza') == '2027-01-15' and 'L\'ho letto dall\'email' in pg.inner_text('main')
    bene('le bollette lette bene sono come prima')

    # 5. le mail dei medici
    m1, r = arriva(pg, 20, 'medico'); assert r is True
    vai(pg, '#/oggi'); t = pg.inner_text('main'); assert 'Mail da Dott.ssa Anna Prova' in t and 'Terapia' in t, t[:900]
    vai(pg, '#/arrivo/' + m1); t = pg.inner_text('main')
    assert pg.inner_text('h1') == 'È arrivata una mail' and 'da domani la compressa della sera si sospende' in t and 'terapia.pdf' in t and 'cs.effata@gmail.com' in t
    assert not pg.locator('form[data-form=arrivo]').count(), 'non è un pagamento'
    vai(pg, '#/scadenze'); assert 'Terapia' not in pg.inner_text('main'); vai(pg, '#/scadenze?vista=posta'); assert 'Mail da Dott.ssa Anna Prova' in pg.inner_text('main')
    vai(pg, '#/arrivo/' + m1); pg.click('[data-action=arrivo-scarta]'); pg.wait_for_timeout(500); assert 'Segnata come letta' in pg.inner_text('#toast')
    vai(pg, '#/oggi'); assert 'Mail da Dott' not in pg.inner_text('main')
    vai(pg, '#/arrivo/' + m1); assert 'Letta da Vincenzo' in pg.inner_text('main').replace('\n', ' ') or 'Letta da ' + pg.evaluate('utente()') in pg.inner_text('main')
    assert arriva(pg, 20, 'medico')[1] is False and arriva(pg, 21, 'medico', giorni=12)[1] is False
    bene('la mail della dottoressa è in Oggi e in Posta, si legge e si segna «Letta» (con chi l\'ha letta); non è un pagamento')

    for k in range(3): arriva(pg, 30 + k, 'medico', oggetto='Mail %d' % k)
    for k in range(3): arriva(pg, 40 + k, 'dati', fornitore='Ditta%d Prova' % k, importo=11 + k)
    vai(pg, '#/oggi'); t = pg.inner_text('main'); assert t.count('Mail da Dott.ssa Anna Prova') == 3 and 'cose arrivate per posta' in t, t[:1500]
    arriva(pg, 33, 'medico', oggetto='Mail 3'); vai(pg, '#/oggi'); t = pg.inner_text('main'); assert '4 mail dei medici da leggere' in t and 'Mail da Dott' not in t
    bene('le mail dei medici non si nascondono tra le altre cose arrivate; se sono tante, una riga sola')

    # il testo della mail non può diventare codice; i cognomi dei medici vanno nello script solo quando si copia
    m2, _ = arriva(pg, 50, 'medico', testo='<img src=x onerror=alert(1)> ciao', oggetto='<b>x</b>', allegati=['<i>a</i>']); vai(pg, '#/arrivo/' + m2)
    assert pg.locator('main img, main .testo-pec *').count() == 0 and '<img src=x' in pg.inner_text('main')
    c = pg.evaluate("""async () => { await salva('ospiti', { id: uid(), nome: 'Prova P.', attivo: true, medico: 'Dott.ssa Anna PROVA, 0833 000000', creato: adesso() });
      return [cognomiMedici(), (await testoScript('Kenosis-fatture.gs')).match(/^const MEDICI = .*$/m)[0], (await testoScript('Kenosis-drive.gs')).includes('anna')]; }""")
    assert ['anna', 'prova'] in c[0] and not any('verdi' in x or 'bianchi' in x for x in c[0]) and '["anna","prova"]' in c[1] and c[2] is False, c
    bene('«Copia lo script» ci mette dentro i medici scritti nell\'app; niente codice nascosto nelle mail')

    # 6. lo script: vecchio, senza PDF, a posto
    def script(info, ore=0.1):
        pg.evaluate("([info, ore]) => { ARR.tentato = true; ARR.attivo = true; ARR.contatto = { quando: new Date(Date.now() - ore * 36e5).toISOString(), info }; }", [info, ore])
        return pg.evaluate("[difettoScript(), statoCollegamenti().find(x => x.k === 'posta').ok]")
    vecchio = script('controllate 3 email, trovate 0 fatture, avvisi o ricette'); assert vecchio == ['vecchio', False], vecchio
    pdf = script('controllate 3 email, trovate 0 fatture, avvisi o ricette · script n. 3 · pdf no'); assert pdf == ['pdf', False], pdf
    bene_ = script('controllate 3 email, trovate 0 fatture, avvisi o ricette · script n. 3 · pdf sì'); assert bene_ == ['', True], bene_
    assert script('script n. 3 · pdf sì', 5)[1] is False
    # la scheda Posta: com'era senza collegamento, con l'avviso quando lo script è vecchio
    vai(pg, '#/scadenze?vista=posta'); assert 'Si attiva collegando il telefono' in pg.inner_text('main')
    script('controllate 3 email'); t = pg.evaluate("""() => { const sv = S.servizi[0], c = sv.conf, kv = S.kv; sv.conf = Object.assign({}, c, { arrivi: { k: 'AAAA' } });
      S.kv = Object.assign({}, kv, { sync: { url: 'http://localhost:1', dispositivo: 'provaprova' }, syncChiave: 'x', syncToken: 'x' });
      try { return vScadenze(new URLSearchParams('vista=posta')) + boxArrivi().replace(/<textarea[\\s\\S]*/, ''); } finally { sv.conf = c; S.kv = kv; } }""")
    assert t.count('è una versione vecchia') == 2 and 'Posta controllata' in t, t[:1500]
    vai(pg, '#/collegamenti?c=posta'); t = pg.inner_text('main'); assert 'non si aggiorna da solo' in t and 'Drive API' in t
    bene('Collegamenti: dice se lo script è vecchio o non apre i PDF, e come sistemarlo')
    assert not pg.errs, pg.errs

    # 7. schermi piccoli e testo grande
    for W, H, g in [(390, 844, False), (320, 568, False), (390, 844, True), (320, 568, True)]:
        q = apri(b, W, H, g); nome = f'186_{W}{"g" if g else ""}_'
        a, _ = arriva(q, 1, 'pdf'); m, _ = arriva(q, 2, 'medico')
        q.evaluate("async () => { await salva('voci', { id: uid(), nome: 'Gas a mano', pag: 'Gas', categoria: 'Pagamenti', chiusura: 'pagato', prossima: '2026-12-29', importo: 80, attiva: true, avviso: 3, creato: adesso() }); const v = proposte().find(x => x.auto.daLeggere); v.pag = 'Gas'; await salva('voci', v); }")
        for h, n in [('#/oggi', 'oggi'), ('#/arrivo/' + a, 'arrivo'), ('#/arrivo/' + m, 'mail'), ('#/scadenze?vista=posta', 'posta'), ('#/collegamenti?c=posta', 'collegamenti')]:
            vai(q, h); niente_fuori(q, n); q.screenshot(path=os.path.join(CARTELLA, nome + n + '.png'), full_page=True)
        assert not q.errs, q.errs
        q.context.close()
    bene('390×844 e 320×568, anche con «Testo più grande»: niente esce dallo schermo')
    b.close()
print(superate, 'prove superate')
