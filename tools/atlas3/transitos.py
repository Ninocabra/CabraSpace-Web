"""
Gabinete de tránsitos (Atlas III, propuesta 4): lee, valida y pinta obs/<slug>/curva.json.

  errores(doc, ficha)              qué no cuadra en un curva.json (lista vacía = vale); lo usa el publicador
  errores_paquete(carpeta, ficha)  lo mismo para un paquete del buzón (tools/publish_from_inbox.py)
  curva(root, o)                   el curva.json de una observación, o None
  gabinete(root, obs, lang, w)     la sección Exoplanetas de Observaciones
  cruce(root, o, lang)             la figura «el cruce a escala» de la lámina de un tránsito

El fichero lo escribe CabraTransit (transitlab/curva_web.py explica sus campos). Aquí no se mide nada: se pinta lo que
trae. Todo sale en el HTML como SVG, con el planeta a mitad de tránsito y la curva entera; atlas/pieza-transitos.js
solo lo mueve. Solo biblioteca estándar. Pruebas: tools/atlas3/test_transitos.py.
"""
import html
import json
import math
import os
import re

FORMATO = "cabratransit-curva-web-1"
NOMBRE = "curva.json"
MAX_BYTES = 8000
VISIBLES, PLEGAR = 12, 15            # with more than PLEGAR planets the first VISIBLES stay out and the rest folds
ALTO = 160                           # px of the plot; the labels of the hours go below it
W, R = 600, 100                      # units of the plot's viewBox (W x ALTO) and of the star's radius


def esc(s):
    return html.escape(str(s), quote=True)


# ---------------------------------------------------------------- reading and validating
def curva(root, o):
    p = os.path.join(root, "obs", o["slug"], NOMBRE)
    if not os.path.isfile(p):
        return None
    return _leer(p)


def _leer(p):
    """json.load that refuses NaN and Infinity: Python reads them, a browser does not."""
    def no(x):
        raise ValueError(f"{x} no es un número de JSON")
    with open(p, encoding="utf-8") as fh:
        return json.load(fh, parse_constant=no)


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _pm(texto):
    """'0.1476 +/- 0.0046 (estad.) +/- 0.0105 (sist.)' -> [0.1476, 0.0046, 0.0105]"""
    return [float(x) for x in re.findall(r"\d+\.\d+", str(texto))]


def contactos(doc):
    """Distance between centres (in stellar radii) at first contact, and 1 + Rp/R*: they must be equal."""
    g = doc["geometria"]
    x, y = posicion(doc, doc["t14_min"] / 120)
    return math.hypot(x, y), 1 + doc["rp"], g["b"]


def posicion(doc, h):
    """Planet's centre `h` hours after mid-transit, in stellar radii from the star's (circular orbit; drawn above)."""
    g, fi = doc["geometria"], 2 * math.pi * h / 24 / doc["periodo_d"]
    return g["aR"] * math.sin(fi), g["b"] * math.cos(fi)


def errores(doc, ficha):
    """Problems of a curva.json, on its own and against its plate's `facts` (empty = valid)."""
    if not isinstance(doc, dict) or doc.get("formato") != FORMATO:
        return [f"{NOMBRE}: 'formato' debe ser {FORMATO}"]
    e = []
    try:
        g = doc["geometria"]
        numeros = [doc[k] for k in ("rp", "rp_err", "rp_sis", "periodo_d", "t14_min", "t12_min", "bin_min", "caida")]
        numeros += [doc["rp_pub"], g["pub"]["b"], g["b"], g["aR"], g["inc"], *doc["u"], *(x for p in doc["puntos"] for x in p), *(x for p in doc["modelo"] for x in p)]
        if not all(map(_num, numeros)):
            return [f"{NOMBRE}: hay valores que no son números"]
        if not (0 < doc["rp"] < 1 and 0 <= g["b"] < 1 + doc["rp"] and g["aR"] > 1 and doc["periodo_d"] > 0 and len(doc["u"]) == 2
                and doc["t14_min"] > 0 and doc["bin_min"] > 0 and doc["caida"] > 0):
            return [f"{NOMBRE}: geometría imposible"]
        if g["origen"] not in ("ajuste", "publicada") or not isinstance(g["pub"]["ref"], str):
            e.append(f"{NOMBRE}: 'geometria.origen' debe ser 'ajuste' o 'publicada', con la referencia de la publicada")
        if not isinstance(doc["estrella"], str):
            e.append(f"{NOMBRE}: 'estrella' debe ser el nombre de la estrella")
        d, suma, _ = contactos(doc)
        if abs(d - suma) > 5e-3:
            e.append(f"{NOMBRE}: la duración no corresponde a la geometría (contacto a {d:.3f} radios, debería ser {suma:.3f})")
        for clave, largo in (("puntos", 3), ("modelo", 2)):
            t = doc[clave]
            if len(t) < 10 or any(len(p) != largo for p in t) or any(a[0] > b[0] for a, b in zip(t, t[1:])):
                e.append(f"{NOMBRE}: '{clave}' debe tener al menos 10 filas de {largo} números, ordenadas por hora")
        borde = doc["t14_min"] / 120                 # the model goes from just before the first contact to just after the last
        if not (0 <= -borde - doc["modelo"][0][0] < 0.5 and 0 <= doc["modelo"][-1][0] - borde < 0.5):
            e.append(f"{NOMBRE}: el modelo no cubre el tránsito, de contacto a contacto")
        if any(not 0.5 < p[1] < 1.5 or p[2] <= 0 for p in doc["puntos"]):
            e.append(f"{NOMBRE}: hay puntos con un brillo o un error imposibles")
        if abs(1 - min(p[1] for p in doc["modelo"]) - doc["caida"]) > 2e-5 or doc["modelo"][0][1] != 1 or doc["modelo"][-1][1] != 1:
            e.append(f"{NOMBRE}: la caída no es la del modelo, o el modelo no empieza y acaba fuera del tránsito")
        if not all(isinstance(doc["cobertura"][k], bool) for k in ("ingreso", "egreso")):
            e.append(f"{NOMBRE}: 'cobertura' debe decir si hay ingreso y egreso")
        if [n["fecha"] for n in doc["noches"]] != sorted(ficha.get("nights") or []):
            e.append(f"{NOMBRE}: sus noches no son las de la ficha")
        if doc["planeta"] != ficha.get("object"):
            e.append(f"{NOMBRE}: es de {doc['planeta']!r} y la ficha de {ficha.get('object')!r}")
        facts = ficha.get("facts") or {}
        medido = _pm((facts.get("Rp_Rs_conjunto") or facts.get("Rp_Rs") or {}).get("value"))
        if len(medido) != 3 or any(abs(a - b) > 6e-5 for a, b in zip(medido, (doc["rp"], doc["rp_err"], doc["rp_sis"]))):
            e.append(f"{NOMBRE}: su Rp/R* ({doc['rp']} ± {doc['rp_err']} ± {doc['rp_sis']}) no es el de la ficha ({medido})")
        lit = _pm((facts.get("Rp_Rs_literatura") or {}).get("value"))
        if len(lit) != 2 or abs(lit[0] - doc["rp_pub"]) > 6e-5:
            e.append(f"{NOMBRE}: su Rp/R* publicado ({doc['rp_pub']}) no es el de la ficha ({lit})")
        tm = (facts.get("T_mid") or {}).get("value")
        for n in doc["noches"]:
            m = re.search(r"BJD_TDB (\d+\.\d+) \+/- ([\d.]+)", tm.get(n["fecha"], "")) if isinstance(tm, dict) else None
            if isinstance(tm, dict) and (not m or abs(float(m.group(1)) - n["tmid_bjd"]) > 2e-5):
                e.append(f"{NOMBRE}: la hora central del {n['fecha']} no es la de la ficha")
        s = json.dumps(doc, ensure_ascii=False)
        if re.search(r"[A-Za-z]:[\\/]|/home/|/Users/", s):
            e.append(f"{NOMBRE}: lleva rutas de un ordenador; es un fichero público")
    except (KeyError, TypeError, IndexError, AttributeError) as ex:
        e.append(f"{NOMBRE}: falta o sobra algo en su estructura ({type(ex).__name__}: {ex})")
    return e


def errores_paquete(carpeta, ficha):
    """The .json files of an inbox package that this module answers for: curva.json of a transit, optional."""
    p = os.path.join(carpeta, NOMBRE)
    if NOMBRE not in (ficha.get("files") or []) or not os.path.isfile(p):
        return []
    if ficha.get("kind") != "transit":
        return [f"{NOMBRE} solo vale en un tránsito"]
    if os.path.getsize(p) > MAX_BYTES:
        return [f"{NOMBRE} ocupa {os.path.getsize(p)} bytes (máximo {MAX_BYTES})"]
    try:
        return errores(_leer(p), ficha)
    except ValueError as ex:
        return [f"{NOMBRE} no es JSON válido: {ex}"]


# ---------------------------------------------------------------- common scales
def _mediana(v):
    v = sorted(v)
    n = len(v)
    return (v[n // 2] + v[(n - 1) // 2]) / 2


def escala(valores, tope_min, veces):
    """A scale shared by all, that one freak cannot spoil: (base, factor of each). The base is the largest value that is not
    out of line (over `veces` times the median, and over tope_min); what does not fit gets a whole multiple of it (x2, x3...)."""
    tope = max(veces * _mediana(valores), tope_min)
    base = max([v for v in valores if v <= tope] or [min(valores)])
    return base, [max(1, math.ceil(v / base - 1e-9)) for v in valores]


def escalas(docs):
    """(half width in hours, (flux below 1, flux above 1), [(hours factor, flux factor), ...]). The noise of the points counts:
    a shallow transit needs room for them, not only for its model."""
    ruido = [_mediana([p[2] for p in d["puntos"]]) for d in docs]
    t14, ft = escala([d["t14_min"] / 60 for d in docs], 4.0, 2.5)
    pie, fc = escala([d["caida"] + 2.5 * r for d, r in zip(docs, ruido)], 0.045, 3.0)
    pie = math.ceil(pie * 1.04 * 1000) / 1000
    return max(1.0, math.ceil(0.85 * t14 * 2) / 2), (pie, max(0.3 * pie, *(3 * r / f for r, f in zip(ruido, fc)), 0)), list(zip(ft, fc))


def _paso(x, n):
    """Round step (1, 2, 5 x 10^k) that leaves at most n divisions in x."""
    k = 10 ** math.floor(math.log10(x / n))
    return next(k * m for m in (1, 2, 5, 10) if x / (k * m) <= n)


# ---------------------------------------------------------------- drawing
def n1(x):
    s = f"{x:.1f}"
    return s[:-2] if s.endswith(".0") else s


def num(x, dec, lang):
    s = f"{x:.{dec}f}"
    return s.replace(".", ",") if lang == "es" else s


def estrella(doc, ident, extra=""):
    """Star with the limb darkening of the fit and its planet at mid-transit, to scale. viewBox in units of R = 100."""
    u1, u2 = doc["u"]
    paradas = ""
    for r in (0, 0.4, 0.6, 0.75, 0.87, 0.95, 1):
        m = 1 - math.sqrt(1 - r * r)
        paradas += f'<stop offset="{r:g}" stop-opacity="{1 - u1 * m - u2 * m * m:.3f}"/>'
    x, y = posicion(doc, 0)
    fin = max(2.4, 1 + 2 * doc["rp"] + 0.1)
    return (f'<defs><radialGradient id="{ident}">{paradas}</radialGradient></defs>'
            f'<circle class="gab-e" r="{R}" fill="url(#{ident})"/>'
            f'<path class="gab-via" d="M{n1(-fin * R)} {n1(-y * R)}H{n1(fin * R)}"/>{extra}'
            f'<circle class="gab-p" r="{n1(doc["rp"] * R)}" transform="translate({n1(x * R)} {n1(-y * R)})"/>')


def caja_estrella(doc):
    """viewBox of the star: fixed, unless the planet is so big or crosses so high that it would stick out."""
    alto = max(1.18, doc["geometria"]["b"] + doc["rp"] + 0.08)
    ancho = max(2.3, 1 + 2 * doc["rp"] + 0.08)
    return f'{n1(-ancho * R)} {n1(-alto * R)} {n1(2 * ancho * R)} {n1((alto + 1.18) * R)}'


def grafica(doc, H, pie, factores, lang, w, ident):
    """The plot: grid, measured points with their errors, veil of the player, model. Plain px, no viewBox outside: the labels
    keep their size at any width; the inner svg stretches (non-scaling strokes)."""
    ft, fc = factores
    H, pie, techo = H * ft, pie[0] * fc, pie[1] * fc
    X = lambda h: (h + H) / (2 * H) * W
    Y = lambda f: (1 + techo - f) / (techo + pie) * ALTO
    paso = _paso(pie * 100, 4)
    lineas, rotulos = f"M0 {n1(Y(1))}H{W}", ""
    k, ejes = 1, []
    while k * paso < pie * 100 * 0.99:
        y = Y(1 - k * paso / 100)
        lineas += f"M0 {n1(y)}H{W}"
        ejes.append((y, f'−{num(k * paso, 0 if paso >= 1 else 1, lang)} %'))
        k += 1
    th = next(p for p in (_paso(2 * H, n) for n in (5, 8, 12)) if p <= 0.86 * H)       # the labels fit inside
    ticks = (-th, 0, th)
    for t in ticks:
        t_txt = "0 h" if t == 0 else f'{"−" if t < 0 else "+"}{num(abs(t), 0 if th >= 1 else 1, lang)} h'
        lineas += f"M{n1(X(t))} {ALTO}v-6"
        rotulos += f'<text x="{n1(X(t) / W * 100)}%" y="{ALTO + 18}" text-anchor="middle">{t_txt}</text>'
    todos = [p for p in doc["puntos"] if abs(p[0]) <= H]
    pts = [p for p in todos if 0 <= Y(p[1]) <= ALTO]
    # the labels of the drop go at the left edge, or at the right one if they would hide fewer points there
    tapa = lambda lado: sum(lado * h > 0.72 * H and y - 21 <= Y(f) <= y - 1 for h, f, s in pts for y, _ in ejes)
    borde = 'x="100%" dx="-6" text-anchor="end"' if tapa(1) < tapa(-1) else 'x="6"'
    rotulos += "".join(f'<text {borde} y="{n1(y - 5)}">{txt}</text>' for y, txt in ejes)
    # a point beyond the plot is not dropped in silence: a short bar on the edge it left by
    fuera = "".join(f"M{n1(X(h))} {0 if Y(f) < 0 else ALTO}v{7 if Y(f) < 0 else -7}" for h, f, s in todos if (h, f, s) not in {tuple(p) for p in pts})
    fuera = f'<path class="gab-fuera" d="{fuera}"/>' if fuera else ""
    err = "".join(f"M{n1(X(h))} {n1(Y(f + s))}V{n1(Y(f - s))}" for h, f, s in pts)
    med = "".join(f"M{n1(X(h))} {n1(Y(f))}h0" for h, f, s in pts)
    mod = [p for p in doc["modelo"] if abs(p[0]) <= H]
    mod = [(-H, mod[0][1])] + mod + [(H, mod[-1][1])]
    linea = "M" + "L".join(f"{n1(X(h))} {Y(f):.2f}".rstrip("0").rstrip(".") for h, f in mod)
    cob = doc["cobertura"]
    if not (cob["ingreso"] and cob["egreso"]) and pts:      # where a partial transit has no data, it says so
        for a, b in [(0, X(pts[0][0]))] * (not cob["ingreso"]) + [(X(pts[-1][0]), W)] * (not cob["egreso"]):
            rotulos += f'<text class="gab-sin" x="{n1((a + b) / 2 / W * 100)}%" y="{n1(Y(1 - pie * 0.45))}" text-anchor="middle">{w("sin datos", "no data")}</text>'
    alt = w(f'Curva de luz de {doc["planeta"]}: el brillo baja un {num(doc["caida"] * 100, 1, lang)} % durante {num(doc["t14_min"], 0, lang)} minutos',
            f'Light curve of {doc["planeta"]}: the star dims by {num(doc["caida"] * 100, 1, lang)} % for {num(doc["t14_min"], 0, lang)} minutes')
    return (f'<svg class="gab-g vt-pieza" role="img" aria-label="{esc(alt)}"><svg width="100%" height="{ALTO}" viewBox="0 0 {W} {ALTO}" preserveAspectRatio="none">'
            f'<path class="gab-rej" d="{lineas}"/><path class="gab-err" d="{err}"/><path class="gab-med" d="{med}"/>{fuera}'
            f'<rect class="gab-velo" width="0" height="{ALTO}" x="{W}"/><path class="gab-mod" d="{linea}"/>'
            f'<path class="gab-hora" d="M0 0V{ALTO}" transform="translate({W // 2} 0)"/>'
            f'<path class="gab-cur" d="M0 0h0" transform="translate({W // 2} {n1(Y(1 - doc["caida"]))})"/></svg>{rotulos}</svg>')


# ---------------------------------------------------------------- grouping
def _clave(nombre):
    return re.sub(r"[^a-z0-9]", "", nombre.lower())


def grupos(obs, docs):
    """One entry per planet: {plates: [o, ...], doc} with the plate that stands for it first (a curve before none; then more
    nights, then the smaller error, then the newest). Deepest drop first; planets without a curve go last, newest first."""
    por = {}
    for o in obs:
        por.setdefault(_clave(o.get("object") or o["slug"]), []).append(o)
    out = []
    for laminas in por.values():
        laminas.sort(key=lambda o: o.get("date_iso") or "", reverse=True)
        laminas.sort(key=lambda o: (docs[o["slug"]] is None, -len(o.get("nights") or [1]), (docs[o["slug"]] or {}).get("rp_err", 9)))
        out.append({"laminas": laminas, "doc": docs[laminas[0]["slug"]]})
    out.sort(key=lambda g: g["laminas"][0].get("date_iso") or "", reverse=True)
    out.sort(key=lambda g: -g["doc"]["caida"] if g["doc"] else 1)
    return out


def _orientativo(o):
    """The plate itself says so in its row «Rp/R★ medido (orientativo)»."""
    return any("medido" in r[0] and "orientativo" in r[0] for r in (o.get("facts_display") or {}).get("es") or [])


def _cita(o, lang):
    """«Collins et al. 2017», from the plate's row «Rp/R★ publicado», or empty."""
    for et, v in (o.get("facts_display") or {}).get("es") or []:
        m = re.search(r"\((.+)\)\s*$", v) if et == "Rp/R★ publicado" else None
        if m:
            return m.group(1).split(",")[0]
    return ""


# ---------------------------------------------------------------- the cabinet
def gabinete(root, obs, lang, web):
    """HTML of the cabinet for the transits `obs`, or None if none of them has a curve (the page keeps its old grid).
    `web` gives what belongs to build_atlas.py: href(o), fecha(iso), tarjeta(o) (the plain plate card), ret (reticle)."""
    w = lambda es, en: es if lang == "es" else en
    docs = {o["slug"]: curva(root, o) for o in obs}
    for o in obs:
        if docs[o["slug"]]:
            mal = errores(docs[o["slug"]], o)
            if mal:
                raise SystemExit(f"obs/{o['slug']}/{NOMBRE} no vale:\n  " + "\n  ".join(mal))
    if not any(docs.values()):
        return None
    gs = grupos(obs, docs)
    con = [g for g in gs if g["doc"]]
    H, pie, fac = escalas([g["doc"] for g in con])
    casillas = [_casilla(g, H, pie, f, lang, w, web) for g, f in zip(con, fac)]
    casillas += [f'<div class="gab-c gab-c--foto">{web["tarjeta"](g["laminas"][0])}{_otras(g, w, web)}</div>' for g in gs if not g["doc"]]
    borde = any("gab-fuera" in c for c in casillas)
    n, rango = len(gs), H * max(f[0] for f in fac)
    anchos = sorted({g["doc"]["bin_min"] for g in con})
    bins = f"{anchos[0]}" if len(anchos) == 1 else w(f"{anchos[0]} a {anchos[-1]}", f"{anchos[0]} to {anchos[-1]}")
    plegar = n > PLEGAR
    fuera, dentro = (casillas[:VISIBLES], casillas[VISIBLES:]) if plegar else (casillas, [])
    sep = "\n      "
    intro = (w("Cada planeta cruza su estrella a escala: su tamaño y la altura del cruce son los reales. Las curvas comparten ejes, así que se comparan de un vistazo. Los radios van en porcentaje del de su estrella.",
               "Each planet crosses its star to scale: its size and the height of the crossing are the real ones. The curves share their axes, so they compare at a glance. Radii are given as a percentage of the star’s.")
             + (w(" Van de la que más se apaga a la que menos.", " They go from the star that dims most to the one that dims least.") if len(con) > 1 else ""))
    pliegue = (f'\n    <details class="gab-pl">\n      <summary><span class="gab-abre">{w(f"Ver los {n}", f"See all {n}")}</span>'
               f'<span class="gab-cierra">{w(f"Ver solo los {VISIBLES} primeros", f"See only the first {VISIBLES}")}</span></summary>\n      '
               f'<div class="gab-r">{sep}{sep.join(dentro)}\n      </div>\n    </details>') if dentro else ""
    return f"""<div class="gab" data-kind="transit" data-rango="{rango:g}">
    <div class="gab-cab">
      <h3 class="tit-2">{w('Gabinete de <em class="gi">tránsitos</em>', 'Cabinet of <em class="gi">transits</em>')}</h3>
      <p>{intro}</p>
    </div>
    <div class="gab-mandos" role="group" aria-label="{w("Mover el tiempo de todos los tránsitos", "Move the time of every transit")}">
      <button class="btn-linea gab-play" type="button" data-pausa="{w("Pausa", "Pause")}">{w("Reproducir", "Play")}</button>
      <input type="range" min="{-rango:g}" max="{rango:g}" step="0.02" value="0" aria-label="{w("Horas desde el centro del tránsito", "Hours from mid-transit")}" aria-valuetext="{w("centro", "centre")}">
      <output aria-live="off">{w("centro", "centre")}</output>
    </div>
    <ul class="gab-ley">
      <li><i class="gab-l-med" aria-hidden="true"></i>{w(f"Medido: promedios de {bins} min con su error; faltan los de más del doble del error habitual", f"Measured: {bins} min averages with their error; those over twice the usual error are left out")}</li>
      <li><i class="gab-l-mod" aria-hidden="true"></i>{w("Modelo ajustado", "Fitted model")}</li>{"""
      <li><i class="gab-l-fuera" aria-hidden="true"></i>""" + w("Medida fuera de la gráfica", "Measurement beyond the plot") + "</li>" if borde else ""}
    </ul>
    <div class="gab-r gab-r--{min(len(fuera), 3)}">
      {sep.join(fuera)}
    </div>{pliegue}
  </div>"""


def _fechas(o, web):
    ns = o.get("nights") or [o["date_iso"]]
    return " + ".join(web["fecha"](n) for n in ns) if len(ns) <= 3 else f'{web["fecha"](ns[0])} … {web["fecha"](ns[-1])}'


def _otras(g, w, web):
    """The other plates of the same planet."""
    if len(g["laminas"]) < 2:
        return ""
    enl = "".join(f'<li><a href="{web["href"](o)}" data-vt="{o["slug"]}">{w("Lám.", "Pl.")} {o["_lam"]} · {_fechas(o, web)}</a></li>'
                  for o in g["laminas"][1:])
    return f'<div class="gab-otras"><span>{w("Otras láminas de este planeta", "Other plates of this planet")}</span><ul>{enl}</ul></div>'


def _pct(doc, lang):
    e = math.hypot(doc["rp_err"], doc["rp_sis"])
    return f'{num(doc["rp"] * 100, 1, lang)} ± {num(e * 100, 1, lang)} %'


def alt_estrella(doc, lang, w):
    b = num(doc["geometria"]["b"], 2, lang)
    return w(f'{doc["planeta"]} delante de {doc["estrella"]}, a escala: su radio es el {num(doc["rp"] * 100, 1, lang)} % del de la estrella y pasa a {b} radios de su centro',
             f'{doc["planeta"]} in front of {doc["estrella"]}, to scale: its radius is {num(doc["rp"] * 100, 1, lang)} % of the star\'s and it passes {b} radii from its centre')


def _casilla(g, H, pie, f, lang, w, web):
    o, d = g["laminas"][0], g["doc"]
    s, geo, cob = o["slug"], d["geometria"], d["cobertura"]
    falta = (w("faltan ingreso y egreso", "ingress and egress missing") if not (cob["ingreso"] or cob["egreso"]) else
             w("falta el ingreso", "ingress missing") if not cob["ingreso"] else w("falta el egreso", "egress missing") if not cob["egreso"] else "")
    etq = f'<span class="gab-etq">{falta}</span>' if falta else ""
    cita = _cita(o, lang)
    filas = [(w("Caída de brillo, modelo", "Drop in light, model"), f'{num(d["caida"] * 100, 1, lang)} %', ""),
             (w("Radio medido", "Measured radius"), _pct(d, lang), w("orientativo", "indicative") if _orientativo(o) else ""),
             (w("Radio publicado", "Published radius"), f'{num(d["rp_pub"] * 100, 1, lang)} %', cita),
             (w("Duración, modelo", "Duration, model"), f'{num(d["t14_min"], 0, lang)} min', "")]
    dl = "".join(f'<div><dt>{a}</dt><dd>{b}{f" <small>{esc(c)}</small>" if c else ""}</dd></div>' for a, b, c in filas)
    ejes = " · ".join(t for t in (w(f"horas ×{f[0]}", f"hours ×{f[0]}") if f[0] > 1 else "",
                                  w(f"brillo ×{f[1]}", f"light ×{f[1]}") if f[1] > 1 else "") if t)
    ejes = f'<span class="gab-ejes">{w("Otra escala", "Different scale")}: {ejes}</span>' if ejes else ""
    return (f'<article class="gab-c" data-g="{geo["aR"]:g} {d["periodo_d"]:.6g} {geo["b"]:g}" data-h="{H * f[0]:g}">'
            f'<a class="lam gab-a" href="{web["href"](o)}" data-vt="{s}" aria-labelledby="gab-{s}"><span class="lam-marco"><span class="lam-img">'
            f'<svg class="gab-s" viewBox="{caja_estrella(d)}" role="img" aria-label="{esc(alt_estrella(d, lang, w))}">{estrella(d, "gl-" + s)}</svg>'
            f'{grafica(d, H, pie, f, lang, w, s)}{web["ret"]}</span></span>'
            f'<span class="gab-meta"><span>{w("Lám.", "Pl.")} {o["_lam"]}</span><span>{_fechas(o, web)}</span>{etq}</span>'
            f'<h4 class="lam-t" id="gab-{s}">{esc(d["planeta"])}</h4></a>{ejes}<dl class="gab-dl">{dl}</dl>{_otras(g, w, web)}</article>')


# ---------------------------------------------------------------- the crossing, on the plate of a transit
def cruce(root, o, lang):
    """Figure for the plate's ficha: the star, the planet at mid-transit and its outline at the first and last contact.
    It says what the light curve does not show: sizes, height of the crossing and where that height comes from."""
    d = curva(root, o) if o.get("kind") == "transit" else None
    if not d:
        return ""
    w = lambda es, en: es if lang == "es" else en
    g, k = d["geometria"], d["rp"]
    aros = "".join(f'<circle class="gab-c14" r="{n1(k * R)}" cx="{n1(x * R)}" cy="{n1(-y * R)}"/>'
                   for x, y in (posicion(d, -d["t14_min"] / 120), posicion(d, d["t14_min"] / 120)))
    b, bp, ref = num(g["b"], 2, lang), num(g["pub"]["b"], 2, lang), esc(g["pub"]["ref"])
    if g["origen"] == "ajuste":
        geo = w(f'La altura del cruce, {b} radios de la estrella, sale de mi ajuste, que parte de la publicada ({bp}, {ref}).',
                f'The height of the crossing, {b} stellar radii, comes from my fit, which starts from the published one ({bp}, {ref}).')
    else:
        entero = all(d["cobertura"].values())
        geo = w(f'La altura del cruce, {b} radios de la estrella, es en la práctica la publicada ({bp}, {ref}): {"" if entero else "sin el tránsito entero, "}mis datos no la fijan.',
                f'The height of the crossing, {b} stellar radii, is in practice the published one ({bp}, {ref}): {"" if entero else "without the whole transit, "}my data do not set it.')
    lado = w("La fotometría no distingue si pasa por arriba o por abajo; aquí se dibuja arriba.",
             "Photometry cannot tell whether it passes above or below; here it is drawn above.")
    return (f'<figure class="gab-cruce"><svg class="gab-s" viewBox="{caja_estrella(d)}" role="img" aria-label="{esc(alt_estrella(d, lang, w))}">'
            f'{estrella(d, "gl-cruce", aros)}</svg><figcaption><b>{w("El cruce, a escala.", "The crossing, to scale.")}</b> {geo} {lado}</figcaption></figure>\n        ')
