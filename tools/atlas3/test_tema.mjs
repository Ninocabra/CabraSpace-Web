// test_tema.mjs - paper / carbon / night in a real Chrome: time zones, the change at sunset, the switch, no flash, every page. Server running first.
//   node tools/atlas3/test_tema.mjs --base http://localhost:8811/ [--rapido]   (--rapido: without the pass over every page)
//   node tools/atlas3/test_tema.mjs --base ... --mutar     control in red: breaks the served code in eight ways; the battery must fail each time
import { readdirSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { launch, sleep } from './navegador.mjs';

const a = process.argv.slice(2), base = a.includes('--base') ? a[a.indexOf('--base') + 1] : 'http://localhost:8811/';
const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const chrome = await launch();
let mutation = null, results = [];
const ok = (name, cond, got) => { results.push([name, !!cond]); if (!mutation) console.log(`${cond ? 'ok   ' : 'FAIL '} ${name}${cond ? '' : '   got: ' + JSON.stringify(got)}`); };

// every tab goes through Fetch: tema.js can be delayed (slow network) and any file altered (mutations)
async function tab(o) {
  const t = await chrome.tab(o);
  t.on(async d => {
    if (d.method !== 'Fetch.requestPaused') return;
    const { requestId, request } = d.params, m = mutation && mutation.file.test(new URL(request.url).pathname);
    try {
      if (o.delay && /tema\.js/.test(request.url)) await sleep(o.delay);
      if (!m) return await t.S('Fetch.continueRequest', { requestId });
      const r = await fetch(request.url), src = await r.text(), out = mutation.edit(src);
      if (out === src) throw new Error('mutation did not apply: ' + mutation.name);
      await t.S('Fetch.fulfillRequest', { requestId, responseCode: 200, responseHeaders: [{ name: 'Content-Type', value: r.headers.get('content-type') }], body: Buffer.from(out).toString('base64') });
    } catch (e) { if (/mutation/.test(e.message)) { console.error(e.message); process.exit(2); } }
  });
  await t.S('Fetch.enable', { patterns: [{ urlPattern: base + '*.html*' }, { urlPattern: base + '*.js*' }] });
  return t;
}
const STATE = `(() => { const b = document.body.classList, m = document.querySelectorAll('meta[name="theme-color"]'); return {
  modo: b.contains('night-vision') ? (b.contains('papel') ? 'BOTH' : 'noche') : b.contains('papel') ? 'papel' : 'carbon', data: document.documentElement.dataset.modo, tema: document.documentElement.dataset.tema,
  bg: getComputedStyle(document.body).backgroundColor, meta: m.length === 1 && m[0].content, scheme: getComputedStyle(document.documentElement).colorScheme,
  nv: localStorage.getItem('night-vision'), ct: localStorage.getItem('cabra-tema') }; })()`;
const LOOK = { papel: ['rgb(241, 231, 208)', '#f1e7d0', 'light'], carbon: ['rgb(17, 13, 9)', '#110d09', 'dark'], noche: ['rgb(5, 0, 0)', '#050000', 'dark'] };
const looks = (s, m) => s.modo === m && s.data === m && s.bg === LOOK[m][0] && s.meta === LOOK[m][1] && s.scheme === LOOK[m][2];
const Z = s => Date.parse(s);

async function zones() {
  for (const [zone, when, want] of [
    ['Europe/Madrid', '2026-12-22T16:30:00Z', 'papel'], ['Europe/Madrid', '2026-12-22T17:30:00Z', 'carbon'], ['Europe/Madrid', '2026-06-21T19:30:00Z', 'papel'],
    ['Asia/Calcutta', '2026-12-22T11:00:00Z', 'papel'], ['Asia/Calcutta', '2026-12-22T12:00:00Z', 'carbon'],
    ['America/Argentina/Buenos_Aires', '2026-12-22T22:30:00Z', 'papel'], ['America/Argentina/Buenos_Aires', '2026-06-21T22:30:00Z', 'carbon'],
    ['Arctic/Longyearbyen', '2026-12-22T11:00:00Z', 'carbon'], ['Arctic/Longyearbyen', '2026-06-21T23:00:00Z', 'papel'],
    ['UTC', '2026-12-22T06:50:00Z', 'carbon'], ['UTC', '2026-12-22T07:10:00Z', 'papel'], ['UTC', '2026-12-22T19:50:00Z', 'papel'], ['UTC', '2026-12-22T20:10:00Z', 'carbon']]) {
    const t = await tab({ zone, now: Z(when) });
    await t.go(base + 'bitacora.html', 200);
    const s = await t.ev(STATE);
    ok(`auto · ${zone} · ${when.slice(0, 16)}Z -> ${want}`, looks(s, want) && s.tema === 'auto', { ...s, zone: await t.ev('Intl.DateTimeFormat().resolvedOptions().timeZone') });
    await t.close();
  }
}

async function sunset() {
  for (const [name, reduced, start, from, to] of [['sunset', false, '2026-12-22T15:00:00Z', 'papel', 'carbon'], ['sunset, reduced motion', true, '2026-12-22T15:00:00Z', 'papel', 'carbon'], ['sunrise', false, '2026-12-22T05:00:00Z', 'carbon', 'papel']]) {
    const probe = await tab({ zone: 'Europe/Madrid', now: Z(start) });
    await probe.go(base + 'bitacora.html', 100);
    const next = await probe.ev('CabraTema.proximo().cuando');
    await probe.close();
    const t = await tab({ zone: 'Europe/Madrid', now: next - 7000, reduced, init: "window.__ev=[];document.addEventListener('cabra:tema',e=>__ev.push([e.detail.modo,Date.now(),document.body.className]));document.__v=0;const sv=document.startViewTransition;if(sv)document.startViewTransition=function(f){document.__v++;return sv.call(document,f)};" });
    await t.go(base + 'bitacora.html', 100);
    await t.ev('__ev.length=0');
    const before = await t.ev(STATE);
    await sleep(3500);
    const still = await t.ev(STATE);
    await sleep(6500);
    const after = await t.ev(STATE), evs = await t.ev('__ev'), vt = await t.ev('document.__v');
    ok(`${name}: ${from} before, ${to} after, alone`, looks(before, from) && looks(still, from) && looks(after, to), { before, still, after });
    ok(`${name}: one cabra:tema, within 3 s of the instant, class already changed`, evs.length === 1 && evs[0][0] === to && evs[0][1] >= next && evs[0][1] - next < 3000 && evs[0][2].includes('papel') === (to === 'papel'), { evs, next });
    ok(`${name}: ${reduced ? 'no' : 'one'} cross-fade`, vt === (reduced ? 0 : 1), vt);
    await t.close();
  }
  // asleep through the sunset: the timer did not run; coming back to the tab puts it right
  const t = await tab({ zone: 'Europe/Madrid', now: Z('2026-12-22T12:00:00Z') });
  await t.go(base + 'bitacora.html', 100);
  await t.ev("__salto(8*36e5);document.dispatchEvent(new Event('visibilitychange'))");
  await sleep(700);
  ok('back to the tab after sunset -> carbon', looks(await t.ev(STATE), 'carbon'), await t.ev(STATE));
  await t.close();
}

async function choices() {
  const day = { zone: 'Europe/Madrid', now: Z('2026-06-21T12:00:00Z') };
  let t = await tab({ ...day, reduced: true });
  await t.go(base + 'bitacora.html', 200);
  for (const m of ['carbon', 'noche', 'papel', 'auto']) {
    await t.click('.cab-tema-b');
    await t.click(`[data-tema="${m}"][role]`);
    await t.go(base + 'observaciones.html', 200);
    const s = await t.ev(STATE), look = m === 'auto' ? 'papel' : m;
    ok(`chosen by hand and remembered on another page: ${m}`, looks(s, look) && s.tema === m && s.nv === (m === 'noche' ? 'enabled' : 'disabled'), s);
  }
  await t.close();
  t = await tab({ ...day, store: { 'night-vision': 'enabled' } });
  await t.go(base + 'index.html', 200);
  let s = await t.ev(STATE);
  ok('who already had night keeps it', looks(s, 'noche') && s.tema === 'noche', s);
  await t.close();
  t = await tab({ ...day, reduced: true, store: { 'cabra-tema': 'carbon', 'night-vision': 'enabled' } });
  await t.go(base + 'index.html', 200);
  await t.ev("localStorage.setItem('night-vision','disabled')");            // what cabraplanes/ writes when its night button is switched off
  await t.go(base + 'index.html', 200);
  s = await t.ev(STATE);
  ok('night switched off in cabraplanes/ -> back to the previous choice', looks(s, 'carbon') && s.tema === 'carbon', s);
  await t.close();
  t = await tab({ ...day, init: "Object.defineProperty(window,'localStorage',{get(){throw new Error('blocked')}});" });
  await t.go(base + 'bitacora.html', 200);
  await t.ev("CabraTema.elegir('carbon')"); await sleep(700);
  ok('storage blocked: works for the visit, no exception', await t.ev("document.documentElement.dataset.modo") === 'carbon' && !t.errors.length, t.errors);
  await t.close();
}

// Two choices in the same instant, with cross-fades: the callback of the first one runs after the second and must not win
async function race() {
  const t = await tab({ zone: 'Europe/Madrid', now: Z('2026-06-21T12:00:00Z'), store: { 'cabra-tema': 'carbon' } });
  await t.go(base + 'bitacora.html', 300);
  await t.ev("CabraTema.elegir('papel');CabraTema.elegir('carbon')"); await sleep(1500);
  let s = await t.ev(STATE);
  ok('two quick choices (there and back): the last one is seen', looks(s, 'carbon') && s.tema === 'carbon', s);
  await t.ev("CabraTema.elegir('papel');setTimeout(()=>CabraTema.elegir('noche'),60)"); await sleep(1800);
  s = await t.ev(STATE);
  ok('a choice during a cross-fade: the last one is seen, nothing left behind, no error', looks(s, 'noche') && !await t.ev("document.documentElement.classList.contains('vt-tema')") && !t.errors.length, { s, e: t.errors });
  await t.close();
}

async function menu() {
  for (const [page, zone, now, text] of [['index.html', 'Europe/Madrid', '2026-12-22T12:00:00Z', /^Automático · carbón a las 17:5[0-3]$/], ['en.html', 'Asia/Calcutta', '2026-12-22T18:00:00Z', /^Automatic · paper at 06:1[1-3]$/],
    ['index.html', 'Arctic/Longyearbyen', '2026-12-22T12:00:00Z', /^Automático · papel el 1[45] feb$/], ['index.html', 'UTC', '2026-12-22T12:00:00Z', /^Automático · carbón a las 20:00$/]]) {
    const t = await tab({ zone, now: Z(now), reduced: true });
    await t.go(base + page, 200);
    await t.click('.cab-tema-b');
    const got = await t.ev("document.querySelector('[data-tema=auto][role]').textContent.trim().replace(/\\s+/g,' ')");
    ok(`menu text ${page} ${zone}: ${got}`, text.test(got), got);
    await t.close();
  }
  for (const w of [1440, 390, 360, 320]) {
    const t = await tab({ zone: 'Europe/Madrid', now: Z('2026-12-22T12:00:00Z'), reduced: true, w });
    await t.go(base + 'index.html', 200);
    await t.ev("document.querySelector('.cab-tema-b').focus()");
    await t.key('Enter');
    const g = await t.ev(`(() => { const m = document.querySelector('.cab-tema-m'), r = m.getBoundingClientRect(), it = [...m.querySelectorAll('[role=menuitemradio]')];
      return { open: !m.hidden && document.querySelector('.cab-tema-b').getAttribute('aria-expanded') === 'true', focus: document.activeElement.dataset.tema, in: r.left >= document.querySelector('.hoja-in').getBoundingClientRect().left && r.right <= innerWidth && it.every(i => i.scrollWidth <= i.clientWidth), h: Math.min(...it.map(i => i.getBoundingClientRect().height)),
        top: it.every(i => { const q = i.getBoundingClientRect(); return i.contains(document.elementFromPoint(q.x + q.width / 2, q.y + q.height / 2)); }), over: document.documentElement.scrollWidth - innerWidth, font: Math.min(...[...m.querySelectorAll('b,small')].map(e => parseFloat(getComputedStyle(e).fontSize))),
        checked: it.filter(i => i.getAttribute('aria-checked') === 'true').map(i => i.dataset.tema).join() }; })()`);
    ok(`menu @${w}: opens with the keyboard, on screen, on top, items >= 44 px, text >= 13 px`, g.open && g.focus === 'auto' && g.checked === 'auto' && g.in && g.top && g.h >= 44 && g.font >= 13 && g.over <= 0, g);
    await t.key('ArrowDown'); await t.key('ArrowDown');
    const f = await t.ev('document.activeElement.dataset.tema');
    await t.key('Escape');
    const e = await t.ev("[document.querySelector('.cab-tema-m').hidden, document.activeElement.className]");
    await t.key('Enter'); await t.key('End'); await t.key('Enter'); await sleep(150);
    const s = await t.ev(STATE);
    ok(`menu @${w}: arrows, Escape gives the focus back, Enter chooses`, f === 'carbon' && e[0] && /cab-tema-b/.test(e[1]) && looks(s, 'noche'), { f, e, s });
    await t.close();
  }
}

// No flash: with tema.js 1.2 s late (the empty body would be painted meanwhile) every frame that has a <body> must already have the right mode
async function flash() {
  for (const [name, store, want] of [['paper', { 'cabra-tema': 'papel' }, 'papel'], ['night', { 'night-vision': 'enabled' }, 'noche']]) {
    const t = await tab({ delay: 1200, store, init: "window.__f=[];(function f(){if(document.body)__f.push(document.body.classList.contains('papel')?'papel':document.body.classList.contains('night-vision')?'noche':'carbon');requestAnimationFrame(f)})();" });
    await t.go(base + 'index.html', 300);
    const f = await t.ev('__f'), fp = await t.ev("performance.getEntriesByName('first-paint')[0]?.startTime");
    ok(`no flash (${name}): ${f.length} frames with <body>, first paint at ${Math.round(fp)} ms, all in ${want}`, f.length > 5 && fp > 1000 && f.every(x => x === want), { frames: f.length, wrong: f.filter(x => x !== want).length, fp });
    await t.close();
  }
}

async function everyPage() {
  const pages = readdirSync(ROOT).filter(f => f.endsWith('.html') && /<header id="navbar"/.test(readFileSync(join(ROOT, f), 'utf8')));
  let bad = [], todo = [...pages];
  await Promise.all([0, 1, 2].map(async () => {
    for (let p; (p = todo.shift());) {
      const t = await tab({ zone: 'Europe/Madrid', now: Z('2026-06-21T12:00:00Z'), reduced: true });
      await t.go(base + p, 200);
      await t.click('.cab-tema-b');             // the open menu must be above the inside of every tool
      if (!await t.ev(`[...document.querySelectorAll('.cab-tema-m [data-tema]')].every(i => { const q = i.getBoundingClientRect(); return i.contains(document.elementFromPoint(q.x + 20, q.y + q.height / 2)); })`)) bad.push([p, 'menu covered']);
      for (const m of ['auto', 'carbon', 'noche', 'papel']) {
        await t.ev(`document.querySelector('.cab-tema-m [data-tema="${m}"]').click()`);
        const s = await t.ev(STATE);
        if (!looks(s, m === 'auto' ? 'papel' : m) || s.tema !== m) bad.push([p, m, s]);
      }
      if (await t.ev("document.head.querySelectorAll('script[src*=\"tema.js\"]').length") !== 1 || /getItem\('night-vision'\)/.test(readFileSync(join(ROOT, p), 'utf8'))) bad.push([p, 'script']);
      await t.close();
    }
  }));
  ok(`the four settings on ${pages.length} pages`, pages.length > 50 && !bad.length, bad.slice(0, 4));
}

const MUTATIONS = [
  { name: 'the zone table is not used', file: /tema\.js/, edit: s => s.replace('if (t[j].slice(0, n) ===', 'if (0 && t[j].slice(0, n) ==='), run: zones },
  { name: 'the longitude changes sign', file: /tema\.js/, edit: s => s.replace('/ 4 + lon - 180', '/ 4 - lon - 180'), run: zones },
  { name: 'no timer', file: /tema\.js/, edit: s => s.replace('timer = setTimeout(', '(function () {})('), run: sunset },
  { name: 'the tab is not looked at again', file: /tema\.js/, edit: s => s.replace("'visibilitychange'", "'nothing'"), run: sunset },
  { name: "'night-vision' is not written", file: /tema\.js/, edit: s => s.replace("set('night-vision', c", "set('nv', c"), run: choices },
  { name: 'the cross-fade applies what was chosen when it was asked for', file: /tema\.js/, edit: s => s.replace('D.startViewTransition(now)', 'D.startViewTransition(apply.bind(null, choice(), mode))'), run: race },
  { name: 'no keyboard in the menu', file: /atlas2\.js/, edit: s => s.replace("menu.addEventListener('keydown'", "menu.addEventListener('nothing'"), run: menu },
  { name: 'tema.js at the top of <body> instead of <head>', file: /\.html$/, edit: s => { const g = /<script src="\/?atlas\/tema\.js[^"]*"><\/script>/.exec(s)[0]; return s.replace(g, '').replace('<body>', '<body>' + g); }, run: flash },
];
let code = 0;
try {
  if (a.includes('--mutar')) {
    for (const m of MUTATIONS) {
      mutation = m; results = [];
      await m.run();
      const red = results.filter(r => !r[1]);
      console.log(`${red.length ? 'RED, as it should' : 'NOT DETECTED     '}  ${m.name}  (${red.length} of ${results.length} fail${red.length ? ': ' + red[0][0] : ''})`);
      if (!red.length) code = 1;
    }
  } else {
    for (const f of [zones, sunset, choices, race, menu, flash, ...(a.includes('--rapido') ? [] : [everyPage])]) await f();
    const bad = results.filter(r => !r[1]).length;
    console.log(`${results.length} checks, ${bad} failed`);
    code = bad ? 1 : 0;
  }
} catch (e) { console.error('the battery itself failed:', e); code = 2; }
await chrome.close();
process.exit(code);
