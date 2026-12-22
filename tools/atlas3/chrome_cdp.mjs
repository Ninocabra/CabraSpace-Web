// Headless Chrome over DevTools for the tests of the tool cards (no dependencies): abrir() -> { pagina(options), cerrar() }.
import { spawn } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
export const sleep = ms => new Promise(r => setTimeout(r, ms));
export const BASE = process.env.BASE || 'http://localhost:8818/';
export async function abrir(extra = []) {
  const port = 9950 + Math.floor(Math.random() * 40), prof = mkdtempSync(join(tmpdir(), 'herr-'));
  const proc = spawn(process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe', ['--headless=new', '--hide-scrollbars', '--no-first-run', '--mute-audio', ...extra,
    `--remote-debugging-port=${port}`, `--user-data-dir=${prof}`, 'about:blank'], { stdio: 'ignore' });
  let ws, id = 0; const pend = new Map(), subs = new Set();
  for (let i = 0; i < 80 && !ws; i++) { await sleep(150); try { const v = await (await fetch(`http://127.0.0.1:${port}/json/version`)).json(); ws = new WebSocket(v.webSocketDebuggerUrl); await new Promise((a, b) => { ws.onopen = a; ws.onerror = b; }); } catch { ws = null; } }
  ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id) { const p = pend.get(d.id); pend.delete(d.id); d.error ? p[1](new Error(d.error.message)) : p[0](d.result); } else for (const s of subs) s(d); };
  const send = (method, params = {}, sessionId) => new Promise((a, b) => { const i = ++id; pend.set(i, [a, b]); ws.send(JSON.stringify({ id: i, method, params, sessionId })); });
  async function pagina({ w = 1440, h = 900, modo = 'carbon', movil = false, sinJs = false, reducir = false } = {}) {
    const { browserContextId } = await send('Target.createBrowserContext');
    const { targetId } = await send('Target.createTarget', { url: 'about:blank', browserContextId });
    const { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true });
    const S = (m, p) => send(m, p, sessionId), P = { S, errores: [], red: [] };
    subs.add(d => { if (d.sessionId !== sessionId) return;
      if (d.method === 'Runtime.exceptionThrown') P.errores.push(d.params.exceptionDetails.exception?.description || d.params.exceptionDetails.text);
      if (d.method === 'Runtime.consoleAPICalled' && d.params.type === 'error') P.errores.push(d.params.args.map(a => a.value ?? a.description).join(' '));
      if (d.method === 'Network.requestWillBeSent') P.red.push({ id: d.params.requestId, url: d.params.request.url, t: d.params.timestamp });
      if (d.method === 'Network.loadingFinished') { const r = P.red.find(x => x.id === d.params.requestId); if (r) r.bytes = d.params.encodedDataLength; } });
    await S('Page.enable'); await S('Runtime.enable'); await S('Network.enable');
    await S('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile: movil });
    if (movil) await S('Emulation.setTouchEmulationEnabled', { enabled: true });
    if (sinJs) await S('Emulation.setScriptExecutionDisabled', { value: true });
    if (reducir) await S('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] });
    if (modo === 'noche') await S('Page.addScriptToEvaluateOnNewDocument', { source: "try{localStorage.setItem('night-vision','enabled')}catch(e){}" });
    if (modo === 'papel') await S('Page.addScriptToEvaluateOnNewDocument', { source: "document.addEventListener('DOMContentLoaded',()=>document.body.classList.add('papel'),{once:true})" });
    P.ev = async x => { const r = await S('Runtime.evaluate', { expression: x, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; };
    P.ir = async (u, espera = 900) => { await S('Page.navigate', { url: new URL(u, BASE).href }); await sleep(espera); };
    P.foto = async (f, clip) => { const r = await S('Page.captureScreenshot', { format: 'png', captureBeyondViewport: !!clip, ...(clip ? { clip: { scale: 1, ...clip } } : {}) }); writeFileSync(f, Buffer.from(r.data, 'base64')); };
    P.caja = sel => P.ev(`(()=>{const r=document.querySelector(${JSON.stringify(sel)}).getBoundingClientRect();return {x:r.x+scrollX,y:r.y+scrollY,width:r.width,height:r.height}})()`);
    P.cerrar = () => send('Target.closeTarget', { targetId });
    return P;
  }
  return { pagina, cerrar: async () => { try { await send('Browser.close'); } catch {} await sleep(700); proc.kill(); try { rmSync(prof, { recursive: true, force: true }); } catch {} } };
}
