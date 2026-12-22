// contraste.mjs - WCAG contrast of every page in one mode, over the COMPUTED colours (Chrome). Server running first.
//   node tools/atlas3/contraste.mjs --base http://localhost:8811/ [--modo papel|carbon|noche] [--only a.html,b.html] [--w 1440]
//        [--css "body.papel{--t3:#999}"]   (a deliberate break: control in red)
// Text: 4.5:1, or 3:1 if large (>= 24 px, or >= 18.66 px bold). Icons (svg strokes and fills with currentColor): 3:1.
// The background is composed from the ancestors' background-color (with alpha and opacity). Not judged, only counted: text over an image or a
// gradient, disabled controls, text hidden from everybody (aria-hidden decoration). Exit 0 = nothing below its limit.
import { readdirSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { launch } from './navegador.mjs';

const a = process.argv.slice(2), opt = (k, d) => { const i = a.indexOf('--' + k); return i < 0 ? d : a[i + 1]; };
const base = opt('base', 'http://localhost:8811/'), mode = opt('modo', 'papel'), w = +opt('w', 1440), css = opt('css', '');
const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const pages = opt('only') ? opt('only').split(',')
  : readdirSync(ROOT).filter(f => f.endsWith('.html') && /<header id="navbar"/.test(readFileSync(join(ROOT, f), 'utf8')));

// Same in carbon before the paper existed, and inside the carbon island: not this mode's business. Listed so that anything new stands out.
const KNOWN = [/span\.piw-drop-icon$/];

const PROBE = `(() => {
  const cv = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  const rgba = c => { cv.clearRect(0, 0, 1, 1); cv.fillStyle = '#000'; cv.fillStyle = c; cv.fillRect(0, 0, 1, 1); const d = cv.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255]; };
  const over = (f, b) => [0, 1, 2].map(i => f[i] * f[3] + b[i] * (1 - f[3]));
  const lum = c => { const v = c.map(x => { x /= 255; return x <= .04045 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4; }); return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]; };
  const ratio = (p, q) => { const [x, y] = [lum(p), lum(q)].sort((m, n) => n - m); return (x + .05) / (y + .05); };
  const back = el => {                     // composed background, or null over an image / gradient
    const layers = [];
    for (let e = el; e; e = e.parentElement) {
      const s = getComputedStyle(e);
      if (s.backgroundImage !== 'none' && !e.matches('body, html')) return null;
      const f = getComputedStyle(e, '::before');        // the golden fill of the buttons is a ::before drawn over the whole box
      if (f.content !== 'none' && f.position === 'absolute' && f.transform !== 'matrix(0, 0, 0, 1, 0, 0)' && parseFloat(f.width) >= e.clientWidth && parseFloat(f.height) >= e.clientHeight) {
        const k = rgba(f.backgroundColor); k[3] *= +f.opacity;
        if (f.webkitMaskImage === 'none' && k[3] > 0) { layers.push(k); if (k[3] >= .999) break; }
      }
      const c = rgba(s.backgroundColor);
      if (c[3] > 0) layers.push(c);
      if (c[3] >= .999) break;
      if (s.position === 'absolute' && e.parentElement && e.parentElement.querySelector(':scope > img, :scope > video, :scope > picture, :scope > canvas')) return null;
    }
    let b = [255, 255, 255];
    for (const c of layers.reverse()) b = over(c, b);
    return b;
  };
  const alpha = el => { let o = 1; for (let e = el; e; e = e.parentElement) o *= +getComputedStyle(e).opacity; return o; };
  const name = e => (e.closest('[id]') && e.closest('[id]') !== e ? '#' + e.closest('[id]').id + ' ' : '') + e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + (typeof e.className === 'string' && e.className ? '.' + e.className.trim().split(/\\s+/).join('.') : '');
  const out = { text: 0, icons: 0, skipped: 0, bad: {}, min: 99 };
  const judge = (el, col, limit, kind, sample) => {
    const b = back(el);
    if (!b) { out.skipped++; return; }
    const c = rgba(col); if (!c[3]) return;           // transparent on purpose (a date repeated in the logbook)
    c[3] *= alpha(el);
    const r = ratio(over(c, b), b);
    out[kind]++;
    out.min = Math.min(out.min, r);
    if (r < limit) { const k = kind + ' ' + name(el); if (!out.bad[k] || out.bad[k].r > r) out.bad[k] = { r: +r.toFixed(2), limit, col, bg: b.map(Math.round).join(','), sample: sample.slice(0, 40), n: (out.bad[k]?.n || 0) + 1 }; else out.bad[k].n++; }
  };
  const seen = e => e.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true }) && e.getBoundingClientRect().width > 1;
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n; (n = w.nextNode());) {
    const e = n.parentElement;
    if (!n.nodeValue.trim() || e.closest('script,style,noscript,template,svg,[aria-hidden="true"],:disabled,.sr') || !seen(e)) continue;
    const s = getComputedStyle(e), px = parseFloat(s.fontSize);
    judge(e, s.color, px >= 24 || (px >= 18.66 && +s.fontWeight >= 700) ? 3 : 4.5, 'text', n.nodeValue.trim());
  }
  for (const g of document.querySelectorAll('a svg, button svg')) {
    if (g.closest(':disabled') || !seen(g)) continue;
    judge(g, getComputedStyle(g).color, 3, 'icons', '');
  }
  return out;
})()`;

const c = await launch(), todo = [...pages], all = {};
let tot = { text: 0, icons: 0, skipped: 0 }, min = 99;
await Promise.all([0, 1, 2].map(async () => {
  for (let p; (p = todo.shift());) {
    const t = await c.tab({ w, h: 900, store: mode === 'noche' ? { 'night-vision': 'enabled' } : { 'cabra-tema': mode } });
    await t.go(base + p, 1800);
    if (css) await t.ev(`{const s=document.createElement('style');s.textContent=${JSON.stringify(css)};document.head.append(s)}`);
    const r = await t.ev(PROBE), got = await t.ev('document.documentElement.dataset.modo');
    if (got !== mode) throw new Error(`${p}: in mode ${got}, not ${mode}`);
    for (const k in tot) tot[k] += r[k];
    min = Math.min(min, r.min);
    for (const [k, v] of Object.entries(r.bad)) (all[k] ||= { ...v, pages: [] }).pages.push(p);
    await t.close();
  }
}));
await c.close();
for (const [k, v] of Object.entries(all).sort((x, y) => x[1].r - y[1].r)) console.log(`${KNOWN.some(x => x.test(k)) ? '[known] ' : ''}${v.r}:1 (<${v.limit})  ${k}  ${v.col} on ${v.bg}  «${v.sample}»  x${v.n} · ${v.pages.length} pages, e.g. ${v.pages[0]}`);
const fresh = Object.keys(all).filter(k => !KNOWN.some(x => x.test(k))).length;
console.log(`${mode} @${w}: ${pages.length} pages, ${tot.text} texts and ${tot.icons} icons judged, ${tot.skipped} over an image or gradient; minimum ${min.toFixed(2)}:1; ${fresh} kinds below their limit, ${Object.keys(all).length - fresh} known`);
process.exit(fresh ? 1 : 0);
