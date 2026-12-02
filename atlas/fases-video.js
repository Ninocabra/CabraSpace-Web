/* fases-video.js · R2·1 (G5): de cada fase del eclipse a su segundo del vídeo.
   Cada <li data-video-s="29.5"> de .fases-l recibe, SOLO con JS, un <button class="fase-ir"> («▸ 0:29») que lleva el
   <video> de la página a ese segundo, lo trae a la vista si no lo está y lo reproduce. La miniatura sigue abriendo la
   lupa (atlas/lupa.js): este botón no duplica ese camino. El vídeo tiene preload="none": si aún no hay metadatos se
   espera a loadedmetadata antes de fijar currentTime. Texto accesible: data-ver del panel («… {t}» = la hora UTC). */
(function () {
  'use strict';
  var panel = document.querySelector('.fases[data-ver]');
  var video = document.querySelector('video');
  if (!panel || !video) return;
  var items = panel.querySelectorAll('.fases-l li[data-video-s]');
  if (!items.length) return;
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)');

  function clock(s) {                                   // 29.5 -> «0:29» (el segundo en que empieza, sin redondear hacia arriba)
    var n = Math.floor(s);
    return Math.floor(n / 60) + ':' + ('0' + (n % 60)).slice(-2);
  }

  function intoView() {
    var r = video.getBoundingClientRect(), h = window.innerHeight || document.documentElement.clientHeight;
    if (r.top >= 0 && r.bottom <= h) return;
    video.scrollIntoView({ block: 'center', behavior: reduce && reduce.matches ? 'auto' : 'smooth' });
  }

  function play() {
    var p = video.play();
    if (p && p.catch) p.catch(function () { /* el navegador pidió otro gesto: el vídeo queda en su sitio con sus controles */ });
  }

  // One pending target and one listener, whatever the number of clicks before the metadata arrive (R2 of round-2
  // review). play() runs inside the click so the user gesture is not lost (Safari/iOS, R3): with preload="none" it
  // also starts the download, so load() is never called (it would abort a download in progress).
  var pending = null;
  video.addEventListener('loadedmetadata', function () {
    if (pending === null) return;
    var t = pending; pending = null;
    try { video.currentTime = t; } catch (e) {}
  });

  function go(t) {
    intoView();
    video.focus({ preventScroll: true });               // Space now pauses the video instead of re-pressing the button (R6)
    if (video.readyState >= 1) {
      try { video.currentTime = t; } catch (e) {}
    } else {
      pending = t;
    }
    play();
  }

  Array.prototype.forEach.call(items, function (li) {
    var s = parseFloat(li.getAttribute('data-video-s'));
    if (!isFinite(s)) return;
    var a = li.querySelector('a'), img = li.querySelector('img');
    var hora = (img && /(\d{1,2}:\d{2})/.exec(img.getAttribute('alt') || '') || [])[1] ||
               (/(\d{1,2}:\d{2})/.exec(a ? a.textContent : '') || [])[1] || '';
    var b = document.createElement('button');
    b.type = 'button';
    b.className = 'fase-ir';
    // No aria-label: the name is the button's own text, «0:29» + a hidden «Ver en el vídeo desde las 18:31», so the visible text is always
    // part of it (axe label-content-name-mismatch, WCAG 2.5.3; with an aria-label the phone's lone «▸» did not match).
    var ico = document.createElement('span');           // «▸»: at 375 px it is the whole label (atlas2.css hides the number)
    ico.className = 'fase-ico';
    ico.setAttribute('aria-hidden', 'true');
    ico.textContent = '▸';
    b.appendChild(ico);
    b.appendChild(document.createTextNode(' '));       // outside the inline-block icon, or the space collapses (F3, round-3 review)
    var num = document.createElement('span');           // on a phone only the «▸» shows (a second number under the hour read as noise, V3)
    num.className = 'fase-num';
    num.textContent = clock(s);
    b.appendChild(num);
    var sr = document.createElement('span');
    sr.className = 'sr';
    sr.textContent = ' · ' + panel.getAttribute('data-ver').replace('{t}', hora);
    b.appendChild(sr);
    b.addEventListener('click', function () { go(s); });
    li.appendChild(b);
  });
  panel.classList.add('fases--saltos');
})();
