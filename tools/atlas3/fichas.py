"""
Images of the tool cards (home page and Web tools). The choice is in tools/atlas3/fichas.json; this script crops and
compresses the chosen one of each place into atlas/fichas/ and writes atlas/fichas/fichas.json (sizes and numbers), which
tools/atlas3/herramientas.py reads to write the cards.

    python tools/atlas3/fichas.py                 the chosen image of every place that changed
    python tools/atlas3/fichas.py --todo          all of them again
    python tools/atlas3/fichas.py --borrador      borrador-fichas.html (not committed): every candidate, in the real card

Originals are only read. «nerpio:» paths hang from the folder in tools/atlas3/fichas.local.json (not committed: this repo is public).
Kinds of place:
  disco    CabraPlanes: a square photo and where the disc is in it.
  par      CabraSpace Web: before/after, made with CabraSpace Web itself (tools/atlas3/csw_par.mjs) from three linear masters.
  lineal   AutoGHS: a LINEAR colour master, small. Only the sky level of the three channels is equalised. It is stored as
           e = asinh(k (x - x0)) / asinh(k (1 - x0)) so that 8 bits hold it; the page undoes it exactly and runs autoghs.js on it.
  canales  PixelMath-teca: SII, Ha and OIII, each a grey image with its own black and white point; the page mixes them.
  cielo    Light pollution: no photo; the real stars (Bright Star Catalogue, V < 5.8) around a point, as SVG paths by magnitude.
Needs numpy and Pillow; "par" also needs Node 22+ and Chrome.
"""
import csv
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
from leer_astro import leer                                                          # noqa: E402

CONFIG = os.path.join(HERE, "fichas.json")
LOCAL = os.path.join(HERE, "fichas.local.json")
OUT = "atlas/fichas"
RECETA_V = 1                      # bump it when the processing below changes: everything is made again
ANCHO, ALTO = 800, 480            # par
LIN = (800, 480)                  # lineal: what the page stretches (384 000 px)
CAN = 480                         # canales: side
# Naked-eye limit by Bortle class: middle of the range of each class (5: 5.6-6.0 · 6: 5.1-5.5 · 7: 4.6-5.0 · 8: 4.1-4.5 · 9: 4.0).
# Checked on 23-12-2026: the ranges are those of the usual table (en.wikipedia.org/wiki/Bortle_scale). Bortle himself (Sky & Telescope, February
# 2001; quoted in go-astronomy.com/bortle-scale.htm) gives one figure from class 6 on, the top of each range: 5.5, 5.0, 4.5 and 4.0 or less.
BORTLE = {5: 5.8, 6: 5.3, 7: 4.8, 8: 4.3, 9: 4.0}


def ruta(r, local):
    if r.startswith("nerpio:"):
        if "nerpio" not in local:
            raise FileNotFoundError("falta tools/atlas3/fichas.local.json con la carpeta «nerpio»")
        return os.path.join(local["nerpio"], *r[7:].split("/"))
    return os.path.join(ROOT, *r.split("/"))


def recorte(a, enc, w, h):
    """Crop (centre x, centre y, width; fractions) at the w:h proportion, averaged down to w x h. Clamped to the image."""
    H, W = a.shape[:2]
    cw = min(enc[2] * W, W, H * w / h)
    ch = cw * h / w
    x = min(max(enc[0] * W - cw / 2, 0), W - cw)
    y = min(max(enc[1] * H - ch / 2, 0), H - ch)
    box = (x, y, x + cw, y + ch)
    f = Image.LANCZOS if cw < w else Image.BOX                                       # BOX = plain mean of the pixels: keeps linear data linear
    capas = [a] if a.ndim == 2 else [a[..., i] for i in range(3)]
    r = [np.asarray(Image.fromarray(c.astype(np.float32)).resize((w, h), f, box=box)) for c in capas]
    return r[0] if a.ndim == 2 else np.stack(r, 2)


def cargar(c, local, w, h):
    a = [recorte(leer(ruta(c["ruta"].replace("{}", f), local)), c["encuadre"], w, h) for f in c["canales"]]
    a = [x if x.ndim == 2 else x.mean(2) for x in a]
    return np.stack(a, 2)


def guardar(a, rel, q):
    """float 0..1 (h, w[, 3 or 4]) -> WebP or JPEG 4:4:4 (WebP smooths the noise of the sky into blocks, and the stretch shows them); returns its KB."""
    p = os.path.join(ROOT, *rel.split("/"))
    im = Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))
    if rel.endswith(".jpg"):
        im.save(p, "JPEG", quality=q, subsampling=0, optimize=True)
    else:
        im.save(p, "WEBP", quality=q, method=6)
    return round(os.path.getsize(p) / 1024, 1)


def cielo_fondo(x):
    m = float(np.median(x))
    return m, 1.4826 * float(np.median(np.abs(x - m)))


# ---------------------------------------------------------------- one function per kind
def disco(c, base, local):
    a = recorte(leer(ruta(c["ruta"], local)), c["encuadre"], 600, 600)
    y, x = np.mgrid[0:600, 0:600] / 299.5 - 1
    alfa = np.clip((0.99 - np.hypot(x, y)) / 0.14, 0, 1)                              # the sky around the disc fades out: no square edge on the card
    return {"img": base + ".webp", "w": 600, "h": 600, "disco": c["disco"], "kb": guardar(np.dstack([a, alfa]), base + ".webp", 82)}


def fits(a, path):
    """Minimal FITS, Float32, three planes, bottom-up: what CabraSpace Web reads."""
    h, w = a.shape[:2]
    cards = [f"{k:<8}= {v:>20}" for k, v in (("SIMPLE", "T"), ("BITPIX", -32), ("NAXIS", 3), ("NAXIS1", w), ("NAXIS2", h), ("NAXIS3", 3))]
    head = "".join(x.ljust(80) for x in cards + ["END"]).encode()
    data = np.moveaxis(a[::-1], 2, 0).astype(">f4").tobytes()
    with open(path, "wb") as f:
        f.write(head.ljust(-(-len(head) // 2880) * 2880) + data.ljust(-(-len(data) // 2880) * 2880, b"\0"))


def par(c, base, local):
    a = cargar(c, local, ANCHO, ALTO)
    with tempfile.TemporaryDirectory() as t:
        f = [os.path.join(t, n) for n in ("lineal.fits", "antes.png", "despues.png")]
        fits(a, f[0])
        subprocess.run(["node", os.path.join(HERE, "csw_par.mjs"), *f, json.dumps(c.get("receta", {}))], check=True)
        r = {"w": ANCHO, "h": ALTO, "kb": 0}
        for k, p in (("antes", f[1]), ("despues", f[2])):
            im = np.asarray(Image.open(p).convert("RGB"), np.float32) / 255
            if im.shape[:2] != (ALTO, ANCHO):
                raise ValueError(f"CabraSpace Web devolvió {im.shape[1]}x{im.shape[0]}, no {ANCHO}x{ALTO}")
            r[k] = f"{base}-{k}.webp"
            r["kb"] += guardar(im, r[k], 60 if k == "antes" else 80)
    return r


def lineal(c, base, local):
    a = cargar(c, local, *LIN)
    st = [cielo_fondo(a[..., i]) for i in range(3)]
    lo = min(m for m, _ in st)
    a = a - np.array([m - lo for m, _ in st], np.float32)                            # same sky level in the three channels; nothing else
    a = np.clip(a / float(a.max()), 0, 1)                                            # as AutoGHS does when it loads a file (normalizeByMax)
    m, s = zip(*(cielo_fondo(a[..., i]) for i in range(3)))
    x0 = max(0.0, min(m) - 8 * max(s))
    lo, hi = 1.0, 1e7                                                                # k: one sigma of sky noise = 3 levels of 255
    for _ in range(60):
        k = math.sqrt(lo * hi)
        lo, hi = (k, hi) if min(s) * k / math.asinh(k * (1 - x0)) * 255 < 3 else (lo, k)
    e = np.arcsinh(k * np.maximum(a - x0, 0)) / math.asinh(k * (1 - x0))
    return {"img": base + ".jpg", "w": LIN[0], "h": LIN[1], "k": round(k, 3), "x0": round(x0, 8), "kb": guardar(e, base + ".jpg", 93)}


def canales(c, base, local):
    a, r = cargar(c, local, CAN, CAN), {"w": CAN, "h": CAN, "kb": 0}
    for i, k in enumerate(("sii", "ha", "oiii")):
        x = a[..., i]
        m, s = cielo_fondo(x)
        z = float(np.percentile(x, 99.7))
        r[k] = f"{base}-{k}.webp"
        r["kb"] += guardar(0.05 + 0.95 * (x - m) / max(z - m, 1e-4), r[k], 80)
    return r


def cielo(c, base, local):
    """viewBox 640 x 400; stereographic around the centre; one path per magnitude step, so that CSS alone can put each class out."""
    W, H = 640, 400
    esc = W / c["ancho"]
    ra0, d0 = (math.radians(v) for v in c["centro"])

    def xy(ra, de):
        a, d = math.radians(ra) - ra0, math.radians(de)
        q = 1 + math.sin(d0) * math.sin(d) + math.cos(d0) * math.cos(d) * math.cos(a)
        q = 2 / max(q, 1e-6) * 180 / math.pi * esc
        return (W / 2 - q * math.cos(d) * math.sin(a), H / 2 - q * (math.cos(d0) * math.sin(d) - math.sin(d0) * math.cos(d) * math.cos(a)))

    st, nombre = [], {}
    with open(os.path.join(ROOT, "tools/atlas2/datos/bsc5_v58.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            x, y = xy(float(r["ra"]), float(r["dec"]))
            nombre[re.sub(r"^\s*\d*\s*", "", r["name"]).replace("  ", " ")] = (x, y)
            if 0 <= x <= W and 0 <= y <= H:
                st.append((x, y, float(r["vmag"])))
    lim = sorted(BORTLE.values())                                                    # 4.0 4.3 4.8 5.3 5.8
    pasos = [-2, 1.0, 1.8, 2.4, 3.0, 3.5] + lim
    capas = []
    for a, b in zip(pasos, pasos[1:]):
        en = [s for s in st if a < s[2] <= b]
        if en:
            capas.append({"r": round(max(1.5, (6.9 - (max(a, 0) + b) / 2) * 1.32), 1), "desde": b, "d": "".join(f"M{x:.0f} {y:.0f}h0" for x, y, _ in en)})
    lineas = "".join("M" + "L".join("{:.0f} {:.0f}".format(*nombre[n]) for n in L) for L in c["lineas"])
    return {"capas": capas, "lineas": lineas, "n": {str(k): sum(s[2] <= v for s in st) for k, v in BORTLE.items()}, "total": len(st),
            "lim": {str(k): v for k, v in BORTLE.items()}, "ancho": c["ancho"], "alto": round(c["ancho"] * H / W), "kb": 0}


TIPOS = {"disco": disco, "par": par, "lineal": lineal, "canales": canales, "cielo": cielo}


def hacer(num, letra, sitio, local, carpeta):
    c = sitio["candidatas"][letra]
    base = f"{carpeta}/{num.replace('.', '-')}{letra}"
    r = TIPOS[sitio["tipo"]](c, base, local)
    r.update({k: c[k] for k in ("alt", "zona", "objeto") if k in c}, elegida=letra)
    print(f"  {num}{letra}  {c['nombre']}: {r['kb']:.0f} KB")
    return r


def firma(sitio, letra):
    return hashlib.sha1(json.dumps([RECETA_V, sitio["tipo"], letra, sitio["candidatas"][letra]], sort_keys=True).encode()).hexdigest()[:12]


def main():
    conf = {k: v for k, v in json.load(open(CONFIG, encoding="utf-8")).items() if not k.startswith("_")}
    local = json.load(open(LOCAL, encoding="utf-8")) if os.path.exists(LOCAL) else {}
    borrador = "--borrador" in sys.argv
    carpeta = "borrador-fichas" if borrador else OUT
    gen = os.path.join(ROOT, *carpeta.split("/"), "fichas.json")
    os.makedirs(os.path.dirname(gen), exist_ok=True)
    hecho = json.load(open(gen, encoding="utf-8")) if os.path.exists(gen) else {}
    fallos = 0
    for num, sitio in conf.items():
        if sitio["elegida"] not in sitio["candidatas"]:
            sys.exit(f"{num}: «{sitio['elegida']}» no está entre sus candidatas ({', '.join(sitio['candidatas'])})")
        for letra in (sitio["candidatas"] if borrador else [sitio["elegida"]]):
            clave, f = (num + letra if borrador else num), firma(sitio, letra)
            if hecho.get(clave, {}).get("firma") == f and "--todo" not in sys.argv:
                continue
            try:
                hecho[clave] = {**hacer(num, letra, sitio, local, carpeta), "firma": f}
            except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as e:     # keeps what there was: a missing disc never empties a card
                fallos += 1
                print(f"  {num}{letra}  SIN HACER, se queda la anterior: {e}")
    vivos = {num + x for num, s in conf.items() for x in s["candidatas"]} if borrador else set(conf)
    hecho = {k: v for k, v in hecho.items() if k in vivos}
    with open(gen, "w", encoding="utf-8", newline="\n") as f:
        json.dump(hecho, f, ensure_ascii=False, indent=1)
        f.write("\n")
    usados = {os.path.basename(v) for d in hecho.values() for v in d.values() if isinstance(v, str) and v.endswith((".webp", ".jpg"))}
    for x in os.listdir(os.path.dirname(gen)):                                       # images of a choice that is no longer the chosen one
        if re.fullmatch(r"10-\d[a-z](-\w+)?\.(webp|jpg)", x) and x not in usados:
            os.remove(os.path.join(os.path.dirname(gen), x))
    print(f"{carpeta}: {len(hecho)} sitios, {sum(v['kb'] for v in hecho.values()):.0f} KB" + (f" · {fallos} sin hacer" if fallos else ""))
    if borrador:
        import herramientas
        herramientas.borrador(conf, hecho)
    sys.exit(1 if fallos else 0)


if __name__ == "__main__":
    main()
