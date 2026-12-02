import sys, json
# Prova automatica di Kenosis (Playwright). Vedi tests/LEGGIMI.md.
import os, sys
CHROME = os.environ.get('CHROME') or None          # vuoto = il Chromium di Playwright
SCHERMATE = os.environ.get('SCHERMATE', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'schermate')) + '/'
os.makedirs(SCHERMATE, exist_ok=True)
from playwright.sync_api import sync_playwright
out = SCHERMATE
W, H = int(sys.argv[1]) if len(sys.argv) > 1 else 390, int(sys.argv[2]) if len(sys.argv) > 2 else 844
suf = sys.argv[3] if len(sys.argv) > 3 else ''
solo = sys.argv[4].split(',') if len(sys.argv) > 4 else None
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': W, 'height': H}, device_scale_factor=1, locale='it-IT', timezone_id='Europe/Rome',
                        user_agent='Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Mobile Safari/537.36')
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('PAGEERROR ' + str(e)))
    pg.on('console', lambda m: errs.append('CONSOLE ' + m.text) if m.type == 'error' else None)
    pg.goto('http://localhost:8770/nuova/index.html')
    pg.wait_for_timeout(900)
    pg.screenshot(path=out + '00-accedi' + suf + '.png', full_page=True)
    pg.click('button[data-action=acc-esempio]')
    pg.wait_for_timeout(1500)
    pg.evaluate('''async () => {
      const ora = Date.now();
      const m = (da, testo, min) => salva('messaggi', { id: uid(), tipo: 'msg', da, testo, quando: new Date(ora - min * 60000).toISOString(), creato: adesso() });
      await m('Rita', 'Buongiorno! Stamattina ho dato le medicine delle 8 a tutti.', 300);
      await m('Michele', 'Grazie Rita. Oggi pomeriggio porto Giuseppe dal dentista, rientro verso le 18.', 240);
      await m('Vincenzo', 'Perfetto. Ricordatevi che domani passa la lavanderia a ritirare i sacchi.', 30);
      await m('Rita', 'Ok, li preparo io stasera 👍', 5);
      await salva('messaggi', { id: 'lettomichele', tipo: 'letto', nome: 'Michele', fino: new Date(ora - 20 * 60000).toISOString() });
    }''')
    ids = pg.evaluate("""() => ({
      ospite: S.ospiti[0] && S.ospiti[0].id,
      voce: (S.voci.find(v => !v.proposta && !v.scartata && !ePagamento(v) && v.attiva !== false) || {}).id,
      vocepag: (S.voci.find(v => !v.proposta && !v.scartata && ePagamento(v) && v.attiva !== false && !v.domiciliato) || {}).id,
      arrivo: (S.voci.find(v => v.proposta) || {}).id,
      lav: (servizioDiTipo('lavanderia') || {}).id, spesa: (servizioDiTipo('spesa') || {}).id
    })""")
    print(json.dumps(ids))
    routes = [
        ('01-oggi', '#/oggi'), ('02-oggi-dopo', '#/oggi?t=dopo'), ('03-oggi-arrivo', '#/oggi?t=arrivo'), ('04-oggi-fatto', '#/oggi?t=fatto'),
        ('05-scadenze', '#/scadenze'), ('06-scadenze-fare', '#/scadenze?vista=fare'), ('07-scadenze-fatte', '#/scadenze?vista=fatte'),
        ('08-scadenze-modifica', '#/scadenze?vista=pagare&modifica=1'), ('09-mail', '#/mail'),
        ('10-aggiungi', '#/aggiungi'), ('11-aggiungi-casa', '#/aggiungi?da=casa'), ('12-aggiungi-scad', '#/aggiungi?da=scadenze'),
        ('13-pagamento', '#/avviso-pagamento'), ('14-nuova-voce', '#/nuova-voce'), ('15-casa', '#/casa'), ('16-casa-mod', '#/casa?modifica=1'),
        ('17-spesa', '#/servizio/' + str(ids['spesa'])), ('18-lavanderia', '#/servizio/' + str(ids['lav'])),
        ('19-diario', '#/fatto'), ('20-ospiti', '#/ospiti'), ('21-voce-pag', '#/voce/' + str(ids['vocepag'])),
        ('22-voce', '#/voce/' + str(ids['voce'])), ('23-impostazioni', '#/impostazioni'), ('24-avvisi', '#/avvisi'),
        ('25-arrivo', '#/arrivo/' + str(ids['arrivo'])), ('26-segna', '#/segna?voce=' + str(ids['vocepag'])),
        ('27-gia-fatto', '#/gia-fatto'), ('28-ospite', '#/ospite/' + str(ids['ospite'])), ('29-nota', '#/nota'), ('30-pagamenti', '#/pagamenti'),
        ('31-messaggi', '#/messaggi'), ('32-collegamenti', '#/collegamenti'), ('33-drive', '#/drive'), ('34-diario', '#/fatto'),
    ]
    for name, r in routes:
        if solo and name not in solo: continue
        pg.evaluate("h => { location.hash = h }", r)
        pg.wait_for_timeout(450)
        pg.screenshot(path=out + name + suf + '.png', full_page=True)
        # testo che esce dallo schermo a destra (le file di filtri che scorrono di lato non contano)
        largo = pg.evaluate("""() => { const w = document.documentElement.clientWidth; return [...document.querySelectorAll('#app *')].filter(e => { const r = e.getBoundingClientRect(); return r.width && r.right > w + 1 && !e.closest('.seg, .conv'); }).slice(0, 3).map(e => e.tagName + '.' + e.className + ' ' + Math.round(e.getBoundingClientRect().right)); }""")
        print(name, pg.evaluate("document.documentElement.scrollHeight"), largo if largo else '')
    print('ERRORI', errs)
    b.close()
    if errs: sys.exit(1)
