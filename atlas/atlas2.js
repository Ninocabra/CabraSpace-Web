/* ==========================================================================
   CabraSpace · Atlas II — comportamiento del MARCO de todas las paginas (unico script de cabecera)
   Desde F2 (12-11-2026) sustituye a atlas/atlas.js en las 54 paginas (lo enlaza tools/sync_nav.py).
     1. Orla graduada de la hoja (.hoja): 24 horas arriba y abajo, de +90 a -90 grados a los lados,
        y una estrella en cada esquina.
     2. Filtro SVG de noche #cb-noche: viene en la cabecera (svg.cab-filtros); si una pagina no lo
        trae (prototipo, muestrario), se inyecta aqui.
     3. Aspecto de la pagina (papel, carbon, noche): el menu .cab-tema de la cabecera. Quien decide el modo y pone la clase en
        <body> es atlas/tema.js, en el <head>; aqui no se lee ni se escribe nada (salvo en cabraplanes/, que no lo lleva y
        conserva el boton .cab-noche con la clave 'night-vision').
     4. Cajon movil: .cab-burger abre y cierra #atlas-drawer (atributo hidden, clase .cab.is-open,
        aria-expanded). Se cierra con Escape y al pasar a escritorio (> 980 px).
     5. Cartelas: el rotulo solo se oculta si no cabe en su columna.
     6. Paso de folio (A, 2-XII-2026): nombra la imagen que crece de la miniatura de una lamina a su imagen principal (y, Ronda 2 · 2, aparta la marca de seccion si el menu no esta a la vista).
     7. Orla viva (C, 2-XII-2026): el meridiano de AstroCamp (en tiempo real) y la AR/Dec del objeto en cada ficha, sobre la orla.
   La seccion actual (aria-current) la escribe tools/sync_nav.py en el marcado: aqui no se calcula.
   Sin dependencias. Se carga al final del <body>.
   ========================================================================== */
(function () {
  'use strict';
  if (window.__atlas2Init) return;
  window.__atlas2Init = true;

  // ---- 1. orla
  var STAR = '<svg viewBox="0 0 24 24" aria-hidden="true"><polygon points="12,1.5 13.38,8.67 19.42,4.58 15.33,10.62 22.5,12 15.33,13.38 19.42,19.42 13.38,15.33 12,22.5 10.62,15.33 4.58,19.42 8.67,13.38 1.5,12 8.67,10.62 4.58,4.58 10.62,8.67" fill="currentColor"></polygon></svg>';
  function roman(n) {
    var out = '', t = [[10, 'X'], [9, 'IX'], [5, 'V'], [4, 'IV'], [1, 'I']];
    t.forEach(function (p) { while (n >= p[0]) { out += p[1]; n -= p[0]; } });
    return out;
  }
  // R2 · 5: the graduation numerals are decorative (aria-hidden, 25 % opacity), so they are painted as generated content (b::after in
  // atlas2-marco.css) instead of being text nodes: nothing for a contrast checker to guess at, nothing extra for a reader to skip.
  function cells(labels) {
    return labels.map(function (l) { return l ? '<i><b data-n="' + l + '"></b></i>' : '<i></i>'; }).join('');
  }
  function strip(cls, labels) {
    var d = document.createElement('div');
    d.className = 'orla ' + cls;
    d.setAttribute('aria-hidden', 'true');
    d.innerHTML = cells(labels);
    return d;
  }
  // the side scales run from +90 to -90 degrees; each 10 degrees takes 1, 2 or 4 cells so that a cell
  // stays near 44 px whatever the height of the page (a short page gets fewer, wider divisions)
  function perTen(hoja) { return Math.max(1, Math.min(4, Math.pow(2, Math.round(Math.log(hoja.offsetHeight / 18 / 44) / Math.LN2)))) || 1; }
  function degrees(per) {
    var out = [], i, v;
    for (i = 0; i < 18 * per; i++) {
      v = 90 - 10 * (i / per);
      out.push(i % per === 0 && i > 0 ? (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v) + '°' : '');
    }
    return out;
  }
  document.querySelectorAll('.hoja').forEach(function (hoja) {
    if (hoja.querySelector(':scope > .orla')) return;
    var hours = [''], i, per = perTen(hoja);
    for (i = 23; i >= 1; i--) hours.push(roman(i));                 // XXIII ... I, as right ascension grows to the left
    var frag = document.createDocumentFragment();
    frag.appendChild(strip('orla-t', hours));
    frag.appendChild(strip('orla-b', hours));
    var left = strip('orla-l', degrees(per)), right = strip('orla-r', degrees(per));
    frag.appendChild(left);
    frag.appendChild(right);
    ['tl', 'tr', 'bl', 'br'].forEach(function (c) {
      var s = document.createElement('span');
      s.className = 'esq esq-' + c;
      s.setAttribute('aria-hidden', 'true');
      s.innerHTML = STAR;
      frag.appendChild(s);
    });
    hoja.insertBefore(frag, hoja.firstChild);
    // the page grows or shrinks (images arrive, the window changes): redo the side scales only if the count changes
    function refit() {
      var p = perTen(hoja);
      if (p === per) return;
      per = p;
      left.innerHTML = right.innerHTML = cells(degrees(per));
    }
    if ('ResizeObserver' in window) new ResizeObserver(refit).observe(hoja);
    else window.addEventListener('resize', refit);
  });

  // ---- 2. filtro de noche (respaldo: normalmente ya viene en la cabecera)
  // la luminancia va entera al canal rojo (verde y azul casi a cero): ninguna zona brillante sale verde o amarilla
  if (!document.getElementById('cb-noche')) {
    var ns = 'http://www.w3.org/2000/svg';
    var svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('width', '0'); svg.setAttribute('height', '0'); svg.setAttribute('aria-hidden', 'true');
    svg.style.position = 'absolute';
    var f = document.createElementNS(ns, 'filter');
    f.setAttribute('id', 'cb-noche'); f.setAttribute('color-interpolation-filters', 'sRGB');
    var m = document.createElementNS(ns, 'feColorMatrix');
    m.setAttribute('type', 'matrix');
    m.setAttribute('values', '0.17 0.57 0.06 0 0  0.008 0.028 0.003 0 0  0 0 0 0 0  0 0 0 1 0');
    f.appendChild(m); svg.appendChild(f); document.body.appendChild(svg);
  }

  // ---- 3. aspecto de la pagina: papel, carbon y noche (Atlas III)
  // atlas/tema.js (en <head>) decide el modo y pone la clase; aqui, solo el menu de la cabecera (marcado: tools/sync_nav.py). cabraplanes/ usa este
  // mismo fichero con su cabecera de antes (boton .cab-noche, sin tema.js): para ella sigue el conmutador de siempre.
  if (!window.CabraTema) {
    var nightBtns = document.querySelectorAll('.cab-noche');
    var syncNight = function () { nightBtns.forEach(function (b) { b.setAttribute('aria-pressed', String(document.body.classList.contains('night-vision'))); }); };
    try { if (localStorage.getItem('night-vision') === 'enabled') document.body.classList.add('night-vision'); } catch (e) {}
    syncNight();
    nightBtns.forEach(function (b) {
      b.addEventListener('click', function () {
        var on = document.body.classList.toggle('night-vision');
        try { localStorage.setItem('night-vision', on ? 'enabled' : 'disabled'); } catch (e) {}
        syncNight();
      });
    });
  }
  document.querySelectorAll('.cab-tema').forEach(function (box) {
    if (!window.CabraTema) return;
    var btn = box.querySelector('.cab-tema-b'), menu = box.querySelector('.cab-tema-m'), items = [].slice.call(menu.querySelectorAll('[data-tema]'));
    function sync() {
      var now = CabraTema.eleccion();
      items.forEach(function (i) { i.setAttribute('aria-checked', String(i.getAttribute('data-tema') === now)); });
      if (menu.hidden) return;
      // «Automatico · carbon a las 17:36»: what changes next and when, in the visitor's own clock; the reason goes in the tooltip
      var en = /^en/i.test(document.documentElement.lang || ''), n = CabraTema.proximo(), d = n.cuando && new Date(n.cuando), auto = items[0], when = '';
      if (d) when = d - Date.now() < 864e5 ? (en ? 'at ' : 'a las ') + ('0' + d.getHours()).slice(-2) + ':' + ('0' + d.getMinutes()).slice(-2)
                                           : (en ? 'on ' : 'el ') + d.toLocaleDateString(en ? 'en-GB' : 'es-ES', { day: 'numeric', month: 'short' });
      auto.querySelector('small').textContent = d ? ' \u00b7 ' + (n.modo === 'papel' ? (en ? 'paper ' : 'papel ') : (en ? 'charcoal ' : 'carb\u00f3n ')) + when : '';
      auto.title = n.ciudad
        ? (en ? 'Paper while the Sun is up in ' + n.ciudad + ', charcoal once it sets. The city comes from the time zone of your browser; nothing is sent.'
              : 'Papel mientras el Sol est\u00e1 sobre el horizonte de ' + n.ciudad + ', carb\u00f3n cuando se pone. La ciudad sale de la zona horaria de tu navegador; no se env\u00eda nada.')
        : (en ? 'Your browser does not say which city it is in: paper from 7:00 to 20:00 by its clock.'
              : 'Tu navegador no dice en qu\u00e9 ciudad est\u00e1: papel de 7:00 a 20:00 seg\u00fan su reloj.');
    }
    function open(on, focus) {
      menu.hidden = !on;
      btn.setAttribute('aria-expanded', String(on));
      box.closest('.cab').classList.toggle('tema-abierto', on);
      sync();
      if (on) (items.filter(function (i) { return i.getAttribute('aria-checked') === 'true'; })[0] || items[0]).focus();
      else if (focus) btn.focus();
    }
    sync();
    document.addEventListener('cabra:tema', sync);
    btn.addEventListener('click', function () { open(menu.hidden, true); });
    btn.addEventListener('keydown', function (e) { if (e.key === 'ArrowDown') { e.preventDefault(); open(true); } });
    menu.addEventListener('click', function (e) {
      var i = e.target.closest('[data-tema]');
      if (!i) return;
      open(false, true);                          // first closed, so that the cross-fade does not photograph the menu
      CabraTema.elegir(i.getAttribute('data-tema'));
      sync();
    });
    menu.addEventListener('keydown', function (e) {
      var k = items.indexOf(document.activeElement), to = { ArrowDown: k + 1, ArrowUp: k - 1, Home: 0, End: items.length - 1 }[e.key];
      if (to !== undefined) { e.preventDefault(); items[(to + items.length) % items.length].focus(); }
      else if (e.key === 'Escape') { e.stopPropagation(); open(false, true); }
      else if (e.key === 'Tab') open(false, true);   // focus goes back to the button and the Tab moves on from there
    });
    document.addEventListener('pointerdown', function (e) { if (!menu.hidden && !box.contains(e.target)) open(false); });
  });

  // ---- 4. cajon movil
  document.querySelectorAll('.cab').forEach(function (cab) {
    var burger = cab.querySelector('.cab-burger');
    var drawer = document.getElementById(burger ? burger.getAttribute('aria-controls') || 'atlas-drawer' : 'atlas-drawer');
    if (!burger || !drawer) return;
    var base = burger.getAttribute('aria-label');
    function set(open, focusBurger) {
      drawer.hidden = !open;
      cab.classList.toggle('is-open', open);
      burger.setAttribute('aria-expanded', String(open));
      // read live: the 404 switches data-open/data-close to English after this script ran (R4, round-2 review)
      burger.setAttribute('aria-label', (open ? burger.getAttribute('data-close') : burger.getAttribute('data-open')) || base);
      if (!open && focusBurger) burger.focus();
    }
    set(false);
    burger.addEventListener('click', function () { set(drawer.hidden); });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && !drawer.hidden && !document.querySelector('dialog[open]')) set(false, true);      // with a dialog on top, Escape is the dialog's
    });
    var mq = window.matchMedia('(min-width: 981px)');
    var onWide = function () { if (mq.matches && !drawer.hidden) set(false); };
    if (mq.addEventListener) mq.addEventListener('change', onWide); else window.addEventListener('resize', onWide);
  });

  // ---- 5. cartelas (6f, 14-11-2026): el rotulo (.cartela-l) solo se oculta cuando la cartela no cabe en su columna.
  // Antes lo ocultaban umbrales fijos por numero de caracteres (atlas2.css §17), que quitaban el rotulo antes de hacer falta.
  // html.fit-js desactiva esos umbrales (siguen valiendo sin JavaScript); .cartela--corta oculta el rotulo.
  var cartelas = [].slice.call(document.querySelectorAll('.cartela .cartela-l')).map(function (l) { return l.parentNode; });
  if (cartelas.length) {
    document.documentElement.classList.add('fit-js');
    var fit = function () {
      cartelas.forEach(function (c) { c.classList.remove('cartela--corta'); });   // todas con rotulo, y despues se mide
      cartelas.forEach(function (c) {
        var p = c.parentNode, ps = getComputedStyle(p), cs = getComputedStyle(c);
        var libre = p.clientWidth - parseFloat(ps.paddingLeft) - parseFloat(ps.paddingRight);
        var pide = c.offsetWidth + parseFloat(cs.marginLeft) + parseFloat(cs.marginRight);   // el margen aloja las asas
        if (pide > libre + 0.5) c.classList.add('cartela--corta');
      });
    };
    fit();
    window.addEventListener('resize', fit);
    window.addEventListener('load', fit);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(fit);
  }
  // ---- 6. paso de folio (A, 2-XII-2026)
  // La transicion entre paginas es CSS puro (atlas2-marco.css §9, @view-transition). Aqui solo se nombra, de las dos paginas, la
  // imagen que hace de elemento compartido: en la que se va (pageswap) la de la lamina pulsada, en la que llega (pagereveal)
  // su pareja. Un solo nombre («obs-hero») y en un solo elemento por pagina: dos con el mismo nombre anularian la transicion
  // entera, y una lista de laminas tiene decenas. build_atlas.py marca con data-vt="<slug>" cada enlace a una lamina y su figura.
  // Entre las dos paginas viaja una nota en sessionStorage; sin ella (o sin soporte) queda el fundido de siempre.
  var HERO = 'obs-hero', KEY = 'cabra-vt-hero', lastLink = null;
  function path(u) { return u.pathname.replace(/\/index\.html$/, '/'); }
  function pic(root) { return root && root.querySelector('.lam-marco img, .lam-img img, video, img, .vt-pieza'); }
  function visible(el) { var r = el.getBoundingClientRect(); return r.width > 0 && r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth; }
  function links(to) { return [].slice.call(document.querySelectorAll('a[data-vt]')).filter(function (a) { return path(new URL(a.href, location.href)) === path(to); }); }
  function link(to) {                       // the card of this page that leads to `to`: the one just pressed, else the first in view
    var all = links(to);
    return all.indexOf(lastLink) >= 0 ? lastLink : all.filter(function (a) { return visible(a); })[0] || null;
  }
  function name(el, vt) {
    if (!el || !visible(el) || el.closest('.is-velo, .is-vuelo')) return false;      // still under its engraving, or not reached by the flight: it would be given away
    [].forEach.call(document.querySelectorAll('[style*="view-transition-name"]'), function (o) { o.style.viewTransitionName = ''; });   // never two names at once (R17)
    el.style.viewTransitionName = HERO;
    var off = function () { el.style.viewTransitionName = ''; };
    if (vt) vt.finished.then(off, off);
    return true;
  }
  document.addEventListener('click', function (e) { lastLink = e.target.closest ? e.target.closest('a[data-vt]') : null; }, true);
  // Ronda 2 · 2: the mark of the section (the filete of the menu, atlas2-marco.css §9) travels only if the menu is in its place: from a page
  // scrolled down, or restored scrolled by going back, its old (or new) box would be far above the window and the mark would sweep down
  // from out of view. Then it takes no name (class .vt-sin-marca) and is just drawn on arrival.
  var SCROLLED = 8;
  window.addEventListener('pageswap', function (e) {
    var vt = e.viewTransition, act = e.activation;
    if (vt && window.pageYOffset > SCROLLED) document.documentElement.classList.add('vt-sin-marca');
    if (!vt || !act || !act.entry) return;
    var to; try { to = new URL(act.entry.url); } catch (x) { return; }
    if (to.origin !== location.origin || path(to) === path(location)) return;
    // R5 (2-XII-2026): the photograph is paired only with the SAME plate: the card pressed (or the neighbour link in view) with the plate it
    // opens, or the plate's own photograph with its card on the list it goes back to. The note carries the slug; the page that arrives
    // checks it. From a plate to ANOTHER plate that is not in view (going back or forward) nothing is paired: the usual fade.
    var a = link(to), fig = document.querySelector('figure[data-vt]'), el = a ? pic(a.querySelector('.lam-marco')) : null, slug = a ? a.getAttribute('data-vt') : null;
    if (!el && fig && !links(to).length) {  // from a plate back to its list (the breadcrumb leads there, and so does going back)
      var up = [].some.call(document.querySelectorAll('.ruta a'), function (m) { return path(new URL(m.href, location.href)) === path(to); });
      if (up || act.navigationType === 'traverse') { el = pic(fig); slug = fig.getAttribute('data-vt'); }
    }
    if (name(el, vt)) { try { sessionStorage.setItem(KEY, JSON.stringify({ from: path(location), to: path(to), slug: slug, t: Date.now() })); } catch (x) {} }
  });
  window.addEventListener('pagereveal', function (e) {
    var note = null;                         // the note is read and removed always, with or without a transition (R17)
    try { note = JSON.parse(sessionStorage.getItem(KEY) || 'null'); sessionStorage.removeItem(KEY); } catch (x) {}
    var vt = e.viewTransition;
    if (!vt) return;
    var root = document.documentElement, done = function () { root.classList.remove('vt-in', 'vt-sin-marca'); };
    root.classList.add('vt-in');             // main settles 4 px (atlas2-marco.css §9)
    if (window.pageYOffset > SCROLLED) root.classList.add('vt-sin-marca');
    vt.finished.then(done, done);
    if (!note || !note.slug || note.to !== path(location) || Date.now() - note.t > 8000) return;
    var fig = document.querySelector('figure[data-vt]'), el = null;
    if (fig) { if (fig.getAttribute('data-vt') === note.slug) el = pic(fig); }
    else { var a = link({ pathname: note.from }); if (a && a.getAttribute('data-vt') === note.slug) el = pic(a.querySelector('.lam-marco')); }
    name(el, vt);
  });
  window.addEventListener('pageshow', function (e) {   // back from the bfcache: no name may survive on a page that is shown again
    if (e.persisted) { document.documentElement.classList.remove('vt-sin-marca'); document.querySelectorAll('[style*="view-transition-name"]').forEach(function (el) { el.style.viewTransitionName = ''; }); }
  });

  // ---- 7. orla viva (C, 2-XII-2026)
  // Las dos escalas de la orla son lineales (§1): arriba la ascension recta, de 24 h a la izquierda a 0 h a la derecha (por eso las horas
  // van XXIII ... I); en los lados la declinacion, de +90 a -90 grados de arriba abajo. Un punto (AR, Dec) cae entonces en
  //   left = 1 - AR/24   y   top = (90 - Dec) / 180      (fracciones de la escala; los contenedores .orla-m-t / .orla-m-l tienen su geometria)
  // y se dibuja con CSS en % (atlas2-marco.css), asi que no hay que recolocarlo cuando la pagina crece. Dos usos:
  //  - portada (<main data-meridiano>) y, en voz baja, las otras cuatro familias (<main data-meridiano="ambiente">: Observaciones, Bitacora,
  //    Herramientas y fichas, sin linea para lectores de pantalla): una muesca bermellon en la AR que esta ahora en el meridiano de AstroCamp
  //    (hora sideral local), que avanza al ritmo real del cielo (Ronda 2 · 7; antes, a saltos de un minuto);
  //  - ficha con coordenadas (<main data-obj data-ra data-dec>, grados decimales J2000; las escribe build_atlas.py): un indice de oro en cada escala.
  // Los textos van en aria-label y en un tooltip al pasar el puntero (no hay texto fijo en pantalla). Con menos de 700 px el CSS lo oculta.
  var AC_LON = -2.3267;   // AstroCamp, Nerpio: MPC observatory code I79, longitude 357.6733 deg E (minorplanetcenter.net/iau/lists/ObsCodes.html). Hora sideral solo necesita longitud.
  function lstHours(ms) {   // local mean sidereal time in hours (GMST by the linear expression of the Astronomical Almanac, + east longitude)
    var d = ms / 864e5 + 2440587.5 - 2451545.0;
    var h = (18.697374558 + 24.06570982441908 * d + AC_LON / 15) % 24;
    return h < 0 ? h + 24 : h;
  }
  var skyHoja = document.querySelector('.hoja'), skyMain = document.querySelector('main');
  if (skyHoja && skyMain && skyHoja.querySelector(':scope > .orla-t')) {
    var skyEn = /^en/i.test(document.documentElement.lang || ''), boxes = {};
    var box = function (axis) {
      if (!boxes[axis]) {
        boxes[axis] = document.createElement('div');
        boxes[axis].className = 'orla-m orla-m-' + axis;
        boxes[axis].setAttribute('aria-hidden', 'true');      // the border sits outside every landmark (axe «region»): its text goes in <main> (below)
        skyHoja.appendChild(boxes[axis]);
      }
      return boxes[axis];
    };
    // R6 review (Gemini F1, F2): every top tooltip is refitted when the window changes size and once the web fonts have arrived
    // (IBM Plex Mono is wider than its fallback, enough to push a centred tip past the edge)
    var fits = [], refitAll = function () { for (var i = 0; i < fits.length; i++) fits[i](); };
    window.addEventListener('resize', refitAll);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(refitAll);
    var mark = function (axis, frac, text, extra, quiet) {
      var m = document.createElement('span'), tip = document.createElement('span'), sr = quiet ? null : document.createElement('p');
      m.className = 'mar' + (extra ? ' ' + extra : '');
      if (sr) {                                             // the same text, for assistive technology, inside <main> (not for the quiet ambient copy)
        sr.className = 'sr';
        sr.textContent = text;
        skyMain.appendChild(sr);
      }
      tip.className = 'tip';
      tip.textContent = text;
      m.appendChild(tip);
      m.style[axis === 't' ? 'left' : 'top'] = (frac * 100).toFixed(4) + '%';
      box(axis).appendChild(m);
      // keep the tooltip on screen near the corners. Also when it is placed, not only on hover: hidden (visibility) it still takes room,
      // and a centred tip by the right edge widened the page by 11 px on desktop (jury r5, meridian at LST 0-2 h)
      var fit = function () {
        if (axis !== 't') return;
        tip.className = 'tip';
        var r = m.getBoundingClientRect(), half = tip.offsetWidth / 2, c = r.left + r.width / 2;
        if (c - half < 8) tip.className = 'tip izq'; else if (c + half > document.documentElement.clientWidth - 8) tip.className = 'tip der';
      };
      if (axis === 't') {                                                 // the plate's own index (fixed) and the meridian (moving; place() refits it)
        m.addEventListener('mouseenter', fit);
        fits.push(fit); fit();
      }
      return { el: m, tip: tip, sr: sr, fit: fit };
    };
    var merMode = skyMain.getAttribute('data-meridiano');    // "" = portada (with its line for screen readers) · "ambiente" = the quiet copy on the other page types
    if (merMode !== null) {
      var mer = mark('t', 0, '', 'mar--mer', merMode === 'ambiente');
      var STEP = 60000, SID = 1.00273790935, still = window.matchMedia ? matchMedia('(prefers-reduced-motion: reduce)') : null;
      var drift = null, onScreen = true;
      var stopDrift = function () { if (drift) { drift.cancel(); drift = null; } mer.el.classList.remove('viva'); };
      var place = function () {
        stopDrift();
        var h = lstHours(Date.now()), min = Math.floor(h * 60);              // the sidereal minute we are in (the text); the notch goes at the exact instant
        var txt = (skyEn ? 'Meridian at AstroCamp · LST ' : 'Meridiano en AstroCamp · TSL ') + Math.floor(min / 60) + ' h ' + (min % 60) + ' m';
        mer.el.style.left = ((1 - h / 24) * 100).toFixed(4) + '%';
        if (mer.sr) mer.sr.textContent = txt;
        mer.tip.textContent = txt;
        mer.fit();                                                          // the new text and place may now reach an edge
        // Ronda 2 · 7: between two placements the notch advances at the true sidereal rate (STEP ms of clock = STEP * 1.0027 of sidereal time), a
        // linear transform animation (compositor only: no layout); when it ends it is placed again at the exact instant, so it never drifts.
        // About 0.9 px a minute on a 1440 px page: the sky's own pace, not a spectacle. Nothing runs with reduced motion (the notch is only
        // corrected when the page is seen again), in a hidden tab or when the orla is scrolled out of view.
        if ((still && still.matches) || document.hidden || !onScreen || !mer.el.animate || !boxes.t.clientWidth) return;   // hidden orla (phones): nothing to run (R9)
        var dx = -boxes.t.clientWidth * (STEP / 3600000) * SID / 24;
        drift = mer.el.animate([{ transform: 'translateX(0)' }, { transform: 'translateX(' + dx.toFixed(4) + 'px)' }], { duration: STEP, easing: 'linear', fill: 'forwards' });
        drift.onfinish = place;
        mer.el.classList.add('viva');                                       // and it «beats» (opacity only, atlas2-marco.css §3); stopDrift() puts it out
      };
      place();
      document.addEventListener('visibilitychange', function () { if (document.hidden) stopDrift(); else place(); });
      window.addEventListener('pageshow', function (e) { if (e.persisted) place(); });
      if (still && still.addEventListener) still.addEventListener('change', place);
      if ('IntersectionObserver' in window) new IntersectionObserver(function (es) {
        var on = es[es.length - 1].isIntersecting;
        if (on === onScreen) return;
        onScreen = on;
        if (on) place(); else stopDrift();
      }).observe(boxes.t);
    }
    var ra = parseFloat(skyMain.getAttribute('data-ra')), dec = parseFloat(skyMain.getAttribute('data-dec'));
    if (isFinite(ra) && isFinite(dec)) {
      var hm = Math.round(ra / 15 * 60) % 1440, dm = Math.round(Math.abs(dec) * 60);
      var label = (skyMain.getAttribute('data-obj') || '') + ' · α ' + Math.floor(hm / 60) + ' h ' + (hm % 60) + ' m · δ ' +
                  (dec < 0 ? '−' : '+') + Math.floor(dm / 60) + '° ' + (dm % 60) + '′';
      mark('t', 1 - ra / 15 / 24, label).sr.hidden = true;     // one screen-reader line is enough for the pair of indices
      mark('l', (90 - dec) / 180, label);
    }
  }
})();
