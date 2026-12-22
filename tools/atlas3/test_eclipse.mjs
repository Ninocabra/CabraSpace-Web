#!/usr/bin/env node
// Tests of the eclipse scene (atlas/pieza-eclipse.js) in headless Chrome through DevTools. Node >= 22, no dependencies.
//   python -m http.server 8815 --directory <repo>          (another terminal, after build_atlas / sync_nav / seo_inject)
//   node tools/atlas3/test_eclipse.mjs [--base http://localhost:8815/] [--page eclipse-2026.html] [--shots dir] [--size 1440x900,390x844,3414x1271]
// Exit code 0 = everything passed, 1 = something failed, 2 = the test itself broke.
import { spawn } from 'node:child_process';
import { mkdtempSync, mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const arg = (k, d) => { const i = process.argv.indexOf('--' + k); return i > 0 ? process.argv[i + 1] : d; };
const BASE = arg('base', 'http://localhost:8815/'), PAGE = arg('page', 'eclipse-2026.html'), SHOTS = arg('shots', null);
const SIZES = arg('size', '1440x900,390x844,3414x1271').split(',').map(s => s.split('x').map(Number));
const CHROME = process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const sleep = ms => new Promise(r => setTimeout(r, ms));
const STEPS = 25;                       // positions of the scroll that are sampled

const port = 20000 + Math.floor(Math.random() * 20000), prof = mkdtempSync(join(tmpdir(), 'ecl-'));
const proc = spawn(CHROME, ['--headless=new', '--disable-gpu', '--hide-scrollbars', '--no-first-run', '--mute-audio', `--remote-debugging-port=${port}`, `--user-data-dir=${prof}`, 'about:blank'], { stdio: 'ignore' });
let ws, id = 0; const pend = new Map(), errors = [];
const send = (method, params = {}, sessionId) => new Promise((res, rej) => { if (ws.readyState !== 1) return rej(new Error('Chrome is gone')); pend.set(++id, { res, rej }); ws.send(JSON.stringify({ id, method, params, sessionId })); });
async function connect() {
  for (let i = 0; i < 80; i++) {
    await sleep(150);
    try {
      const v = await (await fetch(`http://127.0.0.1:${port}/json/version`)).json();
      ws = new WebSocket(v.webSocketDebuggerUrl);
      await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
      ws.onclose = () => { for (const p of pend.values()) p.rej(new Error('Chrome closed the connection')); };
      ws.onmessage = m => {
        const d = JSON.parse(m.data);
        if (d.id) { const p = pend.get(d.id); pend.delete(d.id); d.error ? p.rej(new Error(d.error.message)) : p.res(d.result); }
        else if (d.method === 'Runtime.exceptionThrown') errors.push(d.params.exceptionDetails.exception?.description || d.params.exceptionDetails.text);
      };
      return;
    } catch { /* not yet */ }
  }
  throw new Error('Chrome did not start');
}

let failed = 0, passed = 0;
const check = (ok, what) => { ok ? passed++ : failed++; console.log(`${ok ? '  ok  ' : ' FAIL '} ${what}`); };

async function open(w, h, mode, extra = {}) {
  const { browserContextId } = await send('Target.createBrowserContext');
  const { targetId } = await send('Target.createTarget', { url: 'about:blank', browserContextId });
  const { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true });
  const S = (m, p) => send(m, p, sessionId);
  await S('Page.enable'); await S('Runtime.enable');
  await S('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile: w < 700 });
  const media = [{ name: 'prefers-reduced-motion', value: extra.reduce ? 'reduce' : 'no-preference' }];
  await S('Emulation.setEmulatedMedia', { features: media });
  if (extra.nojs) await S('Emulation.setScriptExecutionDisabled', { value: true });
  // the three modes, with or without atlas/tema.js on the page
  await S('Page.addScriptToEvaluateOnNewDocument', { source: `try{localStorage.setItem('night-vision','${mode === 'noche' ? 'enabled' : 'disabled'}');localStorage.setItem('cabra-tema','${mode}')}catch(e){}` });
  await S('Page.navigate', { url: BASE + PAGE });
  await sleep(1500);
  const ev = async js => { const r = await S('Runtime.evaluate', { expression: js, returnByValue: true, awaitPromise: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || js); return r.result.value; };
  if (!extra.nojs) await ev(`document.body.classList.toggle('papel', ${mode === 'papel'})`);
  const shot = async (file, quality, clip) => {   // clip in window coordinates; DevTools wants them in the document's
    if (clip) clip = { ...clip, y: clip.y + await ev('scrollY') };
    const r = await S('Page.captureScreenshot', { ...(clip ? { clip } : {}), format: file && !file.endsWith('.png') ? 'jpeg' : 'png', ...(quality ? { quality } : {}) }); if (file) writeFileSync(file, Buffer.from(r.data, 'base64')); return r.data; };
  const close = async () => { await send('Target.closeTarget', { targetId }); await send('Target.disposeBrowserContext', { browserContextId }); };
  const geo = extra.nojs || extra.reduce ? null : await ev(`(()=>{const s=document.querySelector('.ecl'),p=document.querySelector('.ecl-fija');return{top:s.getBoundingClientRect().top+scrollY,travel:s.offsetHeight-p.offsetHeight}})()`);
  // Goes to a position and waits until the scene has settled there (four equal readings)
  const go = async y => { await ev(`scrollTo({top:${y},behavior:'instant'})`); let a = null, same = 0; for (let i = 0; i < 80 && same < 3; i++) { await sleep(60); const b = await ev(STATE_KEY); same = b === a ? same + 1 : 0; a = b; } };
  return { S, ev, shot, close, geo, go };
}
const STATE_KEY = `(()=>{const s=document.querySelector('.ecl');return [s.ecl.u.toFixed(4),document.body.getAttribute('style'),getComputedStyle(s).getPropertyValue('--c'),document.querySelector('.ecl-sol i').style.transform,document.querySelector('.ecl-corona').style.opacity].join('|')})()`;
const STATE = `(()=>{
  const n=s=>s.match(/[\\d.]+/g).map(Number), L=c=>{const f=c.map(v=>{v/=255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4});return .2126*f[0]+.7152*f[1]+.0722*f[2]};
  const s=document.querySelector('.ecl'), bg=n(getComputedStyle(document.body).backgroundColor).slice(0,3), tx=n(getComputedStyle(s).color).slice(0,3);
  const sol=document.querySelector('.ecl-sol'), r=sol.offsetWidth/2, m=new DOMMatrix(document.querySelector('.ecl-sol i').style.transform), a=L(bg), b=L(tx);
  return {t:s.ecl.t,u:s.ecl.u,bg,lum:a,contrast:(Math.max(a,b)+.05)/(Math.min(a,b)+.05),moon:[m.e/r,m.f/r],corona:+getComputedStyle(document.querySelector('.ecl-corona')).opacity,
    cab:+getComputedStyle(document.getElementById('navbar')).opacity,style:[...document.querySelectorAll('body,.ecl,#navbar,.hoja,.hoja-in,.orla,.orla-m,.esq')].map(e=>e.getAttribute('style')||'').join(';'),over:document.documentElement.scrollWidth-innerWidth}})()`;
const mono = (v, sign, eps = 1e-6) => v.every((x, i) => !i || sign * (x - v[i - 1]) >= -eps);

// Brightest pixel of a capture, as WCAG luminance, and the greatest green or blue: decoded in a page of its own
let lab;
async function pixels(png) {
  if (!lab) { const { targetId } = await send('Target.createTarget', { url: 'about:blank' }); lab = (await send('Target.attachToTarget', { targetId, flatten: true })).sessionId; }
  const js = `(async()=>{const b=await(await fetch('data:image/png;base64,${png}')).blob(),i=await createImageBitmap(b),c=new OffscreenCanvas(i.width,i.height),x=c.getContext('2d');x.drawImage(i,0,0);
    const d=x.getImageData(0,0,i.width,i.height).data,f=v=>{v/=255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4};let m=0,gb=0,r=0;
    for(let k=0;k<d.length;k+=4){const l=.2126*f(d[k])+.7152*f(d[k+1])+.0722*f(d[k+2]);if(l>m)m=l;if(d[k]>r)r=d[k];gb=Math.max(gb,d[k+1],d[k+2])}return{max:m,gb,r}})()`;
  return (await send('Runtime.evaluate', { expression: js, returnByValue: true, awaitPromise: true }, lab)).result.value;
}

async function sweep(w, h, mode) {
  console.log(`\n${PAGE} · ${w}x${h} · ${mode}`);
  const P = await open(w, h, mode), rows = [];
  // at night, every frame of the whole visit is watched, not only the settled ones
  if (mode === 'noche') await P.ev(`(()=>{window.__max=0;(function k(){for(const e of [document.body,document.getElementById('navbar'),document.querySelector('.ecl-sol i')]){const n=getComputedStyle(e).backgroundColor.match(/[\\d.]+/g).map(Number);if(n.length<4||n[3]>0)window.__max=Math.max(window.__max,...n.slice(0,3))}requestAnimationFrame(k)})()})()`);
  const clean = await P.ev(`getComputedStyle(document.body).backgroundColor`);
  let maxLum = 0, maxGB = 0, glow = null;
  for (let i = 0; i <= STEPS; i++) {
    await P.go(P.geo.top + P.geo.travel * i / STEPS);
    const s = await P.ev(STATE); rows.push(s);
    if (mode === 'noche') { for (let x = 0; x < w; x += 1200) { const p = await pixels(await P.shot(null, 0, { x, y: 0, width: Math.min(1200, w - x), height: h, scale: 1 })); maxLum = Math.max(maxLum, p.max); maxGB = Math.max(maxGB, p.gb); } }
    if (s.corona === 1 && !glow) glow = await pixels(await P.shot(null, 0, { x: w / 2 - 200, y: h / 2 - 300, width: 400, height: 600, scale: 1 }));
    if (SHOTS) await P.shot(join(SHOTS, `${w}-${mode}-${String(i).padStart(2, '0')}.jpg`), 82);
  }
  if (SHOTS) writeFileSync(join(SHOTS, `${w}-${mode}.json`), JSON.stringify(rows));
  const c2 = rows.findIndex(s => s.corona > 0), c3 = rows.length - 1 - [...rows].reverse().findIndex(s => s.corona > 0);
  const a = 2, z = Math.floor(STEPS * 0.93);        // after the page has woken up, before it goes back to its own mode
  check(c2 > 0 && c3 > c2 && c3 < rows.length - 1, `the corona appears between samples ${c2} and ${c3} (${rows[c2]?.t} .. ${rows[c3]?.t} UTC)`);
  check(mono(rows.map(s => s.moon[0]), -1), 'the Moon only moves to the left');
  check(rows[0].moon[0] > 0 && rows[0].moon[1] > 0 && rows.at(-1).moon[0] < 0 && rows.at(-1).moon[1] < 0, 'it comes in from the lower right and leaves by the upper left');
  check(mono(rows.slice(a, c2 + 1).map(s => s.lum), -1) && mono(rows.slice(c3, z + 1).map(s => s.lum), 1), `the background only darkens until totality and only brightens after it (${rows[a].lum.toFixed(3)} -> ${Math.min(...rows.map(s => s.lum)).toFixed(4)} -> ${rows[z].lum.toFixed(3)})`);
  const top = rows.map(s => s.corona), peak = top.indexOf(Math.max(...top));
  check(Math.max(...top) === 1 && mono(top.slice(0, peak + 1), 1) && mono(top.slice(peak), -1), 'opacity of the corona: up to 1 and down again');
  check(glow && glow.r > (mode === 'noche' ? 60 : 120), `the photograph of the corona is really on screen in totality (brightest red ${glow?.r})`);
  check(rows[peak].cab === 0, 'in totality the header is gone');
  check(rows.every(s => s.contrast >= (mode === 'noche' ? 4.4 : 3.8)), `text against background, worst sample ${Math.min(...rows.map(s => s.contrast)).toFixed(2)}:1`);
  if (mode === 'noche') {
    const text = await P.ev(`(()=>{const n=getComputedStyle(document.body).color.match(/\\d+/g).map(v=>{v/=255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4});return .2126*n[0]+.7152*n[1]+.0722*n[2]})()`);
    check(maxLum <= text + 0.003, `night: brightest pixel of the ${rows.length} captures, luminance ${maxLum.toFixed(3)}: no more than the night's own text (${text.toFixed(3)}; paper is 0.81)`);
    check(maxGB < 90, `night: greatest green or blue in any pixel ${maxGB} (the text of the night tokens has 69)`);
  } else check(rows[a].lum > 0.6, `the day is paper (luminance ${rows[a].lum.toFixed(2)})`);
  check(rows.every(s => s.over <= 0), 'no horizontal overflow');
  // into totality step by step, as a wheel or the player does: the orla and the border of the sheet must be gone too
  await P.go(P.geo.top + P.geo.travel * 0.48);
  await P.ev(`new Promise(res=>{let n=0;(function k(){scrollTo({top:${P.geo.top}+${P.geo.travel}*(.48+.14*n/90),behavior:'instant'});++n<=90?requestAnimationFrame(k):res(1)})()})`); await sleep(500);
  const left = await P.ev(`(()=>{const a=c=>{const n=c.match(/[\\d.]+/g).map(Number);return n.length>3?n[3]:1};return [...document.querySelectorAll('.orla,.orla-m,.esq svg')].map(e=>+getComputedStyle(e).opacity).concat([...document.querySelectorAll('.hoja,.hoja-in')].map(e=>a(getComputedStyle(e).borderTopColor)))})()`);
  check(left.length > 4 && left.every(v => v === 0), `in totality, reached slowly, nothing is left of the orla or the sheet (${left.join(' ')})`);
  // out by the top, out by the bottom, and up and down in a hurry
  for (const [name, y] of [['above', 0], ['below', P.geo.top + P.geo.travel + 40]]) {
    for (let k = 0; k < 6; k++) { await P.ev(`scrollTo({top:${P.geo.top + P.geo.travel * (k % 2 ? 0.15 : 0.6)},behavior:'instant'})`); await sleep(50); }
    await P.ev(`scrollTo({top:${y},behavior:'instant'})`); await sleep(1600);
    const s = await P.ev(STATE), now = await P.ev(`getComputedStyle(document.body).backgroundColor`);
    check(!/--(bg|tx|c|gold|orla-op)\b|background|border/.test(s.style) && now === clean, `out ${name} after a rush: no token left on the page, background ${now}`);
  }
  // a change of mode with the scene half way
  if (mode === 'carbon') {
    await P.go(P.geo.top + P.geo.travel * 0.2);
    await P.ev(`document.body.classList.add('night-vision')`); await sleep(120);
    check((await P.ev(STATE)).lum < 0.02, 'switching to night in broad day: red at once');
    await P.ev(`document.body.classList.remove('night-vision')`); await P.go(P.geo.top + P.geo.travel * 0.975);
    const c = `getComputedStyle(document.querySelector('.ecl')).getPropertyValue('--s1')`, swap = m => P.ev(`document.body.classList.toggle('papel', ${m})`);
    await swap(true); await swap(false); const c1 = await P.ev(c);      // written now, not left over from the last of the 16 steps
    await swap(true); const c3 = await P.ev(c); await swap(false);
    check(c1 !== c3 && await P.ev(c) === c1, `carbon to paper half way through the last stretch: the tokens of the scene follow (${c1} / ${c3})`);
  }
  if (mode === 'noche') { const m = await P.ev('window.__max'); check(m > 0 && m <= 30, `night: in no frame does a background go over ${m} of 255`); }
  // the drawer of the phone lies over the scene and moves nothing
  if (w < 700) {
    await P.go(P.geo.top + P.geo.travel * 0.3);
    const q = `[document.querySelector('.ecl').ecl.u.toFixed(3),document.querySelector('.ecl-sol').getBoundingClientRect().top.toFixed(0)].join()`, a1 = await P.ev(q);
    await P.ev(`document.querySelector('.cab-burger').click()`); await sleep(700);
    const a2 = await P.ev(q), dr = await P.ev(`(()=>{const e=document.getElementById('atlas-drawer');return e.offsetHeight>100&&getComputedStyle(e).backgroundColor!=='rgba(0, 0, 0, 0)'})()`);
    check(a1 === a2 && dr, `the open drawer does not move the eclipse (${a1} / ${a2})`);
    if (SHOTS) await P.shot(join(SHOTS, `cajon-${mode}.jpg`), 82);
  }
  await P.close();
}

async function speed() {   // the best of three: other programs only ever add time
  const [w, h] = [390, 844]; console.log(`\nspeed · ${w}x${h} · CPU x4 slower`);
  const P = await open(w, h, 'papel');
  await P.go(P.geo.top + P.geo.travel * 0.05); await P.S('Emulation.setCPUThrottlingRate', { rate: 4 });
  await P.S('Performance.enable'); let best = 1e9;
  const met = async () => Object.fromEntries((await P.S('Performance.getMetrics')).metrics.map(m => [m.name, m.value]));
  for (let k = 0; k < 3; k++) {
  const a = await met();
  const f = await P.ev(`new Promise(res=>{const T=[];let n=0,l=performance.now();const y0=${P.geo.top},tr=${P.geo.travel};(function k(){const t=performance.now();T.push(t-l);l=t;scrollTo({top:y0+tr*(.05+.9*n/240),behavior:'instant'});if(++n<=240)requestAnimationFrame(k);else{T.shift();T.sort((a,b)=>a-b);res({med:T[T.length>>1],p95:T[Math.floor(T.length*.95)],max:T.at(-1)})}})()})`);
  const b = await met(), work = (b.TaskDuration - a.TaskDuration) * 1000 / 241;
  console.log(`      ${'main thread'} ${work.toFixed(1)} ms per frame (script ${((b.ScriptDuration - a.ScriptDuration) * 1000 / 241).toFixed(1)}, style ${((b.RecalcStyleDuration - a.RecalcStyleDuration) * 1000 / 241).toFixed(1)}, layout ${((b.LayoutDuration - a.LayoutDuration) * 1000 / 241).toFixed(1)}) · between frames: median ${f.med.toFixed(1)}, p95 ${f.p95.toFixed(1)}, max ${f.max.toFixed(1)} ms`);
  best = Math.min(best, work);
  }
  check(best < 16.7, 'the work of a frame fits in 16.7 ms with the CPU four times slower');
  await P.S('Emulation.setCPUThrottlingRate', { rate: 1 });
  await P.close();
}

async function player() {
  console.log('\nplayer'); const P = await open(1440, 900, 'papel'), y = () => P.ev('scrollY');
  await P.ev(`document.querySelector('.ecl-ver').click()`); const t0 = Date.now();
  await sleep(3000); const y1 = await y(); check(y1 > P.geo.top + 100, `it runs by itself (3 s: ${Math.round(y1)} px)`);
  await P.S('Input.dispatchMouseEvent', { type: 'mousePressed', x: 700, y: 300, button: 'left', clickCount: 1 }); await P.S('Input.dispatchMouseEvent', { type: 'mouseReleased', x: 700, y: 300, button: 'left', clickCount: 1 });
  const y2 = await y(); await sleep(700); check(Math.abs(await y() - y2) < 30, 'a click on the page stops it');
  await P.ev(`document.querySelector('.ecl-ver').focus();document.querySelector('.ecl-ver').click()`); await sleep(500);
  await P.S('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 }); await P.S('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Escape', code: 'Escape' });
  const y3 = await y(); await sleep(600); check(Math.abs(await y() - y3) < 30, 'Escape stops it with the focus still on the button');
  await P.ev(`document.querySelector('.ecl-ver').click()`); let end = 0;
  for (let i = 0; i < 120 && !end; i++) { await sleep(250); if (await y() >= P.geo.top + P.geo.travel - 1) end = Date.now(); }
  console.log(`      from the start to the end, pause apart: ${((end - t0 - 700) / 1000).toFixed(1)} s`);
  check(end && end - t0 < 26000, 'it reaches the end by itself and lets go');
  await P.ev(`document.querySelector('.ecl-salta').click()`); await sleep(500);
  check(await P.ev(`location.hash==='#lamina' && Math.abs(document.getElementById('lamina').getBoundingClientRect().top)<4`), 'the skip link lands under the scene');
  await P.close();
}

async function plain() {
  console.log('\nwithout the scene');
  const Q = await open(1440, 900, 'carbon', { reduce: true });
  const q = await Q.ev(`(()=>{const f=[...document.querySelectorAll('.lam-natural--foto,.fases')].map(e=>e.className.split(' ')[0]);return{on:document.documentElement.classList.contains('ecl-on'),h:document.querySelector('.ecl').offsetHeight,f,style:document.body.getAttribute('style')}})()`);
  check(!q.on && q.h < 500 && !q.style && q.f.join() === 'lam-natural,panel', `reduced motion: no travel (${q.h} px), corona and then phases`);
  if (SHOTS) await Q.shot(join(SHOTS, 'reduce-0.jpg'), 82), await Q.ev(`document.querySelector('.fases').scrollIntoView({block:'end'})`), await sleep(500), await Q.shot(join(SHOTS, 'reduce-1.jpg'), 82);
  await Q.close();
  const V = await open(1440, 900, 'carbon');
  await V.go(V.geo.top + V.geo.travel * 0.3); await V.S('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] }); await sleep(500);
  const v = await V.ev(`(()=>{const f=[...document.querySelectorAll('.lam-natural--foto,.fases')].map(e=>e.className.split(' ')[0]);return{h:document.querySelector('.ecl').offsetHeight,f:f.join(),bg:getComputedStyle(document.body).backgroundColor,on:document.documentElement.classList.contains('ecl-on')}})()`);
  check(!v.on && v.h < 500 && v.f === 'lam-natural,panel' && v.bg === 'rgb(17, 13, 9)', 'reduced motion asked for half way: the plain plate, in its own mode');
  await V.close();
  const N = await open(1440, 900, 'carbon', { nojs: true });
  if (SHOTS) await N.shot(join(SHOTS, 'nojs.jpg'), 82);
  const { root } = await N.S('DOM.getDocument'), { nodeId } = await N.S('DOM.querySelector', { nodeId: root.nodeId, selector: '.ecl' }), m = await N.S('DOM.getBoxModel', { nodeId });
  check(m.model.height < 500, `no JavaScript: the head of the plate and nothing else (${m.model.height} px)`);
  await N.close();
}

try {
  if (SHOTS) mkdirSync(SHOTS, { recursive: true });
  await connect();
  for (const [w, h] of SIZES) for (const m of ['papel', 'carbon', 'noche']) await sweep(w, h, m);
  await speed(); await player(); await plain();
  check(!errors.length, `no exceptions${errors.length ? ': ' + errors[0] : ''}`);
  console.log(`\n${passed} passed, ${failed} failed`); process.exitCode = failed ? 1 : 0;
} catch (e) { console.error('BROKEN TEST:', e); process.exitCode = 2; }
finally { try { ws?.close(); } catch { } proc.kill(); await sleep(400); try { rmSync(prof, { recursive: true, force: true }); } catch { } process.exit(); }
