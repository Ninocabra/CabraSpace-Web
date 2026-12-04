"""
Inyecta etiquetas SEO sociales/idiomáticas en el <head> de todas las páginas y regenera
sitemap.xml + robots.txt. Idempotente: re-ejecutar no duplica (salta si ya hay canonical).

Añade por página: canonical, hreflang ES/EN/x-default, Open Graph y Twitter Card.
Uso:  python tools/seo_inject.py     (desde la raíz del repo)
"""
import os
import re
import glob
import html
import json

SITE = "https://cabraspace.com"
DEFAULT_OG_IMAGE = f"{SITE}/logo.png"
# Social card of the section pages (1200 x 630, img/og/<section>-<lang>.jpg, made by tools/og_cards.py). A page that sets its
# own <meta name="cabra:og-image"> (the plates: their photograph) keeps it; the rest still use the logo.
OG_CARDS = {"index.html": "portada", "herramientas.html": "herramientas", "observaciones.html": "observaciones",
            "bitacora.html": "bitacora"}      # by the ES name; the EN twin follows
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Pares ES <-> EN. index.html es el único cuyo gemelo no sigue el patrón "-en".
TWIN_OVERRIDES = {"index.html": "en.html", "en.html": "index.html"}


def twin_of(fname):
    if fname in TWIN_OVERRIDES:
        return TWIN_OVERRIDES[fname]
    if fname.endswith("-en.html"):
        return fname[:-len("-en.html")] + ".html"
    return fname[:-len(".html")] + "-en.html"


def url_for(fname):
    # index.html -> URL raíz (la que la gente enlaza); el resto, su nombre de fichero.
    if fname == "index.html":
        return f"{SITE}/"
    return f"{SITE}/{fname}"


def lang_of(fname):
    return "en" if (fname == "en.html" or fname.endswith("-en.html")) else "es"


def extract(txt, pattern):
    m = re.search(pattern, txt, re.S)
    return m.group(1).strip() if m else ""


def build_block(fname):
    """Construye el bloque SEO para una página, resolviendo su gemelo de idioma."""
    path = os.path.join(ROOT, fname)
    txt = open(path, encoding="utf-8", errors="replace").read()
    title = extract(txt, r"<title>(.*?)</title>")
    desc = extract(txt, r'<meta name="description" content="([^"]*)"')
    og_image = extract(txt, r'<meta name="cabra:og-image" content="([^"]*)"')

    lang = lang_of(fname)
    twin = twin_of(fname)
    es_file = fname if lang == "es" else twin
    en_file = fname if lang == "en" else twin
    card = OG_CARDS.get(es_file) if not og_image else None
    if card:
        og_image = f"{SITE}/img/og/{card}-{lang}.jpg"
    og_image = og_image or DEFAULT_OG_IMAGE
    og_size = ('  <meta property="og:image:width" content="1200">\n'
               '  <meta property="og:image:height" content="630">\n') if card else ""

    self_url = url_for(fname)
    es_url = url_for(es_file)
    en_url = url_for(en_file)
    ogtype = "website" if fname in ("index.html", "en.html") else "article"

    # Structured data (schema.org): states in machine-readable form what the site is about, for search engines
    # and for the URL classifiers of web filters, which had the domain as "uncategorized" (13-11-2026).
    home = fname in ("index.html", "en.html")
    topics = (["Astronomy", "Astrophotography", "Exoplanet transits", "Image processing"] if lang == "en"
              else ["Astronomía", "Astrofotografía", "Tránsitos de exoplanetas", "Procesado de imagen"])
    site = {"@type": "WebSite", "@id": f"{SITE}/#website", "name": "CabraSpace", "url": f"{SITE}/",
            "inLanguage": ["es", "en"], "about": [{"@type": "Thing", "name": t} for t in topics]}
    if home:
        ld = dict(site, **{"@context": "https://schema.org", "description": html.unescape(desc)})
    else:
        ld = {"@context": "https://schema.org", "@type": "WebPage", "url": self_url,
              "name": html.unescape(title), "description": html.unescape(desc), "inLanguage": lang,
              "isPartOf": site}
    ld_json = json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")

    return f"""  <!-- SEO-AUTO-BEGIN (generado por tools/seo_inject.py; no editar a mano) -->
  <link rel="canonical" href="{self_url}">
  <link rel="alternate" hreflang="es" href="{es_url}">
  <link rel="alternate" hreflang="en" href="{en_url}">
  <link rel="alternate" hreflang="x-default" href="{es_url}">
  <meta property="og:type" content="{ogtype}">
  <meta property="og:site_name" content="CabraSpace">
  <meta property="og:locale" content="{'es_ES' if lang == 'es' else 'en_GB'}">
  <meta property="og:url" content="{self_url}">
  <meta property="og:title" content="{title}">
  <meta property="og:description" content="{desc}">
  <meta property="og:image" content="{og_image}">
{og_size}  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{title}">
  <meta name="twitter:description" content="{desc}">
  <meta name="twitter:image" content="{og_image}">
  <script type="application/ld+json">{ld_json}</script>
  <!-- SEO-AUTO-END -->
"""


def pages():
    """Páginas públicas: todas las *.html de la raíz salvo borradores y redirecciones."""
    out = []
    for path in sorted(glob.glob(os.path.join(ROOT, "*.html"))):
        f = os.path.basename(path)
        if f.startswith("borrador-") or f in ("pi-workflow.html", "pi-workflow-en.html",
                                               "cabrascripts.html", "cabrascripts-en.html",
                                               "programas.html", "programas-en.html",    # redirecciones a herramientas#proximamente (R2·3)
                                               "404.html"):             # 404: no canonical, no hreflang, not in the sitemap
            continue
        out.append(path)
    return out


def inject_all():
    files = pages()
    changed = 0
    for path in files:
        fname = os.path.basename(path)
        txt = open(path, encoding="utf-8", errors="replace").read()
        # Idempotencia: si ya está el bloque, lo reemplazamos (re-genera con datos frescos).
        block = build_block(fname)
        if "SEO-AUTO-BEGIN" in txt:
            new = re.sub(r"  <!-- SEO-AUTO-BEGIN.*?SEO-AUTO-END -->\n",
                         lambda _m: block, txt, flags=re.S)  # callable: the JSON-LD may carry backslashes
        else:
            new = txt.replace("</head>", block + "</head>", 1)
        if new != txt:
            open(path, "w", encoding="utf-8").write(new)
            changed += 1
            print(f"  SEO -> {fname}")
    print(f"Inyectadas/actualizadas {changed} paginas.")


APP_FOLDERS = ["cabraplanes"]   # 03-12-2026: CabraPlanes is web tool Nº I


def write_sitemap():
    files = pages()
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"',
             '        xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    for path in files:
        fname = os.path.basename(path)
        self_url = url_for(fname)
        es_url = url_for(fname if lang_of(fname) == "es" else twin_of(fname))
        en_url = url_for(fname if lang_of(fname) == "en" else twin_of(fname))
        lines.append("  <url>")
        lines.append(f"    <loc>{self_url}</loc>")
        lines.append(f'    <xhtml:link rel="alternate" hreflang="es" href="{es_url}"/>')
        lines.append(f'    <xhtml:link rel="alternate" hreflang="en" href="{en_url}"/>')
        lines.append(f'    <xhtml:link rel="alternate" hreflang="x-default" href="{es_url}"/>')
        lines.append("  </url>")
    # Apps in their own folder, built elsewhere and copied in (CabraPlanes: its repo's tools/publicar_web.ps1): ES at
    # /<app>/, EN at /<app>/en/. They carry their own canonical and hreflang; here they only enter the sitemap.
    for app in APP_FOLDERS:
        es_url, en_url = f"{SITE}/{app}/", f"{SITE}/{app}/en/"
        for self_url in (es_url, en_url):
            lines.append("  <url>")
            lines.append(f"    <loc>{self_url}</loc>")
            lines.append(f'    <xhtml:link rel="alternate" hreflang="es" href="{es_url}"/>')
            lines.append(f'    <xhtml:link rel="alternate" hreflang="en" href="{en_url}"/>')
            lines.append(f'    <xhtml:link rel="alternate" hreflang="x-default" href="{es_url}"/>')
            lines.append("  </url>")
        files = files + [es_url, en_url]
    lines.append("</urlset>")
    open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(f"sitemap.xml: {len(files)} URLs")


def write_robots():
    content = f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n"
    open(os.path.join(ROOT, "robots.txt"), "w", encoding="utf-8").write(content)
    print("robots.txt escrito")


if __name__ == "__main__":
    inject_all()
    write_sitemap()
    write_robots()
