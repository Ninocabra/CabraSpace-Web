"""Second layer against stored XSS in the published JSON (novedades.json, equipamiento.json).

Scraped titles and summaries come from Reddit, forums, YouTube and LLM output: untrusted. The web pages escape
everything they paint (esc()/link()); this module also keeps HTML tags and non-http(s) URLs out of the JSON
itself, so any other consumer (catalogo_productos.md, a future page) gets clean data.

Only real tags are removed: '<' and '>' used as text ("RMS < 0.5", "Script > Utilities") are kept.
`url` and `id` are never rewritten (id == url is the dedup key); an invalid url is blanked.
"""
import re

SAFE_URL = re.compile(r'^https?://[^\s"<>]+$', re.I)
_TAG = re.compile(r'</?[A-Za-z!][^<>]*>')
_OPEN = re.compile(r'<[/A-Za-z!].*\Z', re.S)   # an unclosed '<tag...' that no '>' ever completes
_KEEP = ('url', 'id')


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


def sanitize_item(item):
    out = {k: (v if k in _KEEP else _clean(v)) for k, v in item.items()}
    if 'url' in out:
        u = str(out.get('url') or '').strip()
        out['url'] = u if SAFE_URL.match(u) else ''
    return out


def sanitize_db(data):
    """Sanitizes the list IN PLACE (callers keep using the same list afterwards) and returns it."""
    data[:] = [sanitize_item(x) if isinstance(x, dict) else x for x in data]
    return data
