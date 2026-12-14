#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Prova automatica di Kenosis 1.7: le ricette che arrivano dalla posta del medico (Playwright).
# Vedi tests/LEGGIMI.md. Solo dati di esempio e ricette inventate, sul sito locale http://localhost:8770.
# Le ricette entrano come le manda lo script della posta (applicaArrivo), senza servizio.
import os, datetime
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

CHROME = os.environ.get('CHROME') or None
URL = 'http://localhost:8770/nuova/index.html'
ROMA = ZoneInfo('Europe/Rome')
ADESSO = datetime.datetime(2026, 12, 9, 10, 40, tzinfo=ROMA)
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1')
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

def arriva(pg, n, nre, cf, quando=None, medico='Dott.ssa Maria ESEMPIO'):
    """Una ricetta come la manda lo script; n = un numero per fare l'id dell'arrivo."""
    q = (quando or ADESSO).astimezone(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    return pg.evaluate("""async ([id, d]) => { const r = await applicaArrivo(d, id); dopoModifica(); render(); return r; }""",
        ['fa' + ('%030x' % n), {'v': 1, 'tipo': 'ricetta', 'fonte': 'email', 'nre': nre, 'data': (quando or ADESSO).strftime('%Y-%m-%d'), 'cf': cf, 'medico': medico,
                                'oggetto': 'Notifica avvenuto invio Promemoria', 'mittente': medico, 'ricevuto': q}])

def titolo(pg): return pg.evaluate("() => (document.querySelector('h1') || {}).innerText || ''").strip()

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
    pg = apri(b)
    gid = pg.evaluate("S.ospiti.find(o => o.nome === 'Giovanni P.').id")
    mid = pg.evaluate("S.ospiti.find(o => o.nome === 'Maria R.').id")

    # 1. il codice fiscale nella scheda dell'ospite
    vai(pg, '#/nuovo-ospite?id=' + gid)
    assert pg.locator('#f-cf').count() == 1 and 'riconoscere le ricette' in pg.inner_text('main')
    pg.fill('#f-cf', 'rssgnn 51')
    pg.locator('form[data-form=ospite] button[type=submit]').first.click(); pg.wait_for_timeout(500)
    assert '16 tra lettere e numeri' in pg.inner_text('#err-cf'), pg.inner_text('main')[:300]
    pg.fill('#f-cf', 'rss gnn 51c14 e506x')
    pg.locator('form[data-form=ospite] button[type=submit]').first.click(); pg.wait_for_timeout(700)
    assert pg.evaluate(f"ospite('{gid}').cf") == 'RSSGNN51C14E506X'
    bene('scheda ospite: «Codice fiscale» facoltativo, controllato (16 caratteri), salvato senza spazi e in maiuscolo')

    # 2. arriva una ricetta di Giovanni: abbinata da sola, in Oggi con «Ritirata»
    assert arriva(pg, 1, '160A11111111111', 'RSSG') is True
    v = pg.evaluate("S.voci.find(v => v.ricetta && v.ricetta.nre === '160A11111111111')")
    assert v['ospiteId'] == gid and v['nome'] == 'Ritirare la ricetta in farmacia' and v['attiva'] and v['prossima'] == '2026-12-09' and 'auto' not in v, v
    vai(pg, '#/oggi')
    riga = pg.locator('.cosa', has_text='Ritirare la ricetta in farmacia')
    assert riga.count() == 1 and 'Giovanni P.' in riga.inner_text() and riga.locator('button.cosa-az').inner_text().strip() == 'Ritirata', pg.inner_text('main')[:600]
    bene('ricetta con le lettere del codice fiscale di Giovanni: abbinata da sola, in Oggi «Ritirare la ricetta in farmacia · Giovanni P.» con «Ritirata»')
    # la stessa ricetta di nuovo (o inoltrata da Rita): non entra due volte
    assert arriva(pg, 2, '160A11111111111', 'RSSG') is False
    assert pg.evaluate("S.voci.filter(v => v.ricetta && v.ricetta.nre === '160A11111111111').length") == 1
    bene('la stessa ricetta che arriva due volte (o inoltrata) conta una volta sola')
    # una ricetta vecchia (la prima lettura dello script rilegge 400 giorni): non entra
    assert arriva(pg, 3, '160A22222222222', 'RSSG', ADESSO - datetime.timedelta(days=30)) is False
    bene('una ricetta di un mese fa non entra (è già stata ritirata)')

    # 3. la pagina della ricetta: numero grande, data, medico; Segna come ritirata
    tocca = lambda sel: (pg.locator(sel).first.click(), pg.wait_for_timeout(500))
    tocca('.cosa:has-text("Ritirare la ricetta") a.cosa-link')
    t = pg.inner_text('main')
    assert titolo(pg) == 'Ricetta da ritirare' and '160A 1111 1111 111' in t and 'tessera sanitaria di Giovanni P.' in t and 'P..' not in t and 'Dott.ssa Maria ESEMPIO' in t, t[:500]
    assert 'Si ripete' not in t and 'Modifica' not in t
    bene('pagina della ricetta: numero grande a gruppi di 4, «bastano questo numero e la tessera sanitaria di Giovanni P.», medico, data')
    tocca('a.btn-primary:has-text("Segna come ritirata")')
    assert titolo(pg) == 'Ritirata in farmacia' and 'nelle ricette di Giovanni P.' in pg.inner_text('main')
    tocca('form[data-form=segna] button[type=submit]')
    assert pg.evaluate("S.voci.find(v => v.ricetta && v.ricetta.nre === '160A11111111111').attiva") is False
    vai(pg, '#/oggi')
    assert pg.locator('.cosa', has_text='Ritirare la ricetta').count() == 0
    bene('«Segna come ritirata» → sparisce da Oggi')
    vai(pg, '#/ospite/' + gid)
    assert 'Ricette' in pg.inner_text('main') and 'Ultima del' in pg.inner_text('main')
    tocca('a.gi[href$="/ricette"]')
    t = pg.inner_text('main')
    assert titolo(pg) == 'Ricette' and 'Già ritirate' in t and 'Nessuna ricetta da ritirare' in t, t
    bene('scheda di Giovanni → «Ricette»: quella ritirata è tra «Già ritirate»')

    # 4. lettere che nessuno ha: si chiede di chi è, e poi si ricorda
    assert arriva(pg, 4, '160A33333333333', 'MRRS') is True
    vai(pg, '#/oggi')
    riga = pg.locator('.cosa', has_text='Ricetta da ritirare: di chi è?')
    assert riga.count() == 1, pg.inner_text('main')[:600]
    riga.locator('a.cosa-link').click(); pg.wait_for_timeout(500)
    t = pg.inner_text('main')
    assert 'Di chi è?' in t and 'MRRS…' in t and pg.locator('button[data-action=ricetta-ospite]').count() == 2, t[:600]
    assert pg.locator(f'button[data-action=ricetta-ospite][data-ospite="{gid}"]').count() == 0
    bene('lettere sconosciute: in Oggi «Ricetta da ritirare: di chi è?», nella pagina la scelta tra gli ospiti (non Giovanni, che ha un codice fiscale con altre lettere)')
    pg.locator(f'button[data-action=ricetta-ospite][data-ospite="{mid}"]').click(); pg.wait_for_timeout(600)
    assert pg.evaluate(f"voce(S.voci.find(v => v.ricetta && v.ricetta.nre === '160A33333333333').id).ospiteId") == mid
    assert pg.evaluate(f"ospite('{mid}').cfIniziali") == 'MRRS'
    assert 'Maria R.' in pg.inner_text('header') or 'Maria R.' in pg.inner_text('main')
    assert arriva(pg, 5, '160A44444444444', 'MRRS') is True
    assert pg.evaluate("S.voci.find(v => v.ricetta && v.ricetta.nre === '160A44444444444').ospiteId") == mid
    bene('assegnata a Maria R.: la ricetta dopo con le stesse lettere è già di Maria, da sola')
    # due ospiti con le stesse lettere: si chiede (non si indovina)
    pg.evaluate(f"async () => {{ const o = ospite('{gid}'); o.cfIniziali = 'ZZZZ'; await salva('ospiti', o); const m = ospite('{mid}'); m.cfIniziali = 'ZZZZ'; await salva('ospiti', m); }}")
    pg.evaluate(f"async () => {{ const o = ospite('{gid}'); o.cf = null; await salva('ospiti', o); }}")
    assert arriva(pg, 6, '160A55555555555', 'ZZZZ') is True
    assert pg.evaluate("S.voci.find(v => v.ricetta && v.ricetta.nre === '160A55555555555').ospiteId") is None
    bene('due ospiti con le stesse lettere: non indovina, chiede di chi è')

    # 5. niente fornitori finti, nessun errore
    assert pg.evaluate("S.voci.filter(v => v.ricetta).every(v => !v.auto && !v.proposta && v.categoria === 'Salute ospiti')")
    vai(pg, '#/scadenze?vista=posta'); vai(pg, '#/fornitori')
    assert 'ESEMPIO' not in pg.inner_text('main')
    bene('le ricette non finiscono tra fatture, posta da controllare e fornitori')
    assert not pg.errs, pg.errs
    pg.context.close()

    # 6. a 320 × 568 con il testo grande: la pagina della ricetta sta nello schermo
    pg = apri(b, 320, 568, True)
    arriva(pg, 7, '160A66666666666', 'XXXX')
    vai(pg, '#/voce/' + pg.evaluate("S.voci.find(v => v.ricetta).id"))
    fuori = pg.evaluate("() => [...document.querySelectorAll('main *')].filter(e => e.getBoundingClientRect().right > innerWidth + 1).map(e => e.className || e.tagName).slice(0, 5)")
    assert not fuori, fuori
    assert pg.locator('.nre').bounding_box()['y'] < 400
    bene('320 × 568 con il testo grande: niente esce dallo schermo, il numero si vede subito')
    assert not pg.errs, pg.errs
    pg.context.close()
    b.close()
print(superate, 'prove superate')
