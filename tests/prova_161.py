#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Prova automatica di Kenosis 1.6.1 (Playwright). Vedi tests/LEGGIMI.md.
# Solo con i dati di esempio, senza servizio: serve il sito locale su http://localhost:8770.
#
#  1. Niente cose da toccare una sopra l'altra (nella 1.6 «Aggiungi» copriva «Altro» in Oggi),
#     a 390 × 844 e 320 × 568, con e senza «Testo più grande».
#  2. «Indietro» non ripassa dai passi già conclusi: dopo «Salva» non torna sul modulo,
#     sulla stessa pagina o su «Cosa vuoi aggiungere?».
#  3. La pagina di «Altro» si chiama «Altro»; il giro delle medicine dice per intero le altre ore;
#     sotto le schede di Scadenze niente spazio vuoto.
import os, sys, datetime
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

CHROME = os.environ.get('CHROME') or None
URL = 'http://localhost:8770/nuova/index.html'
ROMA = ZoneInfo('Europe/Rome')
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1')
superate = 0
def bene(t):
    global superate
    superate += 1
    print('ok', t, flush=True)

# Due cose da toccare che si sovrappongono. Le barre fisse o «attaccate» (Salva/Annulla in fondo ai moduli,
# la barra delle sezioni) passano sopra il contenuto per scelta: si confrontano solo tra loro.
# Quello che sta dentro un «Più avanti» chiuso non si vede e non conta.
JS_SOVRAPPOSTI = r"""
() => {
  const SEL = 'a[href], button, input, select, textarea, summary, [role=button], [data-action], label.btn';
  const visibile = e => { const cs = getComputedStyle(e); return cs.visibility !== 'hidden' && cs.display !== 'none' && parseFloat(cs.opacity) > 0.05; };
  let cand = [];
  for (let e of document.querySelectorAll(SEL)) {
    if (e.closest('[inert], [hidden], .hidden, template, #toast')) continue;
    if (e.matches('input[type=hidden]')) continue;
    if (e.matches('input[type=radio], input[type=checkbox], input[type=file]')) {
      const l = e.closest('label');
      if (l) e = l;
      else { const r = e.getBoundingClientRect(); if (r.width < 4 || r.height < 4 || !visibile(e)) continue; }
    }
    cand.push(e);
  }
  cand = [...new Set(cand)];
  const ins = new Set(cand);
  const esterni = cand.filter(e => { for (let p = e.parentElement; p; p = p.parentElement) if (ins.has(p)) return false; return true; });
  const fisso = e => { for (let p = e; p; p = p.parentElement) { const ps = getComputedStyle(p).position; if (ps === 'fixed' || ps === 'sticky') return true; } return false; };
  const chiuso = e => { for (let d = e.closest('details'); d; d = d.parentElement && d.parentElement.closest('details')) if (!d.open && !e.closest('summary')) return true; return false; };
  const vis = esterni.filter(e => { const r = e.getBoundingClientRect(); return r.width >= 1 && r.height >= 1 && visibile(e) && !chiuso(e); });
  const nome = e => (e.getAttribute('aria-label') || e.innerText || e.getAttribute('name') || e.tagName).replace(/\s+/g, ' ').trim().slice(0, 30);
  const out = [];
  for (let i = 0; i < vis.length; i++) for (let j = i + 1; j < vis.length; j++) {
    const a = vis[i], b = vis[j];
    if (fisso(a) !== fisso(b) || a.contains(b) || b.contains(a)) continue;
    const ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect();
    const ox = Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left), oy = Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top);
    if (ox > 1 && oy > 1) out.push('«' + nome(a) + '» × «' + nome(b) + '» (' + Math.round(ox) + '×' + Math.round(oy) + ' px)');
  }
  return out;
}
"""

def apri(b, W=390, H=844, grande=False):
    ctx = b.new_context(viewport={'width': W, 'height': H}, device_scale_factor=1, locale='it-IT', timezone_id='Europe/Rome', user_agent=UA)
    pg = ctx.new_page()
    pg.clock.set_system_time(datetime.datetime(2026, 12, 4, 10, 30, tzinfo=ROMA))   # un venerdì mattina, come le schermate
    pg.add_init_script("Object.defineProperty(navigator, 'standalone', { get: () => true });")
    errs = []
    pg.on('pageerror', lambda e: errs.append('PAGEERROR ' + str(e)))
    pg.goto(URL); pg.wait_for_selector('#app main, #app header'); pg.wait_for_timeout(600)
    pg.click('button[data-action=acc-esempio]')
    pg.wait_for_function("() => location.hash.startsWith('#/oggi') && document.querySelector('h1') && document.querySelector('h1').innerText.trim() === 'Oggi'", timeout=20000)
    pg.wait_for_timeout(800)
    if grande:
        pg.evaluate("async () => { await setKV('grande', true); render(); }"); pg.wait_for_timeout(300)
    pg.errs = errs
    return pg

def vai(pg, h, attesa=450):
    pg.evaluate("h => { if (location.hash === h) render(); else location.hash = h; }", h); pg.wait_for_timeout(attesa)

def titolo(pg): return pg.evaluate("() => (document.querySelector('h1') || {}).innerText || ''").strip()
def tocca(pg, sel, attesa=500): pg.locator(sel).first.click(); pg.wait_for_timeout(attesa)
def indietro(pg):
    b = pg.locator('header button.indietro[data-action=indietro]')
    assert b.count() == 1, 'manca «Indietro» in ' + titolo(pg)
    et = b.inner_text().strip(); b.click(); pg.wait_for_timeout(500)
    return et

# ------------------------------------------------------------------ 1. sovrapposizioni
def prova_sovrapposti(b):
    for W, H, grande in [(390, 844, False), (320, 568, False), (390, 844, True), (320, 568, True)]:
        pg = apri(b, W, H, grande)
        ids = pg.evaluate("""() => ({
          ospite: S.ospiti[0] && S.ospiti[0].id,
          voce: (S.voci.find(v => !v.proposta && !v.scartata && !ePagamento(v) && v.attiva !== false) || {}).id,
          vocepag: (S.voci.find(v => !v.proposta && !v.scartata && ePagamento(v) && v.attiva !== false && !v.domiciliato) || {}).id,
          arrivo: (S.voci.find(v => v.proposta) || {}).id, farmaco: (S.farmaci.find(f => !f.bisogno) || {}).id,
          pagamenti: (S.servizi.find(s => s.tipo === 'pagamenti') || {}).id, oggi: oggi() })""")
        rotte = ['#/oggi', '#/oggi?t=dopo', '#/oggi?t=fatto', '#/scadenze', '#/scadenze?vista=fare', '#/scadenze?vista=posta', '#/scadenze?vista=fatte',
                 '#/aggiungi', '#/aggiungi?da=casa', '#/nuova-voce', '#/avviso-pagamento', '#/casa', '#/ospiti', '#/messaggi', '#/fatto',
                 '#/impostazioni', '#/avvisi', '#/collegamenti', '#/voce/' + str(ids['voce']), '#/voce/' + str(ids['vocepag']),
                 '#/segna?voce=' + str(ids['vocepag']), '#/ospite/' + str(ids['ospite']), '#/arrivo/' + str(ids['arrivo']),
                 '#/farmaco/' + str(ids['farmaco']), '#/servizio/' + str(ids['pagamenti']), '#/giro/' + ids['oggi'] + '/0800', '#/nota']
        vai(pg, '#/impostazioni', 300)
        trovati = []
        for r in rotte:
            vai(pg, r)
            pg.evaluate("() => window.scrollTo(0, 0)"); pg.wait_for_timeout(60)
            for s in pg.evaluate(JS_SOVRAPPOSTI):
                trovati.append(r + ': ' + s)
        assert not pg.errs, pg.errs
        assert not trovati, f'{W}×{H}{" testo grande" if grande else ""}: cose da toccare una sopra l\'altra:\n  ' + '\n  '.join(trovati)
        pg.context.close()
        bene(f'{W}×{H}{" con il testo grande" if grande else ""}: niente una sopra l\'altra in {len(rotte)} pagine')
    # e in Oggi «Altro» sta tutto sopra «Aggiungi», con un po' di spazio, senza uscire verso l'ora dell'iPhone
    pg = apri(b, 390, 844)
    a = pg.evaluate("() => { const r = s => document.querySelector(s).getBoundingClientRect(); return { altro: r('.oggi-testa .altro'), agg: r('.oggi-testa .pill.pieno'), testa: r('.oggi-testa') }; }")
    assert a['agg']['top'] - a['altro']['bottom'] >= 6, a
    assert a['altro']['top'] >= a['testa']['top'] + 8, a
    pg.context.close()
    bene('Oggi: «Altro» sopra «Aggiungi» con almeno 6 px liberi, e non sporge verso il bordo in alto')

# ------------------------------------------------------------------ 2. «Indietro»
def prova_indietro(b):
    pg = apri(b)
    # una cosa nuova da Aggiungi: dopo «Salva», Indietro porta a Oggi, non a «Cosa vuoi aggiungere?»
    tocca(pg, '.oggi-testa .pill.pieno'); assert titolo(pg) == 'Cosa vuoi aggiungere?'
    tocca(pg, 'a.riq[href="#/nuova-voce"]')
    pg.fill('input[name=nome]', 'Prova di Indietro'); tocca(pg, 'form[data-form] button[type=submit]', 800)
    assert titolo(pg) == 'Prova di Indietro', titolo(pg)
    et = indietro(pg)
    assert et == 'Oggi' and titolo(pg) == 'Oggi', (et, titolo(pg))
    bene('cosa nuova da Aggiungi → Salva → «Indietro ‹ Oggi» porta a Oggi (non a «Cosa vuoi aggiungere?»)')
    # lo stesso per le pagine che dopo «Salva» tornano da sole indietro (qui: una pagina di diario)
    tocca(pg, '.oggi-testa .pill.pieno'); tocca(pg, 'a.riq[href="#/nota"]')
    pg.fill('textarea[name=testo]', 'Nota di prova per Indietro'); tocca(pg, 'form[data-form] button[type=submit]', 800)
    assert titolo(pg) == 'Oggi', 'dopo aver salvato una nota da Aggiungi si torna a Oggi, non a: ' + titolo(pg)
    bene('pagina di diario da Aggiungi → Salva → si torna a Oggi')
    # chi cambia idea su un modulo non salvato torna alla scelta, poi a Oggi
    tocca(pg, '.oggi-testa .pill.pieno'); tocca(pg, 'a.riq[href="#/avviso-pagamento"]')
    assert indietro(pg) == 'Aggiungi' and titolo(pg) == 'Cosa vuoi aggiungere?', titolo(pg)
    assert indietro(pg) == 'Oggi' and titolo(pg) == 'Oggi', titolo(pg)
    bene('modulo lasciato a metà: Indietro torna a «Cosa vuoi aggiungere?», poi a Oggi')
    # Modifica → Salva: un solo «Indietro» basta (prima il primo tocco restava sulla stessa pagina)
    tocca(pg, 'nav.bottom a[href="#/scadenze"]'); tocca(pg, 'main a[href^="#/voce/"]')
    nome = titolo(pg)
    tocca(pg, 'main a[href*="nuova-voce?id="]'); tocca(pg, 'form[data-form] button[type=submit]', 800)
    assert titolo(pg) == nome, titolo(pg)
    et = indietro(pg)
    assert et == 'Scadenze' and titolo(pg) == 'Scadenze', (et, titolo(pg))
    bene('scadenza → Modifica → Salva → un solo «Indietro ‹ Scadenze» porta a Scadenze')
    tocca(pg, 'nav.bottom a[href="#/ospiti"]'); tocca(pg, 'main a[href^="#/ospite/"]')
    nome = titolo(pg)
    tocca(pg, 'main a:has-text("Modifica"), header a:has-text("Modifica")'); tocca(pg, 'form[data-form] button[type=submit]', 800)
    assert titolo(pg) == nome, titolo(pg)
    et = indietro(pg)
    assert et == 'Ospiti' and titolo(pg) == 'Ospiti', (et, titolo(pg))
    bene('ospite → Modifica → Salva → un solo «Indietro ‹ Ospiti» porta a Ospiti')
    # da un giro di medicine all'altro e poi Indietro: si torna a Oggi, non al giro di prima
    tocca(pg, 'nav.bottom a[href="#/oggi"]')
    vai(pg, '#/giro/' + pg.evaluate('oggi()') + '/0800')
    tocca(pg, 'main a.gi[href$="/1300"]')
    assert titolo(pg) == 'Medicine delle 13:00', titolo(pg)
    et = indietro(pg)
    assert et == 'Oggi' and titolo(pg) == 'Oggi', (et, titolo(pg))
    bene('giro delle 8 → «Medicine delle 13:00» → Indietro porta a Oggi')
    # aperta da un avviso (nessuna pagina prima): Indietro porta a Oggi
    pg.goto(URL + '#/voce/' + pg.evaluate("S.voci.find(v => !v.proposta && !v.scartata && v.attiva !== false).id")); pg.wait_for_timeout(1500)
    et = indietro(pg)
    assert et == 'Oggi' and titolo(pg) == 'Oggi', (et, titolo(pg))
    bene('pagina aperta da un avviso: «Indietro ‹ Oggi» porta a Oggi')
    assert not pg.errs, pg.errs
    pg.context.close()

# ------------------------------------------------------------------ 3. le piccole cose
def prova_piccole(b):
    pg = apri(b)
    tocca(pg, '.oggi-testa .altro')
    assert titolo(pg) == 'Altro', 'la pagina di «Altro» si chiama ' + titolo(pg)
    tocca(pg, 'a[href="#/avvisi"]')
    assert pg.locator('header button.indietro').inner_text().strip() == 'Altro'
    bene('«Altro» apre la pagina «Altro»; dalle sue pagine «Indietro ‹ Altro»')
    # il codice della pagina senza i commenti: le frasi che l'app può mostrare
    import re, urllib.request
    testo = urllib.request.urlopen(URL).read().decode('utf-8')
    testo = re.sub(r'/\*.*?\*/', '', testo, flags=re.S)
    testo = '\n'.join(l for l in testo.split('\n') if not l.strip().startswith('//'))
    for vecchio in ['Impostazioni → Notifiche', 'Impostazioni → Collegamenti', 'Su questo dispositivo', 'Senza sincronizzazione']:
        assert vecchio not in testo, vecchio
    bene('istruzioni con il nome del pulsante («Altro → …»), niente «dispositivo» e «sincronizzazione»')
    vai(pg, '#/giro/' + pg.evaluate('oggi()') + '/0800')
    t = pg.inner_text('main')
    assert 'Le altre ore' in t and 'Medicine delle 13:00' in t and '2 da dare' in t, t[-300:]
    prima = pg.evaluate("() => { const m = [...document.querySelectorAll('main > *')]; const k = m.findIndex(e => e.classList.contains('sec') && e.innerText.includes('Le altre ore')); const d = m.findIndex(e => e.classList.contains('dose')); return [k, d]; }")
    assert prima[1] >= 0 and prima[0] > prima[1], 'le altre ore vanno dopo le medicine da dare: ' + str(prima)
    bene('giro: in fondo «Le altre ore → Medicine delle 13:00 · 2 da dare» (prima c\'era solo «13:00 ›» in alto)')
    vai(pg, '#/scadenze')
    g = pg.evaluate("() => document.querySelector('main .sec').getBoundingClientRect().top - document.querySelector('main .segm').getBoundingClientRect().bottom")
    assert 16 <= g <= 30, g
    bene(f'Scadenze: tra le schede e il primo titolo {round(g)} px (prima 48)')
    assert not pg.errs, pg.errs
    pg.context.close()

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
    for f in [prova_sovrapposti, prova_indietro, prova_piccole]:
        f(b)
    b.close()
print(superate, 'prove superate')
