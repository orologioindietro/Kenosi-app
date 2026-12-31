# Prova automatica di Kenosis (Playwright). Vedi tests/LEGGIMI.md.
# 1.6 — Il campanello della chat parte con il messaggio, subito, e non si perde se l'iPhone si blocca.
# Prima della correzione: con il telefono bloccato 0,7 s dopo «Invia» il campanello partiva solo alla riapertura
# dell'app (o mai, se l'app veniva chiusa). Il blocco si simula con lo stato «frozen» di Chromium, come iOS.
# Vuole il servizio locale appena avviato.
import json, os, time, urllib.request, urllib.parse
from playwright.sync_api import sync_playwright
from scelta import di_tutto
CHROME = os.environ.get('CHROME') or None
B = 'http://localhost:8770/nuova/'; SRV = 'http://127.0.0.1:8787'
def sql(q): return json.loads(urllib.request.urlopen('http://127.0.0.1:8788/' + urllib.parse.quote(q)).read())

def telefono(b, nome):
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, locale='it-IT', timezone_id='Europe/Rome')
    pg = ctx.new_page(); cdp = ctx.new_cdp_session(pg)
    errs = []; pg.on('pageerror', lambda e: errs.append(nome + ' PAGEERROR ' + str(e)))
    cdp.send('WebAuthn.enable')
    cdp.send('WebAuthn.addVirtualAuthenticator', {'options': {'protocol': 'ctap2', 'transport': 'internal', 'hasResidentKey': True, 'hasUserVerification': True, 'isUserVerified': True, 'automaticPresenceSimulation': True}})
    pg.goto(B); pg.wait_for_timeout(900); pg.evaluate("u => setKV('syncUrl', u)", SRV)
    log = []
    def su_richiesta(r):
        if r.url.startswith(SRV):
            corpo = {}
            try: corpo = json.loads(r.post_data or '{}')
            except Exception: pass
            log.append((time.time(), r.url.replace(SRV, '').split('?')[0], corpo))
    pg.on('request', su_richiesta)
    return pg, cdp, log, errs

def scrivi(pg, testo):
    pg.evaluate("location.hash = '#/messaggi'"); pg.wait_for_timeout(600)
    pg.fill('textarea[name=testo]', testo)
    t0 = time.time(); pg.click('.scrivi button[type=submit]'); return t0

def campanelli(log):
    return [(t, c) for t, u, c in log if (u == '/api/invia' and c.get('campanello')) or u == '/api/campanello']

def tante_note(pg, n, testo):
    pg.evaluate("""async ([n, t]) => { for (let i = 0; i < n; i++) await salva('eventi', { id: uid(), tipo: 'nota', testo: t + i, data: oggi(), ora: oraAdesso(), creato: adesso() }); await sincronizza(); }""", [n, testo])

def da_lontano(pg):   # come un telefono che non si apre da giorni: tante novità da scaricare
    pg.evaluate("() => { const c = conn(); c.ultimo = 0; setKV('sync', c); setKV('cursore11', 0); }")

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
    A, cA, logA, ea = telefono(b, 'A')
    A.click('button.persona:has-text("Rita")'); A.wait_for_timeout(300)
    A.click('button:has-text("lo faccio dopo")'); A.wait_for_timeout(600)
    A.click('button[data-action=acc-crea]'); A.wait_for_timeout(900); di_tutto(A)
    codice = 'campanello-prova-mare-sole-3'
    A.evaluate("([u, c]) => collegaDispositivo(u, c, true, c)", [SRV, codice]); A.evaluate("sincronizza()"); A.wait_for_timeout(1500)
    Bp, cB, logB, eb = telefono(b, 'B')
    Bp.click('button.persona:has-text("Michele")'); Bp.wait_for_timeout(300)
    Bp.fill('#f-codice', codice); Bp.click('form[data-form=acc-collega] [type=submit]'); Bp.wait_for_timeout(4000)
    Bp.click('button[data-action=acc-crea]'); Bp.wait_for_timeout(1500); di_tutto(Bp)
    tante_note(Bp, 400, 'Nota di prova ')
    print('record sul servizio:', sql('SELECT COUNT(*) n FROM record')[0]['n'])

    # 1) app aperta: il campanello parte con il primo invio, prima di scaricare le novità
    da_lontano(A); del logA[:]
    t0 = scrivi(A, 'Prova 1: app aperta')
    A.wait_for_timeout(6000)
    c = campanelli(logA)
    prima = [u for t, u, x in logA][:3]
    print('PROVA 1: campanello dopo %.2f s; richieste: %s' % ((c[0][0] - t0) if c else -1, prima))
    assert c and c[0][0] - t0 < 1.0, 'il campanello deve partire entro un secondo'
    assert c[0][1].get('record') and c[0][1]['campanello'][0] in [r['id'] for r in c[0][1]['record']], 'il campanello viaggia insieme al suo messaggio'
    assert len(c) == 1, 'un solo campanello per messaggio, non %d' % len(c)
    rif = c[0][1]['campanello'][0]
    assert sql("SELECT COUNT(*) n FROM record WHERE id = '%s'" % rif)[0]['n'] == 1, 'il messaggio è sul servizio'
    assert A.evaluate("(S.kv.campanelli || []).length") == 0

    # 2) il telefono si blocca 0,7 s dopo «Invia», con tante novità da scaricare: il campanello è già partito
    tante_note(Bp, 400, 'Altra nota ')
    da_lontano(A); del logA[:]
    t0 = scrivi(A, 'Prova 2: blocco subito')
    A.wait_for_timeout(700)
    cA.send('Page.setWebLifecycleState', {'state': 'frozen'})
    time.sleep(5)
    c = campanelli(logA)
    print('PROVA 2 (bloccato dopo 0,7 s): campanello', ('partito dopo %.2f s' % (c[0][0] - t0)) if c else 'NON PARTITO')
    assert c and c[0][0] - t0 < 0.7, 'il campanello deve partire prima che il telefono si blocchi'
    cA.send('Page.setWebLifecycleState', {'state': 'active'}); A.wait_for_timeout(4000)
    assert len(campanelli(logA)) == 1, 'alla riapertura non suona una seconda volta'

    # 3) senza rete al momento di «Invia»: il campanello resta da suonare e parte appena torna la rete (non si perde)
    del logA[:]
    A.context.set_offline(True)
    t0 = scrivi(A, 'Prova 3: senza rete')
    A.wait_for_timeout(1500)
    da_suonare = A.evaluate("(S.kv.campanelli || []).length")
    print('PROVA 3: senza rete, da suonare:', da_suonare)
    assert da_suonare == 1 and not campanelli(logA)
    # l'app viene chiusa e riaperta più tardi (il ricordo del campanello è salvato nel telefono)
    A.context.set_offline(False)
    A.reload(); A.wait_for_timeout(5000)
    c = campanelli(logA)
    print('PROVA 3: dopo la riapertura, campanello', 'partito' if c else 'NON PARTITO')
    assert len(c) == 1 and A.evaluate("(S.kv.campanelli || []).length") == 0

    # 4) servizio di prima (versione 7, non conosce il campanello nell'invio): si suona a parte, come prima
    A.route('**/api/invia', lambda r: r.fulfill(status=200, content_type='application/json', body='{"ok":true,"ricevuti":2}'))
    del logA[:]
    A.click('button:has-text("Entra con il blocco del telefono")'); A.wait_for_timeout(1500)   # Face ID virtuale
    scrivi(A, 'Prova 4: servizio vecchio'); A.wait_for_timeout(3000)
    vecchi = [x for t, u, x in logA if u == '/api/campanello']
    print('PROVA 4 (servizio vecchio): campanello a parte:', len(vecchi))
    assert len(vecchi) == 1
    A.unroute('**/api/invia')

    # Michele riceve tutti i messaggi
    Bp.evaluate("sincronizza()"); Bp.wait_for_timeout(3000)
    visti = Bp.evaluate("messaggiChat().map(m => m.testo)")
    print('Michele vede:', [t for t in visti if t.startswith('Prova')])
    for n in (1, 2, 3):
        assert any(t.startswith('Prova %d' % n) for t in visti), 'Michele deve vedere la prova %d' % n
    assert not ea and not eb, ea + eb
    print('OK: il campanello parte con il messaggio e non si perde')
    b.close()
