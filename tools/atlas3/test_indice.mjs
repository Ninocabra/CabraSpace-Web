// Batería del índice de materias (atlas/pieza-buscador-motor.js) en Node, sin navegador ni dependencias, con los datos reales del repo.
//   node tools/atlas3/test_indice.mjs            la batería (código 1 si algo falla)
//   node tools/atlas3/test_indice.mjs --mutar    control en rojo: rompe el motor de varias maneras; cada mutación TIENE que hacer fallar la batería
// Antes: python tools/build_atlas.py (escribe atlas/indice-es.json y -en.json).
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const read = f => readFileSync(join(ROOT, f), 'utf8'), json = f => JSON.parse(read(f));
const SRC = read('atlas/pieza-buscador-motor.js');
const LIVE = { eq: json('equipamiento.json'), so: json('novedades.json'), cu: json('youtube_courses.json'), cb: json('fragments_data.json') };
const STATIC = { es: json('atlas/indice-es.json'), en: json('atlas/indice-en.json') };
const load = src => { const module = { exports: {} }; new Function('module', 'self', src)(module, {}); return module.exports; };

// [query, section of the first result, title of the first result]. Live catalogues change every day: there the title is a pattern that any
// right answer meets, never one piece of news.
const Q = {
  es: [
    ['M82', 'la', /^M82, la galaxia del Cigarro$/], ['M 82', 'la', /^M82,/], ['m-82', 'la', /^M82,/], ['cigarro', 'la', /^M82,/],
    ['PK164', 'la', /^PK 164\+31\.1/], ['pk 164', 'la', /^PK 164/], ['PK 164+31.1', 'la', /^PK 164/], ['lince', 'la', /^PK 164/], ['osa mayor', 'la', /^M82,/],
    ['WASP 52', 'la', /WASP-52 b/], ['wasp52', 'la', /WASP-52 b/], ['qatar-1', 'la', /Qatar-1 b/], ['tres 3', 'la', /TrES-3 b/],
    ['eclipse', 'la', /eclipse/i], ['mirador cabrero', 'la', /eclipse/i], ['exoplanetas', 'la', /./], ['ECLÍPSE', 'la', /eclipse/i],
    ['cabraplanes', 'he', /^CabraPlanes$/], ['astro forecast', 'he', /^Astro Forecast$/], ['contaminacion', 'he', /^Contaminación lumínica$/], ['CabraSolar', 'he', /^CabraSolar$/],
    ['fielddepth', 'sc', /^FieldDepth3D$/], ['instalar scripts', 'sc', /^Cómo instalar/], ['stellarchemistry', 'sc', /^StellarChemistry$/],
    ['hubble', 'fo', /Hubble/], ['paleta foraxx', 'fo', /^Paleta Dinámica Foraxx$/], ['mascara rojo', 'fo', /^Máscara: Rojo Estándar$/], ['Hα rojo', 'fo', /H-alpha al Canal Rojo/],
    ['ha rojo', 'fo', /H-alpha al Canal Rojo/], ['Ha rojo', 'fo', /H-alpha al Canal Rojo/], ['h-alfa rojo', 'fo', /H-alpha al Canal Rojo/], ['OIII azul', 'fo', /OIII al Canal Azul/], ['O III azul', 'fo', /OIII al Canal Azul/],
    ['pixeles calientes', 'fo', /Píxeles Calientes/], ['arcsinh', 'fo', /Arcsinh/],
    ['estrelas magentas', 'fo', /Estrellas Magentas/], ['cigaro', 'la', /^M82,/], ['pixelmth', 'he', /^PixelMath-teca$/], ['exoplanteas', 'la', /./],   // one slip
    ['filtros anticontaminacion', 'gu', /Filtros Anticontaminación/], ['adam block', 'cu', /./], ['svbony', 'eq', /svbony/i], ['vaonis', 'la', /eclipse/i], ['horizonte cosmologico', 'cb', /horizonte cosmol/i],
  ],
  en: [
    ['cigar galaxy', 'la', /^M82, the Cigar Galaxy$/], ['M 82', 'la', /^M82,/], ['lynx', 'la', /^PK 164/], ['transit qatar 3', 'la', /Qatar-3 b/],
    ['light pollution', 'he', /^Light pollution$/], ['install scripts', 'sc', /^How to install/], ['hot pixels', 'fo', /Hot Pixel/i], ['red masks', 'fo', /Mask.*Red|Red.*Mask/i],
    ['foraxx', 'fo', /Foraxx/], ['cosmological horizon', 'cb', /cosmological horizon/i], ['eclispe', 'la', /eclipse/i],
  ],
};

function bateria(src, verbose) {
  let M, bad = [], worst = 0;
  const ok = (c, m) => { if (!c) bad.push(m); };
  try { M = load(src); } catch (e) { return { bad: ['no carga: ' + e.message], n: 0 }; }
  let n = 0;
  for (const en of [false, true]) {
    const L = en ? 'en' : 'es', I = M.crea(en);
    I.estatico(STATIC[L]);
    for (const s in LIVE) I.vivo(s, LIVE[s]);
    I.vocab();
    for (const [q, sec, tit] of Q[L]) {
      const R = I.busca(q), d = R.G[0] && R.G[0].L[0]; n++;
      ok(d && d.s === sec && tit.test(d.t), `${L} «${q}»: esperaba ${sec} ${tit}, sale ${d ? d.s + ' «' + d.t + '»' : 'nada'}`);
    }
    // the count of each catalogue is exactly what its page will list (same function its filter calls)
    const forms = STATIC[L].docs.filter(d => d.s === 'fo').map(d => ({ name: d.t, category: d.z, description: d.x }));
    const seen = new Set(), frags = Object.entries(LIVE.cb.groups).flatMap(([grupo, l]) => l.map(f => ({ ...f, grupo })))
      .filter(f => { const k = f.file + '_' + f.time + '_' + f.speaker; return !seen.has(k) && seen.add(k); });
    const lists = { eq: LIVE.eq, so: LIVE.so, cu: LIVE.cu, cb: frags, fo: forms };
    for (const q of ['filtro', 'filter', 'gaia', 'M31', 'Ha', 'camara', 'máscaras', 'adam block', 'agujero negro', 'episodio 584', 'sii oiii']) {
      const R = I.busca(q), eff = R.de ? R.q : q;
      for (const s in lists) {
        const g = R.G.find(x => x.s === s), a = g ? g.n : 0, b = lists[s].filter(I.filtro(s, eff)).length; n++;
        ok(a === b, `${L} «${q}» en ${s}: el índice dice ${a} y la lista enseñaría ${b}`);
      }
    }
    // order and rules
    const news = I.busca('telescop').G.find(g => g.s === 'eq').L, r = [/(^|[^a-z0-9])telescop/]; n++;
    const tit = news.filter(d => r[0].test(d.ft));
    ok(news.slice(0, tit.length).every(d => r[0].test(d.ft)), L + ': en las noticias, el título va antes que el texto');
    ok(tit.every((d, i) => !i || tit[i - 1].d >= d.d), L + ': en las noticias, lo reciente va antes');
    const gs = I.busca('eclipse').G; n++;
    ok(gs.findIndex(g => g.s === 'la') < gs.findIndex(g => g.s === 'eq' || g.s === 'so'), L + ': láminas antes que noticias');
    for (const q of ['constructor', 'valueof', 'hasownproperty']) { n++; let e = ''; try { I.busca(q); I.filtro('eq', q)({ title_es: q }); } catch (x) { e = x.message; } ok(!e, `${L} «${q}»: ${e}`); }
    for (const q of ['polvo', 'dust', 'vaonis', 'gaia', 'pixinsight', 'filtro']) { const g = I.busca(q).G.map(x => x.s === 'so' || x.s === 'eq'); n++; ok(!g.some((x, i) => x && g.slice(i).includes(false)), `${L} «${q}»: las noticias no van al final`); }
    for (const [a, b] of [['M 31', 'M31'], ['O III', 'OIII'], ['ha', 'Hα'], ['H-alpha', 'Ha'], ['nébula', 'nebula']]) { n++; ok(I.busca(a).total === I.busca(b).total && I.busca(a).total, `${L}: «${a}» y «${b}» no dan lo mismo`); }
    for (const d of I.docs) if (d.t.length !== d.ft.length || d.x.length !== d.fx.length) { ok(false, 'el texto plegado cambia de largo: ' + d.t); break; }
    const nada = I.busca('zzxqwk'); n++;
    ok(!nada.total && nada.otras.length && I.busca(nada.otras[0][0]).total > 0, L + ': sin resultados hay que ofrecer una materia que sí los tenga');
    ok(I.busca('eclipse zzxqwk').otras.some(o => o[0] === 'eclipse'), L + ': dos palabras sin cruce: se ofrece la que sí está');
    ok(!I.busca('').total && !I.busca('a').total && !I.busca('  ').total, L + ': vacío o una letra no buscan');
    ok(!I.busca('zzxqwk eclipse').total, L + ': varias palabras es Y, no O');
    for (const q of ['(', '[a', '\\', '*', '+?', '<b>', 'x'.repeat(5000), 'a '.repeat(3000)]) { try { I.busca(q); } catch (e) { ok(false, 'revienta con ' + q.slice(0, 9)); } }
    ok(I.busca('eclispe').de === 'eclispe', L + ': la errata se dice');
    ok(!I.busca('M82').G[0].L.some(d => /WASP|Qatar/.test(d.t)), L + ': M82 no trae otras láminas');
    for (const s of STATIC[L].sug) { n++; ok(I.busca(s).G.length >= 3, `${L}: la materia sugerida «${s}» lleva a menos de tres secciones`); }
    ok(I.materias('eq', 8).length >= 6 && I.materias('cb', 8).length >= 6 && I.materias('fo', 8).length >= 5, L + ': materias por sección');
    // time per keystroke with everything loaded, worst of every prefix of these
    const T = [];
    for (const q of ['deconvolucion estrellas', 'nebulosa filtro narrowband', 'decovolucion', 'zzxqwk nada']) for (let i = 1; i <= q.length; i++) { const t = performance.now(); I.busca(q.slice(0, i)); T.push(performance.now() - t); }
    T.sort((a, b) => a - b); worst = Math.max(worst, T.at(-1));
    if (verbose) console.log(`${L}: ${I.docs.length} entradas, ${I.vocab().size} palabras · por tecla: mediana ${T[T.length >> 1].toFixed(1)} ms, peor ${T.at(-1).toFixed(1)} ms · sugeridas: ${STATIC[L].sug.join(', ')}`);
  }
  return { bad, n, worst };
}

if (process.argv.includes('--mutar')) {
  const MUT = [
    ['los acentos cuentan', "return c.normalize('NFD').charAt(0);", 'return c;'],
    ['sin M 82 = M82', "return VACIAS.indexOf(a) < 0 ? a + b : m;", 'return m;'],
    ['sin huecos en M82', "b = m[1] + S + m[2]", 'b = m[1] + m[2]'],
    ['Ha como palabra corriente', ".replace(/\\bha\\b/g, 'hα')", ''],
    ['O en vez de Y', '} else return 0;', '} else tit = false;'],
    ['sin erratas', 'if (L < 5 || /\\d/.test(w)) return null;', 'return null;'],
    ['a mitad de palabra', "'(^|[^a-z0-9])')", "'()')"],
    ['el texto pesa como el título', 'return p + (tit ? 100 : 0);', 'return p;'],
    ['noticias sin fecha', '(NEWS[s] ? (B.d > A.d) - (B.d < A.d) : 0)', '0'],
    ['la cuenta incluye la página', "L.filter(function (x) { return !x[1].p; }).length", 'L.length'],
    ['Coffee Break repetido', 'if (!vistos[k])', 'if (true)'],
    ['noticias mezcladas', '(NEWS[a.s] || 0) - (NEWS[b.s] || 0) || ', ''],
  ];
  if (bateria(SRC).bad.length) { console.log('la batería no está en verde sin mutar: el control no vale'); process.exit(1); }
  let vivos = 0;
  for (const [name, a, b] of MUT) {
    if (SRC.split(a).length !== 2) { console.log(`?? ${name}: el texto a mutar no aparece una vez`); vivos++; continue; }
    let r; try { r = bateria(SRC.replace(a, () => b)); } catch (e) { r = { bad: ['excepción: ' + e.message] }; }
    console.log(`${r.bad.length ? 'ROJO ' : 'VIVA '} ${name}: ${r.bad.length} fallos${r.bad[0] ? ' · ' + r.bad[0].slice(0, 130) : ''}`);
    if (!r.bad.length) vivos++;
  }
  console.log(vivos ? `${vivos} mutaciones sin detectar` : `las ${MUT.length} mutaciones hacen fallar la batería`);
  process.exit(vivos ? 1 : 0);
}
const r = bateria(SRC, true);
r.bad.forEach(m => console.log('FALLO ' + m));
if (r.worst > 30) { r.bad.push('lento'); console.log(`FALLO: ${r.worst.toFixed(1)} ms por tecla (tope 30)`); }
console.log(`${r.n} comprobaciones, ${r.bad.length} fallos`);
process.exit(r.bad.length ? 1 : 0);
