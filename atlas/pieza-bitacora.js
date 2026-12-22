/* CabraSpace · Atlas III · Bitácora by weeks, like the front page of an old newspaper. Needs pieza-fusion.js (CabraLog) loaded before.
   Twin of tools/atlas3/bitacora.py (second half): the first paint is in the HTML and this repeats it with the data the robots left today;
   same data, same text (tools/test_bitacora.py). The reasons are in the Python file.
   Address of a state: #semana-2026-51 · #semana-2026-51-equipo · #equipo · #cursos (EN: #week-… · #equipment · #courses). */
(function (root) {
  'use strict';
  var L = root.CabraLog || (typeof require === 'function' && require('./pieza-fusion.js')), esc = L.esc, link = L.link, ARR = L.ARR, DAY = 864e5;
  var OPEN = L.OPEN, EXT = L.EXT, CLOSE = L.CLOSE, SIDE = 8, PAGE = 25;
  var SLUG = { es: { hw: 'equipo', sw: 'software', yt: 'cursos' }, en: { hw: 'equipment', sw: 'software', yt: 'courses' } };
  var LONG = { es: ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'],
    en: ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'] };

  // ISO weeks, always in UTC: the day of an entry is a date, not a moment
  function week(iso) {
    var t = Date.parse(iso + 'T00:00:00Z'), th = t + (3 - (new Date(t).getUTCDay() + 6) % 7) * DAY, y = new Date(th).getUTCFullYear();
    var n = 1 + Math.floor((th - Date.UTC(y, 0, 1)) / DAY / 7);
    return y + '-' + (n < 10 ? '0' : '') + n;
  }
  function monday(wk) {
    var j4 = Date.UTC(+wk.slice(0, 4), 0, 4);
    return j4 - (new Date(j4).getUTCDay() + 6) % 7 * DAY + (+wk.slice(5) - 1) * 7 * DAY;
  }
  function span(wk, lang) {
    var a = new Date(monday(wk)), b = new Date(+a + 6 * DAY), en = lang === 'en', of = en ? ' ' : ' de ';
    var ma = a.getUTCMonth(), mb = b.getUTCMonth(), ya = a.getUTCFullYear(), yb = b.getUTCFullYear();
    var first = a.getUTCDate() + (ma !== mb ? of + LONG[lang][ma] : '') + (ya !== yb ? of + ya : '');
    return (en ? first + ' to ' : 'del ' + first + ' al ') + b.getUTCDate() + of + LONG[lang][mb] + of + yb;
  }
  function many(n, lang) { return n + ' ' + (lang === 'en' ? (n === 1 ? 'entry' : 'entries') : (n === 1 ? 'entrada' : 'entradas')); }
  function ref(wk, k, lang) { return '#' + (lang === 'en' ? 'week-' : 'semana-') + wk + (k === 'all' ? '' : '-' + SLUG[lang][k]); }
  function has(r, k) { return k === 'all' || r.k.indexOf(k) >= 0; }
  function byWeek(rows, k) {
    var out = {};
    rows.forEach(function (r) { if (r.date && has(r, k)) (out[week(r.date)] = out[week(r.date)] || []).push(r); });
    return out;
  }

  // the first one of a tie, like max() / min() of Python
  function least(rows, f) {
    var best = null, bv = null;
    rows.forEach(function (r) { var v = f(r).map(Number).join(''); if (best === null || v < bv) { best = r; bv = v; } });
    return best;
  }
  function front(rows) {
    var big = least(rows, function (r) { return [!r.star, !(r.k.indexOf('sw') >= 0 && r.k.indexOf('hw') >= 0), !r.img]; });
    var rest = rows.filter(function (r) { return r !== big; }), med = [], kinds = big.k.slice(), cats = [big.cat], m;
    while (rest.length && med.length < 2) {
      m = least(rest, function (r) { return [!r.star, kinds.indexOf(r.k[0]) >= 0, cats.indexOf(r.cat) >= 0]; });
      med.push(m);
      rest = rest.filter(function (r) { return r !== m; });
      kinds = kinds.concat(m.k); cats.push(m.cat);
    }
    return [big, med, rest];
  }

  function meta(r, lang) {
    var src = r.by || r.cat, tag = L.tags(r, lang);
    return esc(L.day(r.date, lang)) + (src && src.toLowerCase() !== tag.toLowerCase() ? ' · ' + esc(src) : '') + ' · <span class="alm-k">' + tag + '</span>';
  }
  function strip(weeks, sel, k, lang) {
    var ks = Object.keys(weeks).sort(), out = '';
    if (!ks.length) return '';
    var top = Math.max.apply(null, ks.map(function (w) { return weeks[w].length; })), last = monday(ks[0]);
    for (var d = monday(ks[ks.length - 1]); d >= last; d -= 7 * DAY) {
      var wk = week(new Date(d).toISOString().slice(0, 10)), n = (weeks[wk] || []).length, m = '';
      for (var i = 0; i < 7; i++) {
        var x = new Date(d + i * DAY);
        if (x.getUTCDate() === 1) m = '<b>' + (x.getUTCMonth() ? (lang === 'en' ? L.SHORT : L.ROMAN)[x.getUTCMonth()] : x.getUTCFullYear()) + '</b>';
      }
      if (n) {
        var h = Math.max(3, Math.floor((n * 200 + top) / (2 * top)));
        out += '<li>' + OPEN + 'href="' + ref(wk, k, lang) + '" data-f="' + wk + '" title="' + (lang === 'en' ? 'Week ' : 'Semana ') + (+wk.slice(5)) + ', ' + span(wk, lang) + ': ' + many(n, lang) + '"'
          + (wk === sel ? ' aria-current="true"' : ' tabindex="-1"') + '><svg viewBox="0 0 10 100" preserveAspectRatio="none" aria-hidden="true"><rect y="' + (100 - h) + '" width="10" height="' + h + '"/></svg>' + CLOSE + m + '</li>';
      } else out += '<li>' + m + '</li>';
    }
    return out;
  }
  function nav(wk, cls, word, k, lang) {
    return wk ? OPEN + 'class="alm-nv alm-nv--' + cls + '" href="' + ref(wk, k, lang) + '" data-f="' + cls + '"><span>' + word + '</span>' + ARR + CLOSE : '<span class="alm-nv alm-nv--' + cls + '"></span>';
  }
  function head(weeks, sel, k, lang, today) {
    var en = lang === 'en', order = Object.keys(weeks).sort(), i = order.indexOf(sel), s = span(sel, lang);
    return nav(order[i - 1], 'prev', en ? 'Previous week' : 'Semana anterior', k, lang)
      + '<div class="alm-tit"><p class="alm-sobre">' + (en ? 'Week ' : 'Semana ') + (+sel.slice(5))
      + (week(today) === sel ? ' · <b>' + (en ? 'this week, still open' : 'la semana en curso') + '</b>' : '') + '</p>'
      + '<h2 id="t-reg" tabindex="-1">' + s.charAt(0).toUpperCase() + s.slice(1) + '</h2><p class="alm-n">' + many(weeks[sel].length, lang) + '</p></div>'
      + nav(order[i + 1], 'next', en ? 'Next week' : 'Semana siguiente', k, lang);
  }
  function article(r, cls, lang) {
    var u = link(r.url), t = esc(r.t);
    return '<article class="' + cls + (Array.from(r.t).length > 80 ? ' is-largo' : '') + '">' + (r.img && cls === 'alm-gran' ? '<img src="' + r.img + '" alt="" loading="lazy">' : '') + '<p class="alm-m">' + meta(r, lang) + '</p><h3>'
      + (u ? OPEN + 'href="' + esc(u) + '"' + EXT + t + CLOSE : t) + '</h3>' + (r.s ? '<p class="alm-s">' + esc(r.s) + '</p>' : '') + '</article>';
  }
  function brief(rows, lang, cls) {
    return '<ul class="' + cls + '">' + rows.map(function (r) {
      var u = link(r.url), inner = '<span>' + esc(r.t) + '</span><small>' + meta(r, lang) + '</small>';
      return '<li>' + (u ? OPEN + 'href="' + esc(u) + '"' + EXT + inner + CLOSE : inner) + '</li>';
    }).join('') + '</ul>';
  }
  function plate(weeks, sel, k, lang) {
    var en = lang === 'en', f = front(weeks[sel]), med = f[1], rest = f[2], n = weeks[sel].length, side = rest.length <= SIDE + 2 ? rest : rest.slice(0, SIDE);
    var out = '<div class="alm-pl alm-pl--' + (n < 4 ? n : 'n') + '"><div class="alm-pr">' + article(f[0], 'alm-gran', lang);
    if (med.length) out += '<div class="alm-med">' + med.map(function (m) { return article(m, 'alm-me', lang); }).join('') + '</div>';
    out += '</div>';
    if (side.length) out += '<section class="alm-br"><h3 class="alm-r">' + (en ? 'In brief' : 'En breve') + '</h3>' + brief(side, lang, 'alm-l') + '</section>';
    out += '</div>';
    if (rest.length > side.length) out += brief(rest.slice(side.length), lang, 'alm-l alm-l--mas');
    var old = Object.keys(weeks).sort().filter(function (w) { return w < sel; }).pop();
    if (n < 4 && old) out += OPEN + 'class="alm-sig" href="' + ref(old, k, lang) + '" data-f="sig"><small>' + (en ? 'The week before' : 'La semana anterior') + ', ' + span(old, lang)
      + ' · ' + many(weeks[old].length, lang) + '</small><span>' + esc(front(weeks[old])[0].t) + '</span>' + ARR + CLOSE;
    return out;
  }
  function shelf(rows, lang) {
    var n = rows.filter(function (r) { return !r.date; }).length;
    if (!n) return '';
    return lang === 'en'
      ? '<p><b>' + n + '</b> courses have no week: all YouTube says of them is “3 years ago”, and no date is made up here.</p>' + OPEN + 'class="lnk" href="#courses" data-f="yt">See the courses' + ARR + CLOSE
      : '<p><b>' + n + '</b> cursos no tienen semana: de ellos YouTube solo dice «hace 3 años», y aquí no se inventa la fecha.</p>' + OPEN + 'class="lnk" href="#cursos" data-f="yt">Ver los cursos' + ARR + CLOSE;
  }
  function allRows(d, lang) {
    var all = [];
    ['hw', 'sw', 'yt'].forEach(function (k) { d[k].forEach(function (x) { all.push(L.row(k, x, lang)); }); });
    return L.fuse(all);
  }
  function paint(rows, lang, today, sel, k) {
    k = k || 'all';
    var weeks = byWeek(rows, k), order = Object.keys(weeks).sort(), n = {};
    ['all', 'hw', 'sw', 'yt'].forEach(function (c) { n[c] = rows.filter(function (r) { return has(r, c); }).length; });
    if (!order.length) return { n: n, sel: '', strip: '', head: '', plate: '', shelf: shelf(rows, lang) };
    if (!sel || !weeks[sel]) sel = order.filter(function (w) { return !sel || w < sel; }).pop() || order[0];
    return { n: n, sel: sel, strip: strip(weeks, sel, k, lang), head: head(weeks, sel, k, lang, today), plate: plate(weeks, sel, k, lang), shelf: shelf(rows, lang) };
  }
  function parse(hash) {
    var m = String(hash || '').match(/^#(?:(?:semana|week)-(\d{4}-\d\d))?-?(equipo|equipment|software|cursos|courses)?$/) || [];
    return { sel: m[1] || '', k: { equipo: 'hw', equipment: 'hw', software: 'sw', cursos: 'yt', courses: 'yt' }[m[2]] || 'all' };
  }
  var api = { week: week, span: span, parse: parse, allRows: allRows, paint: paint };
  if (typeof module === 'object' && module.exports) module.exports = api;

  // ---------------------------------------------------------------- the page
  var page = typeof document === 'object' && document.getElementById('alm');
  if (!page) return;
  var $ = function (id) { return document.getElementById(id); };
  var lang = page.getAttribute('data-lang') === 'en' ? 'en' : 'es', en = lang === 'en';
  var tira = $('alm-tira'), cab = $('alm-cab'), plana = $('alm-plana'), est = $('alm-est'), aviso = $('alm-aviso');
  var chips = [].slice.call(page.querySelectorAll('.chip[data-k]')), rows = null, shown = PAGE, was = '', on = null;

  function today() { var t = new Date(); return new Date(Date.UTC(t.getFullYear(), t.getMonth(), t.getDate())).toISOString().slice(0, 10); }

  function courses() {   // no weeks here: the plain list, dated ones first and then in the order of the catalogue
    var all = rows.filter(function (r) { return has(r, 'yt'); }), m = Math.min(shown, all.length);
    cab.innerHTML = '<div class="alm-tit alm-tit--solo"><p class="alm-sobre">' + (en ? 'Apart from the weeks' : 'Aparte de las semanas') + '</p><h2 id="t-reg" tabindex="-1">'
      + (en ? 'PixInsight courses' : 'Cursos de PixInsight') + '</h2><p class="alm-n">' + many(all.length, lang) + '</p></div>';
    plana.innerHTML = '<ol class="bit bit--reg">' + L.items(all.slice(0, m), lang) + '</ol><p class="reg-fin">' + (m < all.length
      ? (en ? m + ' of ' + all.length + '.' : m + ' de ' + all.length + '.') : (en ? 'All ' + m + ' courses.' : 'Los ' + m + ' cursos.')) + '</p>'
      + (m < all.length ? '<div class="reg-mas"><button type="button" class="btn-linea" id="more" data-f="more">' + (en ? 'Load more' : 'Cargar más') + '</button></div>' : '');
  }
  function render() {
    if (!rows) return;   // no data yet: the painted week stays
    var st = parse(location.hash), act = document.activeElement, f = page.contains(act) && act.getAttribute('data-f'), yt = st.k === 'yt';
    var p = paint(rows, lang, today(), st.sel, st.k), now = st.k + p.sel;
    if (now !== was) shown = PAGE;
    was = now; on = { k: st.k, sel: st.sel };
    chips.forEach(function (b) {
      var c = b.getAttribute('data-k'), is = c === st.k;
      b.classList.toggle('is-on', is); b.setAttribute('aria-pressed', String(is));
      b.querySelector('small').textContent = p.n[c];
    });
    tira.hidden = yt; est.hidden = st.k !== 'all';
    if (yt) courses();
    else { tira.innerHTML = p.strip; cab.innerHTML = p.head; plana.innerHTML = p.plate; reveal(); }
    est.innerHTML = p.shelf;
    // the repaint takes the focus away: it goes back to the same control, or to the title if that control is no longer there
    if (f) (page.querySelector('[data-f="' + f + '"]') || $('t-reg')).focus({ preventScroll: true });
  }
  function reveal() {      // the bar of the week, inside the part of the strip that is seen
    var a = tira.querySelector('[aria-current]'); if (!a || tira.scrollWidth <= tira.clientWidth) return;
    var r = a.getBoundingClientRect(), t = tira.getBoundingClientRect();
    if (r.left < t.left || r.right > t.right) tira.scrollLeft += (r.left + r.right - t.left - t.right) / 2;
  }
  function go(hash, same) {   // same: week by week with the arrows, without filling the history
    if (hash === location.hash) return;
    history[same ? 'replaceState' : 'pushState'](null, '', hash || location.pathname + location.search);
    render();
  }

  page.addEventListener('click', function (e) {
    var b = e.target.closest('.chip[data-k], #more, a[href^="#"]');
    if (!b || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    if (b.id === 'more') {
      var n = shown; shown += PAGE; courses();
      var next = plana.querySelectorAll('.bit-f')[n]; if (next) next.focus({ preventScroll: true });
      return;
    }
    if (!rows) { if (b.tagName === 'A') e.preventDefault(); return; }
    if (b.tagName === 'A') {
      e.preventDefault(); go(b.getAttribute('href'));
      if (/^(sig|yt)$/.test(b.getAttribute('data-f'))) {   // from the bottom of the page: the reading starts again at the title
        $('t-reg').focus({ preventScroll: true });
        page.scrollIntoView({ block: 'start' });
      }
      return;
    }
    var k = b.getAttribute('data-k'), sel = on && on.sel;
    go(k === 'yt' || !sel ? (k === 'all' ? '' : '#' + SLUG[lang][k]) : ref(sel, k, lang));
  });
  tira.addEventListener('keydown', function (e) {         // one stop for the Tab key; the arrows go from week to week
    var all = [].slice.call(tira.querySelectorAll('a')), i = all.indexOf(document.activeElement);
    var to = { ArrowLeft: i + 1, ArrowRight: i - 1, Home: all.length - 1, End: 0 }[e.key];
    if (i < 0 || to === undefined || e.ctrlKey || e.metaKey || e.altKey) return;
    e.preventDefault();
    if (all[to]) { all[to].focus({ preventScroll: true }); go(all[to].getAttribute('href'), true); }
  });
  addEventListener('popstate', render);

  // null = that file did not come: what is painted stays, and it says so (R3)
  function get(u) { return fetch(u).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) { return Array.isArray(j) ? j.filter(function (x) { return x && typeof x === 'object'; }) : null; }).catch(function () { return null; }); }
  Promise.all([get('equipamiento.json'), get('novedades.json'), get('youtube_courses.json')]).then(function (a) {
    if (!a[0] || !a[1] || !a[2]) {
      chips.forEach(function (b) { b.disabled = true; });
      page.classList.add('is-parada'); aviso.hidden = false;
      return;
    }
    rows = allRows({ hw: a[0], sw: a[1], yt: a[2] }, lang);
    render();
  });
})(typeof window === 'object' ? window : globalThis);
