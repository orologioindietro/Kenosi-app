/*!
 * Effie — la mascotte della Comunità Alloggio Kenosis (Cooperativa Sociale Effatà, Alessano)
 * Kit grafico ricavato dal codice del sito www.kasakenosis.it (Effie v14.1), dicembre 2026.
 * Nessuna dipendenza. Si carica con un tag script che punta a effie.js (crea window.Effie)
 * oppure con require/import da un bundler (module.exports).
 *
 *   Effie.monta(elemento, { umore: 'riposo', festa: 'auto', dimensione: 120 })
 *   Effie.umore(elemento, 'saluta')   // le animazioni brevi tornano da sole a 'riposo'
 *   Effie.forte(elemento)             // bagliore dorato (risposta approfondita)
 *   Effie.svg({ festa: 'natale' })    // solo il disegno, come testo SVG
 */
(function (radice, fabbrica) {
  if (typeof module === 'object' && module.exports) module.exports = fabbrica();
  else radice.Effie = fabbrica();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  var DEFS = "<defs><linearGradient id=\"kjJar\" x1=\"0\" y1=\"0\" x2=\"1\" y2=\"1\"><stop offset=\"0\" stop-color=\"#a8723c\"/><stop offset=\".55\" stop-color=\"#7a4a1c\"/><stop offset=\"1\" stop-color=\"#4a2c0c\"/></linearGradient><linearGradient id=\"kjWater\" x1=\"0\" y1=\"0\" x2=\"0\" y2=\"1\"><stop offset=\"0\" stop-color=\"#7fd0f5\"/><stop offset=\"1\" stop-color=\"#2f9fd8\"/></linearGradient></defs>";
  var DISEGNO_A = "<ellipse cx=\"100\" cy=\"190\" rx=\"58\" ry=\"7\" fill=\"#2f9fd8\" opacity=\".16\"/><g class=\"ef-all\"><g class=\"ef-tilt\"><g transform=\"rotate(-14 100 110)\"><path d=\"M150 80 C178 78 182 118 156 128\" fill=\"none\" stroke=\"#5e3713\" stroke-width=\"11\" stroke-linecap=\"round\"/><path d=\"M72 46 h56 l-6 22 c34 10 50 40 46 70 c-5 38-36 54-68 54 s-63-16-68-54 c-4-30 12-60 46-70 z\" fill=\"url(#kjJar)\"/><ellipse cx=\"100\" cy=\"46\" rx=\"32\" ry=\"9\" fill=\"#5e3713\"/><ellipse cx=\"100\" cy=\"44\" rx=\"25\" ry=\"5.5\" fill=\"#2b1708\"/><path d=\"M58 104 c4-20 18-32 34-36\" fill=\"none\" stroke=\"#e8c79b\" stroke-width=\"7\" stroke-linecap=\"round\" opacity=\".55\"/><g class=\"ef-eyes\"><ellipse cx=\"84\" cy=\"120\" rx=\"8\" ry=\"10\" fill=\"#2b1708\"/><ellipse cx=\"118\" cy=\"120\" rx=\"8\" ry=\"10\" fill=\"#2b1708\"/><circle cx=\"87\" cy=\"116\" r=\"3\" fill=\"#fff\"/><circle cx=\"121\" cy=\"116\" r=\"3\" fill=\"#fff\"/></g><path class=\"ef-closed\" d=\"M76 122 q8 6 16 0 M110 122 q8 6 16 0\" fill=\"none\" stroke=\"#2b1708\" stroke-width=\"4.5\" stroke-linecap=\"round\"/><path class=\"ef-smile\" d=\"M88 142 q13 12 26 0\" fill=\"none\" stroke=\"#2b1708\" stroke-width=\"5\" stroke-linecap=\"round\"/><ellipse class=\"ef-yawn\" cx=\"101\" cy=\"147\" rx=\"7\" ry=\"9\" fill=\"#2b1708\"/><path class=\"ef-sad\" d=\"M90 150 q11 -9 22 0\" fill=\"none\" stroke=\"#2b1708\" stroke-width=\"5\" stroke-linecap=\"round\"/><ellipse cx=\"70\" cy=\"138\" rx=\"8\" ry=\"5\" fill=\"#f08a6b\" opacity=\".45\"/><ellipse cx=\"132\" cy=\"138\" rx=\"8\" ry=\"5\" fill=\"#f08a6b\" opacity=\".45\"/>";
  var DISEGNO_B = "</g><g class=\"ef-water\"><path d=\"M60 50 C42 50 26 60 21 82\" fill=\"none\" stroke=\"url(#kjWater)\" stroke-width=\"8\" stroke-linecap=\"round\"/><circle class=\"ef-d1\" cx=\"20\" cy=\"95\" r=\"5.5\" fill=\"#2f9fd8\"/><circle class=\"ef-d2\" cx=\"19\" cy=\"109\" r=\"3.5\" fill=\"#7fd0f5\"/></g></g><g class=\"ef-splash\"><circle cx=\"40\" cy=\"60\" r=\"6\" fill=\"#7fd0f5\"/><circle cx=\"166\" cy=\"56\" r=\"5\" fill=\"#2f9fd8\"/><circle cx=\"178\" cy=\"96\" r=\"4\" fill=\"#7fd0f5\"/><circle cx=\"24\" cy=\"128\" r=\"4\" fill=\"#2f9fd8\"/><circle cx=\"100\" cy=\"14\" r=\"5\" fill=\"#7fd0f5\"/></g></g><g class=\"ef-z\" fill=\"#2f9fd8\" font-family=\"Segoe UI,Arial,sans-serif\" font-weight=\"700\"><text x=\"146\" y=\"44\" font-size=\"26\">z</text><text x=\"168\" y=\"22\" font-size=\"18\">z</text></g>";
  var LACRIME = "<path class=\"ef-tear\" d=\"M80 133c-3 5-3 8 0 9 3-1 3-4 0-9z\" fill=\"#7fd0f5\"/><path class=\"ef-tear t2\" d=\"M114 133c-3 5-3 8 0 9 3-1 3-4 0-9z\" fill=\"#7fd0f5\"/>";
  var ACCESSORI = {
    "natale": "<g class=\"acc cap\"><path d=\"M64 40 Q86 -6 120 2 Q132 4 138 40 Z\" fill=\"#d62828\"/><rect x=\"58\" y=\"34\" width=\"84\" height=\"12\" rx=\"6\" fill=\"#fff\"/><circle cx=\"122\" cy=\"2\" r=\"8\" fill=\"#fff\"/></g>",
    "pasqua": "<g class=\"acc\" transform=\"translate(134 38)\"><circle cx=\"0\" cy=\"-9\" r=\"6\" fill=\"#ff9ec4\"/><circle cx=\"9\" cy=\"-2\" r=\"6\" fill=\"#ff9ec4\"/><circle cx=\"5\" cy=\"8\" r=\"6\" fill=\"#ff9ec4\"/><circle cx=\"-6\" cy=\"7\" r=\"6\" fill=\"#ff9ec4\"/><circle cx=\"-9\" cy=\"-3\" r=\"6\" fill=\"#ff9ec4\"/><circle r=\"5\" fill=\"#f7c948\"/></g>",
    "estate": "<g class=\"acc\"><rect x=\"68\" y=\"110\" width=\"30\" height=\"20\" rx=\"8\" fill=\"#1b1b1b\"/><rect x=\"104\" y=\"110\" width=\"30\" height=\"20\" rx=\"8\" fill=\"#1b1b1b\"/><rect x=\"96\" y=\"116\" width=\"10\" height=\"4\" fill=\"#1b1b1b\"/><rect x=\"73\" y=\"113\" width=\"9\" height=\"4\" rx=\"2\" fill=\"#fff\" opacity=\".5\"/></g>",
    "autunno": "<g class=\"acc\" transform=\"translate(132 36) rotate(20)\"><path d=\"M0 14C-2 6-12 4-14-6C-6-4-4-10 0-18C4-10 6-4 14-6C12 4 2 6 0 14Z\" fill=\"#e07b24\"/><path d=\"M0 14V-12\" stroke=\"#a4501a\" stroke-width=\"1.6\"/></g>",
    "inverno": "<g class=\"acc\"><path d=\"M73 60Q100 74 127 60L125 73Q100 86 75 73Z\" fill=\"#c0392b\"/><path d=\"M110 74L116 104L127 101L119 72Z\" fill=\"#c0392b\"/><path d=\"M113 86L123 83M115 94L125 91\" stroke=\"#fff\" stroke-width=\"2.5\" opacity=\".8\"/></g>",
    "primavera": "<g class=\"acc\" transform=\"translate(134 38)\"><g fill=\"#fff\" stroke=\"#efd5e0\"><circle cx=\"0\" cy=\"-9\" r=\"6\"/><circle cx=\"9\" cy=\"-2\" r=\"6\"/><circle cx=\"5\" cy=\"8\" r=\"6\"/><circle cx=\"-6\" cy=\"7\" r=\"6\"/><circle cx=\"-9\" cy=\"-3\" r=\"6\"/></g><circle r=\"5\" fill=\"#f7c948\"/></g>"
  };
  var CSS = ".effie{display:inline-block;position:relative;line-height:0;--s:120px;vertical-align:middle}.effie-corpo{display:block;width:var(--s);height:var(--s);filter:drop-shadow(0 6px 12px rgba(60,35,10,.25))}.effie-svg{width:100%;height:100%;display:block;overflow:visible}.effie-svg *{transform-box:fill-box}.effie-svg .ef-all{transform-origin:50% 100%}.effie-svg .ef-tilt{transform-origin:50% 85%}.effie-svg .ef-eyes{transform-origin:50% 50%}.effie-svg .ef-yawn{transform-origin:50%0}.effie-svg .ef-sad,.effie-svg .ef-closed,.effie-svg .ef-z,.effie-svg .ef-splash,.effie-svg .ef-yawn,.effie-svg .ef-water{opacity:0}.effie[data-umore=idle] .ef-all{animation:effieRespira 3.2s ease-in-out infinite}.effie[data-umore=idle] .ef-eyes{animation:effieOcchi 4.6s infinite}.effie[data-umore=dorme] .ef-eyes,.effie[data-umore=dorme] .ef-smile,.effie[data-umore=dorme] .ef-water{opacity:0}.effie[data-umore=dorme] .ef-closed{opacity:1}.effie[data-umore=dorme] .ef-z{animation:effieZ 3s ease-in-out infinite}.effie[data-umore=dorme] .ef-all{animation:effieRespira 4.5s ease-in-out infinite}.effie[data-umore=dorme] .ef-tilt{transform:rotate(-8deg)}.effie[data-umore=sbadiglia] .ef-smile{opacity:0}.effie[data-umore=sbadiglia] .ef-yawn{animation:effieSbadiglio 2.2s ease-in-out 1}.effie[data-umore=sbadiglia] .ef-eyes{animation:effieSonno 2.2s ease-in-out 1}.effie[data-umore=sbadiglia] .ef-all{animation:effieStira 2.2s ease-in-out 1}.effie[data-umore=saluta] .ef-all{animation:effieDimena .9s ease-in-out 1}.effie[data-umore=saluta] .ef-splash{animation:effieSpruzzo .9s ease-out 1}.effie[data-umore=trovato] .ef-all{animation:effieSalto .9s ease-out 1}.effie[data-umore=trovato] .ef-splash{animation:effieSpruzzo 1s ease-out 1}.effie[data-umore=cerca] .ef-tilt{animation:effieVersa 1.2s ease-in-out infinite}.effie[data-umore=niente] .ef-tilt{transform:rotate(7deg)}.effie[data-umore=niente] .ef-eyes{transform:translate(-6px,3px)}.effie[data-umore=niente] .ef-smile,.effie[data-umore=niente] .ef-water{opacity:0}.effie[data-umore=niente] .ef-sad{opacity:1}.effie[data-umore=sveglia] .ef-all{animation:effieStira 1.2s ease-in-out 1}@media (hover:hover){.effie[data-umore=idle] .effie-corpo:hover .ef-all{animation:effieDimena .8s ease-in-out}.effie[data-umore=idle] .effie-corpo:hover .ef-splash{animation:effieSpruzzo .9s ease-out}}.effie[data-umore=annaffia] .ef-all{animation:effieSporge 3s ease-in-out 1}.effie.sx[data-umore=annaffia] .ef-all{animation:effieSporgeSx 3s ease-in-out 1}.effie[data-umore=annaffia] .ef-water{opacity:1;animation:effieGetto .45s ease-in-out 5 .5s}.effie-svg .acc{transition:opacity .3s}.effie[data-umore=annaffia] .effie-svg .cap{opacity:0}.effie[data-umore=arrabbiata] .ef-all{animation:effieScuoti .5s ease-in-out 2}.effie[data-umore=arrabbiata] .ef-smile,.effie[data-umore=arrabbiata] .ef-water{opacity:0}.effie[data-umore=arrabbiata] .ef-sad{opacity:1}.effie[data-umore=arrabbiata] .ef-splash{animation:effieSpruzzo .5s ease-out 2}.effie-svg .ef-tear{opacity:0}.effie[data-umore=piange] .ef-smile,.effie[data-umore=piange] .ef-water{opacity:0}.effie[data-umore=piange] .ef-sad{opacity:1}.effie[data-umore=piange] .ef-tilt{transform:rotate(5deg)}.effie[data-umore=piange] .ef-all{animation:effieSinghiozzo 1.1s ease-in-out infinite}.effie[data-umore=piange] .ef-tear{animation:effieLacrima 1.1s ease-in infinite}.effie[data-umore=piange] .ef-tear.t2{animation-delay:.55s}@media (prefers-reduced-motion:reduce){.effie,.effie *{animation:none!important;transition:none!important}}.effie.forte .effie-corpo{animation:effieForte 2.6s ease-out}@media (prefers-reduced-motion:reduce){.effie.forte .effie-corpo{animation:none}}@keyframes effieRespira{0%,to{transform:scale(1,1)}50%{transform:scale(1.025,.975)}}@keyframes effieOcchi{0%,93%,to{transform:scaleY(1)}95.5%{transform:scaleY(.1)}}@keyframes effieZ{0%{opacity:0;transform:translate(0,6px)}40%{opacity:1}to{opacity:0;transform:translate(8px,-14px)}}@keyframes effieSbadiglio{0%,to{opacity:0;transform:scaleY(.2)}20%,70%{opacity:1;transform:scaleY(1)}}@keyframes effieSonno{0%,to{transform:scaleY(1)}20%,70%{transform:scaleY(.2)}}@keyframes effieStira{0%,to{transform:scale(1,1)}30%{transform:scale(.96,1.07)}60%{transform:scale(1.04,.97)}}@keyframes effieDimena{0%{transform:rotate(0)}20%{transform:rotate(-9deg) scale(1.06,.95)}40%{transform:rotate(8deg) scale(.97,1.05)}60%{transform:rotate(-5deg) translateY(-6px)}80%{transform:rotate(3deg)}to{transform:rotate(0)}}@keyframes effieSpruzzo{0%{opacity:0;transform:scale(.4)}35%{opacity:1}to{opacity:0;transform:scale(1.3)}}@keyframes effieSalto{0%{transform:translateY(0)}30%{transform:translateY(-16px)}55%{transform:translateY(0) scale(1.04,.96)}75%{transform:translateY(-6px)}to{transform:translateY(0)}}@keyframes effieVersa{0%,to{transform:rotate(-4deg)}50%{transform:rotate(-13deg)}}@keyframes effieSporge{0%,to{transform:none}20%,80%{transform:translate(-12%,-3%) rotate(-24deg)}}@keyframes effieSporgeSx{0%,to{transform:none}4%,96%{transform:scaleX(-1)}20%,80%{transform:scaleX(-1) translate(-12%,-3%) rotate(-24deg)}}@keyframes effieGetto{0%,to{opacity:1}50%{opacity:.6}}@keyframes effieScuoti{0%,to{transform:translateX(0)}25%{transform:translateX(-6px) rotate(-4deg)}75%{transform:translateX(6px) rotate(4deg)}}@keyframes effieLacrima{0%{opacity:0;transform:translateY(0)}20%{opacity:1}to{opacity:0;transform:translateY(18px)}}@keyframes effieSinghiozzo{0%,to{transform:none}50%{transform:scale(1.02,.97)}}@keyframes effieForte{0%{transform:scale(1)}25%{transform:scale(1.1);filter:drop-shadow(0 0 14px rgba(255,196,60,.95)) drop-shadow(0 0 4px rgba(255,236,170,.9))}100%{transform:scale(1);filter:drop-shadow(0 6px 12px rgba(60,35,10,.25))}}";

  // nomi in italiano -> nome usato dalle animazioni
  var UMORI = { riposo: 'idle', idle: 'idle', saluta: 'saluta', cerca: 'cerca', trovato: 'trovato',
    'non-trovato': 'niente', niente: 'niente', sbadiglia: 'sbadiglia', dorme: 'dorme', sveglia: 'sveglia',
    arrabbiata: 'arrabbiata', piange: 'piange', annaffia: 'annaffia' };
  // animazioni che durano un attimo e poi tornano a 'riposo' (millisecondi)
  var DURATE = { saluta: 1000, trovato: 1100, sbadiglia: 2300, sveglia: 1300, arrabbiata: 1100, annaffia: 3100 };
  var conta = 0;

  function pasqua(anno) {
    var a = anno % 19, b = Math.floor(anno / 100), c = anno % 100, d = b % 4,
      e = (19 * a + b - Math.floor(b / 4) - Math.floor((b - Math.floor((b + 8) / 25) + 1) / 3) + 15) % 30,
      f = (32 + 2 * d + 2 * Math.floor(c / 4) - e - c % 4) % 7,
      g = Math.floor((a + 11 * e + 22 * f) / 451);
    return new Date(anno, Math.floor((e + f - 7 * g + 114) / 31) - 1, (e + f - 7 * g + 114) % 31 + 1);
  }

  // Stessa regola del sito: prima le feste (Natale 1/12–6/1, Pasqua -7/+1 giorni, estate luglio-agosto), poi la stagione.
  function festaDiOggi(data) {
    var d = data || new Date(), m = d.getMonth() + 1, g = d.getDate();
    if (m === 12 || (m === 1 && g <= 6)) return 'natale';
    var o = (new Date(d.getFullYear(), m - 1, g) - pasqua(d.getFullYear())) / 864e5;
    if (o > -8 && o < 2) return 'pasqua';
    var i = 100 * m + g;
    return i >= 321 && i < 621 ? 'primavera' : i >= 621 && i < 923 ? 'estate' : i >= 923 && i < 1201 ? 'autunno' : 'inverno';
  }

  function scegliFesta(f) {
    if (f === undefined || f === 'auto') return festaDiOggi();
    return f && ACCESSORI[f] ? f : '';
  }

  function svg(opz) {
    opz = opz || {};
    var id = 'effie' + (++conta) + '_', f = scegliFesta(opz.festa);
    var corpo = (DISEGNO_A + (f ? ACCESSORI[f] : '') + DISEGNO_B).replace('<g class="ef-eyes">', LACRIME + '<g class="ef-eyes">');
    return ('<svg class="effie-svg" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200" role="img" aria-label="Effie">' +
      DEFS + corpo + '</svg>').replace(/kjJar/g, id + 'J').replace(/kjWater/g, id + 'W');
  }

  function html(opz) {
    opz = opz || {};
    var u = UMORI[opz.umore] || 'idle', dim = opz.dimensione || 120;
    return '<div class="effie" data-umore="' + u + '" style="--s:' + dim + 'px"><div class="effie-corpo">' + svg(opz) + '</div></div>';
  }

  function inserisciStile(doc) {
    doc = doc || document;
    if (doc.getElementById('effie-stile')) return;
    var s = doc.createElement('style');
    s.id = 'effie-stile';
    s.textContent = CSS;
    doc.head.appendChild(s);
  }

  function monta(contenitore, opz) {
    inserisciStile(contenitore.ownerDocument);
    contenitore.innerHTML = html(opz);
    return contenitore.firstChild;
  }

  function radiceDi(el) {
    return el && el.classList && el.classList.contains('effie') ? el : el && el.querySelector('.effie');
  }

  var timer = typeof WeakMap === 'function' ? new WeakMap() : null;
  function umore(el, nome, durata) {
    var r = radiceDi(el), u = UMORI[nome] || 'idle';
    if (!r) return;
    if (timer && timer.get(r)) clearTimeout(timer.get(r));
    r.setAttribute('data-umore', u);
    var t = durata === undefined ? DURATE[u] : durata;
    if (t && timer) timer.set(r, setTimeout(function () { r.setAttribute('data-umore', 'idle'); }, t));
  }

  function forte(el) {
    var r = radiceDi(el);
    if (!r) return;
    r.classList.remove('forte');
    void r.offsetWidth;
    r.classList.add('forte');
    setTimeout(function () { r.classList.remove('forte'); }, 2600);
  }

  return {
    versione: '1.0 (dal sito, Effie v14.1)',
    umori: ['riposo', 'saluta', 'cerca', 'trovato', 'non-trovato', 'sbadiglia', 'dorme', 'sveglia', 'arrabbiata', 'piange', 'annaffia'],
    feste: Object.keys(ACCESSORI),
    colori: { brocca: ['#a8723c', '#7a4a1c', '#4a2c0c'], bordo: '#5e3713', occhi: '#2b1708', acqua: ['#7fd0f5', '#2f9fd8'], guance: '#f08a6b' },
    css: CSS,
    svg: svg, html: html, monta: monta, umore: umore, forte: forte,
    festaDiOggi: festaDiOggi, inserisciStile: inserisciStile
  };
});
