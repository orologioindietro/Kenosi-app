#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Prova automatica di Kenosis 1.8: Effie che segna le cose (pagamenti, ricette, misure) con conferma.
# Un telefono collegato al servizio locale (porte 8797/8798) e un Claude FINTO (porta 8799) che registra
# tutto quello che riceve: così si controlla che i nomi degli ospiti non escano mai dal telefono.
# Mai il Claude vero e mai dati veri. Vedi tests/LEGGIMI.md.
import os, json, re, subprocess, threading, time, urllib.request
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from playwright.sync_api import sync_playwright
from scelta import di_tutto

CHROME = os.environ.get('CHROME') or None
B = 'http://localhost:8770/nuova/'
SRV = 'http://127.0.0.1:8797'
RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARTELLA = os.path.join(RADICE, 'tests', 'schermate')
NOMI = ['Giovanni', 'Pellegrino', 'Maria', 'Rossi', 'Bianchi', 'Lucia', 'Neri', 'Rossini', 'Carli', 'Luca', '333 123', 'IT001E', 'Roma 12', 'RSSMRA80', 'luca.p@']
superate = 0
def bene(t):
    global superate
    superate += 1
    print('ok', t, flush=True)

# ------------------------------------------------------------------ il Claude finto
RICEVUTI = []
def risposta_per(corpo):
    """Risponde come farebbe Claude, guardando la frase (con i codici) e l'elenco."""
    m = corpo['messages'][0]['content']
    frase = m.split('Frase dell\'operatore:\n', 1)[1]
    elenco = json.loads(m.split('Elenco dell\'app (oggi, ospiti, cose):\n', 1)[1].split('\n\nFrase', 1)[0])
    cosa = lambda parola: next((c['c'] for c in elenco['cose'] if parola in c['nome'].lower()), None)
    codici = re.findall(r'\bO\d+\b', frase)
    import datetime as _d
    oggi = _d.date.fromisoformat(elenco['oggi'])
    domani, ieri = str(oggi + _d.timedelta(days=1)), str(oggi - _d.timedelta(days=1))
    medici = re.findall(r'\bM\d+\b', frase)
    if 'sposta' in frase and 'dentista' in frase:
        w = next(v['c'] for v in elenco['visite'] if v['tipo'] == 'Dentista')
        return [{'type': 'tool_use', 'id': 'e1', 'name': 'prepara_modulo', 'input': {'modulo': 'visita', 'modifica': w, 'riassunto': 'dentista spostato a dopodomani', 'campi': {'data': str(oggi + _d.timedelta(days=2))}}}]
    if 'prescritto' in frase and medici:
        f = elenco['terapie'][0]['c']
        return [{'type': 'tool_use', 'id': 'e2', 'name': 'prepara_modulo', 'input': {'modulo': 'medicina', 'modifica': f, 'riassunto': 'prescritto da ' + medici[0], 'campi': {'medico': medici[0]}}}]
    if 'aprimi' in frase and 'terapia' in frase:
        return [{'type': 'tool_use', 'id': 'e3', 'name': 'apri_pagina', 'input': {'pagina': 'terapia', 'ospite': codici[0]}}]
    if 'che medicine' in frase:
        t = elenco['terapie'][0]
        return [{'type': 'text', 'text': t['ospite'] + ' prende ' + t['c'] + ': ' + t['come'] + '.'}]
    if 'cancella' in frase:
        return [{'type': 'text', 'text': 'Cancellare non posso: si fa a mano, dall\'app.'}]
    if elenco.get('ospite_aperto') and 'pressione' in frase and not codici:
        return [{'type': 'tool_use', 'id': 'p0', 'name': 'aggiungi_misura', 'input': {'ospite': elenco['ospite_aperto'], 'tipo': 'pressione', 'misurazioni': ['125/85']}}]
    if 'brufen' in frase.lower():
        return [{'type': 'text', 'text': 'Ti preparo la medicina: controlla e salva.'},
                {'type': 'tool_use', 'id': 'm1', 'name': 'prepara_modulo', 'input': {'modulo': 'medicina', 'riassunto': 'Brufen per ' + codici[0] + ', domani alle 18',
                 'campi': {'nome': 'Brufen', 'ospite': codici[0], 'giorni_tipo': 'tutti', 'ora': ['18:00'], 'dal': domani, 'al': domani}}}]
    if 'scrivi a michele' in frase.lower():
        return [{'type': 'tool_use', 'id': 'm2', 'name': 'prepara_modulo', 'input': {'modulo': 'messaggio', 'riassunto': 'manca il latte', 'campi': {'testo': 'Michele, manca il latte per ' + codici[0] + '.'}}}]
    if 'gas' in frase and 'bonifico' in frase:
        return [{'type': 'tool_use', 'id': 'm3', 'name': 'prepara_modulo', 'input': {'modulo': 'pagato', 'cosa': cosa('gas'), 'riassunto': '82 € con bonifico, ieri',
                 'campi': {'importo': '82', 'come': 'Bonifico', 'data': ieri}}}]
    if 'assicurazione' in frase:
        return [{'type': 'tool_use', 'id': 'm4', 'name': 'prepara_modulo', 'input': {'modulo': 'scadenza', 'riassunto': 'Rinnovo assicurazione pulmino, ogni anno dal 10 gennaio',
                 'campi': {'nome': 'Rinnovo assicurazione pulmino', 'prossima': str(oggi.year + 1) + '-01-10', 'ric': '1-anni', 'categoria': 'Servizi della casa', 'importante': True}}}]
    if 'bolletta della luce' in frase and 'pressione' in frase:
        return [{'type': 'text', 'text': 'Ecco cosa ho capito: controlla e conferma.'},
                {'type': 'tool_use', 'id': 't1', 'name': 'segna_fatto', 'input': {'cosa': cosa('luce')}},
                {'type': 'tool_use', 'id': 't2', 'name': 'aggiungi_misura', 'input': {'ospite': codici[0], 'tipo': 'pressione', 'misurazioni': ['130/80', '126 / 78']}}]
    if 'temperatura' in frase:
        return [{'type': 'tool_use', 'id': 't6', 'name': 'aggiungi_misura', 'input': {'ospite': codici[0], 'tipo': 'temperatura', 'misurazioni': ['398']}}]
    if 'ricetta' in frase and '[' in frase:
        a, b = re.findall(r'O\d+', frase.split('[', 1)[1])[:2]
        return [{'type': 'text', 'text': 'Di quale ospite: ' + a + ' o ' + b + '?'}]
    if ('ricetta' in frase or 'ricetta' in m.split('Elenco', 1)[0]) and len(set(codici)) == 1:
        return [{'type': 'text', 'text': 'Va bene!'}, {'type': 'tool_use', 'id': 't3', 'name': 'segna_fatto', 'input': {'cosa': cosa('ricetta')}}]
    if 'inventa' in frase:
        return [{'type': 'text', 'text': 'Non trovo niente del genere.'}, {'type': 'tool_use', 'id': 't4', 'name': 'segna_fatto', 'input': {'cosa': 'V999'}},
                {'type': 'tool_use', 'id': 't5', 'name': 'cancella_tutto', 'input': {}}]
    return [{'type': 'text', 'text': 'Non ho capito bene: me lo riscrivi?'}]

class ClaudeFinto(BaseHTTPRequestHandler):
    def do_POST(self):
        corpo = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        RICEVUTI.append({'chiave': self.headers.get('x-api-key'), 'corpo': corpo})
        dati = json.dumps({'content': risposta_per(corpo)}).encode()
        self.send_response(200); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(dati))); self.end_headers()
        self.wfile.write(dati)
    def log_message(self, *a): pass

finto = ThreadingHTTPServer(('127.0.0.1', 8799), ClaudeFinto)
threading.Thread(target=finto.serve_forever, daemon=True).start()
servizio = subprocess.Popen(['node', '--no-warnings', os.path.join(RADICE, 'tests', 'servizio_locale.mjs')],
    env=dict(os.environ, PORTA='8797', PORTA_SQL='8798', CLAUDE_KEY='chiave-finta-di-prova', CLAUDE_URL='http://127.0.0.1:8799/v1/messages'),
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for _ in range(50):
    try: urllib.request.urlopen(SRV + '/'); break
    except Exception: time.sleep(0.2)

def telefono(b, W=390, H=844):
    ctx = b.new_context(viewport={'width': W, 'height': H}, locale='it-IT', timezone_id='Europe/Rome')
    pg = ctx.new_page()
    pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    cdp = ctx.new_cdp_session(pg)
    cdp.send('WebAuthn.enable')
    cdp.send('WebAuthn.addVirtualAuthenticator', {'options': {'protocol': 'ctap2', 'transport': 'internal', 'hasResidentKey': True, 'hasUserVerification': True, 'isUserVerified': True, 'automaticPresenceSimulation': True}})
    pg.goto(B); pg.wait_for_timeout(900)
    pg.evaluate("u => setKV('syncUrl', u)", SRV)
    return pg

def vai(pg, h, attesa=600):
    pg.evaluate("h => { if (location.hash === h) render(); else location.hash = h; }", h); pg.wait_for_timeout(attesa)
def manda(pg, testo, attesa=2500):
    pg.fill('#f-effie', testo); pg.click('form[data-form=effie] button[type=submit]'); pg.wait_for_timeout(attesa)
def schede(pg): return pg.locator('.ef-scheda')
def corpo_ultimo(): return json.dumps(RICEVUTI[-1]['corpo'], ensure_ascii=False)
def niente_fuori(pg, cosa):
    largo = pg.evaluate("() => document.documentElement.scrollWidth - innerWidth")
    assert largo <= 0, cosa + ': la pagina esce di lato di %d px' % largo
    W = pg.evaluate("innerWidth")
    for r in pg.evaluate("() => [...document.querySelectorAll('.ef-scheda .btn, .effie-entra, form[data-form=effie] .btn, .ef-msg')].map(e => { const r = e.getBoundingClientRect(); return [r.left, r.right, e.className]; })"):
        assert r[0] >= 0 and r[1] <= W + 0.5, cosa + ': fuori schermo ' + str(r)
def leggibile(pg, cosa):
    # i fumetti di Effie: righe non sovrapposte (altezza almeno quanto le righe che contengono)
    for r in pg.evaluate("() => [...document.querySelectorAll('.ef-msg, .ef-scheda .ef-st')].map(e => { const cs = getComputedStyle(e); const lh = parseFloat(cs.lineHeight) || parseFloat(cs.fontSize) * 1.2; return [e.innerText.slice(0, 30), lh, parseFloat(cs.fontSize)]; })"):
        assert r[1] >= r[2], cosa + ': righe schiacciate in «' + r[0] + '» ' + str(r)
    alti = pg.evaluate("() => [...document.querySelectorAll('.ef-scheda .ef-bott .btn')].map(e => [e.innerText, Math.round(e.getBoundingClientRect().height)])")
    for a in alti: assert a[1] <= 70, cosa + ': pulsante su più righe ' + str(a)
PAGINE_EFFIE = ['#/oggi', '#/ospiti', '#/ospite/ospgio1', '#/casa', '#/messaggi']   # in Scadenze no: lì un solo pulsante in alto (correzioni della 1.5)
def testata_a_posto(pg, cosa):
    # il pulsante di Effie c'è, sta nello schermo e non si sovrappone agli altri pulsanti o al titolo
    stretto = pg.evaluate("innerWidth <= 360 && document.body.classList.contains('grande')") and pg.evaluate("location.hash").startswith('#/oggi')
    if stretto:   # a 320 col testo grande in «Oggi» Effie è nel riquadro sotto la lista
        assert pg.locator('a.effie-pill').is_hidden() and pg.locator('a.effie-entra').count() == 1, cosa
    else:
        assert pg.locator('a.effie-pill .effie-svg').count() == 1 and pg.locator('a.effie-pill').is_visible(), cosa + ': manca il pulsante di Effie'
    W = pg.evaluate("innerWidth")
    r = pg.evaluate("() => [...document.querySelectorAll('header a.pill, header .pill, header h1')].filter(e => e.offsetParent).map(e => { const r = e.getBoundingClientRect(); return [r.left, r.right, r.top, r.bottom, e.innerText.trim().slice(0, 12)]; })")
    for a in r: assert a[0] >= -0.5 and a[1] <= W + 0.5, cosa + ': fuori schermo ' + str(a)
    for i in range(len(r)):
        for j in range(i + 1, len(r)):
            A_, B_ = r[i], r[j]
            assert A_[1] <= B_[0] + 0.5 or B_[1] <= A_[0] + 0.5 or A_[3] <= B_[2] + 0.5 or B_[3] <= A_[2] + 0.5, cosa + ': sovrapposti ' + str((A_, B_))
def chiudi_finestra(pg):
    if pg.locator('.finestra').count():
        pg.locator('.finestra .btn-primary').first.click(); pg.wait_for_timeout(800)

try:
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
        A = telefono(b)
        A.click('button.persona:has-text("Rita")'); A.wait_for_timeout(300)
        A.click('button:has-text("lo faccio dopo")'); A.wait_for_timeout(600)
        A.click('button[data-action=acc-crea]'); A.wait_for_timeout(900); di_tutto(A)
        codice = 'brocca-acqua-ulivo-sole-18'
        A.evaluate("([u, c]) => collegaDispositivo(u, c, true, c)", [SRV, codice]); A.wait_for_timeout(1200)
        A.evaluate("""async () => {
          for (const [id, nome] of [['ospgio1', 'Giovanni Pellegrino'], ['ospmar1', 'Maria Rossi'], ['ospmar2', 'Maria Bianchi']])
            await salva('ospiti', { id, nome, attivo: true, creato: adesso(), medico: id === 'ospgio1' ? 'Dott.ssa Lucia Neri' : null,
              info: id === 'ospgio1' ? [{ k: 'Familiare', v: 'Luca, nipote — 333 123 4567, luca.p@esempio.it' }] : [] });
          await salva('farmaci', { id: 'fargio1', ospiteId: 'ospgio1', nome: 'Brufen 400', giorni: 'tutti', orari: ['08:00'], qta: 1, unita: 'compresse', dal: piuGiorni(oggi(), -10), medico: 'Dott. Rossini', creato: adesso() });
          await salva('visite', { id: 'visgio1', ospiteId: 'ospgio1', tipo: 'Dentista', data: piuGiorni(oggi(), 3), ora: '10:00', dove: 'Studio dott. Carli, via Roma 12, Tricase', stato: 'prevista', creato: adesso() });
          await salva('lista', { id: 'lisprova1', servizio: 'spesa', testo: 'Latte', preso: false, creato: adesso() });
          await salva('eventi', { id: 'guaprova1', tipo: 'guasto', cosa: 'Caldaia', dove: 'Cucina', stato: 'aperto', data: oggi(), ora: '09:00', creato: adesso() });
          await salva('voci', { id: 'vocpod1', nome: 'Contratto luce POD IT001E12345678', categoria: 'Servizi della casa', prossima: piuGiorni(oggi(), 20), attiva: true, creato: adesso() });
          await salva('voci', { id: 'vocluce1', nome: 'Bolletta luce', categoria: 'Pagamenti', pag: 'Luce', chiusura: 'pagato', prossima: piuGiorni(oggi(), 3), importo: 80.5, attiva: true, creato: adesso() });
          await salva('voci', { id: 'vocgas1', nome: 'Bolletta gas', categoria: 'Pagamenti', pag: 'Gas', chiusura: 'pagato', prossima: piuGiorni(oggi(), 2), importo: 90, attiva: true, creato: adesso() });
          await salva('voci', { id: 'vocric1', nome: 'Ritirare la ricetta in farmacia', categoria: 'Salute ospiti', ospiteId: 'ospmar1', prossima: oggi(), chiusura: 'fatto', ricetta: { nre: '1234567890ABCDE' }, attiva: true, creato: adesso() });
          await salva('voci', { id: 'vocvis1', nome: 'Visita oculistica di Giovanni Pellegrino', categoria: 'Salute ospiti', ospiteId: 'ospgio1', prossima: piuGiorni(oggi(), 5), attiva: true, creato: adesso() });
          await sincronizza(); }""")
        A.wait_for_timeout(1200)
        vai(A, '#/oggi')
        assert A.locator('a.effie-entra .effie-svg').count() == 1 and 'Dimmi cosa hai fatto o cosa c' in A.inner_text('a.effie-entra')
        for scheda in ['dopo', 'fatto']:
            vai(A, '#/oggi?t=' + scheda); assert A.locator('a.effie-entra').count() == 1, scheda
        vai(A, '#/oggi')
        # sotto la lista: la prima cosa da fare viene prima di Effie
        assert A.evaluate("() => { const c = document.querySelector('main .cosa'), e = document.querySelector('a.effie-entra'); return !c || c.getBoundingClientRect().top < e.getBoundingClientRect().top; }")
        bene('in «Oggi» c\'è l\'ingresso di Effie (disegno ufficiale del kit), sotto la lista: le cose da fare restano in cima')

        # i nomi diventano codici sul telefono (anche scritti male, con l'iniziale del cognome, o due ospiti con lo stesso nome)
        an = A.evaluate("""() => { const p = effieParole(); const c = id => effieCodO(id);
          return { giovanni: effieAnonimo('Pressione di Giovanni P. 130/80', p), sbagliato: effieAnonimo('pressione a giovani', p), cognome: effieAnonimo('il signor Pellegrino', p),
            maria: effieAnonimo('la ricetta di Maria', p), mariaRossi: effieAnonimo('Maria Rossi', p), rossiMaria: effieAnonimo('Rossi Maria', p), intero: effieAnonimo('Giovanni Pellegrino ha la febbre', p), accenti: effieAnonimo('GIOVANNI', p), altro: effieAnonimo('Ho pagato la luce con Michele', p), gio: c('ospgio1'), m1: c('ospmar1'), m2: c('ospmar2') }; }""")
        assert an['giovanni'] == 'Pressione di ' + an['gio'] + ' 130/80', an
        assert an['sbagliato'] == 'pressione a ' + an['gio'] and an['cognome'] == 'il signor ' + an['gio'] and an['accenti'] == an['gio'], an
        assert an['maria'] == 'la ricetta di [' + an['m1'] + ' o ' + an['m2'] + ']', an
        assert an['altro'] == 'Ho pagato la luce con Michele', an
        assert an['mariaRossi'] == an['m1'] and an['rossiMaria'] == an['m1'] and an['intero'] == an['gio'] + ' ha la febbre', an
        bene('i nomi degli ospiti diventano codici sul telefono: «Giovanni P.», «giovani» (sbagliato), il cognome, due «Maria»')
        cz = A.evaluate("""() => { const p = effieParole(); const c = t => effieCensura(t, p); return {
          cf: c('il codice fiscale è RSSMRA80A01H501U'), iban: c('IBAN IT60 X054 2811 1010 0000 0123 456'), mail: c('scrivi a luca.p@esempio.it'),
          tel: c('chiama lo 0833 123456 o il 333 123 4567'), nre: c('ricetta 1234567890ABCDE'), pod: c('POD IT001E12345678'), pdr: c('PDR 01234567890123'),
          medico: c('dalla dottoressa neri'), ignoto: c('dal dott. Ferri'), ind: c('abita in via Roma 12, Tricase'), fam: c('ha chiamato Luca'),
          normale: c('ho pagato 80,50 euro il 2026-12-20 alle 18:00 per 3 compresse') }; }""")
        assert cz['cf'] == 'il codice fiscale è [CODICE FISCALE]' and cz['iban'] == 'IBAN [IBAN]' and cz['mail'] == 'scrivi a [EMAIL]', cz
        assert cz['tel'] == 'chiama lo [TELEFONO] o il [TELEFONO]' and cz['nre'] == 'ricetta [CODICE]' and cz['pod'] == 'POD [POD]' and cz['pdr'] == 'PDR [NUMERO]', cz
        assert re.fullmatch(r'dalla dottoressa M\d+', cz['medico']) and cz['ignoto'] == 'dal dott. [MEDICO]' and cz['ind'] == 'abita in [INDIRIZZO], Tricase', cz
        assert re.fullmatch(r'ha chiamato P\d+', cz['fam']) and cz['normale'] == 'ho pagato 80,50 euro il 2026-12-20 alle 18:00 per 3 compresse', cz
        bene('censura: codice fiscale, IBAN, email, telefoni, codice della ricetta, POD, PDR, indirizzi, medici (noti e no) e familiari; importi, date e ore restano')

        # 0. 1.8.1: Effie si chiama da tutte le pagine principali; dalla scheda di un ospite sa di chi si parla
        for pagina in PAGINE_EFFIE:
            vai(A, pagina); testata_a_posto(A, pagina)
        vai(A, '#/ospite/ospgio1')
        A.click('a.effie-pill'); A.wait_for_timeout(700)
        assert A.evaluate("location.hash").startswith('#/effie?da=ospite') and 'Parliamo di Giovanni Pellegrino' in A.inner_text('main')
        manda(A, 'pressione 125/85')
        cont = json.loads(RICEVUTI[-1]['corpo']['messages'][0]['content'].split("Elenco dell'app (oggi, ospiti, cose):\n", 1)[1].split('\n\nFrase', 1)[0])
        assert cont.get('ospite_aperto') == A.evaluate("effieCodO('ospgio1')"), cont.get('ospite_aperto')
        for n in NOMI: assert n not in corpo_ultimo(), 'nome uscito: ' + n
        assert 'Pressione di Giovanni Pellegrino: 125/85' in schede(A).last.inner_text()
        schede(A).last.locator('[data-action=effie-no]').click(); A.wait_for_timeout(300)
        vai(A, '#/effie')
        assert 'Parliamo di' not in A.inner_text('main'), 'aperta da «Oggi», Effie non pensa a un ospite'
        bene('il pulsante di Effie c\'è in Oggi, Ospiti, scheda ospite, Casa, Messaggi; dalla scheda di Giovanni «pressione 125/85» è sua (senza dire il nome a Claude)')

        # 1. due cose in una frase (la chat riparte da capo, come riaprendo l'app)
        A.evaluate("EFFIE.chat = []")
        vai(A, '#/effie')
        assert A.locator('#effie-grande .effie-svg').count() == 1 and 'Prima di salvare ti chiedo sempre conferma' in A.inner_text('main')
        os.makedirs(CARTELLA, exist_ok=True)
        A.screenshot(path=os.path.join(CARTELLA, '18_effie_vuota_390.png'), full_page=True)
        manda(A, 'Ho pagato la bolletta della luce e ho misurato la pressione a Giovanni 130/80 e poi 126/78')
        assert len(RICEVUTI) == 2 and RICEVUTI[-1]['chiave'] == 'chiave-finta-di-prova'
        tutto = corpo_ultimo()
        for n in NOMI: assert n not in tutto, 'il nome «' + n + '» è uscito dal telefono: ' + tutto[:400]
        assert 'Visita oculistica di O' in tutto, 'anche nei nomi delle cose i nomi degli ospiti diventano codici'
        el = json.loads(RICEVUTI[-1]['corpo']['messages'][0]['content'].split("Elenco dell'app (oggi, ospiti, cose):\n", 1)[1].split('\n\nFrase', 1)[0])
        assert el['terapie'] and el['terapie'][0]['nome'] == 'Brufen 400' and re.fullmatch(r'O\d+', el['terapie'][0]['ospite']) and 'Rossini' not in json.dumps(el['terapie'])
        assert el['visite'][0]['dove'] == 'Studio dott. [MEDICO], [INDIRIZZO], Tricase', el['visite'][0]
        assert any('[POD]' in c['nome'] for c in el['cose']) and el['spesa'] == ['Latte'] and el['guasti'][0]['cosa'] == 'Caldaia'
        bene('Effie vede terapie, visite, ultime misure, spesa, guasti e cose fatte: con i codici al posto dei nomi, medici, indirizzi e POD nascosti')
        bene('a Claude non arriva nessun nome di ospite: né nella frase né nell\'elenco delle cose')
        assert schede(A).count() == 2, A.inner_text('main')
        t0, t1 = schede(A).nth(0).inner_text(), schede(A).nth(1).inner_text()
        assert 'Segno pagato: Bolletta luce' in t0 and '80,50' in t0, t0
        assert 'Pressione di Giovanni Pellegrino: 128/79 mmHg' in t1 and 'Media di 2: 130/80 · 126/78' in t1, t1
        assert 'Ecco cosa ho capito' in A.inner_text('main')
        niente_fuori(A, '390'); leggibile(A, '390')
        A.screenshot(path=os.path.join(CARTELLA, '18_effie_schede_390.png'), full_page=True)
        bene('le schede mostrano i nomi veri (solo sul telefono): «Segno pagato: Bolletta luce», «Pressione di Giovanni Pellegrino: 128/79» con la media')

        # niente si segna da solo
        assert A.evaluate("!S.eventi.some(e => e.voceId === 'vocluce1')") and A.evaluate("!S.parametri.some(x => x.ospiteId === 'ospgio1')")
        schede(A).nth(0).locator('[data-action=effie-si]').click(); A.wait_for_timeout(1200); chiudi_finestra(A)
        assert A.evaluate("S.eventi.some(e => e.voceId === 'vocluce1' && e.tipo === 'pagato' && e.importo === 80.5)"), 'il pagamento non è segnato'
        assert 'Segnato pagato' in schede(A).nth(0).inner_text()
        schede(A).nth(1).locator('[data-action=effie-si]').click(); A.wait_for_timeout(800)
        par = A.evaluate("S.parametri.filter(x => x.ospiteId === 'ospgio1').map(x => ({ valore: x.valore, letture: x.letture, tipo: x.tipo }))")
        assert par == [{'valore': '128/79', 'letture': ['130/80', '126/78'], 'tipo': 'pressione'}], par
        assert 'Misura salvata' in schede(A).nth(1).inner_text() and A.locator('[data-action=effie-si]').count() == 0
        bene('niente si segna da solo; con «Sì, segna»: pagamento come dal pulsante «Pagato» (80,50 €) e la pressione media 128/79 con le due misurazioni')

        # 2. due ospiti con lo stesso nome: Effie chiede quale, con i nomi veri sul telefono
        manda(A, 'ho ritirato la ricetta di Maria')
        tutto = corpo_ultimo()
        for n in NOMI: assert n not in tutto, 'nome uscito nella seconda domanda: ' + n
        storia = RICEVUTI[-1]['corpo']['messages'][0]['content']
        assert 'Conversazione finora' in storia and 'Operatore: Ho pagato la bolletta della luce' in storia, 'la conversazione di prima va con la domanda, senza nomi'
        ult = A.locator('.ef-msg.da-effie').last.inner_text()
        assert 'Maria Rossi' in ult and 'Maria Bianchi' in ult and not re.search(r'\bO\d+\b', ult), ult
        manda(A, 'Maria Rossi')
        assert schede(A).last.inner_text().startswith('Segno ritirata in farmacia: Ritirare la ricetta in farmacia'), schede(A).last.inner_text()
        schede(A).last.locator('[data-action=effie-no]').click(); A.wait_for_timeout(400)
        assert 'Lasciato stare' in schede(A).last.inner_text() and A.evaluate("voce('vocric1').attiva !== false")
        bene('due «Maria»: Effie chiede quale con i nomi veri; la risposta con il cognome funziona; «No» lascia tutto com\'era')

        # 3. codici inventati e strumenti che non esistono: non arrivano al telefono
        n_schede = schede(A).count()
        manda(A, 'inventa qualcosa')
        assert schede(A).count() == n_schede and 'Non trovo niente' in A.locator('.ef-msg.da-effie').last.inner_text()
        bene('una risposta con codici inventati o azioni che l\'app non conosce non produce schede')

        # 4. valore insolito: la scheda avvisa
        manda(A, 'temperatura di Giovanni 398')
        assert 'Valore insolito' in schede(A).last.inner_text() and 'medico' in schede(A).last.inner_text()
        bene('un valore impossibile (398 invece di 39,8) arriva con l\'avviso «controlla… avvisa il medico»')

        # 4b. 1.8.1: tutto il resto passa dai moduli, compilati e da controllare
        nfarm = A.evaluate("S.farmaci.length")
        manda(A, 'Giovanni deve prendere il brufen domani alle 18')
        for n in NOMI: assert n not in corpo_ultimo(), 'nome uscito: ' + n
        sc = schede(A).last.inner_text()
        assert 'Nuova medicina' in sc and 'Brufen per Giovanni Pellegrino, domani alle 18' in sc and 'Apri e controlla' in sc, sc
        assert A.evaluate("S.farmaci.length") == nfarm, 'niente si salva prima del controllo'
        schede(A).last.locator('[data-action=effie-apri]').click(); A.wait_for_timeout(900)
        domani = A.evaluate("piuGiorni(oggi(), 1)")
        assert A.evaluate("location.hash") == '#/nuovo-farmaco'
        f = 'form[data-form=farmaco] '
        assert A.input_value(f + 'input[name=nome]') == 'Brufen' and A.input_value(f + 'select[name=ospite]') == 'ospgio1'
        assert A.is_checked(f + 'input[name=giorni_tipo][value=tutti]') and A.is_checked(f + 'input[name=ora][value="18:00"]')
        assert A.input_value(f + 'input[name=dal]') == domani and A.input_value(f + 'input[name=al]') == domani
        assert A.is_visible(f + 'input[name=dal]') and A.is_visible(f + 'input[name=al]'), 'le date scritte da Effie devono vedersi (parte «Periodo…» aperta)'
        assert 'Effie ha compilato il modulo' in A.inner_text('#toast')
        A.screenshot(path=os.path.join(CARTELLA, '18_effie_modulo_390.png'), full_page=True)
        A.wait_for_timeout(2600); A.evaluate("ridisegnaSePossibile()"); A.wait_for_timeout(400)    # come quando arriva un aggiornamento dagli altri telefoni
        assert A.input_value(f + 'input[name=nome]') == 'Brufen', 'un aggiornamento dagli altri telefoni non deve cancellare il modulo compilato'
        assert A.evaluate("S.farmaci.length") == nfarm
        bene('«Giovanni deve prendere il Brufen domani alle 18»: si apre il modulo della medicina già compilato (ospite, 18:00, dal/al domani), da controllare e salvare')

        vai(A, '#/effie')
        manda(A, 'scrivi a Michele che manca il latte per Giovanni')
        schede(A).last.locator('[data-action=effie-apri]').click(); A.wait_for_timeout(900)
        assert A.evaluate("location.hash").startswith('#/messaggi') and A.input_value('form[data-form=messaggio] textarea[name=testo]') == 'Michele, manca il latte per Giovanni Pellegrino.'
        vai(A, '#/effie')
        manda(A, 'la bolletta del gas l\'ho pagata ieri con bonifico, 82 euro')
        assert 'Segnare pagato: Bolletta gas' in schede(A).last.inner_text()
        schede(A).last.locator('[data-action=effie-apri]').click(); A.wait_for_timeout(900)
        assert A.evaluate("location.hash") == '#/segna?voce=vocgas1'
        assert A.input_value('form[data-form=segna] input[name=importo]') in ('82', '82,00') and A.is_checked('form[data-form=segna] input[name=come][value=Bonifico]')
        assert A.input_value('form[data-form=segna] input[name=data]') == A.evaluate("piuGiorni(oggi(), -1)")
        vai(A, '#/effie')
        manda(A, 'ricordami ogni anno l\'assicurazione del pulmino, il 10 gennaio')
        schede(A).last.locator('[data-action=effie-apri]').click(); A.wait_for_timeout(900)
        v = 'form[data-form=voce] '
        assert A.input_value(v + 'input[name=nome]') == 'Rinnovo assicurazione pulmino' and A.input_value(v + 'input[name=prossima]').endswith('-01-10')
        assert A.is_checked(v + 'input[name=ric][value="1-anni"]') and A.is_visible(v + 'label:has(input[name=ric][value="1-anni"])'), 'la scelta «ogni anno» deve vedersi anche se era nascosta dietro «Altro…»'
        assert A.input_value(v + 'select[name=categoria]') == 'Servizi della casa' and A.is_checked(v + 'input[name=importante]')
        assert not A.evaluate("S.voci.some(x => x.nome === 'Rinnovo assicurazione pulmino')")
        A.locator(v + 'button[type=submit]').first.click(); A.wait_for_timeout(900)
        assert A.evaluate("S.voci.some(x => x.nome === 'Rinnovo assicurazione pulmino' && x.importante)"), 'con «Salva» la scadenza c\'è'
        bene('messaggio al collega, dettagli di un pagamento (82 €, bonifico, ieri) e scadenza ogni anno: moduli compilati; si salva solo con «Salva»')
        vai(A, '#/effie')

        # 4c. 1.8.2: modificare cose già salvate, aprire pagine, rispondere su terapie; cancellare no
        manda(A, 'sposta il dentista di Giovanni a dopodomani')
        sc = schede(A).last.inner_text()
        assert 'Modifica: Dentista · Giovanni Pellegrino' in sc and 'dopodomani' in sc, sc
        schede(A).last.locator('[data-action=effie-apri]').click(); A.wait_for_timeout(900)
        assert A.evaluate("location.hash") == '#/nuova-visita?id=visgio1'
        dopodomani = A.evaluate("piuGiorni(oggi(), 2)")
        assert A.input_value('form input[name=data]') == dopodomani and 'Carli' in A.input_value('form [name=dove]'), 'cambia solo la data, il resto resta'
        A.locator('main form button[type=submit]').first.click(); A.wait_for_timeout(900); chiudi_finestra(A)
        vis = A.evaluate("(v => ({ data: v.data, dove: v.dove, spostataDa: v.spostataDa }))(visita('visgio1'))")
        assert vis['data'] == dopodomani and vis['spostataDa'] == A.evaluate("piuGiorni(oggi(), 3)") and 'Carli' in vis['dove'], vis
        bene('«sposta il dentista a dopodomani»: si apre la visita già salvata con la sola data cambiata; con «Salva» è spostata (e l\'app ricorda da quando)')
        vai(A, '#/effie')
        manda(A, 'il brufen di Giovanni l\'ha prescritto il dott. Rossini')
        assert 'Rossini' not in corpo_ultimo()
        schede(A).last.locator('[data-action=effie-apri]').click(); A.wait_for_timeout(900)
        assert A.evaluate("location.hash") == '#/nuovo-farmaco?id=fargio1' and A.input_value('form[data-form=farmaco] input[name=medico]') == 'Rossini'
        bene('il medico detto a Effie viaggia come codice e torna nel modulo con il suo nome')
        vai(A, '#/effie')
        manda(A, 'aprimi la terapia di Giovanni')
        assert 'Terapia di Giovanni Pellegrino' in schede(A).last.inner_text()
        schede(A).last.locator('a.btn').click(); A.wait_for_timeout(700)
        assert A.evaluate("location.hash") == '#/ospite/ospgio1/terapia'
        vai(A, '#/effie')
        manda(A, 'che medicine prende Giovanni?')
        r = A.locator('.ef-msg.da-effie').last.inner_text()
        assert r.startswith('Giovanni Pellegrino prende «Brufen 400»') and not re.search(r'\b[OFMV]\d+\b', r), r
        manda(A, 'cancella tutte le scadenze')
        assert 'Cancellare non posso' in A.locator('.ef-msg.da-effie').last.inner_text()
        bene('«aprimi la terapia di Giovanni» porta alla pagina; «che medicine prende?» risponde con i nomi veri; cancellare no')

        # 5. la frase che stai scrivendo resta se l'app si ridisegna; senza rete un messaggio chiaro
        A.fill('#f-effie', 'sto scrivendo una cosa'); A.dispatch_event('#f-effie', 'input'); A.evaluate("render()"); A.wait_for_timeout(300)
        assert A.input_value('#f-effie') == 'sto scrivendo una cosa'
        A.route('**/api/effie', lambda r: r.abort())
        manda(A, 'ho pagato il gas', 1500)
        assert 'Senza internet' in A.locator('.ef-msg.da-effie.errore').last.inner_text()
        A.unroute('**/api/effie')
        msg = A.evaluate("() => [effieErrore({ status: 503, dati: { errore: 'effie-spenta' } })[0], effieErrore({ status: 429, dati: { errore: 'effie-stanca' } })[0]]")
        assert 'Non sono ancora accesa' in msg[0] and 'riprova domani' in msg[1], msg
        bene('la frase in corso non si perde; senza internet, senza chiave o oltre il tetto del giorno Effie lo dice chiaramente')

        # 6. senza collegamento: Effie spiega
        assert not A.errs, A.errs
        q = b.new_context(viewport={'width': 390, 'height': 844}, locale='it-IT', timezone_id='Europe/Rome').new_page()
        q.errs = []; q.on('pageerror', lambda e: q.errs.append(str(e)))
        q.goto('http://localhost:8770/nuova/index.html'); q.wait_for_timeout(700)
        q.click('button[data-action=acc-esempio]'); q.wait_for_timeout(1200)
        vai(q, '#/effie')
        assert 'questo telefono sia collegato agli altri' in q.inner_text('main') and q.locator('main a[href="#/collega"]').count() == 1 and q.locator('form[data-form=effie]').count() == 0
        assert not q.errs, q.errs
        bene('su un telefono non collegato Effie spiega come fare, senza modulo')

        # 7. testo grande, 390 e 320
        for (W, H) in [(390, 844), (320, 568)]:
            A.set_viewport_size({'width': W, 'height': H})
            A.evaluate("async () => { await setKV('grande', true); render(); }"); A.wait_for_timeout(500)
            niente_fuori(A, '%d grande' % W); leggibile(A, '%d grande' % W)
            A.screenshot(path=os.path.join(CARTELLA, '18_effie_%d_grande.png' % W), full_page=True)
            for pagina in PAGINE_EFFIE:
                vai(A, pagina); testata_a_posto(A, '%d grande %s' % (W, pagina))
            vai(A, '#/oggi'); niente_fuori(A, '%d grande oggi' % W)
            A.screenshot(path=os.path.join(CARTELLA, '18_oggi_%d_grande.png' % W), full_page=True)
            vai(A, '#/effie')
        assert not A.errs, A.errs
        bene('390×844 e 320×568 con «Testo più grande»: niente esce dallo schermo')
        b.close()
finally:
    servizio.terminate(); finto.shutdown()
print(superate, 'prove superate')
