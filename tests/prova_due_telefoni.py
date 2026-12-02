import json, urllib.request, urllib.parse
# Prova automatica di Kenosis (Playwright). Vedi tests/LEGGIMI.md.
import os, sys
CHROME = os.environ.get('CHROME') or None          # vuoto = il Chromium di Playwright
SCHERMATE = os.environ.get('SCHERMATE', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'schermate')) + '/'
os.makedirs(SCHERMATE, exist_ok=True)
from playwright.sync_api import sync_playwright
B = 'http://localhost:8770/nuova/'
SRV = 'http://127.0.0.1:8787'
out = SCHERMATE
def sql(q):
    return json.loads(urllib.request.urlopen('http://127.0.0.1:8788/' + urllib.parse.quote(q)).read())

def telefono(b, nome):
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, locale='it-IT', timezone_id='Europe/Rome')
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(nome + ' PAGEERROR ' + str(e)))
    cdp = ctx.new_cdp_session(pg)
    cdp.send('WebAuthn.enable')
    cdp.send('WebAuthn.addVirtualAuthenticator', {'options': {'protocol': 'ctap2', 'transport': 'internal', 'hasResidentKey': True, 'hasUserVerification': True, 'isUserVerified': True, 'automaticPresenceSimulation': True}})
    pg.goto(B); pg.wait_for_timeout(900)
    pg.evaluate("u => setKV('syncUrl', u)", SRV)
    return pg, errs

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
    # telefono A (Rita): primo telefono, crea lo spazio
    A, ea = telefono(b, 'A')
    A.click('button.persona:has-text("Rita")'); A.wait_for_timeout(300)
    A.click('button:has-text("lo faccio dopo")'); A.wait_for_timeout(600)
    A.click('button[data-action=acc-crea]'); A.wait_for_timeout(900)
    codice = 'ulivo-mare-pane-sole-47'
    r = A.evaluate("([u, c]) => collegaDispositivo(u, c, true, c)", [SRV, codice])
    print('A crea lo spazio:', json.dumps(r))
    A.evaluate("sincronizza()"); A.wait_for_timeout(1500)
    A.evaluate("""async () => { await salva('voci', { id: 'vocprova1', nome: 'Bolletta luce di prova', categoria: 'Pagamenti', pag: 'Luce', prossima: oggi(), importo: 50, attiva: true, creato: adesso() });
      await salva('messaggi', { id: uid(), tipo: 'msg', da: 'Rita', testo: 'Ciao Michele, prova', quando: new Date().toISOString(), creato: adesso() }); await sincronizza(); }""")
    A.wait_for_timeout(1200)
    print('record sul servizio:', sql('SELECT COUNT(*) n FROM record')[0]['n'])

    # telefono B (Michele): entra con il codice
    Bp, eb = telefono(b, 'B')
    Bp.click('button.persona:has-text("Michele")'); Bp.wait_for_timeout(300)
    Bp.fill('#f-codice', codice); Bp.click('form[data-form=acc-collega] [type=submit]'); Bp.wait_for_timeout(4000)
    print('B dopo il codice:', Bp.inner_text('h1'))
    Bp.click('button[data-action=acc-crea]'); Bp.wait_for_timeout(1500)
    Bp.evaluate("sincronizza()"); Bp.wait_for_timeout(1500)
    print('B vede:', Bp.evaluate("!!voce('vocprova1')"), Bp.evaluate("messaggiChat().map(m => m.da + ': ' + m.testo)"))

    # A cambia il codice
    A.evaluate("location.hash = '#/cambia-codice'"); A.wait_for_timeout(400)
    A.screenshot(path=out + 'r1-cambia.png', full_page=True)
    # servizio vecchio: ci si ferma subito, senza far scrivere un codice sul foglio
    A.route('**/api/stato', lambda r: r.fulfill(status=200, content_type='application/json', body='{"pronto":true,"versione":2}'))
    A.click('button[data-action=cambia-codice]'); A.wait_for_timeout(1000)
    vecchio = A.locator('.banner').first.inner_text() if A.locator('.banner').count() else ''
    print('servizio vecchio:', vecchio[:70], '| finestre:', A.locator('.finestra').count())
    assert 'non è ancora aggiornato' in vecchio and A.locator('.finestra').count() == 0
    A.unroute('**/api/stato')
    A.evaluate("RUOTA.errore = ''")
    A.click('button[data-action=cambia-codice]'); A.wait_for_timeout(1500)   # Face ID virtuale
    print('dopo il tocco:', A.locator('#toast').inner_text()[:80] if A.locator('#toast').count() else '-', '| finestra:', A.locator('.finestra').count(), '| protezione:', A.evaluate("protezioneDi(utente())"), A.evaluate('collegato()'), A.evaluate('navigator.onLine'))
    A.fill('.finestra input, .finestra textarea', 'CAMBIA'); A.click('.finestra .btn-danger-pieno'); A.wait_for_timeout(500)
    nuovo = A.locator('.finestra .codice').inner_text()
    A.click('.finestra .btn-danger-pieno'); A.wait_for_timeout(6000)
    print('A:', A.inner_text('h1'), '| banner:', A.locator('.banner').first.inner_text()[:50], '| codice nuovo:', nuovo)
    A.screenshot(path=out + 'r2-fatto.png', full_page=True)
    print('servizio: dispositivi', sql('SELECT COUNT(*) n FROM dispositivo')[0]['n'], '| record', sql('SELECT COUNT(*) n FROM record')[0]['n'])
    A.evaluate("sincronizza()"); A.wait_for_timeout(1500)
    print('A sincronizza ancora:', A.evaluate('SY.stato'), A.evaluate("!!voce('vocprova1')"))

    # B: il codice vecchio non vale più
    Bp.evaluate("sincronizza()"); Bp.wait_for_timeout(2000)
    print('B stato:', Bp.evaluate('SY.stato'))
    Bp.evaluate("location.hash = '#/oggi'"); Bp.wait_for_timeout(500)
    print('B striscia:', Bp.locator('.striscia').first.inner_text()[:60])
    Bp.click('.striscia'); Bp.wait_for_timeout(500)
    Bp.fill('#f-codice', 'ulivo-mare-pane-sole-47'); Bp.click('form[data-form=codice-nuovo] [type=submit]'); Bp.wait_for_timeout(2500)
    print('B col codice vecchio:', Bp.locator('#err-codice').inner_text())
    Bp.fill('#f-codice', nuovo); Bp.click('form[data-form=codice-nuovo] [type=submit]'); Bp.wait_for_timeout(3000)
    Bp.evaluate("sincronizza()"); Bp.wait_for_timeout(2000)
    print('B col codice nuovo:', Bp.evaluate('SY.stato'), '| vede ancora:', Bp.evaluate("!!voce('vocprova1')"), '| dispositivi:', sql('SELECT COUNT(*) n FROM dispositivo')[0]['n'])
    # una modifica dopo il cambio, da B ad A
    Bp.evaluate("""async () => { await salva('messaggi', { id: uid(), tipo: 'msg', da: 'Michele', testo: 'Ricevuto col codice nuovo', quando: new Date().toISOString(), creato: adesso() }); await sincronizza(); }""")
    Bp.wait_for_timeout(1500)
    A.evaluate("sincronizza()"); A.wait_for_timeout(2000)
    print('A riceve:', A.evaluate("messaggiChat().map(m => m.da + ': ' + m.testo)"))
    print('ERRORI', ea + eb)
    b.close()
    if ea or eb: sys.exit(1)
