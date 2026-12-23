#!/usr/bin/env node
// prueba_fichas.mjs - the tool cards of the home page and of Web tools, in a real Chrome.
//   BASE=http://localhost:8818/ node tools/atlas3/prueba_fichas.mjs        exit code 1 if anything fails
// 1 the card navigates and its control does not (mouse, touch, keyboard) · 2 no orphans with 5-8 cards, 320-3414 px
// 3 PixelMath: the canvas against its formulas · 4 Astro Forecast: good, late and missing data · 5 without JavaScript
import { abrir, sleep } from './chrome_cdp.mjs';
let mal = 0;
const ok = (c, t) => { if (!c) mal++; console.log((c ? '  ok    ' : '  FALLO ') + t); };
const b = await abrir();
const PAG = ['index.html', 'herramientas-en.html'];
const espia = `navigation.addEventListener('navigate', e => { window.__nav = e.destination.url; e.preventDefault(); })`;

async function lista(p) {
  const n = await p.ev(`document.querySelectorAll('.fi').length`);
  for (let i = 0; i < n; i++) { await p.ev(`document.querySelectorAll('.fi')[${i}].scrollIntoView({block:'center',behavior:'instant'})`); await sleep(200); }
  for (let t = 0; t < 60 && !(await p.ev(`[...document.querySelectorAll('.fi')].every(f=>f.dataset.lista)`)); t++) await sleep(250);
  return n;
}
const punto = (p, i, sel, fx, fy) => p.ev(`(()=>{const f=document.querySelectorAll('.fi')[${i}];f.scrollIntoView({block:'center',behavior:'instant'});const r=f.querySelector(${JSON.stringify(sel)}).getBoundingClientRect();return [r.x+r.width*${fx},r.y+r.height*${fy}]})()`);
const nav = async p => { await sleep(120); const u = await p.ev(`(()=>{const u=window.__nav||'';window.__nav='';return u})()`); return u; };
const raton = async (p, a, z = a) => {
  const m = (type, [x, y], k = 0) => p.S('Input.dispatchMouseEvent', { type, x, y, button: type === 'mouseMoved' && !k ? 'none' : 'left', buttons: k, clickCount: type === 'mouseMoved' ? 0 : 1 });
  await m('mouseMoved', a); await m('mousePressed', a, 1); if (z !== a) { await m('mouseMoved', [(a[0] + z[0]) / 2, z[1]], 1); await m('mouseMoved', z, 1); } await m('mouseReleased', z);
};
const dedo = async (p, [x, y]) => { await p.S('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y }] }); await p.S('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] }); };
const tecla = async (p, key, code, vk) => { for (const type of ['keyDown', 'keyUp']) await p.S('Input.dispatchKeyEvent', { type, key, code, windowsVirtualKeyCode: vk, ...(key === 'Enter' && type === 'keyDown' ? { text: '\r' } : {}) }); };
const estado = (p, i) => p.ev(`(()=>{const f=document.querySelectorAll('.fi')[${i}],r=f.querySelector('.fi-r');return r?r.value:f.querySelector('[aria-pressed=true]').textContent})()`);

for (const u of PAG) for (const movil of [false, true]) {
  console.log(`\n1 · ${u} · ${movil ? 'táctil 390' : 'ratón y teclado 1440'}`);
  const p = await b.pagina(movil ? { w: 390, h: 844, movil: true } : { w: 1440, h: 900 });
  await p.ir(u, 1500); const n = await lista(p); await p.ev(espia);
  ok(n === 6, `${n} fichas`);
  const toca = movil ? dedo : raton;
  for (let i = 0; i < n; i++) {
    const [clase, href, uno] = await p.ev(`(()=>{const f=document.querySelectorAll('.fi')[${i}],a=f.querySelectorAll('a');return [f.dataset.fi,a[0].href,a.length===1&&!a[0].querySelector('button,input,a')&&!!a[0].textContent.trim()]})()`);
    const r = [];
    for (const [s, x, y] of [['.fi-v', .5, .3], ['.fi-v', .1, .8], ['.fi-d', .3, .5], ['.fi-t', .9, .5], ['.fi-top', .5, .5]]) { await toca(p, await punto(p, i, s, x, y)); r.push(await nav(p) === href); }
    const antes = await estado(p, i), q = [], pasa = [];      // where it starts depends on the hour and the night: any tap that moves it will do
    for (const [s, x, y] of [['.fi-mando', .8, .5], ['.fi-mando', .004, .5], ['.fi-mando', .3, .04], ['.fi-mando', .12, .9]]) { await toca(p, await punto(p, i, s, x, y)); q.push(await nav(p) === ''); pasa.push(await estado(p, i)); }
    ok(uno && r.every(Boolean), `${clase}: un solo enlace y la ficha navega (${r.filter(Boolean).length}/5)`);
    ok(q.every(Boolean) && (clase === 'paleta' || pasa.some(v => v !== antes)), `${clase}: el mando no navega (${q.filter(Boolean).length}/4) y se mueve (${antes} -> ${pasa.join(', ')})`);
    if (movil) { const h = await p.ev(`Math.min(...[...document.querySelectorAll('.fi')[${i}].querySelectorAll('.fi-r,.fi-b')].map(e=>e.getBoundingClientRect().height))`); ok(h >= 44, `${clase}: mando de ${h} px`); continue; }
    const a = await punto(p, i, '.fi-v', .3, .5); await raton(p, a, [a[0] + 90, a[1] + 4]); ok(await nav(p) === '', `${clase}: arrastrar sobre la imagen no navega`);
    await p.ev(`document.querySelectorAll('.fi')[${i}].querySelector('.fi-a').focus()`);
    await tecla(p, 'Enter', 'Enter', 13); const e1 = await nav(p) === href;
    await tecla(p, 'Tab', 'Tab', 9); const en = await p.ev(`!!document.activeElement.closest('.fi-mando')&&document.activeElement.closest('.fi')===document.querySelectorAll('.fi')[${i}]`);
    const v = await estado(p, i);
    if (clase === 'paleta') { for (const _ of 'xx') await tecla(p, 'Tab', 'Tab', 9); await tecla(p, 'Enter', 'Enter', 13); } else await tecla(p, 'ArrowRight', 'ArrowRight', 39);
    const nombre = await p.ev(`document.activeElement.getAttribute('aria-label')||document.activeElement.textContent`);
    ok(e1 && en && await nav(p) === '' && v !== await estado(p, i) && nombre, `${clase}: teclado: Intro abre, Tab llega al mando y las teclas lo mueven («${nombre}»)`);
  }
  if (!movil) {
    const d = await p.ev(`(()=>{const f=document.querySelector('.fi--paleta'),g=i=>{const c=document.createElement('canvas');c.width=c.height=480;const x=c.getContext('2d');x.drawImage(i,0,0);return x.getImageData(0,0,480,480).data};
      const [S,H,O]=[...f.querySelectorAll('.fi-can img')].map(g),out={};const cv=f.querySelector('canvas');
      const F={SHO:(s,h,o)=>[s,h,o],HOO:(s,h,o)=>[h,o,o],OHO:(s,h,o)=>[o,.75*h+.25*o,o],Foraxx:(s,h,o)=>[h,((o*h)**(1-o*h))*h+(1-(o*h)**(1-o*h))*o,o]};
      for(const b of f.querySelectorAll('.fi-b')){b.click();const D=cv.getContext('2d').getImageData(0,0,480,480).data;let m=0;for(let j=0;j<D.length;j+=4*97){const c=F[b.textContent](S[j]/255,H[j]/255,O[j]/255);for(let k=0;k<3;k++)m=Math.max(m,Math.abs(D[j+k]-255*c[k]))}out[b.textContent]=m}return out})()`);
    console.log('3 · PixelMath'); ok(Object.keys(d).length === 4 && Object.values(d).every(x => x < 2), 'lienzo frente a fórmula, diferencia máxima (de 255): ' + JSON.stringify(d));
  }
  ok(!p.errores.length, 'consola sin errores ' + p.errores.join(' | '));
  await p.cerrar();
}

for (const u of PAG) {
  console.log(`\n2 · huérfanas · ${u}`);
  const p = await b.pagina(); await p.ir(u, 1500);
  for (const w of [1440, 1920, 3414]) {      // the sliders of a row share one line: a note of two lines pushes its slider up
    await p.S('Emulation.setDeviceMetricsOverride', { width: w, height: 900, deviceScaleFactor: 1, mobile: false }); await sleep(120);
    const filas = await p.ev(`(()=>{const F={};for(const f of document.querySelectorAll('.fichas-r > .fi')){const m=f.querySelector('.fi-r');if(!m)continue;const k=Math.round(f.getBoundingClientRect().top+scrollY);(F[k]=F[k]||[]).push(Math.round(m.getBoundingClientRect().bottom+scrollY))}return Object.values(F)})()`);
    ok(filas.some(f => f.length > 1) && filas.every(f => Math.max(...f) - Math.min(...f) < 2), `${w}: los mandos de cada fila, a la misma altura (${filas.map(f => f.join(' ')).join(' · ')})`);
  }
  for (const n of [5, 6, 7, 8]) {
    await p.ev(`(()=>{const g=document.querySelector('.fichas-r'),f=[...g.children];while(g.children.length>${n})g.lastElementChild.remove();while(g.children.length<${n})g.append(f[g.children.length%f.length].cloneNode(true))})()`);
    const malos = []; let cols = '';
    for (const w of [320, 360, 390, 480, 600, 680, 700, 768, 860, 900, 1000, 1024, 1080, 1100, 1200, 1280, 1366, 1399, 1400, 1440, 1536, 1920, 2560, 3414]) {
      await p.S('Emulation.setDeviceMetricsOverride', { width: w, height: 900, deviceScaleFactor: 1, mobile: false }); await sleep(60);
      const r = await p.ev(`(()=>{const g=document.querySelector('.fichas-r').getBoundingClientRect(),F={};for(const f of document.querySelectorAll('.fichas-r > .fi')){const q=f.getBoundingClientRect(),k=Math.round(q.top);(F[k]=F[k]||[]).push([q.left-g.left,q.right-g.left])}
        const v=Object.values(F);return {f:v.map(x=>x.length).join('+'),ok:v.every(x=>{x.sort((a,b)=>a[0]-b[0]);return Math.abs(x[0][0])<1.5&&Math.abs(x[x.length-1][1]-g.width)<1.5&&x.every((q,i)=>!i||q[0]-x[i-1][1]<22)}),d:document.documentElement.scrollWidth-innerWidth}})()`);
      if (!r.ok || r.d > 0) malos.push(`${w}: ${r.f}${r.d > 0 ? ' desborda ' + r.d : ''}`);
      if (w === 768 || w === 1440) cols += ` ${w}: ${r.f}`;
    }
    ok(!malos.length, `${n} fichas, 24 anchos sin huecos ·${cols} ${malos.join(' · ')}`);
  }
  await p.cerrar();
}

console.log('\n4 · Astro Forecast');
const iso = m => new Date(Date.now() - m * 6e4).toISOString();
const ahora = m => ({ sensores: { leido_utc: iso(m), medido_utc: iso(m), techos_abiertos: 7, techos_total: 18 } });
const noche = (m, de = 0) => ({ generado_utc: iso(m), noches: [0, 1].map(i => ({ probabilidad_de_abrir: .4 + i * .3, modelo_nubes: i ? 'weathernext3' : 'ecmwf', horas: Array.from({ length: 17 }, (_, h) => ({ t_utc: iso(60 - h * 60 - i * 1440 - de * 60), p_utilizable: h / 20 })) })) });
for (const [caso, A, N, espera] of [
  ['al día', ahora(5), noche(60), t => /7 \/ 18/.test(t) && /40 %/.test(t) && /70 %/.test(t) && !/sin dato/.test(t)],
  ['la primera noche empieza dentro de 20 h', ahora(5), noche(60, 21), t => /40 %/.test(t) && /La siguiente/.test(t) && !/Esta noche|Mañana/.test(t)],
  ['lectura de hace 3 h', ahora(180), noche(60), t => !/7 \/ 18/.test(t) && /sin dato/.test(t) && /última lectura/.test(t) && /40 %/.test(t)],
  ['previsión de hace 2 días', ahora(5), noche(2880), t => /7 \/ 18/.test(t) && !/40 %|70 %/.test(t) && /no llega/.test(t)],
  ['sin red', null, null, t => !/\d+ ?(%|\/)/.test(t) && (t.match(/sin dato/g) || []).length === 3 && /no llega/.test(t)],
  ['fichero roto', { sensores: {} }, { noches: [] }, t => !/\d+ ?(%|\/)/.test(t) && /sin dato/.test(t)]]) {
  const p = await b.pagina();
  await p.S('Page.addScriptToEvaluateOnNewDocument', { source: `const _f=window.fetch;window.fetch=(u,o)=>{if(!String(u).includes('AstroWeather-Data'))return _f(u,o);const d=String(u).includes('ahora')?${JSON.stringify(A)}:${JSON.stringify(N)};return d?Promise.resolve(new Response(JSON.stringify(d))):Promise.reject(new TypeError('sin red'))}` });
  await p.ir('index.html', 1200); await lista(p);
  const t = await p.ev(`document.querySelector('.fi--noche').innerText.replace(/\\s+/g,' ')`);
  ok(espera(t) && !p.errores.length, `${caso}: ${t.slice(0, 150)}`);
  await p.cerrar();
}

console.log('\n5 · sin JavaScript');
{ // the page cannot be asked with scripts off: DOM and layout through DevTools
  const p = await b.pagina({ sinJs: true }); await p.ir('index.html', 1500);
  const { root } = await p.S('DOM.getDocument', { depth: 0 });
  const q = async s => (await p.S('DOM.querySelectorAll', { nodeId: root.nodeId, selector: s })).nodeIds;
  let caja = 0; for (const n of await q('.fi-mando')) { try { await p.S('DOM.getBoxModel', { nodeId: n }); caja++; } catch { /* display: none */ } }
  ok((await q('.fi a[href]')).length === 6 && caja === 0, `seis enlaces y ningún mando a la vista (${caja})`);
  const foto = (await q('.fi--planes image'))[0], at = foto ? (await p.S('DOM.getAttributes', { nodeId: foto })).attributes : [];
  ok(at.includes('href'), 'el Sol de CabraPlanes tiene su foto');
  const ancho = async s => (await p.S('DOM.getBoxModel', { nodeId: (await q(s))[0] })).model.width;
  const [pm, cans] = [await ancho('.fi--paleta .fi-pm'), await ancho('.fi--paleta .fi-cans')];
  ok(cans > pm - 3, `los tres canales llenan la muestra de PixelMath (${cans} de ${pm})`);
  await p.cerrar();
}

console.log('\n6 · un canal de PixelMath no llega');
{
  const p = await b.pagina(); await p.S('Network.enable'); await p.S('Network.setBlockedURLs', { urls: ['*10-6*-sii.webp*'] });
  await p.ir('index.html', 1200); await lista(p);
  const r = await p.ev(`(()=>{const f=document.querySelector('.fi--paleta'),w=s=>f.querySelector(s).getBoundingClientRect().width;return {vivos:f.querySelectorAll('.fi-b:not([disabled])').length,lienzo:w('canvas'),cans:w('.fi-cans'),pm:w('.fi-pm')}})()`);
  ok(r.vivos === 0 && r.lienzo === 0 && r.cans > r.pm - 3, `sin botones muertos ni lienzo vacío ${JSON.stringify(r)}`);
  await p.cerrar();
}
await b.cerrar();
console.log(mal ? `\n${mal} FALLOS` : '\nTODO BIEN');
process.exit(mal ? 1 : 0);
