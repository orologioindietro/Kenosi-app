#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Prova automatica di Kenosis 1.7.2: un documento con più pagine (es. fronte e retro della carta d'identità).
# Vedi tests/LEGGIMI.md. Solo dati di esempio e immagini disegnate qui, sul sito locale http://localhost:8770.
import os, datetime
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

CHROME = os.environ.get('CHROME') or None
URL = 'http://localhost:8770/nuova/index.html'
ROMA = ZoneInfo('Europe/Rome')
ADESSO = datetime.datetime(2026, 12, 16, 10, 40, tzinfo=ROMA)
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1')
CARTELLA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'schermate')
superate = 0
def bene(t):
    global superate
    superate += 1
    print('ok', t, flush=True)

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

# Un file messo in un campo «scegli file», come farebbe il telefono: una foto di un colore, o un PDF finto.
METTI = """async ([sel, tipo, colore, w, h, nome]) => {
  let f;
  if (tipo === 'pdf') f = new File(['%PDF-1.4\\n% esempio\\n'], nome, { type: 'application/pdf' });
  else {
    const c = document.createElement('canvas'); c.width = w; c.height = h;
    const x = c.getContext('2d'); x.fillStyle = colore; x.fillRect(0, 0, w, h);
    const b = await new Promise(r => c.toBlob(r, 'image/jpeg', 0.9));
    f = new File([b], nome, { type: 'image/jpeg' });
  }
  const i = document.querySelector(sel);
  const dt = new DataTransfer(); dt.items.add(f); i.files = dt.files;
  i.dispatchEvent(new Event('change', { bubbles: true }));
}"""
def metti(pg, sel, tipo='foto', colore='#d00000', w=800, h=500, nome='image.jpg'):
    pg.evaluate(METTI, [sel, tipo, colore, w, h, nome]); pg.wait_for_timeout(400)

# Dimensioni e colore in alto e in basso dell'immagine salvata di un documento
LEGGI = """async id => {
  const d = documento(id); const b = await createImageBitmap(d.blob);
  const c = document.createElement('canvas'); c.width = b.width; c.height = b.height;
  const x = c.getContext('2d'); x.drawImage(b, 0, 0);
  const px = (yy) => Array.from(x.getImageData(Math.floor(b.width / 2), yy, 1, 1).data.slice(0, 3));
  return { w: b.width, h: b.height, su: px(10), giu: px(b.height - 10), mime: d.mime, pagine: d.pagine || 1, dim: d.dim };
}"""
rosso = lambda p: p[0] > 180 and p[1] < 80 and p[2] < 80
blu = lambda p: p[2] > 180 and p[0] < 80 and p[1] < 80
verde = lambda p: p[1] > 120 and p[0] < 80 and p[2] < 80

def nuovo_doc_input(pg): return 'form[data-form=doc] input[name=file]'
def righe_pagine(pg): return pg.locator('#box-pagine .pagina-doc').count()

def niente_fuori(pg, cosa):
    largo = pg.evaluate("() => document.documentElement.scrollWidth - innerWidth")
    assert largo <= 0, cosa + ': la pagina esce di lato di %d px' % largo
    # i pulsanti della scelta delle pagine non si coprono e non escono dallo schermo
    r = pg.evaluate("""() => [...document.querySelectorAll('#box-pagine .btn, .pagina-in-piu .btn, .pagina-doc .btn')].map(e => { const r = e.getBoundingClientRect(); return [r.left, r.right, r.top, r.bottom, e.innerText]; })""")
    W = pg.evaluate("innerWidth")
    for a in r:
        assert a[0] >= 0 and a[1] <= W + 0.5, cosa + ': pulsante fuori schermo ' + str(a)
    for i in range(len(r)):
        for j in range(i + 1, len(r)):
            A, B = r[i], r[j]
            assert A[1] <= B[0] + 0.5 or B[1] <= A[0] + 0.5 or A[3] <= B[2] + 0.5 or B[3] <= A[2] + 0.5, cosa + ': pulsanti sovrapposti ' + str((A, B))

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
    pg = apri(b)
    gid = pg.evaluate("S.ospiti.find(o => o.nome === 'Giovanni P.').id")
    prima = pg.evaluate("S.documenti.length")

    # 1. fronte e retro: due foto → un documento solo, una sotto l'altra
    vai(pg, '#/nuovo-doc?ospite=' + gid)
    assert 'Fotografa' in pg.inner_text('#box-pagine') and righe_pagine(pg) == 0
    metti(pg, nuovo_doc_input(pg), colore='#d00000')
    assert righe_pagine(pg) == 1 and 'Altra pagina' in pg.inner_text('#box-pagine') and 'retro' in pg.inner_text('#box-pagine'), pg.inner_text('#box-pagine')
    assert pg.input_value('#f-nome') == '', 'il nome «image» delle foto del telefono non va nel campo Nome'
    metti(pg, nuovo_doc_input(pg), colore='#0000d0')
    testo = pg.inner_text('#box-pagine')
    assert righe_pagine(pg) == 2 and 'Pagina 1' in testo and 'Pagina 2' in testo, testo
    bene('nuovo documento: dopo la prima foto compare «Altra pagina» (il retro); due foto = «Pagina 1» e «Pagina 2»')

    # togli e rimetti la seconda
    pg.locator('#box-pagine .pagina-doc').nth(1).locator('button[data-action=togli-pagina]').click(); pg.wait_for_timeout(300)
    assert righe_pagine(pg) == 1 and 'La foto' in pg.inner_text('#box-pagine')
    metti(pg, nuovo_doc_input(pg), colore='#0000d0')
    assert righe_pagine(pg) == 2
    bene('«Togli» toglie una pagina sbagliata; si può rifare')

    pg.fill('#f-nome', 'Carta d\'identità')
    os.makedirs(CARTELLA, exist_ok=True)
    niente_fuori(pg, '390 due pagine')
    pg.screenshot(path=os.path.join(CARTELLA, '172_nuovo_doc_390.png'), full_page=True)
    pg.locator('form[data-form=doc] button[type=submit]').first.click(); pg.wait_for_timeout(1200)
    assert pg.evaluate("S.documenti.length") == prima + 1, 'un documento solo'
    did = pg.evaluate("location.hash.split('/')[2]")
    info = pg.evaluate(LEGGI, did)
    assert info['mime'] == 'image/jpeg' and info['pagine'] == 2 and info['w'] == 800 and info['h'] == 500 + 24 + 500, info
    assert rosso(info['su']) and blu(info['giu']), info
    d = pg.evaluate(f"(({{ nome, ospiteId }}) => ({{ nome, ospiteId }}))(documento('{did}'))")
    assert d['nome'] == "Carta d'identità" and d['ospiteId'] == gid, d
    assert 'Pagine' in pg.inner_text('main') and pg.locator('img.docimg').count() == 1
    bene('salvato: UN documento, un\'immagine sola con il fronte sopra e il retro sotto, «Pagine 2», dell\'ospite giusto')
    pg.screenshot(path=os.path.join(CARTELLA, '172_doc_390.png'), full_page=True)

    # 2. un documento già salvato con una foto sola: «Aggiungi una pagina» ci attacca sotto il retro
    vai(pg, '#/nuovo-doc?ospite=' + gid)
    metti(pg, nuovo_doc_input(pg), colore='#d00000')
    pg.fill('#f-nome', 'Tessera sanitaria')
    pg.locator('form[data-form=doc] button[type=submit]').first.click(); pg.wait_for_timeout(1000)
    vecchio = pg.evaluate("location.hash.split('/')[2]")
    assert pg.evaluate(LEGGI, vecchio)['pagine'] == 1
    # una ricevuta che punta a questo documento deve continuare a trovarlo
    pg.evaluate("async id => { await salva('eventi', { id: 'prova172ev', voceId: null, servizio: null, ospiteId: null, data: oggi(), ora: '10:00', chi: utente(), tipo: 'fatto', docId: id, creato: adesso() }); }", vecchio)
    vai(pg, '#/doc/' + vecchio)
    assert pg.locator('form[data-form=doc-pagina]').count() == 1 and 'Altra pagina' in pg.inner_text('form[data-form=doc-pagina]')
    niente_fuori(pg, '390 documento')
    metti(pg, 'form[data-form=doc-pagina] input[name=file]', colore='#00a000')
    pg.wait_for_timeout(800)
    nuovo = pg.evaluate("location.hash.split('/')[2]")
    assert nuovo != vecchio and pg.evaluate(f"!documento('{vecchio}')"), 'il vecchio lascia il posto al nuovo'
    info = pg.evaluate(LEGGI, nuovo)
    assert info['pagine'] == 2 and rosso(info['su']) and verde(info['giu']), info
    n = pg.evaluate(f"(({{ nome, ospiteId, tipo }}) => ({{ nome, ospiteId, tipo }}))(documento('{nuovo}'))")
    assert n['nome'] == 'Tessera sanitaria' and n['ospiteId'] == gid, n
    assert pg.evaluate("S.eventi.find(e => e.id === 'prova172ev').docId") == nuovo
    assert pg.evaluate(f"S.documenti.filter(d => d.nome === 'Tessera sanitaria').length") == 1
    assert pg.evaluate("S.documenti.length") == prima + 2
    bene('documento già salvato: «Aggiungi una pagina» mette il retro sotto, stesso nome e ospite, la ricevuta collegata lo ritrova, nessun doppione')
    assert pg.evaluate(f"(d => !d.fileSu && !d.drive && !d.fileGrande)(documento('{nuovo}'))")
    bene('il documento nuovo ha il suo file da mandare agli altri telefoni (il passaggio vero è in prova_due_telefoni.py)')

    # 3. il PDF resta come prima, e non si mescola con le foto
    vai(pg, '#/nuovo-doc')
    metti(pg, nuovo_doc_input(pg), tipo='pdf', nome='Contratto.pdf')
    t = pg.inner_text('#box-pagine')
    assert 'Contratto.pdf' in t and 'Un PDF ha già tutte le sue pagine' in t and pg.locator('#box-pagine input[type=file]').count() == 0, t
    assert pg.input_value('#f-nome') == 'Contratto'
    pg.locator('form[data-form=doc] button[type=submit]').first.click(); pg.wait_for_timeout(900)
    did = pg.evaluate("location.hash.split('/')[2]")
    assert pg.evaluate(f"documento('{did}').mime") == 'application/pdf' and pg.locator('form[data-form=doc-pagina]').count() == 0
    bene('un PDF si salva come prima (niente «Altra pagina», niente «Aggiungi una pagina»)')
    vai(pg, '#/nuovo-doc')
    metti(pg, nuovo_doc_input(pg), colore='#d00000')
    metti(pg, nuovo_doc_input(pg), tipo='pdf', nome='Altro.pdf')
    assert righe_pagine(pg) == 1 and 'PDF non si unisce' in pg.inner_text('#err-file')
    bene('un PDF dopo una foto: messaggio chiaro, la foto resta')

    # 4. al massimo 6 pagine; uscire dal modulo dimentica le pagine scelte
    for i in range(5): metti(pg, nuovo_doc_input(pg), colore='#0000d0')
    assert righe_pagine(pg) == 6 and 'Al massimo 6' in pg.inner_text('#box-pagine') and pg.locator('#box-pagine input[type=file]').count() == 0
    vai(pg, '#/oggi'); vai(pg, '#/nuovo-doc')
    assert righe_pagine(pg) == 0
    bene('al massimo 6 pagine; chi esce dal modulo e ci torna lo ritrova vuoto')

    # 5. una foto sola: come prima; i documenti vecchi (senza «pagine») si aprono come prima
    metti(pg, nuovo_doc_input(pg), colore='#d00000', nome='Referto.jpg')
    assert pg.input_value('#f-nome') == 'Referto'
    pg.locator('form[data-form=doc] button[type=submit]').first.click(); pg.wait_for_timeout(900)
    did = pg.evaluate("location.hash.split('/')[2]")
    assert pg.evaluate(LEGGI, did)['pagine'] == 1 and 'Pagine' not in pg.inner_text('main .card')
    vecchi = pg.evaluate("S.documenti.filter(d => !d.pagine).map(d => d.id)")
    for v in vecchi[:3]:
        vai(pg, '#/doc/' + v); assert 'Pagine' not in pg.inner_text('main .card')
    bene('una foto sola si salva come prima; i documenti già presenti si aprono come prima')

    # 6. telefono piccolo con il testo grande
    for (W, H) in [(390, 844), (320, 568)]:
        q = apri(b, W, H, grande=True)
        oid = q.evaluate("S.ospiti[0].id")
        vai(q, '#/nuovo-doc?ospite=' + oid)
        metti(q, 'form[data-form=doc] input[name=file]', colore='#d00000')
        metti(q, 'form[data-form=doc] input[name=file]', colore='#0000d0')
        niente_fuori(q, '%d grande, modulo' % W)
        alte = q.evaluate("() => [...document.querySelectorAll('.pagina-doc .row-title')].map(e => [e.innerText.trim(), Math.round(e.getBoundingClientRect().height / parseFloat(getComputedStyle(e).lineHeight || 20))])")
        assert all(r[1] == 1 for r in alte), alte
        q.screenshot(path=os.path.join(CARTELLA, '172_nuovo_doc_%d_grande.png' % W), full_page=True)
        q.locator('form[data-form=doc] button[type=submit]').first.click(); q.wait_for_timeout(1000)
        assert q.inner_text('h1').strip() == 'Documento', 'una foto del telefono senza nome si chiama «Documento», non «image»: ' + q.inner_text('h1')
        q.wait_for_timeout(3500)    # il messaggio «Documento salvato» se ne va, per vedere bene i pulsanti
        niente_fuori(q, '%d grande, documento' % W)
        # le scritte dentro le righe delle pagine e dei pulsanti stanno su al massimo due righe (prima: una lettera per riga)
        q.screenshot(path=os.path.join(CARTELLA, '172_doc_%d_grande.png' % W), full_page=True)
        assert not q.errs, q.errs
    bene('390×844 e 320×568 con «Testo più grande»: niente esce dallo schermo, pulsanti non sovrapposti; foto senza nome = «Documento»')

    assert not pg.errs, pg.errs
    bene('nessun errore nelle pagine')
    b.close()
print(superate, 'prove superate')
