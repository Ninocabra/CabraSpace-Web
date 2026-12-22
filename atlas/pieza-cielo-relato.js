/* CabraSpace · Atlas III — the story beside the photo (styles: pieza-cielo-relato.css; markup: tools/atlas3/cielo_pagina.py).
   Which step is on: the one whose TEXT shows the most in the part of the window the photo leaves free (all of it beside the photo;
   under it on a phone), and of two that are whole, the nearest to the line being read. So the step that is on can always be read.
   data-foco="x,y,zoom": centre and zoom in fractions of the crop; the framing never shows the edge of the photo nor
   enlarges it past MAXPX screen pixels per pixel of the file (a zoom beyond the data is only blur). */
(function () {
  'use strict';
  var rel = document.querySelector('.rel');
  if (!rel) return;
  var pane = rel.querySelector('.lam-marco'), mv = rel.querySelector('.rel-mv'), img = mv.querySelector('img'), MAXPX = 1.9;
  var li = [].slice.call(rel.querySelectorAll('.rel-pasos > li')), g = mv.querySelectorAll('g');
  var foco = li.map(function (e) { return e.dataset.foco.split(',').map(Number); });
  var text = li.map(function (e) { return [e.querySelector('h2'), e.querySelector('p')]; });
  var on = -1, raf = 0, iw = +img.getAttribute('width'), ih = +img.getAttribute('height');

  function frame() {
    var W = pane.clientWidth, H = pane.clientHeight, s = Math.max(W / iw, H / ih), f = foco[Math.max(0, on)];
    var w = iw * s, h = ih * s, z = Math.max(1, Math.min(f[2], MAXPX * iw / w));
    var x = Math.min(0, Math.max(W - w * z, W / 2 - f[0] * w * z)), y = Math.min(0, Math.max(H - h * z, H / 2 - f[1] * h * z));
    mv.style.width = w + 'px'; mv.style.height = h + 'px';  mv.style.setProperty('--z', z);          // the marks keep their thickness
    mv.style.transform = 'translate(' + x.toFixed(1) + 'px,' + y.toFixed(1) + 'px) scale(' + z.toFixed(4) + ')';
  }
  function pick() {
    raf = 0;
    var p = pane.getBoundingClientRect(), wide = matchMedia('(min-width: 1000px)').matches, top = wide ? 0 : Math.max(0, p.bottom), bot = innerHeight, best = 0, val = -Infinity;
    // the line being read: the middle beside the photo; on a phone, where several short steps fit under it, it goes down as the story
    // goes by, so that the first and the last get their turn too
    var A = text[0][0].getBoundingClientRect().top, Z = text[text.length - 1][1].getBoundingClientRect().bottom, done = (top - A) / Math.max(1, Z - A - (bot - top));
    var mid = top + (bot - top) * (wide ? 0.5 : 0.15 + 0.7 * Math.min(1, Math.max(0, done)));
    text.forEach(function (t, i) {
      var a = t[0].getBoundingClientRect().top, b = t[1].getBoundingClientRect().bottom, seen = Math.min(b, bot) - Math.max(a, top);
      // share of itself it shows, or of the window it fills; the distance to the line only decides between equals
      var v = seen > 0 ? Math.min(1, Math.max(seen / (b - a), seen / (bot - top))) * 10 - Math.abs((a + b) / 2 - mid) / innerHeight : seen / innerHeight - 10;
      if (v > val) { val = v; best = i; }
    });
    if (best === on) return;
    on = best;
    li.forEach(function (e, i) { e.classList.toggle('on', i === on); });
    [].forEach.call(g, function (e, i) { e.classList.toggle('on', i === on); });
    frame();
  }
  function ask() { if (!raf) raf = requestAnimationFrame(pick); }
  rel.classList.add('is-rel');
  pick();
  addEventListener('scroll', ask, { passive: true });
  new ResizeObserver(function () { frame(); ask(); }).observe(pane);
})();
