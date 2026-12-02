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

  function go(t) {
    intoView();
    var seek = function () {
      try { video.currentTime = t; } catch (e) { /* sin metadatos aún: se reintenta abajo */ }
      play();
    };
    if (video.readyState >= 1) { seek(); return; }
    video.addEventListener('loadedmetadata', seek, { once: true });
    video.preload = 'auto';
    video.load();                                       // preload="none": hay que pedir el fichero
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
    b.setAttribute('aria-label', panel.getAttribute('data-ver').replace('{t}', hora));
    var ico = document.createElement('span');           // «▸»: a 375 px no cabe (siete por fila); lo oculta atlas2.css
    ico.className = 'fase-ico';
    ico.setAttribute('aria-hidden', 'true');
    ico.textContent = '▸ ';
    b.appendChild(ico);
    b.appendChild(document.createTextNode(clock(s)));
    b.addEventListener('click', function () { go(s); });
    li.appendChild(b);
  });
  panel.classList.add('fases--saltos');
})();
