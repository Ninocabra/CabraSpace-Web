// navegador.mjs - headless Chrome through DevTools for the tests of the appearance (test_tema.mjs, contraste.mjs). Node >= 22, no dependencies.
import { spawn } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

export const sleep = ms => new Promise(r => setTimeout(r, ms));

export async function launch() {
  const port = 9900 + Math.floor(Math.random() * 90), prof = mkdtempSync(join(tmpdir(), 'tema-'));
  const proc = spawn(process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    ['--headless=new', '--disable-gpu', '--hide-scrollbars', '--no-first-run', '--mute-audio', `--remote-debugging-port=${port}`, `--user-data-dir=${prof}`, 'about:blank'], { stdio: 'ignore' });
  let ws, id = 0;
  const pending = new Map(), listeners = new Set();
  for (let i = 0; i < 80 && !ws; i++) {
    await sleep(150);
    try {
      const v = await (await fetch(`http://127.0.0.1:${port}/json/version`)).json(), w = new WebSocket(v.webSocketDebuggerUrl);
      await new Promise((res, rej) => { w.onopen = res; w.onerror = rej; });
      ws = w;
    } catch { /* not yet */ }
  }
  if (!ws) { proc.kill(); throw new Error('Chrome did not start'); }
  ws.onmessage = m => {
    const d = JSON.parse(m.data), p = pending.get(d.id);
    if (p) { pending.delete(d.id); d.error ? p.rej(new Error(p.method + ': ' + d.error.message)) : p.res(d.result); }
    else for (const l of listeners) l(d);
  };
  const send = (method, params = {}, sessionId) => new Promise((res, rej) => { pending.set(++id, { res, rej, method }); ws.send(JSON.stringify({ id, method, params, sessionId })); });

  // A tab in a clean context. o: {w, h, zone, now (ms: the clock of the page starts there and runs), store {key: value}, init (js), reduced}
  async function tab(o = {}) {
    const { browserContextId } = await send('Target.createBrowserContext');
    const { targetId } = await send('Target.createTarget', { url: 'about:blank', browserContextId });
    const { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true });
    const S = (m, p) => send(m, p, sessionId), errors = [], on = f => listeners.add(d => { if (d.sessionId === sessionId) f(d); });
    let loaded = false;
    on(d => {
      if (d.method === 'Page.loadEventFired') loaded = true;
      if (d.method === 'Runtime.exceptionThrown') errors.push((d.params.exceptionDetails.exception?.description || d.params.exceptionDetails.text).split('\n')[0]);
    });
    await S('Page.enable'); await S('Runtime.enable'); await S('Network.enable');
    await S('Emulation.setDeviceMetricsOverride', { width: o.w || 1440, height: o.h || 900, deviceScaleFactor: 1, mobile: (o.w || 1440) < 700 });
    if (o.zone) await S('Emulation.setTimezoneOverride', { timezoneId: o.zone });
    if (o.reduced) await S('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] });
    let init = '';
    // the clock runs on from performance.timeOrigin + shift, so it is the same for the whole session and window.__salto(ms) can jump it
    if (o.now) init += `{const N=Date,s0=${o.now}-N.now();let s=+(sessionStorage.__s||0);const n=()=>N.now()+s0+s;window.__salto=ms=>{s+=ms;sessionStorage.__s=s};
      window.Date=class extends N{constructor(...a){a.length?super(...a):super(n())}static now(){return n()}};}`;
    if (o.store) init += `if(!sessionStorage.__st){sessionStorage.__st=1;for(const [k,v] of Object.entries(${JSON.stringify(o.store)}))localStorage.setItem(k,v);}`;
    init += o.init || '';
    if (init) await S('Page.addScriptToEvaluateOnNewDocument', { source: `if(location.protocol!=='about:'){${init}}` });
    const ev = async js => {
      const r = await S('Runtime.evaluate', { expression: js, returnByValue: true, awaitPromise: true });
      if (r.exceptionDetails) throw new Error((r.exceptionDetails.exception?.description || r.exceptionDetails.text) + ' <- ' + js.slice(0, 120));
      return r.result.value;
    };
    return {
      S, ev, on, errors,
      async go(url, settle = 500) { loaded = false; await S('Page.navigate', { url }); for (let i = 0; i < 250 && !loaded; i++) await sleep(80); await sleep(settle); },
      async key(key, code = key, vk = { Enter: 13, Escape: 27, Tab: 9, ArrowDown: 40, ArrowUp: 38, Home: 36, End: 35 }[key]) {
        const p = { key, code, windowsVirtualKeyCode: vk, ...(key === 'Enter' ? { text: '\r' } : {}) };
        await S('Input.dispatchKeyEvent', { type: 'keyDown', ...p }); await S('Input.dispatchKeyEvent', { type: 'keyUp', ...p }); await sleep(60);
      },
      async click(sel) {
        const [x, y] = await ev(`(()=>{const r=document.querySelector(${JSON.stringify(sel)}).getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]})()`);
        for (const type of ['mousePressed', 'mouseReleased']) await S('Input.dispatchMouseEvent', { type, x, y, button: 'left', clickCount: 1 });
        await sleep(80);
      },
      async shot(file, full = false, maxH = 9000) {
        if (full) {
          await ev("document.querySelectorAll('img[loading=lazy]').forEach(i=>{i.loading='eager'})");
          const h = Math.min(maxH, await ev('document.documentElement.scrollHeight'));
          await S('Emulation.setDeviceMetricsOverride', { width: o.w || 1440, height: h, deviceScaleFactor: 1, mobile: (o.w || 1440) < 700 });
          await sleep(900);
        }
        writeFileSync(file, Buffer.from((await S('Page.captureScreenshot', { format: 'png' })).data, 'base64'));
      },
      async close() { try { await send('Target.closeTarget', { targetId }); await send('Target.disposeBrowserContext', { browserContextId }); } catch { /* gone */ } },
    };
  }
  async function close() { try { await send('Browser.close'); } catch { /* closing */ } await sleep(400); proc.kill(); try { rmSync(prof, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); } catch { /* locked */ } }
  return { tab, close };
}
