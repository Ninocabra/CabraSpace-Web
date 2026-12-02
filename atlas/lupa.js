/* ==========================================================================
   CabraSpace · Atlas II — lupa de placa (G4 + G5, 2-XII-2026). Solo en las fichas (cielo-*, transito-*, eclipse-2026): las enlaza
   tools/build_atlas.py. Estilos: atlas2.css §18.
   Los enlaces <a data-lupa href="original.jpg"> (la foto principal de una ficha y los discos de las fases del eclipse) abren aqui,
   en un <dialog> modal a pantalla completa, en vez de sacar al lector del atlas con otra pestana. Sin JS, sin <dialog>, con clic
   central o Ctrl/Mayus/Alt/Cmd+clic, el enlace funciona como siempre (abre el original).
   Datos que da el generador: data-w/h (px del fichero), data-det/dw/dh (recorte de una lamina que tiene tambien campo completo:
   «Detalle | Campo completo»). La leyenda es el pie de la figura; en las fases, la hora.
   Gestos: rueda y pellizco (zoom hacia el cursor), arrastre con zoom, doble clic / doble toque (ajustar <-> 100 %), flechas y
   deslizar entre las fases, Esc cierra. Dos dedos o la rueda siempre actuan sobre la imagen, nunca sobre la pagina de detras.
   ========================================================================== */
(function () {
  'use strict';
  var D = document;
  if (!window.HTMLDialogElement || !D.querySelector('a[data-lupa]')) return;
  var EN = (D.documentElement.lang || '').slice(0, 2) === 'en';
  var T = EN ? { x: 'Close', o: 'Open original', d: 'Detail', f: 'Full field', g: 'Image viewer' }
             : { x: 'Cerrar', o: 'Abrir original', d: 'Detalle', f: 'Campo completo', g: 'Visor de imagen' };
  var dlg, st, im, fr, ley, dim, ori, sw, items, cur, opener, mode, tk = 0, W = 0, H = 0, F = 1, MAX = 3, B = {};
  var V = { s: 1, x: 0, y: 0 }, ptr = {}, np = 0, g0, tap = { t: 0, x: 0, y: 0 }, soft;

  function build() {
    dlg = D.createElement('dialog');
    dlg.className = 'lupa';
    dlg.setAttribute('aria-label', T.g);
    dlg.innerHTML = '<div class="lupa-st"><img class="lupa-im" alt="" draggable="false"></div><i class="lupa-fr" aria-hidden="true"></i>' +
      '<div class="lupa-sw" role="group" hidden><button type="button" data-m="det">' + T.d + '</button><button type="button" data-m="full">' + T.f + '</button></div>' +
      '<div class="lupa-ar"><a class="lupa-or" target="_blank" rel="noopener">' + T.o + '</a>' +
      '<button type="button" class="lupa-x" aria-label="' + T.x + '"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5.5 5.5l13 13M18.5 5.5l-13 13" fill="none" stroke="currentColor" stroke-width="1.4"/></svg></button></div>' +
      '<p class="lupa-ley" aria-live="polite"><span class="fell"></span><small class="caps"></small></p>';
    D.body.appendChild(dlg);
    st = dlg.querySelector('.lupa-st'); im = dlg.querySelector('.lupa-im'); fr = dlg.querySelector('.lupa-fr');
    ley = dlg.querySelector('.lupa-ley'); dim = ley.querySelector('small'); ori = dlg.querySelector('.lupa-or'); sw = dlg.querySelector('.lupa-sw');
    dlg.querySelector('.lupa-x').addEventListener('click', function () { dlg.close(); });
    dlg.addEventListener('close', function () { if (opener) opener.focus({ preventScroll: true }); });
    sw.addEventListener('click', function (e) { var b = e.target.closest('button'); if (b && b.dataset.m !== mode) show(cur, b.dataset.m); });
    dlg.addEventListener('keydown', key);
    dlg.addEventListener('wheel', wheel, { passive: false });          // also over the controls: never the page behind
    st.addEventListener('pointerdown', down);
    st.addEventListener('pointermove', move);
    st.addEventListener('pointerup', up);
    st.addEventListener('pointercancel', up);
    im.addEventListener('load', function () { if (!W) { W = im.naturalWidth; H = im.naturalHeight; fit(); } });
    window.addEventListener('resize', function () { if (dlg.open) fit(V.s <= F * 1.005); });
  }

  // ---- what the link offers
  function item(a) {
    var pic = a.querySelector('img'), d = a.dataset, o = { a: a, href: a.href, w: +d.w || 0, h: +d.h || 0, ph: pic ? (pic.currentSrc || pic.src) : '' };
    if (d.det) o.det = { src: new URL(d.det, location.href).href, w: +d.dw || 0, h: +d.dh || 0 };
    var fell = a.querySelector('.fell'), fig = a.closest('figure'), cap = fig && fig.querySelector('figcaption');
    if (fell) {                                           // a phase: «El Sol a las 18:31 UTC · totalidad»
      var ex = fell.textContent.split('·')[1];
      o.cap = (pic ? pic.alt : '') + (ex ? ' · ' + ex.trim() : '');
    } else o.cap = cap ? cap.textContent.trim() : (pic ? pic.alt : '');
    // the figure's caption ends with the instruction for the page («Pulsa para ver el campo completo.»); inside the loupe
    // it is already open, so only the description stays
    o.cap = o.cap.replace(/\s*(Pulsa para ver el campo completo|Click (to see|for) the full field)\.?\s*$/i, '').trim();
    o.alt = pic ? pic.alt : '';
    return o;
  }

  // ---- open / show
  function open(a) {
    if (!dlg) build();
    var grp = a.closest('.fases-l');
    var links = grp ? [].slice.call(grp.querySelectorAll('a[data-lupa]')) : [a];
    items = links.map(item);
    opener = a; ptr = {}; np = 0;
    soft = !matchMedia('(prefers-reduced-motion: reduce)').matches;
    dlg.showModal();
    show(links.indexOf(a), null);
    dlg.querySelector('.lupa-x').focus({ preventScroll: true });
  }

  function show(i, m) {
    var o = items[i], keepView = m && cur === i && W ? snap() : null;
    cur = i; opener = o.a;
    mode = m || (o.det ? 'det' : 'full');
    var s = mode === 'det' ? o.det : { src: o.href, w: o.w, h: o.h };
    W = s.w; H = s.h;
    im.style.width = W ? W + 'px' : ''; im.style.height = H ? H + 'px' : '';
    im.alt = o.alt;
    var big = new Image(), my = ++tk;
    var first = !o.det && !o.seen && o.ph ? o.ph : s.src;             // the page's own image first (same picture, fewer pixels), the original when it arrives
    im.src = first;
    if (first !== s.src) { big.onload = function () { if (my === tk) im.src = s.src; }; big.src = s.src; }
    o.seen = true;
    ori.href = s.src;
    sw.hidden = !o.det;
    [].forEach.call(sw.children, function (b) { b.setAttribute('aria-pressed', String(b.dataset.m === mode)); });
    ley.firstChild.textContent = o.cap;
    dim.textContent = [s.w ? s.w + ' × ' + s.h + ' px' : '', items.length > 1 ? (i + 1) + ' / ' + items.length + '  ← →' : ''].filter(Boolean).join(' · ');
    if (items[i + 1]) new Image().src = items[i + 1].href;
    if (items[i - 1]) new Image().src = items[i - 1].href;
    fit(!keepView, keepView);
  }
  function snap() { var cx = B.l + B.w / 2, cy = B.t + B.h / 2; return { u: (cx - V.x) / (W * V.s), v: (cy - V.y) / (H * V.s), z: V.s / F }; }

  // ---- geometry: the fit box leaves room for the controls (top) and the legend (bottom)
  function fit(reset, keep) {
    if (!W) return;
    var vw = dlg.clientWidth, vh = dlg.clientHeight, pad = vw < 600 ? 12 : 28, top = 64, bot = Math.max(pad, ley.offsetHeight + (vw < 600 ? 22 : 36));
    B = { l: pad, t: top, w: vw - 2 * pad, h: Math.max(80, vh - top - bot) };
    var old = F;
    F = Math.min(B.w / W, B.h / H, 2);
    MAX = Math.max(F * 3, 3);
    if (reset || V.s < F) { V.s = F; center(); }
    else if (keep) { V.s = Math.min(MAX, Math.max(F, keep.z * F)); V.x = B.l + B.w / 2 - keep.u * W * V.s; V.y = B.t + B.h / 2 - keep.v * H * V.s; clamp(); }
    else { V.s = V.s * F / old; clamp(); }
    put();
  }
  function center() { V.x = B.l + (B.w - W * V.s) / 2; V.y = B.t + (B.h - H * V.s) / 2; }
  function clamp() {
    var w = W * V.s, h = H * V.s;
    V.x = w <= B.w ? B.l + (B.w - w) / 2 : Math.min(B.l, Math.max(B.l + B.w - w, V.x));
    V.y = h <= B.h ? B.t + (B.h - h) / 2 : Math.min(B.t, Math.max(B.t + B.h - h, V.y));
  }
  function put() {
    im.style.transform = 'translate(' + V.x + 'px,' + V.y + 'px) scale(' + V.s + ')';
    fr.style.cssText = 'transform:translate(' + (V.x - 1) + 'px,' + (V.y - 1) + 'px);width:' + (W * V.s + 2) + 'px;height:' + (H * V.s + 2) + 'px';
    st.classList.toggle('is-zoom', V.s > F * 1.005);
  }
  function zoomAt(px, py, s, ease) {
    s = Math.min(MAX, Math.max(F, s));
    V.x = px - (px - V.x) * s / V.s; V.y = py - (py - V.y) * s / V.s; V.s = s;
    clamp();
    if (ease && soft) { im.classList.add('suave'); fr.classList.add('suave'); setTimeout(function () { im.classList.remove('suave'); fr.classList.remove('suave'); }, 320); }
    put();
  }
  function toggle(px, py) {                                // fit <-> 100 % (one image pixel per device pixel; if that is hardly more than the fit, twice the fit)
    var z = 1 / (window.devicePixelRatio || 1);
    zoomAt(px, py, V.s > F * 1.05 ? F : (z > F * 1.15 ? z : F * 2), true);
  }

  // ---- gestures
  function wheel(e) {
    e.preventDefault();
    var k = e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? 400 : 1;
    zoomAt(e.clientX, e.clientY, V.s * Math.exp(-e.deltaY * k * (e.ctrlKey ? 0.01 : 0.0016)));
  }
  function down(e) {
    if (e.pointerType === 'mouse' && e.button) return;
    st.setPointerCapture(e.pointerId);
    ptr[e.pointerId] = { x: e.clientX, y: e.clientY, x0: e.clientX, y0: e.clientY, t: Date.now() };
    np = Object.keys(ptr).length;
    if (np === 2) { g0 = pair(); for (var k in ptr) ptr[k].m = 1; }     // a pinch is never a tap or a swipe
  }
  function pair() { var p = Object.keys(ptr).map(function (k) { return ptr[k]; }); return { d: Math.hypot(p[0].x - p[1].x, p[0].y - p[1].y) || 1, x: (p[0].x + p[1].x) / 2, y: (p[0].y + p[1].y) / 2 }; }
  function move(e) {
    var p = ptr[e.pointerId];
    if (!p) return;
    var dx = e.clientX - p.x, dy = e.clientY - p.y;
    p.x = e.clientX; p.y = e.clientY;
    if (np === 2) {                                       // pinch: zoom about the midpoint, and follow it
      var g = pair();
      V.x += g.x - g0.x; V.y += g.y - g0.y;
      zoomAt(g.x, g.y, V.s * g.d / g0.d);
      g0 = g;
    } else if (np === 1 && V.s > F * 1.005) { V.x += dx; V.y += dy; clamp(); put(); }
  }
  function up(e) {
    var p = ptr[e.pointerId];
    if (!p) return;
    delete ptr[e.pointerId];
    var n = np; np = Object.keys(ptr).length;
    if (n !== 1) { g0 = np === 1 ? null : g0; return; }
    var dx = e.clientX - p.x0, dy = e.clientY - p.y0, now = Date.now();
    if (e.type === 'pointercancel' || p.m) return;
    if (Math.abs(dx) < 8 && Math.abs(dy) < 8 && now - p.t < 400) {      // a tap; two close ones toggle
      if (now - tap.t < 340 && Math.hypot(e.clientX - tap.x, e.clientY - tap.y) < 32) { tap.t = 0; toggle(e.clientX, e.clientY); }
      else tap = { t: now, x: e.clientX, y: e.clientY };
    } else if (V.s <= F * 1.005 && Math.abs(dx) > 48 && Math.abs(dx) > 1.5 * Math.abs(dy)) go(dx < 0 ? 1 : -1);
  }
  function go(d) { var i = cur + d; if (items.length > 1 && items[i]) show(i, null); }

  // ---- keyboard: arrows between phases, focus kept inside (Tab), Esc is the dialog's own
  function key(e) {
    if (e.key === 'ArrowRight') go(1);
    else if (e.key === 'ArrowLeft') go(-1);
    else if (e.key === 'Tab') {
      var f = [].filter.call(dlg.querySelectorAll('button, a[href]'), function (x) { return !x.closest('[hidden]'); });
      var i = f.indexOf(D.activeElement), n = f.length;
      if (!f.length) return;
      e.preventDefault();
      f[(i + (e.shiftKey ? -1 : 1) + n) % n].focus();
    }
  }

  D.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a[data-lupa]');
    if (!a || e.defaultPrevented || e.button || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    open(a);
  });
})();
