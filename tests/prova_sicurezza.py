import json
# Prova automatica di Kenosis (Playwright). Vedi tests/LEGGIMI.md.
import os, sys
CHROME = os.environ.get('CHROME') or None          # vuoto = il Chromium di Playwright
SCHERMATE = os.environ.get('SCHERMATE', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'schermate')) + '/'
os.makedirs(SCHERMATE, exist_ok=True)
from playwright.sync_api import sync_playwright
B = 'http://localhost:8770/nuova/'
out = SCHERMATE
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, locale='it-IT', timezone_id='Europe/Rome')
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('PAGEERROR ' + str(e)))
    cdp = ctx.new_cdp_session(pg)
    cdp.send('WebAuthn.enable')
    cdp.send('WebAuthn.addVirtualAuthenticator', {'options': {'protocol': 'ctap2', 'transport': 'internal', 'hasResidentKey': True, 'hasUserVerification': True, 'isUserVerified': True, 'automaticPresenceSimulation': True}})
    pg.goto(B); pg.wait_for_timeout(900)
    pg.click('button[data-action=acc-esempio]'); pg.wait_for_timeout(1500)

    # 1) fatture: fornitore nuovo → da controllare; fornitore già noto → entra da solo
    r = pg.evaluate("""async () => {
      const t = oggi();
      const base = { v: 1, tipo: 'fattura', attendibile: true, fonte: 'xml', numero: '1', data: t, scadenza: piuGiorni(t, 20), importo: 99.9, ricevuto: adesso(), descrizione: 'x', oggetto: 'x', mittente: 'x' };
      await applicaArrivo(Object.assign({}, base, { fornitore: 'Truffatori Srl', piva: '99999999999' }), 'fa' + '1'.repeat(30));
      const nota = S.voci.find(v => eAuto(v) && !v.proposta && !v.scartata);
      await applicaArrivo(Object.assign({}, base, { fornitore: nota ? nota.auto.fornitore : 'X', piva: nota ? nota.auto.piva : '', numero: '2', importo: 47.25 }), 'fa' + '2'.repeat(30));
      const a = voce('fa' + '1'.repeat(30));
      // accettata a mano la prima, la seconda dello stesso fornitore deve entrare da sola
      Object.assign(a, { proposta: false, attiva: true }); await salva('voci', a);
      await applicaArrivo(Object.assign({}, base, { fornitore: 'Truffatori Srl', piva: '99999999999', numero: '3', importo: 12.5, scadenza: piuGiorni(t, 50) }), 'fa' + '3'.repeat(30));
      const c = voce('fa' + '3'.repeat(30));
      return { nuovo: a && { proposta: a.proposta, attiva: a.attiva }, noto: c && { proposta: c.proposta, attiva: c.attiva }, fornitoreNoto: nota ? nota.auto.fornitore : null };
    }""")
    print('1 fatture:', json.dumps(r))
    pg.evaluate("location.hash = '#/arrivo/fa' + '1'.repeat(30)"); pg.wait_for_timeout(400)
    print('1b avviso:', pg.locator('.banner').first.inner_text()[:70])

    # 2) dispositivo «collegato» senza protezione → protezione obbligatoria, niente «Più tardi»
    pg.evaluate("""async () => { await setKV('sync', { url: 'http://127.0.0.1:9', dispositivo: 'provaprova1', ultimo: 0 }); await setKV('syncToken', 'a'.repeat(64));
      await setKV('syncChiave', await crypto.subtle.generateKey({ name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt'])); await setKV('syncCodice', 'ulivo-mare-pane-sole-47'); render(); }""")
    pg.wait_for_timeout(600)
    print('2a forzato:', pg.inner_text('h1'), '| più tardi:', pg.locator('[data-action=acc-senza]').count())
    pg.screenshot(path=out + 's1-obbligatoria.png')
    pg.click('button[data-action=acc-crea]'); pg.wait_for_timeout(1000)
    print('2b protetto:', json.dumps(pg.evaluate("Object.keys(accesso().chiavi || {})")), pg.evaluate('location.hash'))

    # 3) il codice: solo dopo Face ID, nessun «Mandalo»
    pg.evaluate("location.hash = '#/collega'"); pg.wait_for_timeout(500)
    print('3a mandalo:', pg.locator('[data-action=manda-codice]').count())
    pg.click('button[data-action=mostra-codice]'); pg.wait_for_timeout(1000)
    print('3b codice dopo Face ID:', pg.locator('#codice-qui .codice').inner_text() if pg.locator('#codice-qui .codice').count() else 'NON MOSTRATO')

    # 4) avvisi discreti
    pg.evaluate("location.hash = '#/impostazioni'"); pg.wait_for_timeout(400)
    pg.check('input[name=discreti-set]', force=True); pg.wait_for_timeout(200)
    print('4 discreti:', pg.evaluate('S.kv.avvisiDiscreti'))
    pg.screenshot(path=out + 's2-impostazioni.png', full_page=True)

    # 5) togli Kenosis da qui (scollegato, per non chiamare il servizio)
    pg.evaluate("""async () => { for (const k of ['sync', 'syncToken', 'syncChiave', 'syncCodice']) { await DB.del('kv', k); delete S.kv[k]; } render(); }""")
    pg.wait_for_timeout(300)
    pg.evaluate("location.hash = '#/impostazioni'"); pg.wait_for_timeout(300)
    pg.click('button[data-action=esci]'); pg.wait_for_timeout(300)
    print('5a scelte:', [x.strip() for x in pg.locator('.finestra .fin-bottoni button').all_inner_texts()])
    pg.click('.finestra button:has-text("Esci e cancella")'); pg.wait_for_timeout(500)
    pg.click('.finestra .btn-danger-pieno'); pg.wait_for_timeout(2500)
    print('5b dopo:', pg.inner_text('h1'), '| dati rimasti:', pg.evaluate("Promise.all(['voci','eventi','ospiti','kv'].map(s => DB.all(s).then(l => l.length)))"),
          '| messaggi:', pg.evaluate("DB.all('messaggi').then(l => l.length)"), '| kv:', pg.evaluate("DB.all('kv').then(l => l.map(x => x.id))"), '| cache:', pg.evaluate('caches.keys()'))
    print('ERRORI', errs)
    b.close()
    if errs: sys.exit(1)
