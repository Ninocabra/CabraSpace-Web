"""Second layer against stored XSS in the published JSON (novedades.json, equipamiento.json).

Scraped titles and summaries come from Reddit, forums, YouTube and LLM output: untrusted. The web pages escape
everything they paint (esc()/link()); this module also keeps HTML tags and non-http(s) URLs out of the JSON
itself, so any other consumer (catalogo_productos.md, a future page) gets clean data.

Only real tags are removed: '<' and '>' used as text ("RMS < 0.5", "Script > Utilities") are kept.
`url` and `id` are never rewritten (id == url is the dedup key); an invalid url is blanked.

It also corrects, in the Spanish texts and in the tags, the words that the automatic translation invents (ERRATAS, D6 of 22-12-2026:
«manquellas de polvo» for dust donuts). Only words that do not exist in Spanish go there: a debatable translation is not corrected here.
Any other field, «destacada» included, goes through untouched.

`date`: a day that is not one, or is ahead of today, becomes today (fix_date).
"""
import datetime
import re

SAFE_URL = re.compile(r'^https?://[^\s"<>]+$', re.I)
_TAG = re.compile(r'</?[A-Za-z!][^<>]*>')
_OPEN = re.compile(r'<[/A-Za-z!].*\Z', re.S)   # an unclosed '<tag...' that no '>' ever completes
_KEEP = ('url', 'id')

# (what comes, what stays). In order: the first one fixes the gender of the article too. The capital of the first letter is kept.
ERRATAS = [(re.compile(a, re.I), b) for a, b in (
    (r'\blos molestos manquellas de polvo\b', 'las molestas motas de polvo'),
    (r'\bmanquellas\b', 'motas'),
    (r'\bmotes de (polvo)\b', r'motas de \1'),
    (r'\bastrogr[aá]fo(s?)\b', r'astrógrafo\1'),
    (r'\btelescopolos\b', 'telescopios'),
    (r'\bautoc closer\b', 'enfocador automático'),
    (r'\bautoclosers\b', 'enfocadores automáticos'),
    (r'\boculares (?:eyecuativo|eyecutivo)s?\b', 'oculares'),
    (r'\bla eclips\b', 'el eclipse'),
    (r'\bcámara astrophotography\b', 'cámara de astrofotografía'),
)]


def fix_es(v):
    """Corrects the invented words of a Spanish text (or of a list of them)."""
    if isinstance(v, list):
        return [fix_es(x) for x in v]
    if not isinstance(v, str):
        return v

    def put(m, new):
        t = m.expand(new)
        return t[:1].upper() + t[1:] if m.group(0)[:1].isupper() else t
    for rx, new in ERRATAS:
        v = rx.sub(lambda m: put(m, new), v)
    return v


def _clean(v):
    if isinstance(v, str):
        prev = None
        while prev != v:          # to a fixpoint: removing a tag can recompose '<scr<b>ipt>' into a new one
            prev, v = v, _TAG.sub('', v)
        return _OPEN.sub('', v)   # what survives a fixpoint has no closing '>': drop the unclosed tail
    if isinstance(v, list):
        return [_clean(x) for x in v]
    if isinstance(v, dict):
        return {k: _clean(x) for k, x in v.items()}
    return v


def fix_date(v, today=None):
    """The day of a piece of news. One that is not a day would leave it out of every week of the Bitácora, and one ahead of today would open the
    page in the future: it takes the day it came in, as the robots already do when a feed brings none. One day of grace, for the time zones."""
    today = today or datetime.datetime.now(datetime.timezone.utc).date()
    try:
        d = datetime.date.fromisoformat(v) if re.fullmatch(r"\d{4}-\d\d-\d\d", v) else None
    except (TypeError, ValueError):
        d = None
    return v if d and d.year >= 2000 and d <= today + datetime.timedelta(days=1) else today.isoformat()


def sanitize_item(item):
    out = {k: (v if k in _KEEP else _clean(v)) for k, v in item.items()}
    for k in out:
        if k.endswith('_es') or k == 'tags':
            out[k] = fix_es(out[k])
    if 'date' in out:
        out['date'] = fix_date(out['date'])
    if 'url' in out:
        u = str(out.get('url') or '').strip()
        out['url'] = u if SAFE_URL.match(u) else ''
    return out


def sanitize_db(data):
    """Sanitizes the list IN PLACE (callers keep using the same list afterwards) and returns it."""
    data[:] = [sanitize_item(x) if isinstance(x, dict) else x for x in data]
    return data
