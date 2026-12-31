# Prova automatica di Kenosis (Playwright). Vedi tests/LEGGIMI.md.
# «Cancella tutti i dati»: ultima copia chiusa con il codice, parola CANCELLA, PIN, servizio vuoto,
# questo telefono vuoto, l'altro telefono si svuota da solo, e si può ripartire con un codice nuovo.
# Va fatta per ultima, con il servizio locale appena avviato (cancella tutto quello che c'è).
import json, os, urllib.request, urllib.parse
CHROME = os.environ.get('CHROME') or None
SCHERMATE = os.environ.get('SCHERMATE', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'schermate')) + '/'
os.makedirs(SCHERMATE, exist_ok=True)
from playwright.sync_api import sync_playwright
from scelta import di_tutto
B = 'http://localhost:8770/nuova/'
SRV = 'http://127.0.0.1:8787'
CODICE = 'fico-vento-sale-luna-63'
ok = []
def sql(q):
    return json.loads(urllib.request.urlopen('http://127.0.0.1:8788/' + urllib.parse.quote(q)).read())
def stato():
    return json.loads(urllib.request.urlopen(SRV + '/api/stato').read())
def bene(cosa, condizione):
    print(('ok   ' if condizione else 'NO   ') + cosa)
    assert condizione, cosa
    ok.append(cosa)

def telefono(b, nome, w=390, h=844):
    ctx = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2, locale='it-IT', timezone_id='Europe/Rome', accept_downloads=True,
                        user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1')
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(nome + ' PAGEERROR ' + str(e)))
    pg.goto(B); pg.wait_for_timeout(900)
    pg.evaluate("u => setKV('syncUrl', u)", SRV)
    return pg, errs

# Senza Face ID (come un telefono che non lo permette): si protegge con un PIN, come farebbe la persona.
def pin(pg):
    pg.wait_for_selector('#f-pin2', timeout=15000)
    pg.fill('#f-pin', '1234'); pg.fill('#f-pin2', '1234'); pg.click('form[data-form=acc-pin-nuovo] [type=submit]'); pg.wait_for_timeout(1200); di_tutto(pg)
def entra(pg, nome):
    pg.click('button.persona:has-text("' + nome + '")'); pg.wait_for_timeout(300)
    pg.click('button:has-text("lo faccio dopo")'); pg.wait_for_timeout(600)
    pin(pg)
def entraConCodice(pg, nome, codice):
    pg.click('button.persona:has-text("' + nome + '")'); pg.wait_for_timeout(300)
    pg.fill('#f-codice', codice); pg.click('form[data-form=acc-collega] [type=submit]'); pg.wait_for_timeout(4000)
    dlg = pg.locator('.finestra .fin-bottoni button')
    if dlg.count(): dlg.first.click(); pg.wait_for_timeout(1000)
    pin(pg)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
    assert not stato()['pronto'], 'serve il servizio locale appena avviato'

    # --- Rita crea lo spazio e mette qualcosa; Michele entra con il codice
    A, ea = telefono(b, 'A')
    entra(A, 'Rita')
    r = A.evaluate("([u, c]) => collegaDispositivo(u, c, true, c)", [SRV, CODICE])
    A.evaluate("""async () => { await salva('voci', { id: 'vocazz01', nome: 'Affitto di prova', categoria: 'Pagamenti', pag: 'Affitto', prossima: oggi(), importo: 400, attiva: true, creato: adesso() });
      await salva('messaggi', { id: uid(), tipo: 'msg', da: 'Rita', testo: 'Messaggio di prova', quando: new Date().toISOString(), creato: adesso() }); await sincronizza(); }""")
    A.wait_for_timeout(1200)
    bene('sul servizio ci sono i dati', sql('SELECT COUNT(*) n FROM record')[0]['n'] >= 2)

    M, em = telefono(b, 'B')
    entraConCodice(M, 'Michele', CODICE)
    M.evaluate("sincronizza()"); M.wait_for_timeout(1500)
    bene('Michele vede l\'affitto', M.evaluate("!!voce('vocazz01')"))


    # --- Collegamenti: la voce «Cancella tutti i dati» c'è, in fondo
    A.evaluate("location.hash = '#/collegamenti'"); A.wait_for_timeout(1200)
    bene('in Collegamenti c\'è «Cancella tutti i dati» (e dice «Chiede il PIN»)', A.locator('a[href="#/azzera"]').count() == 1 and 'Chiede il PIN' in A.inner_text('a[href="#/azzera"]'))
    A.locator('a[href="#/azzera"]').scroll_into_view_if_needed(); A.wait_for_timeout(300)
    A.screenshot(path=SCHERMATE + 'azzera_collegamenti_390.png')
    A.click('a[href="#/azzera"]'); A.wait_for_timeout(800)
    A.screenshot(path=SCHERMATE + 'azzera_390.png', full_page=True)
    bene('il primo tocco salva la copia', 'Prima salva' in A.inner_text('#azzera-vai'))

    # scegliendo «Nessuna copia» il pulsante cambia subito; poi si torna a «sì»
    A.click('form[data-form=azzera] label:has-text("Nessuna copia")'); A.wait_for_timeout(200)
    bene('con «Nessuna copia» il pulsante dice «Conferma con il PIN e cancella»', 'Conferma con il PIN e cancella' in A.inner_text('#azzera-vai'))
    A.click('form[data-form=azzera] label:has-text("Salva un")'); A.wait_for_timeout(200)

    # --- l'ultima copia: si scarica (in Chrome senza «Condividi»), è chiusa, si riapre solo con il codice
    with A.expect_download() as dl:
        A.click('#azzera-vai')
    A.wait_for_timeout(600)
    A.click('.finestra .fin-bottoni button:has-text("Sì, c\'è")'); A.wait_for_timeout(900)
    f = dl.value
    bene('il file si chiama kenosis-ultima-copia-…', f.suggested_filename.startswith('kenosis-ultima-copia-'))
    testo = open(f.path(), encoding='utf-8').read()
    j = json.loads(testo)
    bene('la copia è chiusa (niente testo in chiaro)', j.get('formato') == 'copia-chiusa' and 'Affitto di prova' not in testo and 'Messaggio di prova' not in testo)
    dentro = A.evaluate("async ([j, c]) => { const d = await apriCopia(j, c); return { voci: d.voci.map(v => v.nome), msg: d.messaggi.map(m => m.testo) }; }", [j, CODICE])
    bene('con il codice si riapre e ci sono i dati', 'Affitto di prova' in dentro['voci'] and 'Messaggio di prova' in dentro['msg'])
    sbagliato = A.evaluate("async j => { try { await apriCopia(j, 'codice-sbagliato-00'); return 'aperta'; } catch (e) { return 'chiusa'; } }", j)
    bene('con un codice sbagliato non si apre', sbagliato == 'chiusa')
    bene('dopo la copia: banner verde e pulsante «Conferma… e cancella»', A.locator('.banner.green, .banner:has-text("Ultima copia salvata")').count() >= 1 and 'e cancella' in A.inner_text('#azzera-vai'))
    A.screenshot(path=SCHERMATE + 'azzera_dopo_copia_390.png', full_page=True)

    # --- senza la parola giusta non si cancella niente
    A.fill('#f-parola', 'cancello'); A.click('#azzera-vai'); A.wait_for_timeout(500)
    bene('parola sbagliata: errore e nessuna richiesta del PIN', 'CANCELLA' in A.inner_text('#err-parola') and A.locator('.finestra').count() == 0)
    # PIN sbagliato: niente
    A.fill('#f-parola', 'cancella'); A.click('#azzera-vai'); A.wait_for_timeout(500)
    A.fill('#fin-campo', '9999'); A.click('.finestra .fin-bottoni button:has-text("Continua")'); A.wait_for_timeout(2500)
    bene('PIN sbagliato: il servizio ha ancora i dati', sql('SELECT COUNT(*) n FROM record')[0]['n'] >= 2 and stato()['pronto'])
    # (Michele ha l'orologio avanti di 10 minuti: conta l'ora del servizio, si svuoterà lo stesso)
    bene('Michele ha l\'ora del servizio dell\'ultimo collegamento', bool(M.evaluate("conn().oraServizio")))
    M.evaluate("async () => { const c = conn(); c.ultimaSync = new Date(Date.now() + 600000).toISOString(); c.collegatoIl = c.ultimaSync; await setKV('sync', c); }")
    # PIN giusto: si cancella
    A.click('#azzera-vai'); A.wait_for_timeout(500)
    A.fill('#fin-campo', '1234'); A.click('.finestra .fin-bottoni button:has-text("Continua")')
    A.wait_for_selector('button.persona', timeout=20000); A.wait_for_timeout(800)
    s = stato()
    bene('servizio vuoto: niente codice, niente dati, segnato «azzerato»', not s['pronto'] and s.get('azzerato') and sql('SELECT COUNT(*) n FROM record')[0]['n'] == 0 and sql('SELECT COUNT(*) n FROM dispositivo')[0]['n'] == 0)
    bene('telefono di Rita vuoto (niente collegamento, niente dati, niente accesso)', A.evaluate("!S.kv.sync && !S.kv.syncCodice && !(S.kv.accesso && S.kv.accesso.chi) && S.voci.length === 0 && S.messaggi.length === 0"))
    bene('Rita vede «Tutti i dati sono stati cancellati»', 'Tutti i dati sono stati cancellati' in A.inner_text('main'))
    A.screenshot(path=SCHERMATE + 'azzera_fatto_rita_390.png')

    # --- il telefono di Michele: al prossimo giro il servizio dice «codice non valido» e si svuota da solo,
    # anche se il suo orologio va avanti di 10 minuti (conta l'ora del servizio)
    M.evaluate("conn() && sincronizza()")
    M.wait_for_selector('button.persona', timeout=20000); M.wait_for_timeout(800)
    bene('telefono di Michele vuoto', M.evaluate("!S.kv.sync && S.voci.length === 0 && S.messaggi.length === 0"))
    bene('Michele vede «Un collega ha cancellato tutti i dati»', 'Un collega ha cancellato tutti i dati' in M.inner_text('main'))
    M.screenshot(path=SCHERMATE + 'azzera_fatto_michele_390.png')

    # --- si riparte: Rita crea un codice nuovo; un telefono collegato DOPO la cancellazione non si svuota
    NUOVO = 'pino-onda-miele-tufo-28'
    entra(A, 'Rita')
    r = A.evaluate("([u, c]) => collegaDispositivo(u, c, true, c)", [SRV, NUOVO])
    A.evaluate("sincronizza()"); A.wait_for_timeout(1200)
    bene('si riparte con un codice nuovo', stato()['pronto'] and A.evaluate("!!S.kv.sync && S.voci.length === 0"))
    # anche con l'orologio del telefono indietro di un'ora: conta l'ora del servizio dell'ultimo collegamento
    A.evaluate("async () => { const c = conn(); c.ultimaSync = new Date(Date.now() - 3600000).toISOString(); c.collegatoIl = c.ultimaSync; await setKV('sync', c); azzeratoControllato = 0; await controllaAzzerato(); }"); A.wait_for_timeout(1000)
    bene('il telefono ricollegato dopo la cancellazione non si svuota di nuovo (anche con l\'orologio indietro)', A.evaluate("!!S.kv.sync && S.kv.sync.oraServizio > " + json.dumps(s['azzerato'])))

    # --- 320 × 568: la pagina si legge e il pulsante non esce dallo schermo
    P, ep = telefono(b, 'P', 320, 568)
    entraConCodice(P, 'Michele', NUOVO)
    P.evaluate("location.hash = '#/azzera'"); P.wait_for_timeout(800)
    largo = P.evaluate("document.documentElement.scrollWidth")
    bene('a 320 nessuna riga esce dallo schermo', largo <= 320)
    P.screenshot(path=SCHERMATE + 'azzera_320.png', full_page=True)

    errori = ea + em + ep
    bene('nessun errore nelle pagine', not errori)
    b.close()
print(len(ok), 'prove superate')
