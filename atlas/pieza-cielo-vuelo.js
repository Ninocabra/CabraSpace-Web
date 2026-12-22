/* CabraSpace · Atlas III — from the naked eye to the photo (styles: pieza-cielo-vuelo.css; markup: tools/atlas3/cielo_pagina.py).
   Nothing here is written for one object. The start is its constellation (the lines of atlas/cielo-base.json), the end is its photo
   (astrometric solution of obs/<slug>/cielo.json), and every caption is worked out from those numbers.
   Everything is done with unit vectors, not with RA and Dec: the 0 h line and the poles are not special places. The view travels along
   a great circle; its «up» is carried along it and eased from north at the start to north at the end, so it never spins at a pole.
   The photo is an <img> placed with the same projection as the stars around it. */
(function () {
  'use strict';
  var D = document, fig = D.querySelector('.vuelo.is-vuelo');
  if (!fig) return;
  var $ = function (s) { return fig.querySelector(s); }, d = fig.dataset, EN = D.documentElement.lang === 'en';
  var esc = $('.vuelo-esc'), cv = $('.vuelo-cv'), x = cv.getContext('2d'), foto = $('.vuelo-foto'), et = $('.vuelo-et'), z = $('.vuelo-z input'), va = $('.vuelo-va'), fin = $('.vuelo-fin');
  var RAD = Math.PI / 180, MOON = 31.1, quiet = matchMedia('(prefers-reduced-motion: reduce)');      // MOON: mean apparent diameter of the full Moon, arcmin
  var B, C, W = 0, H = 0, S0, S1, ink = {}, stage = -1, raf = 0, T0 = 0, P0 = 0, U, M, upU, upM, axis, arc, twist, box;

  // ---- vectors
  function vec(ra, de) { var c = Math.cos(de * RAD); return [c * Math.cos(ra * RAD), c * Math.sin(ra * RAD), Math.sin(de * RAD)]; }
  function dot(a, b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }
  function cross(a, b) { return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]; }
  function lin(a, s, b, t) { return [a[0] * s + b[0] * t, a[1] * s + b[1] * t, a[2] * s + b[2] * t]; }
  function unit(a) { var n = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / n, a[1] / n, a[2] / n]; }
  function turn(v, k, a) { var c = Math.cos(a), s = Math.sin(a); return lin(lin(v, c, cross(k, v), s), 1, k, dot(k, v) * (1 - c)); }      // Rodrigues
  function north(v) { var n = lin([0, 0, 1], 1, v, -v[2]); return Math.hypot(n[0], n[1], n[2]) < 1e-6 ? [1, 0, 0] : unit(n); }
  function angle(a, b) { var c = cross(a, b); return Math.atan2(Math.hypot(c[0], c[1], c[2]), dot(a, b)); }
  function clamp(v, a, b) { return Math.min(b, Math.max(a, v)); }
  function step(v, a, b) { v = clamp((v - a) / (b - a), 0, 1); return v * v * (3 - 2 * v); }
  function num(v, n) { return v.toLocaleString(EN ? 'en' : 'es', { maximumFractionDigits: n, minimumFractionDigits: 0 }); }

  Promise.all([d.base, d.cielo].map(function (u) { return fetch(u).then(function (r) { if (!r.ok) throw new Error(u); return r.json(); }); }))
    .then(function (r) { B = unpack(r[0]); C = r[1]; plan(); start(); })
    .catch(function () { fig.classList.remove('is-vuelo'); });             // no data: the plate, with its photo

  /* atlas/cielo-base.json comes packed: hundredths of a degree and tenths of a magnitude, in flat lists. From here on, vectors.
     B.s = [vector, magnitude], B.n = [vector, name], B.c = constellations {k, n: name, m: where its name goes, l: polylines} */
  function unpack(b) {
    var o = { s: [], c: [] }, e = b.estrellas, i;
    for (i = 0; i < e.length; i += 3) o.s.push([vec(e[i] / 100, e[i + 1] / 100), e[i + 2] / 10]);
    o.n = b.nombres.map(function (n) { return [o.s[n[0]][0], n[EN ? 2 : 1]]; });
    o.c = Object.keys(b.const).map(function (k) {
      var c = b.const[k];
      return { k: k, n: c[EN ? 1 : 0], m: vec(c[2] / 100, c[3] / 100), l: (b.lineas[k] || []).map(function (f) { var l = []; for (var i = 0; i < f.length; i += 2) l.push(vec(f[i] / 100, f[i + 1] / 100)); return l; }) };
    });
    return o;
  }
  // ---- what never changes: the two ends of the trip and the stars as vectors
  function plan() {
    M = vec(+d.ra, +d.dec); upM = north(M);
    B.mine = B.c.filter(function (c) { return c.k === d.const; })[0];
    var pts = B.mine ? [].concat.apply([], B.mine.l) : [];
    U = unit(pts.reduce(function (a, p) { return lin(a, 1, p, 1); }, lin(M, pts.length ? pts.length * 0.35 : 1, M, 0)));       // between the figure and the object
    upU = north(U);
    var far = pts.concat([M]).reduce(function (m, p) { return Math.max(m, angle(U, p) / RAD); }, 0);
    box = clamp(2.3 * far, 34, 110);                                                                                    // degrees on the short side at the start
    arc = angle(U, M); axis = arc > 1e-5 ? unit(cross(U, M)) : M;
    var end = turn(upU, axis, arc);
    twist = Math.atan2(dot(cross(end, upM), M), dot(end, upM));
    C.s = C.estrellas.map(function (s) { return [vec(s[0], s[1]), s[2]]; });
    C.g = C.s.reduce(function (m, s) { return Math.max(m, s[1]); }, 7);
    // the nearest star with a name, to say how far the object is from something you can point at
    C.ref = B.n.reduce(function (m, s) { var a = angle(s[0], M) / RAD; return !m || a < m[1] ? [s[1], a] : m; }, null);
    var a = C.cd[0], b = C.cd[1];
    C.aw = Math.hypot(a[0], b[0]) * C.w * 60; C.ah = Math.hypot(a[1], b[1]) * C.h * 60;                 // the field, arcmin
    C.o = vec(C.centro[0], C.centro[1]); C.n = north(C.o); C.e = cross(C.n, C.o);
  }
  function pixel(px, py) {                                          // pixel of the photo -> direction in the sky (gnomonic, the solution's own)
    var u = px - C.w / 2, v = py - C.h / 2, xi = (C.cd[0][0] * u + C.cd[0][1] * v) * RAD, eta = (C.cd[1][0] * u + C.cd[1][1] * v) * RAD;
    return unit(lin(lin(C.o, 1, C.e, xi), 1, C.n, eta));
  }
  function view(t) {
    var s = S0 * Math.pow(S1 / S0, t), go = t >= 1 ? 1 : (1 - Math.pow(S0 / s, 1.5)) / (1 - Math.pow(S0 / S1, 1.5));
    var c = turn(U, axis, arc * go), up = turn(turn(upU, axis, arc * go), c, twist * step(go, 0, 1)), right = cross(c, up);
    return {
      s: s, t: t, c: c,
      p: function (v) {                                             // stereographic: [x, y] on screen, or null behind the observer
        var q = dot(v, c); if (q < -0.5) return null;
        var k = 2 / (1 + q) / RAD * s; return [W / 2 + k * dot(v, right), H / 2 - k * dot(v, up)];
      }
    };
  }

  // ---- drawing
  function tokens() { var c = getComputedStyle(D.body); ['s1', 'tx', 't2', 't3', 'gold', 'gold2', 'ver', 'c', 'pt'].forEach(function (k) { ink[k] = c.getPropertyValue('--' + k).trim(); }); }
  function path(P, l) { var open = false; l.forEach(function (v) { var p = P(v); if (!p) { open = false; return; } open ? x.lineTo(p[0], p[1]) : x.moveTo(p[0], p[1]); open = true; }); }
  function label(s, a, b) { x.lineWidth = 5; x.lineJoin = 'round'; x.strokeStyle = ink.s1; x.strokeText(s, a, b); x.fillText(s, a, b); }      // with a halo of the ground
  function inside(p, m) { return p && p[0] > -m && p[1] > -m && p[0] < W + m && p[1] < H + m; }
  function draw() {
    var t = z.value / 1000, w = view(t), P = w.p, s = w.s, K = clamp(Math.min(W, H) / 640, 0.85, 1.6), o = P(M), fw = C.aw / 60 * s;
    var chart = 1 - step(s / S0, 2.5, 9), photo = step(fw, 26, 150), r, i;
    x.clearRect(0, 0, W, H);
    if (chart > 0) {
      x.globalAlpha = chart; x.lineWidth = 1; x.strokeStyle = ink.pt; x.beginPath();
      B.grid.forEach(function (l) { path(P, l); }); x.stroke();
      B.c.forEach(function (c) {
        var mine = c.k === d.const;
        x.strokeStyle = mine ? ink.gold2 : ink.c; x.lineWidth = mine ? 1.6 * K : 1; x.beginPath(); c.l.forEach(function (l) { path(P, l); }); x.stroke();
      });
    }
    // the faintest star drawn goes down as the field closes: from the naked eye to the last of Gaia
    var lim = 6.3 + (C.g - 6.3) * t;
    x.fillStyle = ink.tx; x.globalAlpha = 1;
    dots(B.s, 1); if (t > 0.12) dots(C.s, step(t, 0.12, 0.4));
    function dots(L, a) {
      x.globalAlpha = a;
      for (i = 0; i < L.length; i++) {
        if (L[i][1] > lim) continue;
        var p = P(L[i][0]); if (!inside(p, 9)) continue;
        r = K * clamp((lim + 0.7 - L[i][1]) * 0.62, 0.5, 5.2); x.beginPath(); x.arc(p[0], p[1], r, 0, 7); x.fill();
      }
      x.globalAlpha = 1;
    }
    if (chart > 0) {
      x.globalAlpha = chart; x.textAlign = 'center';
      B.c.forEach(function (c) {
        var mine = c.k === d.const, p = P(c.m); if (!inside(p, 0) || (!mine && W < 700)) return;
        x.font = 'italic ' + (mine ? 24 : 16) * K + 'px "IM Fell English",serif'; x.fillStyle = mine ? ink.gold2 : ink.t3; label(c.n, p[0], p[1]);
      });
    }
    var near = step(s / S0, 1.3, 2.2) * (1 - photo * 0.999);
    if (near > 0) {
      x.textAlign = 'left'; x.globalAlpha = near; x.fillStyle = ink.t2; x.font = 'italic ' + 16 * K + 'px "IM Fell English",serif';
      B.n.forEach(function (n) { var p = P(n[0]); if (inside(p, 0)) label(n[1], p[0] + 9 * K, p[1] - 7 * K); });
    }
    x.globalAlpha = 1;
    if (o && photo < 1) {                                            // the object, still too small to be seen
      x.globalAlpha = 1 - photo; x.strokeStyle = x.fillStyle = ink.ver; x.lineWidth = 1.6; r = Math.max(13 * K, fw * 0.62);
      x.beginPath(); x.arc(o[0], o[1], r, 0, 7); x.stroke();
      x.textAlign = 'left'; x.fillStyle = ink.tx; x.font = 'italic ' + 20 * K + 'px "IM Fell English",serif'; label(d.obj, o[0] + r + 7 * K, o[1] + 6 * K);
      x.globalAlpha = 1;
    }
    var half = place(P, photo, t);
    // the full Moon at the same scale, beside the photo, while the caption compares them
    var mr = MOON / 120 * s, moon = step(fw, 90, 170) * (1 - step(t, 0.9, 0.97));
    if (moon > 0) {                                              // to the right of the photo; if it does not fit, to its left, or above it
      var mx = W / 2 + half[0] + mr + 14, my = H / 2; if (mx + mr > W - 8) mx = W - mx; if (mx - mr < 8) { mx = W / 2; my = H / 2 - half[1] - mr - 10; }
      if (my - mr > 0) {
        x.globalAlpha = moon; x.strokeStyle = ink.gold; x.lineWidth = 1.2; x.setLineDash([5, 5]); x.beginPath(); x.arc(mx, my, mr, 0, 7); x.stroke(); x.setLineDash([]);
        x.textAlign = 'center'; x.fillStyle = ink.gold2; x.font = 'italic ' + 17 * K + 'px "IM Fell English",serif'; label(EN ? 'full Moon' : 'Luna llena', mx, my + 6); x.globalAlpha = 1;
      }
    }
    say(t >= 0.985 ? 3 : fw > Math.min(W, 900) * 0.12 ? 2 : s / S0 > 1.9 ? 1 : 0);
  }
  /* The photo, put with three points of its own solution; over one degree of sky an affine map and the true one differ by far less than a pixel */
  function place(P, a, t) {
    var o = P(pixel(C.w / 2, C.h / 2)), q = 200, h = P(pixel(C.w / 2 + q, C.h / 2)), v = P(pixel(C.w / 2, C.h / 2 + q));
    foto.style.visibility = a > 0 && o ? 'visible' : 'hidden'; foto.style.opacity = a;
    foto.classList.toggle('on', t >= 0.985); foto.tabIndex = t >= 0.985 ? 0 : -1;
    if (!o) return [0, 0];
    var m = [(h[0] - o[0]) / q, (h[1] - o[1]) / q, (v[0] - o[0]) / q, (v[1] - o[1]) / q];
    foto.style.transform = 'matrix(' + m.map(function (n) { return n.toFixed(6); }).join() + ',' + (o[0] - m[0] * C.w / 2 - m[2] * C.h / 2).toFixed(2) + ',' + (o[1] - m[1] * C.w / 2 - m[3] * C.h / 2).toFixed(2) + ')';
    return [Math.abs(o[0] - W / 2) + (Math.abs(m[0]) * C.w + Math.abs(m[2]) * C.h) / 2, Math.abs(o[1] - H / 2) + (Math.abs(m[1]) * C.w + Math.abs(m[3]) * C.h) / 2];      // half its box, from the centre
  }
  // ---- the captions: constellation, distance to a star you can point at, size of the field in full Moons
  function deg(a) { return a < 1 ? num(a * 60, 0) + '′' : num(a, a < 10 ? 1 : 0) + '°'; }
  function say(n) {
    if (n === stage) return; stage = n;
    var name = B.mine ? B.mine.n : '', big = Math.max(C.aw, C.ah), small = Math.min(C.aw, C.ah), moons = num(big / MOON, 1);
    var L = [
      EN ? ['With the naked eye', (name ? name + '. ' : '') + d.obj + ' is inside the red circle.'] : ['A simple vista', (name ? name + '. ' : '') + d.obj + ' está dentro del círculo rojo.'],
      EN ? ['Getting closer', d.obj + ' is ' + deg(C.ref[1]) + ' from ' + C.ref[0] + ', the nearest star with a name.'] : ['Más cerca', d.obj + ' está a ' + deg(C.ref[1]) + ' de ' + C.ref[0] + ', la estrella con nombre más próxima.'],
      EN ? ['The field of the photo', num(big, 0) + '′ × ' + num(small, 0) + '′. Its long side is as wide as ' + moons + ' full Moons.'] : ['El campo de la foto', num(big, 0) + '′ × ' + num(small, 0) + '′. Su lado largo equivale a ' + moons + (moons === '1' ? ' Luna llena.' : ' lunas llenas.')],
      EN ? [d.titulo, 'In its place among the stars, with north up. Press the photo to open it.'] : [d.titulo, 'En su sitio entre las estrellas, con el norte arriba. Pulsa la foto para abrirla.']
    ][n];
    et.firstChild.textContent = L[0]; et.lastChild.textContent = L[1]; z.setAttribute('aria-valuetext', L[0]);
  }

  // ---- running
  function fit() {
    W = esc.clientWidth; H = esc.clientHeight; if (!W || !H) return;
    var k = Math.min(2, devicePixelRatio || 1); cv.width = Math.round(W * k); cv.height = Math.round(H * k); x.setTransform(k, 0, 0, k, 0, 0);
    S0 = Math.min(W, H) * 0.94 / box;
    // the end: the short side of the photo a little over the short side of the window, never more than one screen pixel per pixel of the file
    var px = Math.min(Math.hypot(C.cd[0][0], C.cd[1][0]), Math.hypot(C.cd[0][1], C.cd[1][1]));
    S1 = Math.max(S0 * 1.5, Math.min(1.12 * Math.min(W, H) / Math.min(C.aw, C.ah) * 60, 1 / px));
    draw();
  }
  var ease = function (p) { return step(p, 0, 1); };
  function inv(v) { var a = 0, b = 1; for (var i = 0; i < 24; i++) { var m = (a + b) / 2; if (ease(m) < v) a = m; else b = m; } return a; }
  function stop() { cancelAnimationFrame(raf); raf = 0; va.textContent = va.dataset.va; }
  function fly() {
    if (raf) return stop();
    if (z.value >= 999) z.value = 0;
    if (quiet.matches) { z.value = 1000; return draw(); }
    P0 = inv(z.value / 1000); T0 = 0; va.textContent = va.dataset.para;
    raf = requestAnimationFrame(function tick(now) {
      T0 = T0 || now;
      var p = Math.min(1, P0 + (now - T0) / 9000);
      z.value = Math.round(1000 * ease(p));
      if (p < 1) raf = requestAnimationFrame(tick); else stop();
      draw();
    });
  }
  function start() {
    B.grid = [];
    for (var ra = 0; ra < 360; ra += 15) { var m = []; for (var de = -80; de <= 80; de += 4) m.push(vec(ra, de)); B.grid.push(m); }
    for (var q = -80; q <= 80; q += 10) { var c = []; for (var r = 0; r <= 360; r += 4) c.push(vec(r, q)); B.grid.push(c); }
    foto.style.width = C.w + 'px'; foto.style.height = C.h + 'px'; foto.draggable = false;
    va.dataset.va = va.textContent;
    tokens(); new ResizeObserver(fit).observe(esc); fit();
    z.addEventListener('input', function () { if (raf) stop(); draw(); });
    va.addEventListener('click', fly);
    fin.addEventListener('click', function () { if (raf) stop(); z.value = 1000; draw(); foto.focus({ preventScroll: true }); });
    var re = function () { tokens(); draw(); };
    D.addEventListener('cabra:tema', re); new MutationObserver(re).observe(D.body, { attributes: true, attributeFilter: ['class'] });
    if (D.fonts && D.fonts.ready) D.fonts.ready.then(draw);
    D.addEventListener('visibilitychange', function () { if (D.hidden && raf) stop(); });
    new IntersectionObserver(function (es) { if (raf && !es[es.length - 1].isIntersecting) stop(); }).observe(esc);
  }
})();
