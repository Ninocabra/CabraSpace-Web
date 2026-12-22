#!/usr/bin/env node
// prueba_cielo.mjs - the four entries of a deep-sky plate, used as a visitor would (Node >= 22, no dependencies, headless Chrome).
//
//   python tools/atlas3/muestras_dso.py        (it needs the samples borrador-<slug>-<modo>.html)
//   python -m http.server 8814                 (in another terminal, from the root of the repo)
//   node tools/atlas3/prueba_cielo.mjs [--base http://localhost:8814/] [--slug m82]
//
// Exit code 0 = everything passes. Every check prints what it measured, not only its verdict.
import { spawn } from 'node:child_process';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const arg = (k, d) => { const i = process.argv.indexOf('--' + k); return i > 0 ? process.argv[i + 1] : d; };
const BASE = arg('base', 'http://localhost:8814/'), SLUG = arg('slug', 'm82');
const CHROME = process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const sleep = ms => new Promise(r => setTimeout(r, ms));
const page = m => `borrador-${SLUG}-${m}.html`;
let bad = 0;
const check = (name, ok, what) => { if (!ok) bad++; console.log(`${ok ? 'OK   ' : 'FALLO'} ${name}: ${what}`); };

// ---------- Chrome
const dir = mkdtempSync(join(tmpdir(), 'cielo-')), port = 9300 + Math.floor(Math.random() * 600);
const proc = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${dir}`, '--no-first-run', '--hide-scrollbars', 'about:blank'], { stdio: 'ignore' });
let ver;
for (let i = 0; i < 60 && !ver; i++) { try { ver = await (await fetch(`http://127.0.0.1:${port}/json/version`)).json(); } catch { await sleep(200); } }
const ws = new WebSocket(ver.webSocketDebuggerUrl);
await new Promise(r => { ws.onopen = r; });
let id = 0; const wait = new Map(), hs = [];
ws.onmessage = m => { const d = JSON.parse(m.data); if (!d.id) return hs.forEach(h => h(d)); const w = wait.get(d.id); wait.delete(d.id); d.error ? w[1](new Error(JSON.stringify(d.error))) : w[0](d.result); };
const send = (method, params = {}, sessionId) => new Promise((a, b) => { const n = ++id; wait.set(n, [a, b]); ws.send(JSON.stringify({ id: n, method, params, sessionId })); });

async function open(w, h, touch) {
  const { browserContextId } = await send('Target.createBrowserContext');
  const { targetId } = await send('Target.createTarget', { url: 'about:blank', browserContextId });
  const { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true });
  const s = (m, p) => send(m, p, sessionId), errs = [];
  hs.push(d => { if (d.sessionId === sessionId && d.method === 'Runtime.exceptionThrown') errs.push(d.params.exceptionDetails.exception?.description || d.params.exceptionDetails.text); });
  await s('Page.enable'); await s('Runtime.enable');
  await s('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile: !!touch });
  if (touch) await s('Emulation.setTouchEmulationEnabled', { enabled: true, maxTouchPoints: 5 });
  const p = {
    s, errs,
    async go(u, ms = 1600) { const l = new Promise(r => hs.push(d => d.sessionId === sessionId && d.method === 'Page.loadEventFired' && r())); await s('Page.navigate', { url: BASE + u }); await Promise.race([l, sleep(15000)]); await sleep(ms); },
    async ev(x) { const r = await s('Runtime.evaluate', { expression: x, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description); return r.result.value; },
    mouse: (type, x, y, b) => s('Input.dispatchMouseEvent', { type, x, y, button: b || 'none', clickCount: b ? 1 : 0 }),
    async click(x, y) { await p.mouse('mouseMoved', x, y); await p.mouse('mousePressed', x, y, 'left'); await p.mouse('mouseReleased', x, y, 'left'); },
    async swipe(x0, y0, x1, y1) {
      await s('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: x0, y: y0 }] });
      for (let i = 1; i <= 14; i++) { await s('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: x0 + (x1 - x0) * i / 14, y: y0 + (y1 - y0) * i / 14 }] }); await sleep(16); }
      await s('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] }); await sleep(500);
    },
    done: async what => { check(`${what}, sin excepciones`, !errs.length, errs.length ? errs.join(' | ').slice(0, 300) : '0'); await send('Target.closeTarget', { targetId }); },
  };
  return p;
}
// alpha of the engraving at a point of the picture (0 = the photo shows, 255 = covered)
const ALPHA = `(u,v)=>{const c=document.querySelector('.grab-caja canvas');return c?c.getContext('2d').getImageData(Math.floor(u*c.width),Math.floor(v*c.height),1,1).data[3]:-1}`;
const BOX = `(()=>{const f=document.querySelector('.grab-f'),b=f.querySelector('.grab-caja').getBoundingClientRect();return{x:b.left,y:b.top,w:b.width,h:b.height,velo:f.classList.contains('is-velo'),mem:localStorage['cabra:desvelado:${SLUG}']||''}})()`;

async function grabado() {
  const p = await open(1440, 1000);
  await p.go(page('grabado')); await p.ev('scrollTo(0,420)'); await sleep(300);
  let b = await p.ev(BOX);
  check('grabado: recibe tapado', b.velo && await p.ev(`(${ALPHA})(.3,.3)`) === 255, `velo ${b.velo}`);
  for (let i = 0; i <= 20; i++) await p.mouse('mouseMoved', b.x + b.w * (.2 + .02 * i), b.y + b.h * .3);
  await p.mouse('mouseMoved', 20, 20); await sleep(900);
  const at = async () => [await p.ev(`(${ALPHA})(.3,.3)`), await p.ev(`(${ALPHA})(.5,.3)`), await p.ev(`(${ALPHA})(.4,.75)`)];
  let a = await at();
  check('grabado: el rastro sigue tras salir el cursor', a[0] === 0 && a[1] === 0 && a[2] === 255, `alfa en el rastro ${a[0]}, ${a[1]}; fuera ${a[2]}`);
  await p.go(page('grabado')); a = await at();
  check('grabado: el rastro sigue tras recargar', a[0] === 0 && a[1] === 0 && a[2] === 255, `alfa en el rastro ${a[0]}, ${a[1]}; fuera ${a[2]}`);
  await p.ev('scrollTo(0,420)'); await sleep(300); b = await p.ev(BOX);
  let rows = 0;
  for (let v = .12; v < .95 && (await p.ev(BOX)).velo && (await p.ev(BOX)).mem !== '1'; v += .13, rows++) for (let i = 0; i <= 25; i++) await p.mouse('mouseMoved', b.x + b.w * (.05 + .036 * i), Math.min(990, b.y + b.h * v));
  await sleep(1400); b = await p.ev(BOX);
  check('grabado: se abre solo hacia el 40 %', !b.velo && b.mem === '1' && rows >= 2 && rows <= 5, `tras ${rows} pasadas de lado a lado (cada una, un 13-16 % de la lámina); memoria «${b.mem}»`);
  await p.go(page('grabado')); b = await p.ev(BOX);
  check('grabado: desvelada, desvelada se queda', !b.velo, `al volver, velo ${b.velo}`);
  await p.ev('scrollTo(0,420)'); await sleep(300); b = await p.ev(BOX);
  await p.click(b.x + b.w / 2, b.y + b.h / 2); await sleep(600);
  check('grabado: ya desvelada, pulsar abre la lupa', await p.ev(`!!document.querySelector('dialog.lupa[open]')`), 'dialog abierto');
  await p.ev(`document.querySelector('dialog.lupa').close();document.querySelector('.grab-cierra').click()`); await sleep(500);
  const again = await p.ev(BOX);
  await p.ev(`document.querySelector('.grab-f .lam-marco').focus()`);
  await p.s('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13, text: '\r' }); await p.s('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13 });
  await sleep(1300); b = await p.ev(BOX);
  check('grabado: se puede volver a ver, y Enter lo desvela sin abrir la lupa', again.velo && !b.velo && !await p.ev(`!!document.querySelector('dialog.lupa[open]')`), `velo ${again.velo} -> ${b.velo}`);
  await p.done('grabado');
  // home page: same memory
  const q = await open(1440, 1000);
  await q.go('index.html', 800); await q.ev(`document.querySelector('.franja').scrollIntoView()`); await sleep(1200); b = await q.ev(BOX);
  const slug = await q.ev(`document.querySelector('.grab-f').dataset.slug`);
  await q.click(b.x + b.w / 2, b.y + b.h / 2); await sleep(1400);
  const here = await q.ev('location.pathname'), after = await q.ev(`({v:document.querySelector('.grab-f').classList.contains('is-velo'),m:localStorage['cabra:desvelado:${slug}']})`);
  await q.go(`borrador-${slug}-grabado.html`); const lam = await q.ev(`document.querySelector('.grab-f').classList.contains('is-velo')`);
  check('portada: un clic desvela, y la lámina ya lo sabe', b.velo && !after.v && after.m === '1' && !lam && here.endsWith('index.html'), `portada ${b.velo} -> ${after.v}; lámina ${slug} con velo: ${lam}`);
  await q.done('portada');
  // a finger
  const t = await open(390, 844, true);
  await t.go(page('grabado')); await t.ev(`document.querySelector('.grab-f').scrollIntoView({block:'center'})`); await sleep(400);
  b = await t.ev(BOX); const y0 = await t.ev('scrollY');
  await t.swipe(b.x + b.w / 2, b.y + b.h * .85, b.x + b.w / 2, b.y + b.h * .85 - 260);
  const y1 = await t.ev('scrollY');
  check('grabado: el dedo en vertical desplaza la página', y1 - y0 > 150, `${Math.round(y1 - y0)} px con un gesto de 260`);
  await t.ev(`document.querySelector('.grab-f').scrollIntoView({block:'center'})`); await sleep(400); b = await t.ev(BOX); const y2 = await t.ev('scrollY');
  await t.swipe(b.x + b.w * .1, b.y + b.h * .5, b.x + b.w * .9, b.y + b.h * .52);
  check('grabado: el dedo en horizontal descubre', await t.ev(`(${ALPHA})(.6,.51)`) === 0 && Math.abs(await t.ev('scrollY') - y2) < 2, `alfa ${await t.ev(`(${ALPHA})(.6,.51)`)}, desplazamiento ${await t.ev('scrollY') - y2} px`);
  await t.done('grabado con el dedo');
}

const SLIDE = v => `(()=>{const z=document.querySelector('.vuelo-z input');z.value=${v};z.dispatchEvent(new Event('input'))})()`;
async function vuelo() {
  // The solution is linear (contract of cielo.json) and the optics are not: towards the edges a few px are the lens, so they are printed, not judged.
  // End to end: a star measured IN THE PHOTO and carried by the transform the <img> has, against the dot the canvas draws for it
  for (const [w, h] of [[3414, 1271], [1440, 900], [390, 844]]) {
    const p = await open(w, h, w < 700);
    await p.go(page('vuelo'), 2500); await p.ev(SLIDE(1000)); await sleep(500);
    const r = await p.ev(`(async()=>{
      const f=document.querySelector('.vuelo'),im=f.querySelector('img'),cv=f.querySelector('canvas'),C=await(await fetch(f.dataset.cielo)).json();
      const m=new DOMMatrix(getComputedStyle(f.querySelector('.vuelo-foto')).transform),k=cv.width/cv.clientWidth;
      const o=document.createElement('canvas');o.width=C.w;o.height=C.h;const g=o.getContext('2d');g.drawImage(im,0,0,C.w,C.h);
      const R=Math.PI/180,[r0,d0]=C.centro.map(v=>v*R),[[a,b],[c,d]]=C.cd,D=a*d-b*c;
      const blob=(ctx,x,y,s,W,H,lum)=>{x=Math.round(x)-s;y=Math.round(y)-s;if(x<0||y<0||x+2*s>=W||y+2*s>=H)return null;const q=ctx.getImageData(x,y,2*s+1,2*s+1).data;let n=0,X=0,Y=0;
        const v=[];for(let i=0;i<q.length;i+=4)v.push(lum(q,i));const mn=[...v].sort((p,q)=>p-q)[v.length>>1],mx=Math.max(...v);if(mx-mn<60)return null;
        v.forEach((e,i)=>{e=Math.max(0,e-mn-(mx-mn)*.4);n+=e;X+=e*(i%(2*s+1));Y+=e*Math.floor(i/(2*s+1))});return[x+X/n,y+Y/n]};
      const pos=([ra,de])=>{const dr=ra*R-r0,q=Math.sin(d0)*Math.sin(de*R)+Math.cos(d0)*Math.cos(de*R)*Math.cos(dr);if(q<.9)return null;
        const xi=Math.cos(de*R)*Math.sin(dr)/q/R,et=(Math.cos(d0)*Math.sin(de*R)-Math.sin(d0)*Math.cos(de*R)*Math.cos(dr))/q/R;return[(d*xi-b*et)/D+C.w/2,(a*et-c*xi)/D+C.h/2]};
      const all=C.estrellas.map(pos),lone=p=>all.filter(q=>q&&Math.hypot(q[0]-p[0],q[1]-p[1])*Math.hypot(m.a,m.b)*k<18).length<2,out=[],mid=[];      // alone: a neighbour inside the window would be measured with it
      for(const i of all.keys().toArray().sort((p,q)=>C.estrellas[p][2]-C.estrellas[q][2])){
        const p=all[i];if(!p)continue;const[x,y]=p;if(x<20||y<20||x>C.w-20||y>C.h-20||!lone(p))continue;
        const s=blob(g,x,y,9,C.w,C.h,(q,i)=>q[i]+q[i+1]+q[i+2]);if(!s)continue;
        const t=m.transformPoint(new DOMPoint(s[0]+.5,s[1]+.5)),e=blob(cv.getContext('2d'),t.x*k,t.y*k,8,cv.width,cv.height,(q,i)=>q[i+3]*3);if(!e)continue;
        const er=Math.hypot((e[0]+.5)/k-t.x,(e[1]+.5)/k-t.y);out.push(er);if(Math.abs(x/C.w-.5)<.35&&Math.abs(y/C.h-.5)<.35)mid.push(er);if(out.length>=40)break}
      const s=Math.hypot(m.a,m.b);return{n:out.length,med:[...out].sort((a,b)=>a-b)[out.length>>1],max:Math.max(...out),nm:mid.length,mm:Math.max(...mid),s,cv:[cv.clientWidth,cv.clientHeight]}})()`);
    check(`vuelo ${w}: la foto cae sobre las estrellas de Gaia`, r.nm >= 3 && r.med < 2 && r.mm < 4, `${r.n} estrellas, error mediano ${r.med?.toFixed(2)} px; máximo ${r.mm?.toFixed(2)} px en el 70 % central (${r.nm}) y ${r.max?.toFixed(2)} px con los bordes; ${r.s.toFixed(2)} px de pantalla por px de foto`);
    if (w === 1440) {
      const y = await p.ev('scrollY');
      await p.ev(SLIDE(0)); await p.ev(`document.querySelector('.vuelo-va').click()`); await sleep(1500);
      const mid = await p.ev(`+document.querySelector('.vuelo-z input').value`); await sleep(9000);
      const end = await p.ev(`+document.querySelector('.vuelo-z input').value`);
      check('vuelo: el botón vuela hasta el final y no mueve la página', mid > 5 && mid < 500 && end === 1000 && await p.ev('scrollY') === y, `${mid} al cabo de 1,5 s, ${end} al acabar`);
      await p.ev(`document.querySelector('.vuelo-esc').scrollIntoView({block:'center'})`); await sleep(300);
      const c = await p.ev(`(()=>{const b=document.querySelector('.vuelo-esc').getBoundingClientRect();return[b.left+b.width/2,b.top+b.height/2]})()`);
      await p.click(...c); await sleep(600);
      check('vuelo: al final la foto se abre en la lupa', await p.ev(`!!document.querySelector('dialog.lupa[open]')`), 'dialog abierto');
    }
    await p.done(`vuelo ${w}`);
  }
  // Made-up objects where RA and Dec misbehave: beside the south pole on the 0 h line, on a pole, across 0 h
  for (const [ra, de, con] of [[0, -85, 'Oct'], [359.9, 89.5, 'UMi'], [0.2, 1, 'Psc'], [180, -89.99, 'XXX']]) {
    const p = await open(1200, 900);
    await p.s('Page.addScriptToEvaluateOnNewDocument', { source: `const F=fetch;window.fetch=async u=>{const r=await F(u);if(!/cielo\\.json/.test(u))return r;const c=await r.json();c.centro=[${ra},${de}];c.estrellas=c.estrellas.map((s,i)=>[(${ra}+i*7)%360,Math.max(-90,Math.min(90,${de}+(i%9-4)/9)),s[2]]);return new Response(JSON.stringify(c))};
      document.addEventListener('DOMContentLoaded',()=>{const d=document.querySelector('.vuelo').dataset;d.ra=${ra};d.dec=${de};d.const='${con}';d.obj='Prueba'})` });
    await p.go(page('vuelo'), 2200);
    const r = await p.ev(`(()=>{const f=document.querySelector('.vuelo'),z=f.querySelector('input'),a=f.querySelector('.vuelo-foto'),e=f.querySelector('.vuelo-esc'),W=e.clientWidth,H=e.clientHeight,w=+a.style.width.slice(0,-2),h=+a.style.height.slice(0,-2);z.value=0;z.dispatchEvent(new Event('input'));z.value=400;z.dispatchEvent(new Event('input'));let ok=f.classList.contains('is-vuelo')&&/^matrix\\(/.test(a.style.transform)&&/Prueba/.test(f.querySelector('.vuelo-et').textContent),jump=0,out=0,last=null;
      for(let t=0;t<=1000;t+=5){z.value=t;z.dispatchEvent(new Event('input'));const m=new DOMMatrix(a.style.transform);if(![m.a,m.b,m.c,m.d,m.e,m.f].every(Number.isFinite)||!m.a&&!m.b)ok=false;
        const c=m.transformPoint(new DOMPoint(w/2,h/2)),an=Math.atan2(m.b,m.a);out=Math.max(out,Math.abs(c.x-W/2)/W*2,Math.abs(c.y-H/2)/H*2);
        if(last!==null){let d=Math.abs(an-last);d=Math.min(d,2*Math.PI-d);jump=Math.max(jump,d*180/Math.PI)}last=an}
      return{ok,jump,out,txt:f.querySelector('.vuelo-et').textContent}})()`);
    check(`vuelo: objeto ficticio en AR ${ra}°, Dec ${de}° (${con})`, r.ok && r.jump < 6 && r.out < 1, `giro máximo entre dos pasos ${r.jump.toFixed(2)}°, el objeto no pasa del ${(r.out * 100).toFixed(0)} % del centro al borde`);
    await p.done(`vuelo ficticio ${con}`);
  }
}

async function relato() {
  for (const [w, h] of [[390, 844], [390, 640], [360, 740], [1440, 900], [3414, 1271]]) {
    const p = await open(w, h, w < 700);
    await p.go(page('relato'));
    // every 25 px, from the moment the photo sticks until the last step leaves: how much TEXT of the active step can be read
    const r = await p.ev(`(async()=>{const rel=document.querySelector('.rel'),pane=rel.querySelector('.lam-marco'),li=[...rel.querySelectorAll('li')],wide=innerWidth>=1000,seen=new Set();let n=0,ok=0,min=1e9,wrong=[];
      const top=pane.getBoundingClientRect().top+scrollY,end=li.at(-1).querySelector('p').getBoundingClientRect().bottom+scrollY-innerHeight*(wide?.5:.75);
      for(let y=Math.max(0,top);y<end;y+=25){scrollTo({top:y,behavior:'instant'});await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
        const on=rel.querySelector('li.on'),cut=wide?0:Math.max(0,pane.getBoundingClientRect().bottom);let px=0;
        for(const e of on.querySelectorAll('h2,p')){const g=document.createRange();g.selectNodeContents(e);for(const q of g.getClientRects()){const v=Math.min(q.bottom,innerHeight)-Math.max(q.top,cut);if(v>=q.height-1&&q.width>30)px+=q.height}}
        n++;seen.add(li.indexOf(on));if(px>=20)ok++;else wrong.push(Math.round(y));min=Math.min(min,px)}
      return{n,ok,min,wrong:wrong.slice(0,8),seen:seen.size,li:li.length}})()`);
    check(`relato ${w} × ${h}: el paso activo se lee siempre`, r.ok === r.n && r.n > 10 && r.seen === r.li, `${r.ok} de ${r.n} posiciones, mínimo ${Math.round(r.min)} px de texto entero a la vista, ${r.seen} de ${r.li} pasos llegan a activarse${r.wrong.length ? ' · mal en ' + r.wrong : ''}`);
    if (w >= 1000) {
      const off = await p.ev(`(async()=>{const li=[...document.querySelectorAll('.rel-pasos > li')],bad=[];for(const[i,e]of li.entries()){const a=e.querySelector('h2').getBoundingClientRect().top,b=e.querySelector('p').getBoundingClientRect().bottom;scrollBy({top:(a+b)/2-innerHeight/2,behavior:'instant'});await new Promise(r=>setTimeout(r,120));if(!e.classList.contains('on'))bad.push(i+1)}return bad})()`);
      check(`relato ${w}: el paso centrado es el activo`, !off.length, off.length ? 'no lo son: ' + off : 'todos');
    }
    if (w === 1440) {
      const c = await p.ev(`(()=>{const a=document.querySelector('.rel-pasos .cita a');a.scrollIntoView({block:'center'});const b=a.getBoundingClientRect();return[b.left+b.width/2,b.top+b.height/2]})()`); await sleep(300);
      await p.click(...c); await sleep(400);
      check('relato: las llamadas abren su nota', await p.ev(`!!document.querySelector('.cita-nota:popover-open .ref-tx')`), 'nota abierta');
      check('relato: el relato está una sola vez', await p.ev(`document.querySelectorAll('.relato').length`) === 1, 'un solo bloque');
    }
    await p.done(`relato ${w}`);
  }
}

async function hoja() {
  const share = `(()=>{const i=document.querySelector('figure[data-vt] img').getBoundingClientRect();return 100*Math.max(0,Math.min(i.right,innerWidth)-Math.max(0,i.left))*Math.max(0,Math.min(i.bottom,innerHeight)-Math.max(0,i.top))/innerWidth/innerHeight})()`;
  const p = await open(3414, 1271), v = {};
  await p.go(`cielo-${SLUG}.html`); const norm = !await p.ev(`document.querySelector('main').classList.contains('cielo')`); v.hoy = await p.ev(share);
  await p.go(page('hoja')); v.hoja = await p.ev(share);
  const els = await p.ev(`['.relato p','.refs li','.ficha dd'].map(s=>document.querySelectorAll('.cielo-lam '+s).length)`);
  const low = await p.ev(`Math.round(Math.max(...[...document.querySelectorAll('.cielo-lam .relato p,.cielo-lam .refs li,.cielo-lam .refs-inf,.cielo-lam .ficha dd')].map(e=>e.getBoundingClientRect().bottom)))`);
  console.log(`      ${norm ? 'lámina sin modo' : 'la lámina publicada ya lleva modo: este «hoy» no es el de antes'}`);
  check('hoja 3414 × 1271: la foto crece', v.hoja > 45, `${v.hoy.toFixed(1)} % -> ${v.hoja.toFixed(1)} % de la primera pantalla`);
  check('hoja 3414 × 1271: relato, notas y ficha caben en ella', low <= 1271 && els.every(n => n > 0), `${els.join(' + ')} bloques; lo más bajo acaba en ${low} px`);
  await p.done('hoja');
}
async function anchos() {
  for (const w of [360, 390, 768, 1024, 1440, 1900, 1920, 2560, 2600, 3414]) {
    const p = await open(w, w > 3000 ? 1271 : 900, w < 700), over = [];
    for (const f of [...['grabado', 'vuelo', 'relato', 'hoja'].map(page), 'index.html']) { await p.go(f, 500); const d = await p.ev('document.documentElement.scrollWidth-innerWidth'); if (d > 0) over.push(`${f} +${d}`); }
    check(`ancho ${w}: sin desborde`, !over.length, over.join(', ') || '5 páginas');
    await p.done(`ancho ${w}`);
  }
}

try { for (const f of { grabado: [grabado], vuelo: [vuelo], relato: [relato], hoja: [hoja], anchos: [anchos] }[arg('solo')] || [grabado, vuelo, relato, hoja, anchos]) await f(); } catch (e) { bad++; console.log('FALLO la prueba no ha podido seguir:', e.message); }
try { await send('Browser.close'); } catch { /* already gone */ }
await sleep(800); proc.kill();
try { rmSync(dir, { recursive: true, force: true }); } catch { /* Windows still holds it */ }
console.log(bad ? `\n${bad} fallos` : '\nTodo pasa');
process.exit(bad ? 1 : 0);
