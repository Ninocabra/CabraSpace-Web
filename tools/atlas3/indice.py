"""
Índice de materias (Atlas III, pieza «buscador»): escribe lo ESTÁTICO del buscador en atlas/indice-es.json y atlas/indice-en.json.
Lo llama build_atlas.py al final de main(); no se ejecuta suelto. Ver atlas/leeme-buscador.md.

Lo vivo (equipamiento.json, novedades.json, youtube_courses.json, fragments_data.json) NO va aquí: los robots cambian esos ficheros sin
regenerar el HTML, así que lo lee el navegador al abrir el índice (atlas/pieza-buscador.js).

Entrada: {s sección, t título, x texto, h enlace, d fecha, k línea bajo el título, m materias, e 1 = se abre fuera, p 1 = es la página de un
catálogo (no cuenta en «Ver los N en la lista»)}. Solo textos que ya se ven en la web: nunca `facts`, que guarda rutas locales.
"""
import html
import json
import os
import re
import unicodedata
from collections import Counter, defaultdict

from atlas3 import bitacora

JS_STR = r"'((?:[^'\\]|\\.)*)'"
FORMULA_RE = re.compile(r"^\s*\{ id: '([^']+)', name: " + JS_STR + r", category: " + JS_STR + r", description: " + JS_STR, re.M)
VIDEO_RE = re.compile(r'<div class="feature-card clean-video-card">.*?<a href="(https://[^"]+)".*?<span class="card-category"[^>]*>(.*?)</span>'
                      r'\s*<h3[^>]*>(.*?)</h3>\s*<p[^>]*>(.*?)</p>', re.S)


def plain(s):
    """Marked-up text of the web -> plain text."""
    s = re.sub(r"<(?:br|/p|/li|/h\d)[^>]*>", " ", str(s or ""))
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()


def fold(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c)).lower()


def head_of(b, page, lang):
    """(title, lede) of a hand-made page, read from its own <h1 class="tit-1"> and .entradilla."""
    txt = open(os.path.join(b.ROOT, b.fname(page, lang)), encoding="utf-8").read()
    h1 = re.search(r'<h1 class="tit-1">(.*?)</h1>', txt, re.S)
    lede = re.search(r'<p class="entradilla">(.*?)</p>', txt, re.S)
    if not h1 or not lede:
        raise ValueError(f"indice.py: {page} ({lang}) no tiene <h1 class=\"tit-1\"> o entradilla")
    return plain(h1.group(1)), plain(lede.group(1)), txt


def docs(b, lang):
    t = lambda v: plain(b.tr(v, lang))
    out = []
    # plates, newest first (load_obs order)
    for o in b.load_obs():
        con = b.CONST.get((o.get("coords") or {}).get("const"))
        facts = " · ".join(f"{k}: {b.coma(v, lang)}" for k, v in (o.get("facts_display") or {}).get(lang, []))
        story = " ".join(b.CALL_RE.sub("", p) for p in (o.get("story") or {}).get(lang, []))
        story = re.sub(r"\]\([^)]*\)", "", story).replace("[", "")
        lam = b.T(f"Lám. {o['_lam']}", f"Pl. {o['_lam']}")(lang)
        out.append({"s": "la", "t": b.obs_title(o, lang), "h": b.fname(b.obs_page(o), lang), "d": o.get("date_iso") or "",
                    "k": f"{lam} · {plain((o.get('subtitle') or {}).get(lang))}",
                    "x": " ".join(x for x in (plain((o.get("description") or {}).get(lang)), plain(story), plain((o.get("notes") or {}).get(lang)),
                                              plain(facts), con(lang) if con else "", b.KIND[o["kind"]](lang)) if x),
                    "m": [b.KIND[o["kind"]](lang)] + ([con(lang)] if con else [])})
    # tools, and what is still in the workshop (section «Próximamente» of the tools page)
    for href, _, name, short, long_, tag, more in b.TOOLS:
        out.append({"s": "he", "t": t(name), "h": b.fname(href, lang), "k": t(short), "x": f"{t(long_)} {t(more)} {t(tag)}"})
    soon = b.fname("herramientas.html", lang) + "#" + b.T("proximamente", "coming-soon")(lang)
    for name, desc, _, subject in b.WORKSHOP:
        out.append({"s": "he", "t": t(name), "h": soon, "k": b.T("Próximamente", "Coming soon")(lang), "x": f"{t(desc)} {t(subject)}"})
    # PixInsight scripts: the page of each one, and how to install them
    for s in b.SCRIPTS:
        parts = [s["card"], s["lede"], *s["does"], s.get("does_end", ""), *s["needs"], *s["data"]]
        parts += [f[2] for f in s["figs"] if len(f) > 2]
        out.append({"s": "sc", "t": s["name"], "h": b.fname(s["page"], lang), "k": t(s["subject"]), "x": " ".join(t(p) for p in parts if p)})
    title, lede, _ = head_of(b, b.SCRIPTS_INDEX, lang)
    out.append({"s": "sc", "t": b.T("Cómo instalar los scripts en PixInsight", "How to install the scripts in PixInsight")(lang),
                "h": b.fname(b.SCRIPTS_INDEX, lang) + "#instalar", "k": title,
                "x": b.T("Añadir el repositorio CabraSpace a PixInsight.", "Add the CabraSpace repository to PixInsight.")(lang) + " " + lede})
    # PixelMath formulas: the list lives in the script of the page
    _, _, txt = head_of(b, "pixelmath.html", lang)
    un = lambda s: re.sub(r"\\(.)", r"\1", s)
    forms = FORMULA_RE.findall(txt)
    if len(forms) != len(re.findall(r"^\s*\{ id: '[^']+', name:", txt, re.M)) or not forms:
        raise ValueError("indice.py: no se han leído todas las fórmulas de pixelmath.html")
    for fid, name, cat, desc in forms:
        out.append({"s": "fo", "t": un(name), "h": b.fname("pixelmath.html", lang) + "#f-" + fid, "k": un(cat), "x": un(desc), "z": un(cat), "m": [un(cat)]})
    # light-pollution guides: the page and its videos (they open on YouTube, as on the page)
    title, lede, txt = head_of(b, "contaminacion.html", lang)
    out.append({"s": "gu", "t": title, "h": b.fname("contaminacion.html", lang), "k": b.T("Guía", "Guide")(lang), "x": lede})
    videos = VIDEO_RE.findall(txt)
    if len(videos) != txt.count('class="feature-card clean-video-card"'):
        raise ValueError("indice.py: no se han leído todos los vídeos de contaminacion.html")
    for url, who, name, desc in videos:
        out.append({"s": "gu", "t": plain(name), "h": url, "e": 1, "k": plain(who), "x": plain(desc)})
    # the page of each live catalogue
    for sec, page in (("cu", "cursos-youtube.html"), ("cb", "divulgacion-coffeebreak.html"), ("so", "novedades.html"), ("eq", "equipamiento.html")):
        title, lede, _ = head_of(b, page, lang)
        out.append({"s": sec, "t": title, "h": b.fname(page, lang), "p": 1, "k": b.T("La página", "The page")(lang), "x": lede})
    return out


# words of the tags that name a kind of article, not a subject: never offered as a topic
GENRE = set("""analisis comparativa novedades problemas guia herramientas astrofotografia procesamiento tutorial tutoriales script scripts software
pixinsight 2026 error errores control historia equipo configuracion actualizacion principiantes tecnicas procesado instalacion
comparison processing issues update updates advanced tool tools astrophotography review community guide setup workflow website fixes beginner
beginners beginner's telescopio telescopios telescope telescopes technique techniques history parallax""".split())


def topics(b, D, lang, n=8):
    """Suggested topics, from the data and not by hand: the one-word tags of the catalogues, ranked by in how many SECTIONS of the web they
    are in a TITLE (three at least), then in how many they are at all, then the rarer. Shown as the texts of that language write them."""
    words = lambda s: re.findall(r"[a-z0-9]+", fold(s))
    tit, txt, written, tags = defaultdict(list), defaultdict(list), defaultdict(Counter), set()

    def add(sec, t, x):
        tit[sec].append(set(words(t)))
        txt[sec].append(set(words(t + " " + x)))
        for w in re.findall(r"\w+", t + " " + x):
            written[fold(w)][w.lower()] += 1
    for d in D:
        add(d["s"], d["t"], d["x"])
    for sec, name in (("eq", "equipamiento.json"), ("so", "novedades.json"), ("cu", "youtube_courses.json")):
        for x in bitacora.load(name):
            add(sec, x.get("title_" + lang) or "", x.get("summary_" + lang) or "")
            tags.update(fold(g).strip() for g in x.get("tags") or [])
    with open(os.path.join(b.ROOT, "fragments_data.json"), encoding="utf-8") as f:
        for group in json.load(f)["groups"].values():
            for x in group:
                add("cb", plain(x.get("label_" + lang)), "")
    rank = []
    for g in tags:
        if not re.fullmatch(r"[a-z]{4,}", g) or g in GENRE:
            continue
        forms = {g, g + "s", g + "es"}
        a = sum(any(forms & x for x in L) for L in tit.values())
        c = sum(any(forms & x for x in L) for L in txt.values())
        if a >= 3:
            rank.append((-a, -c, sum(bool(forms & x) for L in txt.values() for x in L), g))
    out = []
    for *_, g in sorted(rank):
        if not any(g[:5] == h[:5] for h in out):
            out.append(g)
    return [w[:1].upper() + w[1:] for w in ((written[g] or written[g + "s"] or written[g + "es"]).most_common(1)[0][0] for g in out[:n])]


def escribe(b):
    """Writes the two indexes. `b` is the build_atlas module (its texts are the source)."""
    for lang in b.LANGS:
        D = docs(b, lang)
        for d in D:
            if re.search(r"[A-Za-z]:[\\/](?!/)", json.dumps(d, ensure_ascii=False).replace("\\\\", "\\")):
                raise ValueError(f"indice.py: una ruta local se ha colado en el índice: {d['t']}")
        text = json.dumps({"sug": topics(b, D, lang), "docs": D}, ensure_ascii=False, separators=(",", ":"))
        b.write(f"atlas/indice-{lang}.json", text + "\n")
        print(f"indice-{lang}.json: {len(D)} entradas, {len(text.encode()) / 1024:.0f} KB")
