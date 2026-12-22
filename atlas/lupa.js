/* ==========================================================================
   CabraSpace · Atlas II — lupa de placa (G4 + G5, 2-XII-2026). Solo en las fichas (cielo-*, transito-*, eclipse-2026): las enlaza
   tools/build_atlas.py. Estilos: atlas2.css §18.
   Los enlaces <a data-lupa href="original.jpg"> (la foto principal de una ficha y los discos de las fases del eclipse) abren aqui,
   en un <dialog> modal a pantalla completa, en vez de sacar al lector del atlas con otra pestana. Sin JS, sin <dialog>, con clic
   central o Ctrl/Mayus/Alt/Cmd+clic, el enlace funciona como siempre (abre el original).
   Datos que da el generador: data-w/h (px del fichero), data-det/dw/dh (recorte de una lamina que tiene tambien campo completo:
   «Detalle | Campo completo») y, solo si existe un original MAYOR que lo que se ve, data-orig/ow/oh («Abrir original»).
   La leyenda es el pie de la figura y cambia con la vista; en las fases, la hora. Si el pie invita a «ver el campo completo»,
   la lupa abre en el campo completo (F1, V2).
   Gestos: rueda y pellizco (zoom hacia el cursor), arrastre con zoom, doble clic / doble toque (ajustar <-> 100 %), flechas,
   botones ‹ › y deslizar entre las fases, Esc cierra. Dos dedos o la rueda siempre actuan sobre la imagen, nunca sobre la pagina.
   ========================================================================== */
(function () {
  'use strict';
  var D = document;
  if (!window.HTMLDialogElement || !D.querySelector('a[data-lupa]')) return;
  var EN = (D.documentElement.lang || '').slice(0, 2) === 'en';
  var T = EN ? { x: 'Close', o: 'Open original', d: 'Detail', f: 'Full field', g: 'Image viewer', v: 'View', p: 'Previous', n: 'Next' }
             : { x: 'Cerrar', o: 'Abrir original', d: 'Detalle', f: 'Campo completo', g: 'Visor de imagen', v: 'Vista', p: 'Anterior', n: 'Siguiente' };
  var CHEV = '<svg viewBox="0 0 14 28" aria-hidden="true"><path d="M12.5 1.5L1.5 14l11 12.5" fill="none" stroke="currentColor" stroke-width="1" vector-effect="non-scaling-stroke"/></svg>';
  var dlg, st, im, fr, ley, dim, ori, sw, bar, pr, nx, items, cur, opener, mode, tk = 0, W = 0, H = 0, F = 1, MAX = 3, B = {}, kbd = false;
  var V = { s: 1, x: 0, y: 0 }, ptr = {}, np = 0, g0, tap = { t: 0, x: 0, y: 0 }, soft, softT = 0;

  function build() {
    dlg = D.createElement('dialog');
    dlg.className = 'lupa';
    dlg.setAttribute('aria-label', T.g);
    dlg.innerHTML = '<div class="lupa-st"><img class="lupa-im" alt="" draggable="false"></div><i class="lupa-fr" aria-hidden="true"></i>' +
      '<div class="lupa-sw" role="group" aria-label="' + T.v + '" hidden><button type="button" data-m="det">' + T.d + '</button><button type="button" data-m="full">' + T.f + '</button></div>' +
      '<button type="button" class="lupa-nv lupa-pr" aria-label="' + T.p + '" hidden>' + CHEV + '</button>' +
      '<button type="button" class="lupa-nv lupa-nx" aria-label="' + T.n + '" hidden>' + CHEV + '</button>' +
      '<div class="lupa-ar"><a class="lupa-or" target="_blank" rel="noopener" hidden>' + T.o + '</a>' +
      '<button type="button" class="lupa-x" aria-label="' + T.x + '"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5.5 5.5l13 13M18.5 5.5l-13 13" fill="none" stroke="currentColor" stroke-width="1.4"/></svg></button></div>' +
      '<p class="lupa-ley" aria-live="polite"><span class="fell"></span><small class="caps"></small></p>';
    D.body.appendChild(dlg);
    st = dlg.querySelector('.lupa-st'); im = dlg.querySelector('.lupa-im'); fr = dlg.querySelector('.lupa-fr');
    ley = dlg.querySelector('.lupa-ley'); dim = ley.querySelector('small'); ori = dlg.querySelector('.lupa-or'); sw = dlg.querySelector('.lupa-sw');
    bar = dlg.querySelector('.lupa-ar'); pr = dlg.querySelector('.lupa-pr'); nx = dlg.querySelector('.lupa-nx');
    dlg.querySelector('.lupa-x').addEventListener('click', function () { dlg.close(); });
    pr.addEventListener('click', function () { go(-1); });
    nx.addEventListener('click', function () { go(1); });
    dlg.addEventListener('close', function () {
      ptr = {}; np = 0; g0 = null; stopSoft();                            // no phantom finger survives the viewer
      if (opener) {                                                          // back to the link: the ring only if the keyboard was the last hand on it (V12)
        if (!kbd && D.activeElement === opener) opener.blur();               // the browser may have returned the focus already, ring included
        opener.focus({ preventScroll: true, focusVisible: kbd });
      }
    });
    dlg.addEventListener('pointerdown', function () { kbd = false; }, true);
    sw.addEventListener('click', function (e) { var b = e.target.closest('button'); if (b && b.dataset.m !== mode) show(cur, b.dataset.m); });
    dlg.addEventListener('keydown', key);
    dlg.addEventListener('wheel', wheel, { passive: false });          // also over the controls: never the page behind
    st.addEventListener('pointerdown', down);
    st.addEventListener('pointermove', move);
    st.addEventListener('pointerup', up);
    st.addEventListener('pointercancel', up);
    st.addEventListener('lostpointercapture', up);
    im.addEventListener('load', function () { if (!W) { W = im.naturalWidth; H = im.naturalHeight; fit(true); } });
    window.addEventListener('resize', function () { if (dlg.open) fit(V.s <= F * 1.005); });
  }

  // ---- what the link offers
  var INVITE = /\s*(Pulsa para ver el campo completo|Click (to see|for) the full field)\.?\s*$/i;
  var ONLYDET = /^(Detalle|Detail|Campo completo|Full field)\.?$/i;
  function item(a) {
    var pic = a.querySelector('img'), d = a.dataset, o = { a: a, href: a.href, w: +d.w || 0, h: +d.h || 0, ph: pic ? (pic.currentSrc || pic.src) : '' };
    // the page's picture stands in for the original only if it is the same picture (same proportions, 2 %): a crop of it
    // (FieldDepth3D's _rec figures, 13-12-2026) would be stretched to the original's box until that arrives, or for good if it fails
    var pw = pic ? (pic.naturalWidth || +pic.getAttribute('width') || 0) : 0, phh = pic ? (pic.naturalHeight || +pic.getAttribute('height') || 0) : 0;
    if (o.ph && pw && phh && o.w && o.h && Math.abs((pw / phh) / (o.w / o.h) - 1) > 0.02) o.ph = '';
    if (d.det) o.det = { src: new URL(d.det, location.href).href, w: +d.dw || 0, h: +d.dh || 0 };
    if (d.orig) o.orig = { src: new URL(d.orig, location.href).href, w: +d.ow || 0, h: +d.oh || 0 };
    var fell = a.querySelector('.fell'), fig = a.closest('figure'), cap = fig && fig.querySelector('figcaption'), lab = '', txt;
    if (fell) {                                           // a phase: «El Sol a las 18:31 UTC · totalidad»
      var ex = fell.textContent.split('·')[1];
      txt = (pic ? pic.alt : '') + (ex ? ' · ' + ex.trim() : '');
    } else if (cap) {                                     // «Fig. 1.» + the description
      var b = cap.querySelector('b');
      lab = b ? b.textContent.trim() : '';
      txt = cap.textContent.trim();
      if (lab && txt.indexOf(lab) === 0) txt = txt.slice(lab.length).trim();
    } else txt = pic ? pic.alt : '';
    // the figure's caption ends with the instruction for the page («Pulsa para ver el campo completo.»); inside the loupe
    // it is already open, so only the description stays, and it says which view is on screen (V2)
    o.inv = INVITE.test(txt) || d.vista === 'full';           // data-vista: the page already shows the whole field (Atlas III)
    txt = txt.replace(INVITE, '').trim();
    var full = txt, detail = txt;
    if (o.det) {
      if (ONLYDET.test(txt)) { detail = T.d + '.'; full = T.f + '.'; }
      else { var base = txt.replace(/\.?\s*$/, '.'); detail = base; full = base + ' ' + T.f + '.'; }
    }
    o.cap = { det: (lab ? lab + ' ' : '') + detail, full: (lab ? lab + ' ' : '') + full };
    o.alt = pic ? pic.alt : '';
    return o;
  }

  // ---- open / show
  function open(a) {
    if (!dlg) build();
    var grp = a.closest('.fases-l');
    var links = grp ? [].slice.call(grp.querySelectorAll('a[data-lupa]')) : [a];
    items = links.map(item);
    opener = a; ptr = {}; np = 0; g0 = null;
    try { kbd = a.matches(':focus-visible'); } catch (_) { kbd = false; }
    soft = !matchMedia('(prefers-reduced-motion: reduce)').matches;
    dlg.showModal();
    show(links.indexOf(a), null);
    dlg.querySelector('.lupa-x').focus({ preventScroll: true, focusVisible: kbd });
  }

  function show(i, m) {
    var o = items[i], keepView = m && cur === i && W ? snap() : null;
    cur = i; opener = o.a;
    stopSoft();
    mode = m || (o.det && !o.inv ? 'det' : 'full');          // a caption that invites to the whole field opens on it
    var s = mode === 'det' ? o.det : { src: o.href, w: o.w, h: o.h };
    W = s.w; H = s.h;
    im.style.width = W ? W + 'px' : ''; im.style.height = H ? H + 'px' : '';
    im.alt = o.alt;
    var big = new Image(), my = ++tk;
    var first = !o.det && !o.seen && o.ph ? o.ph : s.src;             // the page's own image first (same picture, fewer pixels), the original when it arrives
    im.src = first;
    if (first !== s.src) { big.onload = function () { if (my === tk) im.src = s.src; }; big.src = s.src; }
    o.seen = true;
    // «Abrir original» only when there is a file with more pixels than the one on screen (F1, V2/V3)
    var more = o.orig && o.orig.w && o.orig.h && o.orig.src !== s.src && o.orig.w * o.orig.h > (s.w || 0) * (s.h || 0);
    ori.hidden = !more;
    if (more) ori.href = o.orig.src; else ori.removeAttribute('href');
    sw.hidden = !o.det;
    [].forEach.call(sw.children, function (b) { b.setAttribute('aria-pressed', String(b.dataset.m === mode)); });
    pr.hidden = nx.hidden = items.length < 2;
    pr.setAttribute('aria-disabled', String(!items[i - 1])); nx.setAttribute('aria-disabled', String(!items[i + 1]));
    ley.firstChild.textContent = o.cap[mode];
    dim.textContent = [s.w ? s.w + ' × ' + s.h + ' px' : '', items.length > 1 ? (i + 1) + ' / ' + items.length : ''].filter(Boolean).join(' · ');
    if (items[i + 1]) new Image().src = items[i + 1].href;
    if (items[i - 1]) new Image().src = items[i - 1].href;
    fit(!keepView, keepView);
  }
  function snap() { var cx = B.l + B.w / 2, cy = B.t + B.h / 2; return { u: (cx - V.x) / (W * V.s), v: (cy - V.y) / (H * V.s), z: V.s / F }; }

  // ---- geometry: the fit box leaves room for the controls (top), the legend (bottom) and the arrows of a series (sides)
  function fit(reset, keep) {
    if (!W) return;
    var vw = dlg.clientWidth, vh = dlg.clientHeight, narrow = vw < 600, pad = narrow ? 12 : 28;
    // on a phone «Detalle | Campo completo» and «Abrir original» do not fit side by side: the switch goes to a second row (R9)
    dlg.classList.remove('dos');
    if (!sw.hidden && !ori.hidden && sw.getBoundingClientRect().right > bar.getBoundingClientRect().left - 6) dlg.classList.add('dos');
    var top = dlg.classList.contains('dos') ? 112 : 64, bot = Math.max(pad, ley.offsetHeight + (narrow ? 22 : 36));
    var side = items && items.length > 1 ? (narrow ? 34 : 68) : pad;
    B = { l: side, t: top, w: vw - 2 * side, h: Math.max(80, vh - top - bot) };
    var old = F;
    F = Math.min(B.w / W, B.h / H, 1);                     // never magnified to fit: a 600 px disc stays sharp (V3)
    MAX = Math.max(F * 3, 3);
    if (reset || V.s < F) { V.s = F; center(); }
    else if (keep) { V.s = Math.min(MAX, Math.max(F, keep.z * F)); V.x = B.l + B.w / 2 - keep.u * W * V.s; V.y = B.t + B.h / 2 - keep.v * H * V.s; clamp(); }
    else { V.s = Math.min(MAX, V.s * F / old); clamp(); }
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
  function stopSoft() { clearTimeout(softT); if (im) { im.classList.remove('suave'); fr.classList.remove('suave'); } }   // a new gesture takes the easing away at once (R17)
  function zoomAt(px, py, s, ease) {
    s = Math.min(MAX, Math.max(F, s));
    V.x = px - (px - V.x) * s / V.s; V.y = py - (py - V.y) * s / V.s; V.s = s;
    clamp();
    stopSoft();
    if (ease && soft) { im.classList.add('suave'); fr.classList.add('suave'); softT = setTimeout(stopSoft, 320); }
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
    if (np >= 2 && !ptr[e.pointerId]) return;             // a third finger takes no part: the pinch keeps its two
    stopSoft();
    try { st.setPointerCapture(e.pointerId); } catch (_) {}   // the pointer can be gone already (R7)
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
    } else if (np === 1 && V.s > F * 1.005) { stopSoft(); V.x += dx; V.y += dy; clamp(); put(); }
  }
  function up(e) {
    var p = ptr[e.pointerId];
    if (!p) return;
    delete ptr[e.pointerId];
    var n = np; np = Object.keys(ptr).length;
    if (np === 2) g0 = pair();                            // whichever two fingers are left start from where they are now
    if (n !== 1) { g0 = np === 1 ? null : g0; return; }
    var dx = e.clientX - p.x0, dy = e.clientY - p.y0, now = Date.now();
    if (e.type !== 'pointerup' || p.m) return;             // a cancel or a lost capture is not a tap
    if (Math.abs(dx) < 8 && Math.abs(dy) < 8 && now - p.t < 400) {      // a tap; two close ones toggle
      if (now - tap.t < 340 && Math.hypot(e.clientX - tap.x, e.clientY - tap.y) < 32) { tap.t = 0; toggle(e.clientX, e.clientY); }
      else tap = { t: now, x: e.clientX, y: e.clientY };
    } else if (V.s <= F * 1.005 && Math.abs(dx) > 48 && Math.abs(dx) > 1.5 * Math.abs(dy)) go(dx < 0 ? 1 : -1);
  }
  function go(d) { var i = cur + d; if (items.length > 1 && items[i]) show(i, null); }

  // ---- keyboard: arrows between phases (no modifier: Alt+← is the browser's «back»), focus kept inside (Tab), Esc is the dialog's own
  function key(e) {
    kbd = true;
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    if (e.key === 'ArrowRight' && !e.shiftKey) go(1);
    else if (e.key === 'ArrowLeft' && !e.shiftKey) go(-1);
    else if (e.key === 'Tab') {
      var f = [].filter.call(dlg.querySelectorAll('button, a[href]'), function (x) { return !x.closest('[hidden]'); });
      var i = f.indexOf(D.activeElement), n = f.length;
      if (!n) return;
      e.preventDefault();
      // the focus can be on the canvas or on nothing (after a click): then Tab enters at the first control and Shift+Tab at the last
      f[i < 0 ? (e.shiftKey ? n - 1 : 0) : (i + (e.shiftKey ? -1 : 1) + n) % n].focus();
    }
  }

  D.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a[data-lupa]');
    if (!a || e.defaultPrevented || e.button || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    open(a);
  });
})();
