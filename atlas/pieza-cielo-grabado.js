/* CabraSpace · Atlas III — engraving over photo (styles: pieza-cielo-grabado.css; markup: tools/atlas3/cielo_pagina.py).
   A canvas painted with the page's own colours covers the photo; the pointer rubs it out, and what is rubbed out stays so.
   Memory, one key per plate and shared by the plate and the home page: «cabra:desvelado:<slug>» = "1" once the photo is
   uncovered for good, or the trail so far as "x,y x,y ..." (thousandths of the picture), replayed on the next visit.
   Opens for good: 40 % rubbed out, a click or tap on it, Enter on the link, or its button. */
(function () {
  'use strict';
  var D = document, quiet = matchMedia('(prefers-reduced-motion: reduce)');
  var R = 0.085, NEED = 0.4, GX = 48, GY = 36, MAXP = 800;         // brush radius (of the width), share that opens it, coverage grid; after MAXP points only those that uncover something new are kept
  [].forEach.call(D.querySelectorAll('.grab-f'), start);

  function start(fig) {
    var a = fig.querySelector('.lam-marco'), box = fig.querySelector('.grab-caja'), KEY = 'cabra:desvelado:' + fig.dataset.slug;
    var bOpen = fig.querySelector('.grab-abre'), bBack = fig.querySelector('.grab-cierra');
    var cv = null, x, pts = [], last = null, grid, art = null, opening = false, replay = false, saveT = 0;

    function read() { try { return localStorage.getItem(KEY) || ''; } catch (e) { return ''; } }
    function write(v) { try { localStorage.setItem(KEY, v); } catch (e) { /* private window: it lasts as long as the page */ } }
    function save() { clearTimeout(saveT); saveT = 0; if (!replay && !opening && pts.length && read() !== '1') write(pts.join(' ')); }

    if (fig.classList.contains('is-velo')) {
      pts = read().split(' ').filter(function (p) { return /^\d+,\d+$/.test(p); }).slice(0, MAXP + GX * GY);
      near(load);
    }

    function near(go) {
      if (!window.IntersectionObserver) return go();
      var io = new IntersectionObserver(function (es) { if (es.some(function (e) { return e.isIntersecting; })) { io.disconnect(); go(); } }, { rootMargin: '600px' });
      io.observe(fig);
    }
    function load() {
      if (art) return build();
      var im = new Image();
      im.onload = function () { art = im; if (fig.classList.contains('is-velo')) build(); };
      im.onerror = function () { fig.classList.remove('is-velo'); };        // no engraving: the photo, as if nothing
      im.src = fig.dataset.grabado;
    }
    function build() {
      if (!cv) {
        cv = D.createElement('canvas'); x = cv.getContext('2d');
        if (!pts.length) fig.classList.add('is-llega');
        box.appendChild(cv); ro.observe(box);
      }
      paint();
      fig.classList.add('is-lienzo');
    }
    var ro = new ResizeObserver(function () { if (cv && !opening && Math.abs(cv.width - width()) > 2) paint(); });
    function width() { return Math.round(Math.min(art.naturalWidth, box.clientWidth * Math.min(2, devicePixelRatio || 1))); }

    // ---- the plate: ground, engraving and the trail so far
    function paint() {
      if (!box.clientWidth || !box.clientHeight) return;             // not laid out yet: the observer calls again
      var css = getComputedStyle(fig), w = cv.width = width(), h = cv.height = Math.round(w * box.clientHeight / box.clientWidth), t = D.createElement('canvas'), q = t.getContext('2d');
      t.width = w; t.height = h;
      q.imageSmoothingQuality = 'high'; q.drawImage(art, 0, 0, w, h);
      q.globalCompositeOperation = 'source-in'; q.fillStyle = css.getPropertyValue('--tinta'); q.fillRect(0, 0, w, h);
      x.globalCompositeOperation = 'source-over'; x.fillStyle = css.getPropertyValue('--bg'); x.fillRect(0, 0, w, h); x.drawImage(t, 0, 0);
      grid = new Uint8Array(GX * GY);
      pts.forEach(function (p) { p = p.split(','); dab(p[0] / 1000, p[1] / 1000); });
    }
    function dab(u, v) {
      var w = cv.width, h = cv.height, r = R * w, g = x.createRadialGradient(u * w, v * h, 0, u * w, v * h, r);
      g.addColorStop(0, 'rgb(0 0 0)'); g.addColorStop(0.62, 'rgb(0 0 0)'); g.addColorStop(1, 'rgb(0 0 0 / 0)');        // only its alpha counts: it erases
      x.globalCompositeOperation = 'destination-out'; x.fillStyle = g; x.fillRect(u * w - r, v * h - r, 2 * r, 2 * r);
      var k = R * 0.8, ky = k * w / h, fresh = false;
      for (var j = Math.max(0, Math.floor((v - ky) * GY)); j < Math.min(GY, (v + ky) * GY); j++) {
        for (var i = Math.max(0, Math.floor((u - k) * GX)); i < Math.min(GX, (u + k) * GX); i++) {
          var dx = ((i + 0.5) / GX - u) / k, dy = ((j + 0.5) / GY - v) / ky;
          if (dx * dx + dy * dy <= 1 && !grid[j * GX + i]) { grid[j * GX + i] = 1; fresh = true; }
        }
      }
      return fresh;
    }
    function share() {                                   // of what the frame lets see (on the home page it crops the plate)
      var f = a.getBoundingClientRect(), b = box.getBoundingClientRect(), n = 0, on = 0;
      for (var j = 0; j < GY; j++) for (var i = 0; i < GX; i++) {
        var px = b.left + (i + 0.5) / GX * b.width, py = b.top + (j + 0.5) / GY * b.height;
        if (px < f.left || px > f.right || py < f.top || py > f.bottom) continue;
        n++; on += grid[j * GX + i];
      }
      return n ? on / n : 0;
    }
    function spot(e) { var b = box.getBoundingClientRect(); return [(e.clientX - b.left) / b.width, (e.clientY - b.top) / b.height]; }
    function rub(e) {
      if (!cv || !grid || !e.isPrimary || opening || !fig.classList.contains('is-velo')) return;
      var p = spot(e), from = last || p, d = Math.hypot(p[0] - from[0], p[1] - from[1]);
      if (last && d < 0.02) return;
      for (var n = Math.max(1, Math.ceil(d / 0.03)), i = last ? 1 : n; i <= n; i++) {          // no gaps in a quick stroke
        var u = from[0] + (p[0] - from[0]) * i / n, v = from[1] + (p[1] - from[1]) * i / n;
        if (u < 0 || v < 0 || u > 1 || v > 1) continue;
        if (dab(u, v) || pts.length < MAXP) pts.push(Math.round(u * 1000) + ',' + Math.round(v * 1000));
      }
      last = p;
      if (share() >= NEED) open(p); else if (!saveT) saveT = setTimeout(save, 400);
    }
    a.addEventListener('pointermove', rub);
    a.addEventListener('pointerleave', function () { last = null; save(); });
    a.addEventListener('pointercancel', function () { last = null; save(); });
    addEventListener('pagehide', save);

    // ---- opening it for good
    function open(p) {
      if (opening || !fig.classList.contains('is-velo')) return;
      write('1');
      opening = true;
      if (!cv || quiet.matches) return done();
      p = p || [0.5, 0.5];
      var w = cv.width, h = cv.height, t0 = 0, max = 1.25 * Math.hypot(Math.max(p[0], 1 - p[0]) * w, Math.max(p[1], 1 - p[1]) * h);
      x.globalCompositeOperation = 'destination-out';
      requestAnimationFrame(function tick(now) {
        t0 = t0 || now;
        var k = Math.min(1, (now - t0) / 900), r = Math.max(1, max * k * k * (3 - 2 * k)), g = x.createRadialGradient(p[0] * w, p[1] * h, r * 0.8, p[0] * w, p[1] * h, r);
        g.addColorStop(0, 'rgb(0 0 0)'); g.addColorStop(1, 'rgb(0 0 0 / 0)');
        x.fillStyle = g; x.fillRect(0, 0, w, h);
        if (k < 1) requestAnimationFrame(tick); else done();
      });
    }
    function done() {
      var had = D.activeElement === bOpen;
      if (cv) { ro.disconnect(); cv.remove(); cv = null; }
      opening = false; pts = []; last = null;
      fig.classList.remove('is-velo', 'is-lienzo', 'is-llega'); fig.classList.add('is-visto');
      if (had) a.focus({ preventScroll: true });
    }
    // covered, a press uncovers it; uncovered, the link does what it always did (the lupa, or the plate from the home page)
    fig.addEventListener('click', function (e) {
      if (!fig.classList.contains('is-velo') || !a.contains(e.target) || e.button || e.ctrlKey || e.shiftKey || e.altKey || e.metaKey) return;
      e.preventDefault(); e.stopPropagation();
      open(e.detail ? spot(e) : null);
    }, true);
    bOpen.addEventListener('click', function () { open(null); });
    bBack.addEventListener('click', function () {          // to look at the engraving again; the memory stays: next time, the photo
      replay = true; pts = [];
      fig.classList.remove('is-visto'); fig.classList.add('is-velo');
      load(); bOpen.focus({ preventScroll: true });
    });
    function repaint() { if (cv && !opening) paint(); }
    D.addEventListener('cabra:tema', repaint);
    new MutationObserver(repaint).observe(D.body, { attributes: true, attributeFilter: ['class'] });
  }
})();
