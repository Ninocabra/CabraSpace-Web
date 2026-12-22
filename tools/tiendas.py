"""Productos NUEVOS en las tiendas de los fabricantes (muchas marcas no los anuncian en ningún blog).

Uso desde el scraper:
    state = load_state(STATE_FILE)
    items, new_state, health = collect(state)
    ...registrar los items...
    save_state(STATE_FILE, new_state)      # DESPUÉS: si algo falla antes, la próxima pasada los repite

A mano (no toca nada salvo con --save):  python tools/tiendas.py [--state F] [--save]

Cómo decide qué es nuevo
- La «foto» de cada tienda (`seen`) es el conjunto de identidades vistas ALGUNA VEZ. Solo crece: un producto
  que desaparece y vuelve no es nuevo, y un catálogo a medias no puede provocar cientos de falsos nuevos.
- Shopify / WordPress: nuevo = no visto + creado hace <= 45 días.
- Borrador largo (Shopify): no visto + publicado hace <= 45 días + creado hace <= 365. Las republicaciones quedan
  fuera por dos vías: si ya se vendía, está en la foto; y si se retiró antes de la primera foto, suele tener más de
  un año (medido el 22-12-2026: Explore Scientific 2022, Lunt 509 días; el borrador real de SynLink, 119 días).
  En la primera pasada no hay foto con la que distinguirlos: solo cuenta la fecha de creación.
- Sitemap: sin fechas fiables, nuevo = no visto. La primera pasada solo hace la foto.

Cuando Shopify limita (429, Retry-After: 60) lo hace en todas sus tiendas a la vez (medido el 22-12-2026: 28
peticiones simultáneas -> 429 en las siete). Por eso van en fila, con pausa, y al primer 429 se deja el resto para
la pasada siguiente. Sin ALPN en el TLS también responde 429, aunque se vaya despacio: ver _tls_context.

Los datos remotos no son de fiar: solo https del host esperado, tamaños acotados y textos saneados.
"""
import argparse
import copy
import html
import json
import os
import re
import ssl
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import datetime, timedelta, timezone

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
SOURCES_FILE = os.path.join(TOOLS_DIR, "tiendas_fuentes.json")
STATE_FILE = os.path.join(TOOLS_DIR, "tiendas_estado.json")

NEW_MAX_AGE_DAYS = 45      # igual que MFG_BLOG_MAX_AGE_DAYS del scraper
DRAFT_MAX_AGE_DAYS = 365   # borrador largo: creado como mucho hace un año
SHRINK_RATIO = 0.6         # por debajo de este tamaño relativo, el catálogo se da por incompleto
SHRINK_ACCEPT_READS = 8    # ...salvo que se repita tantas lecturas seguidas
SHRINK_ACCEPT_DAYS = 3     # ...y durante estos días: entonces la tienda ha encogido de verdad
MAX_NEW = 25               # más novedades que esto en una pasada = rediseño de la web
MAX_PAGES = 12             # páginas de catálogo por tienda (Celestron necesita 6)
MAX_TITLE_PAGES = 8        # fichas que se abren por tienda y pasada; el resto espera a la siguiente
PAGE_ATTEMPTS = 3          # pasadas que se reintenta una ficha que no abre
MAX_BYTES = 12 * 1024 * 1024
MAX_LISTING = 2 * 1024 * 1024   # de una página de listado HTML
MAX_TITLE = 160
MAX_BODY = 2000
REQUEST_TIMEOUT = 15       # s por petición
TOTAL_BUDGET = 75          # s para pedir cosas; una petición en curso puede apurar algo más
HARD_LIMIT = 90            # s tras los que collect devuelve lo que haya
SHOPIFY_PAUSE = 0.6        # s entre peticiones a Shopify
WORKERS = 5

HEADERS = {   # sin Accept, varias tiendas responden 403 (ver fetch_feed_items en scraper_equipment.py)
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json,application/xml;q=0.9,text/html;q=0.8,*/*;q=0.7",
    "Accept-Language": "en-US,en;q=0.9",
}


class StoreError(Exception):
    """Lectura no utilizable: la foto se queda como está."""


class FetchError(StoreError):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


class OutOfTime(StoreError):
    """Se acabó el presupuesto de la pasada (no es culpa de la página que tocaba)."""


# ---------------------------------------------------------------- red

def _same_site(url, host):
    """https y exactamente el host esperado (con o sin www), sin usuario ni puerto."""
    try:
        parts = urllib.parse.urlsplit(url)
        port = parts.port
    except ValueError:
        return False
    if parts.scheme != "https" or "@" in parts.netloc or port not in (None, 443) or re.search(r'[\s"<>]', url):
        return False
    return (parts.hostname or "").lower().removeprefix("www.") == host.lower().removeprefix("www.")


class _SameSiteRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _same_site(newurl, urllib.parse.urlsplit(req.full_url).hostname or ""):
            raise FetchError("redirige fuera del sitio esperado", code)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _tls_context():
    """Certificado y host verificados, y ALPN «http/1.1» como hace urllib cuando no se le pasa contexto.

    Sin ALPN, Shopify responde 429 a todo (medido el 22-12-2026 alternando peticiones: 429/200/429/200).
    """
    ctx = ssl.create_default_context()
    ctx.set_alpn_protocols(["http/1.1"])
    return ctx


_opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=_tls_context()), _SameSiteRedirects())


def http_fetch(url, timeout):
    """(cuerpo en bytes, cabeceras en minúsculas). Lanza FetchError si la respuesta no es completa y correcta."""
    start = time.monotonic()
    try:
        with _opener.open(urllib.request.Request(url, headers=HEADERS), timeout=timeout) as resp:
            headers = {k.lower(): v for k, v in resp.headers.items()}
            if resp.status != 200:
                raise FetchError(f"HTTP {resp.status}", resp.status)
            chunks, size = [], 0
            while True:
                chunk = resp.read1(65536)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_BYTES:
                    raise FetchError("respuesta demasiado grande")
                if time.monotonic() - start > timeout:
                    raise FetchError("respuesta demasiado lenta")
                chunks.append(chunk)
    except StoreError:
        raise
    except urllib.error.HTTPError as e:
        raise FetchError(f"HTTP {e.code}", e.code) from None
    except Exception as e:   # URLError, timeout, TLS, IncompleteRead...
        raise FetchError(f"{type(e).__name__}: {e}"[:200]) from None
    declared = headers.get("content-length", "")
    if declared.isdigit() and int(declared) != size:
        raise FetchError(f"respuesta truncada ({size} de {declared} bytes)")
    return b"".join(chunks), headers


class _Client:
    """`fetch` con el presupuesto de tiempo de la pasada."""

    def __init__(self, fetch, deadline):
        self.fetch, self.deadline = fetch, deadline

    def get(self, url):
        left = self.deadline - time.monotonic()
        if left < 1:
            raise OutOfTime("sin tiempo en esta pasada")
        body, headers = self.fetch(url, min(REQUEST_TIMEOUT, left))
        if len(body) > MAX_BYTES:
            raise FetchError("respuesta demasiado grande")
        return body, headers


# ---------------------------------------------------------------- texto y fechas

def clean_text(raw, limit):
    """Texto plano: sin etiquetas, entidades, caracteres de control ni espacios repetidos."""
    text = str(raw or "")[:200_000]
    text = re.sub(r"(?is)<(script|style)\b[^>]*>.*?(?:</\1\s*>|\Z)", " ", text)
    text = re.sub(r"<[^<>]*>", " ", text)
    text = html.unescape(html.unescape(text))      # Sharpstar codifica dos veces (&amp;amp;)
    text = re.sub(r"<[^<>]*>", " ", text)          # etiquetas que venían escapadas
    text = "".join(" " if unicodedata.category(c) in ("Cc", "Zl", "Zp") else c
                   for c in text if unicodedata.category(c) != "Cf" and c not in "<>")
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def parse_date(raw):
    """Fecha con zona (sin zona = UTC) o None."""
    try:
        d = datetime.fromisoformat(str(raw))
    except ValueError:
        return None
    return d.replace(tzinfo=timezone.utc) if d.tzinfo is None else d.astimezone(timezone.utc)


def _norm(title):
    return " ".join(re.findall(r"[^\W_]+", title.lower()))


# ---------------------------------------------------------------- lectura de catálogos
# Un registro: keys (identidades), url, title, body, created, published, kind_text (tipo + etiquetas)

def _load_json(body):
    try:
        return json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise StoreError("JSON inválido o truncado") from None


def read_shopify(src, client):
    host, records, size = src["host"], {}, 250
    for page in range(1, MAX_PAGES + 1):
        if page > 1:
            time.sleep(SHOPIFY_PAUSE)
        data = _load_json(client.get(f"https://{host}{src.get('path', '/products.json')}?limit={size}&page={page}")[0])
        products = data.get("products") if isinstance(data, dict) else None
        if not isinstance(products, list):
            raise StoreError("respuesta sin lista de productos")
        for p in products:
            if not isinstance(p, dict) or not p.get("id") or not p.get("handle"):
                continue
            title = clean_text(p.get("title"), MAX_TITLE)
            if not title:
                continue
            handle = str(p["handle"])[:300]
            tags = p.get("tags") or []
            tags = tags if isinstance(tags, list) else str(tags).split(",")
            records[str(p["id"])] = {
                # también el handle: una reimportación del catálogo cambia los id pero no las direcciones
                "keys": [str(p["id"]), "h:" + handle.lower()],
                "url": f"https://{host}/products/{urllib.parse.quote(handle, safe='%')}",
                "title": title, "slug": handle.lower(),
                "type": clean_text(p.get("product_type"), 80),
                "tags": [str(t).strip().lower() for t in tags],
                "body": p.get("body_html"),
                "created": parse_date(p.get("created_at")), "published": parse_date(p.get("published_at")),
            }
        if len(products) < size:
            return list(records.values())
    raise StoreError(f"catálogo de más de {MAX_PAGES} páginas")


def read_wordpress(src, client):
    host, records, size, received, total = src["host"], {}, 100, set(), None
    for page in range(1, MAX_PAGES + 1):
        try:
            body, headers = client.get(f"https://{host}/wp-json/wp/v2/{src.get('type', 'product')}?per_page={size}&page={page}"
                                       "&_fields=id,date,link,title,excerpt")
        except FetchError as e:
            if page > 1 and e.status == 400:     # WordPress: página posterior a la última
                if total is not None and len(received) < total * 0.95:
                    raise StoreError(f"catálogo incompleto ({len(received)} de {total})") from None
                return list(records.values())
            raise
        products = _load_json(body)
        if not isinstance(products, list):
            raise StoreError("respuesta sin lista de productos")
        total = str(headers.get("x-wp-total", ""))
        total = int(total) if total.isdigit() else None
        received.update(str(p.get("id")) for p in products if isinstance(p, dict))
        for p in products:
            if (not isinstance(p, dict) or not p.get("id") or len(str(p.get("link"))) > 500
                    or not _same_site(str(p.get("link")), host)):
                continue
            title = clean_text((p.get("title") or {}).get("rendered"), MAX_TITLE)
            if not title:
                continue
            path = urllib.parse.urlsplit(p["link"]).path.strip("/").lower()
            date = parse_date(p.get("date"))
            records[str(p["id"])] = {
                "keys": [str(p["id"]), "h:" + path], "url": p["link"], "title": title,
                "slug": path.rsplit("/", 1)[-1], "type": "", "tags": [],
                "body": (p.get("excerpt") or {}).get("rendered"), "created": date, "published": date,
            }
        if len(products) < size or (total is not None and page * size >= total):
            if total is not None and len(received) < total * 0.95:
                raise StoreError(f"catálogo incompleto ({len(received)} de {total})")
            return list(records.values())
    raise StoreError(f"catálogo de más de {MAX_PAGES} páginas")


def _sitemap_urls(body):
    if b"<!DOCTYPE" in body or b"<!ENTITY" in body:
        raise StoreError("sitemap con DTD")
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        raise StoreError("XML inválido o truncado") from None
    if root.tag.rsplit("}", 1)[-1] != "urlset":
        raise StoreError("no es un sitemap de páginas")
    return [(loc.text or "").strip() for loc in root.iter()
            if isinstance(loc.tag, str) and loc.tag.rsplit("}", 1)[-1] == "loc"]


def _page_links(body, base):
    """Enlaces absolutos de una página de listado (webs sin sitemap útil)."""
    links = re.findall(r"""<a\b[^<>]{0,2000}?\bhref\s*=\s*["']([^"'<>]{1,500})["']""",
                       body[:MAX_LISTING].decode("utf-8", "replace"), re.I)
    urls = []
    for link in links:
        try:
            urls.append(urllib.parse.urldefrag(urllib.parse.urljoin(base, html.unescape(link).strip()))[0])
        except ValueError:
            continue
    return urls


def read_sitemap(src, client):
    host = src["host"]
    base = f"https://{host}{src.get('path', '/sitemap.xml')}"
    body = client.get(base)[0]
    urls = _page_links(body, base) if src.get("html") else _sitemap_urls(body)
    product = re.compile(src["product"], re.I)
    exclude = re.compile(src["exclude"], re.I) if src.get("exclude") else None
    prefer, records = src.get("prefer"), {}
    for url in urls:
        if len(url) > 500 or not _same_site(url, host):
            continue
        path = urllib.parse.urlsplit(url).path
        m = product.search(path)
        if not m or (exclude and exclude.search(path)):
            continue
        key = m.group(1).lower()
        if key not in records or (prefer and path.startswith(prefer)):
            records[key] = {"keys": [key], "url": url, "title": "", "type": "", "tags": [], "body": "",
                            "slug": key.rsplit("/", 1)[-1], "created": None, "published": None}
    return list(records.values())


def read_product_page(src, rec, client):
    """Título y descripción de la ficha (og:title / <title>); si no hay título útil, el de la dirección."""
    if src.get("titles") is False:      # la web no deja abrir sus fichas a programas: no se insiste
        rec["title"] = slug_title(rec["slug"])
        return
    text = client.get(rec["url"])[0][:1_000_000].decode("utf-8", "replace")
    meta = {}
    for tag in re.findall(r"<meta\b[^<>]{0,4000}>", text, re.I):
        attrs = {k.lower(): a or b for k, a, b in re.findall(r"([\w:-]+)\s*=\s*(?:\"([^\"]*)\"|'([^']*)')", tag)}
        name = (attrs.get("property") or attrs.get("name") or "").lower()
        if attrs.get("content"):
            meta.setdefault(name, attrs["content"])
    plain = re.search(r"<title\b[^>]{0,500}>([^<]{0,2000})", text, re.I)
    title = ""
    for raw in (meta.get("og:title"), plain and plain.group(1)):
        title = clean_text(raw, 400)
        if src.get("title_strip"):
            title = re.sub(src["title_strip"], "", title, flags=re.I).strip()
        if title:
            break
    rec["title"] = clean_text(title, MAX_TITLE) or slug_title(rec["slug"])
    rec["body"] = meta.get("og:description") or meta.get("description") or ""


def slug_title(slug):
    return clean_text(re.sub(r"[-_]+", " ", urllib.parse.unquote(slug)), MAX_TITLE)


READERS = {"shopify": read_shopify, "wordpress": read_wordpress, "sitemap": read_sitemap}


# ---------------------------------------------------------------- qué NO es un producto nuevo
# Conservador: ante la duda pasa, porque decide el dueño en el correo.

# «used» en mitad de una frase puede ser otra cosa («can be used with...»): solo como marca inicial, final o entre corchetes
_SECOND_HAND = re.compile(
    r"\b(refurbished|renewed|open[\s-]?box|pre[\s-]?owned|second[\s-]?hand|b[\s-]stock)\b"
    r"|^\W*used\b|[\[(]\s*used\s*[\])]|[-–]\s*used\s*$", re.I)
_NOT_GEAR = re.compile(
    r"\b(e-?gift|gift)\s*(card|certificate|voucher)s?\b"
    r"|\bwarranty\b|\bshipping (protection|insurance)\b|\b(repair|cleaning|tuning|upgrade|installation) service\b"
    r"|\bcare(\s*(plan|\+))?\s*$"
    r"|\b(replacement|spare)\b|\bmotherboard\b"
    r"|\b(t-?shirt|hoodie|sweatshirt|polo shirt|beanie|baseball cap|mug|stickers?|key\s?(chain|ring)|emblem|tote bag)s?\b",
    re.I)
_PACK = re.compile(r"^\W*bundle\b|\bbundle\W*$|\bfull package\b|\bimaging package\b|\b\d[\d,.]*[\s-]?pack\b", re.I)
_REGION = re.compile(
    r"\s*(?:[-–,|/]\s*)?(?:[(\[]\s*(?:for\s+)?(?:US|USA|EU|UK|AU|JP|CN|KR|Europe|Japan|Australia)"
    r"(?:\s+(?:plug|version|edition|warehouse|stock|only))?\s*[)\]]"
    r"|\b(?:US|USA|EU|UK|AU|JP|CN|KR)\s+(?:plug|version|edition|warehouse|stock|only))\s*$", re.I)


def is_noise(title, slug="", type_="", tags=()):
    """Usado, tarjetas regalo, garantías/servicios, recambios, ropa, packs."""
    # a veces solo lo dice la dirección: «ZenithStar 103» es /products/refurbished-zenithstar-103
    if _SECOND_HAND.search(title) or _SECOND_HAND.search(slug.replace("-", " ")):
        return True
    if "discontinued" in tags or any(t.endswith("_outlet") for t in tags):
        return True
    if _NOT_GEAR.search(title) or re.search(r"\b(warranty|gift card|shipping protection)\b", type_, re.I):
        return True
    # «FF90 APO Refractor/FF90 APO Bundle» (ZWO) es el producto con el pack como opción: solo cae si todo es pack
    return all(_PACK.search(part) for part in title.split("/"))


def is_repackaged(title, known):
    """Combinación («X + Y», «X & Y») o variante de región de un producto que ya estaba en el catálogo."""
    region = _REGION.sub("", title)
    if region != title and _norm(region) in known:
        return True
    return any(_norm(title[:m.start()]) in known for m in re.finditer(r"\s(?:\+|&|and)\s", title))


# ---------------------------------------------------------------- agrupar variantes de un lanzamiento

def _family_tokens(title, brand):
    skip = set(_norm(brand).split()) | {"the", "for", "with", "and", "of", "a", "new"}
    return [t for t in _norm(title).split() if t not in skip]


def same_family(a, b, brand):
    ta, tb = _family_tokens(a, brand), _family_tokens(b, brand)
    if not ta or not tb:
        return False
    sa, sb = set(ta), set(tb)
    # «Atlas Solar Filter» / «Atlas Dual Band Filter»: misma gama y mismo tipo de cosa
    if ta[0] == tb[0] and ta[-1] == tb[-1] and len(sa) > 1 and len(sb) > 1:
        return True
    return len(sa & sb) / len(sa | sb) >= 0.6


def _group_title(titles):
    words = [t.split() for t in titles]
    short = min(len(w) for w in words)
    pre = 0
    while pre < short and len({w[pre].lower() for w in words}) == 1:
        pre += 1
    post = 0
    while post < short - pre and len({w[-1 - post].lower() for w in words}) == 1:
        post += 1
    middles = [" ".join(w[pre:len(w) - post]) for w in words]
    if pre and all(middles):
        common = " ".join(words[0][:pre] + (words[0][-post:] if post else []))
        title = f"{common}: {', '.join(middles)}"
        if len(title) <= MAX_TITLE:
            return title
    more = f" (y {len(titles) - 1} más)"
    return clean_text(titles[0], MAX_TITLE - len(more)) + more


def build_items(src, found):
    """found: [(registro, fecha del item, día del lanzamiento)] -> items, uno por familia y día."""
    groups = []
    for rec, date, day in sorted(found, key=lambda f: (f[2], f[0]["title"], f[0]["url"])):
        for g in groups:
            if g[0][2] == day and same_family(g[0][0]["title"], rec["title"], src["brand"]):
                g.append((rec, date, day))
                break
        else:
            groups.append([(rec, date, day)])
    items = []
    for g in groups:
        first = g[0][0]
        title, body = first["title"], clean_text(first["body"], MAX_BODY)
        if len(g) > 1:
            title = _group_title([r["title"] for r, _, _ in g])
            names = "; ".join(f"{r['title']} ({r['url']})" for r, _, _ in g)
            body = f"{len(g)} productos del mismo lanzamiento: {names}. {body}".strip()
            # los nombres mandan sobre el tope: son lo que no se puede perder al agrupar
            body = clean_text(body, max(MAX_BODY, len(names) + 100))
        items.append({
            "id": first["url"], "title": title, "url": first["url"], "date": max(d for _, d, _ in g),
            "source": f"{src['brand']} (tienda)", "brand": src["brand"], "via": src.get("via"),
            "is_youtube": False, "is_mfg": True, "is_store": True, "body_content": body,
        })
    return sorted(items, key=lambda i: i["date"], reverse=True)


# ---------------------------------------------------------------- comparar con la foto

def _day(date, now):
    return min(date, now).strftime("%Y-%m-%d")    # un reloj adelantado no crea fechas futuras


def _novelty_date(rec, now, first_run):
    """Fecha con la que se publica el item, o None si no es novedad."""
    recent = now - timedelta(days=NEW_MAX_AGE_DAYS)
    created, published = rec["created"], rec["published"]
    if created is None:                 # fecha ilegible en algo no visto: ante la duda pasa
        return None if first_run else _day(now, now)
    if created >= recent:
        return _day(created, now)
    if (not first_run and published and published >= recent
            and created >= now - timedelta(days=DRAFT_MAX_AGE_DAYS)):
        return _day(published, now)     # borrador largo que sale ahora
    return None


def _avalanche_limit(src, count):
    return src.get("max_new") or min(MAX_NEW, max(10, int(count * 0.4)))


def compare(src, old, records, now, client):
    """(items, nuevo estado de la tienda, aviso o None). `old` no se modifica."""
    count, stamp = len(records), now.strftime("%Y-%m-%dT%H:%M:%SZ")
    first_run = not old.get("seen")
    if not count:
        raise StoreError("catálogo vacío")
    if first_run and count < src.get("min", 1):
        raise StoreError(f"primera foto demasiado pequeña ({count} productos, se esperaban al menos {src['min']})")

    st = {k: v for k, v in old.items() if k != "shrink"}
    if not first_run and count < old["count"] * SHRINK_RATIO:
        shrink = old.get("shrink") or {"since": stamp, "reads": 0}
        shrink = {"since": shrink["since"], "reads": shrink["reads"] + 1}
        since = parse_date(shrink["since"]) or now
        if shrink["reads"] < SHRINK_ACCEPT_READS or now - since < timedelta(days=SHRINK_ACCEPT_DAYS):
            return [], dict(old, shrink=shrink), f"catálogo encogido ({count} de {old['count']}): se conserva la foto"
        # encogió de verdad: se acepta el tamaño nuevo, pero `seen` no pierde nada

    seen = set(old.get("seen", ()))
    fresh = [r for r in records if not any(k in seen for k in r["keys"])]
    warning, found, waiting, attempts = None, [], set(), {}

    if src["kind"] == "sitemap":
        fresh = [] if first_run else [r for r in fresh if not is_noise(slug_title(r["slug"]), r["slug"])]
        if len(fresh) > _avalanche_limit(src, count):
            names = ", ".join(r["slug"] for r in fresh[:3])
            warning = f"{len(fresh)} direcciones nuevas de golpe (¿rediseño?): foto actualizada, sin avisos. P. ej.: {names}"
            fresh = []
        old_attempts = old.get("attempts", {})
        fresh.sort(key=lambda r: (old_attempts.get(r["keys"][0], 0), r["keys"][0]))
        today = _day(now, now)
        for i, rec in enumerate(fresh):
            key = rec["keys"][0]
            tries = old_attempts.get(key, 0)
            if i >= MAX_TITLE_PAGES and src.get("titles") is not False:
                waiting.add(key)
            else:
                try:
                    read_product_page(src, rec, client)
                except OutOfTime:
                    waiting.add(key)
                except FetchError as e:
                    if tries + 1 < PAGE_ATTEMPTS:
                        waiting.add(key)
                        tries += 1
                    elif e.status in (404, 410):
                        continue            # la ficha no existe: anunciarla sería un enlace roto
                    else:
                        rec["title"] = slug_title(rec["slug"])
            if key in waiting:              # no entra en la foto: se reintenta en la próxima pasada
                if tries:
                    attempts[key] = tries
            elif not is_noise(rec["title"], rec["slug"]):
                found.append((rec, today, today))
    else:
        known = set()
        candidates = []
        fresh_ids = {id(r) for r in fresh}
        for rec in records:
            date = _novelty_date(rec, now, first_run) if id(rec) in fresh_ids else None
            if date is None:
                known.add(_norm(rec["title"]))
            else:
                candidates.append((rec, date))
        # la variante de región también sobra si el modelo base llega en la misma pasada
        bases = known | {_norm(r["title"]) for r, _ in candidates if not _REGION.search(r["title"])}
        for rec, date in candidates:
            if is_noise(rec["title"], rec["slug"], rec["type"], rec["tags"]):
                continue
            if is_repackaged(rec["title"], bases):
                continue
            found.append((rec, date, _day(rec["published"] or now, now)))
        if len(found) > _avalanche_limit(src, count):
            names = ", ".join(r["title"] for r, _, _ in found[:3])
            warning = f"{len(found)} productos nuevos de golpe (¿rediseño?): foto actualizada, sin avisos. P. ej.: {names}"
            found = []

    for rec in records:
        if rec["keys"][0] not in waiting:
            seen.update(rec["keys"])
    st.update(seen=sorted(seen), count=count, last_ok=stamp)
    st.pop("attempts", None)
    if attempts:
        st["attempts"] = attempts
    return build_items(src, found), st, warning


# ---------------------------------------------------------------- pasada completa

def load_sources(path=None):
    with open(path or SOURCES_FILE, encoding="utf-8") as f:
        return json.load(f)["tiendas"]


def _run_store(src, old, now, client):
    """(items, estado, nº leídos, error). Ningún fallo de una tienda sale de aquí."""
    count = 0
    try:
        if not re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", src["host"]):
            raise StoreError("host no válido en tiendas_fuentes.json")
        records = READERS[src["kind"]](src, client)
        count = len(records)
        try:
            items, state, warning = compare(src, old, records, now, client)
        except StoreError:
            count = 0       # leída pero inservible: cuenta como fallo, o nunca se avisaría
            raise
        return items, state, count, warning, None
    except OutOfTime as e:       # no cuenta como intento: la próxima pasada empieza por ella
        return [], None, count, str(e), None
    except StoreError as e:
        return [], old, count, str(e), getattr(e, "status", None)
    except Exception as e:
        return [], old, count, f"{type(e).__name__}: {e}"[:200], None


def collect(state, now=None, fetch=None):
    """(items, new_state, health). No escribe en disco ni modifica `state`.

    fetch(url, timeout) -> (bytes, cabeceras en minúsculas); lanza FetchError si falla.
    health: [(nombre, nº de productos leídos, error/aviso o None)]
    """
    now = now or datetime.now(timezone.utc)
    now = now.replace(tzinfo=timezone.utc) if now.tzinfo is None else now.astimezone(timezone.utc)
    stamp = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    new_state = copy.deepcopy(state) if state else {}
    stores = new_state.setdefault("stores", {})
    try:
        sources = [s for s in load_sources() if isinstance(s, dict) and s.get("brand") and s.get("host")]
    except Exception as e:
        return [], new_state, [("tiendas_fuentes.json", 0, f"{type(e).__name__}: {e}"[:200])]

    client = _Client(fetch or http_fetch, time.monotonic() + TOTAL_BUDGET)
    results = {}

    def run(src):
        results[src["host"]] = r = _run_store(src, stores.get(src["host"], {}), now, client)
        return r

    def run_shopify(queue):
        for i, src in enumerate(queue):
            if i:
                time.sleep(SHOPIFY_PAUSE)
            if run(src)[4] == 429:
                for rest in queue[i + 1:]:
                    results[rest["host"]] = ([], None, 0, "aplazada: Shopify está limitando esta IP (429)", None)
                return

    # Las que llevan más tiempo sin intentarse, primero: ni un 429 ni la falta de tiempo dejan siempre fuera a las mismas
    queue = sorted(sources, key=lambda s: stores.get(s["host"], {}).get("last_try", ""))
    shopify = [s for s in queue if s.get("kind") == "shopify"]
    pool = ThreadPoolExecutor(max_workers=WORKERS)
    jobs = [pool.submit(run_shopify, shopify)] if shopify else []
    jobs += [pool.submit(run, s) for s in queue if s.get("kind") != "shopify"]
    wait(jobs, timeout=HARD_LIMIT)
    pool.shutdown(wait=False, cancel_futures=True)
    results = dict(results)      # lo que acabe después de aquí ya no cuenta

    items, health = [], []
    for src in sources:
        got, st, count, error, _ = results.get(src["host"], ([], None, 0, "sin tiempo en esta pasada", None))
        health.append((src["brand"], count, error))
        items += got
        if st is not None:       # None = no se llegó a intentar
            stores[src["host"]] = dict(st, last_try=stamp)
    return items, new_state, health


# ---------------------------------------------------------------- estado en disco

def load_state(path):
    """Estado guardado; {} si no existe. Si está dañado lanza ValueError: tratarlo como vacío perdería la foto."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return {}
    if not isinstance(data, dict) or not isinstance(data.get("stores", {}), dict):
        raise ValueError(f"estado de tiendas con formato inesperado: {path}")
    return data


def save_state(path, state):
    """Escritura atómica: o el fichero entero nuevo o el anterior."""
    folder = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(prefix=".tiendas_", suffix=".tmp", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            json.dump(state, f, ensure_ascii=False, indent=1, sort_keys=True)   # una clave por línea: diffs pequeños
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, 0o644)     # mkstemp crea 0600
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def main(argv=None):
    ap = argparse.ArgumentParser(description="Productos nuevos en las tiendas de los fabricantes")
    ap.add_argument("--state", default=STATE_FILE, help="fichero de estado (se lee; solo se escribe con --save)")
    ap.add_argument("--save", action="store_true", help="guarda la foto nueva en --state")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    start = time.monotonic()
    items, state, health = collect(load_state(args.state))
    for it in items:
        print(f"{it['date']}  {it['source']}: {it['title']}\n            {it['url']}")
    print(f"\n{len(items)} productos nuevos en {time.monotonic() - start:.1f} s")
    for name, count, error in health:
        print(f"  {name:<20} {count:>5} productos  {error or 'ok'}")
    if args.save:
        save_state(args.state, state)
        print(f"Estado guardado en {args.state}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
