// Prueba del índice de materias en Chrome sin cabeza (Node >= 22, sin dependencias), sobre un servidor ya encendido.
//   node tools/atlas3/probar_buscador.mjs --base http://localhost:8812/ [--captures carpeta] [--solo interaccion|paginas|capturas] [--parte 1/4: one share of the pages]
// Mira: «/» en todas las páginas, no en un campo de texto, sí en un deslizador; Escape devuelve el foco; 0 KB de índice antes de abrir;
// la sección puesta en cada catálogo; «Ver los N en la lista» deja N en la lista; anclas de las fórmulas; milisegundos por tecla.
import { spawn } from 'node:child_process';
import { readdirSync, readFileSync, writeFileSync, mkdirSync, mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const arg = k => { const i = process.argv.indexOf('--' + k); return i < 0 ? null : process.argv[i + 1]; };
const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', '..'), BASE = arg('base') || 'http://localhost:8812/', CAP = arg('captures'), SOLO = arg('solo');
const CHROME = process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const sleep = ms => new Promise(r => setTimeout(r, ms));
const port = 9900 + Math.floor(Math.random() * 90), prof = mkdtempSync(join(tmpdir(), 'buscador-'));
const proc = spawn(CHROME, ['--headless=new', '--disable-gpu', '--no-first-run', '--mute-audio', `--remote-debugging-port=${port}`, `--user-data-dir=${prof}`, 'about:blank'], { stdio: 'ignore' });
let lastErrs = [], ws, id = 0; const wait = new Map(), subs = new Set();
const send = (method, params = {}, sessionId) => new Promise((ok, no) => { const k = ++id; setTimeout(() => { if (wait.delete(k)) no(new Error('sin respuesta en 20 s: ' + method + ' ' + JSON.stringify(params).slice(0, 200))); }, 20000).unref(); wait.set(k, [ok, no]); ws.send(JSON.stringify({ id, method, params, ...(sessionId ? { sessionId } : {}) })); });
for (let i = 0; i < 80 && !ws; i++) {
  await sleep(150);
  try { const v = await (await fetch(`http://127.0.0.1:${port}/json/version`)).json(); const w = new WebSocket(v.webSocketDebuggerUrl); await new Promise((a, b) => { w.onopen = a; w.onerror = b; }); ws = w; } catch { /* not yet */ }
}
ws.onmessage = m => { const d = JSON.parse(m.data); if (wait.has(d.id)) { const [a, b] = wait.get(d.id); wait.delete(d.id); d.error ? b(new Error(d.error.message)) : a(d.result); } else subs.forEach(f => f(d)); };

async function tab(file, { w = 1440, h = 900, modo = '', touch = false } = {}) {
  const { browserContextId } = await send('Target.createBrowserContext');
  const { targetId } = await send('Target.createTarget', { url: 'about:blank', browserContextId });
  const { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true });
  const S = (m, p) => send(m, p, sessionId), P = { reqs: [], errs: [], S }; lastErrs = P.errs;
  const f = d => {
    if (d.sessionId !== sessionId) return;
    if (d.method === 'Network.requestWillBeSent') P.reqs.push(d.params.request.url);
    if (d.method === 'Runtime.exceptionThrown') P.errs.push(d.params.exceptionDetails.exception?.description || d.params.exceptionDetails.text);
  };
  subs.add(f);
  await S('Page.enable'); await S('Runtime.enable'); await S('Network.enable');
  await S('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile: touch });
  if (touch) await S('Emulation.setTouchEmulationEnabled', { enabled: true });
  if (modo) await S('Page.addScriptToEvaluateOnNewDocument', { source: modo === 'noche' ? "localStorage.setItem('night-vision','enabled')" : "document.addEventListener('DOMContentLoaded',()=>document.body.classList.add('papel'))" });
  P.ev = async js => { const r = await S('Runtime.evaluate', { expression: js, returnByValue: true, awaitPromise: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; };
  P.until = async (js, ms = 9000) => { for (let t = 0; t < ms; t += 60) { try { if (await P.ev(js)) return true; } catch { /* navigating */ } await sleep(60); } return false; };
  P.go = async u => { await S('Page.navigate', { url: new URL(u, BASE).href }); await sleep(150); await P.until("document.readyState!=='loading' && !!window.CabraIndice"); await sleep(200); };
  P.key = async (key, o = {}) => {
    const vk = { Escape: 27, Enter: 13, ArrowDown: 40, ArrowUp: 38, Backspace: 8, Tab: 9, '/': 191 }[key] || key.toUpperCase().charCodeAt(0);
    const b = { key, code: o.code || (key.length === 1 ? '' : key), windowsVirtualKeyCode: vk };
    await S('Input.dispatchKeyEvent', { type: 'keyDown', ...b, ...(key.length === 1 ? { text: key } : key === 'Enter' ? { text: '\r' } : {}) }); await S('Input.dispatchKeyEvent', { type: 'keyUp', ...b });
  };
  P.type = async s => { for (const c of s) await P.key(c); };
  P.click = async sel => {
    const r = await P.ev(`(()=>{const e=document.querySelector(${JSON.stringify(sel)});e.scrollIntoView({block:'center'});const r=e.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]})()`);
    for (const type of ['mousePressed', 'mouseReleased']) await S('Input.dispatchMouseEvent', { type, x: r[0], y: r[1], button: 'left', clickCount: 1 });
  };
  P.shot = async n => { const { data } = await S('Page.captureScreenshot', { format: 'png' }); writeFileSync(join(CAP, n + '.png'), Buffer.from(data, 'base64')); };
  P.close = async () => { subs.delete(f); await send('Target.disposeBrowserContext', { browserContextId }).catch(() => {}); };
  await P.go(file);
  return P;
}
const OPEN = "!!document.querySelector('dialog.bus[open]')", LISTO = "/\\d/.test(document.querySelector('.bus-est').textContent) && !/cargando|loading/.test(document.querySelector('.bus-est').textContent)";
const CARGADO = "document.querySelector('.bus-est').textContent===''", TODO = `(${LISTO})||(${CARGADO})`;
const FOCO = "(e=>e===document.body?'body':e.id||e.className||e.tagName)(document.activeElement)";
let n = 0, bad = 0;
const ok = (c, m) => { n++; if (!c) { bad++; console.log('FALLO ' + m); } else if (process.argv.includes('-v')) console.log('ok    ' + m); };
const DATOS = /indice-|motor|equipamiento\.json|novedades\.json|youtube_courses|fragments_data/;

try {
  if (!SOLO || SOLO === 'paginas') {
    const pages = readdirSync(ROOT).filter(f => f.endsWith('.html') && readFileSync(join(ROOT, f), 'utf8').includes('id="navbar"'))
      .filter((f, i) => { const [k, de] = (arg('parte') || '1/1').split('/').map(Number); return i % de === k - 1; });
    for (const f of pages) {
      const p = await tab(f), en = /^en/.test(await p.ev('document.documentElement.lang')), propio = /^(equipamiento|novedades|cursos|divulgacion|bitacora)/.test(f);
      ok(!p.reqs.some(u => /indice-|motor/.test(u) || (!propio && DATOS.test(u))), f + ': descarga algo del índice antes de abrirlo');
      const antes = await p.ev(FOCO);
      await p.key('/'); ok(await p.until(OPEN), f + ': «/» no abre'); await p.until(TODO);
      ok(await p.ev("document.activeElement.closest('dialog.bus')&&document.activeElement.tagName==='INPUT'"), f + ': el foco no está en el campo');
      ok(await p.ev(`document.querySelector('.bus h2').textContent===${JSON.stringify(en ? 'Subject index' : 'Índice de materias')}`), f + ': idioma');
      ok((await p.ev("document.querySelectorAll('.bus-c').length")) >= 6, f + ': estado inicial sin materias');
      await p.type('m82');
      ok(await p.until("document.querySelector('.bus-o').textContent.startsWith('M82')") || /^(equip|noved|cursos|divul|pixelmath)/.test(f), f + ': m82 no saca la lámina');
      await p.key('Escape'); ok(!(await p.ev(OPEN)), f + ': Escape no cierra'); ok(await p.ev(FOCO) === antes, f + ': Escape no devuelve el foco');
      ok(!p.errs.length, f + ': ' + p.errs[0]);
      ok(await p.ev("document.documentElement.scrollWidth<=innerWidth"), f + ': desborde'); await p.close();
    }
    console.log(pages.length + ' páginas');
  }
  if (!SOLO || SOLO === 'interaccion') {
    let p = await tab('index.html');
    await p.ev("document.querySelector('main').insertAdjacentHTML('afterbegin','<input id=z1><textarea id=z2></textarea><div id=z3 contenteditable>a</div><input id=z4 type=range><button id=z5>b</button>')");
    for (const [z, abre] of [['z1', false], ['z2', false], ['z3', false], ['z4', true], ['z5', true]]) {
      await p.ev(z + '.focus()'); await p.key('/'); await sleep(80);
      ok(await p.ev(OPEN) === abre, `con el foco en ${z}, «/» ${abre ? 'no abre' : 'abre'}`);
      if (abre) { await p.key('Escape'); ok(await p.ev(FOCO) === z, z + ': el foco no vuelve'); }
    }
    ok(await p.ev("z1.value") === '/', 'la barra no se escribe en el campo');
    // whoever moves on right after closing is not pulled back: «close» arrives a moment later
    await sleep(150); await p.ev('z4.focus()'); await p.key('/'); await p.until(OPEN); await sleep(150);
    await p.ev("document.querySelector('dialog.bus').close(),z5.focus()"); await sleep(120);
    ok(await p.ev(FOCO) === 'z5', 'cerrar el buscador quita el foco a quien ya se ha ido a otro sitio');
    // typed at once, before the index has arrived
    await p.go('observaciones.html'); await p.key('/'); await p.type('eclipse'); await p.until(LISTO);
    ok(await p.ev("document.querySelector('.bus input').value") === 'eclipse', 'se pierden las teclas pulsadas mientras carga');
    ok(await p.ev("document.querySelector('.bus-o.is-on')===document.querySelector('.bus-o')"), 'el primero no está marcado');
    await p.key('ArrowDown'); await p.key('ArrowDown'); await p.key('ArrowUp');
    ok(await p.ev("[...document.querySelectorAll('.bus [role=option]')].findIndex(e=>e.classList.contains('is-on'))") === 1, 'las flechas no mueven la marca');
    ok(await p.ev("document.querySelector('.bus input').getAttribute('aria-activedescendant')==='bus-o1'"), 'aria-activedescendant');
    await p.key('ArrowUp'); const dest = await p.ev("document.querySelector('.bus .is-on').href"); await p.key('Enter');
    ok(await p.until(`location.href===${JSON.stringify(dest)}`) && /eclipse-2026/.test(dest), 'Intro no abre la lámina: ' + dest);
    // milliseconds per keystroke, drawing included
    await p.go('index.html'); await p.key('/'); await p.until(CARGADO); await sleep(400);
    const T = await p.ev(`(()=>{const i=document.querySelector('.bus input'),T=[];for(const q of ['estrellas gaia','filtro narrowband','decovolucion','pixinsight','zzxqwk'])for(let k=1;k<=q.length;k++){i.value=q.slice(0,k);const t=performance.now();i.dispatchEvent(new Event('input'));document.querySelector('.bus-res').offsetHeight;T.push(performance.now()-t)}T.sort((a,b)=>a-b);return T})()`);
    console.log(`por tecla, buscar + pintar + maquetar: mediana ${T[T.length >> 1].toFixed(1)} ms, peor ${T.at(-1).toFixed(1)} ms (${T.length} teclas)`); ok(T.at(-1) < 30, 'más de 30 ms por tecla');
    // a typing slip is said; nothing found offers something that is there
    const escribe = q => p.ev(`(()=>{const i=document.querySelector('.bus input');i.value=${JSON.stringify(q)};i.dispatchEvent(new Event('input'));return document.querySelector('.bus-est').textContent+' | '+document.querySelector('.bus-res').textContent.slice(0,200)})()`);
    console.log('errata:', await escribe('cigaro')); console.log('nada:', await escribe('zzxqwk')); console.log('sin cruce:', await escribe('eclipse zzxqwk'));
    ok(await p.ev("document.querySelector('.bus-c').click(),document.querySelectorAll('.bus-o').length>0"), 'la materia ofrecida no lleva a nada');
    ok((await escribe('<img src=x onerror=alert(1)>')) && await p.ev("!document.querySelector('.bus img')"), 'HTML sin escapar');
    ok(!p.errs.length, 'interacción: ' + p.errs[0]); await p.close();
    // header button and drawer on a phone
    p = await tab('observaciones.html', { w: 390, h: 844, touch: true });
    await p.click('.cab-r .cab-buscar'); ok(await p.until(OPEN), 'la lupa no abre'); await p.key('Escape'); ok(/cab-buscar/.test(await p.ev(FOCO)), 'el foco no vuelve a la lupa');
    await p.click('.cab-burger'); await p.click('#atlas-drawer .cab-buscar'); ok(await p.until(OPEN), 'la línea del cajón no abre');
    // closed and open again before «close» arrives: it still knows where to go back to
    await sleep(150); await p.ev("document.querySelector('dialog.bus').close(),document.querySelector('.cab-burger').click(),document.querySelector('#atlas-drawer .cab-buscar').click()"); await sleep(150);
    ok(await p.ev("document.getElementById('atlas-drawer').hidden"), 'el cajón se queda abierto debajo'); await p.key('Escape'); ok(await p.until("/cab-burger/.test(document.activeElement.className)", 1000), 'el foco no vuelve al botón del cajón'); await p.close();
    // the five catalogues
    const CAT = [['equipamiento', 'searchInput', 'Equipo', 'Equipment', 'filtro', '.news-card', '#clearFiltersBtn'], ['novedades', 'searchInput', 'Software', 'Software', 'gaia', '.news-card', '#clearFiltersBtn'],
      ['cursos-youtube', 'courses-search', 'Cursos', 'Courses', 'adam block', '.video-card', '#search-clear'], ['pixelmath', 'librarySearchInput', 'Fórmulas PixelMath', 'PixelMath formulas', 'máscara', '.formula-list-item', '#search-clear'],
      ['divulgacion-coffeebreak', 'explorer-search', 'Coffee Break', 'Coffee Break', 'gaia', '.fragment-card', '#search-clear']];
    for (const [pag, campo, es, en, q0, item, limpia] of CAT) for (const x of ['', '-en']) {
      const f = pag + x + '.html', q = x && q0 === 'filtro' ? 'filter' : x && q0 === 'máscara' ? 'mask' : q0;
      const cuenta = `(()=>{const m=document.querySelector('#load-more-btn');for(let i=0;i<200&&m&&m.parentNode.style.display==='block';i++)m.click();return document.querySelectorAll('${item}').length})()`;
      p = await tab(f); await p.until(`document.querySelectorAll('${item}').length>0`);
      const total = pag === 'cursos-youtube' ? JSON.parse(readFileSync(join(ROOT, 'youtube_courses.json'), 'utf8')).length : await p.ev(cuenta), deinicio = await p.ev(cuenta);   // courses start on one level
      await p.click('#' + campo); ok(await p.until(OPEN), f + ': pulsar el campo no abre'); await p.until(TODO);
      ok(await p.ev("document.querySelector('.bus-sec').textContent") === (x ? en : es) + ' ×', f + ': la sección no viene puesta');
      await p.key('Escape'); ok(await p.ev(FOCO + `==='${campo}'`), f + ': el foco no vuelve al campo'); await sleep(80); ok(!(await p.ev(OPEN)), f + ': al devolver el foco se vuelve a abrir');
      await p.type(q[0]); ok(await p.until(OPEN), f + ': escribir en el campo no abre'); await p.type(q.slice(1)); await p.until(LISTO);
      ok(await p.ev("document.querySelector('.bus input').value") === q, f + ': no se conserva lo tecleado');
      const N = await p.ev("+document.querySelector('.bus h3 small').textContent"), ver = await p.ev("document.querySelector('.bus-ver').textContent");
      await p.click('.bus-ver'); ok(await p.until(`!(${OPEN})`), f + ': «Ver en la lista» no cierra'); await sleep(700);
      let vistos = await p.ev(cuenta); ok(N > 0 && N < total && vistos === N && (N === 1 || ver.includes(N)), `${f}: «${ver}» y en la lista hay ${vistos} de ${total}`);
      console.log(`${f}: «${q}» → ${ver} → ${vistos} de ${total}`);
      ok(await p.ev(`location.hash==='#q=${encodeURIComponent(q)}'&&document.getElementById('${campo}').value===${JSON.stringify(q)}`), f + ': #q o el campo');
      await p.click(limpia); await sleep(500); ok(await p.ev(cuenta) === deinicio && !(await p.ev(OPEN)) && !(await p.ev('location.hash')), f + ': quitar el filtro');
      // from another page, straight to #q=
      await p.go('bitacora.html'); await p.go(f + '#q=' + encodeURIComponent(q)); await p.until(`document.querySelectorAll('${item}').length>0&&document.querySelectorAll('${item}').length<=${N}`); await sleep(500);
      vistos = await p.ev(cuenta); ok(vistos === N, `${f}#q= desde otra página: ${vistos} en vez de ${N}`);
      ok(await p.ev(`(r=>r.top>=0&&r.bottom<=innerHeight)(document.getElementById('${campo}').getBoundingClientRect())`), f + ': la lista filtrada queda fuera de la vista ' + await p.ev(`JSON.stringify([document.getElementById('${campo}').getBoundingClientRect(),scrollY,document.body.scrollHeight])`));
      // the tag can be removed
      await p.key('/'); await p.until(OPEN); await p.until(LISTO); await p.click('.bus-sec'); ok(await p.ev("document.querySelector('.bus-sec').hidden&&document.querySelectorAll('.bus h3').length>=1"), f + ': la etiqueta no se quita');
      ok(!p.errs.length, f + ': ' + p.errs[0]); await p.close();
      // without the new script the field filters by itself, as always
      p = await tab('bitacora.html'); await p.S('Network.setBlockedURLs', { urls: ['*pieza-buscador*'] }); await p.S('Page.navigate', { url: new URL(f, BASE).href }); await sleep(600); await p.until(`document.querySelectorAll('${item}').length>0`);
      await p.click('#' + campo); await p.type(q); await sleep(700); vistos = await p.ev(cuenta); ok(vistos > 0 && vistos < total, `${f} sin el script nuevo: ${vistos} de ${total}`); await p.close();
    }
    // the network fails: it is said, the old field filters again, and a second try works
    p = await tab('equipamiento.html'); await p.until("document.querySelectorAll('.news-card').length>0"); await p.S('Network.setBlockedURLs', { urls: ['*indice-es.json*'] });
    await p.click('#searchInput'); ok(await p.until("/No se ha podido/.test(document.querySelector('.bus-est').textContent)"), 'sin red no lo dice');
    await p.key('Escape'); ok(!(await p.ev("searchInput.readOnly")), 'sin red el campo sigue bloqueado'); await p.type('vaonis'); await sleep(500); ok(await p.ev("searchInput.value==='vaonis'&&document.querySelectorAll('.news-card').length<220"), 'sin red el campo no filtra');
    await p.S('Network.setBlockedURLs', { urls: [] }); ok(!(await p.ev(OPEN)), 'sin red, escribir en el campo vuelve a abrir la hoja'); await p.click('.cab-r .cab-buscar'); ok(await p.until("document.querySelectorAll('.bus-c').length>5"), 'al volver la red no carga'); await p.close();
    // a level chosen on top of a search does not cut the next search
    p = await tab('cursos-youtube.html#q=pixinsight'); await p.until("document.querySelectorAll('.video-card').length>0"); await sleep(700); await p.ev("[...document.querySelectorAll('button')].find(b=>/^avanzado/i.test(b.textContent.trim())).click()"); await sleep(300);
    await p.key('/'); await p.until(TODO); await p.ev("document.querySelector('.bus input').value='adam block',document.querySelector('.bus input').dispatchEvent(new Event('input'))"); await sleep(300);
    const anuncia = +((await p.ev("document.querySelector('.bus-ver').textContent")).match(/\d+/) || [0])[0];      // the robot adds and removes courses: the number is the one the sheet says
    await p.click('.bus-ver'); await sleep(900);
    const salen = await p.ev("(()=>{const m=document.querySelector('#load-more-btn');for(let i=0;i<50&&m.parentNode.style.display==='block';i++)m.click();return document.querySelectorAll('.video-card').length})()"); ok(anuncia > 0 && salen === anuncia, `cursos: el nivel elegido recorta la búsqueda siguiente (${salen} de ${anuncia})`); await p.close();
    // no <dialog>: the field is a filter
    p = await tab('bitacora.html'); await p.S('Page.addScriptToEvaluateOnNewDocument', { source: 'delete HTMLDialogElement.prototype.showModal' }); await p.go('novedades.html'); await p.until("document.querySelectorAll('.news-card').length>0"); await p.click('#searchInput'); await p.type('gaia'); await sleep(500);
    ok(await p.ev("searchInput.value==='gaia'&&document.querySelectorAll('.news-card').length<100"), 'sin <dialog> el campo no filtra'); await p.close();
    p = await tab('pixelmath.html#f-util_asinh_stretch'); await p.until("!!document.querySelector('.formula-list-item.active')"); await sleep(300);
    ok(/Arcsinh/.test(await p.ev("document.querySelector('.detail-title').textContent")) && await p.ev("(r=>r.top>0&&r.bottom<innerHeight)(document.getElementById('f-util_asinh_stretch').getBoundingClientRect())"), 'ancla de una fórmula');
    await p.key('/'); await p.type('foraxx'); await p.until(LISTO); await p.key('Enter'); await sleep(300); ok(/Foraxx/.test(await p.ev("document.querySelector('.detail-title').textContent")), 'de una fórmula a otra en la misma página'); await p.close();
  }
  if (CAP && (!SOLO || SOLO === 'capturas')) {
    mkdirSync(CAP, { recursive: true });
    for (const [w, h] of [[390, 844], [1440, 900], [3414, 1271]]) for (const modo of ['', 'papel', 'noche']) {
      const m = modo || 'carbon', t = { w, h, modo, touch: w < 700 };
      let p = await tab('index.html', t); await p.key('/'); await p.until(CARGADO); await sleep(250); await p.shot(`inicio-${m}-${w}`);
      await p.type('polvo'); await p.until(LISTO); await sleep(120); await p.shot(`polvo-${m}-${w}`); await p.close();
      p = await tab('equipamiento.html', t); await p.click('#searchInput'); await p.until(CARGADO); await p.type('filtro'); await p.until(LISTO); await sleep(120); await p.shot(`equipo-${m}-${w}`); await p.click('.bus-ver'); await sleep(900); await p.shot(`lista-${m}-${w}`); await p.close();
    }
    for (const w of [360, 390, 768, 981, 1024, 1101, 1440, 1920]) { const p = await tab('observaciones.html', { w, h: 500, touch: w < 700 }); await p.shot('cabecera-' + w); if (w < 981) { await p.click('.cab-burger'); await sleep(300); await p.shot('cajon-' + w); } console.log(w, 'desborde', await p.ev("document.documentElement.scrollWidth-innerWidth"), 'cabecera', await p.ev("(b=>b.scrollWidth-b.clientWidth)(document.querySelector('.cab-bar'))"), 'hueco logo-menú', await p.ev("Math.round(document.querySelector('.cab-nav').getBoundingClientRect().left-document.querySelector('.cab-logo').getBoundingClientRect().right)"), 'hueco hasta los iconos', await p.ev("Math.round(document.querySelector('.cab-r').getBoundingClientRect().left-Math.max(document.querySelector('.cab-logo').getBoundingClientRect().right,document.querySelector('.cab-nav').getBoundingClientRect().right))")); await p.close(); }
    let p = await tab('pixelmath.html#q=hubble'); await sleep(1500); await p.shot('pixelmath-filtro'); await p.close();
    p = await tab('cursos-youtube.html#q=adam'); await sleep(1500); await p.shot('cursos-filtro'); await p.close();
    p = await tab('index.html', { w: 844, h: 390, touch: true }); await p.key('/'); await p.until(CARGADO); await p.type('polvo'); await p.until(LISTO); await p.shot('polvo-tumbado-844'); await p.close();
    p = await tab('observaciones-en.html', { w: 1000, h: 500 }); await p.shot('cabecera-en-1000'); await p.close();
    p = await tab('index.html', { w: 390, h: 420, touch: true }); await p.key('/'); await p.until(CARGADO); await p.type('zzxqwk'); await p.until(LISTO); await p.shot('nada-teclado-390'); await p.close();
  }
} catch (e) { bad++; console.log('INTERRUMPIDA ' + e.stack + '\nerrores de la página: ' + lastErrs.join(' | ')); } finally {
  console.log(`${n} comprobaciones, ${bad} fallos`);
  await send('Browser.close').catch(() => {}); proc.kill(); await sleep(400);
  try { rmSync(prof, { recursive: true, force: true }); } catch { /* Chrome still holds it */ }
}
process.exit(bad ? 1 : 0);
