#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Prova automatica di Kenosis 1.9: ognuno sceglie di cosa si occupa (subito dopo il nome), vede le sue cose e quelle
# degli altri, può dire «Faccio io» una volta o per sempre; un account si può togliere e rimettere.
# Vedi tests/LEGGIMI.md. Serve il servizio locale appena avviato (l'ultima parte usa due telefoni).
import os, json, datetime, urllib.request
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright
from scelta import di_tutto

CHROME = os.environ.get('CHROME') or None
URL = 'http://localhost:8770/nuova/index.html'
SRV = 'http://127.0.0.1:8787'
QUI = os.path.dirname(os.path.abspath(__file__))
ADESSO = datetime.datetime(2026, 12, 17, 16, 5, tzinfo=ZoneInfo('Europe/Rome'))
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1')
CARTELLA = os.path.join(QUI, 'schermate')
os.makedirs(CARTELLA, exist_ok=True)
superate = 0
def bene(t):
    global superate
    superate += 1
    print('ok', t, flush=True)

def telefono(b, W=390, H=844, orologio=True):
    ctx = b.new_context(viewport={'width': W, 'height': H}, locale='it-IT', timezone_id='Europe/Rome', user_agent=UA)
    pg = ctx.new_page()
    if orologio: pg.clock.set_system_time(ADESSO)
    pg.add_init_script("Object.defineProperty(navigator, 'standalone', { get: () => true });")
    pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    pg.on('console', lambda m: pg.errs.append(m.text) if m.type == 'error' and ('TypeError' in m.text or 'ReferenceError' in m.text) else None)
    pg.goto(URL); pg.wait_for_selector('#app main, #app header'); pg.wait_for_timeout(600)
    return pg

def esempio(b, W=390, H=844, grande=False):
    pg = telefono(b, W, H)
    pg.click('button[data-action=acc-esempio]')
    pg.wait_for_function("() => location.hash.startsWith('#/oggi') && document.querySelector('h1')", timeout=20000)
    pg.wait_for_timeout(900)
    pg.evaluate("async () => { for (const v of proposte().slice(3)) { v.proposta = false; v.scartata = true; v.attiva = false; await salva('voci', v); } dopoModifica(); render(); }")
    if grande: pg.evaluate("async () => { await setKV('grande', true); render(); }"); pg.wait_for_timeout(300)
    return pg

def vai(pg, h, attesa=450):
    pg.evaluate("h => { if (location.hash === h) render(); else location.hash = h; }", h); pg.wait_for_timeout(attesa)
def testo(pg): return pg.inner_text('#app')
def come(pg, nome, cose=None):
    # chi usa il telefono; cose = None: non ha ancora scelto; 'tutto' oppure l'elenco delle voci
    pg.evaluate("""async ([n, c]) => { const r = recCompiti(n); if (!c && r) await togli('persone', r.id); if (c) await salvaCompiti(n, c === 'tutto', c === 'tutto' ? [] : c);
      await setKV('utente', n); await setKV('accesso', Object.assign({}, accesso(), { chi: n })); render(); }""", [nome, cose]); pg.wait_for_timeout(300)
def scegli(pg, nome, cose):
    pg.evaluate("async ([n, c]) => { await salvaCompiti(n, c === 'tutto', c === 'tutto' ? [] : c); render(); }", [nome, cose]); pg.wait_for_timeout(200)
def dialogo(pg): return pg.inner_text('.finestra') if pg.locator('.finestra').count() else ''
def premi(pg, t): pg.click('.finestra .fin-bottoni button:has-text("' + t + '")'); pg.wait_for_timeout(500)
def titoli(pg): return [x.strip() for x in pg.locator('main .cosa .row-title').all_inner_texts()]
def niente_fuori(pg, cosa):
    largo = pg.evaluate("""() => { const w = document.documentElement.clientWidth; const f = [...document.querySelectorAll('#app *')].filter(e => { const r = e.getBoundingClientRect();
      return r.width && r.right > w + 1 && !e.closest('.seg, .conv'); }); return document.documentElement.scrollWidth > innerWidth ? ['pagina'] : f.slice(0, 3).map(e => e.tagName + '.' + e.className); }""")
    assert not largo, cosa + ': esce dallo schermo ' + str(largo)
    piccoli = pg.evaluate("""() => [...document.querySelectorAll('#app button, #app a')].filter(e => { const r = e.getBoundingClientRect(); return r.width && r.height && r.height < 40 && e.closest('.oc-tue, .compiti, .oc-inter, .persona, .oc-io, .oc-altre'); }).map(e => e.textContent.trim().slice(0, 30) + ' ' + Math.round(e.getBoundingClientRect().height))""")
    assert not piccoli, cosa + ': pulsanti troppo piccoli ' + str(piccoli)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])

    # ------------------------------------------------ 1) la scelta, subito dopo il nome
    pg = telefono(b)
    assert pg.locator('button.persona').count() == 3 and 'Togli un account' in testo(pg)
    pg.click('button.persona[data-nome="Rita"]'); pg.wait_for_timeout(300)
    pg.click('button:has-text("lo faccio dopo")'); pg.wait_for_timeout(500)
    pg.click('[data-action=acc-senza]'); pg.wait_for_timeout(500)
    t = testo(pg); assert 'Ciao, Rita' in t and pg.inner_text('h1') == 'Di cosa ti occupi?' and not pg.locator('nav.bottom').count(), t
    assert pg.locator('.oc-scelta.si').inner_text().startswith('Di tutto') and not pg.locator('.oc-riga').count()
    pg.click('[data-action=compiti-salva]'); pg.wait_for_timeout(500)
    assert pg.inner_text('h1') == 'Oggi' and pg.evaluate("faTutto('Rita') && !parziale()") and not pg.locator('.oc-tue').count()
    pg.reload(); pg.wait_for_timeout(900); assert pg.inner_text('h1') == 'Oggi', 'la scelta si fa una volta sola'
    pg.evaluate("azioni['acc-cambia']()"); pg.wait_for_timeout(400); assert 'Chi sei?' in testo(pg)
    assert not pg.errs, pg.errs; pg.context.close()
    bene('dopo il nome compare «Di cosa ti occupi?», già su «Di tutto»; un tocco su «Entra» e l\'app è quella di sempre; non lo richiede più')

    pg = esempio(b)
    prima = pg.evaluate("() => { const c = coseDiOggi(); return [c.adesso, c.dopo].map(l => l.map(x => x.titolo)); }")
    assert pg.evaluate("() => { const c = coseDiOggi(parziale()); return [c.adesso, c.dopo].map(l => l.map(x => x.titolo)); }") == prima and not pg.locator('.oc-tue').count()
    pg.evaluate("async () => { const r = recCompiti('Vincenzo'); await togli('persone', r.id); location.hash = '#/scadenze?vista=fare'; }"); pg.wait_for_timeout(500)
    assert pg.inner_text('h1') == 'Di cosa ti occupi?'; di_tutto(pg); assert pg.inner_text('h1') == 'Scadenze' and 'vista=fare' in pg.evaluate('location.hash')
    bene('chi fa tutto vede la stessa Oggi di prima; chi stava aprendo una pagina ci arriva dopo la scelta')

    scegli(pg, 'Michele', ['gua', 'usc', 'pul'])
    come(pg, 'Rita'); pg.click('[data-action=compiti-modo][data-v=poche]'); pg.wait_for_timeout(200)
    assert pg.locator('.oc-riga').count() == 8
    pg.click('[data-action=compiti-salva]'); pg.wait_for_timeout(200); assert 'almeno una cosa' in pg.inner_text('#err-compiti')
    righe = pg.locator('.oc-riga').all_inner_texts(); assert any('Guasti' in r and 'Michele e Vincenzo' in r for r in righe) and any('Medicine' in r and 'Vincenzo' in r and 'Michele' not in r for r in righe), righe
    pg.click('[data-action=compiti-voce][data-k=pag]'); pg.click('[data-action=compiti-voce][data-k=spesa]'); pg.wait_for_timeout(200)
    assert pg.locator('.oc-riga[aria-checked=true]').count() == 2 and 'Anche Vincenzo' in pg.inner_text('.oc-riga[data-k=pag]')
    assert pg.evaluate("document.activeElement.dataset.k") == 'spesa', 'il fuoco resta sulla casella'
    pg.click('[data-action=compiti-salva]'); pg.wait_for_timeout(500)
    bene('«Solo di alcune cose»: otto voci, accanto chi le fa già; senza sceglierne una non si entra')

    # ------------------------------------------------ 2) Oggi, Scadenze e Casa con le proprie cose
    vai(pg, '#/oggi'); t = testo(pg)
    assert 'Le tue cose: Pagamenti e spesa' in t.replace('\n', ' ') and 'Luce — Enel' in t and '3 cose da comprare' in t, t
    assert 'Pressione' not in t and 'Ordinare le medicine' not in t and t.count('Urgente: la vedono tutti') == 2, t
    assert 'Cosa fanno gli altri' in t and 'Pulizie, guasti e uscite' in t and 'Di tutto' in t
    vai(pg, '#/oggi?t=dopo'); t = testo(pg); assert 'Cardiologo' in t and 'accompagna Rita' in t and 'Esami del sangue' not in t and 'INPS' not in t and 'Portare fuori' not in t, t
    bene('Oggi: le sue cose, quelle assegnate a lei e le medicine in ritardo («Urgente: la vedono tutti»); le altre no')
    vai(pg, '#/scadenze?vista=fare'); t = testo(pg); assert 'Rinnovo esenzione' in t and 'se ne occupa Rita' in t and 'Vedi anche quelle degli altri' in t and 'estintori' not in t, t
    pg.click('.oc-inter'); pg.wait_for_timeout(400); t = testo(pg); assert 'estintori' in t and 'Vedi solo le tue' in t
    pg.click('.segm a:has-text("Da pagare")'); pg.wait_for_timeout(300); assert 'tutti=1' in pg.evaluate('location.hash')
    scegli(pg, 'Rita', ['pul']); vai(pg, '#/scadenze'); assert pg.locator('.segm a.on').inner_text().strip() == 'Da fare', 'chi non paga parte da «Da fare»'
    scegli(pg, 'Rita', ['pag', 'spesa'])
    vai(pg, '#/casa'); t = testo(pg); assert pg.locator('.tiles .riq').count() == 2 and 'Lavanderia' in t and 'Michele e Vincenzo · 2 bucati da finire' in t, t
    pg.click('.group a:has-text("Guasti")'); pg.wait_for_timeout(400); assert 'Perde il rubinetto' in testo(pg), 'le cose degli altri si aprono lo stesso'
    vai(pg, '#/casa?modifica=1'); assert pg.locator('.tile.mod').count() == 8
    bene('Scadenze e Casa: prima le sue, quelle degli altri a un tocco (e si aprono lo stesso)')

    # quello che nessuno ha scelto lo vedono tutti; una cosa senza voce anche
    scegli(pg, 'Vincenzo', ['med']); vai(pg, '#/oggi'); t = testo(pg); assert 'Pressione' in t, 'nessuno si occupa di visite: la vede anche Rita'
    vai(pg, '#/compiti'); assert 'Per ora nessuno: la vedono tutti' in pg.inner_text('.oc-riga[data-k=doc]')
    pg.evaluate("async () => { await salva('voci', { id: 'vocesenza', nome: 'Cosa senza voce', categoria: 'Altro', prossima: oggi(), attiva: true, chiusura: 'fatto', responsabile: 'Entrambi', creato: adesso() }); await salva('voci', { id: 'vocedimichele', nome: 'Cosa di Michele', categoria: 'Altro', prossima: oggi(), attiva: true, chiusura: 'fatto', responsabile: 'Michele', creato: adesso() }); }")
    vai(pg, '#/oggi'); t = testo(pg); assert 'Cosa senza voce' in t and 'Cosa di Michele' not in t.split('Cosa fanno gli altri')[0], t
    scegli(pg, 'Vincenzo', 'tutto'); vai(pg, '#/oggi'); assert 'Pressione' not in testo(pg).split('Cosa fanno gli altri')[0]
    pg.evaluate("async () => { await togli('voci', 'vocesenza'); await togli('voci', 'vocedimichele'); }")
    bene('una voce che nessuno ha scelto la vedono tutti: niente resta scoperto')

    r = pg.evaluate("""async () => { const c = recCompiti('Vincenzo'); await togli('persone', c.id); const senza = faTutto('Vincenzo'); await salva('comuni', { id: 'telprova1', tipo: 'telefono', dispositivo: 'x', chi: 'Vincenzo' }); const con = faTutto('Vincenzo'); await togli('comuni', 'telprova1'); await salva('persone', c); return [senza, con]; }""")
    assert r == [False, True], 'chi non ha scelto conta solo se ha un telefono collegato'
    # di chi è ogni cosa: le voci dell'app nel posto giusto
    r = pg.evaluate("""() => { const v = o => areeVoce(Object.assign({ chiusura: 'fatto' }, o)).join(' '); return [v({ chiusura: 'pagato' }), v({ auto: { tipo: 'pec' }, proposta: true }), v({ auto: { tipo: 'mail' }, proposta: true }), v({ auto: { tipo: 'fattura' }, proposta: true }),
      v({ categoria: 'Autorizzazioni e certificati', servizio: 'srvmanutenzioni' }), v({ categoria: 'Servizi della casa', servizio: 'srvpulizie' }), v({ tipo: 'misura', categoria: 'Salute ospiti' }), v({ categoria: 'Altro' })]; }""")
    assert r == ['pag', 'pag doc', 'med vis', 'pag', 'gua doc', 'pul', 'vis', ''], r
    bene('ogni cosa finisce nella voce giusta (pagamenti, PEC, mail dei medici, certificati, misure)')

    # ------------------------------------------------ 3) cosa fanno gli altri, «Faccio io»
    vai(pg, '#/altri'); t = testo(pg)
    assert 'Si occupa di: pulizie, guasti e uscite' in t and 'Si occupa di tutto' in t and 'Perde il rubinetto' in t and 'Luce — Enel' not in t and 'Cardiologo' not in t, t
    assert t.index('Medicine delle 8:00') < t.index('Pressione'), 'prima le medicine in ritardo'
    assert 'asciugamani' in t.lower(), 'cosa ha già fatto Michele oggi'
    pg.click('[data-action=faccio-io][data-k^="guasto|"]'); pg.wait_for_timeout(300); t = dialogo(pg)
    assert 'Lo fai tu?' in t and 'Adesso se ne occupa Michele' in t and 'Solo questa volta' in t and 'aggiungi «Guasti»' in t, t
    premi(pg, 'Solo questa volta'); vai(pg, '#/oggi'); t = testo(pg).split('Cosa fanno gli altri')[0]; assert 'Guasto: Perde il rubinetto' in t and 'te ne occupi tu' in t, t
    come(pg, 'Michele', ['gua', 'usc', 'pul']); vai(pg, '#/oggi'); assert 'se ne occupa Rita' in testo(pg)
    vai(pg, '#/casa'); pg.click('.tiles a:has-text("Guasti")'); pg.wait_for_timeout(300); assert 'se ne occupa Rita' in testo(pg)
    come(pg, 'Rita', ['pag', 'spesa'])
    bene('«Cosa fanno gli altri»: per persona, cosa resta e cosa è già fatto; «Solo questa volta» e lo vedono tutti e due')

    for k, dove in [('med|', "() => coseDiOggi(true).dopo.concat(coseDiOggi(true).adesso).some(c => c.medicine && /te ne occupi tu/.test(c.meta))"), ('rif|', "() => coseDiOggi(true).dopo.some(c => /Portare fuori/.test(c.titolo) && /te ne occupi tu/.test(c.meta))"),
                    ('lav|', "() => coseDiOggi(true).adesso.some(c => c.titolo === 'Lavanderia')"), ('ord|', "() => coseDiOggi(true).adesso.some(c => c.titolo === 'Ordinare le medicine')"),
                    ('uscita|', "() => trasportiPrevisti()[0].accompagna === 'Rita'"), ('visita|', "() => visitePreviste().filter(v => v.accompagna === 'Rita').length === 2"), ('voce|', "() => attive().some(v => /Pressione/.test(v.nome) && v.incarico.chi === 'Rita')")]:
        vai(pg, '#/altri'); b1 = pg.locator('[data-action=faccio-io][data-k^="' + k + '"]').last if k == 'med|' else pg.locator('[data-action=faccio-io][data-k^="' + k + '"]').first
        b1.click(); pg.wait_for_timeout(250); premi(pg, 'Solo questa volta'); assert pg.evaluate(dove), k
    n = pg.evaluate("S.comuni.filter(x => x.tipo === 'presa').length"); assert n == 4 and pg.evaluate("S.comuni.filter(x => x.tipo === 'presa').every(x => /^[a-z0-9]{6,40}$/i.test(x.id))")
    pg.click('#toast button'); pg.wait_for_timeout(400); assert not pg.evaluate("attive().some(v => /Pressione/.test(v.nome) && v.incarico)"), '«Annulla» rimette tutto com\'era'
    bene('«Faccio io» va per medicine, rifiuti, lavanderia, farmacia, uscite, visite e scadenze; «Annulla» torna indietro')

    vai(pg, '#/altri'); pg.click('[data-action=faccio-io][data-k^="voce|"]'); pg.wait_for_timeout(250); premi(pg, 'Solo questa volta')
    vai(pg, '#/oggi'); assert 'Pressione' in testo(pg)
    pg.evaluate("async () => { const v = attive().find(x => /Pressione/.test(x.nome)); v.tipo = null; await salva('voci', v); await azioni['fatto-veloce']({ dataset: { id: v.id } }); }"); pg.wait_for_timeout(300)
    assert pg.evaluate("(() => { const v = attive().find(x => /Pressione/.test(x.nome)); return v.prossima > oggi() && !v.incarico; })()"), 'fatta: la volta dopo non è più sua'
    pg.evaluate("async () => { const v = S.voci.find(x => /estintori/.test(x.nome)); v.prossima = oggi(); await salva('voci', v); }")
    vai(pg, '#/altri'); r = pg.locator('.cosa:has-text("estintori") [data-action=faccio-io]'); k = r.get_attribute('data-k'); r.click(); pg.wait_for_timeout(250); assert 'Sempre' in dialogo(pg)
    premi(pg, 'Sempre'); assert pg.evaluate("areeDi('Rita').join(' ')") in ('pag spesa gua', 'pag spesa doc') and 'adesso è anche tua' in pg.inner_text('#toast')
    pg.click('#toast button'); pg.wait_for_timeout(300); assert pg.evaluate("areeDi('Rita').join(' ')") == 'pag spesa'
    vai(pg, '#/altri'); pg.evaluate("async k => { const v = voce(k.split('|')[1]); v.attiva = false; await salva('voci', v); }", k); pg.locator('.cosa:has-text("estintori") [data-action=faccio-io]').click(); pg.wait_for_timeout(300)
    assert not dialogo(pg) and 'Nel frattempo è stata fatta' in pg.inner_text('#toast')
    bene('una volta fatta, la prossima torna di chi era; «Sempre» aggiunge la voce; se intanto l\'ha fatta un altro lo dice')

    # ------------------------------------------------ 4) «Cosa vuoi fare tu?», con le caselle
    vai(pg, '#/oggi'); pg.click('a[href="#/faccio-io"]'); pg.wait_for_timeout(400); t = testo(pg)
    assert pg.inner_text('h1') == 'Cosa vuoi fare tu?' and 'Solo questa volta' in t and 'Sempre' in t and 'Scrivi un\'altra cosa' in t, t
    segnate = pg.locator('[data-action=fare-una][aria-checked=true]').count(); assert segnate >= 4, segnate
    pg.click('[data-action=fare-salva]'); pg.wait_for_timeout(200); assert 'almeno una cosa' in pg.inner_text('#err-fare')
    pg.click('[data-action=fare-una][data-k^="guasto|"]'); pg.wait_for_timeout(150); assert pg.inner_text('[data-action=fare-salva]').strip() == 'Salva', 'tolgo una cosa che avevo preso'
    pg.click('[data-action=fare-sempre][data-k=usc]'); pg.wait_for_timeout(150); pg.click('[data-action=fare-salva]'); pg.wait_for_timeout(600)
    assert pg.evaluate("areeDi('Rita').join(' ')") == 'pag spesa usc' and pg.evaluate("guastiAperti()[0].incarico") is None and pg.inner_text('h1') == 'Oggi' and '2 cose cambiate' in pg.inner_text('#toast')
    vai(pg, '#/faccio-io'); libera = pg.locator('[data-action=fare-una][aria-checked=false]').first; libera.click(); pg.wait_for_timeout(150); assert 'Aggiungi 1 cosa alle mie' in pg.inner_text('[data-action=fare-salva]')
    pg.click('a[href*="mia=1"]'); pg.wait_for_timeout(400); assert pg.evaluate("document.querySelector('input[name=responsabile]:checked').value") == 'Rita'
    pg.fill('#f-nome', 'Comprare le lampadine'); pg.click('form[data-form=voce] [type=submit]'); pg.wait_for_timeout(500); vai(pg, '#/oggi'); assert 'Comprare le lampadine' in testo(pg)
    come(pg, 'Michele', ['gua']); vai(pg, '#/oggi'); assert 'lampadine' not in testo(pg).split('Cosa fanno gli altri')[0]; vai(pg, '#/altri'); assert 'Comprare le lampadine' in testo(pg) and 'Assegnata a Rita' in testo(pg)
    come(pg, 'Vincenzo', 'tutto'); vai(pg, '#/altri'); t = testo(pg); assert 'Rita' in t and 'Michele' in t and 'Comprare le lampadine' in t, t
    vai(pg, '#/faccio-io'); assert 'Ti occupi già di tutto' in testo(pg)
    vai(pg, '#/impostazioni'); t = testo(pg); assert 'Di cosa ti occupi?' in t and 'Cambia account' in t; pg.click('a[href="#/compiti"]'); pg.wait_for_timeout(300); assert pg.locator('nav.bottom').count() == 1
    bene('«Cosa vuoi fare tu?»: caselle per una volta, per sempre e una cosa scritta da sé; si può anche lasciare una cosa presa')

    # ------------------------------------------------ 5) i promemoria: solo le proprie cose; le medicine suonano a tutti
    m = "n => { const f = momenti(7), c = x => f.filter(m => m.x === x).length; return [c('t'), c('r'), c('v'), f.filter(m => m.x === 'm').map(m => m.testo).join(' | ')]; }"
    tutto = pg.evaluate(m, 0); come(pg, 'Rita', ['spesa']); poche = pg.evaluate(m, 0)
    assert poche[0] == tutto[0] > 0 and tutto[1] > 0 and poche[1] <= 1 and poche[2] < tutto[2] + 1 and 'farmac' not in poche[3], (tutto, poche)
    assert pg.evaluate("vuolePosta()") is False; scegli(pg, 'Rita', ['vis']); assert pg.evaluate("vuolePosta()") is True
    bene('promemoria: le medicine su tutti i telefoni, il resto solo a chi se ne occupa; la posta idem')

    # ------------------------------------------------ 6) togliere un account (telefono non collegato)
    pg.evaluate("""async () => { await salva('persone', { id: 'pers' + uid(), tipo: 'persona', nome: 'Agnese <b>', creato: adesso() }); await salvaCompiti('Agnese <b>', false, ['pul']);
      const v = attive().find(x => x.nome === 'Comprare le lampadine'); v.responsabile = 'Agnese <b>'; await salva('voci', v); await salva('eventi', { id: 'evagnese1', tipo: 'pulizia', servizio: 'srvpulizie', zona: 'Cucina', data: oggi(), ora: '09:00', chi: 'Agnese <b>', creato: adesso() });
      await salvaProtezione('Agnese <b>', 'pin', await nuovoPin('4321')); }""")
    pg.evaluate("azioni['acc-cambia']()"); pg.wait_for_timeout(300); assert pg.locator('button.persona').count() == 4 and pg.locator('.persona b b').count() == 0
    pg.click('[data-p=togli]'); pg.wait_for_timeout(300); pg.screenshot(path=os.path.join(CARTELLA, '19_togli_390.png'))
    pg.locator('[data-action=acc-togli]').filter(has_text='Agnese').click(); pg.wait_for_timeout(300); t = dialogo(pg)
    assert 'resta nel diario' in t and '1 cosa assegnata' in t and 'Aggiungi account' in t, t
    premi(pg, 'Sì, togli'); assert 'Serve un permesso' in dialogo(pg); premi(pg, 'Sblocca come Agnese'); pg.fill('#fin-campo', '0000'); premi(pg, 'Continua')
    assert 'PIN sbagliato' in pg.inner_text('#toast') and pg.evaluate("UTENTI.length") == 4
    pg.locator('[data-action=acc-togli]').filter(has_text='Agnese').click(); pg.wait_for_timeout(300); premi(pg, 'Sì, togli'); premi(pg, 'Sblocca come Agnese'); pg.fill('#fin-campo', '4321'); premi(pg, 'Continua'); pg.wait_for_timeout(400)
    assert pg.evaluate("UTENTI.join()") == 'Rita,Michele,Vincenzo' and 'Chi sei?' in testo(pg) and pg.locator('button.persona').count() == 3
    assert pg.evaluate("S.voci.find(x => x.nome === 'Comprare le lampadine').responsabile") == 'Entrambi' and pg.evaluate("evento('evagnese1').chi") == 'Agnese <b>' and not pg.evaluate("protezioneDi('Agnese <b>')")
    pg.click('#toast button'); pg.wait_for_timeout(500); assert pg.evaluate("UTENTI.length") == 4 and pg.evaluate("protezioneDi('Agnese <b>')") == 'pin' and pg.evaluate("S.voci.find(x => x.nome === 'Comprare le lampadine').responsabile") == 'Agnese <b>'
    bene('«Togli un account»: ci vuole il PIN; la storia resta, le cose assegnate tornano di tutti, «Annulla» rimette tutto')

    come(pg, 'Agnese <b>', ['pul']); vai(pg, '#/impostazioni'); pg.click('details summary:has-text("Altre impostazioni")'); pg.wait_for_timeout(300)
    pg.click('main [data-action=acc-togli]'); pg.wait_for_timeout(300); assert 'Togli il tuo account?' in dialogo(pg); premi(pg, 'Sì, togli'); pg.wait_for_timeout(400)
    assert 'Chi sei?' in testo(pg) and pg.evaluate("accesso().chi") is None and pg.evaluate("UTENTI.length") == 3
    pg.click('[data-p=nuovo]'); pg.wait_for_timeout(300); pg.fill('#f-nome', 'agnese <B>'); pg.click('form [type=submit]'); pg.wait_for_timeout(500)
    assert pg.evaluate("UTENTI.length") == 4 and pg.evaluate("S.persone.filter(p => p.tipo === 'persona').length") == 1, 'rimessa: è la stessa di prima'
    pg.evaluate("azioni['acc-cambia']()"); pg.wait_for_timeout(300)
    for n in ('Agnese', 'Rita', 'Michele'):   # anche i tre di sempre; ma uno deve restare
        pg.click('[data-p=togli]'); pg.wait_for_timeout(200); pg.locator('[data-action=acc-togli]').filter(has_text=n).click(); pg.wait_for_timeout(250); premi(pg, 'Sì, togli')
        pg.wait_for_timeout(300)
    assert pg.evaluate("UTENTI.join()") == 'Vincenzo' and not pg.locator('[data-p=togli]').count()
    pg.evaluate("togliAccount('Vincenzo')"); pg.wait_for_timeout(300); assert pg.evaluate("UTENTI.length") == 1 and 'deve restare' in pg.inner_text('#toast')
    pg.click('[data-p=nuovo]'); pg.wait_for_timeout(300); pg.fill('#f-nome', 'rita'); pg.click('form [type=submit]'); pg.wait_for_timeout(500); assert pg.evaluate("UTENTI.join()") == 'Rita,Vincenzo'
    assert not pg.errs, pg.errs; pg.context.close()
    bene('ci si toglie anche da soli (Altro); con lo stesso nome si torna; l\'ultimo account non si può togliere')

    # ------------------------------------------------ 7) schermi piccoli e testo grande
    for W, H, g in [(390, 844, False), (390, 844, True), (320, 568, False), (320, 568, True)]:
        q = esempio(b, W, H, g); scegli(q, 'Michele', ['gua', 'usc', 'pul']); nome = '19_%d%s_' % (W, 'g' if g else '')
        niente_fuori(q, 'chi fa tutto')
        come(q, 'Rita'); q.click('[data-action=compiti-modo][data-v=poche]'); q.wait_for_timeout(150); q.click('[data-action=compiti-voce][data-k=pag]'); q.click('[data-action=compiti-voce][data-k=spesa]'); q.wait_for_timeout(150)
        niente_fuori(q, 'scelta'); q.screenshot(path=os.path.join(CARTELLA, nome + 'scelta.png'))
        b2 = q.locator('[data-action=compiti-salva]').bounding_box(); assert b2['y'] + b2['height'] <= H, '«Entra» resta a portata'
        q.click('[data-action=compiti-salva]'); q.wait_for_timeout(400)
        for h, n in [('#/oggi', 'oggi'), ('#/altri', 'altri'), ('#/faccio-io', 'faccio'), ('#/casa', 'casa'), ('#/scadenze?vista=fare', 'scadenze'), ('#/compiti', 'compiti'), ('#/impostazioni', 'altro')]:
            vai(q, h, 350); niente_fuori(q, n + ' ' + str(W)); q.evaluate("() => { const t = document.querySelector('#toast'); if (t) t.className = ''; }"); q.screenshot(path=os.path.join(CARTELLA, nome + n + '.png'), full_page=True)
        q.evaluate("azioni['acc-cambia']()"); q.wait_for_timeout(300); niente_fuori(q, 'chi sei'); q.click('[data-p=togli]'); q.wait_for_timeout(250); niente_fuori(q, 'togli'); q.screenshot(path=os.path.join(CARTELLA, nome + 'togli.png'))
        assert not q.errs, q.errs; q.context.close()
    bene('390×844 e 320×568, anche con «Testo più grande»: niente esce dallo schermo, pulsanti abbastanza grandi, «Entra» sempre a portata')

    # ------------------------------------------------ 8) due telefoni collegati
    CODICE = 'mirto-luna-grano-sasso-19'
    assert not json.loads(urllib.request.urlopen(SRV + '/api/stato').read())['pronto'], 'serve il servizio locale appena avviato'
    def pin(q):
        q.wait_for_selector('#f-pin2', timeout=15000); q.fill('#f-pin', '1234'); q.fill('#f-pin2', '1234'); q.click('form[data-form=acc-pin-nuovo] [type=submit]'); q.wait_for_timeout(1000)
    def sync(q, ms=1300): q.evaluate("sincronizza()"); q.wait_for_timeout(ms)
    A = telefono(b, orologio=False); A.evaluate("u => setKV('syncUrl', u)", SRV)
    A.click('button.persona:has-text("Vincenzo")'); A.wait_for_timeout(300); A.click('button:has-text("lo faccio dopo")'); A.wait_for_timeout(500); pin(A); assert di_tutto(A)
    A.evaluate("([u, c]) => collegaDispositivo(u, c, true, c)", [SRV, CODICE]); sync(A, 1800)
    B = telefono(b, orologio=False); B.evaluate("u => setKV('syncUrl', u)", SRV)
    B.click('[data-p=nuovo]'); B.wait_for_timeout(300); B.fill('#f-nome', 'Agnese'); B.click('form [type=submit]'); B.wait_for_timeout(500)
    B.fill('#f-codice', CODICE); B.click('form[data-form=acc-collega] [type=submit]'); B.wait_for_timeout(3500)
    d = B.locator('.finestra .fin-bottoni button')
    if d.count(): d.first.click(); B.wait_for_timeout(800)
    pin(B); assert B.inner_text('h1') == 'Di cosa ti occupi?' and 'Ciao, Agnese' in testo(B)
    B.click('[data-action=compiti-modo][data-v=poche]'); B.wait_for_timeout(150); assert 'Vincenzo' in B.inner_text('.oc-riga[data-k=med]'), 'si vede già cosa fanno gli altri'
    B.click('[data-action=compiti-voce][data-k=gua]'); B.click('[data-action=compiti-salva]'); B.wait_for_timeout(500); sync(B); sync(A)
    assert A.evaluate("UTENTI.includes('Agnese') && areeDi('Agnese').join() === 'gua'")
    A.evaluate("""async () => { await salva('eventi', { id: 'guastoprova1', tipo: 'guasto', servizio: 'srvmanutenzioni', cosa: 'Porta che cigola', urgente: false, stato: 'aperto', data: oggi(), ora: '08:00', chi: 'Vincenzo', creato: adesso() });
      await salva('eventi', { id: 'uscitaprova1', tipo: 'trasporto', servizio: 'srvtrasporti', dove: 'Posta', data: piuGiorni(oggi(), 1), accompagna: 'Vincenzo', fatto: false, chi: 'Vincenzo', creato: adesso() }); }"""); sync(A); sync(B)
    vai(B, '#/oggi'); t = testo(B); assert 'Guasto: Porta che cigola' in t and 'Posta' not in t.split('Cosa fanno gli altri')[0].split('Fatto')[1], t
    vai(B, '#/altri'); B.click('[data-action=faccio-io][data-k="uscita|uscitaprova1"]'); B.wait_for_timeout(300); premi(B, 'Solo questa volta'); B.wait_for_timeout(1500); sync(B); sync(A)
    assert A.evaluate("evento('uscitaprova1').accompagna") == 'Agnese'
    assert B.evaluate("S.kv.postaNo") is True and A.evaluate("S.kv.postaNo") is False
    bene('due telefoni: la scelta e «Faccio io» arrivano all\'altro; il nuovo account vede subito cosa fanno gli altri')

    # dal telefono di Vincenzo, dalla schermata iniziale: con il codice della comunità (sbagliato no, giusto sì)
    A.evaluate("azioni['acc-cambia']()"); A.wait_for_timeout(400); A.click('[data-p=togli]'); A.wait_for_timeout(300)
    A.click('[data-action=acc-togli][data-nome=Agnese]'); A.wait_for_timeout(300); assert 'cambia anche il codice' in dialogo(A); premi(A, 'Sì, togli')
    A.fill('#fin-campo', 'codice-sbagliato-99'); premi(A, 'Continua'); assert A.evaluate("UTENTI.includes('Agnese')")
    A.click('[data-action=acc-togli][data-nome=Agnese]'); A.wait_for_timeout(300); premi(A, 'Sì, togli'); A.fill('#fin-campo', CODICE.replace('-', ' ')); premi(A, 'Continua'); A.wait_for_timeout(500)
    assert not A.evaluate("UTENTI.includes('Agnese')") and A.evaluate("evento('uscitaprova1').accompagna") == 'Da decidere'
    sync(A); sync(B, 2000); t = testo(B)
    assert 'Chi sei?' in t and 'Agnese è stato tolto da un collega' in t and not B.evaluate("UTENTI.includes('Agnese')") and not B.evaluate("protezioneDi('Agnese')"), t
    B.click('button.persona[data-nome="Vincenzo"]'); B.wait_for_timeout(400); assert 'Serve un permesso' in dialogo(B) and 'codice della comunità' in dialogo(B), 'chi è stato tolto non rientra con un altro nome'
    B.fill('#fin-campo', 'codice-sbagliato-99'); premi(B, 'Continua'); assert 'Codice sbagliato' in B.inner_text('#toast') and not B.locator('#f-pin2').count()
    bene('un account tolto sparisce da tutti i telefoni; chi lo usava torna a «Chi sei?» e non rientra con un altro nome senza il codice')
    assert not A.errs and not B.errs, A.errs + B.errs
    b.close()
print(superate, 'prove superate')
