# Prova automatica di Kenosis (Playwright). Vedi tests/LEGGIMI.md.
# «Solo per me»: diario e cose da fare personali, chiusi con una parola segreta della persona.
# Tre telefoni sul servizio locale appena avviato: Rita (due telefoni) e Michele.
# Si controlla che Michele e il servizio non leggano niente, che il secondo telefono di Rita
# apra tutto con la parola, e che la parola si possa cambiare, chiudere e ricominciare.
import json, os, urllib.request, urllib.parse
CHROME = os.environ.get('CHROME') or None
SCHERMATE = os.environ.get('SCHERMATE', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'schermate')) + '/'
os.makedirs(SCHERMATE, exist_ok=True)
from playwright.sync_api import sync_playwright
from scelta import di_tutto
B = 'http://localhost:8770/nuova/'
SRV = 'http://127.0.0.1:8787'
CODICE = 'mirto-luna-grano-sasso-58'
SEGRETO_FARE = 'Chiamare la banca per il mutuo'
SEGRETO_DIARIO = 'Oggi mi sono sentita stanca, lo scrivo solo qui'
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
    ctx = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2, locale='it-IT', timezone_id='Europe/Rome',
                        user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1')
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(nome + ' PAGEERROR ' + str(e)))
    pg.goto(B); pg.wait_for_timeout(900)
    pg.evaluate("u => setKV('syncUrl', u)", SRV)
    return pg, errs
def pin(pg):
    pg.wait_for_selector('#f-pin2', timeout=15000)
    pg.fill('#f-pin', '1234'); pg.fill('#f-pin2', '1234'); pg.click('form[data-form=acc-pin-nuovo] [type=submit]'); pg.wait_for_timeout(1200); di_tutto(pg)
def entraConCodice(pg, nome, codice):
    pg.click('button.persona:has-text("' + nome + '")'); pg.wait_for_timeout(300)
    pg.fill('#f-codice', codice); pg.click('form[data-form=acc-collega] [type=submit]'); pg.wait_for_timeout(4000)
    dlg = pg.locator('.finestra .fin-bottoni button')
    if dlg.count(): dlg.first.click(); pg.wait_for_timeout(1000)
    pin(pg)
def vai(pg, h, ms=900):
    pg.evaluate("h => { location.hash = h; }", h); pg.wait_for_timeout(ms)
def sync(pg, ms=1500):
    pg.evaluate("sincronizza()"); pg.wait_for_timeout(ms)
def testo(pg):
    return pg.inner_text('#app')

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
    assert not stato()['pronto'], 'serve il servizio locale appena avviato'

    # --- tre telefoni: Rita crea lo spazio, Michele e il secondo telefono di Rita entrano con il codice
    A, ea = telefono(b, 'A')
    A.click('button.persona:has-text("Rita")'); A.wait_for_timeout(300)
    A.click('button:has-text("lo faccio dopo")'); A.wait_for_timeout(600)
    pin(A)
    A.evaluate("([u, c]) => collegaDispositivo(u, c, true, c)", [SRV, CODICE]); sync(A)
    M, em = telefono(b, 'M'); entraConCodice(M, 'Michele', CODICE); sync(M)
    R2, er = telefono(b, 'R2'); entraConCodice(R2, 'Rita', CODICE); sync(R2)
    bene('tre telefoni collegati', A.evaluate("!!S.kv.sync") and M.evaluate("!!S.kv.sync") and R2.evaluate("!!S.kv.sync && utente() === 'Rita'"))

    # --- Diario: «Di tutti / Solo miei»; la prima volta si sceglie la parola
    vai(A, '#/fatto')
    bene('nel Diario ci sono «Di tutti» e «Solo miei»', A.locator('a[href="#/fatto?miei=1"]').count() == 1 and 'Di tutti' in testo(A))
    A.click('a[href="#/fatto?miei=1"]'); A.wait_for_timeout(800)
    bene('la prima volta chiede di scegliere la parola', A.locator('form[data-form=mio-parola]').count() == 1)
    A.screenshot(path=SCHERMATE + 'mio_prima_volta_390.png', full_page=True)
    A.fill('#f-parola', 'corta'); A.fill('#f-parola2', 'corta'); A.click('form[data-form=mio-parola] [type=submit]'); A.wait_for_timeout(300)
    bene('parola troppo corta: errore', 'Almeno 8' in A.inner_text('#err-parola'))
    A.fill('#f-parola', 'Il cane di zia Lina'); A.fill('#f-parola2', 'il cane di zia lina!'); A.click('form[data-form=mio-parola] [type=submit]'); A.wait_for_timeout(300)
    bene('le due parole diverse: errore', 'uguale' in A.inner_text('#err-parola2'))
    A.click('form[data-form=mio-parola] label:has-text("Mostra")'); A.wait_for_timeout(150)
    bene('«Mostra quello che scrivo» fa vedere la parola', A.evaluate("document.getElementById('f-parola').type") == 'text')
    A.fill('#f-parola2', ' il cane di  ZIA lina ')   # maiuscole e spazi in più non contano
    A.click('form[data-form=mio-parola] [type=submit]'); A.wait_for_timeout(2500)
    bene('diario creato: si vedono «Le mie cose da fare» e «Il mio diario»', 'Le mie cose da fare' in testo(A) and 'Il mio diario' in testo(A))
    bene('sul telefono resta la chiave, non la parola', A.evaluate("(() => { const k = Object.values(S.kv.chiaviMie.Rita)[0].k; return k instanceof CryptoKey && k.extractable === false && !JSON.stringify(S.kv).includes('zia'); })()"))

    # --- Aggiungi → Solo per me
    vai(A, '#/aggiungi')
    bene('in Aggiungi c\'è il gruppo «Solo per me»', 'Solo per me' in testo(A) and A.locator('a[href="#/mio?genere=fare"]').count() == 1)
    A.locator('a[href="#/mio?genere=fare"]').scroll_into_view_if_needed(); A.wait_for_timeout(200)
    A.screenshot(path=SCHERMATE + 'mio_aggiungi_390.png')
    A.click('a[href="#/mio?genere=fare"]'); A.wait_for_timeout(700)
    A.fill('#f-testo', SEGRETO_FARE)
    A.click('button[data-action=data-rapida][data-g="0"]'); A.wait_for_timeout(150)
    A.screenshot(path=SCHERMATE + 'mio_cosa_da_fare_390.png', full_page=True)
    A.click('form[data-form=mio] [type=submit]'); A.wait_for_timeout(1200)
    vai(A, '#/mio?genere=diario')
    A.fill('#f-testo', SEGRETO_DIARIO); A.click('form[data-form=mio] [type=submit]'); A.wait_for_timeout(1200)
    vai(A, '#/fatto?miei=1')
    t = testo(A)
    bene('nella lista: la cosa da fare (per oggi) e la pagina', SEGRETO_FARE in t and SEGRETO_DIARIO in t and 'Per oggi' in t)
    A.screenshot(path=SCHERMATE + 'mio_lista_390.png', full_page=True)
    vai(A, '#/oggi')
    bene('in Oggi Rita vede la sua cosa da fare, con «Solo per te»', SEGRETO_FARE in testo(A) and 'Solo per te' in testo(A))
    A.screenshot(path=SCHERMATE + 'mio_oggi_390.png')
    locale = A.evaluate("async () => JSON.stringify(await DB.all('comuni'))")
    bene('anche sul telefono di Rita le pagine sono scritte chiuse', SEGRETO_FARE not in locale and SEGRETO_DIARIO not in locale and '"tipo":"mio"' in locale)

    # --- Michele: riceve i record ma non legge niente
    sync(A); sync(M, 2000)
    bene('Michele ha ricevuto i record di Rita (chiusi)', M.evaluate("S.comuni.filter(x => x.tipo === 'mio' && x.chi === 'Rita').length") == 2)
    bene('…e nel suo telefono non c\'è il testo', SEGRETO_FARE not in M.evaluate("JSON.stringify(S.comuni)") and SEGRETO_DIARIO not in M.evaluate("JSON.stringify(S.comuni)"))
    vai(M, '#/oggi'); t1 = testo(M)
    vai(M, '#/fatto'); t2 = testo(M)
    vai(M, '#/fatto?miei=1'); t3 = testo(M)
    bene('Michele non vede niente di Rita (Oggi, Diario, Solo miei)', all(SEGRETO_FARE not in x and SEGRETO_DIARIO not in x and 'mutuo' not in x for x in (t1, t2, t3)))
    bene('in «Solo miei» Michele trova il suo diario da creare', M.locator('form[data-form=mio-parola]').count() == 1)
    bene('una parola a caso non apre la chiave di Rita', M.evaluate("async () => { const p = S.comuni.find(x => x.tipo === 'parola-personale'); return await parolaGiusta(p, 'il cane di zia lina 2'); }") is None)
    bene('il servizio ha solo dati chiusi', all(SEGRETO_FARE not in (r['dati'] or '') for r in sql('SELECT dati FROM record')))

    # --- il secondo telefono di Rita: chiede la parola una volta, poi apre tutto
    sync(R2, 2000)
    vai(R2, '#/fatto?miei=1')
    bene('sul secondo telefono di Rita chiede la parola', R2.locator('form[data-form=mio-apri]').count() == 1 and SEGRETO_DIARIO not in testo(R2))
    R2.screenshot(path=SCHERMATE + 'mio_apri_390.png', full_page=True)
    R2.fill('#f-parola', 'il cane di zia rosa'); R2.click('form[data-form=mio-apri] [type=submit]'); R2.wait_for_timeout(2000)
    bene('parola sbagliata: non si apre', 'Non è la parola giusta' in R2.inner_text('#err-parola'))
    R2.fill('#f-parola', 'Il cane di zia Lina'); R2.click('form[data-form=mio-apri] [type=submit]'); R2.wait_for_timeout(2500)
    bene('parola giusta: si vedono le cose di Rita', SEGRETO_FARE in testo(R2) and SEGRETO_DIARIO in testo(R2))

    # --- fatta da Oggi; poi si vede tra le «Fatte»
    vai(A, '#/oggi')
    A.click('.cosa.mio button[data-action=mio-fatta]'); A.wait_for_timeout(900)
    bene('segnata come fatta: sparisce da Oggi', SEGRETO_FARE not in testo(A))
    vai(A, '#/fatto?miei=1')
    bene('…e sta tra le «Fatte (1)»', 'Fatte (1)' in testo(A))

    # --- cambiare la parola: sull'altro telefono la richiede
    vai(A, '#/mio-parola')
    A.fill('#f-vecchia', 'non è questa'); A.fill('#f-parola', 'pane caldo al mattino'); A.fill('#f-parola2', 'pane caldo al mattino')
    A.click('form[data-form=mio-cambia] [type=submit]'); A.wait_for_timeout(2500)
    bene('cambio con la parola vecchia sbagliata: errore', 'Non è la parola di adesso' in A.inner_text('#err-vecchia'))
    A.fill('#f-vecchia', 'il cane di zia lina'); A.click('form[data-form=mio-cambia] [type=submit]'); A.wait_for_timeout(5000)
    bene('parola cambiata: le pagine si aprono ancora', SEGRETO_DIARIO in testo(A) and A.evaluate("mieiChiusi()") == 0)
    sync(A); sync(R2, 2000); vai(R2, '#/oggi'); vai(R2, '#/fatto?miei=1')
    bene('sul secondo telefono ora chiede la parola nuova', R2.locator('form[data-form=mio-apri]').count() == 1)
    R2.fill('#f-parola', 'il cane di zia lina'); R2.click('form[data-form=mio-apri] [type=submit]'); R2.wait_for_timeout(2000)
    bene('la parola vecchia non apre più', R2.locator('form[data-form=mio-apri]').count() == 1)
    R2.fill('#f-parola', 'Pane caldo al mattino'); R2.click('form[data-form=mio-apri] [type=submit]'); R2.wait_for_timeout(2500)
    bene('la parola nuova apre, e la cosa risulta fatta', SEGRETO_DIARIO in testo(R2) and 'Fatte (1)' in testo(R2))

    # --- chiudi a chiave su questo telefono
    A.click('button[data-action=mio-chiudi]'); A.wait_for_timeout(800)
    bene('«Chiudi a chiave»: richiede la parola e non mostra niente', A.locator('form[data-form=mio-apri]').count() == 1 and SEGRETO_DIARIO not in testo(A))
    vai(A, '#/mio?genere=diario')
    bene('chiuso: anche la pagina nuova chiede prima la parola', A.locator('form[data-form=mio-apri]').count() == 1)

    # --- 320 × 568: la lista e la prima volta si leggono
    P, ep = telefono(b, 'P', 320, 568); entraConCodice(P, 'Vincenzo', CODICE); sync(P)
    vai(P, '#/fatto?miei=1')
    bene('a 320: la prima volta non esce dallo schermo', P.evaluate("document.documentElement.scrollWidth") <= 320)
    P.screenshot(path=SCHERMATE + 'mio_prima_volta_320.png', full_page=True)
    R2.set_viewport_size({'width': 320, 'height': 568}); vai(R2, '#/fatto?miei=1')
    bene('a 320: la lista non esce dallo schermo', R2.evaluate("document.documentElement.scrollWidth") <= 320)
    R2.screenshot(path=SCHERMATE + 'mio_lista_320.png', full_page=True)

    # --- ho dimenticato la parola (sul secondo telefono, che è chiuso): si sceglie una parola nuova,
    # le pagine di prima NON si cancellano, e gli altri telefoni di Rita continuano come prima
    R2.set_viewport_size({'width': 390, 'height': 844})
    R2.click('button[data-action=mio-chiudi]'); R2.wait_for_timeout(800)
    R2.click('details.altre summary:has-text("dimenticato")'); R2.wait_for_timeout(200)
    R2.click('a:has-text("Scegli una parola nuova")'); R2.wait_for_timeout(800)
    bene('«Scegli una parola nuova» avvisa che le pagine di prima restano', R2.locator('form[data-form=mio-parola]').count() == 1 and 'restano chiuse' in testo(R2))
    R2.fill('#f-parola', 'rondine sul balcone'); R2.fill('#f-parola2', 'rondine sul balcone')
    R2.click('form[data-form=mio-parola] [type=submit]'); R2.wait_for_timeout(2500)
    bene('parola nuova: le pagine di prima ci sono ancora, chiuse', 'pagine chiuse con un' in testo(R2) and R2.evaluate("S.comuni.filter(x => x.tipo === 'mio' && x.chi === 'Rita').length") == 2)
    R2.screenshot(path=SCHERMATE + 'mio_chiuse_390.png', full_page=True)
    vai(R2, '#/mio?genere=diario'); R2.fill('#f-testo', 'Pagina con la parola nuova'); R2.click('form[data-form=mio] [type=submit]'); R2.wait_for_timeout(1200)
    sync(R2); sync(A, 2000); vai(A, '#/fatto?miei=1')
    A.fill('#f-parola', 'pane caldo al mattino'); A.click('form[data-form=mio-apri] [type=submit]'); A.wait_for_timeout(2500)
    bene('il primo telefono apre ancora le sue pagine con la sua parola', SEGRETO_DIARIO in testo(A))
    bene('…e scrive ancora con la sua (la parola nuova dell\'altro telefono non gli toglie niente)', A.evaluate("parolaAttiva() && chiaveDi(parolaAttiva().id) && miei().length") == 2)
    # sul secondo telefono torna in mente la parola di prima: le pagine si riaprono
    vai(R2, '#/fatto?miei=1')
    R2.click('details.altre summary:has-text("pagine chiuse")'); R2.wait_for_timeout(200)
    R2.fill('details.altre #f-parola', 'Pane caldo al mattino'); R2.click('details.altre form[data-form=mio-apri] [type=submit]'); R2.wait_for_timeout(2500)
    t = testo(R2)
    bene('ricordata la parola di prima: si vede tutto (anche la pagina nuova)', SEGRETO_DIARIO in t and 'Pagina con la parola nuova' in t and 'pagine chiuse con un' not in t)

    # --- Michele non può più cancellare le pagine di Rita «dimenticando la parola» al posto suo:
    # sul suo telefono entra come Rita, sceglie una parola nuova, ma le pagine di Rita restano e lei le legge
    M.evaluate("async () => { const a = accesso(); await setKV('accesso', Object.assign({}, a, { chi: 'Rita', pin: Object.assign({}, a.pin, { Rita: await nuovoPin('1234') }) })); await setKV('utente', 'Rita'); render(); }")
    M.wait_for_timeout(500); vai(M, '#/fatto?miei=1')
    if M.locator('form[data-form=mio-apri]').count():
        M.click('details.altre summary:has-text("dimenticato")'); M.wait_for_timeout(200); M.click('a:has-text("Scegli una parola nuova")'); M.wait_for_timeout(800)
    M.fill('#f-parola', 'parola di michele per rita'); M.fill('#f-parola2', 'parola di michele per rita'); M.click('form[data-form=mio-parola] [type=submit]'); M.wait_for_timeout(2500)
    bene('«Michele come Rita» non legge le pagine di Rita', SEGRETO_DIARIO not in testo(M))
    sync(M); sync(A, 2000); vai(A, '#/oggi'); vai(A, '#/fatto?miei=1')
    bene('…e le pagine di Rita restano, e lei le legge ancora', SEGRETO_DIARIO in testo(A) and A.evaluate("S.comuni.filter(x => x.tipo === 'mio' && x.chi === 'Rita').length") >= 3)

    # --- due telefoni della stessa persona senza rete: tutti e due creano il diario con la stessa parola.
    # Poi, con la rete, niente si perde: la pagina dell'altro telefono si apre scrivendo la parola.
    V1, ev1 = telefono(b, 'V1'); entraConCodice(V1, 'Vincenzo', CODICE); sync(V1)
    V2, ev2 = telefono(b, 'V2'); entraConCodice(V2, 'Vincenzo', CODICE); sync(V2)
    V2.context.set_offline(True)
    for (pg, scritta) in [(V1, 'Pagina scritta sul primo'), (V2, 'Pagina scritta sul secondo')]:
        vai(pg, '#/fatto?miei=1')
        pg.fill('#f-parola', 'mare di san gregorio'); pg.fill('#f-parola2', 'mare di san gregorio'); pg.click('form[data-form=mio-parola] [type=submit]'); pg.wait_for_timeout(2500)
        vai(pg, '#/mio?genere=diario'); pg.fill('#f-testo', scritta); pg.click('form[data-form=mio] [type=submit]'); pg.wait_for_timeout(1200)
        if pg is V1: sync(V1)
    V2.context.set_offline(False); sync(V2, 2000); sync(V1, 2000); vai(V1, '#/oggi'); vai(V1, '#/fatto?miei=1')
    bene('due diari creati senza rete: sul primo telefono la pagina dell\'altro è «chiusa con un\'altra parola»', 'Pagina scritta sul primo' in testo(V1) and 'pagina chiusa con un' in testo(V1))
    V1.click('details.altre summary:has-text("pagina chiusa")'); V1.wait_for_timeout(200)
    V1.fill('details.altre #f-parola', 'mare di san gregorio'); V1.click('details.altre form[data-form=mio-apri] [type=submit]'); V1.wait_for_timeout(2500)
    bene('…scritta la stessa parola, si vedono tutte e due', 'Pagina scritta sul primo' in testo(V1) and 'Pagina scritta sul secondo' in testo(V1))

    errori = ea + em + er + ep + ev1 + ev2
    bene('nessun errore nelle pagine', not errori)
    b.close()
print(len(ok), 'prove superate')
