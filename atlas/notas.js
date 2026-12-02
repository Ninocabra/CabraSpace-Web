/* ==========================================================================
   CabraSpace · Atlas II — notas al vuelo (G9, 3-XII-2026). Solo en las fichas (cielo-*, transito-*, eclipse-2026): las enlaza
   tools/build_atlas.py. Estilos: atlas2.css §19.
   Las llamadas de cita del relato (<sup class="cita"><a href="#ref-3">3</a></sup>) llevan al pie de la ficha. Aqui abren, junto al
   texto, una ficha pequena (un [popover] nativo, en la capa superior) con el CLON de esa referencia: el mismo autor, ano, revista,
   insignia Publicado/Preprint y enlace que ya esta en el pie, sin duplicar un dato. Sin JS, o en un navegador sin popover, la llamada
   salta al pie como siempre; Ctrl/Mayus/Alt/Cmd+clic o clic central tambien (el enlace manda).
   Abre: clic o toque, Enter con teclado (el foco pasa a la ficha y vuelve a la llamada al cerrar), o el puntero fino parado 200 ms.
   Cierra: Esc, clic fuera, Tab fuera de la ficha, volver a pulsar la llamada y, si la abrio el puntero, quitarlo (250 ms de gracia para
   cruzar hasta la ficha). En movil (<= 700 px) va anclada abajo, a todo el ancho; en escritorio, junto a la llamada, sin salirse.
   ========================================================================== */
(function () {
  'use strict';
  var D = document;
  if (!('popover' in HTMLElement.prototype)) return;
  var calls = [].slice.call(D.querySelectorAll('.relato .cita a[href^="#ref-"]')).filter(function (a) { return D.getElementById(a.getAttribute('href').slice(1)); });
  if (!calls.length) return;
  var EN = (D.documentElement.lang || '').slice(0, 2) === 'en';
  var T = EN ? { ref: 'Reference', x: 'Close' } : { ref: 'Referencia', x: 'Cerrar' };
  var fine = window.matchMedia('(hover: hover) and (pointer: fine)');
  var narrow = window.matchMedia('(max-width: 700px)');

  var box = D.createElement('div');
  box.className = 'cita-nota';
  box.setAttribute('popover', 'manual');
  box.setAttribute('role', 'dialog');
  box.tabIndex = -1;
  D.body.appendChild(box);

  var owner = null, mode = '', hoverT = 0, leaveT = 0, raf = 0;

  function fill(a) {
    var li = D.getElementById(a.getAttribute('href').slice(1)), n = li.querySelector('.ref-n'), tx = li.querySelector('.ref-tx');
    box.textContent = '';
    box.setAttribute('aria-label', T.ref + ' ' + (n ? n.textContent : ''));
    if (n) box.appendChild(n.cloneNode(true));
    if (tx) box.appendChild(tx.cloneNode(true));
    var x = D.createElement('button');
    x.type = 'button'; x.className = 'cita-nota-x'; x.setAttribute('aria-label', T.x);
    x.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" fill="none" stroke="currentColor" stroke-width="1.4"/></svg>';
    x.addEventListener('click', function () { close(true); });
    box.appendChild(x);
  }

  // desktop: below the call (above if there is no room), left edge on the call, always inside the window
  function place() {
    box.classList.toggle('cita-nota--abajo', narrow.matches);
    if (narrow.matches) { box.style.left = box.style.top = box.style.maxHeight = ''; return; }
    var r = owner.getBoundingClientRect(), vw = D.documentElement.clientWidth, vh = window.innerHeight, m = 12;
    box.style.left = '0px'; box.style.top = '0px';
    box.style.maxHeight = Math.max(80, Math.min(420, vh * 0.56, vh - 2 * m)) + 'px';   // never taller than the window (the CSS cap is 56vh / 420 px)
    var w = box.offsetWidth, h = box.offsetHeight;
    var x = Math.max(m, Math.min(r.left - 14, vw - w - m));
    var y = r.bottom + 6;
    if (y + h > vh - m && r.top - 6 - h >= m) y = r.top - 6 - h;
    y = Math.max(m, Math.min(y, vh - h - m));              // neither side has room: it is pushed up inside the window, never out of it (R11)
    box.style.left = Math.round(x) + 'px'; box.style.top = Math.round(y) + 'px';
  }
  function follow() {                                    // the page scrolls under an open ficha: it goes along; if the call leaves the window, it closes
    raf = 0;
    if (!owner || !box.matches(':popover-open')) return;
    var r = owner.getBoundingClientRect();
    if (r.bottom < 0 || r.top > window.innerHeight) { close(false); return; }
    place();
  }
  function onMove() { if (!raf && owner) raf = requestAnimationFrame(follow); }

  function open(a, how, focus) {
    clearTimeout(hoverT); clearTimeout(leaveT);
    if (owner && owner !== a) owner.setAttribute('aria-expanded', 'false');
    owner = a; mode = how;
    fill(a);
    if (!box.matches(':popover-open')) box.showPopover();
    a.setAttribute('aria-expanded', 'true');
    place();
    if (narrow.matches) {                                 // anchored at the bottom: if it covers the call, the text goes up so the call stays in view
      var rr = a.getBoundingClientRect(), top = box.getBoundingClientRect().top;
      if (rr.bottom > top - 12) window.scrollBy({ top: rr.bottom - top + 24, behavior: 'instant' });
    }
    if (focus) box.focus({ preventScroll: true });
  }
  function close(back) {
    clearTimeout(hoverT); clearTimeout(leaveT);
    if (!owner) return;
    var a = owner, had = box.contains(D.activeElement);
    owner = null; mode = '';
    a.setAttribute('aria-expanded', 'false');
    if (box.matches(':popover-open')) box.hidePopover();
    if (had || back) a.focus({ preventScroll: true });   // the focus goes back to the call it came from
  }

  calls.forEach(function (a) {
    a.setAttribute('aria-haspopup', 'dialog');
    a.setAttribute('aria-expanded', 'false');
    a.addEventListener('click', function (e) {
      if (e.defaultPrevented || e.button || e.ctrlKey || e.shiftKey || e.altKey || e.metaKey) return;   // the link works as it always did
      e.preventDefault();
      if (owner === a && mode === 'pin') close(true);
      else open(a, 'pin', true);
    });
    a.addEventListener('pointerenter', function (e) {
      if (e.pointerType === 'touch' || !fine.matches) return;
      clearTimeout(leaveT); clearTimeout(hoverT);
      if (owner === a) return;
      hoverT = setTimeout(function () { if (mode !== 'pin') open(a, 'hover', false); }, 200);
    });
    a.addEventListener('pointerleave', function () {
      clearTimeout(hoverT);
      if (owner === a && mode === 'hover') leaveT = setTimeout(function () { close(false); }, 250);
    });
  });
  box.addEventListener('pointerenter', function () { clearTimeout(leaveT); });
  box.addEventListener('pointerleave', function (e) {
    if (mode === 'hover' && e.pointerType !== 'touch') leaveT = setTimeout(function () { close(false); }, 250);
  });
  // a press inside the ficha keeps it open (and, if the pointer had opened it, makes it stay); anywhere else closes it
  box.addEventListener('pointerdown', function () { if (mode === 'hover') mode = 'pin'; clearTimeout(leaveT); });
  D.addEventListener('pointerdown', function (e) {
    if (!owner || box.contains(e.target) || calls.indexOf(e.target.closest ? e.target.closest('a') : null) >= 0) return;
    close(false);
  }, true);
  D.addEventListener('keydown', function (e) {
    if (!owner) return;
    if (e.key === 'Escape') {
      // a modal dialog (the lupa) opened on top: Esc is its own; the ficha closes with it and the browser closes the dialog (R10)
      if (e.target.closest && e.target.closest('dialog[open]')) { close(false); return; }
      e.preventDefault(); close(box.contains(D.activeElement) || mode === 'pin');
    }
    else if (e.key === 'Tab' && box.contains(D.activeElement)) {            // Tab out of the ficha: back to its call (the next Tab goes on from there)
      var f = [].slice.call(box.querySelectorAll('a[href], button')).filter(function (el) { return el.getClientRects().length; }), last = f[f.length - 1], first = f[0];
      // a ficha with nothing to focus (no link, no visible close button): any Tab leaves it (R2)
      var out = !f.length || (e.shiftKey ? (D.activeElement === box || D.activeElement === first) : D.activeElement === last);
      if (out) { e.preventDefault(); close(true); }
    }
  });
  window.addEventListener('scroll', onMove, { passive: true });
  window.addEventListener('resize', onMove);
  // a ficha has no place on a page that navigates away (view transitions, links in the ficha)
  window.addEventListener('pagehide', function () { close(false); });
})();
