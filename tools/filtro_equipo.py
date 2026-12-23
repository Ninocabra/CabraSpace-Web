"""Reglas SIN red del filtro de noticias de equipo (las usa scraper_equipment.py):
  1. qué es un MODELO de producto y cuándo una noticia repite el lanzamiento de uno ya cubierto;
  2. qué se publica solo y qué se ofrece como candidata, según el tipo de contenido que dice la IA;
  3. la memoria de decisiones por URL (tools/vistas_equipo.json).

Un modelo NO es «cualquier etiqueta que ponga la IA»: con esa regla, «dr. sasse» o «cmos» descartaban novedades
(medido: el vídeo de la Origin Web App, 18 veces en 40 pasadas). Solo cuenta un código con dígitos (SV580,
S30 Pro, AM5) o un nombre de las dos listas cortas de abajo. Ante la duda no se reconoce: un duplicado de más
se ve en la web; una novedad descartada no la ve nadie.
"""
import os
import re
from datetime import timedelta

import curacion

# =============================================================================================
# 1. Reconocimiento de modelos
# =============================================================================================
# Nombres que por sí solos SON un producto -> palabras que deben aparecer en el mismo texto, la fuente o las
# etiquetas para aceptarlos («Draco» también es una constelación). Tupla vacía: no hace falta contexto.
PRODUCT_NAMES = {
    "draco": ("dwarf",), "origin": ("celestron",), "stellavita": (), "stellina": (), "chatcosmos": (),
    "atlas": ("vaonis",), "hestia": ("vaonis",), "trinity": ("mlastro", "ml astro"),
    "odyssey": ("unistellar",), "equinox": ("unistellar",), "waf": ("askar", "sharpstar"),
}
# Familias: el nombre solo no dice qué producto es; hace falta el número o el apellido (Vespera 3, Sidara Nano).
PRODUCT_FAMILIES = (
    "vespera", "dwarf", "sidara", "redcat", "minicat", "mightycat", "whitecat", "zenithstar", "skypilot", "rasa",
    "epsilon", "edgehd", "esprit", "evostar", "inspire", "orbis", "firstlight", "eagle", "esatto", "asiair",
    "sesto senso", "powerbox",
)
_WORD_SUFFIX = r"(?:pro|plus|max|mini|nano|ultra|lite|duo|air|essential|micro|advance|iii|ii|iv|mark\s?(?:iii|ii|iv|\d)|gen\s?\d)"
# Número suelto detrás de un nombre: hasta 3 cifras y sin ser precio, año, versión, focal ni porcentaje.
_NUM_SUFFIX = r"\d{1,3}(?:edx|ed|az)?(?![\w%.,/°\"”]|\s?(?:%|mm\b|days?\b|months?\b|years?\b|años?\b|d[ií]as?\b|meses\b))"
_NAME_TAIL = rf"((?:[\s-]*(?:{_WORD_SUFFIX}\b|{_NUM_SUFFIX}))*)"
_NAME_RES = {n: re.compile(rf"\b{re.escape(n)}\b{_NAME_TAIL}")
             for n in list(PRODUCT_NAMES) + list(PRODUCT_FAMILIES)}
# Código: letras + dígitos pegados o con guion (SV580, SQA70pro, A-51, HEQ5) y su apellido (S30 Pro, S50Pro).
_CODE_RE = re.compile(rf"(?<![\w/.])([a-z]{{1,8}}-?\d{{1,5}}[a-z]{{0,6}})(?![\w])((?:[\s-]*{_WORD_SUFFIX}\b)*)")
# Marcas cuyo código suele escribirse separado: «ASI 2600MM», «QHY 268M», «AM 5».
_SPLIT_CODE_RE = re.compile(r"\b(asi|qhy|sv|am|cem|gem|hem|heq|eq)\s+(?=\d)")
# Lo que tiene letras y dígitos y NO es un producto: catálogos de cielo, cometas, versiones, sensores, puertos...
_NOT_A_MODEL_RE = re.compile(
    r"(?:m\d{1,3}|(?:ngc|ic|ldn|lbn|vdb|abell|arp|ugc|pgc|hd|hip|wr|toi|kepler)\d+|n\d{2,4}|b\d{1,3}"
    r"|dr\d+|gen\d+|mk\d|v\d+|ver\d+|rc\d+|f\d+|phd\d?|usb\d?c?|ip\d+|imx\d+|cr\d+|covid\d+|win(?:dows)?\d+|python\d+"
    r"|iso\d+|bortle\d+|[a-z]{2,}20[2-9]\d|top\d+|part\d+|ep\d+|vol\d+|no\d+|day\d+|week\d+|jan\d*|feb\d*|dec\d*|q\d|h\d|o\d|s2|[a-z]\d)")
# Los Newton N160 y N210 de Askar se llaman igual que nebulosas de la Nube Grande de Magallanes (N44, N159, N160...).
# Lista cerrada y no «N + 3 cifras con la marca»: con la forma abierta, «N159 con mi Askar 103APO» inventaría un modelo.
_ASKAR_N = {"n160", "n210"}
_ASKAR_RE = re.compile(r"\b(?:askar|sharpstar)")
_ASKAR_N_NAMED_RE = re.compile(     # el titular lo llama por su marca: «Askar's new N160 & N210», «el N160 de Askar»
    r"\b(?:askar|sharpstar)(?:['’]s)?[\s:]+(?:(?:new|nuevos?|newton\w*|\d{2,3}[a-z]*\s+vs\.?|n-?(?:160|210)|and|y|vs\.?|[&,/+–-])\s*)*?n-?(?:160|210)\b"
    r"|\bn-?(?:160|210)\s+(?:de|by|from)\s+(?:askar|sharpstar)\b")
_N_IS_NEBULA_RE = re.compile(       # habla de la nebulosa, o nombra OTRO telescopio de Askar con el que se fotografió
    r"magall?an|magellan|tar[aá]ntula|doradus|supernova|\b[ls]mc\b|\bh\s?ii\b"
    r"|\bn[eé]bul\w*\s+n-?(?:160|210)\b|\bn-?(?:160|210)\s+n[eé]bul|\b(?:fra|sqa|fma|acl)\d{2,3}|\b\d{2,3}(?:phq|apo)\b"
    r"|\b(?:askar|sharpstar)(?:['’]s)?\s+(?!\d+\s?mm|20\d\d\b)\d{2,3}[a-z]*\b"
    r"|\bn-?(?:160|210)\b.*\b(?:with|using|through|con|usando|desde)\b.*\b(?:askar|sharpstar)\W*$", re.M)
_NOISE_RE = re.compile(r"https?://\S+|\bsh\s?2-\d+|\bf\s?/\s?\d+(?:\.\d+)?|\b[cp]/\d{4}\s?[a-z]\d+")


def _squash(s):
    return re.sub(r"[^a-z0-9]", "", s)


def _is_askar_n(text, context):
    """¿El N160/N210 que nombra `text` es el telescopio? Sí si va llamado por su marca. Si la marca solo está en otra parte
    (la fuente, las etiquetas), hace falta que nada apunte a la nebulosa. No pretende acertar siempre: si falla, un vídeo
    acaba en candidatas en vez de publicarse, o al revés."""
    if _ASKAR_N_NAMED_RE.search(text):
        return True
    ctx = f"{text}\n{context}"      # salto de línea: el «con ... Askar» de la nebulosa no cruza del titular a la fuente
    return bool(_ASKAR_RE.search(ctx)) and not _N_IS_NEBULA_RE.search(ctx)


def extract_models(text, context=""):
    """Claves canónicas («s30pro», «sv580», «origin», «vespera3») de los productos que nombra `text`.
    `context` (fuente, etiquetas) solo sirve para confirmar los nombres ambiguos de PRODUCT_NAMES."""
    t = _NOISE_RE.sub(" ", text.lower())
    t = _SPLIT_CODE_RE.sub(r"\1", t)
    ctx = f"{t} {context.lower()}"
    found = set()
    for m in _CODE_RE.finditer(t):
        code = _squash(m.group(1))
        if len(code) >= 3 and (not _NOT_A_MODEL_RE.fullmatch(code)
                               or (code in _ASKAR_N and _is_askar_n(t, context.lower()))):
            found.add(code + _squash(m.group(2)))
    for name, rx in _NAME_RES.items():
        needs = PRODUCT_NAMES.get(name)
        if needs and not any(w in ctx for w in needs):
            continue
        for m in rx.finditer(t):
            tail = _squash(m.group(1))
            if tail or needs is not None:          # las familias exigen apellido
                found.add(_squash(name) + tail)
    return found


def entry_models(entry):
    """Modelos que cubre un registro de la Bitácora: los del titular; si no nombra ninguno, los de las etiquetas.
    En SOFTWARE las etiquetas no cuentan: enumeran equipo compatible, no el producto de la noticia."""
    tags = [str(t) for t in entry.get("tags") or []]
    ctx = " ".join(tags + [str(entry.get("source") or "")])
    found = extract_models(str(entry.get("title_en") or ""), ctx) or extract_models(str(entry.get("title_es") or ""), ctx)
    if not found and entry.get("category_en") != "SOFTWARE":
        for tag in tags:
            found |= extract_models(tag, ctx)
    if found & _ASKAR_N:           # que es la nebulosa puede decirlo solo el otro titular
        titles = f"{entry.get('title_en')}\n{entry.get('title_es')}".lower()
        if _N_IS_NEBULA_RE.search(titles) and not _ASKAR_N_NAMED_RE.search(titles):
            found -= _ASKAR_N
    return found


def readable_models(label, text):
    """Los modelos de `label` («s30pro, waf») tal como los escribe `text` («S30 Pro, WAF»), para el correo."""
    out = []
    for key in label.split(", "):
        m = re.search(r"(?<!\w)" + r"[\s-]*".join(map(re.escape, key)) + r"(?!\w)", text, re.I)
        out.append(re.sub(r"\s+", " ", m.group(0)) if m else key.upper())
    return ", ".join(out)


_ANNOUNCE_RE = re.compile(r"\b(?:introduc\w+|unveil\w*|announc\w+|launch\w*|releases|new|meet|arrives?|first look)\b")


def is_announcement(entry):
    """¿Este registro PRESENTA el producto, o solo lo menciona (una primera luz, un tutorial)?"""
    if "content_type" in entry:
        return entry["content_type"] == "new_product"
    return _ANNOUNCE_RE.search(str(entry.get("title_en") or "").lower()) is not None     # registros antiguos


def extract_known_models(db, source_type=None):
    """Modelos ya cubiertos por la Bitácora. Con source_type solo los de ese origen (los registros antiguos sin
    source_type cuentan como "reviewer"). Para "official" solo cuentan los que la marca ya PRESENTÓ: si bastara
    una mención, un vídeo de primera luz con la SC591CC vetaría el anuncio posterior de esa cámara."""
    known = set()
    for entry in db:
        if source_type is not None and entry.get("source_type", "reviewer") != source_type:
            continue
        if source_type != "official" or is_announcement(entry):
            known |= entry_models(entry)
    return known


# =============================================================================================
# 1b. ¿Repite el lanzamiento de un producto ya cubierto?
# =============================================================================================
_INTRO_WORDS = (
    "presentando", "presentacion", "presentación", "presenta", "presentamos", "introducing", "introduction",
    "introduces", "unveil", "first look", "first impression", "primeras impresiones", "unboxing", "lanzamiento",
    "launch", "anuncio de", "announcing", "announces", "anunciando", "new product", "nuevo producto",
)
# Novedad SOBRE un producto (app, firmware, accesorio, modo): no repite su lanzamiento.
_ABOUT_PRODUCT_RE = re.compile(
    r"\b(?:apps?|firmware|software|updates?|actualizaci[oó]n|actualiza|drivers?|plug-?ins?|new features?|new mode"
    r"|(?:eq|mosaic|solar|planetary) mode|nuevo modo|modo nuevo|nueva funci[oó]n|accessor(?:y|ies)|accesorios?)\b"
    r"|\b(?:adapter|case|bag|filter|tripod|pier|battery|adaptador|funda|filtro|tr[ií]pode|bater[ií]a)s? (?:for|para)\b")
_TUTORIAL_OR_SALE_RE = re.compile(
    r"\b(?:tutorial|how to|c[oó]mo|step[- ]by[- ]step|sale|deals?|discount|oferta|descuento)\b|\d\s?% off")


def is_about_existing_product(title):
    return _ABOUT_PRODUCT_RE.search(title.lower()) is not None


def is_duplicate_product_introduction(title, known_models, require_intro=True, source="", is_official=False):
    """(True, modelos) si el titular vuelve a presentar productos YA cubiertos; si no, (False, None).
    Todos los modelos del titular deben ser conocidos: «Seestar S80, mayor que el S30 Pro» sigue siendo novedad.
    Prensa (require_intro=False): cualquier artículo sobre un modelo con número ya cubierto es repetición; un
    nombre sin número (Origin, Draco) sigue exigiendo verbo de anuncio, para no vetar toda noticia futura suya."""
    models = extract_models(title, source)
    if not models or not models <= known_models or is_about_existing_product(title):
        return False, None
    t = title.lower()
    if is_official and _TUTORIAL_OR_SALE_RE.search(t):
        return False, None            # lo clasifica la IA y acaba en candidatas; aquí se perdería en silencio
    label = ", ".join(sorted(models))
    if not require_intro and any(re.search(r"\d", m) for m in models):
        return True, label
    return (True, label) if any(w in t for w in _INTRO_WORDS) else (False, None)


def is_duplicate_entry(entry, title, known_models, content_type):
    """Tras la IA: (True, modelos) si el registro solo habla de productos ya cubiertos y no es una actualización."""
    models = extract_models(title, str(entry.get("source") or "") + " " + " ".join(map(str, entry.get("tags") or []))) \
        or entry_models(entry)
    if not models or not models <= known_models:
        return False, None
    if content_type == "update":
        return False, None
    if len(models) > 1 and entry.get("source_type") == "reviewer":
        return False, None            # comparativa o resumen de noticias: aporta algo aunque conozcamos cada producto
    if content_type in (None, "new_product") and (
            entry.get("category_en") == "SOFTWARE" or is_about_existing_product(title)
            or is_about_existing_product(str(entry.get("title_en") or ""))):
        return False, None
    return True, ", ".join(sorted(models))


# =============================================================================================
# 2. Tipo de contenido y decisión de publicar
# =============================================================================================
CONTENT_TYPES = ("new_product", "update", "review", "tutorial", "sale", "event", "other")
CONTENT_TYPE_GUIDE = """CONTENT TYPE: always fill "content_type" (also when relevant = false) with exactly one of:
- new_product: the announcement or launch of a product that was not on the market before.
- update: new firmware, software version, app, accessory or function for something that already exists.
- review: review, comparison, unboxing or test of a product.
- tutorial: how-to, assembly, setup, processing or usage guide.
- sale: discount, offer, shopping or buying guide.
- event: fair, anniversary, live session, installation at a site, community or company story.
- other: anything else, including promotional or demo videos of a product that was already on sale."""
_TYPE_ES = {"new_product": "producto nuevo", "update": "actualización", "review": "análisis", "tutorial": "tutorial",
            "sale": "oferta o guía de compra", "event": "evento o historia de la marca", "other": "promoción u otro contenido"}


def normalize_content_type(value):
    """Uno de CONTENT_TYPES, o None si falta o no se reconoce (se trata con prudencia, no se adivina)."""
    v = re.sub(r"[\s-]+", "_", value.strip().lower()) if isinstance(value, str) else None
    return v if v in CONTENT_TYPES else None


def is_independent_youtuber(item):
    """Canal de YouTube que no es de una marca ni prensa (los de creadores.json)."""
    return bool(item.get("is_youtube")) and not item.get("is_mfg") and not item.get("is_press")


def is_software_release(item):
    """Releases de GitHub/GitLab: son actualizaciones por construcción, diga lo que diga (o falte) la IA."""
    return item.get("is_mfg", False) and item["source"].startswith(("GitHub Releases", "GitLab Releases"))


def decide(item, content_type):
    """'publish' | 'candidate'. De un canal oficial solo se publica solo la novedad; lo demás lo decide el dueño
    por correo. Prensa y youtubers no cambian: lo que la IA da por relevante se publica."""
    if not item.get("is_mfg", False) or is_software_release(item) or content_type in ("new_product", "update"):
        return "publish"
    return "candidate"


def candidate_reason(content_type):
    if content_type is None:
        return "Canal oficial, pero sin clasificar: no consta que sea una novedad"
    return f"Canal oficial, pero no es una novedad: {_TYPE_ES[content_type]}"


# =============================================================================================
# 3. Memoria de decisiones por URL
# =============================================================================================
SEEN_FILE = os.path.join(curacion.TOOLS_DIR, "vistas_equipo.json")
SEEN_EXPIRY_DAYS = 60      # > 45 días, la ventana de antigüedad más larga: al caducar, la noticia ya no puede volver
MAX_SEEN = 1500            # 36 titulares distintos en 10 días de registros (~4/día) x 60 días = ~240, con holgura


class SeenMemory:
    """Decisiones YA tomadas sobre una URL, para no volver a preguntar a la IA ni cambiar de opinión.
    Quien llama solo anota decisiones firmes: nunca un fallo transitorio ni un descarte por cupo.
    Fichero ilegible: `error` lleva el motivo, no se recuerda nada y NO se sobrescribe."""

    def __init__(self, path, now=None):
        self.path, self.error, self.entries = path, None, {}
        self.now = now or curacion.utcnow()
        self.dirty = not os.path.exists(path)      # que exista siempre: el workflow lo añade con git add
        try:
            for e in curacion.load_json(path, {"seen": []})["seen"]:
                self.entries[e["url"]] = {k: str(e[k]) for k in ("url", "title", "reason", "date")}
        except Exception as e:
            self.entries, self.error = {}, f"{os.path.basename(path)} ilegible ({type(e).__name__})"
            return
        cut = (self.now - timedelta(days=SEEN_EXPIRY_DAYS)).strftime("%Y-%m-%d")
        fresh = {u: e for u, e in self.entries.items() if e["date"] >= cut}
        self.dirty = self.dirty or len(fresh) != len(self.entries)
        self.entries = fresh

    def __contains__(self, url):
        return url in self.entries

    def remember(self, item, reason):
        self.entries[item["url"]] = {"url": item["url"], "title": item["title"][:200], "reason": reason,
                                     "date": self.now.strftime("%Y-%m-%d")}
        self.dirty = True

    def save(self):
        """Escritura atómica, solo si algo cambió. Devuelve True si escribió."""
        if self.error or not self.dirty:
            return False
        rows = sorted(self.entries.values(), key=lambda e: e["date"], reverse=True)[:MAX_SEEN]   # orden estable
        curacion.save_json(self.path, {"seen": rows})
        self.dirty = False
        return True
