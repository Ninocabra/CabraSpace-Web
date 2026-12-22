#!/usr/bin/env node
// csw_par.mjs - the before/after pair of the CabraSpace Web card, made WITH CabraSpace Web itself.
// Opens the real page in headless Chrome, loads a linear RGB FITS and presses its own buttons:
//   before = the image just loaded, seen with the viewer's AutoSTF;
//   after  = gradient (ABE) -> background neutralisation -> AutoGHS -> unsharp mask, applied one by one.
// Usage: node csw_par.mjs <linear.fits> <before.png> <after.png> ['{"grado":2,"iters":6,...}']      (called by fichas.py)
import { spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, extname, join, normalize, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const [fits, outA, outB, opt = '{}'] = process.argv.slice(2);
if (!outB) { console.error('uso: csw_par.mjs linear.fits antes.png despues.png [json]'); process.exit(2); }
const o = { grado: 2, sigmas: 1, intensidad: 0.7, iters: 8, enfoque: 0, ...JSON.parse(opt) };
const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const CHROME = process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const sleep = ms => new Promise(r => setTimeout(r, ms));
const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png' };
const server = createServer((q, r) => {
  const f = normalize(join(ROOT, decodeURIComponent(q.url.split('?')[0])));
  try { if (!f.startsWith(ROOT)) throw 0; const b = readFileSync(f); r.writeHead(200, { 'content-type': MIME[extname(f)] || 'application/octet-stream' }); r.end(b); }
  catch { r.writeHead(404); r.end(); }
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const port = 9400 + Math.floor(Math.random() * 400), prof = mkdtempSync(join(tmpdir(), 'cswpar-'));
const chrome = spawn(CHROME, ['--headless=new', '--no-first-run', `--remote-debugging-port=${port}`, `--user-data-dir=${prof}`, 'about:blank'], { stdio: 'ignore' });
let code = 0;
try {
  let ws, id = 0; const pend = new Map();
  for (let i = 0; i < 80 && !ws; i++) {
    await sleep(150);
    try { const t = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(x => x.type === 'page'); const s = new WebSocket(t.webSocketDebuggerUrl); await new Promise((a, b) => { s.onopen = a; s.onerror = b; }); ws = s; } catch { /* not yet */ }
  }
  if (!ws) throw new Error('Chrome no arrancó');
  ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id) { const p = pend.get(d.id); pend.delete(d.id); d.error ? p[1](new Error(d.error.message)) : p[0](d.result); } };
  const S = (method, params = {}) => new Promise((a, b) => { const i = ++id; pend.set(i, [a, b]); ws.send(JSON.stringify({ id: i, method, params })); });
  const ev = async x => { const r = await S('Runtime.evaluate', { expression: x, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; };
  const until = async (x, what, ms = 90000) => { const t = Date.now(); while (Date.now() - t < ms) { if (await ev(x)) return; await sleep(200); } throw new Error('sin respuesta: ' + what); };
  const idle = async what => { await sleep(500); await until(`getComputedStyle(document.getElementById('piwLoader')).display==='none'`, what); await sleep(500); };
  const click = q => ev(`(()=>{const e=document.querySelector(${JSON.stringify(q)});if(!e||e.disabled)throw new Error('no se puede pulsar '+${JSON.stringify(q)});e.click()})()`);
  const set = (i, v) => ev(`(()=>{const e=document.getElementById('${i}');e.value='${v}';e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}))})()`);
  const open = q => ev(`(()=>{const s=document.querySelector(${JSON.stringify(q)});if(s.classList.contains('collapsed'))s.querySelector('.piw-section-title').click()})()`);
  const save = async f => {
    await ev(`window.__b=null;window.__c||(window.__c=URL.createObjectURL,URL.createObjectURL=b=>(window.__b=b,window.__c.call(URL,b)));HTMLAnchorElement.prototype.click=function(){if(this.href.startsWith('data:'))window.__b=this.href}`);
    await set('selExportFormat', 'png'); await click('#btnDownloadPNG');
    await until('!!window.__b', 'exportar');
    const d = await ev(`typeof __b==='string'?__b:new Promise(r=>{const f=new FileReader();f.onload=()=>r(f.result);f.readAsDataURL(__b)})`);
    writeFileSync(f, Buffer.from(d.split(',')[1], 'base64'));
  };
  const apply = async what => { await until(`(()=>{const b=document.getElementById('btnBigApply');return b.style.display!=='none'&&!b.disabled})()`, 'aplicar ' + what); await click('#btnBigApply'); await idle(what); };

  await S('Page.enable'); await S('Emulation.setDeviceMetricsOverride', { width: 1600, height: 1000, deviceScaleFactor: 1, mobile: false });
  await S('Page.navigate', { url: `http://127.0.0.1:${server.address().port}/cabraspace-imaging-workflow.html` });
  await until(`document.readyState==='complete'&&!!window.AutoGHS`, 'cargar la página'); await sleep(1500);
  const { root } = await S('DOM.getDocument');
  const { nodeId } = await S('DOM.querySelector', { nodeId: root.nodeId, selector: '#fileInputChannel' });
  await ev(`HTMLInputElement.prototype.click=function(){}`);
  await click('.piw-channel-row[data-channel="7"]');
  await S('DOM.setFileInputFiles', { files: [resolve(fits)], nodeId });
  await until(`!document.getElementById('btnLoadRGBColor').disabled`, 'leer el FITS'); await click('#btnLoadRGBColor'); await idle('cargar');
  const stf = on => ev(`(()=>{const b=document.getElementById('btnToolAutoSTF');if(b.classList.contains('active')!==${on})b.click()})()`);
  await stf(true); await sleep(1200); await save(outA);
  if (o.grado) {
    await open('#sectionGradient'); await set('selGradientAlgo', 'abe'); await set('sldAbeDegree', o.grado);
    await click('#btnApplyGradient'); await idle('gradiente'); await sleep(2500); await apply('gradiente');
  }
  await open('[data-apply="calibration"]'); await click('#cardBN'); await idle('fondo'); await apply('fondo');
  await click('[data-tab="tab-stretch"]'); await open('#tab-stretch [data-apply="stretch"]');
  await set('selStretchAlgo', 'ghs'); await set('sldGhsSig', o.sigmas); await set('sldGhsInt', o.intensidad); await set('sldGhsIters', o.iters);
  await click('#btnApplyStretch'); await idle('estirado'); await sleep(2500); await apply('estirado');
  if (o.enfoque) {
    await click('[data-tab="tab-post"]'); await open('[data-apply="sharpen"]'); await set('selPostSharpAlgo', 'usm'); await set('sldPostUsmAmt', o.enfoque);
    await click('#btnApplyPostSharp'); await idle('enfoque'); await sleep(2500); await apply('enfoque');
  }
  await stf(false); await sleep(800); await save(outB);
  console.log('par hecho con CabraSpace Web:', JSON.stringify(o));
} catch (e) { console.error('csw_par:', e.message); code = 1; }
finally { chrome.kill(); server.close(); await sleep(600); try { rmSync(prof, { recursive: true, force: true }); } catch { /* Windows frees it later */ } }
process.exit(code);
