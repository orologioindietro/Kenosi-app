# Prova automatica di Kenosis (Playwright). Vedi tests/LEGGIMI.md.
# 1.6 — una prova per ogni cosa cambiata nella 1.6 (avvisi, copie, cancellazioni, blocco, medicine, cambio turno,
# Scadenze, piccole cose, «Importante»). Vuole il sito su 8770 e il servizio locale appena avviato.
# python tests/prova_16.py
import json, os, sys, time
from playwright.sync_api import sync_playwright
from scelta import di_tutto
CHROME = os.environ.get('CHROME') or None
B = 'http://localhost:8770/nuova/'; SRV = 'http://127.0.0.1:8787'
UA = 'Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Mobile Safari/537.36'
ok = 0
errori = []

def bene(msg):
    global ok
    ok += 1
    print('ok', msg)

def pagina(b, w=390, h=844, permessi=None):
    ctx = b.new_context(viewport={'width': w, 'height': h}, locale='it-IT', timezone_id='Europe/Rome', user_agent=UA)
    if permessi:
        ctx.grant_permissions(permessi)
        # Chromium senza finestra dice sempre «denied»: si fa finta che il telefono abbia dato il permesso
        if 'notifications' in permessi:
            ctx.add_init_script("Object.defineProperty(Notification, 'permission', { get: () => 'granted' }); Notification.requestPermission = async () => 'granted';")
    pg = ctx.new_page()
    pg.on('pageerror', lambda e: errori.append('PAGEERROR ' + str(e)))
    return pg

def esempio(pg, ora=None):
    if ora:   # l'orologio del telefono, ora di Roma: «2026-12-04 10:30» (un venerdì mattina, come le schermate)
        import datetime
        from zoneinfo import ZoneInfo
        pg.clock.set_system_time(datetime.datetime.strptime(ora, '%Y-%m-%d %H:%M').replace(tzinfo=ZoneInfo('Europe/Rome')))
    pg.goto(B); pg.wait_for_timeout(900)
    pg.click('button[data-action=acc-esempio]'); pg.wait_for_timeout(1500)

def vai(pg, h, attesa=500):
    pg.evaluate("h => { location.hash = h; }", h); pg.wait_for_timeout(attesa)

def testo(pg):
    return pg.inner_text('#app')

def collegato(b, nome, codice, permessi=None):
    pg = pagina(b, permessi=permessi); cdp = pg.context.new_cdp_session(pg)
    cdp.send('WebAuthn.enable')
    cdp.send('WebAuthn.addVirtualAuthenticator', {'options': {'protocol': 'ctap2', 'transport': 'internal', 'hasResidentKey': True,
             'hasUserVerification': True, 'isUserVerified': True, 'automaticPresenceSimulation': True}})
    pg.goto(B); pg.wait_for_timeout(900); pg.evaluate("u => setKV('syncUrl', u)", SRV)
    pg.click('button.persona:has-text("' + nome + '")'); pg.wait_for_timeout(300)
    pg.click('button:has-text("lo faccio dopo")'); pg.wait_for_timeout(600)
    pg.click('button[data-action=acc-crea]'); pg.wait_for_timeout(900); di_tutto(pg)
    pg.evaluate("([u, c]) => collegaDispositivo(u, c, true, c)", [SRV, codice]); pg.evaluate("sincronizza()"); pg.wait_for_timeout(1500)
    return pg

CODICE = 'prova-sedici-sole-mare-16'
TEL = {}
def rita(b):
    # un telefono collegato al servizio locale, con Rita protetta da Face ID (finto): lo usano più prove
    if 'rita' not in TEL: TEL['rita'] = collegato(b, 'Rita', CODICE, permessi=['notifications'])
    return TEL['rita']

def finestra(pg):
    return pg.inner_text('.finestra') if pg.locator('.finestra').count() else ''

def bottone(pg, t):
    pg.click('.finestra .fin-bottoni button:has-text("' + t + '")'); pg.wait_for_timeout(500)

def prova_avvisi(b):
    # Il permesso c'è, ma il servizio non ha l'indirizzo del telefono (com'era il telefono mx4ilkq…):
    # in Oggi una riga «Avvisi spenti», e la pagina Avvisi non dice più «Tutto a posto».
    pg = rita(b); vai(pg, '#/oggi')
    pg.evaluate("() => { SY.push = false; render(); }"); pg.wait_for_timeout(400)
    s = pg.locator('[data-striscia=avvisi]')
    assert s.count() == 1, 'in Oggi manca la riga degli avvisi spenti'
    assert 'Avvisi spenti' in s.inner_text()
    alta = s.bounding_box()['height']
    assert alta < 60, 'la riga degli avvisi deve stare su una riga: alta %d px' % alta
    s.click(); pg.wait_for_timeout(2500)
    t = testo(pg)
    assert 'non ha l\'indirizzo di questo telefono' in t, t[:400]
    assert 'Tutto a posto' not in t
    assert pg.locator('button[data-action=attiva-notifiche]:has-text("Sistema gli avvisi")').count() == 1
    bene('avvisi: riga in Oggi, pagina sincera e «Sistema gli avvisi» quando il servizio non ha l\'indirizzo')
    pg.evaluate("() => { SY.push = null; }")

def prova_blocco(b):
    # Rita è protetta su questo telefono. Chi lo trova sbloccato non può più entrare come Michele con «Cambia persona»
    # e crearsi una protezione nuova: servono il codice della comunità o lo sblocco di Rita.
    pg = rita(b); vai(pg, '#/impostazioni', 700)
    pg.click('button[data-action=acc-cambia]'); pg.wait_for_timeout(600)
    pg.click('button.persona:has-text("Michele")'); pg.wait_for_timeout(600)
    assert 'Serve un permesso' in finestra(pg), 'manca la richiesta del permesso: ' + testo(pg)[:200]
    pg.fill('#fin-campo', 'codice-sbagliato-99'); bottone(pg, 'Continua')
    assert 'Proteggi Kenosis' not in testo(pg) and pg.locator('button[data-action=acc-crea]').count() == 0, 'con il codice sbagliato non deve andare avanti'
    pg.click('button.persona:has-text("Michele")'); pg.wait_for_timeout(600)
    pg.fill('#fin-campo', CODICE.replace('-', ' ')); bottone(pg, 'Continua'); pg.wait_for_timeout(600)
    assert pg.locator('button[data-action=acc-crea]').count() == 1, 'con il codice giusto (anche con gli spazi) si crea la protezione di Michele'
    bene('blocco: «Cambia persona» chiede il codice della comunità (sbagliato: niente; giusto: avanti)')
    # dalla protezione di Michele si può tornare indietro; e lo sblocco di chi è già protetto fa andare avanti
    pg.click('button[data-action=acc-cambia]'); pg.wait_for_timeout(500)
    pg.click('button.persona:has-text("Michele")'); pg.wait_for_timeout(600)
    assert 'Serve un permesso' in finestra(pg)
    bottone(pg, 'Sblocca come Rita'); pg.wait_for_timeout(1500)
    assert pg.locator('button[data-action=acc-crea]').count() == 1, 'lo sblocco di Rita fa andare avanti'
    bene('blocco: «Indietro» dalla protezione e «Sblocca come Rita» funzionano')
    # si torna dentro come Rita
    pg.evaluate("() => entra('Rita')"); pg.wait_for_timeout(800)

def prova_dato_senza_rete(b):
    # «Pagato» senza internet avvisava che non si può controllare i colleghi; «Dato» no (rischio di dose doppia).
    pg = rita(b)
    pg.evaluate("async () => { if (!S.farmaci.length) await caricaEsempio(); }"); pg.wait_for_timeout(800)
    # una dose di oggi ancora da segnare (i dati di esempio segnano già quelle passate: la prova
    # non deve dipendere dall'ora in cui gira)
    f = pg.evaluate("() => { for (const x of S.farmaci) { if (x.eliminato || x.bisogno) continue; for (const o of x.orari || []) if (!trova('somministrazioni', smId(x, oggi(), o))) return { id: x.id, ora: o }; } return null; }")
    assert f, 'nei dati di esempio manca una dose di oggi ancora da segnare'
    prima = pg.evaluate("S.somministrazioni.length")
    pg.context.set_offline(True)
    pg.evaluate("([id, ora]) => { azioni.dato({ dataset: { f: id, d: oggi(), ora } }); }", [f['id'], f['ora']]); pg.wait_for_timeout(1200)
    assert 'Senza internet' in finestra(pg), 'manca l\'avviso «Senza internet»: ' + finestra(pg)
    bottone(pg, 'No, chiedo prima')
    assert pg.evaluate("S.somministrazioni.length") == prima, 'annullando non si segna niente'
    pg.context.set_offline(False); pg.wait_for_timeout(300)
    bene('«Dato» senza internet avvisa che non si possono controllare i colleghi')

def prova_cancella_da_qui(b):
    # «Cancella i dati solo da questo telefono» si ferma se ci sono modifiche non ancora partite (prima si perdevano)
    pg = rita(b)
    pg.evaluate("async () => { const c = conn(); TEL_URL = c.url; c.url = 'http://127.0.0.1:9'; await setKV('sync', c); await salva('eventi', { id: uid(), tipo: 'nota', testo: 'Nota non ancora partita', data: oggi(), ora: oraAdesso(), creato: adesso() }); }")
    vai(pg, '#/impostazioni', 700)
    pg.evaluate("() => document.querySelectorAll('details').forEach(d => d.open = true)")
    btn = pg.locator('button[data-action=cancella-tutto]')
    assert 'solo da questo telefono' in btn.inner_text(), btn.inner_text()
    btn.click(); pg.wait_for_timeout(6000)
    assert pg.locator('.finestra').count() == 0, 'con modifiche non partite non deve nemmeno chiedere: ' + finestra(pg)
    assert 'non è ancora partita' in pg.inner_text('#toast'), pg.inner_text('#toast')
    assert pg.evaluate("collegato() && S.eventi.some(e => e.testo === 'Nota non ancora partita')"), 'i dati restano'
    pg.evaluate("async () => { const c = conn(); c.url = TEL_URL; await setKV('sync', c); }")
    bene('«Cancella i dati solo da questo telefono» si ferma con modifiche non partite')

def prova_copie(b):
    # Di serie la copia chiusa; si apre anche con il codice scritto con gli spazi; il ripristino dice quante cose
    # spariscono, vuole RIPRISTINA e prima salva una copia di adesso.
    pg = pagina(b); esempio(pg)
    pg.evaluate("() => setKV('syncCodice', 'mare-sole-pino-16')")
    vai(pg, '#/impostazioni', 700)
    pg.evaluate("() => document.querySelectorAll('details').forEach(d => d.open = true)")
    assert 'Salva una copia chiusa' in pg.inner_text('button[data-action=esporta]')
    assert pg.locator('button[data-action=esporta-aperta]').count() == 1
    with pg.expect_download() as dl:
        pg.click('button[data-action=esporta]')
    pg.wait_for_timeout(500); bottone(pg, 'Sì, c\'è')
    f = dl.value; percorso = f.path()
    j = json.loads(open(percorso, encoding='utf-8').read())
    nome_ospite = pg.evaluate("S.ospiti[0].nome")
    assert f.suggested_filename.startswith('kenosis-copia-chiusa-') and j.get('formato') == 'copia-chiusa' and nome_ospite not in open(percorso, encoding='utf-8').read()
    bene('copia: di serie è chiusa con il codice (nessun dato leggibile nel file)')
    pg.evaluate("async () => { await salva('voci', { id: 'vocedopo1', nome: 'Cosa aggiunta dopo la copia', categoria: 'Altro', prossima: oggi(), attiva: true, creato: adesso() }); }")
    # sullo stesso telefono la copia chiusa si apre da sola (il telefono conosce il codice): niente richiesta del codice
    pg.set_input_files('input[name=importa]', percorso); pg.wait_for_timeout(1500)
    assert 'Ripristinare la copia' in finestra(pg), 'sullo stesso telefono la copia si apre senza chiedere il codice: ' + finestra(pg)
    bottone(pg, 'No, lascia stare')
    # una copia fatta con il codice di un altro momento: lo chiede, e va bene anche scritto con gli spazi
    pg.evaluate("() => setKV('syncCodice', 'altro-codice-di-oggi-99')")
    pg.set_input_files('input[name=importa]', percorso); pg.wait_for_timeout(800)
    pg.fill('#fin-campo', 'mare sole pino 16'); bottone(pg, 'Apri la copia'); pg.wait_for_timeout(1500)
    t = finestra(pg)
    assert 'Ripristinare la copia' in t, 'con gli spazi la copia si deve aprire: ' + t
    assert 'sparirà' in t and 'RIPRISTINA' in t, t
    pg.fill('#fin-campo', 'si'); bottone(pg, 'ripristina')
    assert 'Scrivi RIPRISTINA' in finestra(pg), 'senza la parola giusta non si ripristina'
    pg.fill('#fin-campo', 'ripristina')
    with pg.expect_download() as dl2:
        bottone(pg, 'ripristina')
    pg.wait_for_timeout(600)
    assert dl2.value.suggested_filename.startswith('kenosis-prima-del-ripristino-')
    bottone(pg, 'Sì, c\'è'); pg.wait_for_timeout(1500)
    assert pg.evaluate("!voce('vocedopo1')"), 'dopo il ripristino la cosa aggiunta dopo la copia non c\'è più'
    bene('copia: codice con gli spazi, ripristino con RIPRISTINA e copia di adesso prima')
    pg.context.close()

def prova_consegne(b):
    pg = pagina(b); esempio(pg)
    vai(pg, '#/consegne', 700)
    t = testo(pg)
    assert 'puoi lasciare solo il riepilogo' not in t
    assert 'Scrivi le cose che il riepilogo non sa' in t
    bene('consegne: niente invito a lasciare solo il riepilogo')
    pg.context.close()

def prova_oggi(b):
    # Adesso: prima le medicine, i messaggi in fondo; il ritardo è un quadratino rosso pieno con l'ora in bianco;
    # a 320 px con il testo grande la prima medicina in ritardo sta nella prima schermata.
    pg = pagina(b); esempio(pg, '2026-12-04 10:30')
    righe = pg.locator('main .cosa').all_inner_texts()
    i_med = next((i for i, r in enumerate(righe) if r.startswith('8:00') or 'Medicine delle' in r), -1)
    i_msg = next((i for i, r in enumerate(righe) if 'ha scritto' in r or 'messaggi nuovi' in r or 'messaggio nuovo' in r), -1)
    assert i_med == 0, 'la prima riga di Adesso deve essere la medicina in ritardo: ' + str(righe[:3])
    assert i_msg == -1 or i_msg == len(righe) - 1, 'i messaggi vanno in fondo: ' + str(i_msg) + ' di ' + str(len(righe))
    c = pg.evaluate("() => { const e = document.querySelector('.cosa.rust .cosa-ora'); const s = getComputedStyle(e); return [s.backgroundColor, s.color]; }")
    assert c == ['rgb(163, 61, 21)', 'rgb(255, 255, 255)'], c
    bene('Oggi: medicine in cima, messaggi in fondo, quadratino del ritardo rosso pieno con l\'ora in bianco')
    pg.context.close()
    pg = pagina(b, 320, 568); esempio(pg, '2026-12-04 10:30')
    pg.evaluate("async () => { await setKV('grande', true); render(); }"); pg.wait_for_timeout(500)
    r = pg.locator('main .cosa').first.bounding_box(); barra = pg.locator('nav.bottom').bounding_box()
    assert r['y'] + r['height'] <= barra['y'], 'a 320 px con testo grande la prima medicina deve stare sopra la barra: %s %s' % (r, barra)
    assert 'Medicine delle' in pg.locator('main .cosa').first.inner_text()
    bene('Oggi a 320 px con testo grande: la medicina in ritardo è nella prima schermata')
    pg.context.close()

def prova_terapia(b):
    # Una terapia cambiata si vede per 7 giorni nel giro e nelle medicine dell'ospite, e finisce nel riepilogo.
    pg = pagina(b); esempio(pg, '2026-12-04 10:30')
    f = pg.evaluate("""async () => {
      const f = S.farmaci.find(x => !x.eliminato && x.giorni !== 'bisogno' && (x.orari || []).includes('08:00'));
      f.storia = (f.storia || []).concat([{ fino: oggi(), versioneDa: f.creato, qta: 2, unita: f.unita, orari: f.orari, giorni: f.giorni, dose: null }]);
      f.versioneDa = new Date(Date.now() - 3600 * 1000).toISOString();
      await salva('farmaci', f); return { id: f.id, ospite: f.ospiteId, nome: f.nome };
    }""")
    vai(pg, '#/giro/2026-12-04/0800', 700)
    t = testo(pg)
    assert 'Cambiata il 4 dic: prima 2 compresse, ora 1 compressa' in t, t[:600]
    colore = pg.evaluate("getComputedStyle(document.querySelector('.dose .cambio-ter')).color")
    assert colore == 'rgb(111, 75, 0)', 'nel giro la riga deve essere ambra: ' + colore
    vai(pg, '#/ospite/' + f['ospite'] + '/terapia', 700)
    assert 'Cambiata il 4 dic' in testo(pg)
    rie = pg.evaluate("riepilogoTurno()")
    assert 'Terapie cambiate' in rie and f['nome'] in rie, rie
    pg.evaluate("async id => { const f = farmaco(id); f.versioneDa = new Date(Date.now() - 8 * 864e5).toISOString(); await salva('farmaci', f); }", f['id'])
    vai(pg, '#/giro/2026-12-04/0800', 700)
    assert 'Cambiata il' not in testo(pg), 'dopo 7 giorni la riga sparisce'
    bene('terapia cambiata: si vede per 7 giorni nel giro e nell\'ospite, ed è nel riepilogo')
    pg.context.close()

def prova_riepilogo(b):
    pg = pagina(b); esempio(pg, '2026-12-04 10:30')
    pg.evaluate("""async () => { const o = S.ospiti[0];
      await salva('visite', { id: uid(), ospiteId: o.id, tipo: 'Prelievo del sangue', stato: 'prevista', data: piuGiorni(oggi(), 1), ora: '08:00', note: 'a digiuno dalla mezzanotte', creato: adesso() }); }""")
    rie = pg.evaluate("riepilogoTurno()")
    for pezzo in ['Giorni prima, senza esito', 'Note del turno', 'Domani', 'A DIGIUNO']:
        assert pezzo in rie, pezzo + ' manca nel riepilogo:\n' + rie
    bene('riepilogo di fine turno: giorni prima senza esito, note del turno, domani con A DIGIUNO')
    pg.context.close()

def prova_scadenze(b):
    pg = pagina(b); esempio(pg, '2026-12-04 10:30')
    vai(pg, '#/scadenze', 700)
    schede = pg.locator('nav.segm a').all_inner_texts()
    assert [x.split()[0] if x.startswith('Posta') else x for x in schede] == ['Da pagare', 'Da fare', 'Posta'], schede
    assert 'Dalla mail' not in testo(pg)
    assert pg.locator('a[href="#/scadenze?vista=fatte"]').count() == 2 and 'Già pagati e fatti' in testo(pg), 'in alto e in fondo'
    n = pg.evaluate("coseArrivi().filter(c => c.href && c.href.indexOf('#/arrivo/') === 0).length")
    assert (pg.inner_text('nav.segm i.n-posta').strip() if n else '') == (str(n) if n else ''), n
    bene('Scadenze: Da pagare · Da fare · Posta, niente riga «Dalla mail», «Già pagati e fatti ›» in fondo')
    vai(pg, '#/mail', 800)
    assert pg.evaluate("location.hash") == '#/scadenze?vista=posta' and 'Da controllare' in testo(pg)
    if n > 1: assert pg.locator('main .sotto-titolo').count() >= 1, 'la posta è raggruppata per mittente'
    manca = pg.evaluate("(coseArrivi().find(c => /^Non è arrivata la bolletta/.test(c.titolo)) || {}).href || ''")
    if manca:
        vai(pg, manca, 700)
        assert 'Non trovato' not in testo(pg), '«Non è arrivata la bolletta» non deve portare a «Non trovato»: ' + manca
    vai(pg, '#/scadenze?vista=fatte', 700)
    assert pg.inner_text('h1') == 'Già pagati e fatti'
    vai(pg, '#/prossimi', 700)
    assert pg.evaluate("location.hash") == '#/oggi?t=dopo'
    bene('indirizzi vecchi: #/mail → Posta, #/scadenze?vista=fatte → Già pagati e fatti, #/prossimi → Più tardi')
    pg.context.close()
    pg = pagina(b, 320, 568); esempio(pg, '2026-12-04 10:30')
    pg.evaluate("async () => { await setKV('grande', true); }"); vai(pg, '#/scadenze', 700)
    r = pg.locator('main .cosa').first.bounding_box(); barra = pg.locator('nav.bottom').bounding_box()
    assert r['y'] + r['height'] <= barra['y'], 'a 320 px con testo grande si deve vedere una scadenza intera: %s %s' % (r, barra)
    bene('Scadenze a 320 px con testo grande: una scadenza intera nella prima schermata')
    pg.context.close()

def prova_piccole(b):
    # «Altro» scritto al posto del tondo; «Annulla pagato»; Casa senza «Modifica» in alto; la data del pagamento una volta
    # sola; a 320 px con il testo grande niente esce dallo schermo (Oggi, Lavanderia) e la barra non taglia le parole.
    pg = pagina(b); esempio(pg, '2026-12-04 10:30')
    altro = pg.locator('header.oggi-testa a.altro')
    assert altro.count() == 1 and altro.inner_text().strip() == 'Altro' and altro.get_attribute('href') == '#/impostazioni'
    assert pg.locator('.icon-btn.iniziale').count() == 0, 'il tondo con l\'iniziale non c\'è più'
    luce = pg.evaluate("S.voci.find(v => ePagamento(v) && v.attiva !== false && !v.domiciliato && v.prossima < oggi()).id")
    pg.click('button[data-action=paga-veloce][data-id="%s"]' % luce); pg.wait_for_timeout(1500)
    if pg.locator('.finestra').count(): pg.click('.finestra .fin-bottoni button.btn-primary, .finestra .fin-bottoni button:has-text("Sì")'); pg.wait_for_timeout(1200)
    assert pg.inner_text('#toast-b').strip() == 'Annulla pagato', pg.inner_text('#toast-b')
    bene('«Altro» scritto al posto del tondo; dopo «Pagato» il messaggio dice «Annulla pagato»')
    vai(pg, '#/casa', 600)
    assert pg.locator('header a[href="#/casa?modifica=1"]').count() == 0, 'in Casa niente «Modifica» in alto'
    vai(pg, '#/impostazioni', 600); pg.evaluate("() => document.querySelectorAll('details').forEach(d => d.open = true)")
    assert pg.locator('a[href="#/casa?modifica=1"]').count() == 1, '«Cambia i riquadri» resta in Impostazioni'
    tel = pg.evaluate("S.voci.find(v => ePagamento(v) && v.attiva !== false && v.prossima >= oggi()).id")
    vai(pg, '#/voce/' + tel, 600)
    assert 'Scadenza:' not in pg.inner_text('.hero'), pg.inner_text('.hero')
    bene('Casa senza «Modifica» in alto (resta in Impostazioni); nel pagamento la data compare una volta')
    pg.context.close()
    pg = pagina(b, 320, 568); esempio(pg, '2026-12-04 10:30')
    pg.evaluate("async () => { await setKV('grande', true); render(); }"); pg.wait_for_timeout(500)
    agg = pg.locator('header.oggi-testa a.pill.pieno').bounding_box()
    assert agg['x'] + agg['width'] <= 320, 'a 320 px con testo grande «Aggiungi» esce dallo schermo: %s' % agg
    for h in ['#/oggi', '#/scadenze', '#/lavanderia', '#/casa']:
        vai(pg, h, 600)
        largo = pg.evaluate("document.scrollingElement.scrollWidth")
        assert largo <= 320, '%s è più largo dello schermo: %d px' % (h, largo)
    vai(pg, '#/servizio/srvlavanderia', 700)
    strette = pg.evaluate("[...document.querySelectorAll('.row')].filter(r => r.querySelector(':scope > .cosa-az')).map(r => Math.round(r.querySelector('.row-main').getBoundingClientRect().width))")
    assert strette and min(strette) >= 150, 'nelle righe della Lavanderia il testo deve avere quasi tutta la riga (prima 90 px): %s' % strette
    tagliate = pg.evaluate("[...document.querySelectorAll('nav.bottom a span, nav.bottom a b, nav.bottom a')].filter(e => e.children.length === 0 && e.scrollWidth > e.clientWidth + 1).map(e => e.textContent)")
    assert not tagliate, 'parole tagliate nella barra: %s' % tagliate
    bene('a 320 px con il testo grande: niente esce dallo schermo e la barra non taglia le parole')
    pg.context.close()

def prova_importante(b):
    # Una cosa «Importante» da fare tra 5 giorni compare già in Oggi, con la parola, finché non è fatta.
    pg = pagina(b); esempio(pg, '2026-12-04 10:30')
    vai(pg, '#/nuova-voce', 700)
    pg.fill('#f-nome', 'Documento importantissimo per la ASL')
    pg.evaluate("() => { const i = document.querySelector('#f-prossima'); i.value = piuGiorni(oggi(), 5); i.dispatchEvent(new Event('input', { bubbles: true })); }")
    pg.check('input[name=importante]')
    pg.click('form[data-form=voce] button[type=submit]'); pg.wait_for_timeout(1200)
    v = pg.evaluate("S.voci.find(x => x.nome === 'Documento importantissimo per la ASL')")
    assert v and v.get('importante') is True, v
    vai(pg, '#/oggi', 700)
    righe = pg.locator('main .cosa').all_inner_texts()
    riga = next((r for r in righe if 'Documento importantissimo' in r), None)
    assert riga and 'Importante' in riga, righe
    # sotto le medicine: prima di lei c'è la medicina in ritardo, e prima di tutte le altre cose
    i = righe.index(riga); assert i >= 1 and ('Medicine' in righe[0] or '8:00' in righe[0]), righe[:4]
    i_luce = next((k for k, r in enumerate(righe) if 'Scaduto da' in r), None)
    assert i_luce is None or i_luce < i, 'una cosa già scaduta viene prima delle «Importante»: ' + str(righe[:6])
    vai(pg, '#/oggi?t=dopo', 600)
    assert 'Documento importantissimo' not in testo(pg), 'in Più tardi non si ripete'
    vai(pg, '#/oggi', 600)
    pg.click('button[data-action=fatto-veloce][data-id="%s"]' % v['id']); pg.wait_for_timeout(1200)
    if pg.locator('.finestra').count(): pg.click('.finestra .fin-bottoni button.btn-primary'); pg.wait_for_timeout(1000)
    vai(pg, '#/oggi', 600)
    assert 'Documento importantissimo' not in testo(pg), 'fatta, sparisce da Oggi'
    bene('«Importante»: in Oggi già 5 giorni prima, sotto le medicine, con la parola; fatta, sparisce')
    pg.context.close()

PROVE = [prova_avvisi, prova_blocco, prova_dato_senza_rete, prova_cancella_da_qui, prova_consegne, prova_copie, prova_oggi, prova_terapia, prova_riepilogo, prova_scadenze, prova_piccole, prova_importante]

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
    solo = sys.argv[1].split(',') if len(sys.argv) > 1 else None
    for f in PROVE:
        if solo and f.__name__.replace('prova_', '') not in solo: continue
        f(b)
    b.close()
if errori:
    print('\n'.join(errori)); sys.exit(1)
print(ok, 'prove superate')
