#!/usr/bin/env node
// test_union.mjs - where two pieces meet on the same page (Node >= 22, no dependencies, headless Chrome).
//   node tools/atlas3/test_union.mjs --base http://localhost:8820/
// Exit code 0 = everything passes. Every line prints what it measured.
import { launch, sleep } from './navegador.mjs';

const arg = (k, d) => { const i = process.argv.indexOf('--' + k); return i > 0 ? process.argv[i + 1] : d; };
const BASE = arg('base', 'http://localhost:8820/');
let n = 0, bad = 0;
const check = (name, ok, what) => { n++; if (!ok) bad++; console.log(`${ok ? 'ok  ' : 'FAIL'} ${name}: ${typeof what === 'string' ? what : JSON.stringify(what)}`); };

// what the page that arrives looks like when the transition starts to be painted
const SPY = `addEventListener('pagereveal',e=>{window.__r={vt:!!e.viewTransition};if(!e.viewTransition)return;e.viewTransition.ready.then(()=>{
  const p=[...document.querySelectorAll('[style*="view-transition-name"]')][0],c=document.querySelector('.ecl-corona'),m=document.querySelector('main');
  Object.assign(window.__r,{hero:p?p.tagName+' in '+(p.closest('figure')||p.parentElement).className:'',y:Math.round(scrollY),
    corona:c&&Math.round(c.getBoundingClientRect().top),seen:c&&getComputedStyle(c).visibility,main:m&&getComputedStyle(m).animationName});},()=>{window.__r.skipped=true})});`;

const chrome = await launch();
try {
  // 1. from the list to a plate: the photo is paired with its card only if it can already be seen
  // (the flight is on no published plate: its sample takes the place of the plate in the list)
  for (const [page, paired, instead] of [['cielo-m82.html', true], ['cielo-pk164.html', true], ['borrador-m82-vuelo.html', false, 'cielo-m82.html'], ['transito-tres2b-2026-09-06.html', true]]) {
    const t = await chrome.tab({ init: SPY });
    await t.go(BASE + 'observaciones.html');
    if (instead) await t.ev(`document.querySelectorAll('a[data-vt][href="${instead}"]').forEach(a=>{a.href='${page}'})`);
    const sel = `a[data-vt][href="${page}"]`;
    await t.ev(`document.querySelector('${sel}').scrollIntoView({block:'center',behavior:'instant'})`);
    await sleep(500);
    await t.click(sel);
    await sleep(2500);
    const r = await t.ev(`Object.assign({at:location.pathname.split('/').pop()},window.__r)`);
    check(`hero · ${page}`, r.at === page && r.vt && !r.skipped && !!r.hero === paired, r);
    await t.close();
  }

  // 2. back to the eclipse, in totality: the corona stays tied to the window
  {
    const t = await chrome.tab({ init: SPY });
    await t.go(BASE + 'eclipse-2026.html');
    await t.ev(`(()=>{const e=document.querySelector('.ecl');scrollTo({top:(e.getBoundingClientRect().height-innerHeight)*.6,behavior:'instant'})})()`);
    await sleep(2500);
    const before = await t.ev(`getComputedStyle(document.querySelector('.ecl-corona')).visibility`);
    await t.ev(`location.href='bitacora.html'`);
    await sleep(2500);
    await t.ev(`history.back()`);
    await sleep(3000);
    const r = await t.ev(`Object.assign({at:location.pathname.split('/').pop()},window.__r)`);
    check('corona · going back', before === 'visible' && r.at === 'eclipse-2026.html' && r.vt && !r.skipped && r.y > 1000 && r.corona === 0, { before, ...r });
    await t.close();
  }

  // 3. Escape closes only what is on top
  {
    const t = await chrome.tab({ w: 900 });
    await t.go(BASE + 'transito-tres2b-2026-09-06.html');
    const state = `({drawer:!document.getElementById('atlas-drawer').hidden,lupa:!!document.querySelector('dialog.lupa[open]')})`;
    await t.ev(`document.querySelector('.cab-burger').click()`);
    await t.ev(`document.querySelector('a[data-lupa]').click()`);
    await sleep(700);
    const both = await t.ev(state);
    await t.key('Escape'); await sleep(700);
    const one = await t.ev(state);
    await t.key('Escape'); await sleep(300);
    const none = await t.ev(state);
    check('Escape · drawer and lupa', both.drawer && both.lupa && one.drawer && !one.lupa && !none.drawer, { both, one, none });
    await t.close();
  }
} finally { await chrome.close(); }
console.log(`${n} checks, ${bad} failed`);
process.exit(bad ? 1 : 0);
