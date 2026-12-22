/* CabraSpace · Atlas III · one record per piece of news (Bitácora and home).
   Twin of tools/atlas3/bitacora.py (first half): with the same data both give the same text; tools/test_bitacora.py compares them.
   Whatever changes here changes there. Loaded by the home, whose short list it repaints, and by the Bitácora, before pieza-bitacora.js.
   '<' + 'a' is split on purpose: a static crawler takes a string holding a whole link tag for a real link (404). */
(function (root) {
  'use strict';
  var ORDER = ['sw', 'hw', 'yt'];
  var TAG = { es: { hw: 'Equipo', sw: 'Software', yt: 'Curso' }, en: { hw: 'Equipment', sw: 'Software', yt: 'Course' } };
  var ROMAN = ['I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X', 'XI', 'XII'];
  var SHORT = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  var UNIT = { a: 'y', m: 'mo', d: 'd', 'sem.': 'wk', h: 'h' };
  var ARR = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"></path></svg>';
  var OPEN = '<' + 'a ', EXT = ' target="_blank" rel="noopener noreferrer">', CLOSE = '</' + 'a>';

  function esc(s) { return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;'); }
  function link(u) { u = String(u || '').trim(); return /^https?:\/\/[^\s"<>]+$/i.test(u) ? u : ''; }   // only http(s) reaches an href
  function cap(s) { s = s || ''; return s === s.toUpperCase() ? s.charAt(0) + s.slice(1).toLowerCase() : s; }
  function rel(s, lang) {
    s = (s || '').replace(/^Emitido\s+/, '');
    var m = lang === 'en' && s.match(/^hace (\d+) (a|m|d|sem\.|h)$/);
    return m ? m[1] + ' ' + UNIT[m[2]] + ' ago' : s;
  }
  function validDate(s) {
    s = String(s || '');
    if (!/^20[0-9]{2}-[0-9]{2}-[0-9]{2}$/.test(s)) return '';
    var t = new Date(s + 'T00:00:00Z');
    return !isNaN(t) && t.toISOString().slice(0, 10) === s ? s : '';
  }
  function day(iso, lang) {
    if (!iso) return '';
    var m = +iso.slice(5, 7) - 1, d = +iso.slice(8, 10);
    return lang === 'en' ? d + ' ' + SHORT[m] : d + ' · ' + ROMAN[m];
  }

  var YT = /^https?:\/\/(?:(?:www|m|music)\.)?(?:youtu\.be\/|youtube(?:-nocookie)?\.com\/(?:watch\/?\?(?:[^#]*&)?v=|(?:shorts|live|embed|v)\/))([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])/i;
  var TRACK = /^(?:utm_[a-z0-9_]*|fbclid|gclid|dclid|msclkid|yclid|igshid|mc_cid|mc_eid|_hsenc|_hsmi|ref_src|ref_url)(?:=|$)/i;
  function key(url) {
    var u = link(url), m;
    if (!u) return '';
    if ((m = u.match(YT))) return 'yt:' + m[1];
    u = u.replace(/^https?:\/\//i, '').replace(/#(?![!/]).*$/, '');
    var i = u.indexOf('?'), q = i < 0 ? '' : u.slice(i + 1);
    m = (i < 0 ? u : u.slice(0, i)).match(/^([^/]*)(.*)$/);
    var host = m[1].toLowerCase().replace(/^www\./, '');
    q = q.split('&').filter(function (p) { return p && !TRACK.test(p) && !(host === 'news.google.com' && p.indexOf('oc=') === 0); }).join('&');
    return host + m[2].replace(/\/+$/, '') + (q ? '?' + q : '');
  }

  function row(k, x, lang) {
    var s = lang === 'en' ? 'en' : 'es', o = s === 'en' ? 'es' : 'en', img = String(x.image || '');
    var kinds = (x.kinds || []).filter(function (c) { return ORDER.indexOf(c) >= 0; });
    return { k: kinds.length ? kinds : [k], t: x['title_' + s] || x['title_' + o] || '', s: x['summary_' + s] || '', cat: cap(x['category_' + s]), by: x.source || x.author || '',
      url: x.url || '', date: validDate(x.date), rel: x.published_relative || '', star: x.destacada === true,
      img: /^[A-Za-z0-9_][A-Za-z0-9_./-]*\.(?:webp|jpg|png)$/.test(img) && img.indexOf('..') < 0 ? img : '' };
  }

  /* THE fusion: the reasons are in tools/atlas3/bitacora.py, fuse(). Title, summary, category and link from Software, or else Equipment, or
     else Courses; the channel from whoever says it; the earliest date; all the labels. */
  function fuse(rows) {
    var seen = new Map(), out = [];
    rows.forEach(function (r) {
      var c = key(r.url);
      if (c && seen.has(c)) { seen.get(c).push(r); return; }
      var parts = [r];
      if (c) seen.set(c, parts);
      out.push(parts);
    });
    function rank(r) { return Math.min.apply(null, r.k.map(function (c) { return ORDER.indexOf(c); })); }
    return out.map(function (parts) {
      parts.sort(function (a, b) { return rank(a) - rank(b); });
      var e = Object.assign({}, parts[0]), dates = parts.map(function (r) { return r.date; }).filter(Boolean).sort();
      e.k = ORDER.filter(function (c) { return parts.some(function (r) { return r.k.indexOf(c) >= 0; }); });
      ['t', 's', 'cat', 'by', 'rel', 'img'].forEach(function (f) { e[f] = (parts.find(function (r) { return r[f]; }) || {})[f] || ''; });
      e.date = dates[0] || '';
      e.star = parts.some(function (r) { return r.star; });
      return e;
    }).sort(function (a, b) { return a.date < b.date ? 1 : a.date > b.date ? -1 : 0; });
  }

  function tags(r, lang) { return r.k.map(function (c) { return TAG[lang][c]; }).join(' · '); }
  function homeRows(j, lang) {
    var all = [];
    [['sw', 'software'], ['hw', 'hardware']].forEach(function (p) { ((j && j[p[1]]) || []).forEach(function (x) { all.push(row(p[0], x, lang)); }); });
    return fuse(all).slice(0, 4);
  }
  function items(rows, lang, home) {
    var prev = null;
    return rows.map(function (r) {
      var dl = day(r.date, lang) || rel(r.rel, lang), same = dl === prev, u = link(r.url), tag = tags(r, lang), src = r.by || r.cat;
      prev = dl;
      var cls = 'bit-f' + (same && !home ? ' is-mismo' : '');
      return '<li>' + (u ? OPEN + 'class="' + cls + '" href="' + esc(u) + '"' + EXT : '<span class="' + cls + '">')
        + '<span class="bit-d">' + esc(dl || '—') + '</span><span class="bit-t">' + esc(r.t)
        + (src && !home && src.toLowerCase() !== tag.toLowerCase() ? '<span class="bit-s">' + esc(src) + '</span>' : '')
        + '</span><span class="bit-g">' + tag + '</span><span class="bit-a">' + ARR + '</span>' + (u ? CLOSE : '</span>') + '</li>';
    }).join('');
  }

  var api = root.CabraLog = { TAG: TAG, ROMAN: ROMAN, SHORT: SHORT, ARR: ARR, OPEN: OPEN, EXT: EXT, CLOSE: CLOSE, esc: esc, link: link, day: day, key: key,
    row: row, fuse: fuse, tags: tags, homeRows: homeRows, items: items };
  if (typeof module === 'object' && module.exports) module.exports = api;

  /* Home: the first paint is already in the HTML; this repeats it with the data of the day. If the file does not come, what is painted stays. */
  var box = typeof document === 'object' && document.getElementById('home-log');
  if (box) fetch('latest.json').then(function (r) { return r.json(); }).then(function (j) {
    var lang = box.getAttribute('data-lang') === 'en' ? 'en' : 'es', rows = homeRows(j, lang);
    if (rows.length) box.innerHTML = items(rows, lang, true);
  }).catch(function () {});
})(typeof window === 'object' ? window : globalThis);
