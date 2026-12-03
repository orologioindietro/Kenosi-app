import json
# Prova automatica di Kenosis (Playwright). Vedi tests/LEGGIMI.md.
import os, sys
CHROME = os.environ.get('CHROME') or None          # vuoto = il Chromium di Playwright
SCHERMATE = os.environ.get('SCHERMATE', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'schermate')) + '/'
os.makedirs(SCHERMATE, exist_ok=True)
from playwright.sync_api import sync_playwright
out = SCHERMATE
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 375, 'height': 667}, locale='it-IT', timezone_id='Europe/Rome')
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('PAGEERROR ' + str(e)))
    pg.on('console', lambda m: errs.append('CONSOLE ' + m.text) if m.type == 'error' else None)
    pg.goto('http://localhost:8770/nuova/index.html'); pg.wait_for_timeout(900)
    pg.click('button[data-action=acc-esempio]'); pg.wait_for_timeout(1500)

    # 1) Aggiungi → Un pagamento → Indietro torna a «Cosa vuoi aggiungere?»
    pg.click('a.pill.pieno:has-text("Aggiungi")'); pg.wait_for_timeout(300)
    print('1a', pg.inner_text('h1'), '| indietro:', pg.inner_text('.indietro'))
    pg.click('a.riq:has-text("Un pagamento")'); pg.wait_for_timeout(300)
    print('1b', pg.inner_text('h1'), '| indietro:', pg.inner_text('.indietro'))
    pg.click('.indietro'); pg.wait_for_timeout(400)
    print('1c', pg.inner_text('h1'))
    pg.click('.indietro'); pg.wait_for_timeout(400)
    print('1d', pg.inner_text('h1'), location := pg.evaluate('location.hash'))

    # 2) un pagamento nuovo, con «Avvisami: Altro… 4 giorni prima»
    pg.evaluate("location.hash = '#/avviso-pagamento'"); pg.wait_for_timeout(400)
    pg.fill('#f-importo', '57,30')
    pg.click('.rapide button:has-text("Tra una settimana")')
    print('2a data letta:', pg.inner_text('#dl-scadenza'))
    # 1.5: una bolletta (Gas) non si ripete più a data fissa: per la prova della ripetizione serve un'assicurazione
    pg.click('label:has(input[name=pag][value="Assicurazione"])')
    pg.click('summary:has-text("Altre opzioni")'); pg.wait_for_timeout(200)
    # 1.5: le scelte meno usate stanno dietro «Altro…»: lo si tocca come farebbe una persona
    pg.locator('.field:has(input[name=avviso]) .chip-altro').click(); pg.wait_for_timeout(200)
    assert pg.is_visible('label:has(input[name=avviso][value=altro])'), '«Altro…» deve mostrare le altre scelte'
    pg.check('input[name=avviso][value=altro]', force=True)
    pg.fill('input[name=avviso_n]', '4')
    pg.locator('.field:has(input[name=ric]) .chip-altro').click(); pg.wait_for_timeout(200)
    pg.check('input[name=ric][value=altro]', force=True)
    pg.fill('input[name=ric_n]', '2'); pg.select_option('select[name=ric_u]', 'anni')
    pg.screenshot(path=out + 'f2-pagamento-compilato.png', full_page=True)
    pg.click('form [type=submit]'); pg.wait_for_timeout(700)
    v = pg.evaluate("() => { const v = S.voci.filter(x => x.pag === 'Assicurazione').sort((a,b) => (b.creato||'').localeCompare(a.creato||''))[0]; return v && { nome: v.nome, importo: v.importo, prossima: v.prossima, avviso: v.avviso, ric: v.ric } }")
    print('2b salvato:', json.dumps(v), '| pagina:', pg.inner_text('h1'))

    # 3) Pagato con un tocco, poi Annulla
    pg.evaluate("location.hash = '#/scadenze'"); pg.wait_for_timeout(400)
    riga = pg.locator('.cosa:has(button[data-action=paga-veloce])').first
    titolo = riga.locator('.row-title').inner_text()
    vid = riga.locator('button[data-action=paga-veloce]').get_attribute('data-id')
    prima = pg.evaluate("id => { const v = voce(id); return [v.prossima, v.attiva] }", vid)
    riga.locator('button[data-action=paga-veloce]').click(); pg.wait_for_timeout(500)
    if pg.locator('.finestra').count():
        print('3x conferma:', pg.inner_text('.finestra')[:160].replace('\n', ' '))
        pg.click('.finestra .btn-primary, .finestra .btn-ok'); pg.wait_for_timeout(500)
    dopo = pg.evaluate("id => { const v = voce(id); return [v.prossima, v.attiva] }", vid)
    print('3a', titolo, prima, '->', dopo, '| avviso:', pg.inner_text('#toast')[:80].replace('\n', ' '))
    pg.screenshot(path=out + 'f3-pagato-annulla.png')
    pg.click('#toast button'); pg.wait_for_timeout(500)
    print('3b dopo Annulla:', pg.evaluate("id => { const v = voce(id); return [v.prossima, v.attiva] }", vid),
          'eventi pagati per la voce:', pg.evaluate("id => S.eventi.filter(e => e.voceId === id && e.tipo === 'pagato' && e.data === oggi()).length", vid))

    # 4) Oggi: «Fatto» con un tocco
    pg.evaluate("location.hash = '#/oggi?t=dopo'"); pg.wait_for_timeout(400)
    if pg.locator('button.cosa-az.ok').count():
        pg.locator('button.cosa-az.ok').first.click(); pg.wait_for_timeout(500)
        print('4 avviso:', pg.inner_text('#toast')[:80].replace('\n', ' '))

    # 5) Scadenze → «Togli più scadenze dall'elenco» (in fondo, dalla 1.5) → Elimina, poi Annulla
    pg.evaluate("location.hash = '#/scadenze'"); pg.wait_for_timeout(400)
    pg.click('a.btn:has-text("Togli più scadenze")'); pg.wait_for_timeout(400)
    n = pg.locator('button[data-action=elimina-voce-lista]').count()
    pg.locator('button[data-action=elimina-voce-lista]').first.click(); pg.wait_for_timeout(500)
    if pg.locator('.finestra').count():
        print('5x conferma:', pg.inner_text('.finestra')[:120].replace('\n', ' '))
        pg.click('.finestra .btn-danger-pieno, .finestra .btn-primary'); pg.wait_for_timeout(500)
    print('5a elimina:', n, '->', pg.locator('button[data-action=elimina-voce-lista]').count(), '|', pg.inner_text('#toast')[:60].replace('\n', ' '))
    pg.screenshot(path=out + 'f5-elimina.png')
    pg.click('#toast button'); pg.wait_for_timeout(500)
    print('5b dopo Annulla:', pg.locator('button[data-action=elimina-voce-lista]').count())
    pg.click('a.pill.pieno:has-text("Fine")'); pg.wait_for_timeout(300)

    # 6) Casa → Aggiungi → indietro torna a Casa
    pg.evaluate("location.hash = '#/casa'"); pg.wait_for_timeout(300)
    pg.click('a.pill.pieno:has-text("Aggiungi")'); pg.wait_for_timeout(300)
    print('6a', pg.inner_text('h1'), '| indietro:', pg.inner_text('.indietro'))
    pg.click('.indietro'); pg.wait_for_timeout(300)
    print('6b', pg.inner_text('h1'))

    # 7) Spesa: «Spesa fatta» sempre visibile
    pg.evaluate("location.hash = '#/servizio/srvspesa'"); pg.wait_for_timeout(300)
    print('7 spesa fatta visibile:', pg.locator('a:has-text("Spesa fatta")').count())

    # 8) schermo piccolo: niente che esce a destra, in tutte le sezioni
    for h in ['#/oggi', '#/oggi?t=arrivo', '#/scadenze', '#/scadenze?vista=fatte', '#/mail', '#/aggiungi', '#/casa', '#/fatto', '#/ospiti', '#/avvisi', '#/impostazioni', '#/avviso-pagamento', '#/nuova-voce']:
        pg.evaluate("h => location.hash = h", h); pg.wait_for_timeout(300)
        largo = pg.evaluate("""() => { const w = document.documentElement.clientWidth; return [...document.querySelectorAll('#app *')].filter(e => { const r = e.getBoundingClientRect(); return r.width && r.right > w + 1; }).slice(0, 3).map(e => e.tagName + '.' + e.className) }""")
        if largo: print('8 ESCE', h, largo)
    pg.evaluate("location.hash = '#/oggi'"); pg.wait_for_timeout(300)
    pg.screenshot(path=out + 'f8-oggi-se.png')
    print('ERRORI', errs)
    b.close()
    if errs: sys.exit(1)
