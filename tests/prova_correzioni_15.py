# Prove delle correzioni della 1.5 (una per ogni errore corretto). Vedi tests/LEGGIMI.md.
# Ogni controllo è un'asserzione: se qualcosa torna come prima, la prova si ferma con l'errore.
import os, sys, json
from playwright.sync_api import sync_playwright
CHROME = os.environ.get('CHROME') or None
B = 'http://localhost:8770/nuova/'
ok = 0
def bene(nome):
    global ok; ok += 1; print('ok', nome)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
    def pagina(w, h):
        ctx = b.new_context(viewport={'width': w, 'height': h}, locale='it-IT', timezone_id='Europe/Rome', has_touch=True, is_mobile=True)
        pg = ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(B + 'index.html'); pg.wait_for_timeout(900)
        pg.click('button[data-action=acc-esempio]'); pg.wait_for_timeout(1500)
        return pg, errs
    vai = lambda pg, h, t=500: (pg.evaluate("h => { location.hash = h }", h), pg.wait_for_timeout(t))
    errori = []

    # 1) nome dell'app nelle notifiche e sulla schermata Home: «Kenosis», non «Kenosis 1.0»
    pg, e = pagina(390, 844); errori += e
    assert pg.get_attribute('meta[name=apple-mobile-web-app-title]', 'content') == 'Kenosis'
    man = json.loads(pg.evaluate("fetch('manifest.webmanifest').then(r => r.text())"))
    assert man['short_name'] == 'Kenosis' and man['name'] == 'Kenosis', man
    bene('nome dell\'app: Kenosis')

    # 2) schede di Oggi: il numero non tocca il bordo della scheda (390 e 320)
    for (w, h) in [(390, 844), (320, 568)]:
        q, e = pagina(w, h); errori += e
        for t in ['adesso', 'dopo', 'fatto']:
            vai(q, '#/oggi?t=' + t)
            m = q.evaluate("""() => [...document.querySelectorAll('.schede a')].map(a => { const p = a.getBoundingClientRect(), i = a.querySelector('i'); if (!i) return 99;
              const r = i.getBoundingClientRect(); return Math.min(r.left - p.left, p.right - r.right, r.top - p.top, p.bottom - r.bottom); })""")
            assert min(m) >= 4, (w, t, m)
        q.context.close()
    bene('schede di Oggi: il numero resta dentro, anche a 320 px')

    # 3) «pagato» per sbaglio: si annulla anche dopo che il messaggio è sparito, e la scadenza torna com'era
    vid = pg.evaluate("""async () => {
      const v = S.voci.find(v => ePagamento(v) && v.attiva !== false && !v.domiciliato);
      const prima = v.prossima;
      const e = { id: uid(), voceId: v.id, data: oggi(), ora: oraAdesso(), chi: utente(), tipo: 'pagato', importo: v.importo, scadenza: v.prossima, nome: v.nome, creato: adesso() };
      await salva('eventi', e);
      if (v.ric) v.prossima = prossimaDopo(v, oggi()); else { v.attiva = false; v.chiusaIl = oggi(); }
      await salva('voci', v); window._prima = prima; return v.id; }""")
    vai(pg, '#/voce/' + vid)
    assert pg.is_visible('.ultima-volta .uv-annulla'), 'manca «Annulla» in cima alla pagina'
    assert pg.is_visible('.gestisci .gi:has-text("Modifica")') and pg.is_visible('.gestisci .gi:has-text("Elimina")'), 'Modifica ed Elimina devono stare insieme, in vista'
    pg.click('.ultima-volta .uv-annulla'); pg.wait_for_timeout(400)
    st = pg.evaluate("id => { const v = voce(id); return { attiva: v.attiva !== false, prossima: v.prossima, eventi: S.eventi.filter(e => e.voceId === id && e.tipo === 'pagato').length, prima: window._prima }; }", vid)
    assert st['attiva'] and st['prossima'] == st['prima'] and st['eventi'] == 0, st
    assert 'Tolto' in pg.inner_text('#toast-t')
    pg.click('#toast-b'); pg.wait_for_timeout(400)
    assert pg.evaluate("id => S.eventi.filter(e => e.voceId === id && e.tipo === 'pagato').length", vid) == 1, 'l\'«Annulla» del messaggio deve rimettere il pagato'
    bene('pagato per sbaglio: annullabile in ogni momento, la scadenza torna com\'era (e si può rimettere)')

    # 4) campi data: riquadro disegnato dall'app, sempre intero, data in formato breve; le scorciatoie lo aggiornano
    for (w, h) in [(390, 844), (320, 568)]:
        q, e = pagina(w, h); errori += e
        vai(q, '#/nuova-voce')
        box = q.evaluate("""() => { const b = document.querySelector('.campo-data .data-box'); const r = b.getBoundingClientRect(), p = b.parentElement.getBoundingClientRect();
          const i = b.querySelector('input'), ir = i.getBoundingClientRect();
          return { testo: b.innerText.trim(), dentro: r.left >= p.left - 1 && r.right <= p.right + 1, h: r.height, copre: Math.abs(ir.width - r.width) <= 3 && Math.abs(ir.height - r.height) <= 3, fs: parseFloat(getComputedStyle(i).fontSize) }; }""")
        assert box['dentro'] and box['h'] >= 48 and box['copre'] and box['fs'] >= 16, box
        assert box['testo'].split(' ')[0] in ['lun', 'mar', 'mer', 'gio', 'ven', 'sab', 'dom'], box
        q.click('.rapide button:has-text("Tra una settimana")'); q.wait_for_timeout(200)
        t2 = q.inner_text('.campo-data .data-vista')
        val = q.input_value('.campo-data input[type=date]')
        atteso = q.evaluate("v => fmtBreve(v)", val)
        assert t2 == atteso and q.inner_text('.data-letta') == 'Tra 7 giorni', (t2, atteso, q.inner_text('.data-letta'))
        # in due colonne (giorno e ora della visita) i riquadri restano dentro lo schermo
        oid = q.evaluate("S.ospiti[0].id")
        vai(q, '#/nuova-visita?ospite=' + oid)
        fuori = q.evaluate("() => [...document.querySelectorAll('.data-box')].filter(b => b.getBoundingClientRect().right > document.documentElement.clientWidth - 8).length")
        assert fuori == 0, (w, fuori)
        q.context.close()
    bene('campi data: interi, nello stesso formato breve, anche a 320 px e in due colonne')

    # 5) chat: chi legge più su resta lì quando arriva un messaggio; chi è in fondo va in fondo
    pg.evaluate("""async () => { const ora = Date.now();
      for (let i = 0; i < 25; i++) await salva('messaggi', { id: uid(), tipo: 'msg', da: ['Rita', 'Michele'][i % 2], testo: 'Messaggio di prova numero ' + i + ', abbastanza lungo da andare su due righe.', quando: new Date(ora - (100 - i) * 60000).toISOString(), creato: adesso() }); }""")
    vai(pg, '#/messaggi', 900)
    fondo = pg.evaluate("document.documentElement.scrollHeight - innerHeight")
    assert abs(pg.evaluate("scrollY") - fondo) < 5, 'all\'apertura la chat va in fondo'
    pg.evaluate("window.scrollTo(0, 300)"); pg.wait_for_timeout(250)
    pg.evaluate("async () => { await salva('messaggi', { id: uid(), tipo: 'msg', da: 'Rita', testo: 'Nuovo mentre leggo', quando: new Date().toISOString(), creato: adesso() }); render(); }")
    pg.wait_for_timeout(500)
    assert abs(pg.evaluate("scrollY") - 300) < 5, ('la chat non deve tornare giù da sola', pg.evaluate("scrollY"))
    assert pg.is_visible('#chat-nuovi'), 'deve comparire «Nuovi messaggi»'
    for _ in range(3):   # anche gli aggiornamenti successivi (ogni pochi secondi) non la spostano
        pg.evaluate("render()"); pg.wait_for_timeout(150)
    assert abs(pg.evaluate("scrollY") - 300) < 5
    pg.click("#chat-nuovi"); pg.wait_for_timeout(1500)
    fondo = pg.evaluate("document.documentElement.scrollHeight - innerHeight")
    assert abs(pg.evaluate("scrollY") - fondo) < 5
    pg.evaluate("async () => { await salva('messaggi', { id: uid(), tipo: 'msg', da: 'Michele', testo: 'E questo arriva mentre sono in fondo', quando: new Date().toISOString(), creato: adesso() }); render(); }")
    pg.wait_for_timeout(500)
    fondo = pg.evaluate("document.documentElement.scrollHeight - innerHeight")
    assert abs(pg.evaluate("scrollY") - fondo) < 5, 'in fondo, il messaggio nuovo si vede'
    bene('chat: torna in fondo solo all\'apertura o se eri già in fondo')

    # 6) «Salvato»: sempre sopra la barra in basso, centrato, dentro lo schermo (anche con il testo grande)
    for grande in [False, True]:
        pg.evaluate("g => setKV('grande', g).then(() => { location.hash = '#/ospiti'; render(); avvisa('Ospite salvato'); })", grande); pg.wait_for_timeout(400)
        r = pg.evaluate("""() => { const t = document.getElementById('toast').getBoundingClientRect(), n = document.querySelector('nav.bottom').getBoundingClientRect();
          return { sopra: t.bottom <= n.top + 1, dentro: t.left >= 0 && t.right <= innerWidth, centro: Math.abs((t.left + t.right) / 2 - innerWidth / 2) }; }""")
        assert r['sopra'] and r['dentro'] and r['centro'] < 3, (grande, r)
    pg.evaluate("setKV('grande', false)")
    bene('il messaggio «Salvato» compare sempre sopra la barra, centrato')

    # 7) Collegamenti: prima quello che serve a tutti, le istruzioni tecniche chiuse in fondo
    vai(pg, '#/collegamenti')
    titoli = pg.evaluate("[...document.querySelectorAll('main .sec h2')].map(h => h.textContent.trim())")
    assert titoli[0] == 'Questo telefono' and 'Per chi installa' in titoli and titoli.index('Per chi installa') > titoli.index('Della comunità'), titoli
    assert pg.evaluate("[...document.querySelectorAll('details.passo-det')].every(d => !d.open)"), 'le istruzioni tecniche devono essere chiuse'
    bene('Collegamenti in ordine: telefono, comunità, codice, istruzioni chiuse')

    # 8) Scadenze: in alto un solo pulsante
    vai(pg, '#/scadenze')
    assert pg.evaluate("document.querySelectorAll('header .pill').length") == 1
    bene('Scadenze: un solo pulsante in alto')

    pg.context.close()
    print(ok, 'prove superate', '| errori della pagina:', errori)
    b.close()
    if errori: sys.exit(1)
