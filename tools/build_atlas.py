"""
Genera las páginas Atlas de la web (ES y EN) a partir de:
  - los textos de este fichero (cada cadena en los dos idiomas: T("es", "en")),
  - obs/observaciones.json (tu trabajo: cielo profundo, tránsitos, eclipse).

Páginas que genera (y su gemela -en / en.html):
  index.html · observaciones.html · herramientas.html · bitacora.html (+ programas*.html: redirección)
  cabrascripts.html: el catálogo de Scripts PixInsight (17-12-2026: lista de scripts + cómo instalar el repositorio, #instalar)
  fielddepth3d.html · stellarchemistry.html · stellarpopulations.html: una página por script (SCRIPTS; la de FieldDepth3D fue cabrascripts del 13 al 17-12)
  eclipse-2026.html · una ficha por observación (cielo-*.html, transito-*.html)

Después ejecuta SIEMPRE, en este orden y desde la raíz del repo:
    python tools/build_atlas.py
    python tools/sync_nav.py        (pone cabecera, cajón y pie)
    python tools/seo_inject.py      (canonical, hreflang, Open Graph, sitemap)

Para añadir una observación: añade su entrada en obs/observaciones.json (y sus ficheros en
obs/<slug>/) y vuelve a ejecutar los tres comandos.

Interior Atlas II en TODAS las páginas que genera (migración, ver propuestas-estetica/PLAN-MIGRACION.md): marcado del
prototipo aprobado (propuestas-estetica/v2/) con clases de atlas/atlas2.css, sin style="" salvo las letras de llamada
de la lámina del techo. page(): cargan atlas2.css y NO index.css ni atlas.css.
  - F3 (12-11-2026): portada, Observaciones, Herramientas, Programas y Bitácora.
  - F4 (12-11-2026): las láminas de cada observación (build_obs_page), con el diseño de v2/transito-qatar1b.html,
    las variantes de cielo profundo y eclipse, y su relato con referencias (campo `story` de observaciones.json,
    que sale de propuestas-estetica/d4-investigacion/RELATOS.md; fidelidad: tools/check_relatos.py). Una
    observación sin `story` se pinta igual, sin hueco.
Las rejillas usan la miniatura ligera <curva>-m.webp si existe (la escribe tools/miniaturas.py); si no, el original.
La carta animada de la portada sale de tools/atlas2/carta_capricornio.py (figure_for_page) y la mueve
atlas/capricornus2.js; la lámina del techo corredizo, de tools/atlas2/d3/ (letras en llamadas.json).
"""
import html
import json
import math
import os
import re
import struct
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://cabraspace.com"
LANGS = ("es", "en")


class T:
    """A bilingual string."""
    def __init__(self, es, en=None):
        self.es, self.en = es, (en if en is not None else es)

    def __call__(self, lang):
        return self.es if lang == "es" else self.en


def tr(x, lang):
    return x(lang) if isinstance(x, T) else x


def fname(base, lang):
    """ES file name -> file name in `lang`."""
    if lang == "es":
        return base
    if base == "index.html":
        return "en.html"
    if base.endswith("/"):            # an app in its own folder (cabraplanes/): the English twin lives in <folder>/en/
        return base + "en/"
    page, _, anchor = base.partition("#")
    return page[:-5] + "-en.html" + ("#" + anchor if anchor else "")


def esc(s):
    return html.escape(str(s), quote=True)


# ---------------------------------------------------------------- icons
ICON = {
    "arrow": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"></path></svg>',
    "web": '<svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h10M18 7h2M4 17h4M12 17h8"></path><circle cx="16" cy="7" r="2"></circle><circle cx="10" cy="17" r="2"></circle></svg>',
    "cloud": '<svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M17.5 19H8a5 5 0 1 1 1.3-9.8A6 6 0 0 1 20 12a3.5 3.5 0 0 1-2.5 7z"></path></svg>',
    "ghs": '<svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 4v16h16"></path><path d="M7 17c5 0 5-10 12-10"></path></svg>',
    "globe": '<svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"></circle><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"></path></svg>',
    "pm": '<svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M17 5H7l5 7-5 7h10"></path></svg>',
    "planes": '<svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="6"></circle><path d="M2 20 22 4"></path></svg>',
    "obs": '<svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="3"></circle><path d="M12 3v2M12 19v2M3 12h2M19 12h2"></path></svg>',
    "down": '<svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12m-5-5 5 5 5-5M4 20h16"></path></svg>',
    "code": '<svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 8l-4 4 4 4M16 8l4 4-4 4M13.5 5l-3 14"></path></svg>',
    "play": '<svg width="24" height="24" viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5v14l11-7z" fill="#f3d27e"></path></svg>',
}
ARROW = ICON["arrow"]

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "atlas2"))
import carta_capricornio  # noqa: E402  (tools/atlas2/carta_capricornio.py: the animated figure, stdlib only here)
from atlas3 import cielo_pagina  # noqa: E402  (tools/atlas3/cielo_pagina.py: the four entries of a deep-sky plate, and the strip of the home page)
ATLAS = sys.modules[__name__]    # what cielo_pagina borrows its helpers from

# Atlas II pieces (F3)
A2_ASSET_V = "20261204e"      # ?v= of the scripts this file links (armilar.js, capricornus2.js); atlas2.css: sync_nav VERSION
NOTAS_V = "20261203c"            # ?v= of atlas/notas.js (G9; its styles are atlas2.css §20: sync_nav VERSION)
LUPA_V = "20261222a"            # ?v= of atlas/lupa.js (atlas2.css, which carries its styles: sync_nav VERSION)
A3_V = "20261222a"              # ?v= of the Atlas III pieces (atlas/pieza-*.css / .js), linked only by the pages that use them
A2_FONTS = ('\n  <link rel="preconnect" href="https://fonts.googleapis.com">'
            '\n  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
            '\n  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Bodoni+Moda:ital,opsz,wght@0,6..96,400..700;'
            '1,6..96,400..700&family=Figtree:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap">')
PLAY = ('<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" aria-hidden="true">'
        '<circle cx="12" cy="12" r="9.5"></circle><path d="M10 8.2v7.6l6-3.8z" fill="currentColor"></path></svg>')
BACK = ('<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M19 12H5M11 6l-6 6 6 6"></path></svg>')


def cartela(num, label=""):
    """<p class="cartela">Tabula I <i>·</i> label</p> (D2: I Herramientas · II Observaciones · III Bitácora · IV Scripts PixInsight).
    Numbering rule (F5, decision J): «Tabula» numbers the SECTION; «Nº» (tools) / «Lám.»·«Pl.» (plates) numbers the PIECE inside
    its section, after the Tabula: «Tabula I · Nº III · Estirado», «Tabula II · Lám. V · Curva de luz». Always pass the Tabula.
    A cartela is one line that never wraps: above 32 characters it does not fit a phone (measured at 390 px with
    «Tabula II · Photography and measurements»), so it gets .cartela--larga and atlas2.css hides the label there."""
    if not label:
        return f'<p class="cartela">{num}</p>'
    # F4: plate cartelas are longer (the subtitle): measured, «Lám. III · Eclipse total · 12 · VIII · 2026 · Mirador del
    # Cabrero» overflowed its column from 540 to 860 px. Two more steps: > 40 characters, label hidden below 760 px;
    # > 52, below 960 px (atlas2.css §17). The F3 cartelas (<= 40) do not change.
    # F5c (J): the Tabula prefix makes every cartela longer. Two steps added, measured with a width sweep 1920 -> 360: > 26,
    # label hidden below 410 px (a 360 px phone holds 26 characters); > 64, below 1100 px (the eclipse plate, 77, overflowed at 1024).
    n = len(re.sub(r"<[^>]*>", "", f"{num} · {label}"))
    long_ = ((" cartela--l26" if n > 26 else "") + (" cartela--larga" if n > 32 else "") + (" cartela--l40" if n > 40 else "")
             + (" cartela--l52" if n > 52 else "") + (" cartela--l64" if n > 64 else ""))
    return f'<p class="cartela{long_}">{num}<span class="cartela-l"> <i>·</i> {label}</span></p>'


# ---------------------------------------------------------------- shared text
TOOLS = [  # href, engraving (.grab-*), name, short, long, tag, more (second line on the Web tools page)
    # «more»: texts of the approved prototype (propuestas-estetica/v2/herramientas.html), taken from each tool's own
    # page; the EN from the EN twin of that page where it has one.
    # TOOLS[0] is the major card (Nº I, with a capture: MAJOR_CAPTURE). CabraPlanes became Nº I on 03-12-2026 (Nino).
    ("cabraplanes/", "transito", "CabraPlanes",
     T("Aviones por delante del Sol y la Luna.", "Aircraft crossing the Sun and the Moon."),
     T("Te avisa minutos antes de que un avión cruce el Sol o la Luna desde donde estás, y te dice a qué horas cruzan las aerovías.",
       "Warns you minutes before an aircraft crosses the Sun or the Moon from where you stand, and tells you when the airways cross them."),
     T("En vivo", "Live"),
     T("Para el móvil o la tableta en el campo: cuenta atrás con sonido, el disco a escala con las trayectorias, tu encuadre y el plan de hoy y mañana.",
       "For your phone or tablet in the field: audible countdown, the disc to scale with the tracks, your camera frame and the plan for today and tomorrow.")),
    ("cabraspace-imaging-workflow.html", "placa", "CabraSpace Web",
     T("Procesa tu imagen en el navegador.", "Process your image in the browser."),
     T("Procesa tus imágenes en el navegador: estirado, máscaras, anotación y separación de estrellas.",
       "Process your images in the browser: stretching, masks, annotation and star separation."),
     T("Beta", "Beta"),
     T("Basado en el cockpit de PixInsight. Estirado, calibración y mezcla en tiempo real.",
       "Based on the PixInsight cockpit. Real-time stretching, calibration and blending.")),
    ("astroforecast.html", "techo", "Astro Forecast",
     T("Cómo será la noche en AstroCamp.", "Tonight at AstroCamp."),
     T("Probabilidad de abrir, consejos de adquisición y sensores en vivo para AstroCamp.",
       "Chance of opening, acquisition advice and live sensors for AstroCamp (Spain)."),
     T("Planificación", "Planning"),
     T("Previsión de las condiciones de observación para AstroCamp (Nerpio), con los consejos según la noche y la cúpula de cualquier objeto.",
       "Observing-condition forecast for AstroCamp (Nerpio, Spain), with advice for the night and the dome path of any target.")),
    ("autoghs.html", "histograma", "AutoGHS",
     T("Estirado GHS automático.", "Automatic GHS stretch."),
     T("Estirado automático con Generalised Hyperbolic Stretch, directamente en la web.",
       "Automatic Generalised Hyperbolic Stretch, right in your browser."),
     T("Estirado", "Stretch"),
     T("Para tomas en banda estrecha o banda ancha, preservando el color y controlando el rango dinámico. Lee FITS, XISF, TIFF de 16 bits, PNG o JPG.",
       "For narrowband or broadband images, preserving colour ratios and controlling dynamic range. Reads FITS, XISF, 16-bit TIFF, PNG or JPG.")),
    ("contaminacion-mapa.html", "factorias", T("Contaminación lumínica", "Light pollution"),
     T("El brillo del cielo en tu zona.", "Sky brightness near you."),
     T("El mapa interactivo para elegir dónde montar.", "The interactive map to choose where to set up."),
     T("Planificación", "Planning"),
     T("Encuentra los cielos más oscuros cerca de ti antes de cargar el coche, con DarkSkySites (mapa VIIRS y simulador APEX) o con Light Pollution Map (escala Bortle con decimales).",
       "Find the darkest skies near you before you pack the car, with DarkSkySites (VIIRS map and APEX simulator) or Light Pollution Map (Bortle scale with decimals).")),
    ("pixelmath.html", "pizarra", "PixelMath-teca",
     T("Fórmulas listas para copiar.", "Formulas ready to copy."),
     T("Más de 100 fórmulas PixelMath agrupadas, con un simulador en tiempo real para SHO y RGB.",
       "Over 100 grouped PixelMath formulas, with a live simulator for SHO and RGB."),
     T("Consulta", "Reference"),
     T("Prueba las mezclas en el simulador con tus propias imágenes y copia las ecuaciones directamente a PixInsight.",
       "Try the blends in the simulator with your own images and copy the equations straight into PixInsight.")),
]
TOOL_NAME_HTML = {"CabraSpace Web": 'CabraSpace <em class="gi">Web</em>', "PixelMath-teca": '<span class="nb">PixelMath-teca</span>',
                  "CabraPlanes": 'Cabra<em class="gi">Planes</em>'}

KIND = {
    "deep-sky": T("Cielo profundo", "Deep sky"),
    "transit": T("Exoplanetas", "Exoplanets"),
    "eclipse": T("Eclipses", "Eclipses"),
}
FAMILY = {"deep-sky": "foto", "eclipse": "foto", "transit": "med"}
ANCHOR = {"deep-sky": "cielo-profundo", "transit": "exoplanetas", "eclipse": "eclipses"}
MONTHS = {"es": ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"],
          "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]}


def short_date(iso, lang):
    if not iso:
        return ""
    y, m, d = iso[:10].split("-")
    return f"{int(d)} · {MONTHS['es'][int(m) - 1]}" if lang == "es" else f"{int(d)} {MONTHS['en'][int(m) - 1]}"


def roman(n):
    vals = [(10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    out = ""
    for v, s in vals:
        while n >= v:
            out += s
            n -= v
    return out


# ---------------------------------------------------------------- page shell
def page(lang, base, title, desc, body, og_image=None, extra_head="", extra_js="", interior="a2", main_extra=""):
    """Page shell, Atlas II interior: web fonts + atlas/atlas2.css (sync_nav.py puts atlas2-marco.css before it and
    adds no atlas.css), plain <main>. The marco (sheet, header, footer) is sync_nav.py's. Since F4 every generated page
    is "a2"; the Atlas I branch (index.css + atlas.css, <main class="a3 page">) was removed with its last user."""
    if interior != "a2":
        raise ValueError("build_atlas.py only writes Atlas II pages since F4")
    og = f'\n  <meta name="cabra:og-image" content="{SITE}/{og_image}">' if og_image else ""
    sheets = A2_FONTS + '\n  <link rel="stylesheet" href="atlas/atlas2.css">'
    main_open = f"  <main{main_extra}>"
    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
  <link rel="icon" href="favicon_cabra.png" type="image/png">
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(desc)}">{og}
  <!-- ATLAS-PAGE: generada por tools/build_atlas.py; editar ahí y re-ejecutar -->{sheets}{extra_head}
</head>
<body>
  <script>
    if (localStorage.getItem('night-vision') === 'enabled') {{ document.body.classList.add('night-vision'); }}
  </script>
  <header id="navbar"></header>
{main_open}
{body}
  </main>
  <footer></footer>
{extra_js}
</body>
</html>
"""


def pieza(name, css=True, js=True):
    """(extra_head, extra_js) of an Atlas III piece: atlas/pieza-<name>.css and .js, only on the pages that ask for it. The sheet goes
    after atlas2.css (page() writes extra_head there) and the script is deferred. ?v= is A3_V for every piece."""
    head = f'\n  <link rel="stylesheet" href="atlas/pieza-{name}.css?v={A3_V}">' if css else ""
    tag = f'\n  <script src="atlas/pieza-{name}.js?v={A3_V}" defer></script>' if js else ""
    return head, tag


# ---------------------------------------------------------------- media sizes (stdlib: width/height attributes)
def img_size(rel):
    """(width, height) of a local PNG or JPEG read from its header, or None. Stdlib only (no Pillow here)."""
    try:
        with open(os.path.join(ROOT, rel), "rb") as f:
            head = f.read(32)
            if head[:8] == b"\x89PNG\r\n\x1a\n":
                return struct.unpack(">II", head[16:24])
            if head[:4] == b"RIFF" and head[8:12] == b"WEBP":          # WebP (the -m.webp thumbnails): lossy, lossless, extended
                kind = head[12:16]
                if kind == b"VP8 ":
                    return struct.unpack("<HH", head[26:30])[0] & 0x3FFF, struct.unpack("<HH", head[26:30])[1] & 0x3FFF
                if kind == b"VP8L":
                    bits = struct.unpack("<I", head[21:25])[0]
                    return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
                if kind == b"VP8X":
                    return int.from_bytes(head[24:27], "little") + 1, int.from_bytes(head[27:30], "little") + 1
                return None
            if head[:2] != b"\xff\xd8":
                return None
            f.seek(2)
            while True:
                b = f.read(1)
                while b and b != b"\xff":
                    b = f.read(1)
                while b == b"\xff":
                    b = f.read(1)
                if not b:
                    return None
                marker = b[0]
                if marker == 0x01 or 0xD0 <= marker <= 0xD8:
                    continue
                seg = struct.unpack(">H", f.read(2))[0]
                if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):   # SOFn: precision, height, width
                    f.read(1)
                    h, w = struct.unpack(">HH", f.read(4))
                    return w, h
                f.seek(seg - 2, 1)
    except (OSError, struct.error):
        return None


def mp4_size(rel):
    """(width, height) of a local MP4's first video track (its tkhd box), or None."""
    try:
        data = open(os.path.join(ROOT, rel), "rb").read()
    except OSError:
        return None
    i = data.find(b"tkhd")
    while i > 3:
        size = struct.unpack(">I", data[i - 4:i])[0]
        w, h = struct.unpack(">II", data[i - 4 + size - 8:i - 4 + size])
        if w and h:
            return w >> 16, h >> 16
        i = data.find(b"tkhd", i + 4)
    return None


def wh(size):
    return f' width="{size[0]}" height="{size[1]}"' if size else ""


def same_file(a, b):
    """True if two local files have the same bytes (a video poster that IS the field image)."""
    pa, pb = os.path.join(ROOT, a), os.path.join(ROOT, b)
    try:
        if a == b:
            return True
        if os.path.getsize(pa) != os.path.getsize(pb):
            return False
        return open(pa, "rb").read() == open(pb, "rb").read()
    except OSError:
        return False


# ---------------------------------------------------------------- observations
def load_obs():
    p = os.path.join(ROOT, "obs", "observaciones.json")
    data = json.load(open(p, encoding="utf-8"))
    data.sort(key=lambda o: o.get("date_iso") or "", reverse=True)
    # plate numbers (Lám. I, II…) in chronological order, stable over time; _n is the same number, for the
    # previous / next links of each plate
    for i, o in enumerate(sorted(data, key=lambda o: o.get("date_iso") or "")):
        o["_lam"] = roman(i + 1)
        o["_n"] = i + 1
    return data


def obs_page(o):
    return o.get("page") or {"transit": f"transito-{o['slug']}.html", "deep-sky": f"cielo-{o['slug']}.html",
                              "eclipse": f"{o['slug']}.html"}[o["kind"]]


def obs_title(o, lang):
    t = o.get("title", {})
    return t.get(lang) or t.get("es") or o.get("object", o["slug"])


def obs_thumb(o):
    return o.get("thumb")


def thumb_src(o):
    """What the grids show: the light copy <thumb>-m.webp next to the thumbnail if tools/miniaturas.py wrote one (the
    transit curves: 800 px WebP of ~70 KB instead of the 1600 px PNG of ~700 KB), else the thumbnail itself. The plate
    keeps the original."""
    t = obs_thumb(o)
    if t:
        small = os.path.splitext(t)[0] + "-m.webp"
        if os.path.isfile(os.path.join(ROOT, small)):
            return small
    return t


def page_src(rel):
    """What a plate page shows for an image: the full-size WebP copy <name>.webp next to a PNG if tools/miniaturas.py wrote
    one (the transit curves: 1600 px, 120-190 KB instead of 600-860 KB; Ronda 2 · 4), else the file itself. The lupa link
    keeps pointing at the PNG original, which is only downloaded when it is asked for. A plain <img src>, no <picture>: every
    browser the site supports reads WebP, and the PNG is one click away through the lupa."""
    if rel and rel.lower().endswith(".png"):
        w = os.path.splitext(rel)[0] + ".webp"
        if os.path.isfile(os.path.join(ROOT, w)):
            return w
    return rel


def mobile_picture(img, rel):
    """Wrap a photo that opens a page in <picture> with a phone <source>, if tools/miniaturas.py wrote its 800 px copy
    <name>-800.jpg (jury r4, fix 2: the eclipse corona, 2000 px, was the phone LCP of Observaciones and of its plate).
    <source media> and not srcset/sizes (Gemini review r5 F3): with srcset a 3x phone multiplies 100vw by its DPR and still
    took the 2000 px file; the media query sends every screen up to 600 px to the copy whatever its DPR, and wider ones keep
    the original. <picture> is display: contents (atlas2.css), so the img keeps its place in the layout."""
    if not rel:
        return img
    small = os.path.splitext(rel)[0] + "-800.jpg"
    if not os.path.isfile(os.path.join(ROOT, small)):
        return img
    return f'<picture><source media="(max-width: 600px)" srcset="{small}"{wh(img_size(small))}>{img}</picture>'


# ---------------------------------------------------------------- Atlas II index pages (F3, 12-11-2026)
# Marcado del prototipo aprobado (propuestas-estetica/v2/index.html, observaciones.html, herramientas.html,
# bitacora.html, programas.html) con las piezas de atlas/atlas2.css. Datos: obs/observaciones.json y, en el
# navegador, latest.json (portada) y equipamiento/novedades/youtube_courses.json (Bitácora), que los robots
# actualizan sin regenerar el HTML: por eso esas cifras las calcula el JavaScript, nunca este fichero.
def thumb_alt(o, lang):
    """Alt of a plate's thumbnail: the alt of the media it comes from (transit curves), else the title."""
    m = next((x for x in o.get("media", []) if x.get("src") == obs_thumb(o)), None)
    return ((m or {}).get("alt") or {}).get(lang) or obs_title(o, lang)


def nb_title(o, lang):
    """Plate title with the designation kept on one line (prototype: «Tránsito de <span class="nb">Qatar-1 b</span>»)."""
    t = esc(obs_title(o, lang))
    obj = esc(o.get("object") or "")
    if o["kind"] == "transit" and obj and obj in t:
        return t.replace(obj, f'<span class="nb">{obj}</span>', 1)
    head, sep, rest = t.partition(", ")
    if sep and " " in head and len(head) <= 12:          # «PK 164+31.1, nebulosa planetaria»
        return f'<span class="nb">{head}</span>, {rest}'
    return t


def lam_meta(o, lang, year=False):
    lam = T(f"Lám. {o['_lam']}", f"Pl. {o['_lam']}")(lang)
    d = short_date(o.get("date_iso"), lang)
    if year and o.get("date_iso"):
        d += (" · " if lang == "es" else " ") + o["date_iso"][:4]
    part = f'<span class="etq etq--pt">{T("parcial", "partial")(lang)}</span>' if o.get("status") == "parcial" else ""
    return (f'<span class="lam-meta"><span class="caps">{lam}</span>'
            f'<span class="fell">{tr(KIND[o["kind"]], lang)} · {d}</span>{part}</span>')


RET = '<span class="ret" aria-hidden="true"><i></i></span>'


# ---- coordinates (C, 2-XII-2026). obs/observaciones.json: "coords": {"ra": "09h55m52.4s", "dec": "+69°40′47″", "const": "UMa",
# "src": "SIMBAD …"} (J2000/ICRS; SIMBAD, see obs/FUENTES.md). A plate without it (the eclipse) simply has none of what depends on it.
CONST = {"UMa": T("Osa Mayor", "Ursa Major"), "Lyn": T("Lince", "Lynx"), "Her": T("Hércules", "Hercules"),
         "Peg": T("Pegaso", "Pegasus"), "Dra": T("Dragón", "Draco"), "And": T("Andrómeda", "Andromeda")}


def sky_pos(o):
    """(ra_deg, dec_deg) of an observation from its coords strings, or None."""
    c = o.get("coords")
    if not c:
        return None
    h, m, sec = (float(x) for x in re.match(r"(\d+)h(\d+)m([\d.]+)s", c["ra"]).groups())
    sign, d, mm, ss = re.match(r"([+−-])(\d+)°(\d+)′([\d.]+)″", c["dec"]).groups()      # seconds may be decimal, like RA (R16)
    dec = int(d) + int(mm) / 60 + float(ss) / 3600
    return (h + m / 60 + sec / 3600) * 15, -dec if sign in "−-" else dec


def coord_line(o):
    """«α 09h 55m 52s · δ +69° 40′ 47″»: seconds of time rounded to the whole second, the same in both languages."""
    c = o.get("coords")
    if not c:
        return ""
    h, m, sec = (float(x) for x in re.match(r"(\d+)h(\d+)m([\d.]+)s", c["ra"]).groups())
    t = int(round(h * 3600 + m * 60 + sec)) % 86400
    dec = c["dec"].replace("°", "° ").replace("′", "′ ").replace("″", "″")
    return f"α {t // 3600:02d}h {t % 3600 // 60:02d}m {t % 60:02d}s · δ {dec.strip()}"


def sky_sep(a, b):
    """Angular separation in degrees between two observations (haversine on the J2000 positions), or None."""
    pa, pb = sky_pos(a), sky_pos(b)
    if not pa or not pb:
        return None
    r1, d1, r2, d2 = (math.radians(x) for x in (*pa, *pb))
    h = math.sin((d2 - d1) / 2) ** 2 + math.cos(d1) * math.cos(d2) * math.sin((r2 - r1) / 2) ** 2
    return math.degrees(2 * math.asin(min(1.0, math.sqrt(h))))


def sky_note(o, other, lang):
    """C7: «a 21° en el cielo · Lince», the line under a neighbouring plate's title (empty if either plate has no coords).
    The constellation is the neighbour's, and only if it is in CONST."""
    sep = sky_sep(o, other)
    if sep is None or sep < 1:          # the same field (two transits of one star): «a 0°» says nothing, so no note (R16)
        return ""
    con = CONST.get((other.get("coords") or {}).get("const"))
    txt = T(f"a {sep:.0f}° en el cielo", f"{sep:.0f}° away in the sky")(lang) + (f" · {con(lang)}" if con else "")
    return f'<span class="lam-cielo">{txt}</span>'


# Ronda 2 · 7: on every plate and on the lists the notch of the meridian of AstroCamp advances in real time, quietly (atlas2.js §7):
# "ambiente" = no line for screen readers (only the portada, <main data-meridiano>, has it).
MERIDIANO_AMBIENTE = ' data-meridiano="ambiente"'


def main_attrs(o):
    """data-obj / data-ra / data-dec of <main> (decimal degrees): atlas2.js §7 puts the object's two indices on the orla.
    data-meridiano="ambiente": and, on every plate, the quiet notch of the meridian (Ronda 2 · 7)."""
    p = sky_pos(o)
    if not p:
        return MERIDIANO_AMBIENTE
    name = esc((o.get("object") or o["slug"]).split(" (")[0])
    return f' data-obj="{name}" data-ra="{p[0]:.5f}" data-dec="{p[1]:.5f}"' + MERIDIANO_AMBIENTE


def lam_img(img, extra="", o=None):
    """Image of a plate card inside its fixed frame: .lam-img is the box of the picture (the hover zoom stays inside it) and
    .ret, in it, the viewfinder reticle (atlas2.css §10, «ajustar con precisión»). With coords (C2-coord) the same hover
    writes them in the corner of the reticle (.coord; decorative: the plate says them again, once, in its ficha).
    `extra` (the video badge) follows."""
    line = coord_line(o) if o else ""
    coord = f'<span class="coord" aria-hidden="true">{line}</span>' if line else ""
    return f'<span class="lam-img">{img}{RET}{coord}</span>{extra}'


def lam_card(o, lang, cls="lam", kind_attr=True, note="", coords=True):
    """<a class="lam"> plate card (atlas2.css §10). data-kind lets the Observations filters hide it. `note` goes under the title.
    The coordinate line of the reticle goes only on photographs (V4: not on a light-curve chart) and not on the small thumbnails of the
    previous/next plate (V5: there the note «a N° en el cielo» already says where it is): coords=False."""
    thumb = thumb_src(o)
    enc = ' class="encaja"' if o["kind"] == "transit" else ""
    img = f'<img{enc} src="{thumb}" alt="{esc(thumb_alt(o, lang))}"{wh(img_size(thumb))} loading="lazy">' if thumb else ""
    da = f' data-kind="{o["kind"]}"' if kind_attr else ""
    return (f'<a class="{cls}" href="{fname(obs_page(o), lang)}"{da} data-vt="{o["slug"]}"><span class="lam-marco">{lam_img(img, o=o if coords and o["kind"] != "transit" else None)}</span>'
            f'{lam_meta(o, lang)}<span class="lam-t">{nb_title(o, lang)}</span>{note}</a>')


def friso(kind, aria, num, caption):
    return (f'<figure class="friso-fig">\n  <div class="friso friso-{kind}" role="img" aria-label="{esc(aria)}"></div>\n'
            f'  <figcaption class="pie-lam"><span class="caps">{num}</span><span class="fell">{caption}</span></figcaption>\n</figure>')


FILETE = '<div class="filete" aria-hidden="true"></div>'
LAM_WORD = T("láminas", "plates")


# ---------------------------------------------------------------- log rows, pre-rendered (D1 / J-wpo, 2-XII-2026)
# The robots update latest.json, equipamiento.json, novedades.json and youtube_courses.json WITHOUT regenerating the HTML, so
# the browser still reads them and repaints the list (the inline scripts of the Bitácora and the home). What this file adds is
# the first paint: the same rows as of the last build, so the lists, the filter counters and the closing line are already in
# the HTML. Before, they were empty and filled in after fetch(), and the page jumped (CLS 0,132 measured on the Bitácora).
# The functions below port, line by line, the JavaScript of build_bitacora() and build_home(): same order, same dates, same
# label (their output and the script's must stay equal while the data does not change).
ARR_SVG = ('<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" '
           'stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"></path></svg>')
LOG_TAG = {"hw": T("Equipo", "Equipment"), "sw": T("Software", "Software"), "yt": T("Curso", "Course")}
YT_UNIT = {"a": "y", "m": "mo", "d": "d", "sem.": "wk", "h": "h"}
LOG_PAGE = 25                                            # rows of the first paint (= `shown` of the script)


def load_json_list(name):
    try:
        with open(os.path.join(ROOT, name), encoding="utf-8") as f:
            data = json.load(f)
        return data
    except (OSError, ValueError):
        return []


def log_cap(s):
    s = s or ""
    return s[:1] + s[1:].lower() if s == s.upper() else s


def log_rel(s, lang):
    """«Emitido hace 3 a» / «hace 3 a» -> «hace 3 a» (ES) · «3 y ago» (EN)."""
    s = re.sub(r"^Emitido\s+", "", s or "")
    m = lang == "en" and re.match(r"^hace (\d+) (a|m|d|sem\.|h)$", s)
    return f"{m.group(1)} {YT_UNIT[m.group(2)]} ago" if m else s


def log_rows(lang):
    """Rows of the whole record (hardware, software, courses), newest first, like the script of the Bitácora."""
    sfx = "en" if lang == "en" else "es"
    rows = []
    for x in load_json_list("equipamiento.json"):
        rows.append({"k": "hw", "date": x.get("date") or "", "t": x.get("title_" + sfx) or "",
                     "src": x.get("source") or log_cap(x.get("category_" + sfx)), "url": x.get("url") or ""})
    for x in load_json_list("novedades.json"):
        rows.append({"k": "sw", "date": x.get("date") or "", "t": x.get("title_" + sfx) or "",
                     "src": log_cap(x.get("category_" + sfx)), "url": x.get("url") or ""})
    for x in load_json_list("youtube_courses.json"):
        rows.append({"k": "yt", "date": "", "rel": x.get("published_relative") or "", "t": x.get("title_" + sfx) or "",
                     "src": x.get("author") or "", "url": x.get("url") or ""})
    rows.sort(key=lambda r: r["date"], reverse=True)            # stable, like Array.prototype.sort
    return rows


def safe_url(u):
    """Only http(s) links reach an href: the JSON of the robots comes from outside (R1, 02-12-2026)."""
    u = str(u or "").strip()
    return u if re.match(r"https?://[^\s\"<>]+$", u, re.I) else ""


def log_items(rows, lang, home=False):
    out, prev = [], None
    for r in rows:
        dl = short_date(r["date"], lang) if r["date"] else log_rel(r.get("rel"), lang)
        same = dl == prev
        prev = dl
        tag = LOG_TAG[r["k"]](lang)
        url = safe_url(r["url"])

        def wrap(cls):
            if url:
                return f'<a class="{cls}" href="{esc(url)}" target="_blank" rel="noopener noreferrer">', "</a>"
            return f'<span class="{cls}">', "</span>"
        if home:
            op, cl = wrap("bit-f")
            out.append(f'<li>{op}<span class="bit-d">{dl}</span>'
                       f'<span class="bit-t">{esc(r["t"])}</span><span class="bit-g">{tag}</span>'
                       f'<span class="bit-a">{ARR_SVG}</span>{cl}</li>')   # jury r4 fix 5: the same arrow that slides as in the Bitacora
            continue
        op, cl = wrap("bit-f" + (" is-mismo" if same else ""))
        src = f'<span class="bit-s">{esc(r["src"])}</span>' if r["src"] and r["src"].lower() != tag.lower() else ""
        out.append(f'<li data-k="{r["k"]}">{op}'
                   f'<span class="bit-d">{esc(dl or "—")}</span><span class="bit-t">{esc(r["t"])}{src}</span>'
                   f'<span class="bit-g">{tag}</span><span class="bit-a">{ARR_SVG}</span>{cl}</li>')
    return "".join(out)


def log_home_rows(lang):
    """The 4 most recent entries of latest.json (software and hardware), like the script of the home."""
    sfx = "en" if lang == "en" else "es"
    try:
        with open(os.path.join(ROOT, "latest.json"), encoding="utf-8") as f:
            j = json.load(f)
    except (OSError, ValueError):
        return []
    rows = [{"k": k, "date": x.get("date") or "", "t": x.get("title_" + sfx) or "", "src": "", "url": x.get("url") or ""}
            for k, key in (("sw", "software"), ("hw", "hardware")) for x in (j.get(key) or [])]
    rows.sort(key=lambda r: r["date"], reverse=True)
    return rows[:4]


def home_picks(obs, n=4):
    """Home: the newest of each kind (variety of the work), then more photographs, then the rest."""
    picks = []
    for k in ("transit", "eclipse", "deep-sky"):
        x = next((o for o in obs if o["kind"] == k), None)
        if x:
            picks.append(x)
    picks += [o for o in obs if o not in picks and FAMILY[o["kind"]] == "foto"]
    picks += [o for o in obs if o not in picks]
    return picks[:n]


def tool_name(n, lang):
    """Name of a tool card: the italic-gold form of TOOL_NAME_HTML when the tool has one, else the escaped name."""
    n = tr(n, lang)
    return TOOL_NAME_HTML.get(n, esc(n))


# Jury r4 (fix 3, 2-XII-2026): a detail of the viewer at about its real size (M82 and the viewer toolbar), captured from the
# real page at 2x with obs/m82/full.jpg loaded and AutoSTF off, cropped to 1460 x 828; the whole 1200 px screenshot
# (atlas/img/cabraspace-web.jpg) shrunk to a 420-730 px card could not be read.
CSW_ALT = T("Detalle de CabraSpace Web: el visor con una imagen de M82 y su barra de herramientas",
            "Detail of CabraSpace Web: the viewer with an image of M82 and its toolbar")

# The major card (TOOLS[0]) carries a capture of the tool at about its real size, 1460 x 828 like the CabraSpace Web one.
# CabraPlanes (Nº I since 03-12-2026): the disc drawing during the Demo, from the real page.
MAJOR_CAPTURE = ("atlas/img/cabraplanes-detalle.jpg", 1460, 828,
                 T("Detalle de CabraPlanes: el disco de la Luna a escala con las trayectorias previstas de los aviones y su hora",
                   "Detail of CabraPlanes: the Moon's disc to scale with the predicted aircraft tracks and their times"))


def major_capture(lang):
    src, w, h, alt = MAJOR_CAPTURE
    return f'<span class="herr-captura"><img src="{src}" alt="{alt(lang)}" width="{w}" height="{h}"></span>'


def build_home(lang, obs):
    open_ = T("Abrir", "Open")(lang)
    h, g, n, short, lng, tag, more = TOOLS[0]
    mayor = (f'<a class="herr herr--mayor" href="{fname(h, lang)}">'
             f'{major_capture(lang)}'
             f'<span class="herr-cuerpo"><span class="herr-top"><span class="herr-n">Nº I</span><span class="etq">{tr(tag, lang)}</span></span>'
             f'<h3 class="herr-t">{TOOL_NAME_HTML[n]}</h3><span class="herr-d">{tr(lng, lang)}</span>'
             f'<span class="grab grab-{g} herr-lam" aria-hidden="true"></span>'
             f'<span class="btn">{T("Abrir ", "Open ")(lang)}{n}{ARROW}</span></span></a>')
    small = "\n          ".join(
        f'<a class="herr" href="{fname(h, lang)}"><span class="herr-n">Nº {roman(k + 2)}</span>'
        f'<h3 class="herr-t">{tool_name(n, lang)}</h3><span class="herr-d">{tr(s, lang)}</span>'
        f'<span class="grab grab-{g} herr-lam" aria-hidden="true"></span><span class="herr-ir">{open_}{ARROW}</span></a>'
        for k, (h, g, n, s, _, _, _) in enumerate(TOOLS[1:]))
    lams = "\n        ".join(lam_card(o, lang, kind_attr=False) for o in home_picks(obs))
    eclipse = next((o for o in obs if o["kind"] == "eclipse"), None)
    aviso = (f'<a class="aviso" href="{fname(obs_page(eclipse), lang)}">{RET}<span class="aviso-k">{T("Nuevo", "New")(lang)}</span>'
             f'<span class="aviso-t">{T("Eclipse solar del 12 · VIII: el paso de la Luna, en vídeo.", "Solar eclipse of 12 August: the Moon crossing the Sun, on video.")(lang)}</span>'
             f'<span class="aviso-b">{T("Ver el vídeo", "Watch the video")(lang)}{PLAY}</span></a>') if eclipse else ""
    pause, play = T("Pausar la animación", "Pause the animation")(lang), T("Reanudar la animación", "Resume the animation")(lang)
    epoca, hoy = T("Época de la figura", "Epoch of the figure")(lang), T("hoy", "today")(lang)      # G3: nombre y valor inicial del deslizador de la regla de tiempo
    # R3·2 (jury round 2: «the epoch slider is hard to discover»): a visible line under the ruler, also its aria description;
    # capricornus2.js fades it out after the first touch (the space stays, so nothing moves)
    pista = T("‹ Arrastra la regla para viajar en el tiempo ›", "‹ Drag the ruler to travel in time ›")(lang)
    # V2 (round-2 visual review): one place on the home page for everything still in the workshop, CabraPlanes included.
    # Published PixInsight scripts (FieldDepth3D 13-12-2026, StellarChemistry 17-12-2026) have their own section, Tabula IV
    # (cabrascripts.html, the catalogue), with its own band on the home page, just before the workshop.
    items = [f"<b>{w}</b> ({tr(sub, lang)})" for w, _, sub, _ in WORKSHOP]
    workshop = ", ".join(items[:-1]) + T(" y ", " and ")(lang) + items[-1]
    body = f"""
<section class="heroe" aria-labelledby="t-heroe">
  <div class="heroe-carta">
    <div class="carta">
      <i class="carta-oro" aria-hidden="true"></i><i class="carta-ecl" aria-hidden="true"></i><i class="carta-est" aria-hidden="true"></i>
<!-- CAP-SVG-BEGIN -->
{carta_capricornio.figure_for_page(lang)}
<!-- CAP-SVG-END -->
    </div>
    <i class="heroe-velo" aria-hidden="true"></i>
  </div>
  <div class="heroe-in">
    <div class="heroe-tx">
      <h1 class="tit-1" id="t-heroe">{T('Fotografía y <em class="gi">medidas</em> del cielo', 'Photographing and <em class="gi">measuring</em> the sky')(lang)}</h1>
      <p>{T("Cielo profundo, el eclipse y curvas de luz de exoplanetas desde el observatorio AstroCamp. Y las herramientas con que lo hago, abiertas a todos.", "Deep sky, the eclipse and exoplanet light curves from the AstroCamp observatory. And the tools I use to do it, open to everyone.")(lang)}</p>
      {aviso}
    </div>
  </div>
  <figure class="heroe-pie">
    <figcaption><span class="caps">{T("Carta I", "Chart I")(lang)}</span><span class="fell">{T("Capricornus, la cabra del cielo", "Capricornus, the sky goat")(lang)}</span></figcaption>
    <div class="cap-time" id="cap-time" hidden><button type="button" class="ic cap-play" id="cap-play" aria-label="{pause}" data-pause="{pause}" data-play="{play}"><svg viewBox="0 0 24 24" aria-hidden="true"><path class="i-pause" d="M8 5v14M16 5v14" stroke="currentColor" stroke-width="2" stroke-linecap="round"></path><path class="i-play" d="M8 5v14l11-7z" fill="currentColor"></path></svg></button><div class="cap-track" id="cap-track" role="slider" tabindex="0" aria-label="{epoca}" aria-describedby="cap-pista" aria-valuemin="0" aria-valuemax="100" aria-valuenow="100" aria-valuetext="{hoy}"><span class="cap-bar"></span><span class="cap-tick" data-age="7000000"></span><span class="cap-tick" data-age="2800000"></span><span class="cap-tick" data-age="300000"></span><span class="cap-tick" data-age="0"></span><span class="cap-dot" id="cap-dot"></span></div><span class="cap-txt"><span class="cap-age" id="cap-age" aria-live="off"></span><span class="cap-era" id="cap-era"></span></span></div>
    <p class="cap-pista" id="cap-pista">{pista}</p>
  </figure>
</section>
{FILETE}
{cielo_pagina.franja(ATLAS, obs, lang)}
<section class="sec sec--1" aria-labelledby="t-herr">
  <div class="wrap">
    <div class="herr-zona">
      <div class="herr-lado">
        <header class="sec-cab sec-cab--izq">
          {cartela("Tabula I")}
          <h2 class="tit-2" id="t-herr">{T('Herramientas <em class="gi">web</em>', 'Web <em class="gi">tools</em>')(lang)}</h2>
          <p class="sub">{T("Se abren en el navegador, sin instalar nada.", "They open in your browser, nothing to install.")(lang)}</p>
        </header>
        <div class="armilar" data-armilar aria-hidden="true"></div>
      </div>
      <div class="herr-main">
        <div class="bento">
          {mayor}
          {small}
        </div>
      </div>
    </div>
  </div>
</section>

<section class="sec">
  <div class="wrap duo">
    <div class="col">
      <header class="sec-cab sec-cab--izq">
        {cartela("Tabula II")}
        <h2 class="tit-2">{T("Observaciones", "Observations")(lang)}</h2>
        <p class="sub">{T("Lo último del cuaderno.", "Latest in the notebook.")(lang)}</p>
      </header>
      <div class="laminas">
        {lams}
      </div>
      <a class="lnk" href="{fname("observaciones.html", lang)}">{T(f"Las {len(obs)} láminas del cuaderno", f"All {len(obs)} plates in the notebook")(lang)}{ARROW}</a>
    </div>
    <div class="col">
      <header class="sec-cab sec-cab--izq">
        {cartela("Tabula III")}
        <h2 class="tit-2">{T("Bitácora", "Logbook")(lang)}</h2>
        <p class="sub">{T("Equipo, software y cursos, cada día.", "Equipment, software and courses, every day.")(lang)}</p>
      </header>
      <ol class="bit bit--compacta" id="home-log" data-lang="{lang}">{log_items(log_home_rows(lang), lang, home=True)}</ol>
      <a class="lnk" href="{fname("bitacora.html", lang)}">{T("Toda la bitácora", "The whole logbook")(lang)}{ARROW}</a>
    </div>
  </div>
</section>

<section class="sec sec--pegada" aria-labelledby="t-scr">
  <div class="wrap">
    <div class="taller">
      <span class="grab grab-profundidad" aria-hidden="true"></span>
      <div>
        <h2 id="t-scr">{T('<em class="gi">Scripts PixInsight</em>', '<em class="gi">PixInsight scripts</em>')(lang)}</h2>
        <p>{T("<b>FieldDepth3D</b>, para volar en 3D por el campo de tu foto con cada objeto a su distancia real; <b>StellarChemistry</b>, para leer la química, la edad y la órbita de sus estrellas, y <b>StellarPopulations</b>, para ver su diagrama HR y sus poblaciones. Gratis, para instalar en PixInsight.",
              "<b>FieldDepth3D</b>, to fly in 3D through the field of your photo with every object at its real distance; <b>StellarChemistry</b>, to read the chemistry, age and orbit of its stars; and <b>StellarPopulations</b>, to see their HR diagram and their populations. Free, to install in PixInsight.")(lang)}</p>
      </div>
      <a class="lnk" href="{fname(SCRIPTS_INDEX, lang)}">{T("Ver los scripts", "See the scripts")(lang)}{ARROW}</a>
    </div>
  </div>
</section>

<section class="sec sec--pegada" aria-labelledby="t-prog">
  <div class="wrap">
    <div class="taller">
      <span class="grab grab-astrolabio" aria-hidden="true"></span>
      <div>
        <h2 id="t-prog">{T('<em class="gi">En el taller</em>', '<em class="gi">In the workshop</em>')(lang)}</h2>
        <p>{workshop}.</p>
      </div>
      <a class="lnk" href="{fname("herramientas.html", lang)}#{T("proximamente", "coming-soon")(lang)}">{T("Próximamente", "Coming soon")(lang)}{ARROW}</a>
    </div>
  </div>
</section>

{friso("horizonte", T("Grabado: el observatorio en su colina, un viaducto y, a lo lejos, las chimeneas de una ciudad fabril bajo un cielo rayado", "Engraving: the observatory on its hill, a viaduct and, in the distance, the chimneys of a factory town under a hatched sky")(lang), "Fig. I", T("El horizonte. El observatorio en su colina y, a lo lejos, las chimeneas.", "The horizon. The observatory on its hill and, in the distance, the chimneys.")(lang))}
"""
    js = f"""  <script src="atlas/armilar.js?v={A2_ASSET_V}" defer></script>
  <script src="atlas/capricornus2.js?v={A2_ASSET_V}"></script>
  <script>
  (function () {{
    var box = document.getElementById('home-log'); if (!box) return;
    var en = box.getAttribute('data-lang') === 'en';
    var M = en ? ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'] : ['I','II','III','IV','V','VI','VII','VIII','IX','X','XI','XII'];
    var TAG = en ? {{ sw: 'Software', hw: 'Equipment' }} : {{ sw: 'Software', hw: 'Equipo' }};
    var ARR = {json.dumps(ARR_SVG)};   // jury r4 fix 5: the same arrow as the first paint (log_items, home=True)
    function d(s) {{ var p = (s || '').split('-'); return p.length < 3 ? '' : (en ? (+p[2]) + ' ' + M[+p[1] - 1] : (+p[2]) + ' · ' + M[+p[1] - 1]); }}
    function esc(s) {{ return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;'); }}
    function link(u) {{ u = String(u || '').trim(); return /^https?:\\/\\/[^\\s"<>]+$/i.test(u) ? u : ''; }}   // only http(s) reaches an href
    /* The first paint is already in the HTML (build_atlas.py, log_items); this repaints it with the data of the day.
       If the fetch fails or the file brings nothing, what is painted stays.
       '<' + 'a' is split on purpose: a static crawler takes a string holding a whole link tag for a real link (404). */
    fetch('latest.json').then(function (r) {{ return r.json(); }}).then(function (j) {{
      var all = (j.software || []).map(function (x) {{ x.k = 'sw'; return x; }}).concat((j.hardware || []).map(function (x) {{ x.k = 'hw'; return x; }}));
      if (!all.length) return;
      all.sort(function (a, b) {{ return (b.date || '').localeCompare(a.date || ''); }});
      box.innerHTML = all.slice(0, 4).map(function (x) {{
        var u = link(x.url);
        return '<li>' + (u ? '<' + 'a class="bit-f" href="' + esc(u) + '" target="_blank" rel="noopener noreferrer">' : '<span class="bit-f">') + '<span class="bit-d">' + d(x.date) + '</span>'
          + '<span class="bit-t">' + esc(en ? x.title_en : x.title_es) + '</span><span class="bit-g">' + TAG[x.k] + '</span><span class="bit-a">' + ARR + '</span>' + (u ? '</a>' : '</span>') + '</li>';
      }}).join('');
    }}).catch(function () {{}});
  }})();
  </script>"""
    title = T("CabraSpace · Fotografía y medidas del cielo", "CabraSpace · Photographing and measuring the sky")(lang)
    desc = T("Astrofotografía de cielo profundo, tránsitos de exoplanetas y el eclipse de 2026 desde AstroCamp, y herramientas web gratuitas para procesar y planificar.",
             "Deep-sky astrophotography, exoplanet transits and the 2026 eclipse from AstroCamp, plus free web tools to process and plan.")(lang)
    franja_head, franja_js = cielo_pagina.franja_recursos(ATLAS, obs)
    return page(lang, "index.html", title, desc, body, extra_head=franja_head, extra_js=js + franja_js, interior="a2", main_extra=" data-meridiano")


SERIE_TEXT = {  # paragraph of the featured series on Observations, by slug (from the page before F3)
    "eclipse-2026": T("El eclipse del 12 de agosto de 2026 en vídeo, con la Vaonis Vespera Pro.",
                      "The eclipse of 12 August 2026 on video, with the Vaonis Vespera Pro."),
}


def serie_card(o, lang):
    img = o.get("poster") or obs_thumb(o)
    video = any(m.get("type") == "video" for m in o.get("media", []))
    badge = f'<span class="lam-video">{PLAY.replace("18", "16")}{T("En vídeo", "On video")(lang)}</span>' if video else ""
    text = SERIE_TEXT.get(o["slug"])
    text = tr(text, lang) if text else esc((o.get("description") or {}).get(lang, ""))
    title = (o.get("title_html") or {}).get(lang) or esc(obs_title(o, lang))
    # The series card opens Observaciones and is the LCP on phones since the compact hero (C10): load it first.
    pic = mobile_picture(f'<img src="{img}" alt="{esc(thumb_alt(o, lang))}"{wh(img_size(img))} fetchpriority="high">', img)
    return (f'<a class="serie" href="{fname(obs_page(o), lang)}" id="serie" data-kind="{o["kind"]}" data-vt="{o["slug"]}">'
            f'<span class="lam-marco">{lam_img(pic, badge, o)}</span>'
            f'<span class="serie-tx"><span class="etq">{T("Serie", "Series")(lang)}</span>{lam_meta(o, lang, year=True)}'
            f'<span class="tit-2">{title}</span><p>{text}</p>'
            f'<span class="lnk">{T("Ver la serie", "Watch the series")(lang)}{ARROW}</span></span></a>')


def techo_fig(lang):
    """Fig. I of Observations: the roll-off roof observatory in section (D3, version 2), with its call-out letters.
    The letters' positions come from the generator (tools/atlas2/d3/llamadas.json), so redrawing moves them too."""
    with open(os.path.join(ROOT, "tools", "atlas2", "d3", "llamadas.json"), encoding="utf-8") as fh:
        labels = json.load(fh)["techo-corredizo"]["labels"]
    ll = "\n          ".join(f'<span class="ll" style="left:{x:g}%;top:{y:g}%" aria-hidden="true">{k}</span>'
                             for k, (x, y) in sorted(labels.items()))
    aria = T("Observatorio de techo corredizo en corte: el techo desplazado sobre sus raíles, telescopio sobre montura ecuatorial y pilar con su propio cimiento; al fondo, un segundo pilar y la puerta",
             "Roll-off roof observatory in section: the roof moved off along its rails, a telescope on an equatorial mount and a pier with its own footing; beyond, a second pier and the door")(lang)
    cap = T("<b>Fig. I.</b> Observatorio de techo corredizo, en corte. <i>a</i>, techo corredizo; <i>b</i>, raíles y vigas carril; <i>c</i>, telescopio; <i>d</i>, montura ecuatorial; <i>e</i>, pilar, separado del suelo; <i>f</i>, cimiento.",
            "<b>Fig. I.</b> Roll-off roof observatory, in section. <i>a</i>, roll-off roof; <i>b</i>, rails and rail beams; <i>c</i>, telescope; <i>d</i>, equatorial mount; <i>e</i>, pier, isolated from the floor; <i>f</i>, footing.")(lang)
    return (f'<figure class="fig">\n        <div class="fig-in">\n          <span class="grab grab-techo" role="img" aria-label="{esc(aria)}"></span>\n'
            f'          {ll}\n        </div>\n        <figcaption class="fig-pie">{cap}</figcaption>\n      </figure>')


def build_observaciones(lang, obs):
    kinds = [k for k in ("deep-sky", "eclipse", "transit") if any(o["kind"] == k for o in obs)]
    chips = [f'<button class="chip is-on" type="button" aria-pressed="true" data-f="all">{T("Todo", "All")(lang)}</button>']
    groups = {"foto": T("Fotografía", "Photography"), "med": T("Medidas", "Measurements")}
    for fam, label in groups.items():
        ks = [k for k in kinds if FAMILY[k] == fam]
        if not ks:
            continue
        chips.append(f'<span class="chips-g"><span class="sr">{label(lang)}</span></span>')     # R1: only a rule between the groups; the name is the heading below (and, for a reader, here)
        for k in ks:
            chips.append(f'<button class="chip" type="button" aria-pressed="false" data-f="{k}" data-anchor="{ANCHOR[k]}">{tr(KIND[k], lang)}</button>')
    chips_html = "\n        ".join(chips)
    # Photography: the newest eclipse as the featured series, then the photographs (two per row, large)
    eclipses = [o for o in obs if o["kind"] == "eclipse"]
    photos = [o for o in obs if FAMILY[o["kind"]] == "foto" and (not eclipses or o is not eclipses[0])]
    foto = ""
    if eclipses or photos:
        foto = (f'<div class="grupo" data-grupo="foto">\n    <h2 class="grupo-t">{groups["foto"](lang)}</h2>\n    '
                + (serie_card(eclipses[0], lang) + "\n    " if eclipses else "")
                + ('<div class="laminas">\n      ' + "\n      ".join(lam_card(o, lang, "lam lam--m") for o in photos) + '\n    </div>\n' if photos else "")
                + '   </div>')
    meds = [o for o in obs if FAMILY[o["kind"]] == "med"]
    med = (f'<div class="grupo" data-grupo="med">\n    <h2 class="grupo-t">{groups["med"](lang)}</h2>\n    <div class="laminas laminas--4">\n      '
           + "\n      ".join(lam_card(o, lang) for o in meds) + '\n    </div>\n   </div>') if meds else ""
    body = f"""
<div class="wrap">
  <div class="pag-cab pag-cab--obs">
    <div class="pag-tx">
      {cartela("Tabula II", T("Fotografía y medidas", "Photography and measurements")(lang))}
      <h1 class="tit-1">{T('El <em class="gi">cuaderno</em> de observación', 'The observing <em class="gi">notebook</em>')(lang)}</h1>
      <p class="entradilla">{T("Lo que hago desde el observatorio AstroCamp: imágenes de cielo profundo, curvas de luz de tránsitos de exoplanetas y el eclipse de 2026.", "What I do from the AstroCamp observatory: deep-sky images, exoplanet transit light curves and the 2026 eclipse.")(lang)}</p>
      <div class="chips" role="group" aria-label="{T("Filtrar las observaciones", "Filter the observations")(lang)}">
        {chips_html}
      </div>
    </div>
    <div class="pag-grab"><span class="grab grab-refractor" aria-hidden="true"></span></div>
  </div>
</div>
{FILETE}

<section class="sec sec--obs">
  <div class="wrap">
   {foto}
   {med}
  </div>
</section>

{FILETE}
<section class="sec" aria-labelledby="t-desde">
  <div class="wrap">
    <div class="duo desde">
      {techo_fig(lang)}
      <div class="col">
        <header class="sec-cab sec-cab--izq">
          <h2 class="tit-2" id="t-desde">{T('Desde <em class="gi">dónde</em> se observa', 'Where I <em class="gi">observe</em> from')(lang)}</h2>
        </header>
        <div class="prosa">
          <p>{T("Las fotografías de cielo profundo y las curvas de luz de los tránsitos salen del observatorio AstroCamp. El eclipse del 12 de agosto se fotografió desde el mirador del Cabrero, en Teruel.", "The deep-sky photographs and the transit light curves come from the AstroCamp observatory. The eclipse of 12 August was photographed from the Cabrero viewpoint, in Teruel.")(lang)}</p>
        </div>
        <dl class="ficha">
          <div><dt>{T("Lugar", "Site")(lang)}</dt><dd>AstroCamp · 1600 m</dd></div>
          <div><dt>{T("Telescopio", "Telescope")(lang)}</dt><dd>Celestron C9.25</dd></div>
        </dl>
      </div>
    </div>
  </div>
</section>
"""
    js = """  <script>
  /* filtros: ocultan las láminas (y la serie) de otro tipo; una rejilla o un grupo que se quedan sin nada se ocultan
     también, para no dejar hueco. El ancla (#exoplanetas, #cielo-profundo, #eclipses) se recuerda en la URL. */
  (function () {
    var chips = document.querySelectorAll('.chip[data-f]');
    function apply(f) {
      chips.forEach(function (c) { var on = c.getAttribute('data-f') === f; c.classList.toggle('is-on', on); c.setAttribute('aria-pressed', on); });
      document.querySelectorAll('.grupo [data-kind]').forEach(function (l) { l.hidden = !(f === 'all' || l.getAttribute('data-kind') === f); });
      document.querySelectorAll('.grupo .laminas, .grupo').forEach(function (box) { box.hidden = !box.querySelector('[data-kind]:not([hidden])'); });
    }
    chips.forEach(function (c) { c.addEventListener('click', function () {
      var f = c.getAttribute('data-f'); apply(f);
      history.replaceState(null, '', f === 'all' ? location.pathname : '#' + c.getAttribute('data-anchor'));
    }); });
    function fromHash() { var c = document.querySelector('.chip[data-anchor="' + location.hash.slice(1) + '"]'); apply(c ? c.getAttribute('data-f') : 'all'); }
    window.addEventListener('hashchange', fromHash); fromHash();
  })();
  </script>"""
    # No og_image: like the other section covers (home, tools, logbook, software) it takes its social card of
    # img/og/ from seo_inject.py (R6); only the plates keep the photograph as their own.
    return page(lang, "observaciones.html", T("Observaciones · CabraSpace", "Observations · CabraSpace")(lang),
                T("Imágenes de cielo profundo, tránsitos de exoplanetas y el eclipse de 2026 desde el observatorio AstroCamp.",
                  "Deep-sky images, exoplanet transits and the 2026 eclipse from the AstroCamp observatory.")(lang),
                body, extra_js=js, interior="a2", main_extra=MERIDIANO_AMBIENTE)


def build_herramientas(lang):
    open_ = T("Abrir", "Open")(lang)
    h, g, n, short, lng, tag, more = TOOLS[0]
    rest = "\n      ".join(
        f'<a class="herr" href="{fname(th, lang)}">'
        f'<span class="herr-top"><span class="herr-n">Nº {roman(k + 2)}</span><span class="etq">{tr(tg, lang)}</span></span>'
        f'<h2 class="herr-t">{tool_name(nm, lang)}</h2><span class="herr-d">{tr(lg, lang)}</span>'
        f'<span class="herr-usos">{tr(mo, lang)}</span>'
        f'<span class="grab grab-{gr} herr-lam" aria-hidden="true"></span><span class="herr-ir">{open_}{ARROW}</span></a>'
        for k, (th, gr, nm, _, lg, tg, mo) in enumerate(TOOLS[1:]))
    # R2·3: «Próximamente» reúne los programas (antes la página Programas); al final, una sola línea que remite a la sección
    # Scripts PixInsight (Tabula IV, 13-12-2026): lo publicado para instalar vive allí, no aquí
    pronto = "\n      ".join(
        f'<li class="herr herr--pronto"><span class="herr-n">{tr(lab, lang)}</span><h3 class="herr-t">{nm}</h3>'
        f'<p class="herr-d">{tr(ds, lang)}</p></li>' for nm, ds, lab in
        [(n_, d_, l_) for n_, d_, _, l_ in WORKSHOP])   # CabraPlanes left the workshop on 03-12-2026: it is Nº I
    body = f"""
<div class="wrap">
  <div class="pag-cab pag-cab--par">
    <div class="pag-tx">
      <a class="miga" href="{fname("index.html", lang)}">{BACK}{T("Inicio", "Home")(lang)}</a>
      {cartela("Tabula I", T("Sin instalar nada", "Nothing to install")(lang))}
      <h1 class="tit-1">{T('Herramientas <em class="gi">web</em>', 'Web <em class="gi">tools</em>')(lang)}</h1>
    </div>
    <p class="entradilla">{T("Se abren en el navegador. No hace falta instalar nada ni crear cuenta.", "They open in your browser. Nothing to install, no account needed.")(lang)}</p>
  </div>
</div>

{friso("taller", T("Grabado: un banco de trabajo con un refractor, una cámara de fuelle, una balanza, engranajes, un teodolito y herramientas colgadas", "Engraving: a workbench with a refractor, a bellows camera, a balance, gears, a theodolite and hanging tools")(lang), "Fig. I", T("El banco de trabajo. Lo que se usa cada noche y lo que está a medio hacer.", "The workbench. What is used every night and what is still half-made.")(lang))}
{FILETE}

<section class="sec" aria-label="{T("Las herramientas", "The tools")(lang)}">
  <div class="wrap">

    <a class="herr herr--mayor herr--ancha" href="{fname(h, lang)}">
      {major_capture(lang)}
      <span class="herr-cuerpo">
        <span class="herr-top"><span class="herr-n">{T("Nº I · la principal", "Nº I · Flagship")(lang)}</span><span class="etq">{tr(tag, lang)}</span></span>
        <h2 class="herr-t">{TOOL_NAME_HTML[n]}</h2>
        <span class="herr-d">{tr(lng, lang)}</span>
        <span class="herr-usos">{tr(more, lang)}</span>
        <span class="btn">{T("Abrir ", "Open ")(lang)}{n}{ARROW}</span>
      </span>
    </a>

    <div class="herr-lista">
      {rest}
    </div>

    <p class="cierre"><span class="fell">{T("Guías y vídeos sobre contaminación lumínica", "Guides and videos on light pollution")(lang)}</span><a class="lnk" href="{fname("contaminacion.html", lang)}">{T("Guías", "Guides")(lang)}{ARROW}</a></p>
  </div>
</section>

<section class="sec sec--pronto" id="{T("proximamente", "coming-soon")(lang)}" aria-labelledby="t-proximamente">
  <div class="wrap">
    <header class="sec-cab sec-cab--izq">
      <h2 class="tit-2" id="t-proximamente">{T('<em class="gi">Próximamente</em>', '<em class="gi">Coming soon</em>')(lang)}</h2>
    </header>
    <ul class="rejilla rejilla-4 prog">
      {pronto}
    </ul>
    <p class="cierre"><span class="fell">{T("¿Buscas scripts para instalar en PixInsight?", "Looking for scripts to install in PixInsight?")(lang)}</span><a class="lnk" href="{fname(SCRIPTS_INDEX, lang)}">{T("Scripts PixInsight", "PixInsight scripts")(lang)}{ARROW}</a></p>
  </div>
</section>
"""
    return page(lang, "herramientas.html", T("Herramientas web · CabraSpace", "Web tools · CabraSpace")(lang),
                T("Herramientas gratuitas en el navegador para astrofotografía: CabraPlanes, CabraSpace Web, Astro Forecast, AutoGHS, mapa de contaminación lumínica y PixelMath-teca.",
                  "Free in-browser astrophotography tools: CabraPlanes, CabraSpace Web, Astro Forecast, AutoGHS, light pollution map and PixelMath-teca.")(lang),
                body, interior="a2", main_extra=MERIDIANO_AMBIENTE)


WORKSHOP = [  # name, description, short subject (home line), subject (card label)
    ("CabraSolar", T("Apilado, deconvolución y realce del Sol en H-alfa.", "Stacking, deconvolution and sharpening of the Sun in H-alpha."),
     T("Sol en H-alfa", "the Sun in H-alpha"), T("El Sol en H-alfa", "The Sun in H-alpha")),
    ("CabraEclipse", T("Procesado de eclipses totales al estilo Druckmüller.", "Total-eclipse processing, Druckmüller style."),
     T("eclipses totales", "total eclipses"), T("Eclipses totales", "Total eclipses")),
    ("CabraTransit", T("Fotometría de tránsitos de exoplanetas, del FITS a la curva de luz.", "Exoplanet transit photometry, from FITS to light curve."),
     T("fotometría de tránsitos", "transit photometry"), T("Exoplanetas", "Exoplanets")),
]


# ---------------------------------------------------------------- PixInsight scripts, Tabula IV (13-12-2026; catalogue 17-12-2026)
# cabrascripts(-en).html is the CATALOGUE since 17-12-2026 (pending S1 of the web state): the list of the published scripts at the
# top, then, once, how to add the CabraSpace repository to PixInsight (anchor #instalar in both languages: links outside the site
# point there; the EN page also keeps #install, the anchor of its old FieldDepth3D page). Each script has its own page with
# everything about it (build_script_page): fielddepth3d(-en).html (the content cabrascripts had from 13-12 to 17-12) and
# stellarchemistry(-en).html and stellarpopulations(-en).html (20-12-2026). Facts only from each script's own help (.pidoc, figure captions) and the briefs: nothing invented here.
# A new script: its spec in SCRIPTS (and its media in atlas/img/<prefix>/), its page name in the «scr» prefix of tools/sync_nav.py.
SCRIPTS_INDEX = "cabrascripts.html"
SCRIPTS_REPO = "https://raw.githubusercontent.com/Ninocabra/CabraSpace/main/"
SCRIPTS_GITHUB = "https://github.com/Ninocabra/CabraSpace"

FD3D_PAGE = "fielddepth3d.html"
FD3D_DIR = "atlas/img/fd3d/"
# What it holds (13-12-2026, second pass): fd3d-vuelo-<lang>.webm/.mp4/.jpg = the M 82 flight cut from the YouTube teaser of each
# language (docs/publicaciones/media/FieldDepth3D_teaser_<ES|EN>.mp4, 20.0-28.2 s, 960x540, muted, 0.35 s fade at both ends so the
# loop does not jump); fd3d-miniatura-<lang>.jpg = the real YouTube thumbnail chosen by Nino (docs/videos/youtube/miniatura_fd_C_<lang>.jpg,
# 960 px); fd3d_<figure>_<lang>.webp = the help figure (opened by the lupa) and _rec.webp = its crop to the zone the caption explains.
FD3D_VIDEO = {"es": "gPXh-GqJ0Bs", "en": "u212wN5NVGk"}        # each language shows its own video; the other one is a link
FD3D_MANUAL = "q7zc7zsKJj8"     # «FieldDepth3D manual EN» on the channel (14-12-2026): the script's manual on video, English only
FD3D_FIGS = [  # file stem (…_es.webp / …_en.webp), alt, caption (from the help's captions)
    ("fd3d_maquina_tiempo",
     T("Captura de FieldDepth3D, vista 3D con la máquina del tiempo: la foto de M 82 a la izquierda como boca de un túnel y, detrás, estrellas, galaxias y cuásares a su distancia",
       "FieldDepth3D screenshot, 3D view with the time machine: the M 82 photo on the left as the mouth of a tunnel and, behind it, stars, galaxies and quasars at their distance"),
     T("La máquina del tiempo sobre M 82, un millón de años atrás: la foto como boca de un túnel y, detrás, cada objeto a su distancia; arriba a la izquierda, el reloj del instante.",
       "The time machine on M 82, one million years back: the photo as the mouth of a tunnel and, behind it, every object at its distance; top left, the clock of the instant.")),
    ("fd3d_cielo_desde_estrella",
     T("Captura de FieldDepth3D: el cielo visto desde una estrella de la foto de M 82, con el Sol marcado entre las constelaciones",
       "FieldDepth3D screenshot: the sky seen from a star of the M 82 photo, with the Sun marked among the constellations"),
     T("El cielo visto desde una estrella de la foto de M 82, a 3 220 años luz: desde allí, el Sol es una estrella de magnitud 14,8 en Indus.",
       "The sky seen from a star of the M 82 photo, 3,220 light years away: from there, the Sun is a magnitude 14.8 star in Indus.")),
    ("fd3d_galaxia",
     T("Captura de FieldDepth3D: la vista Galaxia desde arriba, con las órbitas de las estrellas del campo alrededor del centro galáctico",
       "FieldDepth3D screenshot: the Galaxy view from above, with the orbits of the field stars around the galactic centre"),
     T("La vista Galaxia, desde arriba: las órbitas de las estrellas del campo de M 82 que tienen velocidad radial, alrededor del centro galáctico.",
       "The Galaxy view, from above: the orbits of the stars of the M 82 field that have a radial velocity, around the galactic centre.")),
]

SC_PAGE = "stellarchemistry.html"
SC_DIR = "atlas/img/sc/"
# What it holds (17-12-2026, Nino: the story of the field, not the orbits): sc-vuelo-<lang>.webm/.mp4/.jpg = «each star lights up when
# it is born» (photo + the three diagrams + timeline) cut from the 30 s teaser of each language (CabraScripts, release-sc-100:
# CabraComposition/video/out/StellarChemistry_teaser30_<ES|EN>.mp4, 12.75-20.0 s, 960x540, muted, crf 19 / vp9 crf 30, 0.35 s fade at
# both ends; poster at 19.4 s); sc-miniatura-<lang>.jpg = the teaser's YouTube
# thumbnail (video/out/miniaturas/miniatura_teaser30_<ES|EN>.jpg, 960 px); sc_foto / sc_ficha = the help's window captures at full
# size (capturas/doc_ventana|doc_ficha_<lang>.png, 2000 px) and _rec.webp = the zone the caption explains; sc_galaxia_tiempo = a
# frame of the «Galaxy through time» video of M 67 (capturas/m67_T24_galaxia_tiempo_9p3Ga_<lang>.png).
# YouTube (17-12-2026): the StellarChemistry videos are NOT uploaded yet. With an empty id the page shows no video block and no link
# (no dead links): fill the ids and run the three commands again.
SC_TEASER = {"es": "", "en": ""}
SC_MANUAL = ""
SC_FIGS = [
    ("sc_foto",
     T("Captura de StellarChemistry: la foto de Collinder 34 con cada estrella que tiene [Fe/H] o edad marcada y coloreada por su metalicidad, y la leyenda de poblaciones",
       "StellarChemistry screenshot: the photo of Collinder 34 with every star that has an [Fe/H] or an age marked and coloured by its metallicity, and the population legend"),
     T("Collinder 34 analizado: cada estrella con [Fe/H] o edad, coloreada por su hierro ([Fe/H]); su símbolo dice la población: disco fino, disco grueso, halo o halo acretado.",
       "Collinder 34 analysed: every star with an [Fe/H] or an age, coloured by its iron ([Fe/H]); its symbol tells the population: thin disc, thick disc, halo or accreted halo.")),
    ("sc_ficha",
     T("Captura de StellarChemistry: los diagramas de química, edad y metalicidad y familias cinemáticas, y la ficha de una estrella con su detalle técnico abierto",
       "StellarChemistry screenshot: the chemistry, age–metallicity and kinematic family diagrams, and the card of a star with its technical detail open"),
     T("Los tres diagramas (química, edad–metalicidad y familias cinemáticas) y la ficha de la estrella elegida: en llano y, en «Detalle técnico», cada cifra con su incertidumbre y su catálogo.",
       "The three diagrams (chemistry, age–metallicity and kinematic families) and the card of the chosen star: in plain words and, under «Technical detail», every value with its uncertainty and its catalogue.")),
    ("sc_galaxia_tiempo",
     T("Fotograma del vídeo «La Galaxia en el tiempo»: las órbitas de las estrellas del campo de M 67 alrededor del centro galáctico, con un reloj que marca hace 9,3 mil millones de años",
       "Frame of the video «The Galaxy through time»: the orbits of the stars of the M 67 field around the galactic centre, with a clock showing 9.3 billion years ago"),
     T("«La Galaxia en el tiempo», uno de los tres vídeos que graba el script: las estrellas del campo de M 67 nacen y recorren sus órbitas por la Vía Láctea. Aquí, hace 9,3 mil millones de años, la fusión con Sequoia.",
       "«The Galaxy through time», one of the three videos the script records: the stars of the M 67 field are born and travel along their orbits round the Milky Way. Here, 9.3 billion years ago, the Sequoia merger.")),
]

SP_PAGE = "stellarpopulations.html"
SP_DIR = "atlas/img/sp/"
# What it holds (20-12-2026): sp-vuelo-<lang>.webm/.mp4/.jpg = a stretch of the «Grand tour» flight through the 3D HR diagram of
# Caldwell 11 (the Bubble nebula, the author's photo), cut from the 30 s teaser of each language (CabraScripts, release-sp-100:
# CabraStars/video/out/StellarPopulations_teaser30_<ES|EN>.mp4, 15.1-22.6 s, 960x540, muted, two-pass 1 Mbit/s vp9 / h264 (the
# point cloud does not compress at constant quality under 1 MB), 0.35 s fade at both ends; poster at 17.8 s, the stop «the nearest»);
# both languages show the nearest star and arrive at the next stop (EN «the hottest», ES «the largest»: the tour picks its stops
# from the data, see CabraStars/video/INFORME_teaser30.md). sp-miniatura-<lang>.jpg = a web thumbnail made for the catalogue card
# and the social image (photo pane of the teaser at 5.6 s, C11 with its Gaia stars; there is no YouTube thumbnail yet: when there
# is one, it replaces this file). sp_inicio / sp_mapa / sp_ficha = window captures of CabraStars with the same photo as the header and the videos (Caldwell 11,
# the author's photo; 2000 px, 21-12-2026, instance 251, factory settings, VizieR refinement; HIP 115198 in the card figure; the help's own
# figures, doc/images, are still M 82) and _rec.webp = the zone the caption explains.
# YouTube (20-12-2026): the StellarPopulations videos are NOT uploaded yet. Empty ids: no video block and no link (no dead links).
SP_TEASER = {"es": "", "en": ""}
SP_MANUAL = ""
SP_FIGS = [  # same photo as the header and the videos (Caldwell 11); every figure is a capture of the window, every number is read off it
    ("sp_inicio",
     T("Captura de StellarPopulations con C 11 analizada: la foto de la nebulosa de la Burbuja a la izquierda y, a la derecha, el diagrama HR de las estrellas del campo con distancia, la ficha vacía y las poblaciones del campo",
       "StellarPopulations screenshot with C 11 analysed: the photo of the Bubble nebula on the left and, on the right, the HR diagram of the field stars with a distance, the empty star card and the populations of the field"),
     T("C 11 (Caldwell 11, la nebulosa de la Burbuja), una foto del autor, tal como queda la ventana tras «Analizar las estrellas»: la foto limpia a la izquierda y el diagrama HR de las 1 386 estrellas del campo con distancia.",
       "C 11 (Caldwell 11, the Bubble nebula), a photo by the author, as the window looks after «Analyse the stars»: the clean photo on the left and the HR diagram of the 1,386 stars of the field with a distance.")),
    ("sp_mapa",
     T("Captura de StellarPopulations: la foto de C 11 en gris con cada estrella con distancia dibujada como un disco, mayor cuanto más luminosa y del color de un cuerpo negro a su temperatura",
       "StellarPopulations screenshot: the C 11 photo in grey with each star with a distance drawn as a disc, larger the more luminous and with the colour of a black body at its temperature"),
     T("«Falso color (L–Teff)» sobre C 11: cada estrella con distancia es un disco; cuanto mayor, más luminosa, y su color es el de un cuerpo negro a su temperatura (naranjas las frías; blancas y azuladas las calientes).",
       "«False colour (L–Teff)» on C 11: each star with a distance is a disc; the larger, the more luminous, and its colour is that of a black body at its temperature (orange the cool ones; white and bluish the hot ones).")),
    ("sp_ficha",
     T("Captura de StellarPopulations: el diagrama HR con una estrella blanquiazul de tipo B marcada y su ficha, con temperatura, distancia, luminosidad, radio, población y su espectro BP/RP de Gaia junto a un cuerpo negro",
       "StellarPopulations screenshot: the HR diagram with a blue-white B-type star marked and its card, with temperature, distance, luminosity, radius, population and its Gaia BP/RP spectrum next to a black body"),
     T("HIP 115198, una estrella de tipo ~B (blanquiazul, 16 500 K) a unos 1 250 años luz en el campo de C 11: su ficha y su espectro BP/RP (Gaia XP) con el cuerpo negro que mejor lo ajusta.",
       "HIP 115198, a star of type ~B (blue-white, 16 500 K) about 1,250 light years away in the field of C 11: its card and its BP/RP spectrum (Gaia XP) with the black body that fits it best.")),
]

# One spec per published script, in the order of the catalogue (Nº I, Nº II…). Everything its page and its catalogue card say.
SCRIPTS = [
    {
        "name": "FieldDepth3D", "name_html": 'FieldDepth<em class="gi">3D</em>', "page": FD3D_PAGE, "dir": FD3D_DIR, "prefix": "fd3d",
        "version": "1.0.9",     # CabraSpace updates.xri, 15-12-2026: 1.0.9 for build 1723+, 1.0.7 kept for builds up to 1722
        "grab": "profundidad", "subject": T("Distancias en 3D", "Distances in 3D"),
        "card": T("Vuela en 3D por el campo de tu foto, con cada estrella, cúmulo, nebulosa y galaxia a su distancia real.",
                  "Fly in 3D through the field of your photo, with every star, cluster, nebula and galaxy at its real distance."),
        "lede": T("FieldDepth3D sitúa cada estrella, cúmulo, nebulosa y galaxia de tu imagen astrométricamente resuelta a su distancia real y te deja volar por el campo en 3D, dentro de PixInsight.",
                  "FieldDepth3D places every star, cluster, nebula and galaxy of your plate-solved image at its real distance and lets you fly through the field in 3D, inside PixInsight."),
        # H5 (13-12-2026): what the clip shows (frames looked at): the camera moves slowly in front of M 82 and the «from home» counter rises 6 -> 26.6 M ly
        "anim_alt": T("Animación: la cámara se mueve despacio ante M 82, con las estrellas de Gaia marcadas alrededor; en pantalla, la ficha de M 82 (galaxia, 12,2 millones de años luz) y la distancia desde casa, que sube de unos 6 a 26,6 millones de años luz",
                      "Animation: the camera moves slowly in front of M 82, with the Gaia stars marked around it; on screen, M 82's label (galaxy, 12.2 million light years) and the distance from home, which rises from about 6 to 26.6 million light years"),
        "anim_cap": T("Vuelo por el campo de M 82, hecho y grabado con FieldDepth3D dentro de PixInsight.", "A flight through the M 82 field, made and recorded with FieldDepth3D inside PixInsight."),
        "does": [
            T("Volar por el campo en 3D, desde la estrella más cercana hasta la galaxia del fondo.", "Fly through the field in 3D, from the nearest star to the galaxy in the background."),
            T("Una máquina del tiempo: las estrellas moviéndose en el tiempo, o sus órbitas por la Vía Láctea.", "A time machine: the stars moving through time, or their orbits around the Milky Way."),
            T("Ver el polvo interestelar que hay entre tú y el objeto, con el mapa 3D de Edenhofer et al. (2024).", "See the interstellar dust between you and the object, with the 3D map of Edenhofer et al. (2024)."),
            T("Saltar a cualquier estrella con distancia fiable y ver el cielo desde allí.", "Jump to any star with a reliable distance and see the sky from there."),
            T("Exportar vuelos y animaciones a vídeo.", "Export flights and animations to video."),
        ],
        "does_end": T("Solo se coloca lo que se ve de verdad en la foto: no se inventa nada.", "Only what really shows in the photo is placed: nothing is made up."),
        "needs": [
            T("PixInsight 1.9.6 build 1723 o posterior. Con builds hasta la 1722, el repositorio ofrece la versión 1.0.7.", "PixInsight 1.9.6 build 1723 or later. With builds up to 1722, the repository offers version 1.0.7."),
            T("Una imagen con solución astrométrica. Si no la tiene, FieldDepth3D llama a ImageSolver.", "An image with an astrometric solution. If it has none, FieldDepth3D calls ImageSolver."),
            T("Una base de datos Gaia en PixInsight: recomendada, no obligatoria.", "A Gaia database in PixInsight: recommended, not required."),
            T("Probado en Windows. En macOS y Linux aún no se ha probado.", "Tested on Windows. Not yet tested on macOS or Linux."),
        ],
        "data_h": T('Gaia y tus <em class="gi">datos</em>', 'Gaia and your <em class="gi">data</em>'),
        "data": [
            T("Usa la base Gaia DR4 de PixInsight si está instalada (build 1723 o posterior); si no, Gaia DR3 local y, si no hay base local, consulta por Internet. Siempre dice de qué versión sale cada dato.",
              "It uses PixInsight’s Gaia DR4 database if it is installed (build 1723 or later); if not, local Gaia DR3 and, with no local database, it queries over the Internet. It always says which version each value comes from."),
            T("Por la red solo se envían las coordenadas de la imagen, nunca la imagen: son consultas HTTPS a catálogos públicos.",
              "Only the image coordinates go over the network, never the image: they are HTTPS queries to public catalogues."),
        ],
        "help": T("ES y EN · botón «?» del script", "EN and ES · the script’s «?» button"),
        "video": FD3D_VIDEO, "manual": FD3D_MANUAL, "figs": FD3D_FIGS,
        "title": T("FieldDepth3D, script gratuito para PixInsight · CabraSpace", "FieldDepth3D, free PixInsight script · CabraSpace"),
        "desc": T("Script gratuito para PixInsight: sitúa cada estrella, cúmulo, nebulosa y galaxia de tu imagen a su distancia real y te deja volar por el campo en 3D.",
                  "Free PixInsight script: places every star, cluster, nebula and galaxy of your image at its real distance and lets you fly through the field in 3D."),
    },
    {
        # Facts: StellarChemistry.pidoc / StellarChemistry_es.pidoc of the release-sc-100 worktree (17-12-2026): Description,
        # Requirements, Network external programs and files, Catalogues and services.
        "name": "StellarChemistry", "name_html": 'Stellar<em class="gi">Chemistry</em>', "page": SC_PAGE, "dir": SC_DIR, "prefix": "sc",
        "version": "1.0.0", "grab": "espectro", "subject": T("Química de las estrellas", "Chemistry of the stars"),
        "card": T("La química de las estrellas de tu foto: metalicidad, edad, población y órbita por la Galaxia, con el catálogo de cada dato.",
                  "The chemistry of the stars in your photo: metallicity, age, population and orbit round the Galaxy, with the catalogue of every value."),
        "lede": T("StellarChemistry lee en los grandes catálogos de espectros la historia química de las estrellas de tu imagen astrométricamente resuelta: de qué está hecha cada una, cuándo nació, en qué parte de la Vía Láctea y si vino de otra galaxia. Dentro de PixInsight.",
                  "StellarChemistry reads, in the large spectroscopic surveys, the chemical history of the stars in your plate-solved image: what each one is made of, when it was born, in which part of the Milky Way and whether it came from another galaxy. Inside PixInsight."),
        # frames looked at (17-12-2026): the orbits of the Collinder 34 stars round the galactic centre, the clock near today and the
        # «The Galaxy, then: Sagittarius passages» plate; the teaser's own title «Their orbits round the Galaxy» on top
        "anim_alt": T("Animación: corre el tiempo del Big Bang a hoy y las estrellas de la foto de Collinder 34 se van marcando al nacer; a la derecha, los tres diagramas (química, edad-metalicidad y familias cinemáticas) se llenan a la vez, y abajo avanza la línea de tiempo de la Vía Láctea",
                      "Animation: time runs from the Big Bang to today and the stars in the Collinder 34 photo are marked as they are born; on the right the three diagrams (chemistry, age-metallicity and kinematic families) fill up at the same time, and the Milky Way timeline moves along below"),
        "anim_cap": T("Del Big Bang a hoy: cada estrella de la foto de Collinder 34 se enciende al nacer y los tres diagramas se llenan con ella. Del vídeo «La historia del campo» que graba StellarChemistry dentro de PixInsight.",
                      "From the Big Bang to today: each star in the Collinder 34 photo lights up when it is born and the three diagrams fill up with it. From the video «The story of the field» that StellarChemistry records inside PixInsight."),
        "does": [
            T("Para cada estrella con espectro en Gaia DR3, GALAH DR4, APOGEE DR17 o LAMOST: su metalicidad [Fe/H], su [α/Fe] y el resto de abundancias medidas, también el europio, el bario y el litio.",
              "For every star with a spectrum in Gaia DR3, GALAH DR4, APOGEE DR17 or LAMOST: its metallicity [Fe/H], its [α/Fe] and the other abundances that were measured, europium, barium and lithium included."),
            T("Su edad, siempre con su incertidumbre y el método del que sale.", "Its age, always with its uncertainty and the method it comes from."),
            T("Su población (disco fino, disco grueso, halo o acretada), su familia cinemática (Gaia-Enceladus, Sagitario, las corrientes de Helmi…) y su órbita por la Galaxia.",
              "Its population (thin disc, thick disc, halo or accreted), its kinematic family (Gaia-Enceladus, Sagittarius, the Helmi streams…) and its orbit round the Galaxy."),
            T("Las estrellas del campo con su misma «receta» química: las que quizá nacieron juntas.", "The stars of the field with the same chemical «recipe»: the ones that may have been born together."),
            T("Tres diagramas, la ficha de cada estrella y el mapa de la Vía Láctea con sus órbitas, que viaja hasta el Big Bang.",
              "Three diagrams, the card of every star and the map of the Milky Way with their orbits, which travels back to the Big Bang."),
            T("Tres vídeos de tu campo: la historia del campo, el gran recorrido por sus estrellas notables y la Galaxia en el tiempo.",
              "Three videos of your field: the story of the field, the grand tour of its remarkable stars and the Galaxy through time."),
        ],
        "does_end": T("Cada cifra dice de qué catálogo sale. La química es lo sólido; la edad y la población son estimaciones, y el script lo dice cada vez.",
                      "Every value says which catalogue it comes from. The chemistry is the solid part; age and population are estimates, and the script says so every time."),
        "needs": [
            T("PixInsight 1.9.6 build 1723 o posterior.", "PixInsight 1.9.6 build 1723 or later."),
            T("Una imagen con solución astrométrica. Si no la tiene, StellarChemistry llama a ImageSolver.", "An image with an astrometric solution. If it has none, StellarChemistry calls ImageSolver."),
            T("Conexión a Internet la primera vez que se analiza cada campo; después se reabre desde la caché, sin red.",
              "An internet connection the first time each field is analysed; after that it reopens from the cache, without network."),
            T("Una base de datos Gaia en PixInsight, DR4 o DR3: opcional. Con ella las estrellas Gaia del encuadre salen al momento, sin red.",
              "A Gaia database in PixInsight, DR4 or DR3: optional. With it the Gaia stars of the frame appear at once, without network."),
            T("Sirve cualquier imagen, en color o en blanco y negro: la química sale de los catálogos, no de los colores de tu foto.",
              "Any image will do, colour or black and white: the chemistry comes from the catalogues, not from the colours of your photo."),
            T("ffmpeg, opcional y elegido por ti, solo para los vídeos en MP4; por defecto salen en AVI, sin programas externos.",
              "ffmpeg, optional and chosen by you, only for the videos in MP4; by default they come out as AVI, with no external program."),
            T("Probado en Windows. En macOS y Linux aún no se ha probado.", "Tested on Windows. Not yet tested on macOS or Linux."),
        ],
        "data_h": T('Catálogos y tus <em class="gi">datos</em>', 'Catalogues and your <em class="gi">data</em>'),
        "data": [
            T("Consulta Gaia DR3, GALAH DR4, APOGEE DR17, LAMOST y los catálogos de edades (Xiang y Rix 2022, Anders et al. 2023, Boin et al. 2026, Kordopatis et al. 2023) en VizieR (CDS) y sus réplicas; Kordopatis et al. 2023, solo en el CDS; GALAH DR4, como último recurso, también en AAO Data Central. La base Gaia local se lee en tu ordenador: por ella no sale nada a la red.",
              "It queries Gaia DR3, GALAH DR4, APOGEE DR17, LAMOST and the age catalogues (Xiang & Rix 2022, Anders et al. 2023, Boin et al. 2026, Kordopatis et al. 2023) in VizieR (CDS) and its mirrors; Kordopatis et al. 2023, from the CDS only; GALAH DR4, as a last resort, also in AAO Data Central. The local Gaia database is read on your computer: nothing goes to the network for it."),
            T("Al pulsar el nombre de una estrella se abre su página en SIMBAD, su registro de Gaia, Wikipedia o Aladin Lite.",
              "Clicking the name of a star opens its page in SIMBAD, its Gaia record, Wikipedia or Aladin Lite."),
            T("Por la red solo van coordenadas (el contorno de tu foto o los identificadores de sus estrellas): nunca tu imagen, ni datos personales, ni estadísticas de uso. Todo por HTTPS.",
              "Only coordinates go over the network (the outline of your photo, or the identifiers of its stars): never your image, no personal data and no usage statistics. All over HTTPS."),
            T("Los agradecimientos que piden Gaia, SDSS, GALAH, AAO Data Central y LAMOST, y las licencias de los datos y del diálogo de ImageSolver que viajan con el script, están en su ayuda («Catálogos y servicios») y en THIRD_PARTY.txt.",
              "The acknowledgements Gaia, SDSS, GALAH, AAO Data Central and LAMOST ask for, and the licences of the data and of the ImageSolver dialog that travel with the script, are in its help («Catalogues and services») and in THIRD_PARTY.txt."),
        ],
        "help": T("ES y EN · botón «?» del script", "EN and ES · the script’s «?» button"),
        "ui": T("ES y EN", "EN and ES"),     # pidoc: the interface switches language with its «EN»/«ES» button
        "video": SC_TEASER, "manual": SC_MANUAL, "figs": SC_FIGS,
        "title": T("StellarChemistry, script gratuito para PixInsight · CabraSpace", "StellarChemistry, free PixInsight script · CabraSpace"),
        "desc": T("Script gratuito para PixInsight: la química de las estrellas de tu imagen (metalicidad, edad, población y órbita) desde Gaia, GALAH, APOGEE y LAMOST, con la fuente de cada dato.",
                  "Free PixInsight script: the chemistry of the stars in your image (metallicity, age, population and orbit) from Gaia, GALAH, APOGEE and LAMOST, with the source of every value."),
    },
    {
        # Facts: StellarPopulations.pidoc / StellarPopulations_es.pidoc of the release-sp-100 worktree (20-12-2026): brief, Description,
        # Requirements, How to open it, Network external programs and files, Which Gaia release, Limitations; and the package
        # description (tools/cpd/release.py, StellarPopulations). The clip and the figures are all Caldwell 11, the author's photo.
        "name": "StellarPopulations", "name_html": 'Stellar<em class="gi">Populations</em>', "page": SP_PAGE, "dir": SP_DIR, "prefix": "sp",
        "version": "1.0.0", "grab": "hr", "subject": T("Diagrama HR y poblaciones", "HR diagram and populations"),
        # Nino, 20-12-2026: the first thing read says what the HR diagram is FOR (same sentences as the Facebook and YouTube texts);
        # the card carries a short form of them
        "card": T("¿Qué estrellas de tu foto son jóvenes, gigantes o enanas blancas? Te lo dice su diagrama HR: el lugar de cada una dice en qué fase de su vida está.",
                  "Which stars in your photo are young, giants or white dwarfs? Their HR diagram tells you: where each one sits says what stage of its life it is in."),
        "lede": T("¿Qué estrellas de tu foto son jóvenes, cuáles son gigantes a punto de morir, cuáles enanas blancas ya muertas, y qué edad tiene ese cúmulo? Te lo dice el diagrama de Hertzsprung-Russell: el lugar que ocupa una estrella en él dice en qué fase de su vida está. StellarPopulations lo dibuja dentro de PixInsight con las estrellas de tu imagen astrométricamente resuelta, enlazado con tu foto, y te dice de cada estrella con distancia fiable a qué distancia está, cuánto brilla y qué temperatura tiene de verdad y de qué parte de la Vía Láctea viene.",
                  "Which stars in your photo are young, which are dying giants, which are dead white dwarfs, and how old is that cluster? The Hertzsprung-Russell diagram tells you: where a star sits on it says what stage of its life it is in. StellarPopulations draws it inside PixInsight with the stars of your plate-solved image, linked to your photo, and tells you for every star with a reliable distance how far it is, how bright and how hot it really is and where in the Milky Way it comes from."),
        # frames looked at (20-12-2026): the box of the 3D HR diagram turning, the stop «the nearest · 209 ly» with its plate, the
        # camera through the cloud and the next stop (EN «the hottest», ES «the largest»); the teaser's own title on top
        "anim_alt": T("Animación: la cámara recorre en 3D el diagrama HR de las estrellas de la foto de la nebulosa de la Burbuja, con la distancia como tercer eje; se para en la estrella más cercana, a 209 años luz, cruza la nube de estrellas y llega a la parada siguiente",
                      "Animation: the camera travels in 3D through the HR diagram of the stars in the photo of the Bubble nebula, with the distance as the third axis; it stops at the nearest star, 209 light years away, crosses the cloud of stars and reaches the next stop"),
        "anim_cap": T("Un tramo de «El gran viaje», uno de los vuelos por el diagrama HR en 3D que graba StellarPopulations: una parada en cada estrella notable de la foto de Caldwell 11, la nebulosa de la Burbuja.",
                      "A stretch of «Grand tour», one of the flights through the 3D HR diagram that StellarPopulations records: a stop at each remarkable star of the photo of Caldwell 11, the Bubble nebula."),
        "does": [
            T("Para cada estrella con distancia fiable: dónde cae en el diagrama HR (color frente a brillo verdadero), en 2D o en 3D con la distancia como tercer eje.",
              "For every star with a reliable distance: where it falls in the HR diagram (colour against true brightness), in 2D or in 3D with the distance as the third axis."),
            T("Cuánto brilla de verdad (su luminosidad, corregida por la distancia), su temperatura y su radio.",
              "How much it really shines (its luminosity, corrected for the distance), its temperature and its radius."),
            T("Su población probable (disco fino, disco grueso o halo), por su movimiento y su altura sobre el plano de la Galaxia, y su clase evolutiva probable: secuencia principal, subgigante, gigante roja, grumo rojo, enana blanca…",
              "Its probable population (thin disc, thick disc or halo), from its motion and its height above the plane of the Galaxy, and its probable evolutionary class: main sequence, subgiant, red giant, red clump, white dwarf…"),
            T("La foto y el diagrama, enlazados: un clic en una estrella la marca en los dos y abre su ficha, con su espectro BP/RP de Gaia (XP) junto al color de un cuerpo negro a su temperatura.",
              "The photo and the diagram, linked: a click on a star marks it in both and opens its card, with its Gaia BP/RP (XP) spectrum next to the colour of a black body at its temperature."),
            T("Capas opcionales: la edad de un cúmulo con isócronas PARSEC, estrellas variables con su curva de luz de Gaia, binarias, dobles visuales y estrellas con planetas conocidos, con el sistema dibujado a escala.",
              "Optional layers: the age of a cluster with PARSEC isochrones, variable stars with their Gaia light curve, binaries, visual doubles and stars with known planets, with the system drawn to scale."),
            T("Cinco vídeos: cuatro vuelos por el diagrama HR en 3D («Zambullida», «Órbita», «El gran viaje», «Mi vuelo») y «La Galaxia en el tiempo», las estrellas de la foto a lo largo de sus órbitas desde el Big Bang hasta hoy (ilustrativo: las órbitas de hoy en la Galaxia de hoy).",
              "Five videos: four flights through the HR diagram in 3D («Dive», «Orbit», «Grand tour», «My flight») and «The Galaxy in time», the stars of the photo along their orbits from the Big Bang to today (illustrative: today’s orbits in today’s Galaxy)."),
        ],
        "does_end": T("Solo usa las estrellas que tu foto alcanza: estima hasta qué magnitud llega la foto y deja fuera las que no destacan en ella. La población y la clase son siempre probables: estimaciones estadísticas con los datos de Gaia, no una medida de cada estrella. Y sin «Corregir el polvo» (necesita la red), las estrellas enrojecidas parecen más frías y más débiles de lo que son.",
                      "It only uses the stars your photo reaches: it estimates down to which magnitude the photo goes and leaves out the ones that do not stand out in it. Population and class are always probable: statistical estimates from the Gaia data, not a measurement of each star. And without «Correct for dust» (it needs the network), reddened stars look cooler and fainter than they are."),
        "needs": [
            T("PixInsight 1.9.6 build 1723 o posterior.", "PixInsight 1.9.6 build 1723 or later."),
            T("Una imagen con solución astrométrica. Si no la tiene, StellarPopulations llama a ImageSolver; la solución queda en la imagen abierta: guárdala si la quieres conservar.",
              "An image with an astrometric solution. If it has none, StellarPopulations calls ImageSolver; the solution is left in the open image: save it if you want to keep it."),
            T("Una base de datos Gaia en PixInsight, DR4 o DR3. Sin base local, las estrellas se piden a Gaia DR3 por la red (más despacio).",
              "A Gaia database in PixInsight, DR4 or DR3. Without a local database, the stars are asked to Gaia DR3 over the network (slower)."),
            T("Conexión a la red: imprescindible sin base Gaia local; con ella, recomendable. Con la red llegan los errores reales de paralaje, las distancias de Bailer-Jones, las velocidades radiales, los mapas de polvo y las capas.",
              "A network connection: required without a local Gaia database; otherwise recommended. With it there arrive the real parallax errors, the Bailer-Jones distances, the radial velocities, the dust maps and the layers."),
            T("Sirve cualquier imagen, en color o en blanco y negro, lineal o estirada; una en color, lineal y calibrada con SPCC da los mejores colores medidos en tu propia foto.",
              "Any image will do, colour or black and white, linear or stretched; a linear colour image calibrated with SPCC gives the best colours measured in your own photo."),
            T("ffmpeg, opcional y elegido por ti, solo para los vídeos en MP4; por defecto salen en AVI, sin programas externos.",
              "ffmpeg, optional and chosen by you, only for the videos in MP4; by default they come out as AVI, with no external program."),
            T("Probado en Windows. En macOS y Linux aún no se ha probado.", "Tested on Windows. Not yet tested on macOS or Linux."),
        ],
        "data_h": T('Gaia y tus <em class="gi">datos</em>', 'Gaia and your <em class="gi">data</em>'),
        "data": [
            T("Las estrellas salen de la base Gaia DR4 de PixInsight si está registrada; si no, de Gaia DR3 local y, sin base local, de Gaia DR3 por la red. La ventana dice de qué versión sale cada cifra: «Gaia DR4», «Gaia DR3» o «Gaia DR4 + DR3».",
              "The stars come from PixInsight’s Gaia DR4 database if it is registered; if not, from local Gaia DR3 and, with no local database, from Gaia DR3 over the network. The window says which release each value comes from: «Gaia DR4», «Gaia DR3» or «Gaia DR4 + DR3»."),
            T("Al pulsar el nombre de una estrella se abre su página en SIMBAD, en Wikipedia si tiene artículo o, si SIMBAD no la tiene, en Aladin Lite (en tu navegador habitual).",
              "Clicking the name of a star opens its page in SIMBAD, in Wikipedia when there is an article or, when SIMBAD does not have it, in Aladin Lite (in your usual browser)."),
            T("Por la red solo van consultas con coordenadas (el centro y el radio de tu foto, o los identificadores de unas pocas estrellas): nunca tu imagen, ni datos personales, ni estadísticas de uso. Todo por HTTPS.",
              "Only queries with coordinates go over the network (the centre and radius of your photo, or the identifiers of a few stars): never your image, no personal data and no usage statistics. All over HTTPS."),
            T("La lista completa de servidores, los créditos de los datos y sus licencias están en su ayuda y en THIRD_PARTY.txt.",
              "The full list of servers, the credits of the data and their licences are in its help and in THIRD_PARTY.txt."),
        ],
        "help": T("ES y EN · botón «?» del script", "EN and ES · the script’s «?» button"),
        "ui": T("ES y EN", "EN and ES"),     # pidoc: the «EN»/«ES» button switches the whole interface
        "video": SP_TEASER, "manual": SP_MANUAL, "figs": SP_FIGS,
        "title": T("StellarPopulations, script gratuito para PixInsight · CabraSpace", "StellarPopulations, free PixInsight script · CabraSpace"),
        "desc": T("Script gratuito para PixInsight: el diagrama HR de las estrellas de tu imagen con Gaia, con su distancia, luminosidad, temperatura, población y clase, enlazado con tu foto.",
                  "Free PixInsight script: the HR diagram of the stars in your image from Gaia, with their distance, luminosity, temperature, population and class, linked to your photo."),
    },
]
PLAY_BIG = ('<svg width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1" stroke-linejoin="round" aria-hidden="true">'
            '<circle cx="12" cy="12" r="10.5"></circle><path d="M10 8.2v7.6l6-3.8z" fill="currentColor"></path></svg>')


def script_facade(s, lang):
    """YouTube facade: a plain link to youtu.be (works without JS) with a local poster; on click the inline script swaps it for
    a youtube-nocookie iframe. Nothing is requested from YouTube before that click."""
    vid = s["video"][lang]
    poster = s["dir"] + f'{s["prefix"]}-miniatura-{lang}.jpg'
    title = T(f'{s["name"]}, vídeo de presentación (YouTube)', f'{s["name"]}, presentation video (YouTube)')(lang)
    return (f'<a class="yt" href="https://youtu.be/{vid}" data-yt="{vid}" data-title="{esc(title)}" target="_blank" rel="noopener noreferrer">'
            f'<img src="{poster}" alt=""{wh(img_size(poster))} loading="lazy">'
            f'<span class="yt-play">{PLAY_BIG}</span>'
            f'<span class="sr">{T("Reproducir el vídeo", "Play the video")(lang)}</span></a>')   # G8: no visible label over the thumbnail's own text


def install_steps(lang, open_step):
    """The steps to add the CabraSpace repository (one address for every script): the catalogue and each script page."""
    return f"""<ol class="pasos">
            <li>{T("En PixInsight, abre <b>Resources › Updates › Manage Repositories</b> y pulsa <b>Add</b>.", "In PixInsight, open <b>Resources › Updates › Manage Repositories</b> and click <b>Add</b>.")(lang)}</li>
            <li>{T("Pega esta dirección:", "Paste this address:")(lang)}
              <div class="copiar"><code id="repo">{SCRIPTS_REPO.replace("/", "/<wbr>").replace("/<wbr>/<wbr>", "//<wbr>")}</code><button type="button" data-copiar="repo" data-ok="{T("Copiada", "Copied")(lang)}" data-mal="{T("No se ha podido copiar: la dirección queda seleccionada; cópiala con Ctrl+C (⌘C en Mac).", "Could not copy: the address is selected; copy it with Ctrl+C (⌘C on a Mac).")(lang)}" hidden>{T("Copiar", "Copy")(lang)}</button></div>
              <span class="copiar-st" role="status" id="repo-st"></span></li>
            <li>{T("Pulsa <b>Resources › Updates › Check for Updates</b>.", "Click <b>Resources › Updates › Check for Updates</b>.")(lang)}</li>
            <li>{T("Reinicia PixInsight.", "Restart PixInsight.")(lang)}</li>
            <li>{open_step}</li>
          </ol>"""


# Inline scripts of the scripts pages (one copy here, the pages take the pieces they use)
JS_LOOP = """
    /* the looping flight (G1 of the Gemini review, 13-12-2026): no autoplay attribute; this script starts it only without «reduce
       motion», follows that setting live, and gives it a pause / play button (WCAG 2.2.2). Without JS: the native controls. */
    var v = document.querySelector('video[data-bucle]'), bt = document.querySelector('.fd-anim-bt');
    if (v && bt) {
      var mq = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : null, chose = false;
      v.controls = false; bt.hidden = false;
      var sync = function () {
        bt.classList.toggle('is-paused', v.paused);
        bt.setAttribute('aria-label', bt.getAttribute(v.paused ? 'data-play' : 'data-pause'));
      };
      var play = function () { var p = v.play(); if (p && p.catch) p.catch(function () { v.pause(); sync(); }); };   /* H2: no source -> «Play», not «Pause» */
      var auto = function () {
        if (chose) return;                                   /* the reader's own choice wins over the setting */
        if (mq && mq.matches) { v.pause(); if (v.currentTime > 0) v.load(); }   /* load(): back to the poster, not a frozen frame */
        else play();
        sync();                                              /* load() drops the queued «pause» event: label it here */
      };
      bt.addEventListener('click', function () { chose = true; if (v.paused) play(); else v.pause(); });
      v.addEventListener('play', sync); v.addEventListener('pause', sync);
      /* H2: if every source fails, play() never settles (networkState NO_SOURCE) and v.paused stays false: the error of the
         last <source> is the signal; pause so the button offers «Play» */
      var last = v.querySelector('source:last-of-type');
      if (last) last.addEventListener('error', function () { v.pause(); sync(); });
      if (mq) { if (mq.addEventListener) mq.addEventListener('change', auto); else if (mq.addListener) mq.addListener(auto); }
      auto(); sync();
    }"""
JS_COPY = """
    /* copy button of the repository address (G3, G5): the clipboard API if there is one, else (or if it refuses) select the address
       and try the old copy command; if that fails too, say so and leave it selected. The status is emptied first so that a second
       press is announced again. */
    document.querySelectorAll('[data-copiar]').forEach(function (b) {
      var src = document.getElementById(b.getAttribute('data-copiar')), st = document.getElementById(b.getAttribute('data-copiar') + '-st');
      if (!src) return;
      var label = b.textContent, t, t2; b.hidden = false;
      /* H3: on success the button says it and the live region (hidden, takes no room) announces it; only a failure shows text */
      var say = function (msg, ok) {
        clearTimeout(t); clearTimeout(t2);
        b.textContent = ok ? b.getAttribute('data-ok') : label;
        if (st) { st.textContent = ''; st.classList.toggle('copiar-st--mal', !ok); t2 = setTimeout(function () { st.textContent = msg; }, 60); }
        if (ok) t = setTimeout(function () { b.textContent = label; if (st) st.textContent = ''; }, 2200);
      };
      var fallback = function () {
        var r = document.createRange(); r.selectNodeContents(src); var s = window.getSelection(); s.removeAllRanges(); s.addRange(r);
        var ok = false; try { ok = document.execCommand('copy'); } catch (e) {}
        if (ok) s.removeAllRanges();                         /* copied: the selection has done its job */
        say(b.getAttribute(ok ? 'data-ok' : 'data-mal'), ok);
      };
      b.addEventListener('click', function () {
        if (navigator.clipboard && navigator.clipboard.writeText)
          navigator.clipboard.writeText(src.textContent.trim()).then(function () { say(b.getAttribute('data-ok'), true); }, fallback);
        else fallback();
      });
    });"""
JS_YT = """
    /* YouTube facade: nothing from YouTube until the click; then a youtube-nocookie iframe takes the link's place */
    document.querySelectorAll('a.yt[data-yt]').forEach(function (a) {
      a.addEventListener('click', function (e) {
        if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey || e.button) return;
        var id = a.getAttribute('data-yt'); if (!/^[A-Za-z0-9_-]{11}$/.test(id)) return;
        e.preventDefault();
        var box = document.createElement('div'), f = document.createElement('iframe');
        box.className = 'yt yt--on';
        f.src = 'https://www.youtube-nocookie.com/embed/' + id + '?autoplay=1&rel=0';
        f.title = a.getAttribute('data-title') || 'YouTube';
        f.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
        f.allowFullscreen = true; f.referrerPolicy = 'strict-origin-when-cross-origin';
        box.appendChild(f); a.parentNode.replaceChild(box, a); f.focus();
      });
    });"""


def inline_js(*parts):
    return "  <script>\n  (function () {" + "".join(parts) + "\n  })();\n  </script>"


def script_card(k, s, lang):
    """A script in the catalogue: its YouTube thumbnail, number, version, name, one line, and the way to its page (the whole card
    is the link: one target, no second path to the same page)."""
    img = s["dir"] + f'{s["prefix"]}-miniatura-{lang}.jpg'
    return (f'<li><a class="herr herr--mayor scr" href="{fname(s["page"], lang)}">'
            f'<span class="herr-captura"><img src="{img}" alt=""{wh(img_size(img))} loading="{"eager" if k < 2 else "lazy"}"></span>'
            f'<div class="herr-cuerpo"><span class="herr-top"><span class="herr-n">Nº {roman(k + 1)}</span>'
            f'<span class="etq">{T("Versión ", "Version ")(lang)}{s["version"]}</span></span>'
            f'<h2 class="herr-t">{s["name_html"]}</h2><span class="herr-d">{tr(s["card"], lang)}</span>'
            f'<span class="btn" aria-hidden="true">{T("Ver ", "See ")(lang)}{s["name"]}{ARROW}</span></div></a></li>')


def build_scripts_index(lang):
    cards = "\n      ".join(script_card(k, s, lang) for k, s in enumerate(SCRIPTS))
    names = SCRIPTS[-1]["name"] if len(SCRIPTS) == 1 else ", ".join(s["name"] for s in SCRIPTS[:-1]) + T(" y ", " and ")(lang) + SCRIPTS[-1]["name"]
    body = f"""
<div class="wrap">
  <div class="pag-cab pag-cab--par">
    <div class="pag-tx">
      <a class="miga" href="{fname("index.html", lang)}">{BACK}{T("Inicio", "Home")(lang)}</a>
      {cartela("Tabula IV", T("Para instalar en PixInsight", "To install in PixInsight")(lang))}
      <h1 class="tit-1">{T('Scripts <em class="gi">PixInsight</em>', 'PixInsight <em class="gi">scripts</em>')(lang)}</h1>
    </div>
    <p class="entradilla">{T("Gratis y firmados por CabraSpace, Certified PixInsight Developer. Se instalan todos desde el mismo repositorio.",
                             "Free and signed by CabraSpace, Certified PixInsight Developer. All of them install from the same repository.")(lang)}</p>
  </div>
</div>
{FILETE}

<section class="sec" aria-label="{T("Los scripts", "The scripts")(lang)}">
  <div class="wrap">
    <ol class="scr-lista">
      {cards}
    </ol>
  </div>
</section>

<section class="sec sec--pegada" id="instalar">
  <div class="wrap">
    <div class="scr-instalar">
      <div>
        <div class="prosa">
          <h2{T("", ' id="install"')(lang)}>{T('Cómo <em class="gi">instalarlos</em>', 'How to <em class="gi">install</em> them')(lang)}</h2>
          {install_steps(lang, T("Abre cada script en <b>Script › CabraSpace</b>.", "Open each script from <b>Script › CabraSpace</b>.")(lang))}
          <p>{T(f"Un solo repositorio para todos ({names}): una vez añadido, cada script nuevo y cada versión llegan con <b>Check for Updates</b>.",
                f"One repository for all of them ({names}): once it is added, every new script and every new version arrives with <b>Check for Updates</b>.")(lang)}</p>
        </div>
      </div>
    </div>
  </div>
</section>
"""
    title = T("Scripts PixInsight · CabraSpace", "PixInsight scripts · CabraSpace")(lang)
    desc = T(f"Scripts gratuitos y firmados para PixInsight: {names}. Cómo instalarlos desde el repositorio CabraSpace.",
             f"Free, signed PixInsight scripts: {names}. How to install them from the CabraSpace repository.")(lang)
    # #video and #manual were anchors of this address while it was the FieldDepth3D page (13-12 to 17-12): they go on to that page
    old = (f"\n    if (location.hash === '#video' || location.hash === '#manual') location.replace('{fname(FD3D_PAGE, lang)}' + location.hash);")
    return page(lang, SCRIPTS_INDEX, title, desc, body, extra_js=inline_js(old, JS_COPY), interior="a2", main_extra=MERIDIANO_AMBIENTE)


def build_script_page(k, s, lang):
    other = "en" if lang == "es" else "es"
    d, p = s["dir"], s["prefix"]
    # one per row, each cropped to the zone its caption explains (_rec.webp, legible without a click); the link opens the whole window
    figs = "\n      ".join(
        f'<figure class="fig lam-natural">\n        <a class="lam-marco" href="{d}{stem}_{lang}.webp" target="_blank" rel="noopener"{lupa_attrs(f"{d}{stem}_{lang}.webp")}>'
        f'<img src="{d}{stem}_{lang}_rec.webp" alt="{esc(alt(lang))}"{wh(img_size(f"{d}{stem}_{lang}_rec.webp"))} loading="lazy"></a>\n'
        f'        {fig_pie(roman(j + 2), cap(lang))}\n      </figure>'
        for j, (stem, alt, cap) in enumerate(s["figs"]))
    pause_l, play_l = T("Pausar la animación", "Pause the animation")(lang), T("Reproducir la animación", "Play the animation")(lang)
    ficha = "\n          ".join(f"<div><dt>{a}</dt><dd>{b}</dd></div>" for a, b in [
        (T("Versión", "Version")(lang), s["version"]),
        (T("Precio", "Price")(lang), T("Gratis", "Free")(lang)),
        (T("Firmado por", "Signed by")(lang), "CabraSpace · Certified PixInsight Developer"),
        *([(T("Interfaz", "Interface")(lang), tr(s["ui"], lang))] if s.get("ui") else []),
        (T("Ayuda", "Help")(lang), tr(s["help"], lang)),
        (T("Código", "Source")(lang), f'<a href="{SCRIPTS_GITHUB}" target="_blank" rel="noopener noreferrer">github.com/<wbr>Ninocabra/<wbr>CabraSpace</a>'),
    ])
    li = lambda xs: "\n            ".join(f"<li>{tr(x, lang)}</li>" for x in xs)
    data = "\n          ".join(f"<p>{tr(x, lang)}</p>" for x in s["data"])
    # V. On video: only with a YouTube id (StellarChemistry, 17-12-2026: not uploaded yet -> no section, no dead link)
    vid, man = s["video"].get(lang, ""), s["manual"]
    video = ""
    if vid or man:
        parts = []
        if vid:
            parts.append(script_facade(s, lang))
            note = T("El vídeo se carga desde YouTube, sin cookies, solo al pulsar.", "The video loads from YouTube, without cookies, only when you press play.")(lang)
            if s["video"].get(other):
                note += (f' <a href="https://youtu.be/{s["video"][other]}" target="_blank" rel="noopener noreferrer" hreflang="{other}">'
                         f'{T("Versión en inglés", "Spanish version")(lang)}</a>.')
            parts.append(f'<p class="yt-nota">{note}</p>')
        if man:
            parts.append(f'<p class="yt-manual" id="manual"><a class="lnk" href="https://youtu.be/{man}" target="_blank" rel="noopener noreferrer" hreflang="en">'
                         f'{T("El manual del script, en vídeo (en inglés)", "The script’s manual, on video")(lang)}{ARROW}</a></p>')
        h_video = T('En <em class="gi">vídeo</em>', 'On <em class="gi">video</em>')(lang)
        video = (f'\n\n          <h2 id="video"><span class="h-n">V.</span> {h_video}</h2>\n          ' + "\n          ".join(parts))
    inst = T("instalar", "install")(lang)
    body = f"""
<div class="wrap">
  <div class="pag-cab prog-cab">
    <div class="pag-tx">
      <a class="miga" href="{fname(SCRIPTS_INDEX, lang)}">{BACK}{T("Scripts PixInsight", "PixInsight scripts")(lang)}</a>
      {cartela(f"Tabula IV <i>·</i> Nº {roman(k + 1)}", tr(s["subject"], lang))}
      <h1 class="tit-1">{s["name_html"]}</h1>
      <p class="entradilla">{tr(s["lede"], lang)}</p>
      <a class="btn" href="#{inst}">{T("Cómo instalarlo", "How to install it")(lang)}{ARROW}</a>
    </div>
    <div class="pag-grab"><span class="grab grab-{s["grab"]}" aria-hidden="true"></span></div>
  </div>
</div>
{FILETE}

<section class="sec">
  <div class="wrap">
    <figure class="lam-natural fd-anim">
      <div class="lam-marco"><video class="video video--16x9" data-bucle muted loop playsinline controls preload="metadata" poster="{d}{p}-vuelo-{lang}.jpg" width="960" height="540" aria-label="{esc(tr(s["anim_alt"], lang))}"><source src="{d}{p}-vuelo-{lang}.webm" type="video/webm"><source src="{d}{p}-vuelo-{lang}.mp4" type="video/mp4"></video>
        <button type="button" class="ic fd-anim-bt is-paused" aria-label="{play_l}" data-pause="{pause_l}" data-play="{play_l}" hidden><svg viewBox="0 0 24 24" aria-hidden="true"><path class="i-pause" d="M8 5v14M16 5v14" stroke="currentColor" stroke-width="2" stroke-linecap="round"></path><path class="i-play" d="M8 5v14l11-7z" fill="currentColor"></path></svg></button></div>
      {fig_pie("I", tr(s["anim_cap"], lang))}
    </figure>
    <div class="duo det">
      <div class="col">
        <div class="prosa">
          <h2><span class="h-n">I.</span> {T('Lo que <em class="gi">permite</em>', 'What it <em class="gi">does</em>')(lang)}</h2>
          <ul>
            {li(s["does"])}
          </ul>
          <p>{tr(s["does_end"], lang)}</p>

          <h2 id="{inst}"><span class="h-n">II.</span> {T('Cómo <em class="gi">instalarlo</em>', 'How to <em class="gi">install</em> it')(lang)}</h2>
          {install_steps(lang, T(f"Ábrelo en <b>Script › CabraSpace › {s['name']}</b>.", f"Open it from <b>Script › CabraSpace › {s['name']}</b>.")(lang))}
          <p>{T("Si ya tienes el repositorio CabraSpace por otro script, empieza en el paso 3.", "If you already have the CabraSpace repository for another script, start at step 3.")(lang)}</p>

          <h2><span class="h-n">III.</span> {T('Lo que <em class="gi">necesita</em>', 'What it <em class="gi">needs</em>')(lang)}</h2>
          <ul>
            {li(s["needs"])}
          </ul>

          <h2><span class="h-n">IV.</span> {tr(s["data_h"], lang)}</h2>
          {data}{video}
        </div>
      </div>
      <div class="panel">
        <span class="caps">{T("Ficha técnica", "Technical details")(lang)}</span>
        <dl class="ficha">
          {ficha}
        </dl>
      </div>
    </div>
  </div>
</section>

<section class="sec sec--pegada" aria-label="{T("Capturas", "Screenshots")(lang)}">
  <div class="wrap">
    <div class="fd-figs">
      {figs}
    </div>
  </div>
</section>
"""
    js = f'  <script src="atlas/lupa.js?v={LUPA_V}" defer></script>\n' + inline_js(JS_LOOP, JS_COPY, JS_YT if vid else "")
    return page(lang, s["page"], tr(s["title"], lang), tr(s["desc"], lang), body, og_image=d + f"{p}-miniatura-{lang}.jpg", extra_js=js,
                interior="a2", main_extra=MERIDIANO_AMBIENTE)          # G6: the quiet meridian of the orla, like Herramientas


def build_programas_redirect(lang):
    """programas*.html ya no es una página (R2·3): redirección a «Próximamente» en Herramientas, para no romper enlaces externos."""
    dest = fname("herramientas.html", lang) + "#" + T("proximamente", "coming-soon")(lang)
    url = "https://cabraspace.com/" + fname("herramientas.html", lang)   # canonical without the #fragment (R11, round-2 review)
    es = lang == "es"
    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{T("Programas · CabraSpace", "Software · CabraSpace")(lang)}</title>
  <link rel="canonical" href="{url}">
  <meta name="robots" content="noindex, follow">
  <meta http-equiv="refresh" content="0; url={dest}">
  <script>location.replace("{dest}");</script>
  <style>
    body {{ font-family: system-ui, sans-serif; background:#110d09; color:#fbf2e0;
           display:flex; min-height:100vh; align-items:center; justify-content:center; margin:0; padding:0 16px; }}
    a {{ color:#e5b53f; }}
  </style>
</head>
<body>
  <p>{T("Esta página ahora es la sección <strong>Próximamente</strong> de Herramientas. Si no te lleva sola, ", "This page is now the <strong>Coming soon</strong> section of Tools. If it does not redirect, ")(lang)}<a href="{dest}">{T("haz clic aquí", "click here")(lang)}</a>.</p>
</body>
</html>
"""


def build_bitacora(lang):
    rows = log_rows(lang)
    counts = {"all": len(rows), **{k: sum(1 for r in rows if r["k"] == k) for k in ("hw", "sw", "yt")}}
    n_all = counts["all"]
    fin = ("—" if not n_all else
           (f"The {LOG_PAGE} most recent of {n_all}." if lang == "en"
            else f"Las {LOG_PAGE} más recientes de {n_all}.") if n_all > LOG_PAGE else
           (f"All {n_all} entries." if lang == "en" else f"Las {n_all} entradas."))
    kinds = [("all", T("Todo", "All")), ("hw", T("Equipo", "Equipment")), ("sw", T("Software", "Software")), ("yt", T("Cursos", "Courses"))]
    chips = "\n          ".join(
        f'<button class="chip{" is-on" if k == "all" else ""}" type="button" data-k="{k}" aria-pressed="{"true" if k == "all" else "false"}">'
        f'{l(lang)} <small data-n="{k}">{counts[k]}</small></button>' for k, l in kinds)
    more = [("equipamiento.html", T("Catálogo de equipo", "Equipment catalogue")), ("novedades.html", T("Novedades de software", "Software news")),
            ("cursos-youtube.html", T("Cursos de YouTube", "YouTube courses")),
            ("divulgacion-coffeebreak.html", T("Archivo: Coffee Break, señal y ruido", "Archive: Coffee Break podcast"))]
    cats = "\n          ".join(f'<li><a href="{fname(h, lang)}">{l(lang)}{ARROW}</a></li>' for h, l in more)
    body = f"""
<div class="wrap">
  <div class="pag-cab pag-cab--par">
    <div class="pag-tx">
      {cartela("Tabula III", T("Registro", "Record")(lang))}
      <h1 class="tit-1">{T('Bitá<em class="gi">cora</em>', 'Log<em class="gi">book</em>')(lang)}</h1>
    </div>
    <p class="entradilla">{T("Novedades de equipo y de software y cursos, recopilados cada día. Se consulta, no se anuncia.", "Equipment and software news and courses, collected every day. For browsing, not announcing.")(lang)}</p>
  </div>
</div>
{friso("archivo", T("Grabado: una estantería de archivo con libros, tomos numerados, ficheros, rollos de cartas, un globo celeste y una esfera armilar", "Engraving: an archive shelf with books, numbered volumes, card files, rolled charts, a celestial globe and an armillary sphere")(lang), "Fig. I", T("El archivo. Tomos, ficheros y cartas enrolladas.", "The archive. Volumes, card files and rolled charts.")(lang))}
{FILETE}

<section class="sec" aria-labelledby="t-reg">
  <div class="wrap reg">
    <aside class="reg-lado" aria-label="{T("Filtros y catálogos", "Filters and catalogues")(lang)}">
      <div>
        <span class="caps rotulo">{T("Filtrar", "Filter")(lang)}</span>
        <div class="chips" role="group" aria-label="{T("Filtrar el registro", "Filter the record")(lang)}">
          {chips}
        </div>
      </div>
      <nav aria-label="{T("Catálogos completos", "Full catalogues")(lang)}">
        <span class="caps rotulo">{T("Catálogos completos", "Full catalogues")(lang)}</span>
        <ul class="cats">
          {cats}
        </ul>
      </nav>
      <span class="grab grab-octante" aria-hidden="true"></span>
    </aside>
    <div>
      <header class="reg-cab">
        <h2 id="t-reg">{T("Todo, lo más reciente primero", "Everything, newest first")(lang)}</h2>
      </header>
      <ol class="bit bit--reg" id="reg" data-lang="{lang}">{log_items(rows[:LOG_PAGE], lang)}</ol>
      <p class="reg-fin" id="reg-fin">{fin}</p>
      <div class="reg-mas" id="reg-mas"{"" if n_all > LOG_PAGE else " hidden"}><button type="button" class="btn-linea" id="more">{T("Cargar más", "Load more")(lang)}</button></div>
    </div>
  </div>
</section>
"""
    js = """  <script>
  /* Registro: lee los tres JSON que actualizan los robots (equipamiento, novedades, cursos), cuenta cada filtro,
     pinta las 25 entradas más recientes y oculta la fecha repetida de un mismo día. La primera pintura (lista, cifras y
     línea de cierre) ya viene en el HTML (build_atlas.py, log_items): esto la repinta con los datos del día.
     '<' + 'a' va partido a propósito: un rastreador estático toma una cadena con la etiqueta de enlace entera por un enlace real (404). */
  (function () {
    var list = document.getElementById('reg'); if (!list) return;
    var en = list.getAttribute('data-lang') === 'en';
    var M = en ? ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'] : ['I','II','III','IV','V','VI','VII','VIII','IX','X','XI','XII'];
    var LBL = en ? { all: 'Everything, newest first', hw: 'Equipment', sw: 'Software', yt: 'Courses' } : { all: 'Todo, lo más reciente primero', hw: 'Equipo', sw: 'Software', yt: 'Cursos' };
    var TAG = en ? { hw: 'Equipment', sw: 'Software', yt: 'Course' } : { hw: 'Equipo', sw: 'Software', yt: 'Curso' };
    var UNIT = { a: 'y', m: 'mo', d: 'd', 'sem.': 'wk', h: 'h' };
    var ARR = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"></path></svg>';
    var head = document.getElementById('t-reg'), fin = document.getElementById('reg-fin'), mas = document.getElementById('reg-mas');
    function d(s) { var p = (s || '').split('-'); return p.length < 3 ? '' : (en ? (+p[2]) + ' ' + M[+p[1] - 1] : (+p[2]) + ' · ' + M[+p[1] - 1]); }
    function rel(s) {   // «Emitido hace 3 a» / «hace 3 a» (YouTube, in Spanish) -> «hace 3 a» · «3 y ago»
      s = (s || '').replace(/^Emitido\\s+/, '');
      var m = en && s.match(/^hace (\\d+) (a|m|d|sem\\.|h)$/);
      return m ? m[1] + ' ' + UNIT[m[2]] + ' ago' : s;
    }
    function esc(s) { return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;'); }
    function link(u) { u = String(u || '').trim(); return /^https?:\\/\\/[^\\s"<>]+$/i.test(u) ? u : ''; }   // only http(s) reaches an href
    var rows = [], k = 'all', shown = 25, ready = false, failed = false;
    // null = that file did not come: the painted list stays (R3); it is only repainted when the three arrive.
    function get(u) { return fetch(u).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) { return Array.isArray(j) ? j : null; }).catch(function () { return null; }); }
    Promise.all([get('equipamiento.json'), get('novedades.json'), get('youtube_courses.json')]).then(function (a) {
      if (!a[0] || !a[1] || !a[2]) { failed = true; mas.hidden = true; return; }
      function cap(s) { s = s || ''; return s === s.toUpperCase() ? s.charAt(0) + s.slice(1).toLowerCase() : s; }
      a[0].forEach(function (x) { rows.push({ k: 'hw', date: x.date, t: en ? x.title_en : x.title_es, src: x.source || cap(en ? x.category_en : x.category_es), url: x.url }); });
      a[1].forEach(function (x) { rows.push({ k: 'sw', date: x.date, t: en ? x.title_en : x.title_es, src: cap(en ? x.category_en : x.category_es), url: x.url }); });
      a[2].forEach(function (x) { rows.push({ k: 'yt', date: '', rel: x.published_relative, t: en ? x.title_en : x.title_es, src: x.author, url: x.url }); });
      rows.sort(function (p, q) { return (q.date || '').localeCompare(p.date || ''); });
      ['all', 'hw', 'sw', 'yt'].forEach(function (key) {
        var n = key === 'all' ? rows.length : rows.filter(function (r) { return r.k === key; }).length;
        var el = document.querySelector('[data-n="' + key + '"]'); if (el) el.textContent = n;
      });
      ready = true;
      render();
    });
    function render() {
      if (failed) {   // no data: the 25 already painted are filtered by kind, nothing is rebuilt
        list.querySelectorAll('li').forEach(function (li) { li.hidden = !(k === 'all' || li.getAttribute('data-k') === k); });
        fin.textContent = k === 'all' ? fin0 : '';
        return;
      }
      if (!ready) return;   // the data has not come yet: the painted list stays and this repaints it when they arrive
      var all = rows.filter(function (r) { return k === 'all' || r.k === k; }), prev = null;
      list.innerHTML = all.slice(0, shown).map(function (r) {
        var dl = r.date ? d(r.date) : rel(r.rel), same = dl === prev, u = link(r.url);
        prev = dl;
        var src = r.src && r.src.toLowerCase() !== TAG[r.k].toLowerCase() ? '<span class="bit-s">' + esc(r.src) + '</span>' : '';
        return '<li data-k="' + r.k + '">' + (u ? '<' + 'a class="bit-f' + (same ? ' is-mismo' : '') + '" href="' + esc(u) + '" target="_blank" rel="noopener noreferrer">' : '<span class="bit-f' + (same ? ' is-mismo' : '') + '">')
          + '<span class="bit-d">' + esc(dl || '—') + '</span><span class="bit-t">' + esc(r.t) + src + '</span>'
          + '<span class="bit-g">' + TAG[r.k] + '</span><span class="bit-a">' + ARR + '</span>' + (u ? '</a>' : '</span>') + '</li>';
      }).join('');
      var n = all.length, m = Math.min(shown, n);
      fin.textContent = !n ? '—' : m < n
        ? (en ? 'The ' + m + ' most recent of ' + n + '.' : 'Las ' + m + ' más recientes de ' + n + '.')
        : (en ? 'All ' + n + ' entries.' : 'Las ' + n + ' entradas.');
      mas.hidden = !(n > shown);
    }
    var fin0 = fin.textContent;
    document.querySelectorAll('.chip[data-k]').forEach(function (b) { b.addEventListener('click', function () {
      k = b.getAttribute('data-k'); shown = 25;
      document.querySelectorAll('.chip[data-k]').forEach(function (x) { var on = x === b; x.classList.toggle('is-on', on); x.setAttribute('aria-pressed', String(on)); });
      head.textContent = LBL[k]; render();
    }); });
    document.getElementById('more').addEventListener('click', function () { shown += 25; render(); });
  })();
  </script>"""
    return page(lang, "bitacora.html", T("Bitácora · CabraSpace", "Logbook · CabraSpace")(lang),
                T("Novedades de equipo y software de astrofotografía y cursos de PixInsight, recopilados cada día.",
                  "Astrophotography equipment and software news and PixInsight courses, collected every day.")(lang),
                body, extra_js=js, interior="a2", main_extra=MERIDIANO_AMBIENTE)


# ---------------------------------------------------------------- per-observation pages (F4, 12-11-2026)
# Diseño de la lámina de Qatar-1 b del prototipo aprobado (propuestas-estetica/v2/transito-qatar1b.html): miga de dos
# pasos, cartela «Lám. N · subtítulo», título, entradilla; la figura principal grande a su proporción natural (abre el
# original); debajo, el texto (relato, notas, «Hecho con», figuras secundarias) a la izquierda y la ficha técnica a la
# derecha, las referencias bajo el texto; al final, el paso a la lámina anterior y siguiente (por número de lámina).
# Variantes: cielo profundo (la fotografía protagonista, .lam-natural--foto, abre la versión completa) y eclipse
# (además, la serie de fases). La imagen científica manda: sin grabado.
STATUS = {"publicado": T("Publicado", "Published"),
          "preprint": T("Preprint, sin revisión por pares", "Preprint, not peer reviewed"),
          "base de datos": T("Base de datos", "Database"),
          "nota de prensa": T("Nota de prensa", "Press release"),
          "datos propios": T("Datos propios", "Own data")}
CALL_RE = re.compile(r"\s*\[((?:\d+|inf\.)(?:,\s*(?:\d+|inf\.))*)\]")     # [1] · [8, 9] · [9, inf.] · [inf.] of RELATOS.md
INF_TITLE = T("Inferencia, cuenta o comparación propia, no publicada", "Our own inference, calculation or comparison, not published")
INF_NOTE = T("marca una inferencia, una cuenta o una comparación propias, no publicadas.",
             "marks our own inference, calculation or comparison, not published.")


def story_calls(paragraphs):
    return [[x.strip() for x in m.group(1).split(",")] for p in paragraphs for m in CALL_RE.finditer(p)]


def story_para(text, lang, links):
    """One paragraph of the plate's story: escaped text, its calls [n] as linked superscripts and, if the story says so,
    a phrase turned into a link to another plate (Lám. VI -> «Lám. IX»)."""
    def call(m):
        parts = []
        for x in (x.strip() for x in m.group(1).split(",")):
            if x == "inf.":
                parts.append(f'<a class="cita-inf" href="#nota-inf" title="{INF_TITLE(lang)}">inf.</a>')
            else:
                parts.append(f'<a href="#ref-{x}" aria-label="{T("Referencia", "Reference")(lang)} {x}">{x}</a>')
        return '<sup class="cita">' + ", ".join(parts) + "</sup>"
    s = CALL_RE.sub(call, esc(text))
    for phrase, href in links:
        s = s.replace(esc(phrase), f'<a href="{href}">{esc(phrase)}</a>', 1)
    return f"<p>{s}</p>"


def story_links(o, obs, lang):
    """story.links {lang: {phrase: slug}} -> [(phrase, page)]; warns if the phrase names another plate number."""
    out = []
    for phrase, slug in ((o.get("story") or {}).get("links") or {}).get(lang, {}).items():
        target = next((x for x in obs if x["slug"] == slug), None)
        if not target:
            print(f"  AVISO {o['slug']}: el relato enlaza a '{slug}', que no existe", file=sys.stderr)
            continue
        if not phrase.endswith(" " + target["_lam"]):
            print(f"  AVISO {o['slug']}: «{phrase}» enlaza a la lámina {target['_lam']}", file=sys.stderr)
        out.append((phrase, fname(obs_page(target), lang)))
    return out


def link_label(url, several=False):
    """Visible text of a reference link: arXiv:id, doi:…, else the site (or the file name when one entry has several)."""
    m = re.match(r"https?://arxiv\.org/abs/(.+)$", url)
    if m:
        return "arXiv:" + m.group(1)
    m = re.match(r"https?://(?:dx\.)?doi\.org/(.+)$", url)
    if m:
        return "doi:" + m.group(1)
    u = urllib.parse.urlsplit(url)
    if several:
        return u.path.rstrip("/").rsplit("/", 1)[-1]
    return re.sub(r"^www\.", "", u.netloc)


def ref_item(r, lang):
    v = lambda x: x.get(lang) or x.get("es") if isinstance(x, dict) else x
    if r.get("own"):
        body = T("Datos propios: esta lámina.", "Own data: this plate.")(lang)
    else:
        urls = r.get("url") or []
        urls = [urls] if isinstance(urls, str) else urls
        if "text" in r:
            body = esc(v(r["text"]))
        else:
            q = ("«", "»") if lang == "es" else ("“", "”")
            body = f'{esc(r.get("authors", ""))} ({esc(r.get("year", ""))}). {q[0]}{esc(r.get("title", ""))}{q[1]}.'
            venue = v(r.get("venue") or "")
            if venue and not (urls and venue == link_label(urls[0])):     # a preprint's venue IS its arXiv link
                body += f' <i>{esc(venue)}</i>.'
            if r.get("note"):
                body += " " + esc(v(r["note"]))
        body += "".join(f' <a href="{esc(u)}" target="_blank" rel="noopener noreferrer">{esc(link_label(u, len(urls) > 1))}</a>'
                        for u in urls)
        st = STATUS.get(r.get("status"))
        if st:
            label = st(lang) + (f' ({esc(v(r["status_note"]))})' if r.get("status_note") else "")
            mod = " ref-est--preprint" if r["status"] == "preprint" else ""
            body += f' <span class="ref-est{mod}">{label}</span>'
    return f'<li id="ref-{r["n"]}"><span class="ref-n">{r["n"]}</span><span class="ref-tx">{body}</span></li>'


def refs_block(story, lang):
    refs = story.get("refs") or []
    if not refs:
        return ""
    items = "\n          ".join(ref_item(r, lang) for r in refs)
    has_inf = any("inf." in c for c in story_calls(story.get(lang) or story.get("es") or []))
    inf = f'\n        <p class="refs-inf" id="nota-inf"><i>inf.</i> {INF_NOTE(lang)}</p>' if has_inf else ""
    return (f'<section class="refs" aria-labelledby="t-refs">\n        <h2 class="caps rotulo" id="t-refs">{T("Referencias", "References")(lang)}</h2>\n'
            f'        <ol>\n          {items}\n        </ol>{inf}\n      </section>')


VIDEO_BOX = [(1300 / 988, " video--campo"), (16 / 9, " video--16x9")]     # box ratios atlas2.css knows (§10, .video)


def fig_pie(n, cap):
    return f'<figcaption class="fig-pie"><b>Fig. {n}.</b> {cap}</figcaption>' if cap else ""


def lower_first(s):
    return s[:1].lower() + s[1:] if s else s


def lupa_attrs(href, detail=None, orig=None):
    """Attributes that hand an original image to atlas/lupa.js (G4): data-w/h = px of the file the link opens and, when the
    figure shows the crop of a plate that also has its whole field (crop.jpg + full.jpg), data-det/dw/dh = the crop (the lupa
    opens on it and offers «Detalle | Campo completo»). `orig` (media key "orig", optional): a file with MORE pixels than the one the lupa
    shows; only then data-orig/ow/oh are written and the lupa offers «Abrir original» (F1, V2: no original bigger than the picture, no link).
    Without JS the link is still a plain link to `href`."""
    sz = img_size(href)
    a = " data-lupa" + (f' data-w="{sz[0]}" data-h="{sz[1]}"' if sz else "")
    dsz = img_size(detail) if detail else None
    if dsz and os.path.basename(detail) == "crop.jpg" and os.path.basename(href) == "full.jpg":
        a += f' data-det="{detail}" data-dw="{dsz[0]}" data-dh="{dsz[1]}"'
    osz = img_size(orig) if orig else None
    if osz and sz and osz[0] * osz[1] > sz[0] * sz[1]:
        a += f' data-orig="{orig}" data-ow="{osz[0]}" data-oh="{osz[1]}"'
    return a


def plate_figures(o, lang):
    """(main figure, secondary figures) of a plate. A video whose poster is the same file as an image of the plate (the
    transit field) absorbs that image: one figure, as in the prototype («Al reproducirlo, …»)."""
    title = obs_title(o, lang)
    media = list(o.get("media", []))
    merged = {}                                    # video index -> image it absorbs
    for i, m in enumerate(media):
        if m["type"] == "video" and m.get("poster"):
            j = next((j for j, x in enumerate(media) if x["type"] != "video" and j not in merged.values() and j != 0
                      and same_file(x["src"], m["poster"])), None)
            if j is not None:
                merged[i] = j
    shown = [i for i in range(len(media)) if i not in merged.values()]
    main, rest = "", []
    for n, i in enumerate(shown, 1):
        m = media[i]
        cap = (m.get("caption") or {}).get(lang) or ""
        alt = esc((m.get("alt") or {}).get(lang) or title)
        if m["type"] == "video":
            img = media[merged[i]] if i in merged else None
            if img:
                icap = (img.get("caption") or {}).get(lang) or ""
                cap = (icap + " " + T("Al reproducirlo, ", "Play it for ")(lang) + lower_first(cap)).strip() if cap else icap
            size = img_size(m["poster"]) if img else (mp4_size(m["src"]) or img_size(m.get("poster", "")))
            label = f' aria-label="{esc((img.get("alt") or {}).get(lang) or title)}"' if img else ""
            # width/height only hold until the poster and then the video load (ratio «auto»): pin the box with a class
            ratio = size[0] / size[1] if size else 0
            mod = next((c for r, c in VIDEO_BOX if abs(ratio - r) < 0.01), "")
            fig = (f'<figure class="fig">\n          <video class="video{mod}" controls preload="none" playsinline poster="{m.get("poster", "")}"{wh(size)}{label}>'
                   f'<source src="{m["src"]}" type="video/mp4"></video>\n          {fig_pie(n, cap)}\n        </figure>')
        else:
            plot = m["type"] == "plot" or m.get("fit")
            enc = ' class="encaja"' if plot else ""
            lazy = ' fetchpriority="high"' if n == 1 else ' loading="lazy"'   # the plate's first image is its LCP
            cls = "lam-natural" if (plot or n > 1) else "lam-natural lam-natural--foto"
            if n > 1:
                cls = "fig " + cls
            fig = (f'<figure class="{cls}">\n      <a class="lam-marco" href="{m.get("full", m["src"])}" target="_blank" rel="noopener"{lupa_attrs(m.get("full", m["src"]), m["src"], m.get("orig"))}>'
                   + (mobile_picture if n == 1 else (lambda i, r: i))(f'<img{enc} src="{page_src(m["src"])}" alt="{alt}"{wh(img_size(page_src(m["src"])))}{lazy}>', m["src"])
                   + f'</a>\n      {fig_pie(n, cap)}\n    </figure>')
        if n == 1:
            main = fig.replace("<figure ", f'<figure data-vt="{o["slug"]}" ', 1)   # the plate's hero: atlas2.js pairs it with the thumbnail that opened it
        else:
            rest.append(fig)
    return main, rest


def phases_block(o, lang):
    ph = o.get("phases") or []
    if not ph:
        return ""
    def label(p):
        """«18:31 · totalidad» -> the time, and the note in its own span (V13: on a phone the note goes under the time, out of the row)."""
        t, sep, note = ((p.get("label") or {}).get(lang, p["time"])).partition(" · ")
        return esc(t) + (f'<span class="fase-nota"><span class="fase-sep">{esc(sep)}</span>{esc(note)}</span>' if sep else "")
    def vs(p):
        """R2·1 (G5): second of the timelapse where this phase's UTC time is reached; atlas/fases-video.js adds the button."""
        return f' data-video-s="{p["video_s"]}"' if p.get("video_s") is not None else ""
    items = "\n        ".join(
        f'<li{vs(p)}><a href="{p["src"]}" target="_blank" rel="noopener"{lupa_attrs(p["src"])}><span class="fase"><img src="{p["src"]}" alt="{T("El Sol a las", "The Sun at")(lang)} {p["time"]} UTC"'
        f'{wh(img_size(p["src"]))} loading="lazy">{RET}</span><span class="fell">{label(p)}</span></a></li>' for p in ph)
    aria = T("Ver en el vídeo desde las {t}", "Watch in the video from {t}")(lang)
    return (f'<div class="panel fases" data-ver="{esc(aria)}">\n      <span class="caps rotulo">{T("Las fases · hora UTC", "The phases · UTC time")(lang)}</span>\n'
            f'      <ol class="fases-l">\n        {items}\n      </ol>\n    </div>')


def pasa_block(o, obs, lang):
    """Previous / next plate by plate number (computed from the data, so a new observation slots in by itself)."""
    order = sorted(obs, key=lambda x: x["_n"])
    i = order.index(o)
    prev = order[i - 1] if i > 0 else None
    nxt = order[i + 1] if i + 1 < len(order) else None
    lam = o["_lam"]
    card = lambda x: lam_card(x, lang, "lam lam--fila", kind_attr=False, note=sky_note(o, x, lang), coords=False)
    # V6: the first / the latest plate have no neighbour on that side: nothing is printed there (no filler sentence)
    left = (f'<div>\n        <span class="caps rotulo">{T("Lámina anterior", "Previous plate")(lang)}</span>\n        '
            + card(prev) + '\n      </div>') if prev else ""
    right = (f'<div class="pasa-fin">\n        <span class="caps rotulo">{T("Lámina siguiente", "Next plate")(lang)}</span>\n        '
             + card(nxt) + '\n      </div>') if nxt else ""
    if not (left or right):
        return ""
    inner = "\n      ".join(x for x in (left, right) if x)
    return f'<nav class="pasa" aria-label="{T("Láminas vecinas", "Neighbouring plates")(lang)}">\n      {inner}\n    </nav>'


def title_h1(o, lang):
    """title_html, with the planet's designation kept on one line (prototype: <em class="gi nb">Qatar-1 b</em>)."""
    th = (o.get("title_html") or {}).get(lang) or esc(obs_title(o, lang))
    obj = esc(o.get("object") or "")
    if obj:
        th = th.replace(f'<em class="gi">{obj}</em>', f'<em class="gi nb">{obj}</em>', 1)
    return th


def build_obs_page(o, obs, lang):
    title = obs_title(o, lang)
    lam = T(f"Lám. {o['_lam']}", f"Pl. {o['_lam']}")(lang)
    kind_label = tr(KIND[o["kind"]], lang)
    sub = (o.get("subtitle") or {}).get(lang) or kind_label
    desc = (o.get("description") or {}).get(lang) or title
    ruta = (f'<nav class="ruta" aria-label="{T("Ruta", "Breadcrumb")(lang)}"><a class="miga" href="{fname("observaciones.html", lang)}">{BACK}'
            f'{T("Observaciones", "Observations")(lang)}</a><span aria-hidden="true">›</span>'
            f'<a class="miga" href="{fname("observaciones.html", lang)}#{ANCHOR[o["kind"]]}">{kind_label}</a></nav>')
    main_fig, more_figs = plate_figures(o, lang)
    modo = cielo_pagina.modo_de(ATLAS, o)               # Atlas III: how a deep-sky plate opens (tools/atlas3/cielo_pagina.py); None = as always
    if modo:
        main_fig = cielo_pagina.entrada(ATLAS, o, lang, modo, story_links(o, obs, lang))
    # left column: story (D4), notes, «made with», secondary figures — each only if there is something to say
    story = o.get("story") or {}
    paras = story.get(lang) or []
    col = []
    if paras and modo != "relato":                      # «relato»: the story is already in the steps
        links = story_links(o, obs, lang)
        col.append('<div class="prosa relato">\n          ' + "\n          ".join(story_para(p, lang, links) for p in paras) + "\n        </div>")
    notes = (o.get("notes") or {}).get(lang) or ""
    if notes:
        col.append(f'<div class="prosa notas">\n          <span class="caps rotulo">{T("Notas", "Notes")(lang)}</span>\n          {notes}\n        </div>')
    tool = o.get("made_with")
    if tool:
        col.append(f'<p class="nota"><span class="fell">{T("Hecho con", "Made with")(lang)}</span><span><b>{tool["name"]}</b> · '
                   f'{(tool.get("desc") or {}).get(lang, "")}</span></p>')
    col += more_figs
    col_html = ('<div class="col">\n        ' + "\n        ".join(col) + "\n      </div>\n      ") if col else ""
    facts = list((o.get("facts_display") or {}).get(lang) or (o.get("facts_display") or {}).get("es") or [])
    if o.get("coords") and facts:       # the coordinates, said once, right under the object (the orla and the cards only point at them)
        star = o["kind"] == "transit"           # a transit's coordinates are its host star's
        facts.insert(1, (T("Coordenadas J2000 de la estrella", "Host star coordinates J2000")(lang) if star
                         else T("Coordenadas J2000", "Coordinates J2000")(lang), coord_line(o)))
    ficha = "\n          ".join(f"<div><dt>{esc(k)}</dt><dd>{esc(v)}</dd></div>" for k, v in facts if v)
    downloads = "\n          ".join(
        f'<li><a href="{d["src"]}" download>{esc(d["label"][lang])}<span>{esc(d["fmt"])} ↓</span></a></li>' for d in o.get("downloads", []))
    downloads = (f'\n        <span class="caps">{T("Descargas", "Downloads")(lang)}</span>\n        <ul class="cats">\n          {downloads}\n        </ul>'
                 if downloads else "")
    refs = refs_block(story, lang) if paras else ""
    body = f"""
<div class="wrap">
  <div class="pag-cab">
    <div class="pag-tx">
      {ruta}
      {cartela(f"Tabula II <i>·</i> {lam}", esc(sub))}
      <h1 class="tit-1">{title_h1(o, lang)}</h1>
      <p class="entradilla">{esc(desc)}</p>
    </div>
  </div>
</div>
{FILETE}

<section class="sec">
  <div class="wrap">
    {main_fig}
    {phases_block(o, lang)}
    <div class="duo det">
      {col_html}<div class="panel">
        <span class="caps">{T("Ficha técnica", "Technical details")(lang)}</span>
        <dl class="ficha">
          {ficha}
        </dl>{downloads}
      </div>
      {refs}
    </div>
  </div>
</section>

<section class="sec sec--pegada">
  <div class="wrap">
    {pasa_block(o, obs, lang)}
  </div>
</section>
"""
    if modo:                                          # one box round header + figure + text: pieza-cielo.css lays it out on wide screens
        first, sep, rest = body.partition('<section class="sec sec--pegada">')
        body = f'\n<div class="cielo-lam">{first}</div>\n{sep}{rest}'
    body = re.sub(r"\n[ \t]*(?=\n)", "", body)        # blocks a plate does not have leave no blank lines
    og = o.get("og") or obs_thumb(o)
    lupa = f'  <script src="atlas/lupa.js?v={LUPA_V}" defer></script>'      # plate lupa (G4): only on the plate pages
    lupa += f'\n  <script src="atlas/notas.js?v={NOTAS_V}" defer></script>'      # notes on the fly (G9): the story's [n] calls open their reference
    if any(p.get("video_s") is not None for p in o.get("phases") or []):      # R2·1 (G5): each phase jumps to its second of the video
        lupa += f'\n  <script src="atlas/fases-video.js?v={A2_ASSET_V}" defer></script>'
    meta = (o.get("meta_description") or {}).get(lang) or desc          # <meta description> <= 160; `description` is also the visible entradilla
    head, attrs = "", main_attrs(o)
    if modo:
        head, modo_js = cielo_pagina.recursos(ATLAS, modo)
        lupa, attrs = lupa + modo_js, f' class="cielo cielo--{modo}"' + attrs
    return page(lang, obs_page(o), f"{title} · CabraSpace", meta, body, og_image=og, extra_head=head, extra_js=lupa, interior="a2", main_extra=attrs)


# ---------------------------------------------------------------- 404 (D1 / C4, 2-XII-2026)
def build_404():
    """404.html, which GitHub Pages serves for any missing path (also nested ones: sync_nav.py makes its links root-absolute).
    There is only one 404 per site, so it picks ONE language (V11, 2-XII-2026): Spanish by default and with no JS; English when the
    requested URL is on the English side (/en…, …en.html, …-en.html) or, if the URL says nothing, when navigator.language is not «es».
    The EN copy sits in an inert <template> (so the document has one h1); an inline script swaps it in while parsing. The head script flips <html data-l>, and also swaps the header / footer labels
    (the same strings sync_nav.py uses) and points their links at the EN twins. The body has a single way out: the home page."""
    import sync_nav
    pares = {}
    for k, v in sync_nav.TEXT["es"].items():
        w = sync_nav.TEXT["en"][k]
        if isinstance(v, dict):
            pares.update({v[x]: w[x] for x in v})
        elif k != "home":
            pares[v] = w
    pares["Contemplar el cielo."], pares[sync_nav.SIGN_DEFAULT[1]["es"][1]] = sync_nav.SIGN_DEFAULT[1]["en"][0], sync_nav.SIGN_DEFAULT[1]["en"][1]
    pares["Pie de página"] = sync_nav.TEXT["en"]["foot_nav"]
    es_en = json.dumps(pares, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")   # inside <script> (R11)
    head = r"""
  <meta name="robots" content="noindex">
  <script>
  (function () {
    var p = location.pathname, en;
    if (/^\/en(\/|$)/i.test(p) || /(^|\/)en\.html$/i.test(p) || /-en\.html$/i.test(p)) en = true;
    else en = /^en\b/i.test(navigator.language || 'es');   // only an English browser: a Catalan visitor on a Spanish URL stays in Spanish (V4)
    if (!en) return;
    var d = document.documentElement, M = %s;
    d.lang = 'en'; d.setAttribute('data-l', 'en');
    document.addEventListener('DOMContentLoaded', function () {
      document.title = 'Misplaced folio \u00b7 CabraSpace';
      var raiz = document.querySelectorAll('header.cab, footer.pie');
      Array.prototype.forEach.call(raiz, function (r) {
        var w = document.createTreeWalker(r, NodeFilter.SHOW_TEXT), n, t;
        while ((n = w.nextNode())) { t = n.nodeValue.trim(); if (M[t]) n.nodeValue = n.nodeValue.replace(t, M[t]); }
        Array.prototype.forEach.call(r.querySelectorAll('[aria-label],[data-open],[data-close]'), function (e) {
          ['aria-label', 'data-open', 'data-close'].forEach(function (a) { var v = e.getAttribute(a); if (v && M[v]) e.setAttribute(a, M[v]); });
        });
        Array.prototype.forEach.call(r.querySelectorAll('a[href^="/"]:not([hreflang])'), function (a) {
          var h = a.getAttribute('href');
          a.setAttribute('href', h === '/index.html' ? '/en.html' : h.replace(/\.html$/, '-en.html'));
        });
        Array.prototype.forEach.call(r.querySelectorAll('.cab-lang a'), function (a) {
          if (a.getAttribute('hreflang') === 'en') a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current');
        });
      });
    });
  })();
  </script>""" % es_en
    body = f"""
<div class="wrap">
  <div class="pag-cab">
    <div class="pag-tx" id="tx404">
      <p class="cartela cartela--l26">Tabula Ø<span class="cartela-l"> <i>·</i> <span id="t404a">Folio extraviado</span></span></p>
      <h1 class="tit-1"><span id="t404b">Esta lámina no está</span> <em class="gi" id="t404c">en el cuaderno</em>.</h1>
      <a class="btn-linea" id="t404d" href="index.html"><span id="t404e">Volver a la portada</span>{ARROW}</a>
    </div>
    <script>/* E (2-XII-2026): ONE h1 in the file and in the document; on the English side its words are swapped while parsing (no flash) */
    if (document.documentElement.getAttribute('data-l') === 'en') {{
      var T404 = {{ t404a: 'Misplaced folio', t404b: 'This plate is not', t404c: 'in the notebook', t404e: 'Back to the home page' }};
      for (var k in T404) document.getElementById(k).textContent = T404[k];
      document.getElementById('tx404').setAttribute('lang', 'en'); document.getElementById('t404d').setAttribute('href', '/en.html');   // root-absolute: the 404 also answers nested paths
    }}</script>
    <div class="pag-grab"><span class="grab grab-octante" aria-hidden="true"></span></div>
  </div>
</div>
{FILETE}
"""
    return page("es", "404.html", "Folio extraviado · CabraSpace",
                "Esta lámina no está en el cuaderno: la página que buscas no existe o ha cambiado de sitio.",
                body, extra_head=head, interior="a2")


# ---------------------------------------------------------------- main
def write(name, text):
    with open(os.path.join(ROOT, name), "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def main():
    obs = load_obs()
    n = 0
    for lang in LANGS:
        write(fname("index.html", lang), build_home(lang, obs))
        write(fname("observaciones.html", lang), build_observaciones(lang, obs))
        write(fname("herramientas.html", lang), build_herramientas(lang))
        write(fname("programas.html", lang), build_programas_redirect(lang))
        write(fname("bitacora.html", lang), build_bitacora(lang))
        write(fname(SCRIPTS_INDEX, lang), build_scripts_index(lang))
        for k, sc in enumerate(SCRIPTS):
            write(fname(sc["page"], lang), build_script_page(k, sc, lang))
        n += 6 + len(SCRIPTS)
        for o in obs:
            write(fname(obs_page(o), lang), build_obs_page(o, obs, lang))
            n += 1
    write("404.html", build_404())
    n += 1
    print(f"build_atlas: {n} páginas escritas ({len(obs)} observaciones).")


if __name__ == "__main__":
    main()
