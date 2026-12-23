"""
The four ways a deep-sky plate can open (Atlas III, proposals 1, 2, 5 and 6), and the strip of the home page.

    grabado  the photo arrives as an engraving; the cursor or the finger uncovers it, and what is uncovered stays uncovered
    vuelo    from the naked-eye sky down to the photo, in its real place, size and rotation
    relato   the photo stays put and the story goes by beside it, one step at a time
    hoja     from 1900 px up, the sheet unfolds: photo, story, notes and ficha on the first screen

obs/observaciones.json chooses with "modo". Nothing here knows any object: everything comes from its entry and its files.
A plate without "modo", or whose mode lacks a file, is built as it always was (with a line on stderr saying what is missing).

build_atlas.py calls it with itself as the first argument (`b`): its helpers (T, esc, pieza...) are used from there, so
there is no second copy of them and no circular import.
"""
import json
import math
import os
import re
import sys

MODOS = ("grabado", "vuelo", "relato", "hoja")
BASE = "atlas/cielo-base.json"
INVITE = re.compile(r"\s*(Pulsa para ver el campo completo|Click (?:to see|for) the full field)\.?\s*$", re.I)      # = lupa.js


# ---------------------------------------------------------------- what a plate has
def _file(b, rel):
    return bool(rel) and os.path.isfile(os.path.join(b.ROOT, rel))


def _norm(s):
    return re.sub(r"\s+", " ", s).strip()


def falta(b, o, modo):
    """What the plate lacks for a mode, in words; "" if it can use it."""
    if modo not in MODOS:
        return f"el modo «{modo}» no existe ({', '.join(MODOS)})"
    if o.get("kind") != "deep-sky" or not o.get("media") or o["media"][0].get("type") != "image":
        return "solo para láminas de cielo profundo con una foto delante"
    m = o["media"][0]
    if modo == "grabado":
        return "" if _file(b, o.get("grabado")) else "falta el grabado"
    if modo == "vuelo":
        if not _file(b, o.get("cielo")) or not _file(b, BASE):
            return f"falta cielo.json o {BASE}"
        if not o.get("coords"):
            return "faltan las coordenadas"
        with open(os.path.join(b.ROOT, o["cielo"]), encoding="utf-8") as f:
            c = json.load(f)
        size = b.img_size(m.get("full") or "")
        if not size or [c["w"], c["h"]] != list(size):
            return f"cielo.json es de una imagen de {c['w']} × {c['h']} px y el campo completo mide {size}"
        return ""
    if modo == "relato":
        story, pasos = o.get("story") or {}, o.get("pasos") or []
        if not pasos:
            return "faltan los pasos"
        if not b.img_size(m["src"]):
            return "falta la foto"
        for lang in b.LANGS:         # the steps ARE the story: same words, same calls, same order
            if _norm(" ".join(p[lang]["p"] for p in pasos)) != _norm(" ".join(story.get(lang) or [])):
                return f"los pasos ({lang}) no son exactamente el relato"
        return ""
    return "" if _file(b, m.get("full") or m["src"]) else "falta el campo completo"


def modo_de(b, o):
    """The mode to build, or None (= the plate of always)."""
    modo = o.get("modo")
    if not modo:
        return None
    que = falta(b, o, modo)
    if que:
        print(f"  AVISO {o['slug']}: modo «{modo}», pero {que}; sale la lámina normal", file=sys.stderr)
        return None
    return modo


def piezas(b, *names):
    """(extra_head, extra_js) of several pieces: (name, has_css, has_js)."""
    out = [b.pieza(n, css, js) for n, css, js in names]
    return "".join(x[0] for x in out), "".join(x[1] for x in out)


def recursos(b, modo):
    """The common sheet (wide layouts) and the two files of the mode, no more; «hoja» is CSS only and lives in the common sheet."""
    names = [("cielo", True, False)]
    if modo != "hoja":
        names.append((f"cielo-{modo}", True, True))
    return piezas(b, *names)


# ---------------------------------------------------------------- the entry of the plate
def _alt(b, m, o, lang):
    return b.esc((m.get("alt") or {}).get(lang) or b.obs_title(o, lang))


def _pie(b, cap, cls=""):
    return f'<figcaption class="fig-pie{cls}"><b>Fig. 1.</b> {b.esc(cap)}</figcaption>' if cap else ""


def _cap_full(b, m, lang):
    """Caption when what is on the page is the whole field, not the crop."""
    cap = INVITE.sub("", (m.get("caption") or {}).get(lang) or "").strip()
    return b.T("Campo completo.", "Full field.")(lang) if cap in ("", "Detalle.", "Detail.") else cap


def _lupa(b, m, vista=""):
    a = b.lupa_attrs(m.get("full", m["src"]), m["src"], m.get("orig"))
    return f' href="{m.get("full", m["src"])}" target="_blank" rel="noopener"{a}' + (f' data-vista="{vista}"' if vista else "")


# Runs while the page is being read, right inside its figure: the photo is covered before the first paint, and only if there is JavaScript.
VELA = ("<script>(function(f){var v='';try{v=localStorage.getItem('cabra:desvelado:'+f.dataset.slug)}catch(e){}"
        "f.classList.add(v==='1'?'is-visto':'is-velo')})(document.currentScript.parentNode)</script>")


def grabado_fig(b, o, lang, cls, link, tail, lazy=False):
    """Engraving over photo. The same piece on the plate and on the home page; both share the memory (data-slug)."""
    T, m = b.T, o["media"][0]
    img = (f'<img src="{m["src"]}" alt="{_alt(b, m, o, lang)}"{b.wh(b.img_size(m["src"]))} draggable="false"'
           f'{" loading=" + chr(34) + "lazy" + chr(34) if lazy else " fetchpriority=" + chr(34) + "high" + chr(34)}>')
    return (f'<figure class="grab-f {cls}" data-slug="{o["slug"]}" data-grabado="{o["grabado"]}">{VELA}\n'
            f'      <a class="lam-marco" draggable="false"{link}><span class="grab-caja">{img}<span class="grab-velo" aria-hidden="true"></span></span></a>\n'
            f'      <div class="grab-m"><span class="grab-ayuda fell">{T("Pasa el cursor o el dedo: la foto está debajo.", "Move the cursor or a finger over it: the photo is underneath.")(lang)}</span>'
            f'<button type="button" class="btn-linea grab-abre">{T("Revelar la foto", "Reveal the photo")(lang)}</button>'
            f'<button type="button" class="grab-cierra">{T("Volver a ver el grabado", "See the engraving again")(lang)}</button></div>\n'
            f'      {tail}\n    </figure>')


def entrada(b, o, lang, modo, links=()):
    """The main figure of the plate for its mode (it takes the place of plate_figures()'s)."""
    T, esc, m = b.T, b.esc, o["media"][0]
    vt = f' data-vt="{o["slug"]}"'
    cap = (m.get("caption") or {}).get(lang) or ""
    full = m.get("full") or m["src"]
    if modo == "grabado":
        fig = grabado_fig(b, o, lang, "lam-natural lam-natural--foto", _lupa(b, m), _pie(b, cap))
        return fig.replace("<figure ", f"<figure{vt} ", 1)
    if modo == "hoja":
        # below 1900 px the plate of always (the crop); from there on, the whole field, edge to edge
        return (f'<figure class="lam-natural lam-natural--foto"{vt}>\n'
                f'      <a class="lam-marco"{_lupa(b, m)}><picture><source media="(min-width: 1900px)" srcset="{full}"{b.wh(b.img_size(full))}>'
                f'<img src="{m["src"]}" alt="{_alt(b, m, o, lang)}"{b.wh(b.img_size(m["src"]))} fetchpriority="high"></picture></a>\n      {_pie(b, cap)}\n'
                f'      <p class="fig-pie hoja-pie"><b>Fig. 1.</b> {esc(_cap_full(b, m, lang))}</p>\n    </figure>')
    if modo == "vuelo":
        ra, dec = b.sky_pos(o)
        nombre = esc((o.get("object") or o["slug"]).split(" (")[0])
        return (f'<figure class="lam-natural lam-natural--foto vuelo"{vt} data-cielo="{o["cielo"]}" data-base="{BASE}" data-ra="{ra:.5f}" data-dec="{dec:.5f}"'
                f' data-obj="{nombre}" data-const="{esc(o["coords"].get("const") or "")}" data-titulo="{esc(b.obs_title(o, lang))}">'
                "<script>document.currentScript.parentNode.classList.add('is-vuelo')</script>\n"
                f'      <div class="vuelo-esc"><canvas class="vuelo-cv" aria-hidden="true"></canvas>'
                f'<a class="lam-marco vuelo-foto"{_lupa(b, m, "full")}><img src="{full}" alt="{_alt(b, m, o, lang)}"{b.wh(b.img_size(full))} fetchpriority="high"></a>'
                f'<p class="vuelo-et" aria-live="polite"><b></b><span></span></p></div>\n'
                f'      <div class="vuelo-m"><button type="button" class="btn vuelo-va" data-para="{T("Parar", "Stop")(lang)}">{T("Volar", "Fly")(lang)}</button>'
                f'<label class="campo vuelo-z"><span class="sr">{T("Acercamiento, de la simple vista a la foto", "Approach, from the naked eye to the photo")(lang)}</span>'
                f'<input type="range" min="0" max="1000" value="0" step="1"></label>'
                f'<button type="button" class="btn-linea vuelo-fin">{T("Ir a la foto", "Go to the photo")(lang)}</button></div>\n'
                f'      {_pie(b, _cap_full(b, m, lang))}\n'
                f'      <p class="vuelo-fu">{T("Estrellas: Bright Star Catalogue y Gaia DR3 (ESA). Figuras de las constelaciones: d3-celestial, © 2015 Olaf Frohn.", "Stars: Bright Star Catalogue and Gaia DR3 (ESA). Constellation figures: d3-celestial, © 2015 Olaf Frohn.")(lang)}</p>\n    </figure>')
    # relato
    w, h = b.img_size(m["src"])
    marcas = "".join(f'<g>{_marca(p.get("marca"), w, h)}</g>' for p in o["pasos"])
    lis = "\n        ".join(
        f'<li data-foco="{",".join(f"{x:g}" for x in p.get("foco") or (.5, .5, 1))}"><h2>{esc(p[lang]["t"])}</h2>{b.story_para(p[lang]["p"], lang, links)}</li>'
        for p in o["pasos"])
    return (f'<div class="rel">\n    <figure class="lam-natural rel-f"{vt}>\n'
            f'      <a class="lam-marco"{_lupa(b, m)}><span class="rel-mv"><img src="{m["src"]}" alt="{_alt(b, m, o, lang)}"{b.wh((w, h))} fetchpriority="high">'
            f'<svg viewBox="0 0 {w} {h}" preserveAspectRatio="none" aria-hidden="true">{marcas}</svg></span></a>\n      {_pie(b, cap)}\n    </figure>\n'
            f'      <ol class="prosa relato rel-pasos">\n        {lis}\n      </ol>\n    </div>')


def _marca(k, w, h):
    """The mark of a step as SVG, in pixels of the crop (the JSON gives fractions of it: y of its height, everything else of its width)."""
    if not k:
        return ""
    n = lambda x: f"{x:.1f}"
    t = k["tipo"]
    if t == "circulo":
        return f'<circle cx="{n(k["cx"] * w)}" cy="{n(k["cy"] * h)}" r="{n(k["r"] * w)}"></circle>'
    if t == "elipse":
        g = f' transform="rotate({k["ang"]:g} {n(k["cx"] * w)} {n(k["cy"] * h)})"' if k.get("ang") else ""
        return f'<ellipse cx="{n(k["cx"] * w)}" cy="{n(k["cy"] * h)}" rx="{n(k["rx"] * w)}" ry="{n(k["ry"] * w)}"{g}></ellipse>'
    if t == "linea":
        pts = [(x * w, y * h) for x, y in k["puntos"]]
        tips = []
        for (x, y), (u, v) in ((pts[0], pts[1]), (pts[-1], pts[-2])) if k.get("flechas") else ():        # it goes out on both sides
            a = math.atan2(v - y, u - x)
            wing = lambda s: f"{n(x + w * .017 * math.cos(a + s))} {n(y + w * .017 * math.sin(a + s))}"      # noqa: E731, B023
            tips.append(f'<path class="punta" d="M{wing(.5)}L{n(x)} {n(y)}L{wing(-.5)}"></path>')
        return f'<path d="M{"L".join(f"{n(x)} {n(y)}" for x, y in pts)}"></path>' + "".join(tips)
    raise ValueError(f"marca de tipo desconocido: {t}")


# ---------------------------------------------------------------- home page
def franja_de(b, obs):
    """The newest plate with an engraving (obs comes newest first), or None."""
    return next((o for o in obs if o.get("grabado") and not falta(b, o, "grabado")), None)


def franja(b, obs, lang):
    """The strip under the chart of Capricornus: that plate, covered by its engraving. Empty if no plate has one."""
    o = franja_de(b, obs)
    if not o:
        return ""
    T, href = b.T, b.fname(b.obs_page(o), lang)
    fig = grabado_fig(b, o, lang, "franja-f", f' href="{href}"', "", lazy=True)
    lam = T(f"Lám. {o['_lam']}", f"Pl. {o['_lam']}")(lang)
    return (f'<section class="franja" aria-labelledby="t-franja">\n  {fig}\n  <div class="franja-tx">\n'
            f'    <span class="caps">{T("Del buril a la placa", "From burin to plate")(lang)} · {lam}</span>\n'
            f'    <h2 class="tit-2" id="t-franja">{b.title_h1(o, lang)}</h2>\n'
            f'    <p>{T("El grabado está hecho a partir de la propia foto. Descúbrela.", "The engraving is made from the photo itself. Uncover it.")(lang)}</p>\n'
            f'    <a class="lnk" href="{href}">{T("Abrir la lámina", "Open the plate")(lang)}{b.ARROW}</a>\n  </div>\n</section>\n{b.FILETE}\n')


def franja_recursos(b, obs):
    return piezas(b, ("cielo-grabado", True, True)) if franja_de(b, obs) else ("", "")
