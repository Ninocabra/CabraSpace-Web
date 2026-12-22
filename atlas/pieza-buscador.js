/* CabraSpace · Atlas III · índice de materias: UN buscador para toda la web, en todas las páginas (tools/sync_nav.py). Se abre con «/», con la
   lupa (.cab-buscar) o desde el campo de cada catálogo (input[data-indice]). Motor y datos: solo al abrirlo. Ver atlas/leeme-buscador.md. */
(function () {
  'use strict';
  if (window.CabraIndice) return;
  var D = document, me = D.currentScript.src, BASE = new URL('..', me).href, V = new URL(me).search;
  var PAG = { eq: 'equipamiento', so: 'novedades', cu: 'cursos-youtube', cb: 'divulgacion-coffeebreak', fo: 'pixelmath' };
  var VIVO = { eq: 'equipamiento.json', so: 'novedades.json', cu: 'youtube_courses.json', cb: 'fragments_data.json' };
  var TXT = {
    es: { t: 'Índice de <em class="gi">materias</em>', ph: 'Busca un objeto, una técnica, un aparato', lb: 'Buscar en toda la web', x: 'Cerrar',
      s: { la: 'Láminas', he: 'Herramientas', sc: 'Scripts', fo: 'Fórmulas PixelMath', gu: 'Guías', cu: 'Cursos', cb: 'Coffee Break', so: 'Software', eq: 'Equipo' },
      q: 'Quitar: buscar en toda la web', ay: '<kbd>↑</kbd> <kbd>↓</kbd> moverse · <kbd>Intro</kbd> abrir · <kbd>Esc</kbd> cerrar', c: 'Abriendo el índice…', cm: 'cargando más…', f: 'No se ha podido cargar el índice. Inténtalo otra vez dentro de un momento.',
      m: 'Materias', ul: 'Últimas láminas', u: 'Lo último', v: 'Lo más visto', n0: 'Nada con «$»', en: ' en $', pr: 'Prueba con', w: 'Buscar en toda la web', co: 'Nada con «$». Se busca «#».',
      n: function (n, s) { return n + (n === 1 ? ' resultado' : ' resultados') + (s ? ' en ' + s : ''); }, e: 'se abre en otra pestaña',
      l: function (n, s) { return n === 1 ? 'Ver en la lista' : 'Ver ' + (s === 'fo' ? 'las ' : 'los ') + n + ' en la lista'; }, a: function (n) { return 'Ver todo (' + n + ')'; } },
    en: { t: 'Subject <em class="gi">index</em>', ph: 'Search for an object, a technique, a device', lb: 'Search the whole site', x: 'Close',
      s: { la: 'Plates', he: 'Tools', sc: 'Scripts', fo: 'PixelMath formulas', gu: 'Guides', cu: 'Courses', cb: 'Coffee Break', so: 'Software', eq: 'Equipment' },
      q: 'Remove: search the whole site', ay: '<kbd>↑</kbd> <kbd>↓</kbd> move · <kbd>Enter</kbd> open · <kbd>Esc</kbd> close', c: 'Opening the index…', cm: 'loading more…', f: 'The index could not be loaded. Please try again in a moment.',
      m: 'Subjects', ul: 'Latest plates', u: 'Latest', v: 'Most viewed', n0: 'Nothing for “$”', en: ' in $', pr: 'Try', w: 'Search the whole site', co: 'Nothing for “$”. Searching for “#”.',
      n: function (n, s) { return n + (n === 1 ? ' result' : ' results') + (s ? ' in ' + s : ''); }, e: 'opens in another tab',
      l: function (n) { return n === 1 ? 'See it in the list' : 'See the ' + n + ' in the list'; }, a: function (n) { return 'See all (' + n + ')'; } }
  };
  var campo = D.querySelector('input[data-indice]'), armado = true;
  var L, T, M, I, dlg, inp, tag, est, res, sec = '', cur = -1, movido = false, vuelve = null, motorP, datosP, faltan = 0, R = null;

  function esc(s) { return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); }
  function lista(s, q) { return BASE + PAG[s] + (L === 'en' ? '-en' : '') + '.html#q=' + encodeURIComponent(q); }
  function lengua() { L = /^en/i.test(D.documentElement.lang) ? 'en' : 'es'; T = TXT[L]; }

  // ---- data: nothing is downloaded before this is called
  function motor() {
    return motorP || (motorP = new Promise(function (ok, no) {
      var s = D.createElement('script'); s.src = BASE + 'atlas/pieza-buscador-motor.js' + V;
      s.onload = function () { M = window.CabraMotor; lengua(); I = M.crea(L === 'en'); if (campo) window.cabraFiltro = function (q) { return I.filtro(campo.dataset.indice, q); }; ok(); };
      s.onerror = function () { motorP = null; no(); };
      D.head.appendChild(s);
    }));
  }
  function json(f) { return fetch(BASE + f).then(function (r) { if (!r.ok) throw r.status; return r.json(); }); }
  function datos() {
    return datosP || (datosP = Promise.all([json('atlas/indice-' + L + '.json'), motor()]).then(function (a) {
      I.estatico(a[0]); I.sug = a[0].sug;
      faltan = 4; pinta();
      Object.keys(VIVO).forEach(function (s) {
        json(VIVO[s]).then(function (j) { I.vivo(s, j); }).catch(function () {}).then(function () {
          faltan--; pinta(true);
          if (!faltan) setTimeout(function () { I.vocab(); }, 60);
        });
      });
    }).catch(function () {
      datosP = null; est.textContent = T.f;
      if (campo) campo.readOnly = false;   // the field filters its list by itself, as always
    }));
  }

  // ---- the sheet
  function monta() {
    dlg = D.createElement('dialog'); dlg.className = 'bus'; dlg.setAttribute('aria-labelledby', 'bus-t');
    dlg.innerHTML = '<div class="bus-in"><div class="bus-cab"><h2 id="bus-t">' + T.t + '</h2><button type="button" class="bus-x" aria-label="' + T.x + '"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5.5 5.5l13 13M18.5 5.5l-13 13" fill="none" stroke="currentColor" stroke-width="1.6"></path></svg></button></div>' +
      '<div class="bus-q"><button type="button" class="bus-sec" hidden></button><input type="text" inputmode="search" enterkeyhint="go" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" maxlength="120" placeholder="' + T.ph + '" aria-label="' + T.lb + '" role="combobox" aria-expanded="true" aria-autocomplete="list" aria-controls="bus-res"></div>' +
      '<p class="bus-est" role="status"></p><div class="bus-res" id="bus-res" role="listbox" aria-label="' + T.lb + '"></div><p class="bus-ay">' + T.ay + '</p></div>';
    D.body.appendChild(dlg);
    inp = dlg.querySelector('input'); tag = dlg.querySelector('.bus-sec'); est = dlg.querySelector('.bus-est'); res = dlg.querySelector('.bus-res');
    inp.addEventListener('input', function () { pinta(); });
    tag.addEventListener('click', function () { pon(''); });
    dlg.querySelector('.bus-x').addEventListener('click', function () { dlg.close(); });
    dlg.addEventListener('click', function (e) { if (e.target === dlg) dlg.close(); });
    dlg.addEventListener('keydown', tecla);
    dlg.addEventListener('close', function () {
      var o = vuelve; vuelve = null; armado = false;   // giving the focus back must not open it again
      if (o && o.isConnected) o.focus({ preventScroll: true });
    });
    res.addEventListener('mousemove', function (e) { var o = e.target.closest('[role=option]'); if (o && !o.classList.contains('is-on')) marca(ops().indexOf(o), true); });
    res.addEventListener('click', function (e) {
      var o = e.target.closest('[role=option]');
      if (!o) return;
      if (o.dataset.q != null) { inp.value = o.dataset.q; inp.focus(); pinta(); }
      else if (o.dataset.s != null) pon(o.dataset.s);
      else if (!o.target && !e.ctrlKey && !e.metaKey && !e.shiftKey) {
        vuelve = null; dlg.close();
        if (o.href === location.href) setTimeout(aplica);
      }
    });
    var vv = window.visualViewport;
    if (vv) {   // phone: what the keyboard leaves free
      var mide = function () { if (dlg.open && vv.scale < 1.05) { dlg.style.setProperty('--bus-h', vv.height + 'px'); dlg.style.setProperty('--bus-y', vv.offsetTop + 'px'); } };
      vv.addEventListener('resize', mide); vv.addEventListener('scroll', mide); dlg.mide = mide;
    }
  }
  function pon(s) { sec = s; etiqueta(); inp.focus(); pinta(); }
  function etiqueta() {
    tag.hidden = !sec;
    if (sec) { tag.innerHTML = esc(T.s[sec]) + ' <span aria-hidden="true">×</span>'; tag.setAttribute('aria-label', T.s[sec] + '. ' + T.q); }
  }
  function abre(o) {
    if (dlg && dlg.open) return;
    if (!dlg) { lengua(); monta(); }
    vuelve = o.vuelve || D.activeElement; sec = o.sec || '';
    if (o.q != null) inp.value = o.q;
    etiqueta(); dlg.showModal(); if (dlg.mide) dlg.mide();
    inp.focus(); if (o.fin) inp.setSelectionRange(inp.value.length, inp.value.length); else inp.select();
    if (I && I.sug) pinta(); else { est.textContent = T.c; datos(); }
  }

  // ---- results
  function fila(d, rs) {
    var sub = M.debajo(d, rs, L === 'en'), fuera = d.e && d.h, href = d.h ? (d.e ? d.h : BASE + d.h) : lista(d.s, d.t.slice(0, 100));
    return '<a class="bus-o" role="option" tabindex="-1" href="' + esc(href) + '"' + (fuera ? ' target="_blank" rel="noopener noreferrer"' : '') + '><span class="bus-tt">' + M.marcas(d.t, d.ft, rs) +
      (fuera ? '<span class="bus-f" aria-hidden="true"> ↗</span><span class="bus-sr"> (' + T.e + ')</span>' : '') + '</span>' + (sub ? '<small>' + sub + '</small>' : '') + '</a>';
  }
  function grupo(id, nombre, n, dentro, cls) {
    return '<section role="group" aria-labelledby="bus-' + id + '"' + (cls ? ' class="' + cls + '"' : '') + '><h3 role="presentation" id="bus-' + id + '">' + esc(nombre) + (n ? ' <small>' + n + '</small>' : '') + '</h3>' + dentro + '</section>';
  }
  function chips(l) { return '<div class="bus-chips" role="presentation">' + l.map(function (c) { return '<button type="button" class="bus-c" role="option" tabindex="-1" data-' + (c.s != null ? 's="' + c.s : 'q="' + esc(c.q)) + '">' + esc(c.t || c.q) + (c.n ? ' <small>' + c.n + '</small>' : '') + '</button>'; }).join('') + '</div>'; }
  function mat(l) { return l.map(function (q) { return { q: q }; }); }
  function pinta(llega) {
    if (!I || !I.sug || !dlg.open) return;
    var q = inp.value, h = '', antes = llega && movido && ops()[cur], clave = antes && (antes.href || antes.textContent), rs, hay;
    R = I.busca(q, sec); rs = R.ws.map(M.rx); hay = R.ws.length > 0;
    if (!hay) {
      var m = sec ? I.materias(sec, 8) : I.sug;
      if (m.length) h += grupo('m', T.m, 0, chips(mat(m)), 'bus-an');
      h += grupo('u', sec ? T.s[sec] + (/eq|so|cb|la/.test(sec) ? ' · ' + T.u.toLowerCase() : sec === 'cu' ? ' · ' + T.v.toLowerCase() : '') : T.ul, 0, I.ultimas(sec || 'la', sec ? 9 : 6).map(function (d) { return fila(d, []); }).join(''), 'bus-an bus-col');
    } else if (!R.n) {
      var c = R.total ? [{ s: '', t: T.w, n: R.total }] : R.otras.map(function (o) { return { q: o[0], n: o[1] }; });
      h = '<p class="bus-0">' + esc(T.n0.replace('$', function () { return R.de || R.q; }) + (sec ? T.en.replace('$', T.s[sec]) : '')) + '.' + (c.length && !R.total ? ' ' + T.pr + ':' : '') + '</p>' + chips(c);
    } else R.G.forEach(function (g) {
      var k = sec ? (PAG[g.s] ? 12 : 60) : 4, pie = '';
      if (PAG[g.s]) { if (g.n) pie = '<a class="bus-o bus-ver" role="option" tabindex="-1" href="' + esc(lista(g.s, R.q)) + '">' + T.l(g.n, g.s) + '</a>'; }
      else if (g.L.length > k) pie = '<button type="button" class="bus-o bus-ver" role="option" tabindex="-1" data-s="' + g.s + '">' + T.a(g.n) + '</button>';
      h += grupo(g.s, T.s[g.s], g.n, g.L.slice(0, k).map(function (d) { return fila(d, rs); }).join('') + pie, sec ? 'bus-an bus-col' : '');
    });
    res.innerHTML = h;
    var o = ops(); o.forEach(function (e, i) { e.id = 'bus-o' + i; });
    movido = false; marca(-1);
    if (clave) { var j = o.findIndex(function (e) { return (e.href || e.textContent) === clave; }); if (j >= 0) marca(j, true); }
    if (cur < 0 && hay && o.length) marca(0);
    if (!llega) res.scrollTop = 0;
    est.textContent = (R.de && R.n ? T.co.replace('$', function () { return R.de; }).replace('#', function () { return R.q; }) + ' ' : '') + (hay ? T.n(R.n, sec && T.s[sec]) : '') + (faltan ? (hay ? ' · ' : '') + T.cm : '');
  }

  // ---- keyboard
  function ops() { return [].slice.call(res.querySelectorAll('[role=option]')); }
  function marca(i, mano) {
    var o = ops();
    if (o[cur]) { o[cur].classList.remove('is-on'); o[cur].removeAttribute('aria-selected'); }
    cur = i; movido = !!mano;
    if (o[i]) { o[i].classList.add('is-on'); o[i].setAttribute('aria-selected', 'true'); inp.setAttribute('aria-activedescendant', o[i].id); } else inp.removeAttribute('aria-activedescendant');
  }
  function tecla(e) {
    var n = ops().length, k = e.key;
    e.stopPropagation();   // the shortcuts of the page underneath
    if (e.isComposing) return;
    if ((k === 'ArrowDown' || k === 'ArrowUp') && n) {
      e.preventDefault(); marca(k === 'ArrowDown' ? (cur + 1) % n : (cur <= 0 ? n : cur) - 1, true);
      ops()[cur].scrollIntoView({ block: 'nearest' });
    } else if (k === 'Enter' && e.target === inp) { e.preventDefault(); if (ops()[cur]) ops()[cur].click(); }
    else if (k === 'Backspace' && e.target === inp && sec && !inp.value) { e.preventDefault(); pon(''); }
  }

  // ---- ways in
  function escribiendo(t) {
    if (!t || !t.matches) return false;
    return t.isContentEditable || (t.matches('textarea, input:not([type=range]):not([type=button]):not([type=submit]):not([type=reset]):not([type=checkbox]):not([type=radio]):not([type=color]):not([type=file])') && !t.readOnly);
  }
  D.addEventListener('keydown', function (e) {
    if (e.key !== '/' || e.ctrlKey || e.metaKey || e.altKey || e.defaultPrevented || e.isComposing || escribiendo(e.composedPath()[0]) || D.querySelector('dialog[open]')) return;
    e.preventDefault(); abre(campo ? { sec: campo.dataset.indice, q: campo.value } : {});
  });
  D.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('.cab-buscar'), bur;
    if (!b) return;
    if (b.closest('#atlas-drawer') && (bur = D.querySelector('.cab-burger')) && bur.getAttribute('aria-expanded') === 'true') { bur.click(); b = bur; }
    abre({ vuelve: b });
  });
  if (campo) {
    var entra = function (e, mas) { abre({ sec: campo.dataset.indice, q: campo.value + (mas || ''), vuelve: campo, fin: !!mas }); };
    campo.readOnly = true; campo.setAttribute('aria-haspopup', 'dialog');
    campo.addEventListener('focus', function (e) { if (armado) entra(e); });
    campo.addEventListener('blur', function () { if (D.activeElement !== campo) armado = true; });   // not when the whole window loses the focus
    campo.addEventListener('click', function (e) { entra(e); });
    campo.addEventListener('keydown', function (e) {
      if (e.ctrlKey || e.metaKey || e.altKey || e.key === '/') return;
      if (e.key.length === 1 || e.key === 'Enter' || e.key === 'ArrowDown') { e.preventDefault(); entra(e, e.key.length === 1 ? e.key : ''); }
    });
    D.addEventListener('click', function (e) {      // the page clears its filter
      if (e.target.closest && e.target.closest('#clearFiltersBtn, #search-clear') && /^#q=/.test(location.hash)) history.replaceState(null, '', location.pathname + location.search);
    });
    window.addEventListener('hashchange', aplica);
    if (D.readyState === 'loading') D.addEventListener('DOMContentLoaded', aplica); else aplica();
  }
  function aplica() {   // <catalogue>#q=words -> the filter of its list
    var m = /^#q=(.*)$/.exec(location.hash), q;
    if (!m || !campo) return;
    try { q = decodeURIComponent(m[1]).slice(0, 120); } catch (e) { return; }
    var pon = function () {
      if (window.clearFilters && D.querySelector('.tag-btn.active, .category-btn.active:not(:first-child)')) window.clearFilters();
      campo.value = q; campo.dispatchEvent(new Event('input', { bubbles: true }));
      campo.scrollIntoView({ block: 'start' });
    };
    motor().then(pon, pon);
  }
  window.CabraIndice = { abre: function (o) { abre(o || {}); } };
})();
