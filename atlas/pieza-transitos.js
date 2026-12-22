/* Gabinete de tránsitos (Atlas III). El HTML ya trae cada planeta a mitad de tránsito y su curva entera
   (tools/atlas3/transitos.py); esto solo mueve el tiempo, el mismo para todos. Sin datos propios: la órbita sale de
   data-g (a/R*, periodo en días, b) y el brillo del modelo se lee de la línea ya dibujada. Los colores son del CSS: al
   cambiar de modo (papel, carbón, noche) no hay nada que repintar. Solo se toca lo que se ve. */
(function () {
  var gab = document.querySelector('.gab');
  if (!gab || !('IntersectionObserver' in window)) return;
  var es = document.documentElement.lang === 'es', W = 600, R = 100, VUELTA = 13;      // VUELTA: seconds of a whole run
  var btn = gab.querySelector('.gab-play'), rango = gab.querySelector('.gab-mandos input'), out = gab.querySelector('output');
  var T = +gab.getAttribute('data-rango'), t = 0, reposo = true, raf = 0, antes = 0, tocar = btn.textContent, vistas = [];

  function leer(el) {                                     // one cell, read the first time it comes near the window
    var g = el.getAttribute('data-g').split(' ').map(Number), q = function (s) { return el.querySelector(s); };
    var linea = q('.gab-mod').getAttribute('d').slice(1).split('L').map(function (p) { return p.split(' ').map(Number); });
    return { a: g[0], w: 2 * Math.PI / 24 / g[1], b: g[2], h: +el.getAttribute('data-h'), linea: linea,
      planeta: q('.gab-p'), velo: q('.gab-velo'), cursor: q('.gab-cur'), hora: q('.gab-hora') };
  }
  function brillo(l, x) {                                 // height of the model line at x (binary search + straight line)
    var i = 0, j = l.length - 1;
    while (j - i > 1) { var m = (i + j) >> 1; if (l[m][0] <= x) i = m; else j = m; }
    return l[i][1] + (l[j][1] - l[i][1]) * (x - l[i][0]) / ((l[j][0] - l[i][0]) || 1);
  }
  function pintar(c) {
    var f = c.w * t, x = (t + c.h) / (2 * c.h) * W, dentro = x >= 0 && x <= W, k = Math.max(0, Math.min(W, x));
    // past a quarter of an orbit the planet would come back behind the star: it is simply out of the picture
    var px = Math.abs(f) < Math.PI / 2 ? c.a * Math.sin(f) * R : 1e4;
    c.planeta.setAttribute('transform', 'translate(' + Math.max(-1e4, Math.min(1e4, px)).toFixed(1) + ' ' + (-c.b * Math.cos(f) * R).toFixed(1) + ')');
    c.velo.setAttribute('x', reposo ? W : k.toFixed(1)); c.velo.setAttribute('width', reposo ? 0 : (W - k).toFixed(1));
    c.cursor.setAttribute('transform', dentro ? 'translate(' + x.toFixed(1) + ' ' + brillo(c.linea, x).toFixed(1) + ')' : 'translate(-99 0)');
    c.hora.setAttribute('transform', 'translate(' + (dentro ? x.toFixed(1) : -99) + ' 0)');
  }
  function texto() {
    var m = Math.round(Math.abs(t) * 60), h = Math.floor(m / 60), s = m % 60;
    return m === 0 ? (es ? 'centro' : 'centre') : (t < 0 ? '−' : '+') + (h ? h + ' h ' : '') + (h && s < 10 ? '0' : '') + s + ' min';
  }
  function todo() {
    rango.value = t; var s = texto(); out.textContent = s;
    rango.setAttribute('aria-valuetext', s === out.textContent && t ? s + (es ? ' desde el centro' : ' from the centre') : s);
    vistas.forEach(function (el) { pintar(el._gab); });
  }
  function parar() {
    if (raf) cancelAnimationFrame(raf);
    raf = 0; btn.textContent = tocar; btn.classList.remove('is-on');
  }
  function paso(ahora) {
    var dt = antes ? Math.min(0.1, (ahora - antes) / 1000) : 0;      // a hidden tab does not make it jump
    antes = ahora; t += dt * 2 * T / VUELTA;
    if (t >= T) { t = 0; reposo = true; parar(); todo(); return; }    // it ends where it began: every curve whole
    todo(); raf = requestAnimationFrame(paso);
  }
  btn.addEventListener('click', function () {
    if (raf) { parar(); return; }
    if (reposo || t >= T - 0.02) t = -T;
    reposo = false; antes = 0; btn.textContent = btn.getAttribute('data-pausa'); btn.classList.add('is-on');
    raf = requestAnimationFrame(paso);
  });
  rango.addEventListener('input', function () { parar(); reposo = false; t = +rango.value; todo(); });
  // out of the window a cell is not touched; with none in sight (scrolled away, filtered, folded) the clock stops
  var io = new IntersectionObserver(function (entradas) {
    entradas.forEach(function (e) {
      var el = e.target, i = vistas.indexOf(el);
      if (e.isIntersecting && i < 0) { el._gab = el._gab || leer(el); vistas.push(el); pintar(el._gab); }
      else if (!e.isIntersecting && i >= 0) vistas.splice(i, 1);
    });
    if (raf && !vistas.length) parar();
  });
  gab.querySelectorAll('.gab-c[data-g]').forEach(function (el) { io.observe(el); });
  document.addEventListener('visibilitychange', function () { if (document.hidden && raf) parar(); });
  addEventListener('pagehide', parar);                    // back from another page (bfcache): stopped, not running by itself
  rango.value = 0;                                        // the browser may restore the slider of the last visit
  gab.classList.add('gab--viva');
})();
