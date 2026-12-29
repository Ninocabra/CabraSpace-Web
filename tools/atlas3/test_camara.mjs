// test_camara.mjs - the all-sky camera of Astro Forecast: the photo, its age and what is said when there is none.
//   node tools/atlas3/test_camara.mjs --base http://localhost:8820/
// Everything that comes from raw.githubusercontent.com is answered here (nothing is asked of the camera); only noche.json is the real one, because
// the panel needs it whole to be drawn. Exit code 1 if anything fails.
import { readFileSync } from 'node:fs';
import { launch, sleep } from './navegador.mjs';

const base = process.argv[process.argv.indexOf('--base') + 1];
if (!/^https?:/.test(base || '')) { console.error('usage: test_camara.mjs --base <url>'); process.exit(2); }
const DATOS = 'https://raw.githubusercontent.com/Ninocabra/CabraSpace-AstroWeather-Data/';
const NOCHE = JSON.stringify({ ...await (await fetch(DATOS + 'main/noche.json')).json(), sensores: null });      // its sensors would decide the cases
const JPG = readFileSync(new URL('../../img/astroweather-milkyway.png', import.meta.url));      // any image: the page does not look inside
const MIN = 60000, T0 = Date.now(), iso = ms => new Date(ms).toISOString().slice(0, 19) + '+00:00';
const nombre = ms => 'camara_' + iso(ms).slice(0, 19).replace(/[-:]/g, '') + 'Z.jpg', hora = ms => iso(ms).slice(11, 16);

let mal = 0;
const ok = (c, t, extra = '') => { if (!c) mal++; console.log((c ? 'ok    ' : 'FALLO ') + t + (c ? '' : '  -> ' + JSON.stringify(extra))); };
const indice = (tomada, leida = tomada + 20000) => ({ foto: nombre(tomada), tomada_utc: iso(tomada), leida_utc: iso(leida) });

const B = await launch();
/* m: {camara: index or null, fotos: false = 404, ahora: sensors, noche: false = 404}. It can be changed with the page open. */
async function abrir(m, page = 'astroforecast.html') {
  const t = await B.tab({ w: 1440, h: 900 }), pedidas = [];
  await t.S('Fetch.enable', { patterns: [{ urlPattern: 'https://raw.githubusercontent.com/*' }] });
  t.on(d => {
    if (d.method === 'Network.requestWillBeSent') pedidas.push(d.params.request.url);
    if (d.method !== 'Fetch.requestPaused') return;
    const u = d.params.request.url.split('?')[0].slice(DATOS.length);
    const r = u === 'main/noche.json' ? m.noche !== false && NOCHE
      : u === 'main/ahora.json' ? m.ahora && JSON.stringify({ sensores: m.ahora })
      : u === 'camara/camara.json' ? m.camara && (typeof m.camara === 'string' ? m.camara : JSON.stringify(m.camara))
      : u.startsWith('camara/') ? m.fotos !== false && JPG : null;
    t.S('Fetch.fulfillRequest', {
      requestId: d.params.requestId, responseCode: r ? 200 : 404, body: Buffer.from(r || 'no').toString('base64'),
      responseHeaders: [{ name: 'Access-Control-Allow-Origin', value: '*' }, { name: 'Content-Type', value: u.endsWith('.jpg') ? 'image/png' : 'text/plain' }],
    }).catch(() => {});
  });
  const mira = () => t.ev(`(()=>{const i=document.querySelector('#aw-allsky'),h=document.querySelector('#aw-cam-hora'),c=document.querySelector('.aw-eye .aw-caida');
    return {src:(i.getAttribute('src')||'').split('/').pop(),ve:getComputedStyle(i).visibility==='visible'&&i.complete&&i.naturalWidth>0,
      rot:h.textContent,alerta:h.classList.contains('alerta'),aviso:c?c.textContent:''}})()`);
  const vuelve = async () => { await t.ev("document.dispatchEvent(new Event('visibilitychange'))"); await sleep(500); return mira(); };
  await t.go(base + page, 300);
  for (let i = 0; i < 60; i++) { if (await t.ev("!!document.querySelector('#aw-cam-hora') && (document.querySelector('#aw-cam-hora').textContent!=='' || !!document.querySelector('.aw-eye .aw-caida'))")) break; await sleep(100); }
  return { t, m, pedidas, mira, vuelve };
}
async function caso(titulo, m, espera, page) {
  const p = await abrir(m, page), v = await p.mira();
  for (const [k, x] of Object.entries(espera)) ok(x instanceof RegExp ? x.test(v[k]) : v[k] === x, `${titulo}: ${k}`, v);
  ok(!p.t.errors.length, `${titulo}: no errors`, p.t.errors);
  return p;
}
const hace = min => T0 - min * MIN;
const reciente = { leido_utc: iso(hace(1)), allsky_utc: null };

try {
  let p = await caso('fresh', { camara: indice(hace(12)) }, { ve: true, src: nombre(hace(12)), rot: new RegExp(`^Foto de las ${hora(hace(12))} UTC · hace 1[23] min$`), alerta: false, aviso: '' });
  ok(!p.pedidas.some(u => /weserv|astrocamp\.es/.test(u)), 'fresh: neither the camera nor a middleman is asked', p.pedidas);
  await p.t.close();
  await (await caso('usual delay', { camara: indice(hace(95)) }, { ve: true, rot: /hace 9[56] min$/, alerta: false })).t.close();
  await (await caso('late', { camara: indice(hace(150)) }, { ve: true, rot: /hace 2 h 3[01] min · no ha llegado otra/, alerta: true })).t.close();
  await (await caso('frozen', { camara: indice(hace(40), hace(5)) }, { ve: true, rot: /hace 4[01] min · la cámara no da otra/, alerta: true })).t.close();
  await (await caso('mute', { camara: indice(hace(40)), ahora: reciente }, { ve: true, rot: /la cámara no ha contestado después/, alerta: true })).t.close();
  await (await caso('frozen and then mute', { camara: indice(hace(60), hace(30)), ahora: reciente }, { rot: /la cámara no ha contestado después/, alerta: true })).t.close();
  await (await caso('mute before the photo', { camara: indice(hace(5)), ahora: { leido_utc: iso(hace(30)), allsky_utc: null } }, { ve: true, rot: /hace [56] min$/, alerta: false })).t.close();
  p = await caso('withdrawn', { camara: indice(hace(400)) }, { ve: false, rot: '', aviso: new RegExp(`^No hay foto reciente de la cámara\\. La última es del \\d+ de [a-z]+ a las ${hora(hace(400))} UTC\\.$`) });
  ok(!p.pedidas.some(u => u.includes('camara_')), 'withdrawn: the old photo is not even downloaded');
  await p.t.close();
  for (const [n, c] of [['no index', null], ['broken index', '{'], ['index with another file', { ...indice(hace(5)), foto: '../main/x.jpg' }], ['index without time', { ...indice(hace(5)), tomada_utc: null }]]) {
    p = await caso(n, { camara: c }, { ve: false, rot: '', aviso: 'Ahora mismo no llega la foto de la cámara.' });
    ok(!p.pedidas.some(u => /x\.jpg|camara_/.test(u)), `${n}: no photo is asked for`, p.pedidas);
    await p.t.close();
  }
  await (await caso('photo missing', { camara: indice(hace(5)), fotos: false }, { ve: false, rot: '', aviso: 'Ahora mismo no llega la foto de la cámara.' })).t.close();
  await (await caso('no forecast', { camara: indice(hace(5)), noche: false }, { ve: true, rot: /hace [56] min$/ })).t.close();

  // with the page open
  p = await abrir({ camara: indice(hace(40), hace(5)) });
  p.m.camara = indice(hace(40));
  let z = await p.vuelve();
  ok(z.alerta && /no da otra/.test(z.rot), 'open: an old index of the same photo does not turn the warning off', z);
  await p.t.close();
  p = await abrir({ camara: indice(hace(50)) });
  p.m.camara = indice(hace(20)); p.m.fotos = false;
  let v = await p.vuelve();
  ok(v.ve && v.src === nombre(hace(50)) && v.rot.includes(hora(hace(50))), 'open: if the new photo fails, the old one stays with ITS time', v);
  p.m.fotos = true; v = await p.vuelve();
  ok(v.ve && v.src === nombre(hace(20)) && v.rot.includes(hora(hace(20))), 'open: the new photo and its time change together', v);
  p.m.camara = indice(hace(50)); p.pedidas.length = 0; v = await p.vuelve();
  ok(v.src === nombre(hace(20)) && v.rot.includes(hora(hace(20))) && !p.pedidas.some(u => u.includes('camara_')), 'open: an old index of some cache does not take it back', v);
  p.m.camara = null;
  await p.t.ev('{const D=Date,s=130*60000;window.Date=class extends D{constructor(...a){a.length?super(...a):super(D.now()+s)}static now(){return D.now()+s}}}');
  v = await p.vuelve();
  ok(v.ve && v.alerta && /hace 2 h 3[01] min · no ha llegado otra/.test(v.rot), 'open: with nothing new the age keeps running', v);
  await p.t.ev('{const D=Date,s=240*60000;window.Date=class extends D{constructor(...a){a.length?super(...a):super(D.now()+s)}static now(){return D.now()+s}}}');
  v = await p.vuelve();
  ok(!v.ve && !v.rot && /^No hay foto reciente/.test(v.aviso), 'open: and after six hours it is taken down', v);
  await p.t.ev('window.Date=Object.getPrototypeOf(Object.getPrototypeOf(Date))');
  p.m.camara = indice(hace(1)); v = await p.vuelve();
  ok(v.ve && !v.aviso && !v.alerta && v.src === nombre(hace(1)), 'open: it comes back by itself', v);
  await p.t.close();

  const en = 'astroforecast-en.html';
  await (await caso('en fresh', { camara: indice(hace(12)) }, { ve: true, rot: /^Photo from \d\d:\d\d UTC · 1[23] min ago$/, alerta: false }, en)).t.close();
  await (await caso('en mute', { camara: indice(hace(40)), ahora: reciente }, { rot: /^Photo from .* ago · the camera has not answered since$/, alerta: true }, en)).t.close();
  await (await caso('en withdrawn', { camara: indice(hace(400)) }, { ve: false, aviso: /^There is no recent photo from the camera\. The last one is from \d+ [A-Z][a-z]+ at \d\d:\d\d UTC\.$/ }, en)).t.close();
} catch (e) { mal++; console.log('FALLO ' + e.stack); } finally { await B.close(); }
console.log(mal ? `${mal} FAIL ` : 'ALL OK');
process.exit(mal ? 1 : 0);
