"""
The tool cards: each one is the tool in small (Atlas III, piece "herramientas"). One function, rejilla(), for the home page and
for Web tools (larga=True adds the long texts). Called by tools/build_atlas.py, which passes itself as A (its T, esc, TOOLS...).

What a card shows comes from atlas/fichas/fichas.json, written by tools/atlas3/fichas.py from the choice in tools/atlas3/fichas.json.
Look: atlas/pieza-herramientas.css. Behaviour: atlas/pieza-herramientas.js. A tool of TOOLS without a sample here gets a card with
its engraving, so adding a seventh tool only needs its line in TOOLS.

Card: one link (the name; its ::after covers the card) and, above it, .fi-mando with the only thing that does not navigate.
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SITIO = {"cabraplanes/": "10.1", "cabraspace-imaging-workflow.html": "10.2", "astroforecast.html": "10.3", "autoghs.html": "10.4",
         "contaminacion-mapa.html": "10.5", "pixelmath.html": "10.6"}

# 10.1, a worked example: a 36 m airliner at 830 km/h, 19 km away in line of sight, in front of the Sun of that photo (31.6').
AVION = {"metros": 36, "kmh": 830, "km": 19, "disco": 31.6}
R_DISCO, CX, CY = 116, 250, 150                          # viewBox 500 x 300
# Plan of an airliner, nose to the right, 100 units long
SILUETA = ("M50 0C48-3 42-4 34-4L14-4L-8-44L-16-44L-4-4L-32-4L-42-17L-48-17L-43 0L-48 17L-42 17L-32 4L-4 4L-16 44L-8 44L14 4L34 4C42 4 48 3 50 0Z")

# 10.6: ids of the PixelMath-teca and the arithmetic of the page's canvas; comprobar_formulas() fails the build if they part ways
PALETAS = [("sho_hub", "SHO", "SII", "Ha", "OIII"), ("hoo_std", "HOO", "Ha", "OIII", "OIII"),
           ("foraxx_dyn", "Foraxx", "Ha", "((OIII * Ha) ^ ~(OIII * Ha)) * Ha + ~((OIII * Ha) ^ ~(OIII * Ha)) * OIII", "OIII"),
           ("oho_palette", "OHO", "OIII", "0.75 * Ha + 0.25 * OIII", "OIII")]


class Px(float):
    """A pixel for eval(): ~x is 1 - x, as in PixelMath, and the result is still a pixel."""
    def __invert__(self): return Px(1 - float(self))
    def __mul__(self, b): return Px(float(self) * float(b))
    def __add__(self, b): return Px(float(self) + float(b))
    def __pow__(self, b): return Px(float(self) ** float(b))
    def __rsub__(self, b): return Px(float(b) - float(self))
    __rmul__ = __mul__


def comprobar_formulas(pagina="pixelmath.html"):
    """Each palette button against pixelmath.html: its formula with its sliders at their default value, simplified."""
    s = open(os.path.join(ROOT, pagina), encoding="utf-8").read()
    for i, nombre, *rgb in PALETAS:
        m = re.search(r"\{ id: '" + i + r"',.*", s)
        if not m:
            raise ValueError(f"pixelmath.html ya no tiene la fórmula {i} ({nombre})")
        k = {a: float(b) for a, b in re.findall(r"id: '(k\w*)'.*?value: ([\d.]+)", m[0])}
        for c, mia in zip("rgb", rgb):
            suya = re.search(r"\b" + c + r": '([^']*)'", m[0])[1]
            for n in (0.13, 0.42, 0.88):                  # the same numbers, not the same letters: (1 - k) * OIII is 0.25 * OIII
                v = {"SII": n, "Ha": 0.9 - n * 0.7, "OIII": 0.2 + n * 0.5, **k}
                v = {q: Px(x) for q, x in v.items()}
                a, b = (float(eval(f.replace("^", "**"), {"__builtins__": {}}, v)) for f in (suya, mia))
                if abs(a - b) > 1e-9:
                    raise ValueError(f"PixelMath-teca: {nombre} canal {c.upper()} es «{suya}», la ficha usa «{mia}»")


def datos():
    p = os.path.join(ROOT, "atlas", "fichas", "fichas.json")
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}


def rango(cls, a, b, paso, v, nombre, texto):
    return (f'<input class="fi-r {cls}" type="range" min="{a}" max="{b}" step="{paso}" value="{v}" aria-label="{nombre}" aria-valuetext="{texto}">')


# ---------------------------------------------------------------- the six samples: (visual, data-*, line, control)
def m_planes(A, lang, d):
    T, e = A.T, A.esc
    r = R_DISCO / d["disco"][2]                           # side of the square photo, in units
    x, y = CX - d["disco"][0] * r, CY - d["disco"][1] * r
    largo = AVION["metros"] / (AVION["km"] * 1000) * 3437.75 / AVION["disco"] * 2 * R_DISCO
    vel = AVION["kmh"] / 3.6 / (AVION["km"] * 1000) * 3437.75 / AVION["disco"] * 2 * R_DISCO     # units per second
    dentro = R_DISCO / vel
    decir = T(f"Lo tienes delante. Cruzar el disco le lleva {2 * dentro:.1f} s.", f"It is in front of you. Crossing the disc takes {2 * dentro:.1f} s.")(lang)
    if lang == "es":
        decir = re.sub(r"(\d)\.(\d)", r"\1,\2", decir)
    v = (f'<svg class="fi-svg" viewBox="0 0 500 300" role="img" aria-label="{e(A.tr(A.T(**d["alt"]), lang))}">'
         f'<image href="{d["img"]}" x="{x:.1f}" y="{y:.1f}" width="{r:.1f}" height="{r:.1f}"></image>'
         f'<circle class="fi-limbo" cx="{CX}" cy="{CY}" r="{R_DISCO}"></circle>'
         f'<g transform="rotate(-14 {CX} {CY})"><path class="fi-traza" d="M-60 {CY}H560"></path>'
         f'<path class="fi-toque" d="M{CX - R_DISCO} {CY - 9}v18M{CX + R_DISCO} {CY - 9}v18"></path>'
         f'<g class="fi-avion"><path transform="translate({CX} {CY}) scale({largo / 98:.3f})" d="{SILUETA}"></path></g></g></svg>')
    nota = T(f"Ejemplo a escala: un avión de {AVION['metros']} m a {AVION['kmh']} km/h y {AVION['km']} km de ti.",
             f"To scale: a {AVION['metros']} m aircraft at {AVION['kmh']} km/h, {AVION['km']} km away.")(lang)
    return v, f' data-vel="{vel:.1f}" data-dentro="{dentro:.3f}"', decir, rango("", -0.8, 0.8, 0.02, 0, T("CabraPlanes: segundos hasta el cruce", "CabraPlanes: seconds to the crossing")(lang), decir), nota


def m_web(A, lang, d):
    T = A.T
    alt = A.esc(T(**d["alt"])(lang))
    wh = f'width="{d["w"]}" height="{d["h"]}" loading="lazy" decoding="async" draggable="false"'
    v = (f'<img src="{d["despues"]}" alt="{alt}" {wh}><img class="fi-antes" src="{d["antes"]}" alt="" {wh}>'
         f'<i class="fi-corte" aria-hidden="true"></i><span class="fi-lado">{T("Antes", "Before")(lang)}</span><span class="fi-lado fi-lado--d">{T("Después", "After")(lang)}</span>')
    obj = A.esc(d["objeto"])
    decir = T(f"{obj}, recién apilada y ya procesada.", f"{obj}, freshly stacked and processed.")(lang)
    return v, "", decir, rango("", 0, 100, 1, 50, T("CabraSpace Web: cuánto se ve del antes", "CabraSpace Web: how much of the before is shown")(lang), "50 %"), T("Gradiente, fondo y estirado, hechos en la herramienta.", "Gradient, background and stretch, done in the tool.")(lang)


def m_noche(A, lang, d):
    T = A.T
    sin = T("sin dato", "no data")(lang)
    v = '<div class="fi-tri">' + "".join(
        f'<p><span>{a(lang)}</span><b data-k="{k}">{"…" if k else ""}</b><span data-n="{k}">{b(lang)}</span></p>' for k, a, b in (
            ("ahora", T("Ahora", "Now"), T("techos abiertos", "roofs open")), ("n0", T("Esta noche", "Tonight"), T("probabilidad de abrir", "chance of opening")),
            ("n1", T("La siguiente", "Next night"), T("probabilidad de abrir", "chance of opening")))) + "</div>" \
        '<svg class="fi-horas" viewBox="0 0 500 110" preserveAspectRatio="none" aria-hidden="true"></svg>'
    decir = T("La previsión en vivo de AstroCamp, hora a hora.", "The live AstroCamp forecast, hour by hour.")(lang)
    return v, f' data-sin="{sin}"', decir, rango("", 0, 33, 1, 0, T("Astro Forecast: hora de la noche", "Astro Forecast: hour of the night")(lang), sin).replace("<input", "<input disabled"), T("Hora de Nerpio.", "Nerpio time (CET).")(lang)


def m_ghs(A, lang, d):
    T = A.T
    v = (f'<img src="{d["img"]}" alt="{A.esc(T(**d["alt"])(lang))}" width="{d["w"]}" height="{d["h"]}" loading="lazy" decoding="async" draggable="false">'
         f'<canvas width="{d["w"]}" height="{d["h"]}" aria-hidden="true" hidden></canvas>')
    decir = T("Del dato lineal a la imagen. Pásate y verás cómo se lava.", "From linear data to the image. Overdo it and watch it wash out.")(lang)
    nota = T(f"Máster lineal de {A.esc(d['objeto'])}, reducido.", f"Linear master of {A.esc(d['objeto'])}, reduced.")(lang)
    return v, f' data-k="{d["k"]}" data-x0="{d["x0"]}"', decir, rango("", 0, 14, 1, 10, T("AutoGHS: pasadas de estirado", "AutoGHS: stretch passes")(lang), "10"), nota


def m_bortle(A, lang, d):
    T = A.T
    zona = d["zona"][lang]
    capas = "".join(f'<path class="de{str(c["desde"]).replace(".", "") if c["desde"] > 3.5 else "s"}" stroke-width="{c["r"]}" d="{c["d"]}"></path>' for c in d["capas"])
    alt = T(f"El cielo de {zona} con las estrellas que se ven a simple vista", f"The sky of {zona} with the stars visible to the naked eye")(lang)
    v = f'<svg class="fi-svg fi-cielo" viewBox="0 8 640 384" role="img" aria-label="{A.esc(alt)}"><path class="fi-fig" d="{d["lineas"]}"></path>{capas}</svg>'

    def decir(b):
        n, lim = d["n"][b], d["lim"][b]
        return T(f"Bortle {b}: {n} de {d['total']} estrellas de esta zona, hasta magnitud {str(lim).replace('.', ',')}.",
                 f"Bortle {b}: {n} of the {d['total']} stars in this area, down to magnitude {lim}.")(lang)
    todo = A.esc(json.dumps({b: decir(b) for b in d["n"]}, ensure_ascii=False))
    criterio = A.esc(T("Magnitud límite: el centro de cada clase; en la 9, el tope.", "Limiting magnitude: the middle of each class; for 9, its top.")(lang))      # on the slider: the link covers the note
    nota = A.esc(T(f"{zona[0].upper()}{zona[1:]}. Datos: Bright Star Catalogue.", f"{zona[0].upper()}{zona[1:]}. Data: Bright Star Catalogue.")(lang))
    return v, f' data-b="7" data-decir="{todo}"', decir("7"), rango("", 5, 9, 1, 7, T("Contaminación lumínica: clase de Bortle", "Light pollution: Bortle class")(lang), decir("7")).replace("<input", f'<input title="{criterio}"'), nota


def m_paleta(A, lang, d):
    T = A.T
    comprobar_formulas()
    wh = f'width="{d["w"]}" height="{d["h"]}" loading="lazy" decoding="async" draggable="false"'
    alt = A.esc(T(**d["alt"])(lang))
    can = "".join(f'<span class="fi-can"><img src="{d[k]}" alt="{T("Canal", "Channel")(lang)} {n}" {wh}><small>{n}</small></span>' for k, n in (("sii", "SII"), ("ha", "Ha"), ("oiii", "OIII")))
    v = f'<div class="fi-pm"><canvas width="{d["w"]}" height="{d["h"]}" role="img" aria-label="{alt}"></canvas><div class="fi-cans">{can}</div></div>'

    def f(p):
        g = "f·Ha + (1−f)·OIII,  f = (OIII·Ha)^~(OIII·Ha)" if p[0] == "foraxx_dyn" else p[3].replace(" * ", "·")
        if lang == "es":
            g = g.replace("0.", "0,")
        return f"R = {p[2]} · G = {g} · B = {p[4]}"
    b = "".join(f'<button type="button" class="fi-b" data-p="{p[0]}" data-f="{A.esc(f(p))}" aria-pressed="{str(i == 0).lower()}">{p[1]}</button>' for i, p in enumerate(PALETAS))
    return v, "", f'<span class="fi-mono">{A.esc(f(PALETAS[0]))}</span>', f'<div class="fi-bs" role="group" aria-label="{T("PixelMath-teca: paleta", "PixelMath-teca: palette")(lang)}">{b}</div>', T(f"Mis canales de {A.esc(d['objeto'])}.", f"My channels of {A.esc(d['objeto'])}.")(lang)


MUESTRA = {"10.1": ("planes", m_planes), "10.2": ("web", m_web), "10.3": ("noche", m_noche), "10.4": ("ghs", m_ghs), "10.5": ("bortle", m_bortle), "10.6": ("paleta", m_paleta)}


# ---------------------------------------------------------------- card and grid
def ficha(A, lang, k, tool, d, larga=False, rotulo=""):
    href, grab, nombre, corto, largo, tag, mas = tool
    tr, h = (lambda x: A.tr(x, lang)), "h2" if larga else "h3"
    num = SITIO.get(href)
    clase, muestra = MUESTRA.get(num, ("", None))
    if muestra and (d or num == "10.3"):
        v, attrs, decir, mando, nota = muestra(A, lang, d)
        cuerpo = (f'<p class="fi-dice"{" aria-live=" + chr(34) + "polite" + chr(34) if clase == "paleta" else ""}>{decir}</p>'
                  f'<div class="fi-mando">{mando}</div>' + (f'<p class="fi-nota">{nota}</p>' if nota else ""))
    else:
        clase, v, attrs, cuerpo = "lisa", f'<span class="grab grab-{grab}" aria-hidden="true"></span>', "", ""
    textos = f'<p class="fi-d">{tr(largo)}</p><p class="fi-mas">{tr(mas)}</p>' if larga else f'<p class="fi-d">{tr(corto)}</p>'
    return (f'<article class="fi fi--{clase}" data-fi="{clase}"{attrs}><div class="fi-v">{v}</div><div class="fi-c">'
            f'<p class="fi-top"><span class="herr-n">{rotulo or "Nº " + A.roman(k + 1)}</span><span class="etq">{tr(tag)}</span></p>'
            f'<{h} class="fi-t"><a class="fi-a" href="{A.fname(href, lang)}" draggable="false">{A.tool_name(nombre, lang)}{A.ARROW}</a></{h}>'
            f'{textos}{cuerpo}</div></article>')


def rejilla(A, lang, larga=False):
    g = datos()
    return (f'<div class="fichas"><div class="fichas-r{" fichas-r--larga" if larga else ""}">\n      '
            + "\n      ".join(ficha(A, lang, k, t, g.get(SITIO.get(t[0])), larga) for k, t in enumerate(A.TOOLS)) + "\n    </div></div>")


def borrador(conf, hecho):
    """borrador-fichas.html: every candidate of every place in the real card, labelled 10.1a, 10.1b... Not committed (.gitignore)."""
    import sys
    sys.path.insert(0, os.path.dirname(HERE))
    import build_atlas as A
    por = {SITIO[t[0]]: (k, t) for k, t in enumerate(A.TOOLS) if t[0] in SITIO}
    out = []
    for num, s in conf.items():
        k, t = por[num]
        cartas = "\n".join(f'<div><p class="bo-r"><b>{num}{x}</b> {A.esc(c["nombre"])}{" · puesta ahora" if x == s["elegida"] else ""}</p>'
                           + ficha(A, "es", k, t, hecho.get(num + x), rotulo=num + x) + "</div>" for x, c in s["candidatas"].items() if num + x in hecho)
        out.append(f'<section class="wrap sec"><h2 class="tit-2">{num} · {s["herramienta"]}</h2><p class="sub">{s["sitio"][0].upper() + s["sitio"][1:]}. Dime la letra.</p><div class="fichas"><div class="bo">{cartas}</div></div></section>')
    head, js = A.pieza("herramientas")
    css = ("\n  <style>.sec>.tit-2{line-height:1.3}.bo{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,380px),1fr));gap:28px 18px;margin-top:22px}"
           ".bo-r{margin-bottom:8px;color:var(--t2)}.bo-r b{color:var(--gold2);font-size:20px;margin-right:6px}</style>")
    body = '<div class="wrap pag-cab"><h1 class="tit-1">Qué imagen va en cada sitio</h1><p>10.3 (Astro Forecast) no lleva imagen: es el dato vivo.</p></div>' + "".join(out)
    p = os.path.join(ROOT, "borrador-fichas.html")
    s = A.page("es", "borrador-fichas.html", "Borrador · imágenes de las fichas", "Borrador", body, extra_head=head + css, extra_js=js)
    s = s.replace('<link rel="stylesheet" href="atlas/atlas2.css">', '<link rel="stylesheet" href="atlas/atlas2-marco.css"><link rel="stylesheet" href="atlas/atlas2.css">')
    # sync_nav skips borrador-*: without its header, the night filter goes here, and a button to see the three modes
    s = s.replace('<header id="navbar"></header>', '<svg width="0" height="0" aria-hidden="true"><filter id="cb-noche" color-interpolation-filters="sRGB"><feColorMatrix type="matrix" '
                  'values=".2126 .7152 .0722 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 1 0"/></filter></svg><p class="wrap"><button class="btn-linea" type="button" id="bo-m">Modo: carbón (pulsa para cambiar)</button></p>')
    s = s.replace("<footer></footer>", "<script>(()=>{const M=['','papel','night-vision'],N=['carbón','papel','noche'];let i=0;const b=document.getElementById('bo-m');b.onclick=()=>{i=(i+1)%3;"
                  "document.body.classList.remove('papel','night-vision');if(M[i])document.body.classList.add(M[i]);b.textContent='Modo: '+N[i]+' (pulsa para cambiar)'}})()</script>")
    open(p, "w", encoding="utf-8", newline="\n").write(s)
    print("escrito borrador-fichas.html")
