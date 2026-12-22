/* CabraSpace · Atlas III · índice de materias: el MOTOR (sin DOM). Se descarga al abrir el índice por primera vez (pieza-buscador.js) y se
   prueba en Node (tools/atlas3/test_indice.mjs). Ver atlas/leeme-buscador.md.
   Every word of the query becomes ONE regular expression (rx), used to match, to highlight and to filter the list of each catalogue, so
   the count of the index and the list it leads to can never disagree. */
(function (g) {
  'use strict';
  var ORD = ['la', 'he', 'sc', 'fo', 'gu', 'cu', 'cb', 'so', 'eq'], NEWS = { so: 1, eq: 1 };
  var VACIAS = ' de del la el los las en y a al con por para un una que se su es lo o e the of in and to for with on is an from by '.split(' ');

  // Same length as s.normalize('NFC'): an index in the folded text is an index in the shown text. «Ha» (the filter, not the verb) -> hα.
  function pliega(s) {
    return nfc(s).replace(/\bH[aA](?![\wáéíóúñ])(?!\s+\S+[aiu]d[oa]\b)/g, 'Hα')
      .replace(/[^\x00-\x7f]/g, function (c) { return c.normalize('NFD').charAt(0); }).toLowerCase();
  }
  function nfc(s) { return String(s == null ? '' : s).normalize('NFC'); }

  function palabras(q) {
    var f = pliega(String(q || '').slice(0, 200)).replace(/\bh[\s-]*al(f|ph)a\b/g, 'hα').replace(/\bha\b/g, 'hα')
      .replace(/\b([osnh])[\s-]+(i{2,3})\b/g, '$1$2')
      .replace(/\b([a-z]{1,2})[\s-]+(\d+)/g, function (m, a, b) { return VACIAS.indexOf(a) < 0 ? a + b : m; });   // M 82 -> m82
    var w = (f.match(/[a-z0-9α]+/g) || []).filter(function (x, i, l) { return l.indexOf(x) === i; });
    var u = w.filter(function (x) { return VACIAS.indexOf(x) < 0 && !/^[a-z]$/.test(x); });
    if (!u.length) u = w.filter(function (x) { return x.length > 1; });
    return u.slice(0, 8);
  }

  var RX = Object.create(null);   // not {}: «constructor» is a word too
  function rx(w) {
    if (RX[w]) return RX[w];
    var S = '[^a-z0-9]{0,2}', b = w, m, pl;
    if (w === 'hα') b = 'h(?:α|[^a-z0-9]?al(?:fa|pha)(?![a-z]))';
    else if (/^[osnh]i{2,3}$/.test(w)) b = w[0] + S + w.slice(1);
    else if ((m = /^([a-z]{1,8})(\d.*)$/.exec(w))) b = m[1] + S + m[2];
    else if (w.length > 4 && /s$/.test(w)) {                               // plural: the singular too, as a whole word
      pl = /ies$/.test(w) ? w.slice(0, -3) + 'y' : /[lnrdz]es$/.test(w) ? w.slice(0, -2) : w.slice(0, -1);
      b = '(?:' + w + '|' + pl + '(?![a-z0-9]))';
    }
    return (RX[w] = new RegExp((/^\d/.test(w) ? '(^|[^0-9])' : '(^|[^a-z0-9])') + '(' + b + ')', 'g'));
  }
  function halla(r, s) {                                                    // [start, end, whole word?] of the first match, or null
    r.lastIndex = 0;
    var m = r.exec(s), i, j;
    if (!m) return null;
    i = m.index + m[1].length; j = i + m[2].length;
    return [i, j, !/[a-z0-9]/.test(s.charAt(j))];
  }

  // ---- documents: {s section, t title, x text shown, z more words, h link, e opens outside, d date, k line under the title, m topics}
  function listo(d) { d.t = nfc(d.t); d.x = (d.z ? nfc(d.x).replace(/\.\s*$/, '') : nfc(d.x)) + (d.z ? ' · ' + nfc(d.z) : ''); d.ft = pliega(d.t); d.fx = pliega(d.x);
    d.fm = d.s === 'la' || d.s === 'fo' ? pliega((d.m || []).join(' · ')) : ''; return d; }   // the kind and constellation of a plate, the family of a formula: as good as a title
  function url(u) { u = String(u || '').trim(); return /^https?:\/\/[^\s"<>]+$/i.test(u) ? u : ''; }
  function limpia(s) { return String(s || '').replace(/<\/?(em|strong)>/g, ''); }
  function doc(s, o, en) {                                                  // an entry of a live catalogue -> document
    var L = en ? '_en' : '_es', v = function (k) { return o[k + L] || o[k + '_es'] || ''; }, tags = Array.isArray(o.tags) ? o.tags : o.tags ? [o.tags] : [], ep;
    if (s === 'fo') return listo({ s: s, t: o.name, x: o.description, z: o.category });
    if (s === 'cu') return listo({ s: s, t: v('title'), x: v('summary'), z: o.author, k: o.author, h: url(o.url), e: 1, n: +o.views || 0, m: [o.author] });
    if (s === 'cb') {
      ep = String(o.file || '').replace(/^ep0*/, '').replace(/_/g, '-');
      return listo({ s: s, t: limpia(v('label')), x: '', z: [o.speaker, (en ? 'Episode ' : 'Episodio ') + ep, en ? '' : o.grupo || o.category, o.source_query].filter(Boolean).join(' · '),
        k: (o.speaker ? o.speaker + ' · ' : '') + (en ? 'Episode ' : 'Episodio ') + ep, h: /^\/[^\/]/.test(v('hyperlink')) ? url('https://cb.awebaos.org' + v('hyperlink')) : '', e: 1, n: parseInt(ep, 10) || 0, m: o.source_query ? [o.source_query] : [] });
    }
    return listo({ s: s, t: v('title'), x: v('summary'), z: [o.source, v('category')].concat(tags).filter(Boolean).join(' · '), d: o.date || '',
      k: o.source || '', h: url(o.url), e: 1, m: tags });
  }
  function fragmentos(j) {                                                  // Coffee Break: the same deduplication as its page
    var vistos = Object.create(null), out = [], G = (j && j.groups) || {};
    Object.keys(G).forEach(function (c) {
      G[c].filter(Boolean).forEach(function (f) {
        var k = f.file + '_' + f.time + '_' + f.speaker;
        if (!vistos[k]) { vistos[k] = 1; f.grupo = c; out.push(f); }
      });
    });
    return out;
  }

  function puntua(d, rs) {                                                  // 0 = no; else tier (100 = every word in the title) + points
    var p = 0, tit = true, h;
    for (var i = 0; i < rs.length; i++) {
      if ((h = halla(rs[i], d.ft))) p += (h[0] ? 5 : 6) + (h[2] ? 2 : 0);
      else if (d.fm && halla(rs[i], d.fm)) p += 3;
      else if ((h = halla(rs[i], d.fx))) { tit = false; p += h[2] ? 2 : 1; } else return 0;
    }
    return p + (tit ? 100 : 0);
  }

  function una(a, b) {                                                      // one slip: a letter changed, missing, extra or swapped
    if (a === b) return true;
    var i = 0, la = a.length, lb = b.length;
    if (Math.abs(la - lb) > 1) return false;
    while (i < la && a[i] === b[i]) i++;
    return la === lb ? a.slice(i + 1) === b.slice(i + 1) || (a[i] === b[i + 1] && a[i + 1] === b[i] && a.slice(i + 2) === b.slice(i + 2))
      : la > lb ? a.slice(i + 1) === b.slice(i) : a.slice(i) === b.slice(i + 1);
  }
  function pares(s) { var o = {}; for (var i = 0; i < s.length - 1; i++) o[s.substr(i, 2)] = 1; return o; }
  function dice(a, b) { var n = 0, x = Object.keys(a), y = Object.keys(b); x.forEach(function (k) { if (b[k]) n++; }); return 2 * n / (x.length + y.length || 1); }

  function crea(en) {
    var I = { docs: [] }, voc = null, F = {};
    I.pon = function (L) { I.docs = I.docs.concat(L); voc = null; };
    I.estatico = function (j) { I.sug = j.sug; I.pon(j.docs.map(function (a) { return listo(Object.assign({}, a)); })); };
    I.vivo = function (s, j) { I.pon((s === 'cb' ? fragmentos(j) : j.filter(Boolean)).map(function (o) { return doc(s, o, en); })); };
    I.vocab = function () {                                                 // folded word -> [times, as written, times in a title]
      if (voc) return voc;
      voc = new Map();
      I.docs.forEach(function (d) {
        [[d.ft, d.t, 1], [d.fx, d.x, 0]].forEach(function (p) {
          var r = /[a-z0-9α]{4,}/g, m, e;
          while ((m = r.exec(p[0]))) { e = voc.get(m[0]); if (!e) voc.set(m[0], (e = [0, p[1].substr(m.index, m[0].length), 0])); e[0]++; e[2] += p[2]; }
        });
      });
      return voc;
    };
    function escanea(ws) {
      var rs = ws.map(rx), out = [];
      if (rs.length) I.docs.forEach(function (d) { var p = puntua(d, rs); if (p) out.push([p, d]); });
      return out;
    }
    function corrige(w) {                                                   // the closest real word at one slip, or null
      var best = null, bp = 0, L = w.length;
      if (L < 5 || /\d/.test(w)) return null;
      I.vocab().forEach(function (e, v) {
        if (v.length < L - 1) return;
        var p = una(w, v) ? 1e6 : una(w, v.slice(0, L)) || una(w, v.slice(0, L + 1)) || una(w, v.slice(0, L - 1)) ? 1 : 0;
        if (p) { p = p + (v[0] === w[0] ? 1e5 : 0) + Math.min(e[0], 9e4); if (p > bp) { bp = p; best = [v, e[1]]; } }
      });
      return best;
    }
    function parecidas(ws) {                                                // nothing found: what to offer instead, always with results
      var out = [], b, best = null, bs = 0;
      if (ws.length > 1) ws.forEach(function (w) { var n = escanea([w]).length; if (n) out.push([w, n]); });
      if (!out.length && ws.length) {
        b = pares(ws.slice().sort(function (x, y) { return y.length - x.length; })[0]);
        I.vocab().forEach(function (e, v) { var s = e[2] ? dice(b, pares(v)) + Math.min(e[2], 20) / 1000 : 0; if (s > bs) { bs = s; best = [v, e]; } });
        if (bs < .4) (I.sug || []).slice(0, 3).forEach(function (t) { out.push([t.toLowerCase(), escanea(palabras(t)).length]); });   // nothing alike: the first suggested topics
        else out.push([best[1][1].toLowerCase(), escanea([best[0]]).length]);
      }
      return out.sort(function (x, y) { return x[1] - y[1]; }).slice(0, 3);
    }
    // {ws, q (corrected), de (what was typed, if it was corrected), n, G: [{s, n, L: [docs]}], otras}
    I.busca = function (q, sec) {
      var ws = palabras(q), R = { ws: ws, q: String(q || '').trim(), n: 0, G: [] }, hits = escanea(ws), por = {}, cambio = false;
      if (!hits.length && ws.length) {
        var nw = ws.map(function (w) { if (escanea([w]).length) return w; var c = corrige(w); if (!c) return w; cambio = true; return c; });
        if (cambio) {
          hits = escanea(nw.map(function (c) { return Array.isArray(c) ? c[0] : c; }));
          if (hits.length) { R.de = R.q; R.ws = nw.map(function (c) { return Array.isArray(c) ? c[0] : c; }); R.q = nw.map(function (c) { return Array.isArray(c) ? c[1].toLowerCase() : c; }).join(' '); }
        }
      }
      hits.forEach(function (x) { (por[x[1].s] = por[x[1].s] || []).push(x); });
      R.total = hits.length;
      ORD.forEach(function (s, i) {
        var L = por[s];
        if (!L || (sec && s !== sec)) return;
        L.sort(function (a, b) {
          var A = a[1], B = b[1], t = (b[0] >= 100) - (a[0] >= 100);
          return t || (NEWS[s] ? (B.d > A.d) - (B.d < A.d) : 0) || b[0] - a[0] || (B.n || 0) - (A.n || 0);
        });
        R.G.push({ s: s, i: i, tit: L[0][0] >= 100, n: L.filter(function (x) { return !x[1].p; }).length, L: L.map(function (x) { return x[1]; }) });
        R.n += L.length;
      });
      R.G.sort(function (a, b) { return (NEWS[a.s] || 0) - (NEWS[b.s] || 0) || b.tit - a.tit || a.i - b.i; });   // the news always last; title before text
      if (!R.total) R.otras = parecidas(ws);
      return R;
    };
    // The same match, for the list of a catalogue page: entry of its JSON -> yes / no.
    I.filtro = function (s, q) {
      var k = s + '|' + q, rs, M;
      if (F[k]) return F[k];
      rs = palabras(q).map(rx); M = new WeakMap();
      return (F[k] = function (o) { if (!M.has(o)) M.set(o, !!puntua(doc(s, o, en), rs)); return !rs.length || M.get(o); });
    };
    I.materias = function (s, n) {                                          // the topics a section repeats most, only those its own texts use
      var c = Object.create(null), D = I.docs.filter(function (d) { return d.s === s; });
      D.forEach(function (d) {
        (d.m || []).forEach(function (t) {
          var f = pliega(t), e;
          if (s !== 'cu' && s !== 'cb' && s !== 'fo' && d.ft.indexOf(f) < 0) return;
          e = c[f] = c[f] || [0, t]; e[0]++;
        });
      });
      return Object.keys(c).filter(function (f) { return c[f][0] < D.length / 3; }).sort(function (a, b) { return c[b][0] - c[a][0]; })
        .slice(0, n).map(function (f) { return c[f][1]; });
    };
    I.ultimas = function (s, n) {
      return I.docs.filter(function (d) { return d.s === s && !d.p; }).map(function (d, i) { return [d, i]; })
        .sort(function (a, b) { return (b[0].d || '') > (a[0].d || '') ? 1 : (b[0].d || '') < (a[0].d || '') ? -1 : (b[0].n || 0) - (a[0].n || 0) || a[1] - b[1]; })
        .slice(0, n).map(function (x) { return x[0]; });
    };
    return I;
  }

  // ---- text of a result, escaped (part of it comes from the robots), with <mark> on what matches
  var MES = ['I II III IV V VI VII VIII IX X XI XII'.split(' '), 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ')];
  function esc(s) { return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); }
  function marcas(t, f, rs) {                                               // f = folded t
    var z = [], out = '', p = 0;
    rs.forEach(function (r) { var m, i; r.lastIndex = 0; while ((m = r.exec(f)) && z.length < 40) { i = m.index + m[1].length; z.push([i, i + m[2].length]); } });
    z.sort(function (a, b) { return a[0] - b[0]; }).forEach(function (a) { if (a[0] < p) return; out += esc(t.slice(p, a[0])) + '<mark>' + esc(t.slice(a[0], a[1])) + '</mark>'; p = a[1]; });
    return out + esc(t.slice(p));
  }
  function fecha(d, en) { var p = String(d || '').slice(0, 10).split('-'); return p.length < 3 || !MES[0][p[1] - 1] ? '' : en ? +p[2] + ' ' + MES[1][p[1] - 1] + ' ' + p[0] : +p[2] + ' · ' + MES[0][p[1] - 1] + ' · ' + p[0]; }
  function debajo(d, rs, en) {                                              // line under the title: the piece of text where the word is, or what the entry is
    var k = nfc(d.k), fk = pliega(k), sin = rs.filter(function (r) { return !halla(r, d.ft) && !halla(r, fk); })[0], h = sin && halla(sin, d.fx), sub, i, a;
    if (h) {
      i = Math.max(0, h[0] - 42); a = i ? d.x.indexOf(' ', i) + 1 : 0;
      if (i && (a < 1 || a > h[0])) a = i;
      sub = (a ? '…' : '') + marcas(d.x.slice(a, a + 118), d.fx.slice(a, a + 118), rs) + (a + 118 < d.x.length ? '…' : '');
    } else sub = marcas(k, fk, rs);
    return [d.d && (NEWS[d.s] || !h) ? esc(fecha(d.d, en)) : '', sub].filter(Boolean).join(' · ');
  }

  function grupo(id, nombre, n, dentro, cls) {
    return '<section role="group" aria-labelledby="bus-' + id + '"' + (cls ? ' class="' + cls + '"' : '') + '><h3 role="presentation" id="bus-' + id + '">' + esc(nombre) + (n ? ' <small>' + n + '</small>' : '') + '</h3>' + dentro + '</section>';
  }
  function chips(l) { return '<div class="bus-chips" role="presentation">' + l.map(function (c) { return '<button type="button" class="bus-c" role="option" tabindex="-1" data-' + (c.s != null ? 's="' + c.s : 'q="' + esc(c.q)) + '">' + esc(c.t || c.q) + (c.n ? ' <small>' + c.n + '</small>' : '') + '</button>'; }).join('') + '</div>'; }
  var M = { esc: esc, grupo: grupo, chips: chips, crea: crea, palabras: palabras, pliega: pliega, rx: rx, halla: halla, marcas: marcas, debajo: debajo };
  if (typeof module === 'object' && module.exports) module.exports = M; else g.CabraMotor = M;
})(typeof self !== 'undefined' ? self : this);
