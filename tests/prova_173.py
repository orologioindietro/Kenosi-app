#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Prova automatica di Kenosis 1.7.3: più misurazioni di fila (es. la pressione tre volte) → l'app salva la media.
# Vedi tests/LEGGIMI.md. Solo dati di esempio, sul sito locale http://localhost:8770.
import os, datetime
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

CHROME = os.environ.get('CHROME') or None
URL = 'http://localhost:8770/nuova/index.html'
ROMA = ZoneInfo('Europe/Rome')
ADESSO = datetime.datetime(2026, 12, 17, 9, 30, tzinfo=ROMA)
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

R = '#box-letture .lettura'
def righe(pg): return pg.locator(R).count()
def scrivi(pg, i, a, b=None):
    r = pg.locator(R).nth(i)
    if b is None: r.locator('input[name=valore]').fill(a)
    else:
        r.locator('input[name=max]').fill(a); r.locator('input[name=min]').fill(b)
def altra(pg): pg.click('button[data-action=altra-lettura]'); pg.wait_for_timeout(150)
def media(pg): return pg.inner_text('#media-letture')
def salva(pg, attesa=700): pg.locator('form[data-form=misura] button[type=submit]').first.click(); pg.wait_for_timeout(attesa)
def ultima(pg, oid, tipo):
    return pg.evaluate("([o, t]) => { const m = misure(o, t); const x = m[m.length - 1]; return x ? { valore: x.valore, letture: x.letture || null, n: m.length } : null; }", [oid, tipo])
def tipo(pg, k):
    lab = pg.locator(f'form[data-form=misura] label:has(input[name=tipo_par][value={k}])')
    if not lab.is_visible(): pg.locator('form[data-form=misura] [data-action=chips-tutte]').click(); pg.wait_for_timeout(150)   # «Altre…», come farebbe una persona
    lab.click(); pg.wait_for_timeout(250)

def niente_fuori(pg, cosa):
    largo = pg.evaluate("() => document.documentElement.scrollWidth - innerWidth")
    assert largo <= 0, cosa + ': la pagina esce di lato di %d px' % largo
    W = pg.evaluate("innerWidth")
    r = pg.evaluate("() => [...document.querySelectorAll('#box-letture input, #box-letture button, [data-action=altra-lettura]')].map(e => { const r = e.getBoundingClientRect(); return [r.left, r.right, r.width, e.name || e.innerText]; })")
    for a in r:
        assert a[0] >= 0 and a[1] <= W + 0.5, cosa + ': fuori schermo ' + str(a)
        if a[3] in ('max', 'min', 'valore'): assert a[2] >= 60, cosa + ': casella troppo stretta ' + str(a)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
    pg = apri(b)
    gid = pg.evaluate("S.ospiti.find(o => o.nome === 'Giovanni P.').id")
    vecchie = pg.evaluate("([o]) => misure(o, 'pressione').length", [gid])

    # 1. la pressione ha due caselle con la tastiera dei numeri (sull'iPhone la «/» non c'è)
    vai(pg, '#/misura?ospite=' + gid + '&tipo=pressione')
    assert righe(pg) == 1 and pg.locator(R + ' input[name=max]').count() == 1 and pg.locator(R + ' input[name=min]').count() == 1
    assert pg.get_attribute(R + ' input[name=max]', 'inputmode') == 'numeric' and 'Massima' in pg.inner_text('form[data-form=misura]')
    assert pg.locator('label[for=f-valore]').count() == 1 and pg.locator('#f-valore').get_attribute('name') == 'max'
    scrivi(pg, 0, '130', '80')
    salva(pg)
    u = ultima(pg, gid, 'pressione')
    assert u['valore'] == '130/80' and u['letture'] is None and u['n'] == vecchie + 1, u
    bene('pressione: due caselle Massima / Minima con la tastiera dei numeri; una misura si salva come prima (130/80)')

    # 2. tre misurazioni → la media, calcolata mentre si scrive
    vai(pg, '#/misura?ospite=' + gid + '&tipo=pressione')
    assert 'Hai misurato più volte' in media(pg)
    scrivi(pg, 0, '130', '80'); altra(pg); scrivi(pg, 1, '126', '78')
    assert 'Media di 2 misurazioni: 128/79 mmHg' in media(pg), media(pg)
    altra(pg); scrivi(pg, 2, '128', '79')
    assert righe(pg) == 3 and 'Media di 3 misurazioni: 128/79 mmHg' in media(pg), media(pg)
    os.makedirs(CARTELLA, exist_ok=True)
    niente_fuori(pg, '390')
    pg.screenshot(path=os.path.join(CARTELLA, '173_misura_390.png'), full_page=True)
    salva(pg)
    u = ultima(pg, gid, 'pressione')
    assert u['valore'] == '128/79' and u['letture'] == ['130/80', '126/78', '128/79'], u
    t = pg.inner_text('main')
    assert '128/79 mmHg' in t and 'Media di 3: 130/80 · 126/78 · 128/79' in t, t[:600]
    assert pg.locator('.grafico').count() == 1
    bene('tre misurazioni: l\'app mostra la media mentre scrivi (128/79), salva UNA misura con la media e tiene le tre singole')
    pg.screenshot(path=os.path.join(CARTELLA, '173_storico_390.png'), full_page=True)

    # 3. arrotondamenti e decimali
    vai(pg, '#/misura?ospite=' + gid + '&tipo=pressione')
    scrivi(pg, 0, '131', '81'); altra(pg); scrivi(pg, 1, '130', '80'); salva(pg)
    assert ultima(pg, gid, 'pressione')['valore'] == '131/81'
    vai(pg, '#/misura?ospite=' + gid + '&tipo=temperatura')
    scrivi(pg, 0, '36,5'); altra(pg); scrivi(pg, 1, '36.8')
    assert '36,7' in media(pg), media(pg)
    salva(pg)
    assert ultima(pg, gid, 'temperatura')['valore'] == '36,7'
    vai(pg, '#/misura?ospite=' + gid + '&tipo=glicemia')
    scrivi(pg, 0, '110'); altra(pg); scrivi(pg, 1, '121'); salva(pg)
    assert ultima(pg, gid, 'glicemia')['valore'] == '116'
    bene('media arrotondata come si scrive: 131/81, temperatura 36,7 (con la virgola), glicemia 116')

    # 4. una riga in più lasciata vuota non conta; una riga a metà no
    vai(pg, '#/misura?ospite=' + gid + '&tipo=pressione')
    scrivi(pg, 0, '135', '85'); altra(pg); salva(pg)
    u = ultima(pg, gid, 'pressione')
    assert u['valore'] == '135/85' and u['letture'] is None, u
    vai(pg, '#/misura?ospite=' + gid + '&tipo=pressione')
    n0 = ultima(pg, gid, 'pressione')['n']
    scrivi(pg, 0, '135', '85'); altra(pg); pg.locator(R).nth(1).locator('input[name=max]').fill('130'); salva(pg, 400)
    assert 'massima e la minima' in pg.inner_text('#err-valore') and ultima(pg, gid, 'pressione')['n'] == n0
    bene('una misurazione in più lasciata vuota non conta; una scritta a metà (solo la massima) viene segnalata')

    # (dalla 1.8.5 quello che si stava scrivendo non si perde: per ripartire da un modulo vuoto serve «Annulla»)
    pg.click('form[data-form=misura] button:has-text("Annulla")'); pg.wait_for_timeout(400)

    # 5. «Togli», al massimo 5, cambio di tipo
    vai(pg, '#/misura?ospite=' + gid + '&tipo=pressione')
    for i in range(4): altra(pg)
    assert righe(pg) == 5 and pg.locator('[data-action=altra-lettura]').is_hidden()
    pg.locator(R).nth(1).locator('[data-action=togli-lettura]').click(); pg.wait_for_timeout(150)
    assert righe(pg) == 4 and pg.locator('[data-action=altra-lettura]').is_visible()
    assert pg.evaluate("[...document.querySelectorAll('#box-letture .lettura-num')].map(x => x.textContent).join()") == '1,2,3,4'
    assert pg.locator(R).first.locator('[data-action=togli-lettura]').count() == 0, 'la prima non si toglie'
    tipo(pg, 'peso')
    assert righe(pg) == 4 and pg.locator(R + ' input[name=valore]').count() == 4 and pg.locator(R + ' input[name=max]').count() == 0
    assert 'Valore' in pg.inner_text('label[for=f-valore]') and 'kg' in pg.inner_text('label[for=f-valore]')
    tipo(pg, 'pressione')
    assert pg.locator(R + ' input[name=max]').count() == 4
    bene('«Togli» rinumera; al massimo 5 misurazioni; cambiando tipo le righe diventano della forma giusta (1 o 2 caselle)')

    # 6. chi scrive «130/80» nella prima casella; valore insolito tra le misurazioni
    vai(pg, '#/misura?ospite=' + gid + '&tipo=pressione')
    pg.locator(R).first.locator('input[name=max]').fill('132/84'); salva(pg)
    assert ultima(pg, gid, 'pressione')['valore'] == '132/84'
    vai(pg, '#/misura?ospite=' + gid + '&tipo=pressione')
    n0 = ultima(pg, gid, 'pressione')['n']
    scrivi(pg, 0, '130', '80'); altra(pg); scrivi(pg, 1, '310', '80'); salva(pg, 500)
    assert pg.locator('.finestra').count() == 1 and '310/80' in pg.inner_text('.finestra'), 'finestra del valore insolito'
    pg.click('.finestra button:has-text("Correggo")'); pg.wait_for_timeout(300)
    assert ultima(pg, gid, 'pressione')['n'] == n0
    scrivi(pg, 1, '131', '80'); salva(pg)
    assert ultima(pg, gid, 'pressione')['valore'] == '131/80'
    bene('«130/80» scritto in una casella sola va bene; un valore insolito tra le misurazioni chiede di ricontrollare')

    # 7. «Altro»: testo libero, una misura sola va; la media chiede numeri
    vai(pg, '#/misura?ospite=' + gid + '&tipo=pressione')
    tipo(pg, 'altro'); pg.fill('input[name=altro_par]', 'Circonferenza vita')
    scrivi(pg, 0, '92'); altra(pg); scrivi(pg, 1, '94'); salva(pg)
    assert ultima(pg, gid, 'Circonferenza vita')['valore'] == '93'
    bene('anche per una misura «Altro» si può fare la media')

    # 8. le misure di prima (senza «letture») si vedono come prima
    vai(pg, '#/parametro/' + gid + '/pressione')
    assert pg.evaluate("([o]) => misure(o, 'pressione').filter(x => !x.letture).length", [gid]) >= vecchie
    vai(pg, '#/ospite/' + gid)
    assert 'Misure' in pg.inner_text('main') and 'Circonferenza vita 93' in pg.inner_text('main')
    bene('le misure già presenti si vedono come prima; la scheda dell\'ospite mostra l\'ultima')

    # 9. testo grande, 390 e 320
    for (W, H) in [(390, 844), (320, 568)]:
        q = apri(b, W, H, grande=True)
        oid = q.evaluate("S.ospiti[0].id")
        vai(q, '#/misura?ospite=' + oid + '&tipo=pressione')
        scrivi(q, 0, '130', '80'); altra(q); scrivi(q, 1, '126', '78'); altra(q)
        niente_fuori(q, '%d grande' % W)
        x = q.evaluate("() => [...document.querySelectorAll('#box-letture input[name=max]')].map(e => Math.round(e.getBoundingClientRect().width))")
        assert len(set(x)) == 1, 'caselle non in colonna: ' + str(x)
        q.screenshot(path=os.path.join(CARTELLA, '173_misura_%d_grande.png' % W), full_page=True)
        assert not q.errs, q.errs
    bene('390×844 e 320×568 con «Testo più grande»: caselle larghe abbastanza, niente fuori schermo')

    assert not pg.errs, pg.errs
    bene('nessun errore nelle pagine')
    b.close()
print(superate, 'prove superate')
