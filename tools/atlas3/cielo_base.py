"""
Writes atlas/cielo-base.json: the naked-eye sky shared by every deep-sky plate in «vuelo» mode.

    python tools/atlas3/cielo_base.py                 from the data already in the repo
    python tools/atlas3/cielo_base.py --traer <dir>   first rebuilds tools/atlas3/datos/constelaciones.json from the
                                                      three d3-celestial files downloaded in <dir>

Sources: stars, Bright Star Catalogue V/50 (tools/atlas2/datos/bsc5_v58.csv); constellation figures and names of stars and
constellations, d3-celestial (Olaf Frohn, BSD 3-Clause; licence next to the data).

Format, everything J2000:
  estrellas  flat list [ra, dec, mag, ra, dec, mag, …], integers: hundredths of a degree and tenths of a magnitude, brightest first
  nombres    [[number of the star in `estrellas` (0, 1, 2…), "nombre", "name in English"], …]
  lineas     {"UMa": [[ra, dec, ra, dec, …], …]}: polylines in hundredths of a degree; ra may go beyond 0-36000 so that no
             line jumps across 0h
  const      {"UMa": ["Osa Mayor", "Ursa Major", ra, dec]}: names and centre of the figure (hundredths of a degree)
"""
import csv
import json
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DATOS = os.path.join(HERE, "datos", "constelaciones.json")
OUT = os.path.join(ROOT, "atlas", "cielo-base.json")
MAG, MAG_NOMBRE = 5.5, 2.5
TAMBIEN = {"Megrez", "Thuban", "Albireo", "Alcyone", "Cor Caroli", "Vindemiatrix", "Sadalsuud", "Rastaban", "Algenib", "Sheratan", "Tarazed"}      # fainter, but they help
# d3-celestial's Spanish is literal in places («Carnero», «Bastón»): the usual names
ES_CONST = {"Ari": "Aries", "Tau": "Tauro", "Gem": "Géminis", "Cnc": "Cáncer", "Leo": "Leo", "Vir": "Virgo", "Lib": "Libra", "Sco": "Escorpio",
            "Psc": "Piscis", "Com": "Cabellera de Berenice", "CVn": "Perros de Caza", "Lep": "Liebre", "Oct": "Octante", "Cae": "Buril", "Dor": "Dorada",
            "Car": "Quilla", "Equ": "Caballo Menor", "Pic": "Pintor", "Vul": "Zorra", "Mon": "Unicornio"}
EN_CONST = {"Ser": "Serpens"}
ESTRELLA = {"Toliman": ("Alfa Centauri", "Alpha Centauri"), "Murzim": ("Mirzam", "Mirzam"), "Ksora": ("Ruchbah", "Ruchbah"), "Men": None}
GRIEGO = dict(zip("Alp Bet Gam Del Eps Zet Eta The Iot Kap Lam Mu Nu Xi Omi Pi Rho Sig Tau Ups Phi Chi Psi Ome".split(), "αβγδεζηθικλμνξοπρστυφχψω"))


def traer(d):
    """Keeps of the original files only what is used."""
    J = lambda n: json.load(open(os.path.join(d, n), encoding="utf-8"))
    out = {"fuente": "d3-celestial, https://github.com/ofrohn/d3-celestial (BSD 3-Clause, © 2015 Olaf Frohn)", "const": {}, "estrellas": []}
    nom = {f["id"]: f["properties"] for f in J("constellations.json")["features"]}
    for f in J("constellations.lines.json")["features"]:
        p = nom[f["id"]]
        out["const"][f["id"]] = {"es": p.get("es") or p["name"], "en": p["name"], "lineas": f["geometry"]["coordinates"]}
    for s in J("starnames.json").values():
        if s["name"] and s.get("c"):
            out["estrellas"].append([s["c"], s["bayer"], s["flam"], s.get("es") or s["name"], s["name"]])
    os.makedirs(os.path.dirname(DATOS), exist_ok=True)
    with open(DATOS, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")


def main():
    if sys.argv[1:2] == ["--traer"]:
        traer(sys.argv[2])
    D = json.load(open(DATOS, encoding="utf-8"))
    st = [r for r in csv.DictReader(open(os.path.join(ROOT, "tools/atlas2/datos/bsc5_v58.csv"), encoding="utf-8")) if float(r["vmag"]) <= MAG]
    st.sort(key=lambda r: float(r["vmag"]))
    flat = [n for r in st for n in (round(float(r["ra"]) * 100) % 36000, round(float(r["dec"]) * 100), round(float(r["vmag"]) * 10))]
    propio = {}
    for c, bayer, flam, es, en in D["estrellas"]:
        if bayer:
            propio.setdefault((c, re.sub(r"\d", "", bayer)), (es, en))
        if flam:
            propio[c, flam] = (es, en)
    nombres = []
    for i, r in enumerate(st):
        if float(r["vmag"]) > 4:
            break
        m = re.match(r"\s*(\d+)?\s*([A-Z][a-z]{1,2})?\s*\d?\s*([A-Z][A-Za-z]{2})$", r["name"].split(",")[-1])
        if m:
            q = propio.get((m[3], m[1])) or propio.get((m[3], GRIEGO.get(m[2])))
            q = q and ESTRELLA.get(q[0], q)
            if q and (float(r["vmag"]) <= MAG_NOMBRE or q[1] in TAMBIEN) and q not in [tuple(x[1:]) for x in nombres]:
                nombres.append([i, *q])
    lineas, const = {}, {}
    for k, c in D["const"].items():
        L, pts = [], []
        for l in c["lineas"]:
            a = np.array(l, float)
            a[:, 0] = np.degrees(np.unwrap(np.radians(a[:, 0])))
            L.append([int(v) for v in np.round(a * 100).ravel()])
            pts.append(a)
        lineas[k] = L
        a = np.radians(np.concatenate(pts))
        v = np.c_[np.cos(a[:, 1]) * np.cos(a[:, 0]), np.cos(a[:, 1]) * np.sin(a[:, 0]), np.sin(a[:, 1])].mean(0)
        const[k] = [ES_CONST.get(k, c["es"]).replace("\u2005", " "), EN_CONST.get(k, c["en"]), round(float(np.degrees(np.arctan2(v[1], v[0])) % 360) * 100), round(float(np.degrees(np.arctan2(v[2], np.hypot(v[0], v[1])))) * 100)]
    out = {"v": 1, "estrellas": flat, "nombres": nombres, "lineas": lineas, "const": const,
           "fuente": "Estrellas: Bright Star Catalogue (V/50). Figuras y nombres: d3-celestial, © 2015 Olaf Frohn, licencia BSD de 3 cláusulas"}
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n")
    # how far each vertex of a figure is from a star of the list
    S = np.radians(np.array(flat, float).reshape(-1, 3)[:, :2] / 100)
    V = np.radians(np.concatenate([np.array(l, float).reshape(-1, 2) for L in lineas.values() for l in L]) / 100)
    cos = np.sin(S[:, 1])[None] * np.sin(V[:, 1])[:, None] + np.cos(S[:, 1])[None] * np.cos(V[:, 1])[:, None] * np.cos(S[:, 0][None] - V[:, 0][:, None])
    d = np.degrees(np.arccos(np.clip(cos.max(1), -1, 1)))
    print(f"cielo-base.json: {len(st)} estrellas, {len(nombres)} nombres, {len(lineas)} constelaciones, {os.path.getsize(OUT) / 1024:.1f} KB; "
          f"{(d < 0.1).mean():.0%} de los {len(d)} vértices caen a menos de 0,1° de una estrella")


if __name__ == "__main__":
    main()
