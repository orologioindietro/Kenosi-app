#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Prova automatica di Kenosis 1.6.2 (Playwright). Vedi tests/LEGGIMI.md.
# L'app vera non offre i dati di esempio: né «Solo per provare» nella prima schermata, né «Carica dati di
# esempio» in Altro. Sul computer di chi la sviluppa (localhost, dove girano tutte le altre prove) restano.
# Per fingere un indirizzo vero si usa kenosis.test: la prova avvia da sola un piccolo sito su 127.0.0.1
# (una porta libera qualsiasi) e il browser della prova ci manda kenosis.test. Così non dipende da come
# risponde il sito locale (su GitHub «localhost» è solo IPv6).
# Serve anche il sito locale su http://localhost:8770, come per le altre prove; nessuna richiesta esce dal computer.
import os, datetime, threading, functools, http.server
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright
from scelta import di_tutto

CHROME = os.environ.get('CHROME') or None
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1')
superate = 0
def bene(t):
    global superate
    superate += 1
    print('ok', t, flush=True)

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
class Zitto(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
sito = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Zitto, directory=RADICE))
PORTA_FINTA = sito.server_address[1]
threading.Thread(target=sito.serve_forever, daemon=True).start()

def apri(b, host):
    porta = PORTA_FINTA if host == 'kenosis.test' else 8770
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, locale='it-IT', timezone_id='Europe/Rome', user_agent=UA)
    ctx.route('**/*', lambda r: r.continue_() if (host + ':' + str(porta)) in r.request.url or r.request.url.startswith(('data:', 'blob:')) else r.abort())
    pg = ctx.new_page()
    pg.clock.set_system_time(datetime.datetime(2026, 12, 9, 10, 0, tzinfo=ZoneInfo('Europe/Rome')))
    pg.add_init_script("Object.defineProperty(navigator, 'standalone', { get: () => true });")
    pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    pg.goto(f'http://{host}:{porta}/nuova/index.html'); pg.wait_for_timeout(1200)
    return pg

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox', '--host-resolver-rules=MAP kenosis.test 127.0.0.1',
                                                       f'--unsafely-treat-insecure-origin-as-secure=http://kenosis.test:{PORTA_FINTA}'])
    # l'app vera
    pg = apri(b, 'kenosis.test')
    assert pg.evaluate('SI_PROVA') is False
    t = pg.inner_text('#app')
    assert 'Chi sei?' in t and 'Michele' in t, t
    assert pg.locator('[data-action=acc-esempio]').count() == 0 and 'esempio' not in t.lower() and 'prova' not in t.lower(), t
    bene('prima schermata dell\'app vera: «Chi sei?», niente «Solo per provare» né dati di esempio')
    pg.evaluate("azioni['acc-esempio']()"); pg.wait_for_timeout(600)
    assert pg.evaluate('S.ospiti.length') == 0 and 'Chi sei?' in pg.inner_text('#app')
    bene('anche chiamata a mano, l\'entrata con i dati di esempio non fa niente')
    pg.locator('button.persona[data-nome="Michele"]').click(); pg.wait_for_timeout(800)
    t = pg.inner_text('#app')
    assert 'Ciao, Michele' in t and 'Il codice della comunità' in t and 'Altro → Collegamenti' in t, t
    bene('toccato «Michele»: chiede il codice della comunità e dice dove trovarlo')
    pg.locator('[data-action=acc-dopo], button:has-text("lo faccio dopo")').first.click(); pg.wait_for_timeout(900)
    for _ in range(3):   # protezione e altre domande del primo avvio: si salta
        salta = pg.locator('button:has-text("dopo"), button:has-text("Salta"), button:has-text("Più tardi"), [data-action=acc-senza]')
        if pg.locator('nav.bottom').count() or not salta.count(): break
        salta.first.click(); pg.wait_for_timeout(700)
        di_tutto(pg)
    if not pg.locator('nav.bottom').count():
        pg.evaluate("async () => { await setKV('utente', 'Michele'); location.hash = '#/oggi'; render(); }"); pg.wait_for_timeout(600); di_tutto(pg)
    pg.evaluate("location.hash = '#/impostazioni'"); pg.wait_for_timeout(700)
    t = pg.inner_text('#app')
    assert pg.evaluate("document.querySelector('h1').innerText.trim()") == 'Altro' and 'Altre impostazioni' in t, t[:300]
    pg.locator('details summary:has-text("Altre impostazioni")').first.click(); pg.wait_for_timeout(300)
    t = pg.inner_text('#app')
    assert 'Copia di sicurezza' in t or 'PIN' in t, t[-600:]
    assert 'Carica dati di esempio' not in t and 'dati di prova' not in t and 'dati di esempio' not in t, t[-600:]
    bene('in Altro niente «Carica dati di esempio» e niente «dati di prova»')
    assert not pg.errs, pg.errs
    pg.context.close()
    # il computer di chi sviluppa: i dati di esempio ci sono ancora (servono a tutte le altre prove)
    pg = apri(b, 'localhost')
    assert pg.evaluate('SI_PROVA') is True and pg.locator('[data-action=acc-esempio]').count() == 1
    bene('su localhost «Solo per provare» c\'è ancora, per le prove')
    pg.context.close()
    b.close()
sito.shutdown()
print(superate, 'prove superate')
