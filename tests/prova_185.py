#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Prova automatica di Kenosis 1.8.5: i moduli lasciati a metà non si perdono («Riprendi»), il registro della terapia
# senza la spunta sulle medicine di più tardi, gli importi scritti male, tutti gli account tra chi accompagna, i ritocchi.
# Vedi tests/LEGGIMI.md. Solo dati di esempio, sul sito locale http://localhost:8770.
import os, datetime, struct, zlib
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

CHROME = os.environ.get('CHROME') or None
URL = 'http://localhost:8770/nuova/index.html'
ROMA = ZoneInfo('Europe/Rome')
ADESSO = datetime.datetime(2026, 12, 17, 16, 5, tzinfo=ROMA)
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1')
CARTELLA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'schermate')
os.makedirs(CARTELLA, exist_ok=True)
superate = 0
def bene(t):
    global superate
    superate += 1
    print('ok', t, flush=True)

def png():
    """Una foto finta, piccola, fatta qui (nessun file nel repository)."""
    def pezzo(t, d): return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    righe = b''.join(b'\0' + bytes([200, 180, 150]) * 24 for _ in range(24))
    return b'\x89PNG\r\n\x1a\n' + pezzo(b'IHDR', struct.pack('>IIBBBBB', 24, 24, 8, 2, 0, 0, 0)) + pezzo(b'IDAT', zlib.compress(righe)) + pezzo(b'IEND', b'')

def apri(b, W=390, H=844, grande=False):
    ctx = b.new_context(viewport={'width': W, 'height': H}, locale='it-IT', timezone_id='Europe/Rome', user_agent=UA)
    pg = ctx.new_page()
    pg.clock.set_system_time(ADESSO)
    pg.add_init_script("Object.defineProperty(navigator, 'standalone', { get: () => true });")
    pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    pg.goto(URL); pg.wait_for_selector('#app main, #app header'); pg.wait_for_timeout(600)
    pg.click('button[data-action=acc-esempio]')
    pg.wait_for_function("() => location.hash.startsWith('#/oggi') && document.querySelector('h1')", timeout=20000)
    pg.wait_for_timeout(800)
    if grande:
        pg.evaluate("async () => { await setKV('grande', true); render(); }"); pg.wait_for_timeout(300)
    return pg

def vai(pg, h, attesa=500):
    pg.evaluate("h => { if (location.hash === h) render(); else location.hash = h; }", h); pg.wait_for_timeout(attesa)
def toast(pg): return pg.inner_text('#toast').replace('\n', ' ') if pg.locator('#toast.show').count() else ''
def barra(pg, nome): pg.click(f'nav.bottom a:has-text("{nome}")'); pg.wait_for_timeout(400)
def invia(pg, attesa=700): pg.locator('main form[data-form] [type=submit]').first.click(); pg.wait_for_timeout(attesa)
def bozze(pg): return pg.evaluate("Object.keys(S.kv.bozze || {}).length")
def ricarica(pg): pg.reload(); pg.wait_for_selector('#app main, #app header'); pg.wait_for_timeout(1300)

def niente_fuori(pg, cosa):
    largo = pg.evaluate("""() => { const w = document.documentElement.clientWidth; const f = [...document.querySelectorAll('#app *, #toast.show, #toast.show *')].filter(e => { const r = e.getBoundingClientRect();
      return r.width && r.right > w + 1 && !e.closest('.seg, .conv'); }); return document.documentElement.scrollWidth > innerWidth ? ['pagina'] : f.slice(0, 3).map(e => e.tagName + '.' + e.className); }""")
    assert not largo, cosa + ': esce dallo schermo ' + str(largo)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
    pg = apri(b)
    osp = pg.evaluate("S.ospiti[0].id")

    # ------------------------------------------------------------ 1) moduli lasciati a metà
    vai(pg, '#/nota'); pg.fill('textarea', 'Giovanni ha dormito poco')
    barra(pg, 'Casa')
    assert 'Non è salvato' in toast(pg) and 'Riprendi' in toast(pg), toast(pg)
    pg.click('#toast-b'); pg.wait_for_timeout(500)
    assert pg.input_value('textarea') == 'Giovanni ha dormito poco' and pg.evaluate('location.hash') == '#/nota'
    bene('una nota a metà: toccando «Casa» un messaggio lo dice, e «Riprendi» la riporta com\'era')

    barra(pg, 'Ospiti'); pg.wait_for_timeout(1100); vai(pg, '#/nota')
    assert pg.input_value('textarea') == '' and 'oggi alle 16:05' in pg.inner_text('#bozza-qui'), pg.inner_text('main')[:200]
    pg.click('[data-action=bozza-riprendi]'); pg.wait_for_timeout(300)
    assert pg.input_value('textarea') == 'Giovanni ha dormito poco' and not pg.locator('#bozza-qui').count()
    n = pg.evaluate("S.eventi.length"); invia(pg)
    assert pg.evaluate("S.eventi.length") == n + 1 and bozze(pg) == 0 and 'Nota salvata' in toast(pg)
    vai(pg, '#/nota'); assert not pg.locator('#bozza-qui').count()
    bene('tornando sul modulo c\'è «Avevi iniziato a scrivere qui»; dopo «Salva» la bozza sparisce e la nota è una sola')

    vai(pg, '#/misura?ospite=' + osp); pg.click('[data-action=altra-lettura]')
    ins = pg.locator('#box-letture input')
    for i, v in enumerate(['130', '80', '126', '78']): ins.nth(i).fill(v)
    pg.wait_for_timeout(900); assert bozze(pg) == 1
    ricarica(pg); assert pg.locator('#bozza-qui').count() == 1
    pg.click('[data-action=bozza-riprendi]'); pg.wait_for_timeout(300)
    assert [ins.nth(i).input_value() for i in range(ins.count())] == ['130', '80', '126', '78'] and '128/79' in pg.inner_text('#media-letture')
    bene('l\'app chiusa di colpo: le due pressioni scritte a metà si ritrovano, con la media')

    r = pg.evaluate("""() => { bloccato = true; render(); const coperto = !document.querySelector('#box-letture'); bloccato = false; render();
      return [coperto, [...document.querySelectorAll('#box-letture input')].map(e => e.value)]; }""")
    assert r == [True, ['130', '80', '126', '78']], r
    bene('scatta il blocco mentre si scrive: dopo lo sblocco c\'è ancora tutto')

    pg.click('main form button:has-text("Annulla")'); pg.wait_for_timeout(400)
    assert 'Chiuso senza salvare' in toast(pg) and bozze(pg) == 0
    pg.click('#toast-b'); pg.wait_for_timeout(400); assert ins.first.input_value() == '130'
    pg.click('main form button:has-text("Annulla")'); pg.wait_for_timeout(400); vai(pg, '#/misura?ospite=' + osp)
    assert not pg.locator('#bozza-qui').count() and ins.first.input_value() == ''
    bene('«Annulla» butta davvero via, ma per qualche secondo si può ripensare')

    vai(pg, '#/nota'); vai(pg, '#/oggi'); assert not toast(pg)
    vai(pg, '#/nuova-visita?ospite=' + osp); pg.click('label:has(input[name=tipo_visita][value=Cardiologo])'); pg.wait_for_timeout(1000); barra(pg, 'Oggi')
    assert not toast(pg) and bozze(pg) == 0, toast(pg)
    bene('se non si è scritto niente (o solo toccata una scelta), nessun messaggio')

    vai(pg, '#/nuovo-farmaco?ospite=' + osp); pg.fill('[name=nome]', 'Medicina prova 10 mg'); pg.click('label:has(input[name=ora][value="08:00"])')
    pg.click('summary:has-text("Periodo")'); pg.fill('[name=medico]', 'Medico di prova'); pg.fill('[name=dal]', '2026-12-20'); barra(pg, 'Casa')
    pg.wait_for_timeout(1100); vai(pg, '#/nuovo-farmaco?ospite=' + osp); pg.click('[data-action=bozza-riprendi]'); pg.wait_for_timeout(300)
    assert pg.input_value('[name=medico]') == 'Medico di prova' and pg.is_visible('[name=medico]') and pg.is_checked('input[name=ora][value="08:00"]') and pg.input_value('[name=dal]') == '2026-12-20'
    vai(pg, '#/oggi'); pg.wait_for_timeout(1100); vai(pg, '#/nuovo-farmaco?ospite=' + osp); pg.click('[data-action=bozza-butta]'); pg.wait_for_timeout(300)
    assert bozze(pg) == 0 and pg.input_value('[name=nome]') == '' and not pg.locator('#bozza-qui').count()
    bene('medicina nuova: tornano nome, orari, data e la parte chiusa (che si apre); «Butta via» cancella')

    # una modifica: quello che intanto ha corretto un collega resta
    v = pg.evaluate("() => { const v = S.voci.find(x => x.nome === 'Manutenzione caldaia'); return v.id; }")
    vai(pg, '#/nuova-voce?id=' + v); pg.fill('[name=nome]', 'Caldaia: revisione'); barra(pg, 'Oggi')
    pg.evaluate("async id => { const v = Object.assign({}, voce(id), { prossima: '2027-02-15' }); await salva('voci', v, { remoto: true }); }", v)
    pg.wait_for_timeout(1100); vai(pg, '#/nuova-voce?id=' + v); pg.click('[data-action=bozza-riprendi]'); pg.wait_for_timeout(300)
    assert pg.input_value('[name=nome]') == 'Caldaia: revisione' and pg.input_value('[name=prossima]') == '2027-02-15'
    invia(pg); assert pg.evaluate("id => [voce(id).nome, voce(id).prossima]", v) == ['Caldaia: revisione', '2027-02-15']
    bene('modifica ripresa: torna solo quello che avevi cambiato tu; la data corretta intanto da un collega resta')

    # la foto
    vai(pg, '#/avviso-pagamento'); pg.set_input_files('input[name=file]', {'name': 'foglio.png', 'mimeType': 'image/png', 'buffer': png()})
    pg.fill('#f-importo', '57,30'); barra(pg, 'Casa'); pg.click('#toast-b'); pg.wait_for_timeout(400)
    assert 'foglio.png' in pg.inner_text('[data-nomefile]') and pg.input_value('#f-importo') == '57,30'
    pg.click('.rapide button:has-text("Domani")'); pg.click('label:has(input[name=pag][value="Assicurazione"])')
    d = pg.evaluate("S.documenti.length"); invia(pg, 1200); assert pg.evaluate("S.documenti.length") == d + 1
    vai(pg, '#/avviso-pagamento'); pg.set_input_files('input[name=file]', {'name': 'foglio.png', 'mimeType': 'image/png', 'buffer': png()}); pg.fill('#f-importo', '12'); pg.wait_for_timeout(900)
    ricarica(pg); assert 'La foto va rifatta' in pg.inner_text('#bozza-qui'); pg.click('[data-action=bozza-butta]')
    vai(pg, '#/nuovo-doc'); pg.set_input_files('input[name=file]', {'name': 'fronte.png', 'mimeType': 'image/png', 'buffer': png()}); pg.wait_for_timeout(300)
    pg.set_input_files('input[name=file]', {'name': 'retro.png', 'mimeType': 'image/png', 'buffer': png()}); pg.wait_for_timeout(300)
    barra(pg, 'Casa'); pg.click('#toast-b'); pg.wait_for_timeout(400); assert pg.locator('.pagina-doc').count() == 2
    pg.click('main form button:has-text("Annulla")'); pg.wait_for_timeout(300)
    bene('la foto già scelta torna anche lei (e fronte e retro); se l\'app si era chiusa, dice che va rifatta')

    # di chi è, dove sta, quanto dura
    vai(pg, '#/consegne'); pg.fill('textarea', 'Consegne di Vincenzo'); pg.wait_for_timeout(900)
    chi = pg.evaluate("utente()")
    vai(pg, '#/oggi'); pg.wait_for_timeout(1100)
    pg.evaluate("async () => { await setKV('utente', 'Rita'); await setKV('accesso', Object.assign({}, accesso(), { chi: 'Rita' })); }"); vai(pg, '#/consegne')
    assert pg.evaluate("utente()") == 'Rita' and not pg.locator('#bozza-qui').count(), 'un collega non deve vedere la bozza di un altro'
    pg.evaluate("async c => { await setKV('utente', c); await setKV('accesso', Object.assign({}, accesso(), { chi: c })); }", chi); vai(pg, '#/oggi'); vai(pg, '#/consegne')
    assert pg.locator('#bozza-qui').count() == 1
    assert not pg.evaluate("async () => (await DB.all('coda')).some(x => JSON.stringify(x).includes('Consegne di'))")
    pg.evaluate("async () => { const t = JSON.parse(JSON.stringify(S.kv.bozze)); for (const k in t) t[k].quando -= 49 * 3600 * 1000; await setKV('bozze', t); }")
    vai(pg, '#/oggi'); ricarica(pg); vai(pg, '#/consegne')
    assert not pg.locator('#bozza-qui').count() and pg.evaluate("async () => Object.keys(((await DB.all('kv')).find(x => x.id === 'bozze') || { v: {} }).v).length") == 0
    bene('la bozza la vede solo chi l\'ha scritta, resta su questo telefono e dopo due giorni si cancella')

    vai(pg, '#/mio?genere=diario'); pg.fill('#f-parola', 'il cane di zia Lina'); pg.fill('#f-parola2', 'il cane di zia Lina'); pg.click('form[data-form=mio-parola] [type=submit]'); pg.wait_for_timeout(2600)
    vai(pg, '#/mio?genere=diario'); pg.wait_for_selector('form[data-form=mio]'); pg.fill('form[data-form=mio] textarea', 'Pensiero segretissimo'); pg.wait_for_timeout(900)
    barra(pg, 'Oggi'); assert 'Riprendi' in toast(pg)
    assert not pg.evaluate("async () => { for (const s of STORES) if (JSON.stringify(await DB.all(s)).includes('segretissimo')) return true; return false; }")
    pg.click('#toast-b'); pg.wait_for_timeout(600); assert pg.input_value('form[data-form=mio] textarea') == 'Pensiero segretissimo'
    pg.click('main form button:has-text("Annulla")'); pg.wait_for_timeout(300)
    bene('le pagine «solo per me» a metà si riprendono, ma sul telefono non si scrivono mai in chiaro')

    vai(pg, '#/nota'); pg.fill('textarea', 'la mia bozza'); barra(pg, 'Oggi')
    pg.evaluate("() => { EFFIE.daCompilare = { rotta: '#/nota', form: 'nota', campi: { testo: 'scritto da Effie' } }; vai('#/nota'); }"); pg.wait_for_timeout(500)
    assert pg.input_value('textarea') == 'scritto da Effie' and not pg.locator('#bozza-qui').count()
    pg.click('main form button:has-text("Annulla")'); pg.wait_for_timeout(300)
    bene('un modulo compilato da Effie non si mescola con una bozza')

    vai(pg, '#/messaggi'); pg.fill('.scrivi textarea', 'messaggio a metà'); barra(pg, 'Casa'); barra(pg, 'Messaggi')
    assert pg.input_value('.scrivi textarea') == 'messaggio a metà'
    pg.click('.scrivi [type=submit]'); pg.wait_for_timeout(500); barra(pg, 'Casa'); barra(pg, 'Messaggi'); assert pg.input_value('.scrivi textarea') == ''
    bene('anche un messaggio della chat scritto a metà si ritrova; inviato, la casella è vuota')

    # ------------------------------------------------------------ 2) il registro e il giro delle medicine
    vai(pg, '#/registro-terapia')
    r = pg.evaluate("""() => [...document.querySelectorAll('.group')][0].querySelectorAll('.gi').length && [...[...document.querySelectorAll('.group')][0].querySelectorAll('.gi')].map(g =>
      [g.querySelector('.row-title').innerText, g.querySelector('.row-meta').innerText, g.querySelector('.dicon svg').innerHTML === new DOMParser().parseFromString(ic('check'), 'text/html').querySelector('svg').innerHTML])""")
    sera = [x for x in r if '20:00' in x[0]][0]
    assert '3 dosi da dare' in sera[0] and 'più tardi' in sera[1] and not sera[2], r
    assert any('dosi date su' in x[0] or 'dose data su' in x[0] for x in r), r
    bene('registro: le medicine delle 20 non ancora date hanno l\'orologio e «da dare», non la spunta')

    vai(pg, '#/giro/2026-12-17/2000'); t = pg.inner_text('main')
    assert 'Medicine delle 8:00' in t.split('Le altre ore'.upper() if 'LE ALTRE ORE' in t else 'Le altre ore')[1] and 'Medicine delle 13:00' in t, t[-300:]
    vai(pg, '#/fatto'); t = pg.inner_text('main'); assert 'dosi date' in t and ': 2 date' not in t and ': 3 date' not in t
    vai(pg, '#/consegne'); assert 'dosi date' in pg.inner_text('main') or 'dose data' in pg.inner_text('main')
    bene('giro delle 20: si vede anche quello delle 8 rimasto a metà; «dosi date» e non «date»')

    # ------------------------------------------------------------ 3) gli importi
    def pagamento(testo):
        vai(pg, '#/oggi'); vai(pg, '#/avviso-pagamento')
        if pg.locator('[data-action=bozza-butta]').count(): pg.click('[data-action=bozza-butta]')
        pg.fill('#f-importo', testo); pg.click('.rapide button:has-text("Tra una settimana")'); pg.click('label:has(input[name=pag][value="Affitto"])')
        n = pg.evaluate("S.voci.length"); invia(pg)
        if pg.locator('input[name=conferma_gia]').count(): pg.check('input[name=conferma_gia]', force=True); invia(pg)
        if pg.evaluate("S.voci.length") == n: return pg.inner_text('#err-importo')
        return pg.evaluate("S.voci[S.voci.length - 1].importo")
    for testo, atteso in [('€ 45', 45), ('45 euro', 45), ('1.250,00', 1250), ('1250', 1250), ('12,5', 12.5), ('45.50', 45.5), ('1.250', 1250), ('', None)]:
        x = pagamento(testo); assert x == atteso, (testo, x)
    for testo in ['abc', '-5', '12,345', '1,250.00', '4 5x']:
        x = pagamento(testo); assert isinstance(x, str) and '184,50' in x, (testo, x)
    pg.click('main form button:has-text("Annulla")'); pg.wait_for_timeout(300)
    bene('importi: «€ 45», «45 euro», «1.250,00» si capiscono; «abc», «-5», «12,345» si fermano e lo dicono')

    luce = pg.evaluate("S.voci.find(v => v.nome.startsWith('Luce — Enel (') && v.attiva !== false).id")
    vai(pg, '#/segna?voce=' + luce); assert pg.input_value('#f-importo') == '184,50'
    assert pg.evaluate("[euro(1250), euro(184.5), euro(12500)].map(x => x.replace(/\\u00a0/g, ' '))") == ['1.250,00 €', '184,50 €', '12.500,00 €']
    pg.evaluate("async () => { await salva('eventi', { id: uid(), tipo: 'pagato', data: oggi(), ora: '10:00', chi: 'Rita', importo: 1346.2, nota: 'Prova ricerca', creato: adesso() }); }")
    vai(pg, '#/fatto'); pg.fill('#cerca', '1346'); pg.wait_for_timeout(300)
    assert pg.evaluate("[...document.querySelectorAll('[data-cerca]')].filter(e => !e.classList.contains('hidden')).length") >= 1
    pg.fill('#cerca', ''); pg.wait_for_timeout(200)
    bene('cifre: «1.250,00 €» e «184,50»; cercando «1346» si trova «1.346,20 €»')

    # ------------------------------------------------------------ 4) tutti gli account
    pg.evaluate("async () => { await salva('persone', { id: 'personaprova1', tipo: 'persona', nome: 'Adele', creato: adesso() }); aggiornaPersone(); }")
    scelte = lambda n: pg.evaluate("n => [...document.querySelectorAll('input[name=' + n + ']')].map(i => i.value)", n)
    vai(pg, '#/nuova-visita?ospite=' + osp); assert scelte('accompagna') == ['Rita', 'Michele', 'Vincenzo', 'Adele', 'Un familiare', 'Nessuno', 'Da decidere'], scelte('accompagna')
    vai(pg, '#/trasporto'); assert scelte('accompagna') == ['Rita', 'Michele', 'Vincenzo', 'Adele', 'Da decidere']
    vai(pg, '#/nuova-voce'); assert scelte('responsabile') == ['Entrambi', 'Rita', 'Michele', 'Vincenzo', 'Adele']
    assert pg.evaluate("document.querySelector('input[name=responsabile]:checked').closest('label').innerText || document.querySelector('input[name=responsabile]:checked').closest('label').textContent") == 'Tutti'
    pg.fill('[name=nome]', 'Cosa di Adele'); pg.click('summary:has-text("Altre opzioni")'); pg.click('label:has(input[name=responsabile][value=Adele])'); invia(pg)
    x = pg.evaluate("(() => { const v = S.voci.find(v => v.nome === 'Cosa di Adele'); return [v.id, v.responsabile]; })()"); assert x[1] == 'Adele' and 'Adele' in pg.inner_text('main')
    # l'account tolto resta scritto dov'era
    pg.evaluate("async () => { await salva('persone', { id: 'personaprova1', tipo: 'persona', nome: 'Adele', tolta: true, creato: adesso() }); aggiornaPersone(); }")
    vai(pg, '#/nuova-voce?id=' + x[0]); assert 'Adele' in scelte('responsabile') and pg.evaluate("document.querySelector('input[name=responsabile]:checked').value") == 'Adele'
    vai(pg, '#/voce/' + luce); assert 'Entrambi' not in pg.inner_text('main')
    bene('chi accompagna e chi se ne occupa: tutti gli account, anche aggiunti dopo; «Entrambi» si legge «Tutti»')

    # ------------------------------------------------------------ 5) ritocchi
    vai(pg, '#/ospite/' + osp + '/parametri'); assert pg.inner_text('h1') == 'Misure'
    vai(pg, '#/misura?ospite=' + osp)
    assert pg.evaluate("parseFloat(getComputedStyle(document.querySelector('details.altre summary'), '::before').marginRight)") >= 6
    vai(pg, '#/effie'); assert pg.locator('main a[href="#/collega"]').count() == 1
    bene('«Misure» si chiama così dappertutto; spazio dopo il «+»; Effie non collegata porta a «Collega questo telefono»')
    assert not pg.errs, pg.errs

    # ------------------------------------------------------------ 6) schermi piccoli e testo grande
    for W, H, g in [(390, 844, False), (320, 568, False), (390, 844, True), (320, 568, True)]:
        q = apri(b, W, H, g); nome = f'185_{W}{"g" if g else ""}_'
        o2 = q.evaluate("S.ospiti[0].id")
        vai(q, '#/nota'); q.fill('textarea', 'Una nota a metà'); barra(q, 'Casa')
        niente_fuori(q, 'messaggio'); q.screenshot(path=os.path.join(CARTELLA, nome + 'messaggio.png'))
        x = q.evaluate("() => { const r = document.querySelector('#toast').getBoundingClientRect(), n = document.querySelector('nav.bottom').getBoundingClientRect(); return [r.left, innerWidth - r.right, n.top - r.bottom, document.querySelector('#toast-b').getBoundingClientRect().height]; }")
        assert x[0] >= 0 and x[1] >= 0 and x[2] >= 0 and x[3] >= 44, x
        q.wait_for_timeout(1100); vai(q, '#/nota'); q.wait_for_timeout(300); niente_fuori(q, 'bozza'); q.screenshot(path=os.path.join(CARTELLA, nome + 'bozza.png'))
        assert q.evaluate("[...document.querySelectorAll('#bozza-qui button')].every(b => b.getBoundingClientRect().height >= 44 && b.scrollWidth <= b.clientWidth + 1)")
        for h, n in [('#/registro-terapia', 'registro'), ('#/giro/2026-12-17/2000', 'giro'), ('#/nuova-visita?ospite=' + o2, 'visita'), ('#/scadenze', 'scadenze'), ('#/effie', 'effie'), ('#/fatto', 'diario'), ('#/nuova-voce', 'voce')]:
            vai(q, h); niente_fuori(q, n); q.screenshot(path=os.path.join(CARTELLA, nome + n + '.png'), full_page=True)
        assert not q.errs, q.errs
        q.context.close()
    bene('390×844 e 320×568, anche con «Testo più grande»: niente esce dallo schermo, pulsanti abbastanza grandi')
    b.close()
print(superate, 'prove superate')
