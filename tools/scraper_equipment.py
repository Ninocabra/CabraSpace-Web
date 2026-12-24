import os
import json
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime
import re
import sys
import ssl
import time
import urllib.error
from sanear import SAFE_URL, sanitize_db
import email.utils

# Curación por correo (candidatas): módulo hermano en tools/. Ver tools/CURACION.md.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import curacion
import filtro_equipo as fe
import salud_fuentes
import tiendas
from filtro_equipo import extract_known_models, is_duplicate_product_introduction

# TLS con verificación de certificado y de nombre de host (A6, 02-12-2026). Antes se desactivaba «por seguridad con
# los servidores de los fabricantes»; el 02-12-2026 22 de los 24 hosts de las fuentes validaron con el contexto por defecto
# (los otros 2 no respondieron al apretón TLS desde el PC de Nino). Si una fuente concreta falla por certificado, se verá en el log.
ssl_context = ssl.create_default_context()

# Redefine print to handle Windows encoding issues with emojis
_original_print = print
def print(*args, **kwargs):
    cleaned_args = []
    for arg in args:
        if isinstance(arg, str):
            encoding = getattr(sys.stdout, 'encoding', 'utf-8') or 'utf-8'
            cleaned_args.append(arg.encode(encoding, errors='replace').decode(encoding))
        else:
            cleaned_args.append(arg)
    _original_print(*cleaned_args, **kwargs)

# Database and Scraping Config
DB_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "equipamiento.json")
MAX_ITEMS_TO_PROCESS = 20  # Process max 20 new items per run (12 se quedaba corto al sumar prensa)
MAX_DB_SIZE = 250         # ~4-5 meses de historial con el nuevo volumen
# Prioridad de canales oficiales sobre terceros (reviewers/foros):
MAX_OTHER_ITEMS = 5       # Tope de items de fuentes NO oficiales por run (reserva capacidad para oficiales)
MAX_PRESS_ITEMS = 6       # Tope de items de PRENSA especializada / Google News por run
PRESS_MAX_AGE_DAYS = 7    # Prensa: una semana (Google News ya filtra con when:7d)
# Ventana de antigüedad. Los BLOGS/releases oficiales publican poco (Celestron ~mensual,
# William Optics esporádico), así que un anuncio de marca no caduca en 2 semanas: ventana amplia.
# Todo lo demás (YouTube oficial incluido, reviewers, foros) publica a diario: ventana corta para
# no captar contenido viejo como novedad. La dedup por URL evita re-añadir el backfill inicial.
MFG_BLOG_MAX_AGE_DAYS = 45  # Solo blogs/releases oficiales (is_mfg y NO YouTube)
OTHER_MAX_AGE_DAYS = 3      # YouTube oficial, reviewers y foros
# Cascada de IA: distinguir error de credencial (deshabilitar ya) de error transitorio (reintentar).
AUTH_ERROR = "AUTH_ERROR"     # Sentinela: HTTP 401/403/404 (key inválida o modelo inexistente)
AI_FAIL_LIMIT = 2             # Nº de fallos transitorios consecutivos antes de deshabilitar un proveedor
# User-Agent de navegador: sin él, el WAF de Groq (Cloudflare) responde 403 (error 1010).
BROWSER_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

# Load Centralized YouTubers/Creators
TOOLS_DIR = os.path.dirname(__file__)
CREATORES_FILE = os.path.join(TOOLS_DIR, "creadores.json")
YOUTUBE_SOURCES = []
if os.path.exists(CREATORES_FILE):
    try:
        with open(CREATORES_FILE, "r", encoding="utf-8") as f:
            creators_data = json.load(f)
            for c in creators_data:
                YOUTUBE_SOURCES.append({
                    "name": c["name"],
                    "url": f"https://www.youtube.com/feeds/videos.xml?channel_id={c['channel_id']}",
                    "is_youtube": True,
                    "is_mfg": False
                })
    except Exception as e:
        print(f"Error loading creadores.json: {e}")

# Fallback default list if json file is missing
if not YOUTUBE_SOURCES:
    YOUTUBE_SOURCES = [
        {"name": "Adam Block", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCrN82DzPssKUZj2ltFz00VQ", "is_youtube": True, "is_mfg": False},
        {"name": "Cuiv, The Lazy Geek", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCZ5qRydYf3lMJ9A63cvsSEA", "is_youtube": True, "is_mfg": False},
        {"name": "The Space Koala", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCToyE26Iy4-gwi4BowKWClQ", "is_youtube": True, "is_mfg": False},
        {"name": "SetiAstro", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCHeW7wuxfjhMmymXC9KqIbg", "is_youtube": True, "is_mfg": False},
        {"name": "Patriot Astro", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCyf4zn4wd-W4FnBwV98-jXw", "is_youtube": True, "is_mfg": False},
        {"name": "Utah Desert Remote Observatories", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCAP_JNj5koMchEFXnhirwnQ", "is_youtube": True, "is_mfg": False},
        {"name": "Lukomatico", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCBTXZYuFWQ6lx51L4GeY0Lw", "is_youtube": True, "is_mfg": False},
        {"name": "TAIC", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCiR5AmROq4YcXF8hCxxZQ-g", "is_youtube": True, "is_mfg": False},
        {"name": "View into Space", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCW1F7nyBqtNTzaSWcrpx9LQ", "is_youtube": True, "is_mfg": False},
        {"name": "Nebula Photos", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCO_gBdHekc74feh0bWqKJ1Q", "is_youtube": True, "is_mfg": False},
        {"name": "Astro Academy", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UC56nUa0BeuHUsE3TM0MCpFg", "is_youtube": True, "is_mfg": False},
        {"name": "Natural Portraits", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCQrYBVmH3Gz9IO5ryXIGhdw", "is_youtube": True, "is_mfg": False},
        {"name": "Astrocitas", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCO7DwcTu__SZs1a65W99SFA", "is_youtube": True, "is_mfg": False},
        {"name": "Astrotivissa", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCIOTjw9A7ckpkCEbdowmV_g", "is_youtube": True, "is_mfg": False},
        {"name": "Naztronomy", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UC5L9FO_dFC5ypLPDk1kwopQ", "is_youtube": True, "is_mfg": False},
        {"name": "Astrocity", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCQ-_45PTOmE3ukoWHvmmjoA", "is_youtube": True, "is_mfg": False},
        {"name": "Ed Ting", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCEQnX-WohTBNGBV5gdhAS5w", "is_youtube": True, "is_mfg": False},
        {"name": "Dylan O'Donnell", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCgOf4wBnoGg8WHHHr_h4otQ", "is_youtube": True, "is_mfg": False},
        {"name": "Astrobackyard", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCn3npsPixgoi_xLdCg9J-LQ", "is_youtube": True, "is_mfg": False}
    ]

# MFG-SOURCES-JSON-BEGIN
def load_mfg_sources():
    """Carga las fuentes de canales OFICIALES de fabricantes desde fabricantes_fuentes.json.
    Cada entrada puede tener 'rss' y/o 'youtube_channel_id'; se genera una fuente por cada uno.
    Devuelve [] si el fichero falta o está vacío (entonces se usa el fallback hardcodeado)."""
    fuentes_file = os.path.join(TOOLS_DIR, "fabricantes_fuentes.json")
    sources = []
    if os.path.exists(fuentes_file):
        try:
            with open(fuentes_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            for m in data:
                name = (m.get("name") or "").strip()
                if not name:
                    continue
                if m.get("rss"):
                    sources.append({"name": name, "url": m["rss"], "is_youtube": False, "is_mfg": True})
                if m.get("youtube_channel_id"):
                    sources.append({
                        "name": f"{name} (YouTube)",
                        "url": f"https://www.youtube.com/feeds/videos.xml?channel_id={m['youtube_channel_id']}",
                        "is_youtube": True, "is_mfg": True
                    })
        except Exception as e:
            print(f"Error loading fabricantes_fuentes.json: {e}")
    return sources

# Canales OFICIALES de fabricantes (preferidos). Se cargan del JSON; añadir uno = editar el JSON.
MFG_SOURCES = load_mfg_sources()

# Fuentes comunitarias (foros): Stargazers Lounge, r/astrophotography y r/telescopes se quitaron el 22-12-2026:
# 403, 404 o 429 en las 40 ejecuciones de Actions medidas (12 al 22-12), ni un solo item.

# Fallback hardcodeado: solo se usa si fabricantes_fuentes.json falta o está vacío.
if not MFG_SOURCES:
    MFG_SOURCES = [
        {"name": "ZWO", "url": "https://www.zwoastro.com/feed/", "is_youtube": False, "is_mfg": True},
        {"name": "Pegasus Astro", "url": "https://pegasusastro.com/feed/", "is_youtube": False, "is_mfg": True},
        {"name": "Player One Astronomy", "url": "https://player-one-astronomy.com/feed/", "is_youtube": False, "is_mfg": True},
        {"name": "PrimaLuceLab", "url": "https://www.primalucelab.com/blog/feed/", "is_youtube": False, "is_mfg": True},
        {"name": "Planewave", "url": "https://planewave.com/feed/", "is_youtube": False, "is_mfg": True},
        {"name": "William Optics", "url": "https://williamoptics.com/blogs/news.atom", "is_youtube": False, "is_mfg": True},
        {"name": "Celestron", "url": "https://www.celestron.com/blogs/news.atom", "is_youtube": False, "is_mfg": True},
        {"name": "Sky-Watcher USA", "url": "https://www.skywatcherusa.com/blogs/news.atom", "is_youtube": False, "is_mfg": True},
        {"name": "Explore Scientific", "url": "https://explorescientific.com/blogs/news.atom", "is_youtube": False, "is_mfg": True},
        {"name": "Lunt Solar Systems", "url": "https://luntsolarsystems.com/blogs/news.atom", "is_youtube": False, "is_mfg": True},
        {"name": "Askar / Sharpstar (YouTube)", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCx5_u4lWL-h4AaWHfWUShNQ", "is_youtube": True, "is_mfg": True},
        {"name": "ToupTek Astro (YouTube)", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCW18EYF2VsFbqAsx6wUT3fw", "is_youtube": True, "is_mfg": True},
        {"name": "ZWO (YouTube)", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCAmDsyAh8Y0BeCN2Gs5pxrg", "is_youtube": True, "is_mfg": True},
        {"name": "QHYCCD (YouTube)", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCnnNYIoCenqfQS7viiex9ww", "is_youtube": True, "is_mfg": True},
        {"name": "Svbony (YouTube)", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCPY-1ni4gqa83qmFEujXFIw", "is_youtube": True, "is_mfg": True}
    ]

# PRESS-SOURCES-BEGIN
# Prensa especializada y Google News: cubre los ANUNCIOS de las marcas (lanzamientos, notas de prensa)
# que los blogs oficiales publican tarde o nunca y que antes solo llegaban vía youtubers.
# Medido 13-11-2026: blogs oficiales con <=1 entrada en 14 días; Google News, 19-27 por consulta.
def load_press_sources():
    fuentes_file = os.path.join(TOOLS_DIR, "prensa_fuentes.json")
    sources = []
    if not os.path.exists(fuentes_file):
        return sources
    try:
        with open(fuentes_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        for m in data:
            name = (m.get("name") or "").strip()
            if not name:
                continue
            if m.get("google_news"):
                es = m.get("lang") == "es"
                base = ("https://news.google.com/rss/search?hl=es&gl=ES&ceid=ES:es&q=" if es
                        else "https://news.google.com/rss/search?hl=en-US&gl=US&ceid=US:en&q=")
                url = base + urllib.parse.quote(m["google_news"])
            elif m.get("rss"):
                url = m["rss"]
            else:
                continue
            sources.append({"name": name, "url": url, "is_youtube": False, "is_mfg": False, "is_press": True})
    except Exception as e:
        print(f"Error loading prensa_fuentes.json: {e}")
    return sources

PRESS_SOURCES = load_press_sources()
# PRESS-SOURCES-END

# Composición final. El orden no afecta a la prioridad: main() reordena (oficiales, prensa, resto).
SOURCES = MFG_SOURCES + PRESS_SOURCES + YOUTUBE_SOURCES
# MFG-SOURCES-JSON-END


GITHUB_REPOS = [
    {"name": "N.I.N.A.", "repo": "isbeorn/nina", "category_es": "SOFTWARE", "category_en": "SOFTWARE"},
    {"name": "PHD2 Guiding", "repo": "OpenPHDGuiding/phd2", "category_es": "SOFTWARE", "category_en": "SOFTWARE"},
    {"name": "INDI Library", "repo": "indilib/indi", "category_es": "SOFTWARE", "category_en": "SOFTWARE"},
    {"name": "Stellarium", "repo": "Stellarium/stellarium", "category_es": "SOFTWARE", "category_en": "SOFTWARE"},
    {"name": "SetiAstro SAS", "repo": "setiastro/setiastrosuite", "category_es": "SOFTWARE", "category_en": "SOFTWARE"}
]

GITLAB_REPOS = [
    {"name": "Siril", "project": "free-astro/siril", "category_es": "SOFTWARE", "category_en": "SOFTWARE"}
]

# content:encoded de RSS 2.0 (WordPress/QHY) — cuerpo completo del post.
CONTENT_ENCODED_TAG = '{http://purl.org/rss/1.0/modules/content/}encoded'

def _strip_html(text):
    """Quita etiquetas HTML y colapsa espacios. Sirve para pasar el cuerpo del feed a la IA
    sin gastar presupuesto de tokens en markup."""
    if not text:
        return ""
    text = re.sub(r'<[^<>]+>', ' ', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

MAX_FEED_BYTES = 10 * 1024 * 1024
FEED_ERRORS = {}      # nombre de la fuente -> error de su última lectura (para tools/salud_fuentes.py)

def fetch_feed_items(source_info):
    """Fetches and parses items from a single RSS or Atom feed (TLS certificate and host are verified)."""
    url = source_info["url"]
    is_youtube = source_info["is_youtube"]

    # CRÍTICO: sin la cabecera 'Accept', los blogs OFICIALES sobre Shopify/Cloudflare
    # (Celestron, William Optics, Sky-Watcher, Explore Scientific, Lunt...) responden 403 y
    # devuelven 0 items. Eso hacía que el equipamiento real cayera silenciosamente a reviewers
    # de YouTube y foros. Verificado: con Accept + Accept-Language pasan a 200 OK.
    headers = {
        'User-Agent': BROWSER_UA,
        'Accept': 'application/atom+xml,application/rss+xml,application/xml;q=0.9,text/xml;q=0.8,*/*;q=0.7',
        'Accept-Language': 'en-US,en;q=0.9'
    }
    req = urllib.request.Request(url, headers=headers)

    try:
        with urllib.request.urlopen(req, context=ssl_context, timeout=12) as response:
            xml_data = response.read(MAX_FEED_BYTES + 1)
            if len(xml_data) > MAX_FEED_BYTES:
                raise ValueError("feed demasiado grande")

        root = ET.fromstring(xml_data)
        tag_name = root.tag
        results = []

        # Atom XML Feed (YouTube and Shopify Feeds like Celestron/William Optics)
        if "feed" in tag_name.lower():
            ns = {
                'atom': 'http://www.w3.org/2005/Atom'
            }

            entries = root.findall('atom:entry', ns)
            for entry in entries:
                title_el = entry.find('atom:title', ns)
                title = title_el.text.strip() if title_el is not None and title_el.text else ""

                link_el = entry.find('atom:link[@rel="alternate"]', ns)
                if link_el is None:
                    link_el = entry.find('atom:link', ns)
                link = link_el.attrib.get('href', '').strip() if link_el is not None else ""

                pub_date_el = entry.find('atom:published', ns)
                if pub_date_el is None:
                    pub_date_el = entry.find('atom:updated', ns)
                pub_date_str = pub_date_el.text.strip() if pub_date_el is not None and pub_date_el.text else ""

                author = source_info["name"]

                # Format: "2026-06-02T15:00:00+00:00" -> "2026-06-02"
                date_formatted = pub_date_str.split('T')[0] if 'T' in pub_date_str else datetime.now().strftime("%Y-%m-%d")

                # Cuerpo del post (atom <content>/<summary>) -> contexto para que la IA distinga
                # un anuncio de producto de ruido de blog (eventos, star parties, ofertas).
                body_el = entry.find('atom:content', ns)
                if body_el is None:
                    body_el = entry.find('atom:summary', ns)
                body_content = _strip_html(body_el.text) if body_el is not None else ""

                if title and SAFE_URL.match(link):
                    results.append({
                        "id": link,
                        "title": title,
                        "url": link,
                        "date": date_formatted,
                        "source": author,
                        "is_youtube": is_youtube,
                        "is_mfg": source_info.get("is_mfg", False),
                        "body_content": body_content
                    })

        # RSS 2.0 Feed
        else:
            channel = root.find('channel')
            if channel is not None:
                items = channel.findall('item')
                for item in items:
                    title = item.find('title').text.strip() if item.find('title') is not None and item.find('title').text else ""
                    link = item.find('link').text.strip() if item.find('link') is not None and item.find('link').text else ""
                    pub_date_str = item.find('pubDate').text.strip() if item.find('pubDate') is not None and item.find('pubDate').text else ""

                    # parsedate_to_datetime acepta «GMT», «+0000», «-0500»... El parser anterior solo
                    # entendía «+hhmm»: con «GMT» (Google News y muchos WordPress) caía a la fecha de
                    # HOY y colaba artículos viejos como novedad.
                    try:
                        dt = email.utils.parsedate_to_datetime(pub_date_str)
                        date_formatted = dt.strftime("%Y-%m-%d")
                    except Exception:
                        date_formatted = datetime.now().strftime("%Y-%m-%d")

                    # Cuerpo del post (RSS content:encoded / description) -> contexto para la IA.
                    body_el = item.find(CONTENT_ENCODED_TAG)
                    if body_el is None:
                        body_el = item.find('description')
                    body_content = _strip_html(body_el.text) if body_el is not None else ""

                    item_source = source_info["name"]
                    # Google News: el título llega como «Titular - Medio». Separamos el medio para
                    # mostrarlo como fuente (Space.com, Sky at Night...) en lugar de «Google News».
                    if "news.google.com" in url and " - " in title:
                        title, publisher = title.rsplit(" - ", 1)
                        title, item_source = title.strip(), publisher.strip()

                    if title and SAFE_URL.match(link):
                        results.append({
                            "id": link,
                            "title": title,
                            "url": link,
                            "date": date_formatted,
                            "source": item_source,
                            "is_press": source_info.get("is_press", False),
                            "is_youtube": is_youtube,
                            "is_mfg": source_info.get("is_mfg", False),
                            "body_content": body_content
                        })
        return results
    except Exception as e:
        print(f"Error fetching feed '{source_info['name']}': {e}")
        FEED_ERRORS[source_info['name']] = str(e)
        return []

def fetch_github_release(repo_info):
    """Fetches the latest release for a GitHub repository."""
    repo = repo_info["repo"]
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }
    req = urllib.request.Request(url, headers=headers)

    try:
        with urllib.request.urlopen(req, context=ssl_context, timeout=12) as response:
            data = json.loads(response.read().decode('utf-8'))

        tag = data.get('tag_name', '')
        name = data.get('name', '')
        pub_date = data.get('published_at', '')
        html_url = data.get('html_url', '')
        body = data.get('body', '')

        date_formatted = pub_date.split('T')[0] if 'T' in pub_date else datetime.now().strftime("%Y-%m-%d")
        version_title = name if name else tag

        if html_url:
            return {
                "id": html_url,
                "title": f"{repo_info['name']} Release {version_title}",
                "url": html_url,
                "date": date_formatted,
                "source": f"GitHub Releases ({repo_info['name']})",
                "is_youtube": False,
                "is_mfg": True,
                "body_content": body
            }
    except Exception as e:
        print(f"Error fetching GitHub release for '{repo}': {e}")

    return None

def fetch_gitlab_release(repo_info):
    """Fetches the latest release for a GitLab repository."""
    project = repo_info["project"]
    project_encoded = urllib.parse.quote_plus(project)
    url = f"https://gitlab.com/api/v4/projects/{project_encoded}/releases"
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }
    req = urllib.request.Request(url, headers=headers)

    try:
        with urllib.request.urlopen(req, context=ssl_context, timeout=12) as response:
            data = json.loads(response.read().decode('utf-8'))

        if data and isinstance(data, list):
            latest = data[0]
            tag = latest.get('tag_name', '')
            name = latest.get('name', '')
            released_at = latest.get('released_at', '')
            description = latest.get('description', '')

            date_formatted = released_at.split('T')[0] if 'T' in released_at else datetime.now().strftime("%Y-%m-%d")
            version_title = name if name else tag
            html_url = f"https://gitlab.com/{project}/-/releases/{tag}"

            return {
                "id": html_url,
                "title": f"{repo_info['name']} Release {version_title}",
                "url": html_url,
                "date": date_formatted,
                "source": f"GitLab Releases ({repo_info['name']})",
                "is_youtube": False,
                "is_mfg": True,
                "body_content": description
            }
    except Exception as e:
        print(f"Error fetching GitLab release for '{project}': {e}")

    return None

def load_database():
    """Loads the database of equipment updates."""
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading DB: {e}")
            return []
    return []

def save_database(data):
    """Saves the database to the JSON file."""
    sanitize_db(data)   # in place: the caller's list (catalog .md, etc.) is clean too
    try:
        with open(DB_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"Successfully saved {len(data)} items to database.")
    except Exception as e:
        print(f"Error saving DB: {e}")

# Mismo encargo para los dos proveedores de tipo chat (DeepSeek y Groq).
CHAT_SYSTEM_PROMPT = """You are an expert astrophotographer and astrophotography equipment specialist.
Analyze the provided resource (video, blog post, or forum topic).
Decide if this resource is directly relevant to astrophotography equipment news, new product announcements, hardware releases, firmware updates, software for capturing (like ASIAIR, N.I.N.A., Pegasus Unity, EKOS/INDI, etc.), or detailed reviews of astrophotography equipment (telescopes, mounts, cameras, filters, focusers, rotators, adapters, observatory gear).

CRITICAL FILTERING AND VALIDATION RULES:
1. STRICTLY REJECT ALL SELF-REFERENCED FORUM/REDDIT POSTS:
   - Reject posts/threads where a user is showing off or sharing their personal equipment purchase, acquisition, or unboxing (e.g., "My new AM5 mount has arrived!", "Look at my new telescope setup", "Unboxing my new camera").
   - Reject posts showcasing user-taken astrophotography images (e.g., "First light with my new camera", "NGC 7000 taken with my new telescope", "Testing my new mount on M31").
   - Reject posts about custom DIY projects, 3D printing custom parts, custom DIY mounts, or personal telescope modifications unless they are commercialized, mass-produced products being launched.
   - Reject posts that are general troubleshooting, support requests, or questions on how to use a product (e.g., "Why is my mount not guiding?", "Help with Seestar polar alignment").
2. ONLY ACCEPT COMMERCIAL RELEASES AND OFFICIAL NEWS:
   - Only accept posts/threads about official new commercial product releases or announcements by manufacturers (e.g., ZWO, Celestron, Pegasus Astro, Sky-Watcher, Askar, Player One, etc.), legitimate product leaks/rumors of upcoming commercial gear, or professional/detailed reviews of newly released commercial gear.
   - A thread/post is valid ONLY if it refers to a brand new commercial product that is being released to the market and discussed/referenced by other sources, NOT a single user's personal DIY build or personal purchase.
3. If the resource violates any rejection rule or does not contain general commercial new product announcement/news/reviews, mark relevant = false.

""" + fe.CONTENT_TYPE_GUIDE + """

You MUST respond ONLY with a JSON object matching this schema:
{
  "relevant": boolean,
  "content_type": "new_product" | "update" | "review" | "tutorial" | "sale" | "event" | "other",
  "title_es": "A clean, natural Spanish title (translated and adapted, no excessive emojis or YouTube clickbait), in Spanish sentence case: capital letter only on the first word and on proper names and brands",
  "title_en": "A refined, clean title in English",
  "summary_es": "A technical summary in Spanish of 2-3 sentences detailing what this equipment, review, or update is about",
  "summary_en": "A concise technical summary in English of 2-3 sentences",
  "category_es": "TELESCOPIOS" | "CÁMARAS" | "MONTURAS" | "ACCESORIOS" | "SOFTWARE",
  "category_en": "TELESCOPES" | "CAMERAS" | "MOUNTS" | "ACCESSORIES" | "SOFTWARE",
  "tags": ["array of up to 6 specific equipment keywords, including the brand (e.g. ZWO, Pegasus, Sky-Watcher, Celestron) and product type"]
}
Do not include any explanation or markdown formatting (like ```json). Respond with the raw JSON object."""


def safe_error(e):
    """Descripción de un fallo de red SIN el texto de la excepción: puede traer la URL de Gemini (con la clave) y
    los registros de Actions son públicos."""
    return f"HTTP {e.code}" if isinstance(e, urllib.error.HTTPError) else type(e).__name__


def ai_verdict(item, res, provider):
    """Respuesta de la IA -> registro para la Bitácora (con `content_type`) o {"skipped": True, ...}.
    Sin un `relevant` válido lanza ValueError: es una respuesta rota (fallo transitorio), no un rechazo."""
    relevant = res.get('relevant')
    if isinstance(relevant, str):
        relevant = {'true': True, 'false': False}.get(relevant.strip().lower())
    if not isinstance(relevant, bool):
        raise ValueError("respuesta sin 'relevant'")
    content_type = fe.normalize_content_type(res.get('content_type'))
    if not relevant:
        print(f"Skipping off-topic resource ({provider}): '{item['title']}' is not related to astrophotography equipment.")
        return {"skipped": True, "content_type": content_type}
    tags = res.get('tags')
    return {
        "id": item['url'],
        "title_es": res.get('title_es') or res.get('titulo_es') or item['title'],
        "title_en": res.get('title_en') or item['title'],
        "summary_es": res.get('summary_es') or res.get('resumen_es') or "",
        "summary_en": res.get('summary_en') or res.get('resumen_en') or "",
        "category_es": (res.get('category_es') or res.get('categoria_es') or "ACCESORIOS").upper(),
        "category_en": (res.get('category_en') or res.get('categoria_en') or "ACCESSORIES").upper(),
        "date": item['date'],
        "url": item['url'],
        "tags": [str(t) for t in tags] if isinstance(tags, list) else [],
        "content_type": content_type,      # decide si se publica; se guarda para que la dedup sepa qué fue un anuncio
    }


def process_with_gemini(item, api_key):
    """Uses the Gemini 2.5 API with responseSchema to translate, summarize, and filter equipment relevance."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-lite:generateContent?key={api_key}"

    body_content = item.get("body_content", "")
    body_prompt = ""
    if body_content:
        body_trimmed = body_content[:1500] + "..." if len(body_content) > 1500 else body_content
        body_prompt = f"\nRelease Notes / Details:\n{body_trimmed}\n"

    prompt = f"""
    You are an expert astrophotographer and astrophotography equipment specialist.
    Analyze the following resource.

    Title: "{item['title']}"
    Source/Creator: "{item['source']}"
    URL: {item['url']}
    {body_prompt}

    Decide if this resource is directly relevant to astrophotography equipment news, new product announcements, hardware releases, firmware updates, software for capturing (like ASIAIR, N.I.N.A., Pegasus Unity, EKOS/INDI, etc.), or detailed reviews of astrophotography equipment (telescopes, mounts, cameras, filters, focusers, rotators, adapters, observatory gear).

    CRITICAL FILTERING AND VALIDATION RULES:
    1. STRICTLY REJECT ALL SELF-REFERENCED FORUM/REDDIT POSTS:
       - Reject posts/threads where a user is showing off or sharing their personal equipment purchase, acquisition, or unboxing (e.g., "My new AM5 mount has arrived!", "Look at my new telescope setup", "Unboxing my new camera").
       - Reject posts showcasing user-taken astrophotography images (e.g., "First light with my new camera", "NGC 7000 taken with my new telescope", "Testing my new mount on M31").
       - Reject posts about custom DIY projects, 3D printing custom parts, custom DIY mounts, or personal telescope modifications unless they are commercialized, mass-produced products being launched.
       - Reject posts that are general troubleshooting, support requests, or questions on how to use a product (e.g., "Why is my mount not guiding?", "Help with Seestar polar alignment").
    2. ONLY ACCEPT COMMERCIAL RELEASES AND OFFICIAL NEWS:
       - Only accept posts/threads about official new commercial product releases or announcements by manufacturers (e.g., ZWO, Celestron, Pegasus Astro, Sky-Watcher, Askar, Player One, etc.), legitimate product leaks/rumors of upcoming commercial gear, or professional/detailed reviews of newly released commercial gear.
       - A thread/post is valid ONLY if it refers to a brand new commercial product that is being released to the market and discussed/referenced by other sources, NOT a single user's personal DIY build or personal purchase.
    3. If the resource violates any rejection rule or does not contain general commercial new product announcement/news/reviews, mark relevant = false.

    {fe.CONTENT_TYPE_GUIDE}

    Return the response as a JSON object matching the requested schema.
    """

    payload = {
        "contents": [{
            "parts": [{
                "text": prompt
            }]
        }],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseSchema": {
                "type": "OBJECT",
                "properties": {
                    "relevant": {
                        "type": "BOOLEAN",
                        "description": "True if directly relevant to astrophotography equipment, reviews, firmware/software updates, or hardware news. False otherwise."
                    },
                    "content_type": {"type": "STRING", "enum": list(fe.CONTENT_TYPES)},
                    "title_es": {
                        "type": "STRING",
                        "description": "Título en español limpio y natural (traducido y adaptado, sin emojis excesivos ni clickbait de YouTube). Mayúscula solo en la primera palabra y en los nombres propios y marcas, como se escribe en español: «ZWO lanza una oferta de vacaciones», no «ZWO Lanza Oferta de Vacaciones»."
                    },
                    "title_en": {
                        "type": "STRING",
                        "description": "A refined, clean title in English."
                    },
                    "summary_es": {
                        "type": "STRING",
                        "description": "Resumen técnico de 2 o 3 frases en español detallando de qué trata este equipamiento, análisis o actualización."
                    },
                    "summary_en": {
                        "type": "STRING",
                        "description": "A concise technical summary in English of 2 to 3 sentences."
                    },
                    "category_es": {
                        "type": "STRING",
                        "enum": ["TELESCOPIOS", "CÁMARAS", "MONTURAS", "ACCESORIOS", "SOFTWARE"]
                    },
                    "category_en": {
                        "type": "STRING",
                        "enum": ["TELESCOPES", "CAMERAS", "MOUNTS", "ACCESSORIES", "SOFTWARE"]
                    },
                    "tags": {
                        "type": "ARRAY",
                        "items": {"type": "STRING"},
                        "description": "Lista de hasta 6 palabras clave específicas del equipamiento (incluyendo obligatoriamente la marca como ZWO, Pegasus, Sky-Watcher, Celestron, etc. y el tipo de producto como Refractor, CMOS, EQ, Filtro, ASIAIR)."
                    }
                },
                "required": ["relevant", "content_type", "title_es", "title_en", "summary_es", "summary_en", "category_es", "category_en", "tags"]
            }
        }
    }

    headers = {'Content-Type': 'application/json', 'User-Agent': BROWSER_UA}
    data = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(url, data=data, headers=headers, method='POST')

    max_retries = 3
    retry_delay = 6.0

    for attempt in range(max_retries):
        try:
            with urllib.request.urlopen(req, context=ssl_context, timeout=45) as response:
                res_data = json.loads(response.read().decode('utf-8'))

            text_response = res_data['candidates'][0]['content']['parts'][0]['text']
            gemini_result = json.loads(text_response)

            return ai_verdict(item, gemini_result, 'Gemini')

        except urllib.error.HTTPError as he:
            if he.code in [429, 503, 504] and attempt < max_retries - 1:
                print(f"Gemini API returned HTTP {he.code}. Retrying in {retry_delay}s (Attempt {attempt+1}/{max_retries})...")
                time.sleep(retry_delay)
                retry_delay *= 2  # Exponential backoff
            elif he.code in (401, 403, 404):
                print(f"Gemini API credencial/modelo inválido (HTTP {he.code}). Revisa GEMINI_API_KEY o el nombre del modelo.")
                return AUTH_ERROR
            else:
                print(f"Error calling Gemini API for '{item['title']}': {safe_error(he)}")
                return None
        except Exception as e:
            print(f"Error calling Gemini API for '{item['title']}': {safe_error(e)}")
            return None

def clean_json_text(text):
    """Cleans markdown code block wraps (like ```json ... ```) from a text response."""
    text = text.strip()
    if text.startswith("```"):
        first_line_end = text.find("\n")
        if first_line_end != -1:
            text = text[first_line_end:].strip()
        else:
            text = text[3:].strip()
    if text.endswith("```"):
        text = text[:-3].strip()
    return text

def process_with_deepseek(item, api_key):
    """Uses the DeepSeek API to translate, summarize, and filter equipment relevance as fallback."""
    url = "https://api.deepseek.com/chat/completions"

    system_prompt = CHAT_SYSTEM_PROMPT

    body_content = item.get("body_content", "")
    body_prompt = ""
    if body_content:
        body_trimmed = body_content[:1500] + "..." if len(body_content) > 1500 else body_content
        body_prompt = f"\nRelease Notes / Details:\n{body_trimmed}\n"

    user_prompt = f"""Title: "{item['title']}"
Source/Creator: "{item['source']}"
URL: {item['url']}
{body_prompt}"""

    payload = {
        "model": "deepseek-chat",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        "response_format": {
            "type": "json_object"
        },
        "stream": False
    }

    headers = {
        'Content-Type': 'application/json',
        'Authorization': f'Bearer {api_key}',
        'User-Agent': BROWSER_UA
    }
    data = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(url, data=data, headers=headers, method='POST')

    max_retries = 3
    retry_delay = 4.0

    for attempt in range(max_retries):
        try:
            with urllib.request.urlopen(req, context=ssl_context, timeout=15) as response:
                res_data = json.loads(response.read().decode('utf-8'))

            text_response = res_data['choices'][0]['message']['content'].strip()
            text_response = clean_json_text(text_response)
            deepseek_result = json.loads(text_response)

            return ai_verdict(item, deepseek_result, 'DeepSeek')

        except urllib.error.HTTPError as he:
            if he.code in [429, 503, 504] and attempt < max_retries - 1:
                print(f"DeepSeek API returned HTTP {he.code}. Retrying in {retry_delay}s (Attempt {attempt+1}/{max_retries})...")
                time.sleep(retry_delay)
                retry_delay *= 2
            elif he.code in (401, 403, 404):
                print(f"DeepSeek API credencial/modelo inválido (HTTP {he.code}). Revisa DEEPSEEK_API_KEY.")
                return AUTH_ERROR
            else:
                print(f"Error calling DeepSeek API for '{item['title']}': {safe_error(he)}")
                return None
        except Exception as e:
            print(f"Error calling DeepSeek API for '{item['title']}': {safe_error(e)}")
            return None


def process_with_groq(item, api_key):
    """Uses the Groq API (Llama 3.1 8B) to translate, summarize, and filter equipment relevance as fallback."""
    url = "https://api.groq.com/openai/v1/chat/completions"

    system_prompt = CHAT_SYSTEM_PROMPT

    body_content = item.get("body_content", "")
    body_prompt = ""
    if body_content:
        body_trimmed = body_content[:1500] + "..." if len(body_content) > 1500 else body_content
        body_prompt = f"\nRelease Notes / Details:\n{body_trimmed}\n"

    user_prompt = f"""Title: "{item['title']}"
Source/Creator: "{item['source']}"
URL: {item['url']}
{body_prompt}"""

    payload = {
        "model": "llama-3.1-8b-instant",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        "response_format": {
            "type": "json_object"
        },
        "stream": False
    }

    headers = {
        'Content-Type': 'application/json',
        'Authorization': f'Bearer {api_key}',
        'User-Agent': BROWSER_UA
    }
    data = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(url, data=data, headers=headers, method='POST')

    max_retries = 3
    retry_delay = 4.0

    for attempt in range(max_retries):
        try:
            with urllib.request.urlopen(req, context=ssl_context, timeout=15) as response:
                res_data = json.loads(response.read().decode('utf-8'))

            text_response = res_data['choices'][0]['message']['content'].strip()
            text_response = clean_json_text(text_response)
            groq_result = json.loads(text_response)

            return ai_verdict(item, groq_result, 'Groq')

        except urllib.error.HTTPError as he:
            if he.code in [429, 503, 504] and attempt < max_retries - 1:
                print(f"Groq API returned HTTP {he.code}. Retrying in {retry_delay}s (Attempt {attempt+1}/{max_retries})...")
                time.sleep(retry_delay)
                retry_delay *= 2
            elif he.code in (401, 403, 404):
                print(f"Groq API credencial/modelo inválido (HTTP {he.code}). Revisa GROQ_API_KEY (regenérala en console.groq.com).")
                return AUTH_ERROR
            else:
                print(f"Error calling Groq API for '{item['title']}': {safe_error(he)}")
                return None
        except Exception as e:
            print(f"Error calling Groq API for '{item['title']}': {safe_error(e)}")
            return None


# Load manufacturers and keywords from JSON files if available
TOOLS_DIR = os.path.dirname(__file__)
FABRICANTES_FILE = os.path.join(TOOLS_DIR, "fabricantes.json")
PALABRAS_CLAVE_FILE = os.path.join(TOOLS_DIR, "palabras_clave.json")

FABRICANTES = []
PALABRAS_CLAVE = []

if os.path.exists(FABRICANTES_FILE):
    try:
        with open(FABRICANTES_FILE, 'r', encoding='utf-8') as f:
            FABRICANTES = json.load(f)
    except Exception as e:
        print(f"Error loading fabricantes.json: {e}")

if os.path.exists(PALABRAS_CLAVE_FILE):
    try:
        with open(PALABRAS_CLAVE_FILE, 'r', encoding='utf-8') as f:
            keywords_data = json.load(f)
            PALABRAS_CLAVE = keywords_data.get("es", []) + keywords_data.get("en", [])
    except Exception as e:
        print(f"Error loading palabras_clave.json: {e}")

# Fallback hardcoded lists if files are missing or empty
if not FABRICANTES:
    FABRICANTES = [
        "ZWO", "Pegasus Astro", "Player One", "PrimaLuceLab", "Planewave",
        "William Optics", "Celestron", "Sky-Watcher", "Skywatcher", "Explore Scientific",
        "Lunt Solar Systems", "Askar", "Sharpstar", "Svbony", "QHY", "Meade",
        "Orion", "Vixen", "Takahashi", "Bresser", "Dwarflab", "MLAstro", "Touptek", "ToupTek"
    ]

if not PALABRAS_CLAVE:
    PALABRAS_CLAVE = [
        "telescope", "refractor", "newtonian", "mount", "camera", "filter", "sensor",
        "optics", "software", "firmware", "nina", "asiair", "indi", "ekos", "focuser",
        "rotator", "flattener", "reducer", "guiding", "guide scope", "review",
        "unboxing", "setup", "seestar", "vespera", "stellina", "accessory", "accessories",
        "firecapture", "sharpcap", "autostakkert", "pixinsight"
    ]

# NOISE-FILTER-BEGIN
# Patrones de contenido de 'engagement' que NO son novedades de equipo: eventos, webcasts,
# historias personales, fotos de comunidad, fechas señaladas. Son frecuentísimos en los canales
# OFICIALES de YouTube (ZWO, Svbony, Sky-Watcher) que, al ser is_mfg, se saltaban el pre-filtro.
ENGAGEMENT_NOISE_PATTERNS = [
    "star party", "global star", "webcast", "what's up", "whats up",
    "night sky", "night skies", "blue moon", "full moon", "new moon",
    "did you capture", "have you captured", "journey", "story of",
    "under the stars", "dreams to reality", "#shorts", "giveaway",
    "sorteo", "happy holiday", "merry christmas", "black friday",
    "cyber monday", "year in review", "behind the scenes"
]

def is_engagement_noise(title, is_official_youtube=False):
    """True si el título es claramente contenido de engagement/comunidad, no una novedad de
    producto. Denylist de alta precisión: estos términos no aparecen en anuncios de equipo
    (verificado: 0 falsos positivos sobre títulos reales de producto)."""
    title_lower = title.lower()
    if any(p in title_lower for p in ENGAGEMENT_NOISE_PATTERNS):
        return True
    # Shorts «POV: ...» (ZWO, ToupTek): siempre relleno.
    if re.match(r'^\W*pov\b', title_lower) or 'pov:' in title_lower:
        return True
    # Shorts de marca: 3+ hashtags en el YouTube OFICIAL. Medido 13-11-2026 sobre 810 títulos:
    # 19 casos, todos relleno. NO se aplica a youtubers (Patriot Astro titula así sus vídeos normales).
    if is_official_youtube and len(re.findall(r'#\w+', title_lower)) >= 3:
        return True
    return False
# NOISE-FILTER-END

def check_relevance_fallback(title):
    """Rule-based relevance filter for equipment updates using manufacturers and keywords."""
    title_lower = title.lower()
    # Quita hashtags antes de casar marca/keyword: las marcas espolvorean #zwo #celestron en
    # shorts de relleno, lo que colaba ese contenido no-producto por el pre-filtro.
    title_lower = re.sub(r'#\w+', ' ', title_lower)

    # 1. Match brand names
    for brand in FABRICANTES:
        brand_lower = brand.lower()
        if len(brand_lower) <= 3:
            if re.search(r'\b' + re.escape(brand_lower) + r'\b', title_lower):
                return True
        elif brand_lower in title_lower:
            return True

    # 2. Match keywords
    for keyword in PALABRAS_CLAVE:
        keyword_lower = keyword.lower()
        if keyword_lower.startswith('*'):
            term = keyword_lower[1:]
            if term in title_lower:
                return True
        elif len(keyword_lower) <= 4:
            if re.search(r'\b' + re.escape(keyword_lower) + r'\b', title_lower):
                return True
        elif keyword_lower in title_lower:
            return True

    return False

# Marcas que fabricantes.json no trae o trae solo en entradas compuestas («Sharpstar / Askar»): sin esto, la prensa
# sobre ellas se descartaba siempre (medido el 22-12-2026).
EXTRA_BRANDS = ["Seestar", "Unistellar", "Vespera", "Askar", "Sharpstar", "Svbony", "PlaneWave", "Lunt", "Atik", "Moravian"]


def mentions_brand(text_lower, brand):
    """Marca como palabra completa: por subcadena, «IDAS» casaba con «Gemínidas»."""
    return re.search(r'\b' + re.escape(brand.lower()) + r'\b', text_lower) is not None


def check_press_relevance(title):
    """Prensa general (Google News, revistas): exige MARCA conocida + tipo de equipo en el titular.
    Sin la marca entran noticias de ciencia (Euclid, telescopios profesionales) que no son equipo."""
    t = re.sub(r'#\w+', ' ', title.lower())
    has_brand = False
    for brand in list(FABRICANTES) + EXTRA_BRANDS + ["dwarf"]:
        if mentions_brand(t, brand) and (brand != "Takahashi" or _TAKAHASHI_GEAR_RE.search(title)):
            has_brand = True
            break
    if not has_brand:
        return False
    gear = ["telescope", "telescopio", "camera", "cámara", "mount", "montura", "filter", "filtro",
            "refractor", "astrograph", "focuser", "eyepiece", "binocular", "smart", "sensor", "lens",
            "powerbox", "guider", "rotator"]
    # Un código de modelo (S30, Vespera 3, Gen3, AM5, 2600MM) delata un producto aunque el titular
    # no diga «telescope»: «ZWO introduces the Seestar S30 Plus», «Pegasus ... Powerbox Gen3».
    has_model_code = re.search(r'\b[a-z]*\d+[a-z]*\b', t) is not None
    return any(g in t for g in gear) or has_model_code


# Medios de Google News que son tiendas o agregadores de anuncios (spam de producto), no prensa.
PRESS_BLOCKED_PUBLISHERS = {"motorvsmotor"}

# CURATION-BEGIN
# CANDIDATAS (decisión del dueño, 14-11-2026): lo que el filtro ESTRICTO de arriba publica sigue
# publicándose solo, sin cambios. Además, con criterios RELAJADOS, lo que el estricto descarta pero
# podría interesar se guarda como «candidata» (tools/candidatas.json), NO se publica, y sale numerado
# en el correo diario; el dueño contesta «publica 2, 5 y 7» (tools/procesar_respuestas.py).
# DEFINICIÓN EXACTA (relaxed_reason) — es candidata un item NUEVO (ya dedupado por URL contra la
# Bitácora, las pendientes y lo decidido, dentro de su ventana de antigüedad) que NO se publicó y cumple UNA:
#   1. «cuota»:     pasó pre-filtro y dedup estrictos, pero no cupo en un tope del run (global, prensa o terceros).
#   2. «prefiltro»: PRENSA que el estricto descartó (exige marca + tipo de equipo/código de modelo) y que
#                   a) cita una marca conocida sin tipo de equipo ni modelo, o
#                   b) habla de equipo de astrofotografía (palabra de equipo + contexto aficionado) sin marca, o
#                   c) es una reseña editorial («REVIEW:», «Hands-on:», «First look:») sin marca conocida
#                      (p. ej. «REVIEW: Spectrum Optics SkyPilot 127», Astronomy.com) y sin vocabulario de misión espacial.
#   3. «ia»:        la IA (Gemini/Groq/DeepSeek) lo marcó relevant=false pero el titular cita una marca
#                   conocida (o viene del canal oficial de la marca). Excluye foros/Reddit.
#   4. «tipo»:      canal OFICIAL y relevante, pero la IA no lo clasifica como producto nuevo ni actualización
#                   (tutorial, oferta, evento...), o no hay clasificación (IA caída o respuesta sin tipo).
#   5. «repetido»:  vídeo de un YOUTUBER independiente sobre un modelo que la Bitácora ya cubre (Nino, 23-12-2026).
#   6. «modelo»:    vídeo de un YOUTUBER independiente que el pre-filtro tira por no conocer la marca, pero nombra un
#                   modelo que la Bitácora no tiene: «ArcBlue C42 First Look», «Askar 131F» (Nino, 24-12-2026).
# Lo que la IA ya decidió sobre una URL se recuerda (filtro_equipo.SeenMemory) y no se vuelve a preguntar.
# NUNCA candidata: relleno (is_engagement_noise), tiendas/editores bloqueados, foros/Reddit (salvo «cuota»,
# que ya pasó el estricto), duplicados de modelo ya cubierto que vengan de prensa o de canales oficiales (la
# repetición de lanzamientos es justo lo que el estricto existe para evitar), y todo lo que no cita marca ni equipo.
# Ya no se leen (ver arriba); si alguien vuelve a añadir un foro, que no llegue a la IA ni a candidatas.
FORUM_SOURCES = ("Stargazers Lounge", "Reddit r/astrophotography", "Reddit r/telescopes")
CAND_MAX_AI = 8   # candidatas que se puntúan con Gemini por pasada (6 s entre llamadas)
# Marcas cuyo nombre es también una palabra común de la astronomía: no valen como señal «solo marca».
# Takahashi es también un apellido corriente (tenis de mesa, científicos): hace falta algo de telescopios
_TAKAHASHI_GEAR_RE = re.compile(r"\b(fsq|toa|tsa|fct?|fs|mewlon|epsilon|em|cca)[- ]?\d|\b(mewlon|epsilon|telescop\w*|"
                                r"refractor\w*|astrograph\w*|astrógraf\w*|mounts?|montura\w*|eyepieces?|astrophoto\w*)\b", re.I)
AMBIGUOUS_BRANDS = {"orion", "pier", "pico", "asi", "asa", "fli", "basler", "dwarf", "pro"}
_GEAR_WORDS = ["telescope", "telescopio", "camera", "cámara", "mount", "montura", "filter", "filtro",
               "refractor", "astrograph", "focuser", "eyepiece", "binocular", "smart", "sensor", "lens",
               "powerbox", "guider", "rotator"]
_EDITORIAL_REVIEW_RE = re.compile(r"^\W*(review|hands-on|hands on|first look)\s*[:\-–]", re.I)
_SPACE_MISSION_WORDS = ["nasa", "spacex", "starship", "rocket", "mission", "satellite", "rover", "probe", "esa ",
                        "artemis", "orbit", "lander", "cohete", "misión"]
_AMATEUR_CONTEXT = ["astrophotograph", "astrofotograf", "astroimag", "backyard", "amateur", "smart telescope",
                    "telescopio inteligente", "deep-sky", "deep sky", "cielo profundo", "stargaz", "aficionad"]


# Vídeos con código de modelo que no son de equipo: impresoras 3D, informática, móviles. Parte de los 273 vídeos medidos el
# 23-12-2026; si se cuela otro, lo puntúa la IA y decide el dueño.
_NOT_GEAR_VIDEO_RE = re.compile(r"3d[\s-]?print|\bbambu|\bcreality\b|\bnas\b|\brtx\s?\d|\bs2\d\s+ultra\b", re.I)
# Objetos del cielo con pinta de modelo: Herbig-Haro, planetarias, púlsares, manchas y fulguraciones solares, supernovas, cometas
_SKY_CODE_RE = re.compile(r"\b(?:(?:hh|pk|rcw)\s?\d+|(?:j|ar|sn|c)\s?\d{4}\w*|[cmx]\d+(?:\.\d)?(?=.*\bflares?\b))", re.I)
# «131F» o «FRA 300» no parecen un código por sí solos: valen justo detrás de la marca, si no son un año, una duración ni una
# cuenta. Bastan EXTRA_BRANDS: con una marca de fabricantes.json el vídeo ya pasa el pre-filtro.
_SIZE_AFTER_BRAND_RE = re.compile(r"\b(" + "|".join(EXTRA_BRANDS) + r")(?:['’]s)?\s+((?-i:(?!AND|FOR|WITH|VS|IN|ON|AT|Y\b|CON)[A-Z]{1,4}\s+)?(?!20\d\d\b)\d{2,}[a-z]*)\b(?!\s*(?:%|(?:h|hours?|horas?|nights?|noches?|days?|d[ií]as?"
                     r"|weeks?|semanas?|months?|meses|years?|años|min\w*|s|sec\w*|segundos?|subs?|frames?|tips|trucos)\b))", re.I)


def unknown_models(title, source, known):
    """Modelos que nombra el titular de un vídeo y no están en `known`, para el correo («C42», «Askar 131F»); "" si ninguno."""
    if _NOT_GEAR_VIDEO_RE.search(title):        # con sus hashtags: a veces solo ellos dicen de qué va («#3dprinting»)
        return ""
    title = _SKY_CODE_RE.sub(" ", re.sub(r"#\w+", " ", title))
    models = fe.extract_models(title, source) - known
    found = [fe.readable_models(", ".join(sorted(models)), title)] if models else []
    for m in _SIZE_AFTER_BRAND_RE.finditer(title):
        if re.sub(r"\s", "", m.group(2)).lower() not in known:
            found.append(f"{m.group(1)} {m.group(2)}")
    return ", ".join(found)


def brand_in_title(title):
    """Marca conocida citada en el titular (sin las ambiguas), o None."""
    t = re.sub(r'#\w+', ' ', title.lower())
    for brand in list(FABRICANTES) + EXTRA_BRANDS:
        if brand == "Takahashi" and not _TAKAHASHI_GEAR_RE.search(title):
            continue
        if brand.lower() in AMBIGUOUS_BRANDS:
            continue
        if mentions_brand(t, brand):
            return brand
    return None


def relaxed_press_reason(title):
    brand = brand_in_title(title)
    if brand:
        return f"Prensa: cita {brand}, pero el titular no nombra el tipo de equipo ni un modelo"
    t = title.lower()
    if any(g in t for g in _GEAR_WORDS) and any(c in t for c in _AMATEUR_CONTEXT):
        return "Prensa: equipo de astrofotografía, sin marca conocida en el titular"
    if _EDITORIAL_REVIEW_RE.match(title) and not any(w in t for w in _SPACE_MISSION_WORDS):
        return "Prensa: reseña editorial de equipo, sin marca conocida en el titular"
    return None


def strict_prefilter_ok(item):
    """Réplica SIN efectos del pre-filtro estricto de main(): True si el item llegaría a la IA."""
    is_mfg, is_press = item.get('is_mfg', False), item.get('is_press', False)
    if is_press:
        return item['source'].strip().lower() not in PRESS_BLOCKED_PUBLISHERS and check_press_relevance(item['title'])
    if item['source'] in FORUM_SOURCES:
        return False
    if not is_mfg:
        return check_relevance_fallback(item['title'])
    return True


def relaxed_reason(item, via, content_type=None):
    """Motivo (texto para el correo) por el que `item` es candidata, o None si no debe serlo.
    via: 'cuota' | 'prefiltro' | 'ia' | 'tipo' | 'repetido' | 'modelo' | 'tienda'. Para 'cuota', 'repetido' y 'modelo'
    quien llama ya comprobó pre-filtro y dedup (los modelos, en item['repeats'] e item['unknown'])."""
    title = item['title']
    if via == 'tienda':     # lo primero: las tiendas ya traen su propio filtro (tiendas.is_noise)
        where = f"de {item['brand']} en {item['via']}" if item.get('via') else f"en la web oficial de {item['brand']}"
        if "/blog/" in item['url']:
            return f"Entrada nueva en el blog de {item['brand']}"
        return (f"Producto nuevo {where}"
                + (" (la Bitácora ya habla de ese modelo)" if item.get('covered') else ""))
    if is_engagement_noise(title, is_official_youtube=item.get('is_mfg', False) and item.get('is_youtube', False)):
        return None
    if item['source'].strip().lower() in PRESS_BLOCKED_PUBLISHERS:
        return None
    if via == 'cuota':
        return "Cumplía el filtro estricto, pero se quedó fuera por el límite de entradas de esta pasada"
    if via == 'prefiltro':
        return relaxed_press_reason(title) if item.get('is_press', False) else None
    if via == 'ia':
        if item['source'] in FORUM_SOURCES:
            return None
        brand = brand_in_title(title) or (item['source'] if item.get('is_mfg', False) else None)
        return f"La IA lo descartó como no-novedad, pero cita {brand}" if brand else None
    if via == 'tipo':
        return fe.candidate_reason(content_type) if item.get('is_mfg', False) else None
    if via == 'repetido' and fe.is_independent_youtuber(item):
        return f"Vídeo de youtuber sobre un modelo que la Bitácora ya cubre: {item['repeats']}"
    if via == 'modelo':
        return f"Vídeo de youtuber sobre un modelo que la Bitácora no tiene: {item['unknown']}"
    return None


def process_candidate_with_gemini(item, reason, decisions, api_key):
    """Puntúa 0-10 una candidata con ejemplos de las últimas decisiones del dueño (aprendizaje, fase 1) y
    devuelve también título/resumen traducidos. dict | None (fallo transitorio) | AUTH_ERROR."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-lite:generateContent?key={api_key}"
    text = {"type": "STRING"}
    payload = {
        "contents": [{"parts": [{"text": curacion.build_candidate_prompt(item, reason, decisions)}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseSchema": {
                "type": "OBJECT",
                "properties": {
                    "score": {"type": "INTEGER", "description": "0-10: probabilidad de que el dueño quiera publicarla."},
                    "title_es": text, "title_en": text, "summary_es": text, "summary_en": text,
                    "category_es": {"type": "STRING", "enum": ["TELESCOPIOS", "CÁMARAS", "MONTURAS", "ACCESORIOS", "SOFTWARE"]},
                    "category_en": {"type": "STRING", "enum": ["TELESCOPES", "CAMERAS", "MOUNTS", "ACCESSORIES", "SOFTWARE"]},
                    "tags": {"type": "ARRAY", "items": {"type": "STRING"}},
                },
                "required": ["score", "title_es", "title_en", "summary_es", "summary_en", "category_es", "category_en", "tags"],
            },
        },
    }
    req = urllib.request.Request(url, data=json.dumps(payload).encode('utf-8'), method='POST',
                                 headers={'Content-Type': 'application/json', 'User-Agent': BROWSER_UA})
    delay = 6.0
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, context=ssl_context, timeout=45) as response:
                res = json.loads(response.read().decode('utf-8'))
            out = json.loads(res['candidates'][0]['content']['parts'][0]['text'])
            out['score'] = max(0, min(10, int(out['score'])))
            return out
        except urllib.error.HTTPError as he:
            if he.code in (429, 503, 504) and attempt < 2:
                time.sleep(delay)
                delay *= 2
            elif he.code in (401, 403, 404):
                return AUTH_ERROR
            else:
                print(f"Candidata: error de Gemini HTTP {he.code}.")
                return None
        except Exception as e:
            print(f"Candidata: error al puntuar ({type(e).__name__}).")
            return None
    return None


def finish_curation(cand_doc, cand_new, cand_raw, decisions, cand_policy, gemini_key, cand_path, save, muted):
    """Cierra la parte de candidatas del run: alta, caducidad, puntuación con IA y guardado."""
    blocked = {d["url"] for d in decisions["decisions"]}
    blocked |= {e['id'] for e in load_database()}
    added = curacion.add_candidates(cand_doc, cand_new, blocked)
    expired = curacion.expire(cand_doc)
    scored = failed = 0
    if gemini_key:
        todo = [c for c in cand_doc["candidates"] if c["status"] == "pending" and c["score"] is None and not c.get("digest")]
        todo.sort(key=lambda c: c["date"], reverse=True)
        for c in todo[:CAND_MAX_AI]:
            time.sleep(6.0)
            raw = cand_raw.get(c["id"]) or {"title": c["title"], "source": c["source"], "url": c["url"]}
            res = process_candidate_with_gemini(raw, c["reason"], decisions["decisions"], gemini_key)
            if res == AUTH_ERROR:
                print("Candidatas: Gemini con credencial inválida; sin puntuar.")
                break
            if res is None:
                failed += 1
                if failed >= 2:
                    print("Candidatas: Gemini falla seguido; el resto queda sin puntuar hasta la próxima pasada.")
                    break
                continue
            failed = 0
            c["score"] = res["score"]
            if curacion.is_store_source(c["source"]):     # un producto nuevo de tienda SIEMPRE llega al correo
                c["score"] = max(c["score"], curacion.CAND_MIN_SCORE + 1)
            c["publish"].update({k: res[k] for k in ("title_es", "title_en", "summary_es", "summary_en",
                                                      "category_es", "category_en", "tags")})
            if c["score"] <= curacion.CAND_MIN_SCORE:
                c["status"] = "ia_descartada"      # se conserva como memoria: que no vuelva a entrar
            scored += 1
    pend = [c for c in cand_doc["candidates"] if c["status"] == "pending"]
    print(f"Candidatas: {added} nuevas, {len(pend)} pendientes, {scored} puntuadas, {expired} caducadas, "
          f"{muted} de fuentes silenciadas por el historial.")
    for c in cand_new[:40]:
        print(f"  [candidata] ({c['reason'][:60]}) {c['title'][:90]} · {c['source']}")
    if save:
        curacion.save_json(cand_path, cand_doc)
    else:
        print("[DRY-RUN] Las candidatas no se guardan (define CANDIDATAS_FILE para probar en local).")
# CURATION-END


def process_fallback(item):
    """Fallback processor if API Key is missing or request fails."""
    print(f"Fallback processing for item: {item['title']}")

    tags = ["Equipamiento", item['source']]
    title_lower = item['title'].lower()

    # 1. Identify brands from our comprehensive list
    for brand in FABRICANTES:
        brand_lower = brand.lower()
        if len(brand_lower) <= 3:
            if re.search(r'\b' + re.escape(brand_lower) + r'\b', title_lower):
                if brand not in tags:
                    tags.append(brand)
        elif brand_lower in title_lower:
            if brand not in tags:
                tags.append(brand)

    # 2. Categorize and tag based on keywords
    category_es = "ACCESORIOS"
    category_en = "ACCESSORIES"

    # Check for telescopes
    telescope_keywords = ["telescopio", "telescope", "refractor", "reflector", "newtonian", "newtoniano", "dobsonian", "dobson", "schmidt-cassegrain", "maksutov-cassegrain", "ritchey-chretien", "astrograph", "astrografo", "ota", "redcat"]
    if any(k in title_lower for k in telescope_keywords):
        category_es = "TELESCOPIOS"
        category_en = "TELESCOPES"
        tags.append("Telescopio")

    # Check for cameras
    camera_keywords = ["camera", "cámara", "sensor", "cmos", "ccd", "mono", "monocroma", "color", "refrigerada", "cooled", "guia", "guide cam"]
    if any(k in title_lower for k in camera_keywords):
        category_es = "CÁMARAS"
        category_en = "CAMERAS"
        tags.append("Cámara")

    # Check for mounts
    mount_keywords = ["mount", "montura", "ecuatorial", "alt-az", "goto", "strain wave", "wave", "tracker", "seguidor"]
    if any(k in title_lower for k in mount_keywords):
        category_es = "MONTURAS"
        category_en = "MOUNTS"
        tags.append("Montura")

    # Check for software
    software_keywords = ["software", "firmware", "nina", "asiair", "indi", "ekos", "driver", "app", "kstars", "stellarMate", "controlador"]
    if any(k in title_lower for k in software_keywords) or "releases" in item['source'].lower():
        category_es = "SOFTWARE"
        category_en = "SOFTWARE"
        tags.append("Software")

    return {
        "id": item['url'],
        "title_es": f"{item['title']} ({item['source']})",
        "title_en": f"{item['title']} ({item['source']})",
        "summary_es": f"Actualización o revisión de equipamiento de {item['source']}: '{item['title']}'.",
        "summary_en": f"Equipment update or review from {item['source']}: '{item['title']}'.",
        "category_es": category_es,
        "category_en": category_en,
        "date": item['date'],
        "url": item['url'],
        "tags": list(dict.fromkeys(tags))[:6] # Unique elements, limit to 6
    }

def regenerate_markdown_catalog(db):
    """Regenerates the markdown product catalog from the database entries."""
    catalog_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "catalogo_productos.md")

    # 1. Map brands dynamically
    brands_lower = {b.lower(): b for b in FABRICANTES}
    extra_brands = {
        "touptek": "ToupTek",
        "zwo": "ZWO",
        "pegasus": "Pegasus Astro",
        "celestron": "Celestron",
        "sky-watcher": "Sky-Watcher",
        "skywatcher": "Sky-Watcher",
        "william optics": "William Optics",
        "askar": "Askar",
        "sharpstar": "Sharpstar",
        "svbony": "Svbony",
        "qhy": "QHYCCD",
        "player one": "Player One Astronomy",
        "primalucelab": "PrimaLuceLab",
        "planewave": "Planewave",
        "explore scientific": "Explore Scientific",
        "lunt": "Lunt Solar Systems",
        "dwarflab": "Dwarflab",
        "vespera": "Vaonis",
        "stellina": "Vaonis",
        "seestar": "ZWO",
        "dwarf ii": "Dwarflab",
        "siril": "Siril",
        "stellarium": "Stellarium",
        "phd2": "PHD2 Guiding",
        "nina": "N.I.N.A.",
        "indi": "INDI Library",
        "ekos": "Ekos",
        "kstars": "KStars"
    }
    for k, v in extra_brands.items():
        if k not in brands_lower:
            brands_lower[k] = v

    # Group products by manufacturer and category
    grouped = {}
    for entry in db:
        mfg = None
        tags = [t.strip() for t in entry.get("tags", [])]

        for tag in tags:
            tag_lower = tag.lower()
            if tag_lower in brands_lower:
                mfg = brands_lower[tag_lower]
                break

        if not mfg:
            title_lower = entry.get("title_en", "").lower()
            for b_low, b_name in brands_lower.items():
                if b_low in title_lower:
                    mfg = b_name
                    break

        if not mfg:
            mfg = "Otros / No especificado"

        category = entry.get("category_en", "ACCESSORIES")

        model = None
        for tag in tags:
            # Se reconoce la etiqueta, no se compara tal cual: las claves van sin espacios («s30pro» / «S30 Pro»).
            if fe.extract_models(tag, " ".join(tags) + " " + str(entry.get("source") or "")):
                model = tag
                break

        if not model:
            model = "General / No especificado"

        if mfg not in grouped:
            grouped[mfg] = {}
        if category not in grouped[mfg]:
            grouped[mfg][category] = {}
        if model not in grouped[mfg][category]:
            grouped[mfg][category][model] = []

        grouped[mfg][category][model].append({
            "title": entry.get("title_es", entry.get("title_en", "")),
            "date": entry.get("date", ""),
            "url": entry.get("url", "")
        })

    md_content = """# Catálogo de Equipamiento por Fabricante

Este documento contiene la lista de todos los productos de astrofotografía y hardware identificados en la base de datos de CabraSpace (`equipamiento.json`) agrupados por fabricante y categoría. Se regenera automáticamente cada vez que se ejecuta el scraper.

---
"""

    for mfg in sorted(grouped.keys()):
        if mfg == "Otros / No especificado" and len(grouped[mfg]) == 0:
            continue
        md_content += f"\n## {mfg}\n"
        for category in sorted(grouped[mfg].keys()):
            md_content += f"\n### {category}\n"
            for model in sorted(grouped[mfg][category].keys()):
                if model == "General / No especificado":
                    md_content += f"- **Actualizaciones Generales / Revisiones:**\n"
                else:
                    md_content += f"- **Modelo: {model}**\n"
                for item in grouped[mfg][category][model]:
                    md_content += f"  - [{item['title']}]({item['url']}) ({item['date']})\n"

    try:
        with open(catalog_path, "w", encoding="utf-8") as f:
            f.write(md_content)
        print(f"Successfully updated markdown catalog at {catalog_path}")
    except Exception as e:
        print(f"Error writing markdown catalog: {e}")

def main():
    print("Starting Astrophotography Equipment News Scraper...")
    gemini_key = os.environ.get("GEMINI_API_KEY")
    groq_key = os.environ.get("GROQ_API_KEY")
    deepseek_key = os.environ.get("DEEPSEEK_API_KEY")

    is_dry_run = False
    if not gemini_key and not groq_key and not deepseek_key:
        print("Warning: Neither GEMINI_API_KEY, GROQ_API_KEY nor DEEPSEEK_API_KEY environment variables found. Running in fallback dry-run mode (database will not be modified).")
        is_dry_run = True

    db = load_database()
    existing_ids = {entry['id'] for entry in db}
    known_models = extract_known_models(db)
    known_models_official = extract_known_models(db, source_type="official")
    print(f"Extracted {len(known_models)} known product models from database tags ({len(known_models_official)} already covered by official sources).")

    # Candidatas: si algo falla aquí (fichero roto...) se desactiva SOLO esta parte; el filtro estricto sigue igual.
    cand_path = os.environ.get("CANDIDATAS_FILE") or curacion.CANDIDATAS_FILE
    cand_save = (not is_dry_run) or bool(os.environ.get("CANDIDATAS_FILE"))
    cand_doc = decisions_doc = cand_policy = None
    cand_new, cand_raw, cand_muted = [], {}, [0]
    try:
        cand_doc = curacion.load_candidatas(cand_path)
        decisions_doc = curacion.load_decisiones(curacion.DECISIONES_FILE)
        cand_policy = curacion.source_policy(decisions_doc["decisions"])
    except Exception as e:
        print(f"Candidatas desactivadas en este run: {e}")

    # Memoria de decisiones: en seco no se escribe, salvo que VISTAS_FILE la redirija (como CANDIDATAS_FILE).
    seen = fe.SeenMemory(os.environ.get("VISTAS_FILE") or fe.SEEN_FILE)
    seen_save = (not is_dry_run) or bool(os.environ.get("VISTAS_FILE"))
    if seen.error:
        print(f"AVISO: {seen.error}; este run sigue sin memoria de decisiones y no lo sobrescribe.")

    def offer(item, via, content_type=None, publish=None):
        """Registra `item` como candidata si el criterio relajado lo permite. Nunca afecta al estricto.
        `publish`: registro ya redactado por la IA (si no, el heurístico)."""
        if cand_doc is None or item['url'] in cand_raw:
            return
        try:
            reason = relaxed_reason(item, via, content_type)
            if not reason:
                return
            if curacion.source_action(cand_policy, item['source']) == 'mute':
                cand_muted[0] += 1
                return
            publish = publish or process_fallback(item)
            publish['source_type'] = "official" if item.get('is_mfg') else ("press" if item.get('is_press') else "reviewer")
            publish['source'] = item['source']
            cand_new.append(curacion.make_candidate(item, reason, publish))
            cand_raw[item['url']] = item
        except Exception as e:
            print(f"Candidata ignorada ({type(e).__name__}).")

    def reject(item, reason, via=None, content_type=None, publish=None):
        """Decisión FIRME de no publicar: la ofrece como candidata (si `via`) y la anota para no repetirla."""
        if via:
            if cand_doc is None:
                return                      # sin candidatas en este run, recordarla la perdería en silencio
            offer(item, via, content_type, publish)
        seen.remember(item, reason)

    def repeated(item, matched, firm=True, entry=None):
        """Habla solo de modelos ya cubiertos: nunca se publica solo. El vídeo de un youtuber independiente se ofrece como
        candidata; lo demás se descarta. `entry`: registro ya redactado. firm=False (no lo redactó la IA): no se recuerda,
        así la próxima pasada lo vuelve a mirar."""
        via = 'repetido' if fe.is_independent_youtuber(item) else None
        if via:
            entry_text = [entry.get('title_en'), entry.get('title_es'), *(entry.get('tags') or [])] if entry else []
            item['repeats'] = fe.readable_models(matched, " · ".join(map(str, [item['title'], *entry_text])))
        if firm:
            reject(item, 'duplicado', via, publish=entry)
        elif via:
            offer(item, via, publish=entry)

    def covered_models(item):
        """Los modelos del titular de un youtuber, si todos están ya cubiertos («s30pro, s50pro»); si no, None."""
        models = fe.extract_models(item['title'], item['source'])
        return ", ".join(sorted(models)) if fe.is_independent_youtuber(item) and models and models <= known_models else None

    def offer_dropped_video(item):
        """Vídeo de youtuber que el pre-filtro tira porque su titular no trae ninguna palabra clave, aunque nombre un modelo: si
        la Bitácora no lo tiene («ArcBlue C42 First Look») se ofrece como nuevo; si no («Seestar S30 Pro vs S50 Pro»), es un
        repetido. Los dos se recuerdan: si luego cambia el titular, no se publica solo lo que el dueño ya rechazó."""
        if not fe.is_independent_youtuber(item):
            return
        item['unknown'] = unknown_models(item['title'], item['source'], known_models)
        covered = covered_models(item)
        if item['unknown']:
            reject(item, 'modelo_nuevo', 'modelo')
        elif covered:
            repeated(item, covered)

    def wrap_up():
        curated = cand_doc is None or close_candidates()
        # La foto de las tiendas avanza SOLO si sus candidatas quedaron guardadas: si no, se perderían para siempre.
        if stores_state is not None and curated and cand_doc is not None and cand_save:
            try:
                tiendas.save_state(stores_path, stores_state)
            except Exception as e:
                print(f"AVISO: no se pudo guardar la foto de las tiendas ({type(e).__name__}).")
        if not (seen_save and curated):     # si las candidatas no se guardaron, tampoco lo decidido con ellas
            return
        try:
            if seen.save():
                print(f"Memoria de decisiones: {len(seen.entries)} URL.")
        except Exception as e:
            print(f"AVISO: no se pudo guardar la memoria de decisiones ({type(e).__name__}).")

    def close_candidates():
        try:
            finish_curation(cand_doc, cand_new, cand_raw, decisions_doc, cand_policy, gemini_key, cand_path,
                            cand_save, cand_muted[0])
            return True
        except Exception as e:
            print(f"Candidatas: error al cerrar ({type(e).__name__}: {e}).")
            return False

    def offer_skipped(item):
        """Item que el run no llegó a evaluar por un cupo: candidata «cuota» si habría pasado el estricto; si el
        estricto lo habría descartado igualmente, se le aplica el criterio relajado de prensa («prefiltro») o el
        de los youtubers («repetido» o «modelo»: con 3 días de ventana puede no haber otra pasada que llegue a mirarlo)."""
        if is_engagement_noise(item['title'], is_official_youtube=item.get('is_mfg', False) and item.get('is_youtube', False)):
            return
        if not strict_prefilter_ok(item):
            if item.get('is_press', False):
                offer(item, 'prefiltro')
            else:
                offer_dropped_video(item)
            return
        is_dup, matched_m = repeats_known_product(item)
        covered = covered_models(item)
        if not is_dup and covered:      # el titular no lo anuncia: puede ser una actualización, lo dirá la IA si hay otra pasada
            repeated(item, covered, firm=False)
        elif not is_dup:
            offer(item, 'cuota')
        elif fe.is_independent_youtuber(item):     # los demás repetidos, como siempre: ni se ofrecen ni se recuerdan aquí
            repeated(item, matched_m)

    def repeats_known_product(item):
        """Deduplicación por modelo ANTES de la IA, consciente del origen: un anuncio OFICIAL solo se descarta si el
        modelo ya lo cubre OTRA fuente oficial (así 'rellena' lo que solo tenía un reviewer); uno de terceros o de
        prensa, si ya lo cubre cualquiera. A la prensa no se le exige verbo de anuncio."""
        is_mfg = item.get('is_mfg', False)
        return is_duplicate_product_introduction(
            item['title'], known_models_official if is_mfg else known_models,
            require_intro=not item.get('is_press', False), source=item['source'], is_official=is_mfg)

    # Gather candidates from all feeds
    source_health = []  # (name, count, is_mfg) -> para el resumen de salud al final
    candidates = []
    FEED_ERRORS.clear()
    for source in SOURCES:
        print(f"Fetching from: {source['name']}...")
        items = fetch_feed_items(source)
        print(f"Fetched {len(items)} items from {source['name']}.")
        source_health.append((source['name'], len(items), source.get('is_mfg', False)))
        candidates.extend(items)

    # Productos nuevos en las tiendas oficiales -> candidatas. En seco no se consultan, salvo que TIENDAS_FILE lo pida.
    stores_path = os.environ.get("TIENDAS_FILE") or tiendas.STATE_FILE
    stores_state = None
    stores_read = False
    if cand_doc is not None and (not is_dry_run or os.environ.get("TIENDAS_FILE")):
        try:
            store_items, stores_state, store_health = tiendas.collect(tiendas.load_state(stores_path))
            stores_read = [h[0] for h in store_health] != ["tiendas_fuentes.json"]
            for name, count, error in store_health:
                source_health.append((f"{name} (tienda)", count, True))
                if error:
                    FEED_ERRORS[f"{name} (tienda)"] = str(error)
            for item in store_items:
                # Aunque la Bitácora ya hable de ese modelo, se ofrece: puede ser un accesorio («Atlas Solar Filter») y
                # la foto no lo volvería a dar nunca. El motivo lo advierte y decide el dueño.
                models = fe.extract_models(item['title'], item['source'])
                item['covered'] = bool(models) and models <= known_models
                offer(item, 'tienda')
            print(f"Tiendas: {len(store_health)} leídas, {len(store_items)} productos nuevos.")
        except Exception as e:
            stores_state = None
            print(f"AVISO: tiendas no disponibles en este run ({type(e).__name__}: {e}).")
            source_health.append(("Tiendas (sistema)", 0, True))      # si dura, que llegue al correo
            FEED_ERRORS["Tiendas (sistema)"] = f"{type(e).__name__}: {e}"
    elif not is_dry_run:
        source_health.append(("Tiendas (sistema)", 0, True))
        FEED_ERRORS["Tiendas (sistema)"] = "candidatas.json ilegible"

    # Gather software releases from GitHub
    print("\nFetching software releases from GitHub...")
    for repo_info in GITHUB_REPOS:
        print(f"Checking GitHub: {repo_info['name']}...")
        release_item = fetch_github_release(repo_info)
        if release_item:
            print(f"Found release for {repo_info['name']}: {release_item['title']}")
            candidates.append(release_item)

    # Gather software releases from GitLab
    print("\nFetching software releases from GitLab...")
    for repo_info in GITLAB_REPOS:
        print(f"Checking GitLab: {repo_info['name']}...")
        release_item = fetch_gitlab_release(repo_info)
        if release_item:
            print(f"Found release for {repo_info['name']}: {release_item['title']}")
            candidates.append(release_item)

    # Resumen de salud de fuentes: feeds que devolvieron 0 items (probable 403/404/feed roto).
    # Imprescindible para no volver a quedarnos sin fuentes OFICIALES sin enterarnos (el motivo
    # por el que el equipamiento oficial llevaba tiempo sin entrar pese a 'optimizar' el filtro).
    dead = [(n, m) for (n, c, m) in source_health if c == 0]
    if dead:
        print("\n=== AVISO: fuentes sin items en esta ejecucion ===")
        for n, m in dead:
            print(f"  [{'OFICIAL' if m else 'tercero'}] {n} -> 0 items (revisa el feed)")
        dead_mfg = [n for n, m in dead if m]
        if dead_mfg:
            print(f"  >>> {len(dead_mfg)} fuente(s) OFICIAL(es) caida(s): {', '.join(dead_mfg)}")
        print("==================================================\n")

    if not is_dry_run:
        try:
            salud_fuentes.save(salud_fuentes.update(
                salud_fuentes.load(), [(n, c, m, FEED_ERRORS.get(n)) for (n, c, m) in source_health],
                keep=None if stores_read else curacion.is_store_source))
        except Exception as e:
            print(f"AVISO: no se pudo guardar la salud de las fuentes ({type(e).__name__}).")

    # Sort all candidates by date (newest first)
    candidates.sort(key=lambda x: x['date'], reverse=True)

    # Filter out duplicates and items older than 3 days (both against existing database and within the current run candidates)
    current_date = datetime.now()
    seen_urls_this_run = set()
    new_candidates = []
    remembered = 0
    for c in candidates:
        if c['url'] in existing_ids or c['url'] in seen_urls_this_run:
            continue
        if c['url'] in seen:          # ya decidida en otra pasada: ni IA ni cupo
            seen_urls_this_run.add(c['url'])
            remembered += 1
            continue
        try:
            item_date = datetime.strptime(c['date'], "%Y-%m-%d")
            days_diff = (current_date - item_date).days
            # Ventana amplia SOLO para blogs/releases oficiales (publican poco); el YouTube oficial
            # y todo lo demás usan ventana corta porque publican relleno a diario.
            is_official_blog = c.get('is_mfg', False) and not c.get('is_youtube', False)
            if is_official_blog:
                max_age = MFG_BLOG_MAX_AGE_DAYS
            elif c.get('is_press', False):
                max_age = PRESS_MAX_AGE_DAYS
            else:
                max_age = OTHER_MAX_AGE_DAYS
            if days_diff <= max_age:
                new_candidates.append(c)
                seen_urls_this_run.add(c['url'])
        except Exception:
            new_candidates.append(c)
            seen_urls_this_run.add(c['url'])

    # Partition into manufacturers/official releases vs others to avoid starvation of vendor updates
    new_mfg_candidates = [c for c in new_candidates if c.get('is_mfg', False)]
    new_press_candidates = [c for c in new_candidates if c.get('is_press', False)]
    new_other_candidates = [c for c in new_candidates if not c.get('is_mfg', False) and not c.get('is_press', False)]
    # Dentro de oficiales: blogs/releases (centrados en producto) ANTES que el YouTube oficial
    # (centrado en engagement), para que las novedades de producto consuman primero el cupo de
    # MAX_ITEMS_TO_PROCESS y no se lo coman los shorts diarios de marca.
    mfg_blogs = [c for c in new_mfg_candidates if not c.get('is_youtube', False)]
    mfg_youtube = [c for c in new_mfg_candidates if c.get('is_youtube', False)]
    new_mfg_candidates = mfg_blogs + mfg_youtube
    # La prensa (anuncios de marca cubiertos por medios) va DETRÁS de los blogs oficiales y DELANTE
    # del YouTube oficial, que es sobre todo tutoriales y relleno.
    new_candidates = mfg_blogs + new_press_candidates + mfg_youtube + new_other_candidates

    print(f"Total compiled candidates: {len(candidates)}, Unique new candidates: {len(new_candidates)} (Manufacturers/Official: {len(new_mfg_candidates)}, Press: {len(new_press_candidates)}, Others: {len(new_other_candidates)}, Already decided: {remembered})")

    if not new_candidates:
        print("No new updates. Database is up to date.")
        wrap_up()     # reintenta puntuar las candidatas que quedaron sin puntuar
        return

    processed_count = 0
    other_count = 0
    press_count = 0
    updates_to_add = []

    gemini_disabled = False
    groq_disabled = False
    gemini_fails = 0
    groq_fails = 0

    for idx, item in enumerate(new_candidates):
        if processed_count >= MAX_ITEMS_TO_PROCESS:
            print("Reached processing limit for this run.")
            for rest in new_candidates[idx:]:       # lo que ya no cupo: candidata (ver offer_skipped)
                offer_skipped(rest)
            break

        # Check if candidate is from a manufacturer feed
        is_mfg = item.get('is_mfg', False)
        is_press = item.get('is_press', False)

        # Descarta contenido de engagement (eventos, webcasts, historias, fechas señaladas) de
        # CUALQUIER fuente, incluidas las OFICIALES: su YouTube publica mucho relleno que no es
        # novedad de equipo y antes se colaba directo a la IA por ser is_mfg.
        if is_engagement_noise(item['title'], is_official_youtube=is_mfg and item.get('is_youtube', False)):
            print(f"Skipping engagement/non-product content (pre-filtered): '{item['title']}' from {item['source']}")
            continue

        # Reserva de capacidad: limita cuántos items de terceros se procesan por run para que
        # los canales oficiales (procesados primero por el orden mfg-first) no se queden sin slots.
        if is_press and press_count >= MAX_PRESS_ITEMS:
            print(f"Skipping press item (quota {press_count}/{MAX_PRESS_ITEMS}): '{item['title']}' from {item['source']}")
            offer_skipped(item)
            continue
        if not is_mfg and not is_press and other_count >= MAX_OTHER_ITEMS:
            print(f"Skipping third-party item (official quota reserved, {other_count}/{MAX_OTHER_ITEMS} used): '{item['title']}' from {item['source']}")
            offer_skipped(item)
            continue

        # Pre-filter candidates using keyword check to save Gemini API quota and avoid rate limits
        if is_press:
            if item['source'].strip().lower() in PRESS_BLOCKED_PUBLISHERS:
                print(f"Skipping blocked publisher: '{item['title']}' from {item['source']}")
                continue
            if not check_press_relevance(item['title']):
                print(f"Skipping off-topic press candidate (pre-filtered): '{item['title']}' from {item['source']}")
                offer(item, 'prefiltro')
                continue
        elif not is_mfg:
            if not strict_prefilter_ok(item):
                print(f"Skipping off-topic candidate (pre-filtered): '{item['title']}' from {item['source']}")
                offer_dropped_video(item)
                continue

        # Check if candidate is a duplicate product introduction
        is_dup, matched_m = repeats_known_product(item)
        if is_dup:
            print(f"Skipping duplicate product introduction (pre-filtered): '{item['title']}' matches known model '{matched_m}'")
            repeated(item, matched_m)
            continue

        print(f"\nProcessing new candidate: '{item['title']}' from {item['source']} ({item['date']})")
        processed_item = None

        # 1. Gemini. Auth-error (key/modelo) -> deshabilitar ya. Error transitorio (429/red) -> NO
        #    matar Gemini al primer fallo: reintentar en los siguientes items y deshabilitar solo
        #    tras AI_FAIL_LIMIT fallos seguidos (señal de cuota diaria agotada).
        if gemini_key and not gemini_disabled:
            time.sleep(6.0)  # respeta el límite de velocidad de Gemini
            processed_item = process_with_gemini(item, gemini_key)

            if processed_item == AUTH_ERROR:
                print("Gemini deshabilitado este run: credencial o modelo inválido.")
                gemini_disabled = True
                processed_item = None
            elif isinstance(processed_item, dict) and processed_item.get("skipped"):
                print("Gemini classified item as not relevant. Skipping.")
                reject(item, 'ia_no_relevante', 'ia')
                continue
            elif processed_item is None:
                gemini_fails += 1
                print(f"Gemini falló (transitorio/cuota) {gemini_fails}/{AI_FAIL_LIMIT}.")
                if gemini_fails >= AI_FAIL_LIMIT:
                    print("Gemini: demasiados fallos seguidos (¿cuota agotada?). Deshabilitado este run.")
                    gemini_disabled = True
            else:
                gemini_fails = 0  # éxito: reinicia el contador de fallos

        # 2. Groq (si Gemini no resolvió). Misma política de cooldown.
        if processed_item is None and groq_key and not groq_disabled:
            print("Trying Groq API (Llama 3.1 8B)...")
            processed_item = process_with_groq(item, groq_key)

            if processed_item == AUTH_ERROR:
                print("Groq deshabilitado este run: credencial inválida (regenera GROQ_API_KEY).")
                groq_disabled = True
                processed_item = None
            elif isinstance(processed_item, dict) and processed_item.get("skipped"):
                print("Groq classified item as not relevant. Skipping.")
                reject(item, 'ia_no_relevante', 'ia')
                continue
            elif processed_item is None:
                groq_fails += 1
                print(f"Groq falló (transitorio) {groq_fails}/{AI_FAIL_LIMIT}.")
                if groq_fails >= AI_FAIL_LIMIT:
                    print("Groq: demasiados fallos seguidos. Deshabilitado este run.")
                    groq_disabled = True
            else:
                groq_fails = 0

        # 3. DeepSeek (último recurso IA antes del heurístico local).
        if processed_item is None and deepseek_key:
            print("Trying DeepSeek API...")
            processed_item = process_with_deepseek(item, deepseek_key)

            if processed_item == AUTH_ERROR:
                print("DeepSeek: credencial inválida (revisa DEEPSEEK_API_KEY).")
                processed_item = None
            elif isinstance(processed_item, dict) and processed_item.get("skipped"):
                print("DeepSeek classified item as not relevant. Skipping.")
                reject(item, 'ia_no_relevante', 'ia')
                continue
            elif processed_item is None:
                print("DeepSeek failed as well.")

        # 4. Sin IA (caída o sin claves): heurístico local. No clasifica, así que de un canal oficial no publica nada
        #    (salvo releases de software); se ofrece como candidata y NO se recuerda: la próxima pasada reintenta.
        ai_decided = processed_item is not None
        if processed_item is None:
            processed_item = process_fallback(item)
        content_type = 'update' if fe.is_software_release(item) else processed_item.get('content_type')
        if content_type:
            processed_item['content_type'] = content_type
        else:
            processed_item.pop('content_type', None)
        # Origen, para la deduplicación futura (preferencia oficial sobre reviewer).
        processed_item['source_type'] = "official" if is_mfg else ("press" if is_press else "reviewer")
        processed_item['source'] = item['source']

        if fe.decide(item, content_type) == 'candidate':
            print(f"Official item is not a novelty (type: {content_type}). Offered as candidate: '{item['title']}'")
            if ai_decided:
                reject(item, f"candidata_{content_type or 'sin_tipo'}", 'tipo', content_type, processed_item)
            else:
                offer(item, 'tipo')
            continue

        # Dedup por modelo DESPUÉS de la IA (con su título y etiquetas): análisis de un producto ya cubierto.
        is_dup, matched_m = fe.is_duplicate_entry(processed_item, item['title'],
                                                  known_models_official if is_mfg else known_models, content_type)
        if is_dup:
            print(f"Skipping duplicate product entry (post-filtered): '{processed_item['title_en']}' only references known models '{matched_m}'")
            repeated(item, matched_m, firm=ai_decided, entry=processed_item)
            continue

        updates_to_add.append(processed_item)
        processed_count += 1
        # Dedup dentro del MISMO run: sin esto, cinco medios hablando del mismo lanzamiento
        # entraban los cinco (known_models solo se calculaba al empezar).
        # También los del titular original: la IA a veces quita el modelo al reescribirlo.
        models = fe.entry_models(processed_item) | fe.extract_models(item['title'], item['source'])
        known_models |= models
        if is_mfg and fe.is_announcement(processed_item):
            known_models_official |= models
        if is_press:
            press_count += 1
        elif not is_mfg:
            other_count += 1

    if updates_to_add:
        # Prepend new updates
        db = updates_to_add + db
        # Trim database if it exceeds max size
        if len(db) > MAX_DB_SIZE:
            db = db[:MAX_DB_SIZE]

        if not is_dry_run:
            save_database(db)
            print(f"Successfully added {processed_count} new entries to equipamiento.json")
            regenerate_markdown_catalog(db)
        else:
            print(f"[DRY-RUN] Found {processed_count} new entries, but database was not modified.")
    else:
        print("No new relevant updates added in this run.")
        if not is_dry_run:
            regenerate_markdown_catalog(db)

    wrap_up()

if __name__ == "__main__":
    main()
