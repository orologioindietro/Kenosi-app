#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Prova automatica di Kenosis 1.8.4: Effie e le parole che somigliano ai nomi, e le pagine «solo per me».
# - «diario» non diventa più l'ospite «Dario» (né «mattina» Martina, «carta» Carla, «cosa» Costa);
#   i nomi battuti male (tasto vicino, lettera doppia o saltata, lettere scambiate) restano nascosti.
# - «una nota personale sul diario» prepara una pagina «solo per me», non una nota del diario di tutti:
#   se il diario personale è chiuso, prima la parola segreta e poi Effie scrive; se vai altrove, non resta niente in sospeso.
# Un telefono collegato al servizio locale (porte 8811/8812) e un Claude FINTO (porta 8813).
# Solo nomi inventati, mai il Claude vero e mai dati veri. Vedi tests/LEGGIMI.md.
import os, json, re, subprocess, threading, time, urllib.request, datetime
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from playwright.sync_api import sync_playwright
from scelta import di_tutto

CHROME = os.environ.get('CHROME') or None
B = 'http://localhost:8770/nuova/'
SRV = 'http://127.0.0.1:8811'
RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARTELLA = os.path.join(RADICE, 'tests', 'schermate')
NOMI = ['Dario', 'Valzani', 'Martina', 'Corbi', 'Carla', 'Tessi', 'Mario', 'Costa']
superate = 0
def bene(t):
    global superate
    superate += 1
    print('ok', t, flush=True)

# ------------------------------------------------------------------ il Claude finto
FRASI = []
def risposta_per(corpo):
    m = corpo['messages'][0]['content']
    frase = m.split('Frase dell\'operatore:\n', 1)[1]
    elenco = json.loads(m.split('Elenco dell\'app (oggi, ospiti, cose):\n', 1)[1].split('\n\nFrase', 1)[0])
    FRASI.append(frase)
    if re.search(r'\bO\d+\b', frase) and 'nota' in frase:   # il vecchio errore: «diario» → un ospite → una nota per lui
        return [{'type': 'tool_use', 'id': 'n1', 'name': 'prepara_modulo', 'input': {'modulo': 'nota', 'riassunto': 'nota', 'campi': {'testo': 'x', 'ospite': re.findall(r'O\d+', frase)[0]}}}]
    if 'personale' in frase and 'diario' in frase:
        return [{'type': 'text', 'text': 'Te la preparo nel tuo diario: la vedi solo tu.'},
                {'type': 'tool_use', 'id': 'p1', 'name': 'prepara_modulo', 'input': {'modulo': 'personale', 'riassunto': 'una pagina del tuo diario',
                 'campi': {'genere': 'diario', 'testo': frase.split(':', 1)[1].strip(), 'data': elenco['oggi']}}}]
    if 'solo mia' in frase:
        domani = str(datetime.date.fromisoformat(elenco['oggi']) + datetime.timedelta(days=1))
        return [{'type': 'tool_use', 'id': 'p2', 'name': 'prepara_modulo', 'input': {'modulo': 'personale', 'riassunto': 'una cosa da fare tua',
                 'campi': {'genere': 'fare', 'testo': 'Chiamare il commercialista', 'entro': domani, 'data': '2020-01-01'}}}]
    return [{'type': 'text', 'text': 'Non ho capito bene: me lo riscrivi?'}]

class ClaudeFinto(BaseHTTPRequestHandler):
    def do_POST(self):
        corpo = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        dati = json.dumps({'content': risposta_per(corpo)}).encode()
        self.send_response(200); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(dati))); self.end_headers()
        self.wfile.write(dati)
    def log_message(self, *a): pass

finto = ThreadingHTTPServer(('127.0.0.1', 8813), ClaudeFinto)
threading.Thread(target=finto.serve_forever, daemon=True).start()
servizio = subprocess.Popen(['node', '--no-warnings', os.path.join(RADICE, 'tests', 'servizio_locale.mjs')],
    env=dict(os.environ, PORTA='8811', PORTA_SQL='8812', CLAUDE_KEY='chiave-finta-di-prova', CLAUDE_URL='http://127.0.0.1:8813/v1/messages'),
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for _ in range(50):
    try: urllib.request.urlopen(SRV + '/'); break
    except Exception: time.sleep(0.2)

def vai(pg, h, attesa=600):
    pg.evaluate("h => { if (location.hash === h) render(); else location.hash = h; }", h); pg.wait_for_timeout(attesa)
def manda(pg, testo, attesa=2500):
    vai(pg, '#/effie', 400)
    pg.fill('#f-effie', testo); pg.click('form[data-form=effie] button[type=submit]'); pg.wait_for_timeout(attesa)
def ultima_scheda(pg): return pg.locator('.ef-scheda').last
def niente_fuori(pg, cosa):
    largo = pg.evaluate("() => document.documentElement.scrollWidth - innerWidth")
    assert largo <= 0, cosa + ': la pagina esce di lato di %d px' % largo
    W = pg.evaluate("innerWidth")
    for r in pg.evaluate("() => [...document.querySelectorAll('.ef-scheda .btn, .ef-msg, main .btn, main textarea, main input')].filter(e => e.offsetParent).map(e => { const r = e.getBoundingClientRect(); return [r.left, r.right, e.className]; })"):
        assert r[0] >= -0.5 and r[1] <= W + 0.5, cosa + ': fuori schermo ' + str(r)
    for a in pg.evaluate("() => [...document.querySelectorAll('.ef-scheda .ef-bott .btn')].map(e => [e.innerText, Math.round(e.getBoundingClientRect().height)])"):
        assert a[1] <= 70, cosa + ': pulsante su più righe ' + str(a)

try:
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, locale='it-IT', timezone_id='Europe/Rome')
        A = ctx.new_page()
        A.errs = []
        A.on('pageerror', lambda e: A.errs.append(str(e)))
        cdp = ctx.new_cdp_session(A)
        cdp.send('WebAuthn.enable')
        cdp.send('WebAuthn.addVirtualAuthenticator', {'options': {'protocol': 'ctap2', 'transport': 'internal', 'hasResidentKey': True, 'hasUserVerification': True, 'isUserVerified': True, 'automaticPresenceSimulation': True}})
        A.goto(B); A.wait_for_timeout(900)
        A.evaluate("u => setKV('syncUrl', u)", SRV)
        A.click('button.persona:has-text("Rita")'); A.wait_for_timeout(300)
        A.click('button:has-text("lo faccio dopo")'); A.wait_for_timeout(600)
        A.click('button[data-action=acc-crea]'); A.wait_for_timeout(900); di_tutto(A)
        A.evaluate("([u, c]) => collegaDispositivo(u, c, true, c)", [SRV, 'brocca-acqua-ulivo-sole-84']); A.wait_for_timeout(1200)
        A.evaluate("""async () => {
          for (const [id, nome] of [['ospdar1', 'Dario Valzani'], ['ospmar1', 'Martina Corbi'], ['ospcar1', 'Carla Tessi'], ['ospcos1', 'Mario Costa'], ['ospgio1', 'Giovanni Esposti']])
            await salva('ospiti', { id, nome, attivo: true, creato: adesso(), info: [] });
          await sincronizza(); }""")
        A.wait_for_timeout(1000)
        os.makedirs(CARTELLA, exist_ok=True)

        # 1. le parole normali restano parole; i nomi (anche battuti male) diventano codici
        an = A.evaluate("""() => { const p = effieParole(); const c = id => effieCodO(id); const a = t => effieAnonimo(t, p);
          return { diario: a('segna una nota personale sul diario'), dario: a('pressione a Dario'), dsrio: a('pressione a dsrio'), dariio: a('pressione a darrio'),
            mattina: a('domani mattina compra la carta'), cosa: a('che cosa manca?'), costa: a('Mario Costa ha la febbre'), mario: a('pressione a Mario'),
            giovani: a('pressione a giovani'), anotnio: a('febbre a Giovnani'), marzo: a('a marzo'),
            d: c('ospdar1'), m: c('ospmar1'), k: c('ospcar1'), mc: c('ospcos1'), g: c('ospgio1') }; }""")
        assert an['diario'] == 'segna una nota personale sul diario', an
        assert an['mattina'] == 'domani mattina compra la carta' and an['cosa'] == 'che cosa manca?' and an['marzo'] == 'a marzo', an
        bene('le parole normali non diventano ospiti: «diario» (Dario), «mattina» (Martina), «carta» (Carla), «cosa» (Costa)')
        assert an['dario'] == 'pressione a ' + an['d'] and an['dsrio'] == 'pressione a ' + an['d'] and an['dariio'] == 'pressione a ' + an['d'], an
        assert an['giovani'] == 'pressione a ' + an['g'] and an['anotnio'] == 'febbre a ' + an['g'], an
        assert an['costa'] == an['mc'] + ' ha la febbre' and an['mario'] == 'pressione a ' + an['mc'], an
        bene('i nomi restano nascosti: esatti, con un tasto vicino («dsrio»), una lettera doppia («darrio») o saltata («giovani»), lettere scambiate («Giovnani»); «Mario» non è più confuso con «Dario»')

        # 2. «una nota personale sul diario»: a Claude arriva la parola «diario», e la scheda è una pagina «solo per me»
        A.evaluate("EFFIE.chat = []")
        manda(A, 'segna una nota personale sul diario: oggi giornata lunga, sono stanca')
        assert FRASI[-1] == 'segna una nota personale sul diario: oggi giornata lunga, sono stanca', FRASI[-1]
        sc = ultima_scheda(A).inner_text()
        assert 'Una pagina del mio diario' in sc and 'La vedi solo tu' in sc, sc
        assert A.locator('.ef-scheda').count() == 1 and 'Nuova nota' not in A.inner_text('main')
        niente_fuori(A, '390 scheda')
        A.screenshot(path=os.path.join(CARTELLA, '184_scheda_personale_390.png'), full_page=True)
        bene('«segna una nota personale sul diario»: «diario» arriva com\'è, e la scheda è «Una pagina del mio diario · La vedi solo tu»')

        # 3. il diario personale non c'è ancora: prima la parola, poi la pagina è già scritta
        assert A.evaluate("!chiaveMia() && paroleMie().length === 0")
        ultima_scheda(A).locator('[data-action=effie-apri]').click(); A.wait_for_timeout(900)
        assert A.locator('form[data-form=mio-parola]').count() == 1 and 'Prima scrivi la tua parola segreta' in A.inner_text('body'), A.inner_text('body')[:400]
        niente_fuori(A, '390 parola')
        A.screenshot(path=os.path.join(CARTELLA, '184_prima_la_parola_390.png'), full_page=True)
        A.fill('#f-parola', 'il gatto di zia Rina'); A.fill('#f-parola2', 'il gatto di zia Rina')
        A.click('form[data-form=mio-parola] [type=submit]'); A.wait_for_timeout(2500)
        assert A.locator('form[data-form=mio]').count() == 1 and A.input_value('form[data-form=mio] textarea[name=testo]') == 'oggi giornata lunga, sono stanca'
        assert A.input_value('form[data-form=mio] [name=data]') == A.evaluate("oggi()")
        niente_fuori(A, '390 pagina')
        A.screenshot(path=os.path.join(CARTELLA, '184_pagina_compilata_390.png'), full_page=True)
        A.click('form[data-form=mio] [type=submit]'); A.wait_for_timeout(1500)
        mie = A.evaluate("miei().map(o => ({ genere: o.genere, testo: o.testo }))")
        assert mie == [{'genere': 'diario', 'testo': 'oggi giornata lunga, sono stanca'}], mie
        assert A.evaluate("!S.eventi.some(e => JSON.stringify(e).includes('giornata lunga'))"), 'non deve finire nel diario di tutti'
        assert A.evaluate("(S.comuni || []).some(r => r.chiave && r.dati) && !JSON.stringify(S.comuni).includes('giornata lunga')"), 'sul telefono la pagina resta chiusa con la parola'
        bene('diario personale nuovo: prima si sceglie la parola, poi la pagina è già scritta; salvata «solo per me», chiusa, non nel diario di tutti')

        # 4. una cosa da fare «solo mia», con il diario già aperto: si apre subito compilata (la data del diario non c'entra)
        manda(A, 'aggiungi una cosa da fare solo mia, chiamare il commercialista entro domani')
        sc = ultima_scheda(A).inner_text()
        assert 'Una cosa da fare solo mia' in sc, sc
        ultima_scheda(A).locator('[data-action=effie-apri]').click(); A.wait_for_timeout(900)
        assert A.evaluate("location.hash") == '#/mio?genere=fare' and A.input_value('form[data-form=mio] textarea[name=testo]') == 'Chiamare il commercialista'
        assert A.input_value('form[data-form=mio] [name=entro]') == A.evaluate("piuGiorni(oggi(), 1)")
        A.click('form[data-form=mio] [type=submit]'); A.wait_for_timeout(1500)
        assert A.evaluate("miei().some(o => o.genere === 'fare' && o.testo === 'Chiamare il commercialista' && o.entro === piuGiorni(oggi(), 1))")
        bene('«una cosa da fare solo mia … entro domani»: si apre subito compilata (con «entro»), e si salva tra le tue cose')

        # 5. diario chiuso a chiave su questo telefono: parola, poi pagina scritta
        A.evaluate("azioni['mio-chiudi']()"); A.wait_for_timeout(600)
        assert A.evaluate("!chiaveMia()")
        manda(A, 'scrivi una nota personale sul diario: domani porto i dolci')
        ultima_scheda(A).locator('[data-action=effie-apri]').click(); A.wait_for_timeout(900)
        assert A.locator('form[data-form=mio-apri]').count() == 1 and A.locator('form[data-form=mio]').count() == 0
        A.fill('#f-parola', 'il gatto di zia Rina'); A.click('form[data-form=mio-apri] [type=submit]'); A.wait_for_timeout(2500)
        assert A.input_value('form[data-form=mio] textarea[name=testo]') == 'domani porto i dolci'
        A.click('form[data-form=mio] [type=submit]'); A.wait_for_timeout(1500)
        bene('diario chiuso a chiave: Effie aspetta la parola, poi la pagina è già scritta')

        # 6. se vai altrove prima di aprire, non resta niente in sospeso: una pagina vecchia non si riempie da sola
        A.evaluate("azioni['mio-chiudi']()"); A.wait_for_timeout(600)
        manda(A, 'segna una nota personale sul diario: non deve restare')
        ultima_scheda(A).locator('[data-action=effie-apri]').click(); A.wait_for_timeout(900)
        vai(A, '#/oggi')
        assert A.evaluate("EFFIE.daCompilare === null")
        vai(A, '#/mio?genere=diario')
        A.fill('#f-parola', 'il gatto di zia Rina'); A.click('form[data-form=mio-apri] [type=submit]'); A.wait_for_timeout(2500)
        assert A.input_value('form[data-form=mio] textarea[name=testo]') == ''
        vecchia = A.evaluate("miei().find(o => o.testo === 'domani porto i dolci').id")
        vai(A, '#/mio?id=' + vecchia)
        assert A.input_value('form[data-form=mio] textarea[name=testo]') == 'domani porto i dolci'
        bene('se vai altrove prima della parola, Effie non scrive più niente: né in una pagina nuova né in una vecchia')

        # 7. schermi piccoli e testo grande: la scheda e la pagina compilata stanno nello schermo
        for (W, H) in [(390, 844), (320, 568)]:
            A.set_viewport_size({'width': W, 'height': H})
            for grande in [False, True]:
                A.evaluate("g => setKV('grande', g)", grande); A.wait_for_timeout(200)
                A.evaluate("EFFIE.chat = []")
                manda(A, 'segna una nota personale sul diario: prova schermo')
                niente_fuori(A, '%d scheda %s' % (W, grande))
                A.screenshot(path=os.path.join(CARTELLA, '184_scheda_%d%s.png' % (W, '_grande' if grande else '')), full_page=True)
                ultima_scheda(A).locator('[data-action=effie-apri]').click(); A.wait_for_timeout(900)
                assert A.input_value('form[data-form=mio] textarea[name=testo]') == 'prova schermo'
                niente_fuori(A, '%d pagina %s' % (W, grande))
                A.screenshot(path=os.path.join(CARTELLA, '184_pagina_%d%s.png' % (W, '_grande' if grande else '')), full_page=True)
                A.evaluate("formSporco = false"); vai(A, '#/oggi')
        A.evaluate("g => setKV('grande', g)", False)
        bene('390×844 e 320×568, anche con «Testo più grande»: scheda e pagina compilata stanno nello schermo')

        assert not A.errs, A.errs
        for f in FRASI:
            for n in NOMI: assert n not in f, 'nome uscito: ' + n
        b.close()
finally:
    servizio.terminate(); finto.shutdown()
print(superate, 'prove superate')
