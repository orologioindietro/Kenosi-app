import json, urllib.request, urllib.parse
# Prova automatica di Kenosis (Playwright). Vedi tests/LEGGIMI.md.
import os, sys
CHROME = os.environ.get('CHROME') or None          # vuoto = il Chromium di Playwright
SCHERMATE = os.environ.get('SCHERMATE', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'schermate')) + '/'
os.makedirs(SCHERMATE, exist_ok=True)
from playwright.sync_api import sync_playwright
from scelta import di_tutto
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
    A.click('button[data-action=acc-crea]'); A.wait_for_timeout(900); di_tutto(A)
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
    Bp.click('button[data-action=acc-crea]'); Bp.wait_for_timeout(1500); di_tutto(Bp)
    Bp.evaluate("sincronizza()"); Bp.wait_for_timeout(1500)
    print('B vede:', Bp.evaluate("!!voce('vocprova1')"), Bp.evaluate("messaggiChat().map(m => m.da + ': ' + m.testo)"))

    # --- 1.7.2: il retro aggiunto a un documento già salvato arriva all'altro telefono (documento nuovo, il vecchio sparisce)
    FOTO = """async ([colore, w, h]) => { const c = document.createElement('canvas'); c.width = w; c.height = h; const x = c.getContext('2d'); x.fillStyle = colore; x.fillRect(0, 0, w, h);
      return new File([await new Promise(r => c.toBlob(r, 'image/jpeg', 0.9))], 'image.jpg', { type: 'image/jpeg' }); }"""
    A.evaluate("""async F => { const f = await (eval(F))(['#d00000', 600, 400]);
      await salva('documenti', { id: 'docprova172', nome: 'Carta prova 172', tipo: 'Altro', ospiteId: null, voceId: null, data: oggi(), creato: adesso(), daSmistare: false, mime: 'image/jpeg', dim: f.size, blob: f });
      await sincronizza(); }""", FOTO)
    A.wait_for_timeout(1500)
    Bp.evaluate("sincronizza()"); Bp.wait_for_timeout(1500)
    assert Bp.evaluate("!!documento('docprova172') && documento('docprova172').haFile"), 'B non vede il documento'
    A.evaluate("""async F => { const f = await (eval(F))(['#0000d0', 600, 400]); await aggiungiPagina('docprova172', f); await sincronizza(); }""", FOTO)
    A.wait_for_timeout(2000)
    nid = A.evaluate("S.documenti.find(d => d.nome === 'Carta prova 172').id")
    assert nid != 'docprova172' and A.evaluate(f"documento('{nid}').fileSu === true"), 'il file nuovo non è partito'
    Bp.evaluate("sincronizza()"); Bp.wait_for_timeout(2000)
    assert Bp.evaluate("!documento('docprova172')"), 'B tiene ancora il documento vecchio'
    assert Bp.evaluate(f"!!documento('{nid}') && documento('{nid}').pagine === 2"), 'B non ha il documento nuovo'
    Bp.evaluate(f"scaricaFile('{nid}')"); Bp.wait_for_timeout(2000)
    dim = Bp.evaluate(f"async () => {{ const b = await createImageBitmap(documento('{nid}').blob); return [b.width, b.height]; }}")
    print('1.7.2 documento con il retro sul telefono di Michele:', nid, dim)
    assert dim == [600, 824], dim

    # --- avvisi: Michele paga e scrive (a tutti e solo a Rita); il telefono di Rita compone l'avviso come farebbe il service worker
    A.evaluate("() => { SY.promessa = new Promise(() => {}); }")    # Rita non si aggiorna da sola: deve essere il service worker a scoprire le novità
    Bp.evaluate("""async () => {
      await salva('eventi', { id: uid(), tipo: 'pagato', voceId: 'vocprova1', chi: 'Michele', importo: 50, data: oggi(), ora: oraAdesso(), creato: adesso() });
      await salva('messaggi', { id: uid(), tipo: 'msg', da: 'Michele', testo: 'Pagata la luce', quando: new Date().toISOString(), creato: adesso() });
      await salva('messaggi', { id: uid(), tipo: 'msg', da: 'Michele', a: ['Rita'], testo: 'Solo per te: domani cambio turno', quando: new Date(Date.now() + 1000).toISOString(), creato: adesso() });
      await sincronizza(); }""")
    Bp.wait_for_timeout(800)
    sw = A.context.new_page()
    sw.goto('http://localhost:8770/tests/vuota.html')
    sw.evaluate("() => { window.avvisi = []; window.registration = { showNotification: (t, o) => { avvisi.push([t, o.body, o.data && o.data.url]); return Promise.resolve(); } }; }")
    sw.add_script_tag(url='/nuova/sw.js')
    sw.evaluate("() => { suCampanello({ k: 'novita' }); }"); sw.wait_for_timeout(1500)
    avvisi = sw.evaluate("avvisi")
    for a in avvisi: print('avviso:', a)
    assert any(a[0] == '✅ Pagato: Bolletta luce di prova' and '50,00 €' in a[1] and 'Michele' in a[1] for a in avvisi), avvisi
    # 1.5: un avviso per ogni messaggio (prima: «2 messaggi da Michele» in uno, con la stessa etichetta)
    assert any(a[0] == '💬 Michele, a tutti' and a[1] == 'Pagata la luce' for a in avvisi), avvisi
    assert any(a[0] == '💬 Michele, solo a te' and 'Solo per te' in a[1] and a[2].endswith('?con=Michele') for a in avvisi), avvisi
    # una seconda volta non ripete le stesse cose: rimostra l'ultimo avviso delle novità (stessa etichetta, nessun doppione)
    sw.evaluate("avvisi.length = 0; suCampanello({ k: 'novita' })"); sw.wait_for_timeout(1200)
    print('seconda volta:', sw.evaluate("avvisi"))
    assert sw.evaluate("avvisi.length === 1 && avvisi[0][0] === '✅ Pagato: Bolletta luce di prova'")
    sw.evaluate("avvisi.length = 0; suCampanello({ k: 'promemoria', m: ['2030-01-01T13:00|t'] })"); sw.wait_for_timeout(800)
    print('promemoria dal servizio:', sw.evaluate("avvisi"))
    assert sw.evaluate("avvisi[0][0] === '💊 Medicine delle 13:00'")
    sw.close()
    A.evaluate("() => { SY.promessa = null; sincronizza(); }"); A.wait_for_timeout(1500)
    # la chat: il messaggio privato sta nella conversazione con Michele, non in «Tutti»
    A.evaluate("location.hash = '#/messaggi'"); A.wait_for_timeout(1000)
    tutti = A.locator('.msg .fum').all_inner_texts()
    A.evaluate("location.hash = '#/messaggi?con=Michele'"); A.wait_for_timeout(500)
    privati = A.locator('.msg .fum').all_inner_texts()
    print('chat tutti:', tutti, '| con Michele:', privati, '| placeholder:', A.get_attribute('textarea[name=testo]', 'placeholder'))
    assert 'Solo per te: domani cambio turno' not in tutti and privati == ['Solo per te: domani cambio turno']
    A.wait_for_timeout(900)
    print('non letti dopo aver aperto le due chat:', A.evaluate("nonLetti().length"))
    assert A.evaluate("nonLetti().length") == 0
    A.screenshot(path=out + 'c1-chat-privata.png', full_page=True)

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
