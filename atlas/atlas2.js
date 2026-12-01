/* ==========================================================================
   CabraSpace · Atlas II — comportamiento del MARCO de todas las paginas (unico script de cabecera)
   Desde F2 (12-11-2026) sustituye a atlas/atlas.js en las 54 paginas (lo enlaza tools/sync_nav.py).
     1. Orla graduada de la hoja (.hoja): 24 horas arriba y abajo, de +90 a -90 grados a los lados,
        y una estrella en cada esquina.
     2. Filtro SVG de noche #cb-noche: viene en la cabecera (svg.cab-filtros); si una pagina no lo
        trae (prototipo, muestrario), se inyecta aqui.
     3. Modo noche: body.night-vision, botones .cab-noche, localStorage 'night-vision'
        ('enabled' / 'disabled'), la misma clave de siempre. Los <script> en linea de cada pagina
        aplican la clase antes de pintar; aqui solo se sincroniza el boton y se alterna.
        UN solo manejador por boton: no cargar tambien atlas/atlas.js (se anularian los clics).
     4. Cajon movil: .cab-burger abre y cierra #atlas-drawer (atributo hidden, clase .cab.is-open,
        aria-expanded). Se cierra con Escape y al pasar a escritorio (> 980 px).
     5. Cartelas: el rotulo solo se oculta si no cabe en su columna.
     6. Paso de folio (A, 2-XII-2026): nombra la imagen que crece de la miniatura de una lamina a su imagen principal.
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
  function cells(labels) {
    return labels.map(function (l) { return l ? '<i><b>' + l + '</b></i>' : '<i></i>'; }).join('');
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

  // ---- 3. modo noche
  function nightOn() { return document.body.classList.contains('night-vision'); }
  var nightBtns = document.querySelectorAll('.cab-noche');
  function syncNight() {
    nightBtns.forEach(function (b) { b.setAttribute('aria-pressed', String(nightOn())); });
  }
  try { if (localStorage.getItem('night-vision') === 'enabled') document.body.classList.add('night-vision'); } catch (e) {}
  syncNight();
  nightBtns.forEach(function (b) {
    b.addEventListener('click', function () {
      var on = document.body.classList.toggle('night-vision');
      try { localStorage.setItem('night-vision', on ? 'enabled' : 'disabled'); } catch (e) {}
      syncNight();
    });
  });

  // ---- 4. cajon movil
  document.querySelectorAll('.cab').forEach(function (cab) {
    var burger = cab.querySelector('.cab-burger');
    var drawer = document.getElementById(burger ? burger.getAttribute('aria-controls') || 'atlas-drawer' : 'atlas-drawer');
    if (!burger || !drawer) return;
    var labels = { open: burger.getAttribute('data-open') || burger.getAttribute('aria-label'),
                   close: burger.getAttribute('data-close') || burger.getAttribute('aria-label') };
    function set(open, focusBurger) {
      drawer.hidden = !open;
      cab.classList.toggle('is-open', open);
      burger.setAttribute('aria-expanded', String(open));
      burger.setAttribute('aria-label', open ? labels.close : labels.open);
      if (!open && focusBurger) burger.focus();
    }
    set(false);
    burger.addEventListener('click', function () { set(drawer.hidden); });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && !drawer.hidden) set(false, true);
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
  function pic(root) { return root && root.querySelector('.lam-marco img, .lam-img img, video, img'); }
  function visible(el) { var r = el.getBoundingClientRect(); return r.width > 0 && r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth; }
  function link(to) {                       // the card of this page that leads to `to`: the one just pressed, else the first in view
    var all = [].slice.call(document.querySelectorAll('a[data-vt]')).filter(function (a) { return path(new URL(a.href, location.href)) === path(to); });
    return all.indexOf(lastLink) >= 0 ? lastLink : all.filter(function (a) { return visible(a); })[0] || null;
  }
  function name(el, vt) {
    if (!el || !visible(el)) return false;
    el.style.viewTransitionName = HERO;
    var off = function () { el.style.viewTransitionName = ''; };
    if (vt) vt.finished.then(off, off);
    return true;
  }
  document.addEventListener('click', function (e) { lastLink = e.target.closest ? e.target.closest('a[data-vt]') : null; }, true);
  window.addEventListener('pageswap', function (e) {
    var vt = e.viewTransition, act = e.activation;
    if (!vt || !act || !act.entry) return;
    var to; try { to = new URL(act.entry.url); } catch (x) { return; }
    if (to.origin !== location.origin || path(to) === path(location)) return;
    var a = link(to), fig = document.querySelector('figure[data-vt]'), el = a ? pic(a.querySelector('.lam-marco')) : null;
    if (!el && fig) {                       // from a plate back to its list (the breadcrumb leads there, and so does going back)
      var up = [].some.call(document.querySelectorAll('.ruta a'), function (m) { return path(new URL(m.href, location.href)) === path(to); });
      if (up || act.navigationType === 'traverse') el = pic(fig);
    }
    if (name(el, vt)) { try { sessionStorage.setItem(KEY, JSON.stringify({ from: path(location), to: path(to), t: Date.now() })); } catch (x) {} }
  });
  window.addEventListener('pagereveal', function (e) {
    var vt = e.viewTransition;
    if (!vt) return;
    var root = document.documentElement, done = function () { root.classList.remove('vt-in'); };
    root.classList.add('vt-in');             // main settles 4 px (atlas2-marco.css §9)
    vt.finished.then(done, done);
    var note = null;
    try { note = JSON.parse(sessionStorage.getItem(KEY) || 'null'); sessionStorage.removeItem(KEY); } catch (x) {}
    if (!note || note.to !== path(location) || Date.now() - note.t > 8000) return;
    var fig = document.querySelector('figure[data-vt]'), a = fig ? null : link({ pathname: note.from });
    name(fig ? pic(fig) : a && pic(a.querySelector('.lam-marco')), vt);
  });
  window.addEventListener('pageshow', function (e) {   // back from the bfcache: no name may survive on a page that is shown again
    if (e.persisted) document.querySelectorAll('[style*="view-transition-name"]').forEach(function (el) { el.style.viewTransitionName = ''; });
  });
})();
