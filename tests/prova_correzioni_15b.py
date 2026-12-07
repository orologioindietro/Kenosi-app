# Prove della 1.5, seconda parte (revisioni chieste da Vincenzo e difetti trovati dalla revisione grafica).
# Una prova per ogni cosa corretta; ognuna si ferma con un errore se torna com'era. Vedi tests/LEGGIMI.md.
import os, sys
from playwright.sync_api import sync_playwright
CHROME = os.environ.get('CHROME') or None
B = 'http://localhost:8770/nuova/index.html'
ok = 0
def bene(nome):
    global ok; ok += 1; print('ok', nome)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
    errori = []
    def pagina(w, h):
        ctx = b.new_context(viewport={'width': w, 'height': h}, locale='it-IT', timezone_id='Europe/Rome', has_touch=True, is_mobile=True)
        pg = ctx.new_page()
        pg.on('pageerror', lambda e: errori.append(str(e)))
        pg.goto(B); pg.wait_for_timeout(900)
        pg.click('button[data-action=acc-esempio]'); pg.wait_for_timeout(1500)
        return pg
    vai = lambda pg, h, t=500: (pg.evaluate("h => { location.hash = h }", h), pg.wait_for_timeout(t))

    # 1) Oggi senza «grafica rossa»: righe bianche, quadratini della data chiari, rosso solo nelle parole di stato
    pg = pagina(390, 844)
    vai(pg, '#/oggi')
    r = pg.evaluate("""() => { const card = getComputedStyle(document.documentElement).getPropertyValue('--card').trim();
      const rgb = c => { const d = document.createElement('div'); d.style.color = c; document.body.appendChild(d); const v = getComputedStyle(d).color; d.remove(); return v; };
      const rust = rgb('var(--rust)'), bianco = rgb(card);
      return { righe: [...document.querySelectorAll('.cosa.rust, .cosa.amber')].map(e => getComputedStyle(e).backgroundColor).filter(c => c !== bianco).length,
               pieni: [...document.querySelectorAll('.bdata.rust, .dicon.rust, .cosa-ora')].filter(e => getComputedStyle(e).backgroundColor === rust).length,
               n: document.querySelectorAll('.cosa.rust').length }; }""")
    # 1.6: le righe restano bianche, ma il ritardo deve vedersi a colpo d'occhio: il suo quadratino è rosso pieno
    # (nella 1.5 era rosa chiaro, 1,1:1 sul bianco; Vincenzo: «il ritardo non si vedeva a colpo d'occhio»)
    assert r['n'] > 0 and r['righe'] == 0 and r['pieni'] >= 1, r
    bene('Oggi: righe bianche, il ritardo è un quadratino rosso pieno')

    # 2) «Si ripete?» e «Avvisami»: poche scelte, «Altro…» apre le altre
    vai(pg, '#/avviso-pagamento')
    pg.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)"); pg.wait_for_timeout(200)
    for nome in ['ric', 'avviso']:
        vis = pg.evaluate("n => [...document.querySelectorAll('label:has(input[name=' + n + '])')].filter(l => l.offsetParent).length", nome)
        assert vis == 3, (nome, vis)
        pg.locator('.field:has(input[name=%s]) .chip-altro' % nome).click(); pg.wait_for_timeout(150)
        tutte = pg.evaluate("n => [...document.querySelectorAll('label:has(input[name=' + n + '])')].filter(l => l.offsetParent).length", nome)
        assert tutte > 3, (nome, tutte)
    # una ripetizione già scelta fra quelle nascoste resta in vista quando si modifica
    vid = pg.evaluate("S.voci.find(v => v.ric && v.ric.ogni === 2 && v.ric.unita === 'mesi' && !v.proposta) ? S.voci.find(v => v.ric && v.ric.ogni === 2 && v.ric.unita === 'mesi' && !v.proposta).id : null")
    if vid:
        vai(pg, '#/nuova-voce?id=' + vid)
        assert pg.is_visible('label:has(input[name=ric]:checked)')
    bene('scelte: tre in vista e «Altro…» per le altre')

    # 3) testo: principale 17, secondario almeno 15; solo la barra in basso (13) e i numeretti sono più piccoli
    piccoli = []
    for rotta in ['#/oggi', '#/scadenze', '#/messaggi', '#/fatto', '#/ospiti', '#/casa', '#/impostazioni']:
        vai(pg, rotta)
        piccoli += pg.evaluate("""r => [...document.querySelectorAll('#app *')].filter(e => e.offsetParent && [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()))
          .filter(e => !e.closest('nav.bottom, .num, .conv-n, .schede i, .n-posta') && parseFloat(getComputedStyle(e).fontSize) < 15)
          .map(e => r + ' ' + getComputedStyle(e).fontSize + ' «' + e.textContent.trim().slice(0, 20) + '»')""", rotta)
        nb = pg.evaluate("parseFloat(getComputedStyle(document.querySelector('nav.bottom .tab-t')).fontSize)")
        assert nb == 13, nb
    assert not piccoli, piccoli[:8]
    bene('testo: niente sotto 15 px, barra in basso a 13')

    # 4) riepilogo di fine turno: una riga per cosa, nessuna voce vuota
    rie = pg.evaluate("riepilogoTurno()")
    assert '; ;' not in rie and '• \n' not in rie and not rie.rstrip().endswith('•'), rie
    for riga in rie.split('\n'):
        assert riga.strip() not in ('•', '• '), rie
    bene('fine turno: niente «; ;» né puntini vuoti')

    # 5) posta: lo stesso numero in Oggi, Scadenze e nella pagina della posta
    n_oggi = pg.evaluate("coseArrivi().filter(c => c.href && c.href.indexOf('#/arrivo/') === 0).length")
    vai(pg, '#/mail')
    n_mail = pg.evaluate("(() => { const s = [...document.querySelectorAll('.sec')].find(x => /Da controllare/.test(x.textContent)); return s ? Number((s.textContent.match(/\\d+/) || [0])[0]) : -1; })()")
    assert n_oggi == n_mail, (n_oggi, n_mail)
    bene('posta: stesso numero ovunque')

    # 6) il messaggio con «Annulla» si chiude cambiando pagina; quello appena mostrato da un «Salva» resta
    vai(pg, '#/oggi')
    pg.evaluate("avvisa('Pagato: prova', () => {})"); pg.wait_for_timeout(1300)
    vai(pg, '#/aggiungi')
    assert not pg.evaluate("document.getElementById('toast').classList.contains('show')"), 'il vecchio «Annulla» deve chiudersi'
    pg.evaluate("avvisa('Salvato'); location.hash = '#/scadenze'"); pg.wait_for_timeout(400)
    assert pg.evaluate("document.getElementById('toast').classList.contains('show')"), '«Salvato» appena mostrato deve restare'
    bene('«Annulla» non resta sopra un\'altra pagina')

    # 7) rifiuti: un giorno per riga, nessuna parola tagliata
    vai(pg, '#/servizio/' + pg.evaluate("servizioDiTipo('rifiuti').id"))
    tagli = pg.evaluate("[...document.querySelectorAll('.settimana .sg span, .settimana .sg b')].filter(e => e.scrollWidth > e.clientWidth + 1).map(e => e.textContent)")
    assert pg.evaluate("document.querySelectorAll('.settimana .sg').length") == 7 and not tagli, tagli
    bene('rifiuti: parole intere')

    # 8) avvisi per tipo: l'interruttore cambia la scelta e la manda al servizio
    pg.evaluate("setKV('sync', { url: 'http://127.0.0.1:1', dispositivo: 'telprova15', novita: true, ora: '08:30' })"); pg.wait_for_timeout(200)
    vai(pg, '#/impostazioni')
    assert pg.is_visible('input[name=avv-chat]') and pg.is_visible('input[name=avv-posta]') and pg.is_visible('input[name=avv-novita]')
    pg.uncheck('input[name=avv-chat]'); pg.wait_for_timeout(400)
    assert pg.evaluate("conn().avvisiChat") is False
    assert 'spenti' in pg.inner_text('#toast-t')
    pg.evaluate("setKV('sync', null)")
    pg.context.close()
    bene('avvisi per tipo: le scelte si salvano')

    # 9) chat: la barra con le conversazioni resta in vista scorrendo; la riga per scrivere è attaccata alla barra in basso
    for (w, h) in [(390, 844), (320, 568)]:
        for grande in [False, True]:
            q = pagina(w, h)
            q.evaluate("""async g => { await setKV('grande', g); const ora = Date.now();
              for (let i = 0; i < 20; i++) await salva('messaggi', { id: uid(), tipo: 'msg', da: ['Rita', 'Michele'][i % 2], testo: 'Messaggio ' + i + ' un po\\' lungo per riempire la pagina.', quando: new Date(ora - (50 - i) * 60000).toISOString(), creato: adesso() }); }""", grande)
            vai(q, '#/messaggi', 900)
            m = q.evaluate("""() => { const s = document.querySelector('.scrivi').getBoundingClientRect(), n = document.querySelector('nav.bottom').getBoundingClientRect(), su = document.getElementById('chat-su');
              return { buco: Math.round(n.top - s.bottom), su: su.classList.contains('vis') && su.getBoundingClientRect().top >= -1, conv: su.querySelectorAll('.conv a').length,
                       tagliate: [...document.querySelectorAll('nav.bottom .tab-t')].filter(t => t.scrollWidth > t.clientWidth + .5).length }; }""")
            assert abs(m['buco']) <= 1 and m['su'] and m['conv'] >= 2 and m['tagliate'] == 0, (w, grande, m)
            # in fondo: tra l'ultimo messaggio e la riga per scrivere solo un piccolo respiro (prima restavano ~155 px vuoti)
            spazio = q.evaluate("() => Math.round(document.querySelector('.scrivi').getBoundingClientRect().top - [...document.querySelectorAll('#chat .bolla, #chat .msg, #chat > *')].filter(e => e.offsetHeight).pop().getBoundingClientRect().bottom)")
            assert 0 <= spazio <= 40, ('spazio sotto l\'ultimo messaggio', w, grande, spazio)
            # arriva un messaggio mentre leggi più su: la pagina si ridisegna, la barra con le chat deve restare
            q.evaluate("window.scrollTo(0, document.documentElement.scrollHeight / 2)"); q.wait_for_timeout(300)
            q.evaluate("async () => { await salva('messaggi', { id: uid(), tipo: 'msg', da: 'Rita', testo: 'Arrivato adesso', quando: new Date().toISOString(), creato: adesso() }); render(); }"); q.wait_for_timeout(500)
            assert q.evaluate("document.getElementById('chat-su').classList.contains('vis') && !document.getElementById('chat-su').hasAttribute('inert')"), ('barra sparita dopo un messaggio', w, grande)
            q.evaluate("window.scrollTo(0, 0)"); q.wait_for_timeout(300)
            assert not q.evaluate("document.getElementById('chat-su').classList.contains('vis')"), 'in cima la barra fissa non serve'
            q.context.close()
    bene('chat: conversazioni sempre in vista, riga per scrivere attaccata alla barra (anche a 320 e con testo grande)')

    # 10) bollette: non sono scadenze fisse. Nel modulo niente «Si ripete?»; quando ne arriva una per email
    #     e c'è ancora la stessa bolletta messa a mano come scadenza fissa, si propone di chiuderla.
    q = pagina(390, 844)
    vai(q, '#/avviso-pagamento')
    q.click('label:has(input[name=pag][value="Luce"])'); q.wait_for_timeout(150)
    assert not q.is_visible('#box-ric') and q.is_visible('#box-bolletta') and q.evaluate("document.querySelector('input[name=ric][value=\"\"]').checked")
    q.click('label:has(input[name=pag][value="Assicurazione"])'); q.wait_for_timeout(150)
    assert q.is_visible('#box-ric') and not q.is_visible('#box-bolletta'), 'per un\'assicurazione «Si ripete?» torna'
    ids = q.evaluate("""async () => {
      const p = S.voci.find(v => v.proposta && !v.scartata && v.auto && v.auto.tipo !== 'pec' && v.auto.tipo !== 'nota');
      p.pag = 'Luce'; if (p.importo == null) p.importo = 80; if (!p.prossima) p.prossima = piuGiorni(oggi(), 20); await salva('voci', p);
      const f = { id: uid(), nome: 'Luce messa a mano', pag: 'Luce', ric: { ogni: 2, unita: 'mesi' }, prossima: piuGiorni(oggi(), 10), importo: 100, attiva: true, creato: adesso() };
      await salva('voci', f); dopoModifica(); return [p.id, f.id]; }""")
    vai(q, '#/arrivo/' + ids[0])
    assert q.is_checked('input[name=sostituisci]'), 'va proposto di chiudere la bolletta fissa'
    q.click('form[data-form=arrivo] button[type=submit]'); q.wait_for_timeout(500)
    st = q.evaluate("ids => [voce(ids[0]).proposta, voce(ids[0]).attiva, voce(ids[1]).attiva]", ids)
    assert st == [False, True, False], st
    q.click('#toast-b'); q.wait_for_timeout(400)
    assert q.evaluate("id => voce(id).attiva !== false", ids[1]), '«Annulla» rimette la scadenza fissa'
    q.context.close()
    bene('bollette: niente data fissa, quella messa a mano si chiude quando arriva per email')

    # 11) bollette, due casi in più: (a) con due contratti dello stesso tipo non se ne chiude uno a caso;
    #     (b) anche in «Modifica» una bolletta non ha «Si ripete?» (una vecchia bolletta fissa sì, per poterla togliere)
    q = pagina(390, 844)
    ids = q.evaluate("""async () => {
      const p = S.voci.find(v => v.proposta && !v.scartata && v.auto && v.auto.tipo !== 'pec' && v.auto.tipo !== 'nota');
      p.pag = 'Telefono e internet'; if (p.importo == null) p.importo = 30; if (!p.prossima) p.prossima = piuGiorni(oggi(), 20); await salva('voci', p);
      const f = n => ({ id: uid(), nome: n, pag: 'Telefono e internet', categoria: 'Pagamenti', chiusura: 'pagato', ric: { ogni: 1, unita: 'mesi' }, prossima: piuGiorni(oggi(), 10), importo: 30, attiva: true, creato: adesso() });
      const a = f('Telefono ufficio'), b = f('Internet casa'); await salva('voci', a); await salva('voci', b);
      const sola = { id: uid(), nome: 'Bolletta gas di dicembre', pag: 'Gas', categoria: 'Pagamenti', chiusura: 'pagato', prossima: piuGiorni(oggi(), 5), importo: 90, attiva: true, creato: adesso() };
      await salva('voci', sola); dopoModifica(); return [p.id, a.id, b.id, sola.id]; }""")
    vai(q, '#/arrivo/' + ids[0])
    scelta = q.evaluate("[...document.querySelectorAll('input[name=sostituisci]')].map(i => [i.type, i.value, i.checked])")
    assert len(scelta) >= 3 and all(t == 'radio' for t, _, _ in scelta) and scelta[-1] == ['radio', '', True], scelta
    q.click('form[data-form=arrivo] button[type=submit]'); q.wait_for_timeout(500)
    assert q.evaluate("ids => voce(ids[1]).attiva !== false && voce(ids[2]).attiva !== false", ids), 'senza scelta non se ne chiude nessuna'
    vai(q, '#/nuova-voce?id=' + ids[3])
    assert not q.is_visible('#box-ric') and q.is_visible('#box-bolletta'), 'in Modifica una bolletta non ha «Si ripete?»'
    vai(q, '#/nuova-voce?id=' + ids[1])
    assert q.is_visible('#box-ric') and 'era stata messa come fissa' in q.inner_text('#box-bolletta'), 'una vecchia bolletta fissa: «Si ripete?» resta, con la spiegazione'
    q.context.close()
    bene('bollette: con due contratti uguali si sceglie; in Modifica niente «Si ripete?»')

    print(ok, 'prove superate', '| errori della pagina:', errori)
    b.close()
    if errori: sys.exit(1)
