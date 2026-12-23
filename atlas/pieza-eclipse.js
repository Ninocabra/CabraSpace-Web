/* CabraSpace · Atlas III — piece «eclipse»: scrolling moves the Moon across the Sun and takes the page (header, orla, background) from paper to
   black and back. Data: the JSON in the section (tools/atlas3/eclipse.py <- `scene` in obs/observaciones.json).
   Position -> u (0..1) -> UTC time -> Moon, light, texts. The colours are the tokens of atlas2-marco.css §1, read from the sheet, mixed and written
   on the scene, the header and the orla (on <body> they would restyle the whole page in every frame); outside the scene nothing is left.
   No timers; no frame is asked for once settled. Kept in atlas/leeme-eclipse.md. */
(function () {
  'use strict';
  var D = document, R = D.documentElement, B = D.body, sec = D.querySelector('.ecl');
  if (!sec || !R.classList.contains('ecl-on')) return;
  var $ = function (s) { return sec.querySelector(s); }, J = JSON.parse($('.ecl-datos').textContent);
  var pin = $('.ecl-fija'), box = $('.ecl-in'), sun = $('.ecl-sol'), moon = $('.ecl-sol i'), cor = $('.ecl-corona'), head = $('.pag-tx'), tx = $('.ecl-tx'),
      hour = $('.ecl-h b'), say = $('.ecl-f'), ctl = $('.ecl-mando'), play = $('.ecl-ver'), foto = $('.ecl-foto'), frame = $('.ecl-marco'), fhour = $('.ecl-foto b'), nav = D.getElementById('navbar');
  var still = matchMedia('(prefers-reduced-motion: reduce)');

  // Phases first: not two coronas in a row
  var note = D.querySelector('.ecl-nota'), fig = D.querySelector('.lam-natural--foto'), phases = D.querySelector('.fases'), dead = 0;
  if (note && fig) note.after(fig);

  function clamp(x, a, b) { return Math.min(b, Math.max(a, x)); }
  function mix(a, b, t) { return a + (b - a) * t; }
  function step(x, a, b) { x = clamp((x - a) / (b - a), 0, 1); return x * x * (3 - 2 * x); }
  function secs(s) { var p = s.split(':'); return p[0] * 3600 + p[1] * 60 + (+p[2] || 0); }
  var C = J.contacts.map(secs), T0 = secs(J.start), T1 = secs(J.end), Q = J.ratio, F = Math.min(14, (C[2] - C[1]) / 5), U1 = 0.05, A = 0.5, Z = 0.72, U2 = 0.93;
  var lines = J.lines.map(function (l) { return [secs(l[0]), l[1]]; }), photos = J.photos.map(function (p) { return [secs(p[0]), p[1], p[0]]; });

  // Travel -> time. Dawn until U1, the visitor's mode after U2, totality in A..Z; time slows down towards it
  function time(u) {
    return u <= U1 ? T0 : u < A ? mix(T0, C[1], 1 - Math.pow(1 - (u - U1) / (A - U1), 1.5)) : u < Z ? mix(C[1], C[2], (u - A) / (Z - A)) : u < U2 ? mix(C[2], T1, Math.pow((u - Z) / (U2 - Z), 1.3)) : T1;
  }
  // The Moon at each contact (solar radii, y down)
  var at = [1 + Q, Q - 1, Q - 1, 1 + Q].map(function (d, i) { var a = J.deg[i] * Math.PI / 180; return [d * Math.cos(a), -d * Math.sin(a)]; });
  function place(t) { var i = t < C[1] ? 0 : t < C[2] ? 1 : 2, k = clamp((t - C[i]) / (C[i + 1] - C[i]), 0, 1); return [mix(at[i][0], at[i + 1][0], k), mix(at[i][1], at[i + 1][1], k)]; }
  function zone(t) { return t < C[1] ? 0 : t <= C[2] ? 1 : 2; }
  // Fraction of the disc covered, distance d
  function cover(d) {
    if (d >= 1 + Q) return 0;
    if (d <= Q - 1) return 1;
    var a = Math.acos(clamp((d * d + 1 - Q * Q) / (2 * d), -1, 1)), b = Math.acos(clamp((d * d + Q * Q - 1) / (2 * d * Q), -1, 1));
    return (a + Q * Q * b - 0.5 * Math.sqrt(Math.max(0, (1 + Q - d) * (d + 1 - Q) * (d - 1 + Q) * (d + 1 + Q)))) / Math.PI;
  }

  var AREA = ['--bg', '--s1', '--s2', '--line'], RULE = ['--c', '--cb', '--c2', '--pt'], INK = ['--tx', '--t2', '--t3', '--gold', '--gold2', '--ver', '--ink'], ALL = AREA.concat(RULE, INK);
  function rgba(s) {
    s = s.trim();
    if (s[0] === '#') { if (s.length < 6) s = s.replace(/[^#]/g, '$&$&'); return [1, 3, 5].map(function (i) { return parseInt(s.substr(i, 2), 16); }).concat(1); }
    var n = s.match(/[\d.]+/g).map(Number); return [n[0], n[1], n[2], n.length > 3 ? n[3] : 1];
  }
  var TOK = { ':root': {}, 'body.papel': {}, 'body.night-vision': {} };
  [].forEach.call(D.styleSheets, function (sh) {
    var rules; try { rules = sh.cssRules; } catch (e) { return; }      // web fonts, another domain
    [].forEach.call(rules, function (r) {
      // one of a list counts too: «:root, body.papel :is(…)» is where atlas2-marco.css writes the carbon colours
      (r.selectorText || '').split(',').forEach(function (one) {
        var m = TOK[one.trim()]; if (!m) return;
        ALL.forEach(function (k) { var v = r.style.getPropertyValue(k); if (v) m[k] = rgba(v); });
      });
    });
  });
  function mode(name) { var o = {}; ALL.forEach(function (k) { o[k] = (TOK[name] || {})[k] || TOK[':root'][k]; }); return o; }
  var PAPER = mode('body.papel'), CARBON = mode(':root'), NIGHT = mode('body.night-vision');
  if (ALL.some(function (k) { return !CARBON[k]; })) { R.classList.remove('ecl-on'); return; }      // a colour is missing: the plain plate, never half a scene
  function lum(c) { var f = function (v) { v /= 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); }
  function blend(a, b, t) { return a.map(function (v, i) { return mix(v, b[i], t); }); }
  function css(c) { var n = c.slice(0, 3).map(Math.round); return c[3] < 1 ? 'rgba(' + n + ',' + c[3].toFixed(3) + ')' : 'rgb(' + n + ')'; }

  var last = '', painted = false, orla = [], sheets = [], coarse = '';
  function tokens(els, out) { els.forEach(function (e) { for (var k in out) e.style.setProperty(k, out[k]); }); }
  // dark: 1 = black; own: 1 = the visitor's mode; total: 1 = only the corona is left
  function paint(dark, own, total) {
    var night = B.classList.contains('night-vision'), mine = night ? NIGHT : B.classList.contains('papel') ? PAPER : CARBON;
    dark = Math.round(dark * 250) / 250; own = Math.round(own * 125) / 125; total = Math.round(total * 50) / 50;
    var key = [dark, own, total, mine === NIGHT ? 'n' : mine === PAPER ? 'p' : 'c'].join();
    if (key === last) return;
    last = key;
    if (own >= 1) return clean();
    // Night has no day: from a dark red to black
    var day = night ? NIGHT : PAPER, deep = night ? NIGHT : CARBON, out = {};
    AREA.forEach(function (k) {
      var a = night && k === '--bg' ? day['--s2'] : day[k], b = deep[k].map(function (v, i) { return i < 3 ? v * 0.4 : v; });
      // paper goes to black through its own tan (--line), a low Sun; straight it would be grey
      var mid = night || k !== '--bg' ? null : day['--line'];
      out[k] = blend(mid ? dark < 0.4 ? blend(a, mid, dark / 0.4) : blend(mid, b, (dark - 0.4) / 0.6) : blend(a, b, dark), mine[k], own);
    });
    RULE.forEach(function (k) { var c = blend(blend(day[k], deep[k], dark), mine[k], own); c[3] *= 1 - total; out[k] = c; });
    // Text is not mixed (it would melt into the paper): ink or cream; they tie at 0.18
    var ink = night ? NIGHT : lum(out['--bg']) > 0.18 ? PAPER : CARBON;
    // near the tie not even the ink of each side is enough (3.9:1): there it goes to pure black or white (4.6:1)
    var near = night ? 0 : clamp(1.6 - Math.abs(Math.log((lum(out['--bg']) + 0.05) / 0.23)) / 0.5, 0, 1), pure = ink === PAPER ? [0, 0, 0, 1] : [255, 255, 255, 1];
    INK.forEach(function (k) { out[k] = near && k !== '--ink' ? blend(ink[k], pure, near) : ink[k]; });
    ALL.forEach(function (k) { out[k] = css(out[k]); });
    [B, nav, moon].forEach(function (e) { if (e) e.style.backgroundColor = e === nav && total ? 'transparent' : out['--bg']; });
    // Only the background needs every shade; the rest follows in 16 steps
    key = [Math.round(dark * 16), Math.round(own * 16), total < 1 ? Math.round(total * 8) : 'all', ink === PAPER, key.slice(-1)].join();
    if (key !== coarse) {
      coarse = key;
      tokens(nav ? [sec, nav] : [sec], out);
      sheets.forEach(function (e) { e.style.borderColor = out['--c']; });
      out['--orla-op'] = out['--orla-m'] = total < 1 ? '' : 0;
      tokens(orla, out);
    }
    painted = true;
  }
  function clean() {
    if (!painted) return;
    [sec, nav].concat(orla).forEach(function (e) { if (e) ALL.concat('--orla-op', '--orla-m').forEach(function (k) { e.style.removeProperty(k); }); });
    [B, nav, moon].forEach(function (e) { if (e) e.style.backgroundColor = ''; }); sheets.forEach(function (e) { e.style.borderColor = ''; });
    painted = false; coarse = '';
  }

  var top = 0, travel = 1, r = 100, short = false, drop = 0;
  function measure() {
    var W = sec.clientWidth, vw = R.clientWidth, h = box.offsetHeight, H = pin.offsetHeight, tall = vw <= h, c = J.corona;
    var s = sec.getBoundingClientRect();
    orla = [].slice.call(D.querySelectorAll('.orla, .orla-m, .esq')); sheets = [].slice.call(D.querySelectorAll('.hoja, .hoja-in'));
    top = s.top + scrollY; travel = Math.max(1, sec.offsetHeight - H);
    var nh = nav ? nav.offsetHeight : 0, cx = W / 2, low = h - tx.offsetHeight - ctl.offsetHeight - 34;
    var cy = tall ? (nh + low) / 2 : h * 0.52;
    // The photograph covers the window, its Moon on the Sun, and gives the Sun its size
    var img = cor.firstChild, iw = 2000, ih = iw * c.h, gx = s.left + cx;
    var k = Math.max(gx / (c.cx * iw), (vw - gx) / ((1 - c.cx) * iw), cy / (c.cy * ih), (H - cy) / ((1 - c.cy) * ih));
    r = c.r * iw * k / Q;
    // Phone: the Sun starts below the title, and the text may have to wait
    drop = tall ? Math.max(0, head.getBoundingClientRect().bottom - box.getBoundingClientRect().top + r + 12 - cy) : 0;
    short = h <= 560 || tall && cy + drop + r > low;
    var v = { '--r': r + 'px', '--cx': cx + 'px', '--cy': cy + 'px', '--q': Q, '--k': 1.012 / sec.dataset.disco };
    for (var n in v) sec.style.setProperty(n, v[n]);
    if (img) { img.style.width = iw * k + 'px'; img.style.left = gx - c.cx * iw * k + 'px'; img.style.top = cy - c.cy * ih * k + 'px'; }
    return iw * k;
  }

  function loadCorona() {
    if (cor.firstChild) return;
    var img = new Image(), need = measure() * Math.min(devicePixelRatio || 1, 2);
    img.alt = ''; img.decoding = 'async';
    img.src = J.corona.large && need > 2600 && R.clientWidth > 1000 ? J.corona.large : J.corona.src;
    cor.appendChild(img); measure();
  }
  var shots = [], shown = -1;
  function shot(i) {
    [i, i + 1].forEach(function (n) {
      if (!photos[n] || shots[n]) return;
      var img = shots[n] = new Image(); img.alt = ''; img.decoding = 'async'; img.src = photos[n][1]; frame.appendChild(img);
    });
    if (i === shown) return;
    if (shots[shown]) shots[shown].classList.remove('on');
    shots[i].classList.add('on'); fhour.textContent = photos[i][2]; shown = i;
  }

  var u = -1, own = 1, before = 0, asked = 0, clock = '', text = '', cells = [], playing = 0;
  function fade(el, o) { el.style.opacity = o >= 1 ? '' : o.toFixed(3); el.style.visibility = el === nav || el === ctl ? '' : o < 0.004 ? 'hidden' : 'visible'; el.style.pointerEvents = o < 0.2 ? 'none' : ''; }
  function draw() {
    var t = time(u), p = place(t), d = Math.hypot(p[0], p[1]), full = t >= C[1] && t <= C[2], ob = full ? 1 : Math.min(0.9999, cover(d));
    var out = 1 - step(t, C[2] - F, C[2]), total = Math.min(step(t, C[1], C[1] + F), out), hush = Math.min(step(t, C[1] + 0.9 * F, C[1] + 1.9 * F), out);
    paint(mix(1 - Math.pow(1 - ob, 0.42), 1, total), own, total);
    moon.style.transform = 'translate(' + (p[0] * r).toFixed(2) + 'px,' + (p[1] * r).toFixed(2) + 'px)';
    fade(cor, total); cor.style.opacity = total.toFixed(3); fade(sun, 1 - total);
    var title = 1 - step(u, 0.05, 0.13);
    var low = 1 - step(u, 0.11, 0.18);      // the Sun rises after the title
    sun.style.translate = '0 ' + (drop * low).toFixed(1) + 'px';
    fade(head, title); fade(tx, Math.min(1 - hush, short ? 1 - low : 1)); fade(foto, Math.min(1 - total, short ? 1 - low : 1)); fade(ctl, 1 - hush);
    if (nav) fade(nav, 1 - total);
    if (hush < 1) {
      var w = Math.floor(t), s = [w / 3600 % 24, w / 60 % 60, w % 60].map(function (n) { return String(Math.floor(n)).padStart(2, '0'); }).join(':');
      if (s !== clock) { clock = s; digits(s); }
      var l = lines[0][1]; lines.forEach(function (x) { if (t >= x[0]) l = x[1]; });
      l = l.replace('{n}', Math.floor(ob * 100)); if (l !== text) say.textContent = text = l;
      var n = -1, z = zone(t);        // nearest photo on this side of totality
      photos.forEach(function (x, i) { if (zone(x[0]) === z && (n < 0 || Math.abs(x[0] - t) < Math.abs(photos[n][0] - t))) n = i; });
      if (n >= 0) shot(n); else fade(foto, 0);
    }
    sec.ecl = { u: u, t: clock }; // tests
  }
  function digits(s) {   // a cell per figure: the hour does not dance
    if (!cells.length) { hour.textContent = ''; cells = s.split('').map(function (c) { var i = D.createElement('i'); if (c === ':') i.className = 'dp'; i.textContent = c; hour.appendChild(i); return i; }); }
    else cells.forEach(function (c, i) { if (c.textContent !== s[i]) c.textContent = s[i]; });
  }
  function ask() { if (!asked) { asked = 1; requestAnimationFrame(tick); } }
  function tick(now) {
    asked = 0;
    if (dead) return;
    var dt = Math.min(50, now - before); before = now;
    if (playing) roll(dt);
    var y = scrollY, x = clamp((y - top) / travel, 0, 1), end = y - top - travel;
    // The header leaves with the scene and then goes back to the top of the sheet
    if (nav) {
      var gone = end > nav.offsetHeight + 60;
      R.classList.toggle('ecl-fin', gone);
      nav.style.transform = end > 0 && !gone ? 'translateY(' + -end + 'px)' : '';
    }
    if (x > 0.03 && end < innerHeight - 40) loadCorona();
    // A little inertia for the wheel; the change of mode takes 0.8 s at least
    var v = u < 0 ? x : mix(u, x, 1 - Math.exp(-dt / 85)); if (Math.abs(v - x) < 0.0004) v = x;
    var want = Math.max(1 - step(x, 0, U1), step(x, U2, 1)), o = end > 0 ? 1 : own + clamp(want - own, -dt / 800, dt / 800);      // the next section is in view
    if (end > 0) v = x;
    var move = v !== u || o !== own; u = v; own = o;
    if (move || last === '') draw();
    if (u !== x || own !== want || playing) ask();
  }

  /* ---- «Watch the eclipse»: 20 s, until the page is touched ---- */
  var SPAN = 20000, label = play.textContent, pos = 0;
  function roll(dt) {
    pos = Math.min(top + travel, pos + dt * travel / SPAN);
    scrollTo({ top: pos, behavior: 'instant' });
    if (pos >= top + travel) halt();
  }
  function halt() { if (playing) { playing = 0; play.textContent = label; } }
  play.addEventListener('click', function () {
    if (playing) return halt();
    pos = scrollY >= top + travel - 4 ? top : Math.max(top, scrollY); playing = 1; play.textContent = J.stop; before = performance.now(); loadCorona(); ask();
  });
  ['wheel', 'touchstart', 'pointerdown', 'keydown'].forEach(function (e) {
    addEventListener(e, function (ev) { if (playing && !(ev.target === play && (/^[pt]/.test(ev.type) || /^(Enter| )$/.test(ev.key)))) halt(); }, { passive: true });
  });

  function stop() {   // reduced motion, asked for with the page open: the plain plate
    dead = 1; halt(); clean(); R.classList.remove('ecl-on');
    if (nav) nav.style.transform = nav.style.opacity = nav.style.pointerEvents = '';
    head.style.opacity = head.style.visibility = head.style.pointerEvents = '';
    if (phases && fig) phases.before(fig);
  }
  function again() { if (dead) return; measure(); last = ''; ask(); }
  addEventListener('scroll', ask, { passive: true });
  addEventListener('resize', again);
  addEventListener('pageshow', function (e) { if (e.persisted) again(); });
  D.addEventListener('visibilitychange', function () { if (D.hidden) halt(); });
  D.addEventListener('cabra:tema', function () { last = ''; if (u >= 0 && !dead) draw(); });       // inside the change: not a frame in the wrong colours
  new MutationObserver(function () { if (u >= 0 && !dead) draw(); }).observe(B, { attributes: true, attributeFilter: ['class'] });
  still.addEventListener('change', function () { if (still.matches && !dead) stop(); });
  if (D.fonts && D.fonts.ready) D.fonts.ready.then(again);
  measure(); before = performance.now(); tick(before);
})();
