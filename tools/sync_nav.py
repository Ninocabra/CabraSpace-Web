"""
Fuente única del MARCO (estilo Atlas II) de TODAS las páginas: hoja con orla, cabecera con su cajón
móvil y pie. Desde F2 de la migración (12-11-2026).

Qué hace en cada *.html de la raíz (idempotente: re-ejecutar no cambia nada):
  - <head>: asegura, en este orden, las hojas propias de la página (index.css…)  ·  [capa EXTRA_CSS]?v=  ·  fuente
    IM Fell English  ·  atlas/atlas2-marco.css?v=  (la última: el marco gana a index.css solo en lo suyo; ver la
    cabecera de atlas/atlas2-marco.css, «CONVIVENCIA»).
    Páginas con INTERIOR Atlas II (desde F3: las que enlazan atlas/atlas2.css, hoy las que genera
    build_atlas.py y las 20 a mano): el orden es fuente IM Fell English · atlas2-marco.css?v= · atlas2.css?v=
    (el interior, después del marco) · capa EXTRA_CSS (tools-base.css + tools.css / astroforecast.css).
    atlas/atlas.css se RETIRÓ el 14-11-2026 (limpieza-1114): sus reglas vivas están ahora al final de index.css, y un
    enlace suelto a atlas.css se quita. index.css lleva el mismo ?v= que el resto (VERSION).
  - Sustituye el <header id="navbar">…</header> por la cabecera Atlas II (ES o EN). El cajón móvil
    (#atlas-drawer) va DENTRO de la cabecera; el cajón viejo <div class="ad" id="atlas-drawer"> se quita.
  - Quita el antiguo <div class="mobile-menu-overlay">.
  - Sustituye el primer <footer>…</footer> por el pie Atlas II (las páginas sin pie lo reciben si están en
    WITH_FOOTER).
  - Envuelve cabecera · contenido · pie en <div class="hoja" data-marco><div class="hoja-in"> … </div></div>
    (de justo antes de <header id="navbar"> a justo después del pie). El interior no se toca.
  - Índice de materias (Atlas III, atlas/leeme-buscador.md): la lupa de la cabecera, su línea en el cajón, y su hoja y su script en
    todas las páginas (atlas/pieza-buscador.css y .js).
  - Cambia <script src="mobile-menu.js"> / atlas/atlas.js / atlas/atlas2.js por UN <script src="atlas/atlas2.js?v=...">.

Salto al contenido (D1, 2-XII-2026): el primer elemento enfocable de cada página es «Saltar al contenido», dentro de la
cabecera; apunta al <main id="contenido"> (a un <main> sin id se lo pone este fichero; con tabindex="-1" para que el foco
pase de verdad). Visible solo con foco (atlas2-marco.css §4).
404.html (D1): la genera build_atlas.py y GitHub Pages la sirve en cualquier ruta que no exista, también anidada
(/a/b/c), así que aquí sus enlaces relativos se pasan a absolutos desde la raíz (rootify) y el conmutador ES/EN
apunta a las dos portadas (no tiene gemela).

La sección actual (aria-current) se escribe aquí, por el nombre del fichero (SECTIONS), no en JavaScript.
El conmutador ES/EN apunta a la gemela de cada página (twin_of); si la gemela no existe, se avisa.
Menú simple (decisión D7 de Nino): la cabecera ya no lleva «Lo último», así que una observación nueva
ya no reescribe todas las páginas. Numeración D2: I Herramientas · II Observaciones · III Bitácora · IV Scripts PixInsight (Programas se retiró:
«Próximamente» vive en Herramientas, R2·3; Scripts PixInsight entró el 13-12-2026 como sección propia: lo que se instala en PixInsight
no cabe en «Herramientas web · sin instalar»; su índice es cabrascripts.html, desde el 17-12-2026 el catálogo, y cada script tiene
su página: fielddepth3d.html, stellarchemistry.html, stellarpopulations.html).

Para cambiar el menú o el pie: edita las plantillas de aquí y ejecuta, desde la raíz del repo:
    python tools/sync_nav.py
Orden de la cadena: build_atlas.py → (build_workflow_en.py) → sync_nav.py → seo_inject.py
"""
import glob
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERSION = "20261220b"
TWIN_OVERRIDES = {"index.html": "en.html", "en.html": "index.html"}
SKIP = {"pi-workflow.html", "pi-workflow-en.html", "programas.html", "programas-en.html"}   # redirecciones sin cabecera
SKIP_PREFIX = ("borrador-",)                                 # borradores de diseño
ERROR_PAGES = {"404.html"}                                   # served by GitHub Pages at ANY missing path: root-absolute links
# Capas de estilo propias de las 5 herramientas y de los 5 catálogos, en este orden. Desde F5 (cabecera Atlas II) van
# DESPUÉS de atlas2.css: tools-base.css (convivencia: devuelve al interior lo que la base de atlas2.css le cambia) y, en las
# herramientas, su capa propia. Los catálogos (F5b) solo llevan tools-base.css.
EXTRA_CSS = {
    "cabraspace-imaging-workflow": ["atlas/tools-base.css", "atlas/tools.css"], "autoghs": ["atlas/tools-base.css", "atlas/tools.css"],
    "pixelmath": ["atlas/tools-base.css", "atlas/tools.css"], "contaminacion-mapa": ["atlas/tools-base.css", "atlas/tools.css"],
    "astroforecast": ["atlas/tools-base.css", "atlas/astroforecast.css"],
    "equipamiento": ["atlas/tools-base.css"], "novedades": ["atlas/tools-base.css"], "cursos-youtube": ["atlas/tools-base.css"],
    "divulgacion-coffeebreak": ["atlas/tools-base.css"], "contaminacion": ["atlas/tools-base.css"],
}
# no tenían pie; lo reciben (el marco de F2 lo lleva en todas las páginas)
WITH_FOOTER = {"astroforecast.html", "astroforecast-en.html", "contaminacion-mapa.html", "contaminacion-mapa-en.html"}

MARKER = "<!-- NAV-AUTO: cabecera, cajón y pie generados por tools/sync_nav.py; editar ahí y re-ejecutar -->"
FONT_HREF = "https://fonts.googleapis.com/css2?family=IM+Fell+English:ital@0;1&display=swap"   # orla y cita del pie

# Section of each page, from its file name (ES name; the -en twin follows). The first match wins.
# cielo-* are observations too (Atlas I missed them: atlas/atlas.js:8).
SECTIONS = [
    ("herr", ("herramientas", "cabraspace-imaging-workflow", "pi-workflow", "astroforecast", "autoghs",
              "contaminacion-mapa", "contaminacion.html", "pixelmath")),   # F5 (D): las guías cuelgan del mapa, en Herramientas
    ("obs", ("observaciones", "eclipse-", "transito-", "cielo-")),
    ("bit", ("bitacora", "novedades", "equipamiento", "cursos-youtube", "divulgacion-")),
    ("scr", ("cabrascripts", "fielddepth3d", "stellarchemistry", "stellarpopulations")),   # 13-12-2026: sección propia; cada script nuevo (su página) se añade aquí
]
SECTION_INDEX = {"herr": "herramientas.html", "obs": "observaciones.html", "bit": "bitacora.html", "scr": "cabrascripts.html"}

ICON = {
    "grid": '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3.5" y="3.5" width="7" height="7" rx="3.5"></rect><rect x="13.5" y="3.5" width="7" height="7" rx="3.5"></rect><rect x="3.5" y="13.5" width="7" height="7" rx="3.5"></rect><rect x="13.5" y="13.5" width="7" height="7" rx="3.5"></rect></svg>',
    "moon": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"></path></svg>',
    "lupa": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"></circle><path d="M15.5 15.5 21 21"></path></svg>',
    "menu": '<svg class="i-menu" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"></path></svg>'
            '<svg class="i-cerrar" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"></path></svg>',
}
# filtro de las fotos en modo noche (atlas2-marco.css §6): luminancia -> solo canal rojo
NIGHT_FILTER = ('<svg class="cab-filtros" width="0" height="0" aria-hidden="true" focusable="false">'
                '<filter id="cb-noche" color-interpolation-filters="sRGB"><feColorMatrix type="matrix" '
                'values="0.17 0.57 0.06 0 0  0.008 0.028 0.003 0 0  0 0 0 0 0  0 0 0 1 0"></feColorMatrix></filter></svg>')

# Everything that differs between languages. Links are ES file names; EN twins are derived.
TEXT = {
    "es": {
        "home": "index.html", "obs": "Observaciones", "bit": "Bitácora", "scr": "Scripts PixInsight",
        "herr": "Herramientas web", "night": "Modo noche", "open": "Abrir menú", "close": "Cerrar menú",
        "home_label": "CabraSpace, inicio", "main_nav": "Principal", "drawer_nav": "Secciones", "foot_nav": "Pie de página",
        "lang_nav": "Idioma", "search": "Buscar", "search_label": "Buscar en toda la web", "search_sub": "En toda la web", "skip": "Saltar al contenido",
        # cajón: I Herramientas · II Observaciones · III Bitácora · IV Scripts PixInsight (D2; Programas pasó a «Próximamente» en Herramientas, R2·3)
        "drawer_sub": {"herr": "Úsalas ahora · sin instalar", "obs": "Fotografía · Medidas", "bit": "Novedades",
                       "scr": "Para instalar en PixInsight"},
        "youtube": "YouTube · @CabraSpace", "contact": "Contacto",
    },
    "en": {
        "home": "en.html", "obs": "Observations", "bit": "Logbook", "scr": "PixInsight scripts",
        "herr": "Web tools", "night": "Night mode", "open": "Open menu", "close": "Close menu",
        "home_label": "CabraSpace, home", "main_nav": "Main", "drawer_nav": "Sections", "foot_nav": "Footer",
        "lang_nav": "Language", "search": "Search", "search_label": "Search the whole site", "search_sub": "The whole site", "skip": "Skip to content",
        "drawer_sub": {"herr": "Use them now · nothing to install", "obs": "Photography · Measurements", "bit": "News",
                       "scr": "To install in PixInsight"},
        "youtube": "YouTube · @CabraSpace", "contact": "Contact",
    },
}
NUMBERED = [("I.", "herr"), ("II.", "obs"), ("III.", "bit"), ("IV.", "scr")]   # D2; IV = Tabula IV de cabrascripts.html


def lang_of(f):
    return "en" if (f == "en.html" or f.endswith("-en.html")) else "es"


def twin_of(f):
    if f in TWIN_OVERRIDES:
        return TWIN_OVERRIDES[f]
    if f.endswith("-en.html"):
        return f[:-len("-en.html")] + ".html"
    return f[:-len(".html")] + "-en.html"


def L(href, lang):
    """Localise an ES link (keeps #anchors)."""
    if lang == "es" or href.startswith(("http", "mailto:", "#")):
        return href
    page, _, anchor = href.partition("#")
    page = twin_of(page) if page else page
    return page + ("#" + anchor if anchor else "")


def es_name(fname):
    return fname if lang_of(fname) == "es" else twin_of(fname)


def section_of(fname):
    f = es_name(fname)
    for key, prefixes in SECTIONS:
        for p in prefixes:
            if (p.endswith(".html") and f == p) or (not p.endswith(".html") and f.startswith(p)):
                return key
    return None


def current(fname, key):
    """aria-current for a link to section `key` from page `fname`: page (the index), true (a subpage) or nothing."""
    sec = section_of(fname)
    if sec != key:
        return ""
    return ' aria-current="page"' if es_name(fname) == SECTION_INDEX[key] else ' aria-current="true"'


def lang_links(fname):
    lang = lang_of(fname)
    es_file = fname if lang == "es" else twin_of(fname)
    en_file = fname if lang == "en" else twin_of(fname)
    if fname in ERROR_PAGES:                       # a 404 has no twin: ES and EN lead to the two home pages
        es_file, en_file = "index.html", "en.html"
    for f in (es_file, en_file):
        if not os.path.exists(os.path.join(ROOT, f)):
            print(f"  AVISO: {fname}: su gemela {f} no existe; el conmutador ES/EN apuntará a un 404")
    on = ' aria-current="true"'
    return (f'<span class="cab-lang" role="group" aria-label="{TEXT[lang]["lang_nav"]}">'
            f'<a href="{es_file}" lang="es" hreflang="es"{on if lang == "es" else ""}>ES</a><span aria-hidden="true">·</span>'
            f'<a href="{en_file}" lang="en" hreflang="en"{on if lang == "en" else ""}>EN</a></span>')


def header(fname):
    lang = lang_of(fname)
    t = TEXT[lang]
    ln = lang_links(fname)
    nav = "".join(f'<a href="{L(SECTION_INDEX[k], lang)}" class="cab-l"{current(fname, k)}>{t[k]}</a>'
                  for k in ("obs", "bit", "scr"))                                # D7: menú simple; Scripts junto a «Herramientas web»
    drawer = "".join(f'<a href="{L(SECTION_INDEX[k], lang)}" class="cab-cl"{current(fname, k)}><i>{n}</i>'
                     f'<b>{t[k]}</b><small>{t["drawer_sub"][k]}</small></a>' for n, k in NUMBERED)
    return (
        f'<header id="navbar" class="cab">\n    {MARKER}\n'
        f'    <a class="cab-salto" href="#contenido">{t["skip"]}</a>\n'
        f'    {NIGHT_FILTER}\n'
        f'    <div class="cab-bar">\n'
        f'      <a href="{t["home"]}" class="cab-logo" aria-label="{t["home_label"]}"><img src="atlas/img/logo-gold.png" alt="" width="30" height="36"><span>CabraSpace</span></a>\n'
        f'      <nav class="cab-nav" aria-label="{t["main_nav"]}">{nav}</nav>\n'
        f'      <div class="cab-r">\n'
        f'        <a href="{L("herramientas.html", lang)}" class="cab-hw" aria-label="{t["herr"]}"{current(fname, "herr")}>{ICON["grid"]}<span>{t["herr"]}</span></a>\n'
        f'        <button class="ic cab-buscar" type="button" aria-label="{t["search_label"]}" aria-haspopup="dialog" aria-keyshortcuts="/">{ICON["lupa"]}</button>\n'
        f'        <button class="ic cab-noche" type="button" aria-label="{t["night"]}" aria-pressed="false">{ICON["moon"]}</button>\n'
        f'        {ln}\n'
        f'        <button class="ic cab-burger" type="button" aria-label="{t["open"]}" data-open="{t["open"]}" data-close="{t["close"]}" aria-controls="atlas-drawer" aria-expanded="false">{ICON["menu"]}</button>\n'
        f'      </div>\n'
        f'    </div>\n'
        f'    <div class="cab-cajon" id="atlas-drawer" hidden>\n'
        f'      <button class="cab-cl cab-buscar" type="button" aria-haspopup="dialog"><i>{ICON["lupa"]}</i><b>{t["search"]}</b><small>{t["search_sub"]}</small></button>\n'
        f'      <nav aria-label="{t["drawer_nav"]}">{drawer}</nav>\n'
        f'      <div class="cab-cajon-pie">{ln}</div>\n'
        f'    </div>\n'
        f'    <div class="filete" aria-hidden="true"></div>\n'
        f'  </header>')


# Latin sign-off at the foot of each page, the same in ES and EN, with its translation and source in the
# page's language (Nino, 25-09-2026). Page -> (latin, {lang: (translation, source)}).
# Translations are quoted verbatim from published editions (checked 25-09-2026 on Bible Gateway,
# Wikisource, theoi.com and Project Gutenberg); the source line names the translator.
SIGNS = {
    "index.html": ("Et lux in tenebris lucet, et tenebrae eam non comprehenderunt.", {
        "es": ("Y la luz en las tinieblas resplandece; mas las tinieblas no la comprendieron.",
               "Evangelio de Juan 1, 5 · Reina-Valera, 1909"),
        "en": ("And the light shineth in darkness; and the darkness comprehended it not.",
               "Gospel of John 1:5 · King James Version, 1611")}),
    "bitacora.html": ("Sic itur ad astra.", {
        "es": ("¡Sigue! ¡ése es de los astros el camino!",
               "Virgilio · Eneida IX, 641 · trad. Miguel Antonio Caro"),
        "en": ("This is the Way to Heav'n.", "Virgil · Aeneid IX, 641 · tr. John Dryden, 1697")}),
}
SIGN_DEFAULT = ("Caelum videre.", {
    "es": ("Contemplar el cielo.", "Ovidio · Metamorfosis I, 85 · trad. Francisco Crivell, 1805"),
    "en": ("To behold the skies.", "Ovid · Metamorphoses I, 85 · tr. Brookes More, 1922")})


def footer(fname):
    lang = lang_of(fname)
    t = TEXT[lang]
    sign, tr = SIGNS.get(es_name(fname), SIGN_DEFAULT)
    trans, source = tr[lang]
    links = "".join(f'<a href="{L(SECTION_INDEX[k], lang)}"{current(fname, k)}>{t[k]}</a>' for _, k in NUMBERED)   # orden D2
    return (
        f'<footer class="pie">\n'
        f'    <div class="filete" aria-hidden="true"></div>\n'
        f'    <div class="pie-in">\n'
        f'      <div class="pie-g">\n'
        f'        <figure><blockquote class="pie-cita" lang="la">{sign}</blockquote>'
        f'<figcaption><p class="pie-tr">{trans}</p><span class="caps pie-src">{source}</span></figcaption></figure>\n'
        f'        <div class="pie-enl"><a class="btn-linea" href="https://www.youtube.com/@CabraSpace" target="_blank" rel="noopener noreferrer">{t["youtube"]}</a>'
        f'<a class="btn-linea" href="mailto:info@cabraspace.com">{t["contact"]}</a></div>\n'
        f'      </div>\n'
        f'      <div class="pie-base"><span class="pie-marca"><img src="atlas/img/logo-gold.png" alt="" width="22" height="26"><span class="caps">CabraSpace · MMXXVI</span></span>'
        f'<nav class="pie-nav" aria-label="{t["foot_nav"]}">{links}</nav></div>\n'
        f'    </div>\n'
        f'  </footer>')


FONT_LINK = f'<link rel="stylesheet" href="{FONT_HREF}">'
MARCO_LINK = (f'<link rel="stylesheet" href="atlas/atlas2-marco.css?v={VERSION}">'
              f'\n  <link rel="stylesheet" href="atlas/pieza-buscador.css?v={VERSION}">')     # Atlas III: the subject index opens from every page
JS_TAG = (f'<script src="atlas/atlas2.js?v={VERSION}"></script>'
          f'\n  <script src="atlas/pieza-buscador.js?v={VERSION}" defer></script>')
HOJA_OPEN = '<div class="hoja" data-marco><div class="hoja-in">'
HOJA_CLOSE = '</div></div><!-- /hoja -->'
header_re = re.compile(r'<header id="navbar"[^>]*>.*?</header>', re.S)
drawer_re = re.compile(r'\s*<div class="ad" id="atlas-drawer" hidden>.*?\n  </div></div>', re.S)   # cajón de Atlas I
overlay_re = re.compile(r'\s*<div class="mobile-menu-overlay"[^>]*>\s*</div>', re.S)
footer_re = re.compile(r'<footer\b[^>]*>.*?</footer>', re.S)
# atlas/atlas.css was retired on 14-11-2026 (limpieza-1114); css_re only removes a stale link (and its line)
css_re = re.compile(r'[ \t]*<link rel="stylesheet" href="atlas/atlas\.css[^"]*">[ \t]*\r?\n?')
idx_re = re.compile(r'(<link rel="stylesheet" href="index\.css)(?:\?v=[^"]*)?(">)')
A2_LINK = f'<link rel="stylesheet" href="atlas/atlas2.css?v={VERSION}">'
a2_re = re.compile(r'<link rel="stylesheet" href="atlas/atlas2\.css[^"]*">')       # interior Atlas II (F3)
marco_re = re.compile(r'[ \t]*<link rel="stylesheet" href="(?:atlas/atlas2-marco\.css[^"]*|atlas/pieza-buscador\.css[^"]*|' + re.escape(FONT_HREF) + r')">[ \t]*\r?\n?')
js_re = re.compile(r'<script src="(?:mobile-menu\.js|atlas/atlas2?\.js|atlas/pieza-buscador\.js)[^"]*"(?: defer)?></script>')
hoja_open_re = re.compile(re.escape(HOJA_OPEN) + r'\s*')
hoja_close_re = re.compile(r'\s*' + re.escape(HOJA_CLOSE))


main_re = re.compile(r'<main\b([^>]*)>')
root_re = re.compile(r'(\s(?:href|src))="(?![a-zA-Z][a-zA-Z0-9+.-]*:|//|/|#)([^"]*)"')      # relative URL -> /URL
unroot_re = re.compile(r'(\s(?:href|src))="/(?!/)([^"]*)"')                                 # /URL -> relative (to re-run)


def main_id(m):
    """<main> gets id="contenido" (target of the skip link) and tabindex="-1" (so focus really moves there)."""
    attrs = m.group(1)
    if re.search(r'\sid=', attrs):          # it already has its own id: the skip link is pointed at it (skip_target)
        return m.group(0) if re.search(r'\stabindex=', attrs) else f'<main{attrs} tabindex="-1">'
    return f'<main id="contenido" tabindex="-1"{attrs}>'


skip_re = re.compile(r'[ \t]*<a class="cab-salto" href="#[^"]*">[^<]*</a>[ \t]*\r?\n?')


def skip_target(txt):
    """The skip link must point at something that exists (R14): the id of the page's <main>; with no <main>, it goes away."""
    m = main_re.search(txt)
    mid = re.search(r'\sid="([^"]+)"', m.group(1)) if m else None
    if not mid:
        return skip_re.sub("", txt, count=1)
    return re.sub(r'(<a class="cab-salto" href=")#[^"]*(">)', lambda s: f'{s.group(1)}#{mid.group(1)}{s.group(2)}', txt, count=1)


def process(fname, txt):
    if not header_re.search(txt):
        return None
    if fname in ERROR_PAGES:
        txt = unroot_re.sub(r'\1="\2"', txt)
    # previous frame wrapper (re-run)
    txt = hoja_open_re.sub("", txt)
    txt = hoja_close_re.sub("", txt)
    if a2_re.search(txt):
        # page with the Atlas II interior (F3): font, marco, atlas2.css (the interior, after the marco); no atlas.css
        txt = a2_re.sub(A2_LINK, txt)
        txt = marco_re.sub("", txt)
        block = FONT_LINK + "\n  " + MARCO_LINK + "\n  " + A2_LINK
        # F5: the hand-made tool pages with Atlas II header keep their EXTRA_CSS layer, which must come AFTER atlas2.css
        # (it restores the tool interior over atlas2's base). The link keeps ?v=VERSION. Pages without it (F3/F4) are
        # untouched. atlas.css was retired on 14-11-2026 (limpieza-1114): a stale link is removed.
        txt = css_re.sub("", txt)
        base = fname[:-len("-en.html")] if fname.endswith("-en.html") else fname[:-len(".html")]
        for extra in EXTRA_CSS.get(base, []):
            txt = re.sub(r'\s*<link rel="stylesheet" href="' + re.escape(extra) + r'[^"]*">', "", txt)
            block += "\n  " + f'<link rel="stylesheet" href="{extra}?v={VERSION}">'
        txt = txt.replace(A2_LINK, block, 1)
    else:
        # stylesheets: the page's own sheets (index.css…), [extra layer], font, marco (last). atlas.css retired (see above)
        txt = css_re.sub("", txt)
        txt = marco_re.sub("", txt)
        base = fname[:-len("-en.html")] if fname.endswith("-en.html") else fname[:-len(".html")]
        for extra in EXTRA_CSS.get(base, []):
            txt = re.sub(r'\s*<link rel="stylesheet" href="' + re.escape(extra) + r'[^"]*">', "", txt)
        tail = "".join("\n  " + f'<link rel="stylesheet" href="{extra}?v={VERSION}">' for extra in EXTRA_CSS.get(base, []))
        tail += "\n  " + FONT_LINK + "\n  " + MARCO_LINK
        local_links = list(re.finditer(r'<link rel="stylesheet" href="(?!https?:)[^"]*">', txt))
        if local_links:
            e = local_links[-1].end()
            txt = txt[:e] + tail + txt[e:]
        else:
            txt = txt.replace("</head>", tail.lstrip() + "\n</head>", 1)
    # index.css (the legacy interior sheet) takes the same ?v= as the managed sheets, so a change reaches cached visitors
    txt = idx_re.sub(r'\1?v=' + VERSION + r'\2', txt)
    # header (with its drawer inside)
    txt = drawer_re.sub("", txt)
    txt = overlay_re.sub("", txt)
    txt = header_re.sub(lambda m: header(fname), txt, count=1)
    # footer
    if footer_re.search(txt):
        txt = footer_re.sub(lambda m: footer(fname), txt, count=1)
    elif fname in WITH_FOOTER:
        txt = txt.replace("</body>", f"  {footer(fname)}\n</body>", 1)
    # sheet: from the header to the end of the footer (or </body> if a page has no footer)
    h = txt.index('<header id="navbar"')
    txt = txt[:h] + HOJA_OPEN + "\n  " + txt[h:]
    m = footer_re.search(txt, h)
    end = m.end() if m else txt.rindex("</body>")
    txt = txt[:end] + "\n  " + HOJA_CLOSE + txt[end:] if m else txt[:end] + HOJA_CLOSE + "\n" + txt[end:]
    # script
    txt = re.sub(r'[ \t]*' + js_re.pattern + r'[ \t]*\r?\n?', "", txt)
    txt = txt.replace("</body>", f"  {JS_TAG}\n</body>", 1)
    txt = main_re.sub(main_id, txt, count=1)
    txt = skip_target(txt)
    if fname in ERROR_PAGES:
        txt = root_re.sub(r'\1="/\2"', txt)
    return txt


def main():
    changed = skipped = 0
    for path in sorted(glob.glob(os.path.join(ROOT, "*.html"))):
        fname = os.path.basename(path)
        if fname in SKIP or fname.startswith(SKIP_PREFIX):
            continue
        txt = open(path, encoding="utf-8", errors="replace").read()
        new = process(fname, txt)
        if new is None:
            print(f"  (sin <header id=navbar>, omitido) {fname}")
            skipped += 1
            continue
        if new != txt:
            open(path, "w", encoding="utf-8", newline="").write(new)
            changed += 1
    print(f"Marco sincronizado: {changed} páginas actualizadas, {skipped} omitidas.")


if __name__ == "__main__":
    main()
