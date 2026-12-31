import json, base64
# Prova automatica di Kenosis (Playwright). Vedi tests/LEGGIMI.md.
import os, sys
CHROME = os.environ.get('CHROME') or None          # vuoto = il Chromium di Playwright
SCHERMATE = os.environ.get('SCHERMATE', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'schermate')) + '/'
os.makedirs(SCHERMATE, exist_ok=True)
from playwright.sync_api import sync_playwright
from scelta import di_tutto
out = SCHERMATE
B = 'http://localhost:8770/nuova/'
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, locale='it-IT', timezone_id='Europe/Rome',
                        user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1')
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('PAGEERROR ' + str(e)))
    pg.on('console', lambda m: errs.append('CONSOLE ' + m.text) if m.type == 'error' else None)
    # un «Face ID» finto, come quello del telefono
    cdp = ctx.new_cdp_session(pg)
    cdp.send('WebAuthn.enable')
    auth = cdp.send('WebAuthn.addVirtualAuthenticator', {'options': {'protocol': 'ctap2', 'transport': 'internal', 'hasResidentKey': True, 'hasUserVerification': True, 'isUserVerified': True, 'automaticPresenceSimulation': True}})
    # lo script del Drive, finto
    drive = {'chiave': None, 'file': {}}
    def finto_drive(route):
        q = json.loads(route.request.post_data or '{}')
        if q.get('az') == 'collega' and not drive['chiave']: drive['chiave'] = q['k']
        if q.get('k') != drive['chiave']: return route.fulfill(status=200, content_type='application/json', body=json.dumps({'errore': 'chiave'}))
        if q['az'] in ('collega', 'stato'): r = {'ok': True, 'cartella': 'https://drive.google.com/drive/folders/xyz', 'usato': 12_300_000_000, 'limite': 100e12}
        elif q['az'] == 'carica':
            fid = 'f' + str(len(drive['file']) + 1); drive['file'][fid] = q; r = {'ok': True, 'id': fid, 'url': 'https://drive.google.com/file/d/' + fid}
        elif q['az'] == 'leggi': f = drive['file'][q['id']]; r = {'ok': True, 'nome': f['nome'], 'mime': f['mime'], 'dati': f['dati']}
        else: r = {'errore': 'azione'}
        route.fulfill(status=200, content_type='application/json', body=json.dumps(r))
    ctx.route('https://script.google.com/**', finto_drive)

    pg.goto(B); pg.wait_for_timeout(900)
    # 1) accesso: Rita, telefono non collegato → «lo faccio dopo» → Face ID
    pg.click('button.persona:has-text("Rita")'); pg.wait_for_timeout(300)
    print('1a', pg.inner_text('h1'), '|', pg.locator('label[for=f-codice]').inner_text())
    pg.screenshot(path=out + 'a1-collega.png')
    pg.click('button:has-text("lo faccio dopo")'); pg.wait_for_timeout(600)
    print('1b', pg.inner_text('h1'), '|', pg.locator('button[data-action=acc-crea]').inner_text())
    pg.screenshot(path=out + 'a2-proteggi.png')
    pg.click('button[data-action=acc-crea]'); pg.wait_for_timeout(1200); di_tutto(pg)
    print('1c dopo Face ID:', pg.evaluate('location.hash'), pg.evaluate('utente()'), json.dumps(pg.evaluate('Object.keys(accesso().chiavi || {})')))
    # 2) riapro: chiede Face ID
    pg.reload(); pg.wait_for_timeout(1200)
    print('2a riaperta:', pg.inner_text('h1'), '|', pg.locator('button[data-action=acc-sblocca]').inner_text())
    pg.screenshot(path=out + 'a3-sblocca.png')
    pg.click('button[data-action=acc-sblocca]'); pg.wait_for_timeout(1000)
    print('2b dentro:', pg.evaluate('location.hash'), pg.locator('h1').first.inner_text())
    # 3) Face ID che non riconosce
    cdp.send('WebAuthn.setUserVerified', {'authenticatorId': auth['authenticatorId'], 'isUserVerified': False})
    pg.reload(); pg.wait_for_timeout(1000)
    pg.click('button[data-action=acc-sblocca]'); pg.wait_for_timeout(1500)
    print('3 non riconosciuto:', pg.locator('.err').inner_text() if pg.locator('.err').count() else 'NESSUN ERRORE', '|', pg.evaluate('location.hash'))
    cdp.send('WebAuthn.setUserVerified', {'authenticatorId': auth['authenticatorId'], 'isUserVerified': True})
    pg.click('button[data-action=acc-sblocca]'); pg.wait_for_timeout(1000)
    # 4) un account nuovo
    pg.click('button[data-action=acc-cambia]') if pg.locator('button[data-action=acc-cambia]').count() else None
    pg.evaluate("location.hash = '#/impostazioni'"); pg.wait_for_timeout(400)
    pg.click('button[data-action=esci]'); pg.wait_for_timeout(300)
    pg.click('.finestra .btn-primary'); pg.wait_for_timeout(500)
    print('4a dopo Esci:', pg.inner_text('h1'), [x.strip() for x in pg.locator('button.persona').all_inner_texts()])
    pg.click('button[data-p=nuovo]'); pg.wait_for_timeout(300)
    pg.fill('#f-nome', 'giovanna'); pg.click('form [type=submit]'); pg.wait_for_timeout(500)
    print('4b nuovo account:', pg.inner_text('h1'), json.dumps(pg.evaluate('UTENTI')))
    pg.click('button[data-p=proteggi]') if pg.locator('button[data-p=proteggi]').count() else None
    pg.wait_for_timeout(500)
    pg.click('button[data-action=acc-senza]'); pg.wait_for_timeout(600); di_tutto(pg)
    print('4c dentro come:', pg.evaluate('utente()'))
    # torno Rita: chiede il suo Face ID
    pg.evaluate("location.hash = '#/impostazioni'"); pg.wait_for_timeout(300)
    pg.click('button[data-action=esci]'); pg.wait_for_timeout(200); pg.click('.finestra .btn-primary'); pg.wait_for_timeout(400)
    pg.click('button.persona:has-text("Rita")'); pg.wait_for_timeout(300)
    print('4d Rita chiede:', pg.locator('button[data-action=acc-sblocca]').count())
    pg.click('button[data-action=acc-sblocca]'); pg.wait_for_timeout(900)
    print('4e dentro come:', pg.evaluate('utente()'))

    # 5) chat
    pg.evaluate("location.hash = '#/messaggi'"); pg.wait_for_timeout(400)
    pg.fill('.scrivi textarea', 'Ciao a tutti! Prova dalla nuova chat.\nSeconda riga.')
    pg.click('.scrivi button'); pg.wait_for_timeout(500)
    print('5 messaggi:', pg.locator('.msg.mio .fum').count(), '| testo:', pg.locator('.msg.mio .fum').last.inner_text().replace('\n', ' / '))
    pg.evaluate("salva('messaggi', { id: uid(), tipo: 'msg', da: 'Michele', testo: 'Ricevuto, grazie!', quando: new Date().toISOString(), creato: adesso() })")
    pg.evaluate("location.hash = '#/oggi'"); pg.wait_for_timeout(400)
    print('5b in Oggi:', pg.locator('.cosa').first.inner_text().replace('\n', ' | ')[:90], '| badge:', pg.locator('nav.bottom .num').inner_text() if pg.locator('nav.bottom .num').count() else '-')
    pg.click('nav.bottom a:has-text("Messaggi")'); pg.wait_for_timeout(1200)
    print('5c badge dopo lettura:', pg.locator('nav.bottom .num').count(), '| letto da Rita fino:', pg.evaluate("lettoDa('Rita')")[:16])
    pg.screenshot(path=out + 'a4-chat.png')

    # 6) dimostrazione: lavanderia e PEC
    pg.evaluate("location.hash = '#/mail'"); pg.wait_for_timeout(400)
    pg.click('button[data-action=prova-arrivi]'); pg.wait_for_timeout(800)
    print('6a mail:', [x.replace('\n', ' | ')[:80] for x in pg.locator('main .cosa').all_inner_texts()][:4])
    pg.screenshot(path=out + 'a5-mail-prova.png', full_page=True)
    print('6b in coda per gli altri:', pg.evaluate("DB.all('coda').then(l => l.filter(q => (S.kv.provaIds||[]).includes(q.rid)).length)"))
    pg.evaluate("location.hash = '#/servizio/srvlavanderia'"); pg.wait_for_timeout(400)
    print('6c lavanderia:', 'Lavanderia — Cooperativa Sociale Libera' in pg.inner_text('main'))
    pg.evaluate("location.hash = '#/arrivo/fa' + 'e6'.repeat(15)"); pg.wait_for_timeout(400)
    print('6d PEC:', pg.inner_text('h1'), '|', pg.locator('.banner').first.inner_text()[:60])
    pg.screenshot(path=out + 'a6-pec.png', full_page=True)
    pg.click('button[data-action=arrivo-scarta]'); pg.wait_for_timeout(500)
    print('6e letta →', pg.evaluate('location.hash'))
    pg.evaluate("location.hash = '#/mail'"); pg.wait_for_timeout(300)
    pg.click('button[data-action=prova-togli]'); pg.wait_for_timeout(500)
    print('6f tolti:', pg.evaluate("(S.kv.provaIds||[]).filter(id => voce(id)).length"))

    # 7) Drive (script finto)
    pg.evaluate("location.hash = '#/drive'"); pg.wait_for_timeout(300)
    pg.fill('#f-url', 'https://script.google.com/macros/s/AKfycbxFINTO123/exec')
    pg.click('form[data-form=drive-collega] [type=submit]'); pg.wait_for_timeout(1500)
    print('7a drive:', pg.locator('.banner').first.inner_text()[:80])
    # un documento con una foto: va sul Drive
    pg.evaluate("""async () => { const blob = new Blob([new Uint8Array([137,80,78,71,1,2,3,4])], { type: 'image/png' });
      await salva('documenti', { id: 'docprova1', nome: 'Bolletta luce', tipo: 'Bolletta', data: oggi(), mime: 'image/png', blob, creato: adesso() });
      await caricaFileMancanti(); }""")
    print('7b caricato:', json.dumps(pg.evaluate("documento('docprova1').drive")), '| cartella:', [f['cartella'] + '/' + f['nome'] for f in drive['file'].values()])
    pg.evaluate("async () => { const d = documento('docprova1'); delete d.blob; await DB.put('documenti', d); }")
    pg.evaluate("location.hash = '#/doc/docprova1'"); pg.wait_for_timeout(1500)
    print('7c riletto dal Drive:', pg.evaluate("!!documento('docprova1').blob"), pg.locator('img.docimg').count())
    pg.evaluate("location.hash = '#/collegamenti'"); pg.wait_for_timeout(600)
    pg.screenshot(path=out + 'a7-collegamenti.png', full_page=True)
    print('ERRORI', errs)
    b.close()
    if errs: sys.exit(1)
