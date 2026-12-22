"""
Pruebas del gabinete de tránsitos: lo publicado (cada curva.json contra su ficha), lo dibujado (se mide el SVG que sale) y
el publicador. Las mutaciones rompen el código de verdad y exigen que la batería se ponga en rojo. Sin discos externos:

    python -m pytest tools/atlas3/test_transitos.py -q

Contra los CSV de las noches lo prueba CabraTransit (tools/test_curva_web.py), que es quien hace el fichero, y
`python tools/atlas3/curva_web.py --comprobar` dice si lo publicado sigue siendo lo que sale de los datos.
"""
import copy
import json
import math
import os
import re
import sys
import types

import pytest

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
import build_atlas as ba  # noqa: E402
import publish_from_inbox as pub  # noqa: E402
from atlas3 import transitos as tr  # noqa: E402

ROOT = ba.ROOT
OBS = [o for o in ba.load_obs() if o["kind"] == "transit"]
CON = [o for o in OBS if tr.curva(ROOT, o)]
WEB = {"href": lambda o: ba.obs_page(o), "fecha": lambda i: i, "ret": "", "tarjeta": lambda o: f'<a class="lam">{o["slug"]}</a>'}


def dibujo(m, doc):
    """Reads back a cell's SVG: star and planet radii and centre, model line and points in hours and flux."""
    H, pie, fac = m.escalas([doc])
    svg = m.estrella(doc, "x") + m.grafica(doc, H, pie, fac[0], "es", lambda es, en: es, "x")
    R = float(re.search(r'class="gab-e" r="([\d.]+)"', svg).group(1))
    r, x, y = map(float, re.search(r'class="gab-p" r="([\d.]+)" transform="translate\(([-\d.]+) ([-\d.]+)\)"', svg).groups())
    rej = [float(v) for v in re.findall(r"M0 ([-\d.]+)H", svg)]                 # flux 1, then each step
    paso = float(re.search(r">−([\d,]+) %<", svg).group(1).replace(",", ".")) / 100
    fl = lambda v: 1 - (v - rej[0]) / (rej[1] - rej[0]) * paso
    ho = lambda v: v / m.W * 2 * H - H
    mod = [tuple(map(float, p.split())) for p in re.search(r'class="gab-mod" d="M([^"]+)"', svg).group(1).split("L")]
    pts = re.findall(r"M([-\d.]+) ([-\d.]+)h0", re.search(r'class="gab-med" d="([^"]*)"', svg).group(1))
    return dict(k=r / R, b=-y / R, x=x / R, H=H, modelo=[(ho(a), fl(c)) for a, c in mod], puntos=[(ho(float(a)), fl(float(c))) for a, c in pts],
                alto=[c for _, c in mod] + [float(c) for _, c in pts])


def comprobar(m, o):
    d = m.curva(ROOT, o)
    assert m.errores(d, o) == []
    g = dibujo(m, d)
    assert abs(g["k"] - d["rp"]) < 1e-3 and abs(g["b"] - d["geometria"]["b"]) < 1e-3 and g["x"] == 0
    for h in (-d["t14_min"] / 120, d["t14_min"] / 120):                          # outer contacts, edge to edge
        assert abs(math.hypot(*m.posicion(d, h)) - (1 + d["rp"])) < 3e-3
    assert abs(1 - min(f for _, f in g["modelo"]) - d["caida"]) < 2e-4           # the drop drawn is the one measured
    dentro = [p for p in d["puntos"] if abs(p[0]) <= g["H"]]
    assert len(dentro) == len(g["puntos"]) > 20
    for (h, f, _), (hd, fd) in zip(dentro, g["puntos"]):
        assert abs(h - hd) < 6e-3 and abs(f - fd) < 3e-4
    assert all(0 <= v <= m.ALTO for v in g["alto"]), "algo medido se sale de la gráfica"


@pytest.mark.parametrize("o", CON, ids=lambda o: o["slug"])
def test_publicado(o):
    comprobar(tr, o)
    assert os.path.getsize(os.path.join(ROOT, "obs", o["slug"], tr.NOMBRE)) <= tr.MAX_BYTES
    assert f"{o['slug']}/{tr.NOMBRE}" in o["files"] and all(tr.NOMBRE not in str(m) for m in o["media"])


def test_escala_comun_en_las_publicadas():
    """Today every planet shares both scales: no factor, and no point of any curve falls outside."""
    docs = [tr.curva(ROOT, o) for o in CON]
    H, (pie, techo), fac = tr.escalas(docs)
    assert set(fac) == {(1, 1)}
    assert all(1 - pie <= p[1] <= 1 + techo for d in docs for p in d["puntos"] if abs(p[0]) <= H)


def test_punto_fuera_de_la_grafica_se_marca():
    d = copy.deepcopy(tr.curva(ROOT, CON[0]))
    ref = tr.grafica(d, 3, (0.04, 0.012), (1, 1), "es", lambda es, en: es, "x")
    d["puntos"][20][1], d["puntos"][30][1] = 1.05, 0.9
    g = tr.grafica(d, 3, (0.04, 0.012), (1, 1), "es", lambda es, en: es, "x")
    assert "gab-fuera" not in ref and re.search(r'gab-fuera" d="M[\d.]+ 0v7M[\d.]+ 160v-7"', g)


MUTACIONES = {
    "planeta más grande": ('n1(doc["rp"] * R)', 'n1(doc["rp"] * R * 1.1)'),
    "cruce por el centro": ('g["b"] * math.cos(fi)', "0"),
    "órbita sin el periodo": ('/ 24 / doc["periodo_d"]', "/ 24"),
    "brillo a otra escala": ("Y = lambda f: (1 + techo - f) / (techo + pie)", "Y = lambda f: (1 + techo - f) / (techo + pie) * (1 if f > .99 else .9)"),
    "horas corridas": ("X = lambda h: (h + H)", "X = lambda h: (h + H + .1)"),
    "pie corto": ("math.ceil(pie * 1.04 * 1000) / 1000", "pie * .6"),
}


@pytest.mark.parametrize("que", MUTACIONES)
def test_mutaciones(que):
    viejo, nuevo = MUTACIONES[que]
    src = open(tr.__file__, encoding="utf-8").read()
    assert viejo in src, f"la mutación «{que}» ya no casa con el código"
    m = types.ModuleType("transitos_roto")
    exec(compile(src.replace(viejo, nuevo), "transitos_roto", "exec"), m.__dict__)
    rojas = 0
    for o in CON:
        try:
            comprobar(m, o)
        except AssertionError:
            rojas += 1
    assert rojas, f"la batería no ve la mutación «{que}»"


# ---------------------------------------------------------------- it grows by itself
def fingir(monkeypatch, docs):
    monkeypatch.setattr(tr, "curva", lambda root, o: docs.get(o["slug"]))


def otro(i, **cambios):
    o, d = copy.deepcopy(CON[0]), copy.deepcopy(tr.curva(ROOT, CON[0]))
    o.update(slug=f"falso{i}", object=f"Falso-{i} b")
    d.update(planeta=o["object"], **cambios)
    return o, d


@pytest.mark.parametrize("n", [1, 2, 6, 15, 16, 25, 60])
def test_rejilla_de_n_planetas(monkeypatch, n):
    pares = [otro(i) for i in range(n)]
    fingir(monkeypatch, {o["slug"]: d for o, d in pares})
    h = tr.gabinete(ROOT, [o for o, _ in pares], "es", WEB)
    assert h.count('<article class="gab-c"') == n and ("<details" in h) == (n > tr.PLEGAR)
    if n > tr.PLEGAR:
        assert f"Ver los {n}" in h and h.split("<details")[0].count("<article") == tr.VISIBLES


def test_uno_descomunal_no_rompe_la_escala(monkeypatch):
    normales = [tr.curva(ROOT, o) for o in CON]
    raro = copy.deepcopy(normales[0])
    raro["t14_min"], raro["caida"] = 900, 0.13
    a, b = tr.escalas(normales), tr.escalas(normales + [raro])
    assert a[0] == b[0] and a[1] == b[1] and b[2][:-1] == a[2]        # the others do not notice
    ft, fc = b[2][-1]
    assert ft > 1 and fc > 1 and ft * b[0] > 7.5 and fc * b[1][0] > 0.13    # and it fits whole in its own
    o, d = otro(1)
    d["caida"] = 0.13
    h = tr._casilla({"laminas": [dict(o, _lam="I")], "doc": d}, 3, (0.04, 0.012), (1, 4), "es", lambda es, en: es, WEB)
    assert "Otra escala: brillo ×4" in h


def test_laminas_del_mismo_planeta_y_laminas_sin_curva(monkeypatch):
    a, da = otro(1)
    b, db = dict(copy.deepcopy(a), slug="falso1-otra", nights=["2026-01-01"]), None
    c, _ = otro(2)
    fingir(monkeypatch, {a["slug"]: da, b["slug"]: db})
    h = tr.gabinete(ROOT, [b, c, a], "es", WEB)
    assert h.count("<article") == 1 and 'data-vt="falso1-otra"' in h and "Otras láminas de este planeta" in h
    assert '<a class="lam">falso2</a>' in h and h.index("<article") < h.index("falso2")
    fingir(monkeypatch, {})
    assert tr.gabinete(ROOT, [a, b, c], "es", WEB) is None              # no curve at all: the page keeps its grid


def test_orden_de_mas_a_menos_profundo():
    gs = tr.grupos(OBS, {o["slug"]: tr.curva(ROOT, o) for o in OBS})
    caidas = [g["doc"]["caida"] for g in gs if g["doc"]]
    assert caidas == sorted(caidas, reverse=True) and len({g["laminas"][0]["object"] for g in gs}) == len(gs)


def test_los_textos_del_json_van_escapados(monkeypatch):
    o, d = otro(1)
    d["geometria"]["pub"]["ref"] = d["estrella"] = d["planeta"] = "<img src=x>"
    fingir(monkeypatch, {o["slug"]: d})
    assert "<img" not in tr.cruce(ROOT, o, "es") + tr.cruce(ROOT, o, "en")
    assert "<img" not in tr._casilla({"laminas": [dict(o, _lam="I")], "doc": d}, 3, (0.04, 0.012), (1, 1), "es", lambda es, en: es, WEB)


def test_parcial_por_los_dos_lados_y_geometria_publicada():
    o, d = otro(1)
    d["geometria"]["origen"] = "publicada"
    d["cobertura"] = {"ingreso": False, "egreso": False}
    h = tr._casilla({"laminas": [dict(o, _lam="I")], "doc": d}, 3, (0.04, 0.012), (1, 1), "es", lambda es, en: es, WEB)
    assert "faltan ingreso y egreso" in h and h.count("sin datos") == 2


def test_planeta_enorme_cabe_en_su_figura(monkeypatch):
    o, d = otro(1)
    d["rp"], d["geometria"]["b"] = 0.95, 0.1
    d["t14_min"] = 24 * 60 * d["periodo_d"] / math.pi * math.asin(math.sqrt((1.95 ** 2 - 0.01) / (d["geometria"]["aR"] ** 2 - 0.01)))
    fingir(monkeypatch, {o["slug"]: d})
    f = tr.cruce(ROOT, o, "es")
    x0, _, an, _ = map(float, re.search(r'viewBox="([^"]+)"', f).group(1).split())
    for r, cx in re.findall(r'gab-c14" r="([\d.]+)" cx="([-\d.]+)"', f):
        assert x0 <= float(cx) - float(r) and float(cx) + float(r) <= x0 + an


# ---------------------------------------------------------------- the publisher
def paquete(tmp_path, cambia_doc=None, cambia_ficha=None, texto=None):
    o = next(x for x in CON if x["slug"] == "qatar1b-2026-09-22")
    f = {k: v for k, v in copy.deepcopy(o).items() if not k.startswith("_")}
    sin = lambda p: p.rsplit("/", 1)[-1]
    f["files"] = [sin(x) for x in f["files"]]
    f["thumb"], f["og"] = sin(f["thumb"]), sin(f["og"])
    for m in f["media"]:
        for k in ("src", "poster"):
            if m.get(k):
                m[k] = sin(m[k])
    d = tmp_path / f["slug"]
    d.mkdir()
    for n in f["files"]:
        (d / n).write_bytes(b"x")
    doc = tr.curva(ROOT, o)
    (cambia_doc or (lambda x: None))(doc)
    (cambia_ficha or (lambda x: None))(f)
    (d / tr.NOMBRE).write_text(texto or json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return pub.validate(str(d), f, set())


def test_publicador_acepta_el_paquete_con_curva(tmp_path):
    assert paquete(tmp_path) == []


@pytest.mark.parametrize("motivo, kw", {
    "no es el de la ficha": dict(cambia_doc=lambda d: d.update(rp=0.15)),
    "duración no corresponde": dict(cambia_doc=lambda d: d.update(t14_min=140)),
    "caída no es la del modelo": dict(cambia_doc=lambda d: d.update(caida=0.05)),
    "noches no son las de la ficha": dict(cambia_doc=lambda d: d["noches"][0].update(fecha="2026-09-23")),
    "ordenadas por hora": dict(cambia_doc=lambda d: d["puntos"].reverse()),
    "no son números": dict(cambia_doc=lambda d: d["puntos"][3].__setitem__(1, "0.99")),
    "rutas de un ordenador": dict(cambia_doc=lambda d: d["fuente"].update(ficheros=["E:\\noche\\x.csv"])),
    "falta o sobra algo": dict(cambia_doc=lambda d: d.pop("geometria")),
    "hay valores que no son números": dict(cambia_doc=lambda d: d["geometria"]["pub"].update(b="<b>0.6</b>")),
    "'formato' debe ser": dict(texto="[]"),
    "no es JSON válido": dict(texto="{"),
    "NaN no es un número": dict(cambia_doc=lambda d: d["noches"][0].update(tmid_err_min=float("nan"))),
    "el modelo no cubre el tránsito": dict(cambia_doc=lambda d: d.update(modelo=[[h + 10, f] for h, f in d["modelo"]])),
    "geometría imposible": dict(cambia_doc=lambda d: d.update(t14_min=-d["t14_min"])),
    "'estrella'": dict(cambia_doc=lambda d: d.pop("estrella")),
    "máximo 8000": dict(cambia_doc=lambda d: d.update(relleno="x" * 9000)),
    "no es un fichero de datos conocido": dict(cambia_ficha=lambda f: f.update(kind="deep-sky")),
}.items(), ids=lambda x: x if isinstance(x, str) else "")
def test_publicador_rechaza(tmp_path, motivo, kw):
    e = paquete(tmp_path, **kw)
    assert any(motivo in x for x in e), e
