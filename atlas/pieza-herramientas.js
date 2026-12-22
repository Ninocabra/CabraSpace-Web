/* Atlas III · fichas de herramientas: cada ficha es la herramienta en pequeño.
   Marcado: tools/atlas3/herramientas.py · estilo: atlas/pieza-herramientas.css. Cada muestra se prepara al acercarse. */
(() => {
  'use strict';
  const EN = document.documentElement.lang === 'en';
  const T = (es, en) => (EN ? en : es);
  const num = (x, d) => { const s = x.toFixed(d); return EN ? s : s.replace('.', ','); };
  const espera = () => new Promise(r => setTimeout(r, 0));

  /* Pixels of an <img>, once it has arrived. */
  async function pixeles(img) {
    img.loading = 'eager';
    if (!img.complete) await new Promise((ok, mal) => { img.addEventListener('load', ok, { once: true }); img.addEventListener('error', mal, { once: true }); });
    const c = document.createElement('canvas'); c.width = img.naturalWidth; c.height = img.naturalHeight;
    const x = c.getContext('2d', { willReadFrequently: true }); x.drawImage(img, 0, 0);
    return x.getImageData(0, 0, c.width, c.height);
  }
  let ghs;
  const cargarGHS = () => ghs || (ghs = window.AutoGHS ? Promise.resolve() : new Promise((ok, mal) => {
    const s = document.createElement('script'); s.src = 'autoghs.js'; s.onload = ok; s.onerror = mal; document.head.append(s);
  }));

  const MUESTRA = {
    planes(f, r, decir) {
      const av = f.querySelector('.fi-avion'), vel = +f.dataset.vel, d = +f.dataset.dentro;
      return () => {
        const t = +r.value;
        av.setAttribute('transform', `translate(${(t * vel).toFixed(1)} 0)`);
        decir(t < -d ? T(`Faltan ${num(-d - t, 2)} s para que toque el disco.`, `${num(-d - t, 2)} s until it touches the disc.`)
          : t > d ? T(`Ya ha pasado: salió hace ${num(t - d, 2)} s.`, `Gone: it left ${num(t - d, 2)} s ago.`)
          : T(`Lo tienes delante. Cruzar el disco le lleva ${num(2 * d, 1)} s.`, `It is in front of you. Crossing the disc takes ${num(2 * d, 1)} s.`));
      };
    },

    web(f, r) {
      const [a, d] = f.querySelectorAll('.fi-lado');
      return () => { a.hidden = r.value < 22; d.hidden = r.value > 74; f.style.setProperty('--p', r.value + '%'); r.setAttribute('aria-valuetext', r.value + ' %'); };
    },

    bortle(f, r, decir) {
      const t = JSON.parse(f.dataset.decir);
      return () => { f.dataset.b = r.value; decir(t[r.value]); };
    },

    /* The linear master comes as asinh(k (x - x0)) / asinh(k (1 - x0)); undone here, and AutoGHS runs one pass at a time. */
    async ghs(f, r, decir) {
      const cv = f.querySelector('canvas');
      const [px] = await Promise.all([pixeles(f.querySelector('img')), cargarGHS()]);
      const n = px.width * px.height, k = +f.dataset.k, x0 = +f.dataset.x0, a1 = Math.asinh(k * (1 - x0));
      const lut = Float32Array.from({ length: 256 }, (_, i) => x0 + Math.sinh(i / 255 * a1) / k);
      let ch = [0, 1, 2].map(c => { const a = new Float32Array(n); for (let i = 0; i < n; i++) a[i] = lut[px.data[i * 4 + c]]; return a; });
      const G = window.AutoGHS, base = G.defaultConfig(), suelo = base.backgroundFloor;
      const paso = { ...base, maxIterations: 1, backgroundFloor: 0, targetMedian: 2, maxStatsSamples: 20000 };
      const lum = new Float32Array(n), fotos = [], max = +r.max;
      let para = base.maxIterations, busca = true;
      const revela = () => {
        const im = new ImageData(px.width, px.height), s = fotos.length ? suelo : 0;
        for (let i = 0; i < n; i++) { for (let c = 0; c < 3; c++) im.data[i * 4 + c] = 255 * (s + ch[c][i] * (1 - s)); im.data[i * 4 + 3] = 255; }
        fotos.push(im);
      };
      revela();
      for (let p = 1; p <= max; p++) {
        ch = G.process(ch, n, 3, true, paso).channels;
        revela();
        for (let i = 0; i < n; i++) lum[i] = base.lumWeights[0] * ch[0][i] + base.lumWeights[1] * ch[1][i] + base.lumWeights[2] * ch[2][i];
        if (busca && p <= para && G.medianMAD(lum, n, 20000).median >= base.targetMedian) { para = p; busca = false; }
        await espera();
      }
      ch = null;
      const x = cv.getContext('2d');
      if (!r.dataset.tocado) r.value = para;
      f.dataset.para = para;
      cv.hidden = false;
      return () => {
        const v = +r.value;
        x.putImageData(fotos[v], 0, 0);
        decir(!v ? T('Sin estirar: el dato lineal, tal como sale del apilado.', 'Not stretched: linear data, as it leaves the stack.')
          : v < para ? T(`Pasada ${v} de ${para}.`, `Pass ${v} of ${para}.`)
          : v === para ? T(`Pasada ${v}: aquí se para AutoGHS.`, `Pass ${v}: this is where AutoGHS stops.`)
          : T(`Pasada ${v}: de más. El fondo se lava.`, `Pass ${v}: too far. The background washes out.`));
      };
    },

    async paleta(f, r, decir) {
      const cv = f.querySelector('.fi-pm canvas'), x = cv.getContext('2d');
      const [S, H, O] = (await Promise.all([...f.querySelectorAll('.fi-can img')].map(pixeles))).map(p => p.data);
      const out = new ImageData(cv.width, cv.height), D = out.data, n = cv.width * cv.height;
      /* The formulas of the PixelMath-teca; tools/atlas3/herramientas.py checks them against pixelmath.html. */
      const P = {
        sho_hub: (s, h, o) => [s, h, o], hoo_std: (s, h, o) => [h, o, o], oho_palette: (s, h, o) => [o, .75 * h + .25 * o, o],
        foraxx_dyn: (s, h, o) => { const oh = o * h, w = Math.pow(oh, 1 - oh); return [h, w * h + (1 - w) * o, o]; },
      };
      const bs = [...f.querySelectorAll('.fi-b')], linea = f.querySelector('.fi-mono');
      const pinta = b => {
        const g = P[b.dataset.p];
        for (let i = 0, j = 0; i < n; i++, j += 4) { const c = g(S[j] / 255, H[j] / 255, O[j] / 255); D[j] = 255 * c[0]; D[j + 1] = 255 * c[1]; D[j + 2] = 255 * c[2]; D[j + 3] = 255; }
        x.putImageData(out, 0, 0);
        bs.forEach(q => q.setAttribute('aria-pressed', q === b));
        if (linea.textContent !== b.dataset.f) linea.textContent = b.dataset.f;
      };
      bs.forEach(b => b.addEventListener('click', () => pinta(b)));
      return () => pinta(bs.find(b => b.getAttribute('aria-pressed') === 'true'));
    },

    /* AstroCamp, live. Nothing is shown as current when it is not: the roofs expire after 75 minutes (as in astroweather.js) and
       the forecast when its nights are over or it is more than 12 hours old. */
    async noche(f, r, decir) {
      const URL_ = 'https://raw.githubusercontent.com/Ninocabra/CabraSpace-AstroWeather-Data/main/', sin = f.dataset.sin;
      const pide = async q => { const a = await fetch(URL_ + q + '.json', { cache: 'no-cache', signal: AbortSignal.timeout(15000) }); if (!a.ok) throw 0; return a.json(); };
      const pon = (k, v, n) => { const b = f.querySelector(`[data-k="${k}"]`); b.textContent = v ?? sin; b.classList.toggle('sin', v == null); if (n) f.querySelector(`[data-n="${k}"]`).textContent = n; };
      const reloj = (t, o) => new Intl.DateTimeFormat(EN ? 'en-GB' : 'es-ES', { timeZone: 'Europe/Madrid', hour: '2-digit', minute: '2-digit', ...o }).format(new Date(t));
      const min = t => (Date.now() - Date.parse(t)) / 6e4;
      const dia = { day: 'numeric', month: 'short' };
      pide('ahora').then(a => {
        const s = a.sensores || {}, t = s.leido_utc || a.leido_utc || s.medido_utc;
        if (!(min(t) <= 75)) pon('ahora', null, t ? T('última lectura: ', 'last reading: ') + reloj(t, dia) : '');
        else if (!(s.techos_total > 0) || s.techos_abiertos == null) pon('ahora', null);
        else pon('ahora', `${s.techos_abiertos} / ${s.techos_total}`, T('techos abiertos, ', 'roofs open, ') + reloj(s.medido_utc || t));
      }).catch(() => pon('ahora', null));
      let N;
      try {
        if (navigator.connection && navigator.connection.saveData) throw 0;
        const d = await pide('noche');
        if (!(min(d.generado_utc) <= 720)) throw 0;
        N = (d.noches || []).filter(q => q.horas && q.horas.length && min(q.horas[q.horas.length - 1].t_utc) < 60).slice(0, 2);
        if (!N.length) throw 0;
        const nota = f.querySelector('.fi-nota');
        nota.textContent = T('Previsión de las ', 'Forecast issued at ') + reloj(d.generado_utc) + T(', hora de Nerpio.', ', Nerpio time.');
      } catch { pon('n0', null); pon('n1', null); decir(T('Ahora mismo no llega la previsión. Dentro está el detalle.', 'The forecast is not coming through right now. The details are inside.')); return; }
      const tarde = q => -min(q.horas[0].t_utc) / 60 > 16;                                          /* it starts too late to be called tonight */
      const wn = q => /weathernext/i.test(q.modelo_nubes || '');
      [0, 1].forEach(i => {
        const q = N[i], v = q && q.probabilidad_de_abrir;
        pon('n' + i, v == null ? null : Math.round(v * 100) + ' %', q && wn(q) ? T('de cielo despejado', 'chance of clear sky') : '');
        if (q && !i && tarde(q)) f.querySelector('[data-k="n0"]').previousElementSibling.textContent = reloj(q.horas[0].t_utc, { hour: undefined, minute: undefined, ...dia });
      });
      const H = N.flatMap((q, i) => q.horas.map(h => ({ ...h, i, wn: wn(q) }))), an = 500 / H.length, svg = f.querySelector('.fi-horas');
      svg.innerHTML = H.map((h, j) => { const a = Math.max(1.5, 92 * (h.p_utilizable || 0)); return `<rect class="base" x="${(j * an + 1).toFixed(1)}" y="16" width="${(an - 2).toFixed(1)}" height="94"/><rect class="v" x="${(j * an + 1).toFixed(1)}" y="${(110 - a).toFixed(1)}" width="${(an - 2).toFixed(1)}" height="${a.toFixed(1)}"/>`; }).join('');
      const vs = svg.querySelectorAll('rect');
      r.max = H.length - 1; r.disabled = false;
      const ya = H.findIndex(h => min(h.t_utc) < 60); r.value = Math.max(0, ya);
      return () => {
        const h = H[r.value];
        vs.forEach((b, j) => b.classList.toggle('on', j >> 1 === +r.value));
        const p = h.p_utilizable == null ? sin : Math.round(h.p_utilizable * 100) + ' %';
        const d = new Intl.DateTimeFormat(EN ? 'en-GB' : 'es-ES', { timeZone: 'Europe/Madrid', weekday: 'long' }).format(new Date(h.t_utc));
        decir(`${d[0].toUpperCase() + d.slice(1)}, ${reloj(h.t_utc)}: ${p} ${h.wn ? T('de cielo despejado', 'chance of clear sky') : T('de probabilidad de abrir', 'chance of the roofs being open')}.`);
      };
    },
  };

  async function prepara(f) {
    const m = MUESTRA[f.dataset.fi], r = f.querySelector('.fi-r'), linea = f.querySelector('.fi-dice');
    if (!m) return;
    const decir = t => { if (linea.textContent !== t) linea.textContent = t; if (r) r.setAttribute('aria-valuetext', t); };
    if (r) r.addEventListener('input', () => { r.dataset.tocado = 1; }, { once: true });
    try {
      const pinta = await m(f, r, decir);
      if (pinta) { if (r) r.addEventListener('input', pinta); pinta(); }
      f.dataset.lista = 1;
    } catch {          /* the pictures and the link stay; a control that would do nothing does not */
      f.querySelectorAll('.fi-r, .fi-b').forEach(c => { c.disabled = true; });
      f.classList.add('fi--rota'); f.dataset.lista = 0;
    }
  }

  const fichas = [...document.querySelectorAll('.fi')];
  /* A drag that starts and ends on the card (someone trying to move the picture) is not a click. */
  for (const f of fichas) {
    let x = 0, y = 0;
    f.addEventListener('pointerdown', e => { x = e.clientX; y = e.clientY; });
    f.querySelector('.fi-a').addEventListener('click', e => { if (e.detail && Math.hypot(e.clientX - x, e.clientY - y) > 10) e.preventDefault(); });
  }
  const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { io.unobserve(e.target); prepara(e.target); } }), { rootMargin: '300px 0px' });
  fichas.forEach(f => io.observe(f));
})();
