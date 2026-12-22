"""
Bitácora (Atlas III): one record per piece of news, and the page of a week laid out like the front page of an old newspaper.

The robots update equipamiento.json, novedades.json, youtube_courses.json and latest.json WITHOUT regenerating the HTML, so the first
paint is written here and the browser repeats it with the data of the day. This file and its twins atlas/pieza-fusion.js (record, fusion,
rows of a list) and atlas/pieza-bitacora.js (weeks) must give the SAME text with the same data: tools/test_bitacora.py compares them.
Whatever changes here changes there, in the same commit.

Standard library only: tools/build_latest.py imports it inside the GitHub Action.
"""
import datetime
import html
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

ORDER = ("sw", "hw", "yt")                 # who gives title, summary and link to a fused entry (see fuse)
FILES = (("hw", "equipamiento.json"), ("sw", "novedades.json"), ("yt", "youtube_courses.json"))
TAG = {"es": {"hw": "Equipo", "sw": "Software", "yt": "Curso"}, "en": {"hw": "Equipment", "sw": "Software", "yt": "Course"}}
SLUG = {"es": {"hw": "equipo", "sw": "software", "yt": "cursos"}, "en": {"hw": "equipment", "sw": "software", "yt": "courses"}}
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]
SHORT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
LONG = {"es": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"],
        "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]}
YT_UNIT = {"a": "y", "m": "mo", "d": "d", "sem.": "wk", "h": "h"}
SIDE = 8                                   # brief items beside the big one when there are more than SIDE + 2; the rest go below
ARR = ('<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" '
       'stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"></path></svg>')


# ---------------------------------------------------------------- texts
def esc(s):
    return html.escape("" if s is None else str(s), quote=True).replace("&#x27;", "&#39;")


def link(u):
    """Only http(s) links reach an href: the JSON of the robots comes from outside (R1, 02-12-2026)."""
    u = str(u or "").strip()
    return u if re.match(r"https?://[^\s\"<>]+\Z", u, re.I) else ""


def cap(s):
    s = s or ""
    return s[:1] + s[1:].lower() if s == s.upper() else s


def rel(s, lang):
    """«Emitido hace 3 a» / «hace 3 a» -> «hace 3 a» (ES) · «3 y ago» (EN)."""
    s = re.sub(r"^Emitido\s+", "", s or "")
    m = lang == "en" and re.match(r"hace (\d+) (a|m|d|sem\.|h)\Z", s)
    return f"{m.group(1)} {YT_UNIT[m.group(2)]} ago" if m else s


def valid_date(s):
    """The date if it is a real yyyy-mm-dd; if not, "" (an entry without a day belongs to no week)."""
    s = str(s or "")
    if not re.match(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}\Z", s):
        return ""
    try:
        datetime.date.fromisoformat(s)
        return s
    except ValueError:
        return ""


def day(iso, lang):
    if not iso:
        return ""
    m, d = int(iso[5:7]) - 1, int(iso[8:10])
    return f"{d} {SHORT[m]}" if lang == "en" else f"{d} · {ROMAN[m]}"


# ---------------------------------------------------------------- one record per piece of news
_YT = re.compile(r"^https?://(?:(?:www|m|music)\.)?(?:youtu\.be/|youtube(?:-nocookie)?\.com/(?:watch/?\?(?:[^#]*&)?v=|(?:shorts|live|embed|v)/))"
                 r"([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])", re.I)
_TRACK = re.compile(r"^(?:utm_[a-z0-9_]*|fbclid|gclid|dclid|msclkid|yclid|igshid|mc_cid|mc_eid|_hsenc|_hsmi|ref_src|ref_url)(?:=|\Z)", re.I)


def key(url):
    """What makes two links the same piece of news: the YouTube id in any of its URL forms; for the rest, the URL without protocol,
    «www.», tracking parameters, fragment (unless it is a route, #/ or #!) and final slash. "" = no link: never fused."""
    u = link(url)
    if not u:
        return ""
    m = _YT.match(u)
    if m:
        return "yt:" + m.group(1)
    u = re.sub(r"^https?://", "", u, flags=re.I)
    u = re.sub(r"#(?![!/]).*\Z", "", u)
    u, _, q = u.partition("?")
    m = re.match(r"([^/]*)(.*)\Z", u)
    host = re.sub(r"^www\.", "", m.group(1).lower())
    q = "&".join(p for p in q.split("&") if p and not _TRACK.match(p) and not (host == "news.google.com" and p.startswith("oc=")))
    return host + re.sub(r"/+\Z", "", m.group(2)) + ("?" + q if q else "")


def row(k, x, lang):
    """A record of one of the JSON files, in the language of the page."""
    s, o = ("en", "es") if lang == "en" else ("es", "en")
    kinds = [c for c in (x.get("kinds") or []) if c in ORDER] or [k]          # latest.json already comes fused
    img = str(x.get("image") or "")
    return {"k": kinds, "t": x.get("title_" + s) or x.get("title_" + o) or "", "s": x.get("summary_" + s) or "", "cat": cap(x.get("category_" + s)),
            "by": x.get("source") or x.get("author") or "", "url": x.get("url") or "", "date": valid_date(x.get("date")),
            "rel": x.get("published_relative") or "", "star": x.get("destacada") is True,
            "img": img if re.match(r"[A-Za-z0-9_][A-Za-z0-9_./-]*\.(?:webp|jpg|png)\Z", img) and ".." not in img else "", "raw": x}


def fuse(rows):
    """THE fusion (the only one: Bitácora, home and latest.json). The records of the same piece of news (key) become one entry with all
    their labels. Title, summary, category and link come together from one record, in this order: Software, Equipment, Courses (the software
    robot writes titles closer to the original; the 17 repeated ones of 22-12-2026 were compared). The channel comes from whoever says it,
    the date is the earliest. Newest first; ties, in the order they came. The JSON files are not touched."""
    seen, out = {}, []
    for r in rows:
        c = key(r["url"])
        if c and c in seen:
            seen[c].append(r)
            continue
        parts = [r]
        if c:
            seen[c] = parts
        out.append(parts)
    res = []
    for parts in out:
        parts = sorted(parts, key=lambda r: min(ORDER.index(c) for c in r["k"]))
        e = dict(parts[0])
        e["k"] = [c for c in ORDER if any(c in r["k"] for r in parts)]
        for f in ("t", "s", "cat", "by", "rel", "img"):
            e[f] = next((r[f] for r in parts if r[f]), "")
        e["date"] = min((r["date"] for r in parts if r["date"]), default="")
        e["star"] = any(r["star"] for r in parts)
        res.append(e)
    res.sort(key=lambda r: r["date"], reverse=True)       # stable, like Array.prototype.sort
    return res


def load(name):
    """The list (or the object) of a JSON file; [] if it is not there, is not JSON or is something else. In a list, only the records."""
    try:
        with open(os.path.join(ROOT, name), encoding="utf-8") as f:
            j = json.load(f)
    except (OSError, ValueError):
        return []
    return [x for x in j if isinstance(x, dict)] if isinstance(j, list) else j if isinstance(j, dict) else []


def all_rows(lang, data=None):
    """The whole record, fused. data: {"hw": [...], "sw": [...], "yt": [...]} (tests); by default, the three files."""
    data = data or {k: load(f) for k, f in FILES}
    return fuse([row(k, x, lang) for k, _ in FILES for x in data[k]])


def home_rows(lang, latest=None):
    """The 4 most recent entries of latest.json."""
    j = latest if latest is not None else (load("latest.json") or {})
    return fuse([row(k, x, lang) for k, f in (("sw", "software"), ("hw", "hardware")) for x in (j.get(f) or [])])[:4]


def tags(r, lang):
    return " · ".join(TAG[lang][c] for c in r["k"])


def items(rows, lang, home=False):
    """<li> of a plain list: the short one of the home and the one without JavaScript."""
    out, prev = [], None
    for r in rows:
        dl = day(r["date"], lang) or rel(r["rel"], lang)
        same, prev = dl == prev, dl
        u, tag, src = link(r["url"]), tags(r, lang), r["by"] or r["cat"]
        cls = "bit-f" + (" is-mismo" if same and not home else "")
        out.append("<li>" + (f'<a class="{cls}" href="{esc(u)}" target="_blank" rel="noopener noreferrer">' if u else f'<span class="{cls}">')
                   + f'<span class="bit-d">{esc(dl or "—")}</span><span class="bit-t">{esc(r["t"])}'
                   + (f'<span class="bit-s">{esc(src)}</span>' if src and not home and src.lower() != tag.lower() else "")
                   + f'</span><span class="bit-g">{tag}</span><span class="bit-a">{ARR}</span>' + ("</a>" if u else "</span>") + "</li>")
    return "".join(out)


# ---------------------------------------------------------------- weeks (ISO: Monday to Sunday)
def week(iso):
    y, w, _ = datetime.date.fromisoformat(iso).isocalendar()
    return f"{y}-{w:02d}"


def monday(wk):
    return datetime.date.fromisocalendar(int(wk[:4]), int(wk[5:]), 1)


def span(wk, lang):
    """«del 30 de noviembre al 6 de diciembre de 2026» · «30 November to 6 December 2026»: only what changes is repeated."""
    a = monday(wk)
    b = a + datetime.timedelta(days=6)
    ma, mb, year = LONG[lang][a.month - 1], LONG[lang][b.month - 1], a.year != b.year
    if lang == "en":
        first = f"{a.day}" + (f" {ma}" if a.month != b.month else "") + (f" {a.year}" if year else "")
        return f"{first} to {b.day} {mb} {b.year}"
    first = f"{a.day}" + (f" de {ma}" if a.month != b.month else "") + (f" de {a.year}" if year else "")
    return f"del {first} al {b.day} de {mb} de {b.year}"


def many(n, lang):
    return f"{n} " + (("entry" if n == 1 else "entries") if lang == "en" else ("entrada" if n == 1 else "entradas"))


def ref(wk, k, lang):
    """Address of a week, with its filter: #semana-2026-51 · #semana-2026-51-equipo (EN: #week-…)."""
    return "#" + ("week-" if lang == "en" else "semana-") + wk + ("" if k == "all" else "-" + SLUG[lang][k])


def by_week(rows, k="all"):
    out = {}
    for r in rows:
        if r["date"] and (k == "all" or k in r["k"]):
            out.setdefault(week(r["date"]), []).append(r)
    return out


def front(rows):
    """(big, [medium, medium], brief) of a week. Big, in this order: the one marked "destacada": true · the one in both lists, Software and
    Equipment · the most recent with a picture · the most recent. Medium: another section if there is one, and if not another category."""
    if not rows:
        return None, [], []
    big = max(rows, key=lambda r: (r["star"], "sw" in r["k"] and "hw" in r["k"], bool(r["img"])))      # max: the first one of a tie
    rest, med, kinds, cats = [r for r in rows if r is not big], [], set(big["k"]), {big["cat"]}
    while rest and len(med) < 2:
        m = min(rest, key=lambda r: (not r["star"], r["k"][0] in kinds, r["cat"] in cats))
        med.append(m)
        rest = [r for r in rest if r is not m]
        kinds.update(m["k"])
        cats.add(m["cat"])
    return big, med, rest


def meta(r, lang):
    src = r["by"] or r["cat"]
    tag = tags(r, lang)
    return esc(day(r["date"], lang)) + (f" · {esc(src)}" if src and src.lower() != tag.lower() else "") + f' · <span class="alm-k">{tag}</span>'


def anchor(r):
    u = link(r["url"])
    return (f'<a href="{esc(u)}" target="_blank" rel="noopener noreferrer">{esc(r["t"])}</a>') if u else esc(r["t"])


def strip(weeks, sel, k, lang):
    """Density, one bar per week, newest first (the sheet turns it round: that way the scroll starts at today). The height is an attribute of the
    drawing, not a style. A week without entries keeps its place and is not a link."""
    if not weeks:
        return ""
    top, out = max(len(v) for v in weeks.values()), []
    d, last = monday(max(weeks)), monday(min(weeks))
    while d >= last:
        wk = week(d.isoformat())
        n = len(weeks.get(wk, ()))
        first = next((x for x in (d + datetime.timedelta(days=i) for i in range(7)) if x.day == 1), None)    # the week holding a day 1 carries the month
        m = ""
        if first:
            m = f'<b>{first.year}</b>' if first.month == 1 else f'<b>{(SHORT if lang == "en" else ROMAN)[first.month - 1]}</b>'
        if n:
            h = max(3, (n * 200 + top) // (2 * top))
            on = wk == sel
            name = ("Week " if lang == "en" else "Semana ") + f"{int(wk[5:])}, {span(wk, lang)}: {many(n, lang)}"
            out.append(f'<li><a href="{ref(wk, k, lang)}" data-f="{wk}" title="{name}"' + (' aria-current="true"' if on else ' tabindex="-1"')
                       + f'><svg viewBox="0 0 10 100" preserveAspectRatio="none" aria-hidden="true"><rect y="{100 - h}" width="10" height="{h}"/></svg></a>{m}</li>')
        else:
            out.append(f"<li>{m}</li>")
        d -= datetime.timedelta(days=7)
    return "".join(out)


def nav(wk, cls, word, k, lang):
    f = cls
    if not wk:
        return f'<span class="alm-nv alm-nv--{cls}"></span>'
    return f'<a class="alm-nv alm-nv--{cls}" href="{ref(wk, k, lang)}" data-f="{f}"><span>{word}</span>{ARR}</a>'


def head(weeks, sel, k, lang, today):
    en, order = lang == "en", sorted(weeks)
    i = order.index(sel)
    now = week(today) == sel
    s = span(sel, lang)
    return (nav(order[i - 1] if i else "", "prev", "Previous week" if en else "Semana anterior", k, lang)
            + f'<div class="alm-tit"><p class="alm-sobre">{"Week" if en else "Semana"} {int(sel[5:])}'
            + ((" · <b>this week, still open</b>" if en else " · <b>la semana en curso</b>") if now else "") + "</p>"
            + f'<h2 id="t-reg" tabindex="-1">{s[:1].upper() + s[1:]}</h2><p class="alm-n">{many(len(weeks[sel]), lang)}</p></div>'
            + nav(order[i + 1] if i + 1 < len(order) else "", "next", "Next week" if en else "Semana siguiente", k, lang))


def article(r, cls, lang):
    fig = f'<img src="{r["img"]}" alt="" loading="lazy">' if r["img"] and cls == "alm-gran" else ""
    if len(r["t"]) > 80:                   # a headline of six lines in the largest type is not read
        cls += " is-largo"
    return (f'<article class="{cls}">{fig}<p class="alm-m">{meta(r, lang)}</p><h3>{anchor(r)}</h3>'
            + (f'<p class="alm-s">{esc(r["s"])}</p>' if r["s"] else "") + "</article>")


def brief(rows, lang, cls):
    li = []
    for r in rows:
        u = link(r["url"])
        inner = f'<span>{esc(r["t"])}</span><small>{meta(r, lang)}</small>'
        li.append("<li>" + (f'<a href="{esc(u)}" target="_blank" rel="noopener noreferrer">{inner}</a>' if u else inner) + "</li>")
    return f'<ul class="{cls}">{"".join(li)}</ul>'


def plate(weeks, sel, k, lang):
    """The page of the week. A short one (up to 3 entries) ends with the headline of the previous week, so that it never looks broken."""
    en = lang == "en"
    big, med, rest = front(weeks[sel])
    n = len(weeks[sel])
    side = rest if len(rest) <= SIDE + 2 else rest[:SIDE]
    out = f'<div class="alm-pl alm-pl--{n if n < 4 else "n"}"><div class="alm-pr">{article(big, "alm-gran", lang)}'
    if med:
        out += '<div class="alm-med">' + "".join(article(m, "alm-me", lang) for m in med) + "</div>"
    out += "</div>"
    if side:
        out += f'<section class="alm-br"><h3 class="alm-r">{"In brief" if en else "En breve"}</h3>{brief(side, lang, "alm-l")}</section>'
    out += "</div>"
    if len(rest) > len(side):
        out += brief(rest[len(side):], lang, "alm-l alm-l--mas")
    older = [w for w in sorted(weeks) if w < sel]
    if n < 4 and older:
        r = front(weeks[older[-1]])[0]
        out += (f'<a class="alm-sig" href="{ref(older[-1], k, lang)}" data-f="sig"><small>{"The week before" if en else "La semana anterior"}, {span(older[-1], lang)}'
                f' · {many(len(weeks[older[-1]]), lang)}</small><span>{esc(r["t"])}</span>{ARR}</a>')
    return out


def shelf(rows, lang):
    """Courses without a reliable date: YouTube only says «hace 3 años», so they belong to no week and are counted apart."""
    n = sum(1 for r in rows if not r["date"])
    if not n:
        return ""
    if lang == "en":
        return (f'<p><b>{n}</b> courses have no week: all YouTube says of them is “3 years ago”, and no date is made up here.</p>'
                f'<a class="lnk" href="#courses" data-f="yt">See the courses{ARR}</a>')
    return (f'<p><b>{n}</b> cursos no tienen semana: de ellos YouTube solo dice «hace 3 años», y aquí no se inventa la fecha.</p>'
            f'<a class="lnk" href="#cursos" data-f="yt">Ver los cursos{ARR}</a>')


def counts(rows):
    return {"all": len(rows), **{k: sum(1 for r in rows if k in r["k"]) for k in ("hw", "sw", "yt")}}


def paint(rows, lang, today, sel=None, k="all"):
    """Every part of the page for one state (the browser: CabraLog.paint). sel None = the newest week."""
    weeks = by_week(rows, k)
    if not weeks:
        return {"n": counts(rows), "sel": "", "strip": "", "head": "", "plate": "", "shelf": shelf(rows, lang)}
    if sel not in weeks:
        order = sorted(weeks)
        sel = next((w for w in reversed(order) if not sel or w < sel), order[0])
    return {"n": counts(rows), "sel": sel, "strip": strip(weeks, sel, k, lang), "head": head(weeks, sel, k, lang, today),
            "plate": plate(weeks, sel, k, lang), "shelf": shelf(rows, lang)}
