"""
Blind astrometric solution of a published photo against Gaia DR3, and the cielo.json the «vuelo» mode reads.

Only the object's coordinates are needed: scale, rotation, parity and where the object sits in the frame are found.
Method: triangles of neighbouring bright stars (photo and catalogue) are paired by the ratios of their sides; each pair
gives a candidate transform; the one that puts most catalogue stars on photo stars wins and is refined with every star.
Gaia comes from the ESA archive (https, TAP); each query is cached in tools/atlas3/cache/ (not in git).
"""
import hashlib
import json
import os
import re
import time
import urllib.parse
import urllib.request
from itertools import combinations

import numpy as np
from PIL import Image
from scipy import ndimage as nd
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache")
TAP = "https://gea.esac.esa.int/tap-server/tap/sync"
MIN_CASADAS = 20
RADIOS = ((.25, 16.5), (.5, 15), (1, 13.5), (2, 12), (4, 10.5), (8, 9))         # search cone (deg), magnitude limit


class SinSolucion(Exception):
    pass


def grados(coords):
    """'09h55m52.4s', '+69°40′47″' -> degrees."""
    n = lambda s: [float(x) for x in re.findall(r"\d+(?:\.\d+)?", s)]
    h, d = n(coords["ra"]), n(coords["dec"])
    ra = 15 * sum(v / 60 ** i for i, v in enumerate(h))
    de = sum(v / 60 ** i for i, v in enumerate(d))
    return ra, -de if coords["dec"].strip()[0] in "-−–" else de


class SinRed(SinSolucion):
    """Gaia does not answer: says nothing about the photo."""


def gaia(ra, dec, r, gmax, top):
    """Brightest `top` stars of the cone: array (ra, dec, G), epoch 2016.0 (no proper motion applied)."""
    q = (f"SELECT TOP {top} ra,dec,phot_g_mean_mag FROM gaiadr3.gaia_source WHERE phot_g_mean_mag<{gmax:g} AND "
         f"1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',{ra:.4f},{dec:.4f},{r:.4f})) ORDER BY phot_g_mean_mag")
    path = os.path.join(CACHE, "gaia-" + hashlib.sha1(q.encode()).hexdigest()[:16] + ".csv")
    if not os.path.isfile(path):
        data = urllib.parse.urlencode({"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv", "QUERY": q}).encode()
        for espera in (5, 20, 0):                        # the archive answers 503 now and then
            try:
                with urllib.request.urlopen(urllib.request.Request(TAP, data), timeout=75) as f:
                    txt = f.read().decode("utf-8")
                break
            except OSError as ex:
                if not espera:
                    raise SinRed(f"el archivo de Gaia no responde ({ex})") from ex
                time.sleep(espera)
        if not txt.startswith("ra,dec,phot_g_mean_mag"):
            raise SinRed("el archivo de Gaia no devolvió una tabla")
        os.makedirs(CACHE, exist_ok=True)
        with open(path + ".tmp", "w", encoding="utf-8", newline="\n") as f:
            f.write(txt)
        os.replace(path + ".tmp", path)
    with open(path, encoding="utf-8") as f:
        rows = [l.split(",") for l in f.read().splitlines()[1:] if l]
    return np.array(rows, float).reshape(-1, 3)


def tangente(ra, dec, ra0, dec0):
    """Gnomonic projection, degrees: xi to the east, eta to the north. Stars behind the plane come out as nan."""
    a, d, a0, d0 = map(np.radians, (ra, dec, ra0, dec0))
    c = np.sin(d0) * np.sin(d) + np.cos(d0) * np.cos(d) * np.cos(a - a0)
    c = np.where(c > 0.05, c, np.nan)
    return np.degrees(np.c_[np.cos(d) * np.sin(a - a0) / c, (np.cos(d0) * np.sin(d) - np.sin(d0) * np.cos(d) * np.cos(a - a0)) / c])


def del_plano(xi, eta, ra0, dec0):
    x, y, d0 = np.radians(xi), np.radians(eta), np.radians(dec0)
    q = np.cos(d0) - y * np.sin(d0)
    return (ra0 + np.degrees(np.arctan2(x, q))) % 360, np.degrees(np.arctan2(np.sin(d0) + y * np.cos(d0), np.hypot(x, q)))


def detectar(im, n=1500, con_flujo=False):
    """Stars of the photo, brightest first: array (x, y) in px, or (x, y, flux). Knots of a galaxy or a nebula are not round and lonely."""
    a = np.asarray(im.convert("L"), float)
    H, W = a.shape
    bg = nd.median_filter(a[::4, ::4], 21)
    d = a - nd.zoom(bg, (H / bg.shape[0], W / bg.shape[1]), order=1)[:H, :W]
    s = nd.gaussian_filter(d, 1.2)
    sig = 1.4826 * np.median(np.abs(s - np.median(s)))
    m = nd.gaussian_filter(d, 2.0)
    pk = (m == nd.maximum_filter(m, 13)) & (s > max(8 * sig, 5))
    pk[:8] = pk[-8:] = False
    pk[:, :8] = pk[:, -8:] = False
    P = np.argwhere(pk)
    B = 28
    yy, xx = np.mgrid[-B:B + 1, -B:B + 1]
    rr = np.hypot(yy, xx)
    pad = np.pad(d, B, mode="reflect")
    tallas = [(rr < 7, (rr > 11) & (rr < 14), rr < 11, (rr > 6) & (rr < 8), 180, 0),
              (rr < 16, (rr > 23) & (rr < 28), rr < 22, (rr > 14) & (rr < 17), 700, 120)]         # normal star, big saturated one
    out = []
    for y, x in P:
        w = pad[y:y + 2 * B + 1, x:x + 2 * B + 1]
        top = np.median(w[rr < 1.6])
        for nucleo, anillo, todo, cerca, area, minimo in tallas:
            ring = w[anillo]
            # sits on something bright, or is a knot of a ridge (bright on two sides): not an isolated star
            if top < minimo or np.percentile(ring, 75) > 0.3 * top or np.percentile(w[cerca], 88) > 0.5 * top:
                continue
            q = np.clip(w - np.median(ring), 0, None)
            f = q[nucleo].sum()
            cx, cy = (q * xx)[nucleo].sum() / f, (q * yy)[nucleo].sum() / f
            total = q[todo].sum()
            # a star keeps its light together: on PK 164 the real ones spread over < 100 px, the knots of the shell over > 250
            if np.hypot(cx, cy) < 3 and total < area * max(top - np.median(ring), 1):
                out.append((x + cx, y + cy, total))
            break
    out = np.array(sorted(out, key=lambda t: -t[2])).reshape(-1, 3)
    return out[:n] if con_flujo else out[:n, :2]


def _triangulos(P, vecinos=5):
    """Triangles of each star with its neighbours: (ratios of sides, vertices in canonical order)."""
    k = min(vecinos + 1, len(P))
    nb = cKDTree(P).query(P, k)[1]
    T = {tuple(sorted(t)) for row in nb for t in combinations(row.tolist(), 3)}
    T = np.array(sorted(T))
    v = P[T]
    L = np.stack([np.hypot(*(v[:, 1] - v[:, 2]).T), np.hypot(*(v[:, 0] - v[:, 2]).T), np.hypot(*(v[:, 0] - v[:, 1]).T)], 1)
    o = np.argsort(L, 1)                                     # vertex opposite to the shortest side first
    L, T = np.take_along_axis(L, o, 1), np.take_along_axis(T, o, 1)
    # neither needles nor three stars in a row: those do not fix a transform (and a singular matrix stops the whole search)
    ok = (L[:, 0] > 0.12 * L[:, 2]) & (L[:, 0] + L[:, 1] > 1.01 * L[:, 2])
    return (L[ok, :2] / L[ok, 2:3]), T[ok]


def _afin(A, B):
    """X (3x2) with [A 1] X = B, least squares."""
    return np.linalg.lstsq(np.c_[A, np.ones(len(A))], B, rcond=None)[0]


def _candidata(det, cat, W, H, paridad):
    """Best transform sky -> photo found with triangles, or None. paridad: 1 true sky, -1 mirrored, 0 either."""
    inv_d, Td = _triangulos(det)
    inv_c, Tc = _triangulos(cat)
    par = cKDTree(inv_c).query_ball_point(inv_d, 0.008)
    I = np.repeat(np.arange(len(par)), [len(p) for p in par])
    if not len(I):
        return None
    J = np.concatenate([np.array(p, int) for p in par if p])
    A, B = cat[Tc[J]], det[Td[I]]
    M = np.linalg.solve(np.concatenate([A, np.ones(A.shape[:2] + (1,))], 2), B)             # n x 3 x 2
    (a, b), (c, d) = np.moveaxis(M[:, 0], 1, 0), np.moveaxis(M[:, 1], 1, 0)
    det2 = a * d - b * c
    s = a * a + b * b + c * c + d * d
    sim = 2 * np.abs(det2) / s > 0.9985                      # equal scale on both axes, no shear
    if paridad:
        sim &= np.sign(det2) == paridad
    M = M[sim]
    if not len(M):
        return None
    tree = cKDTree(det)
    best = (0, None)
    for m in np.array_split(M, max(1, len(M) // 400)):
        q = np.einsum("ij,njk->nik", np.c_[cat, np.ones(len(cat))], m)
        dentro = (q[..., 0] > 0) & (q[..., 1] > 0) & (q[..., 0] < W) & (q[..., 1] < H)
        dd, j = np.full(dentro.shape, 99.), np.zeros(dentro.shape, int)
        dd[dentro], j[dentro] = tree.query(q[dentro], distance_upper_bound=6)
        k = (dd < 5).sum(1)
        for i in np.argsort(-k):
            if k[i] <= best[0]:
                break
            n = len(np.unique(j[i][dd[i] < 5]))              # a sky shrunk onto one star matches it many times: that is one
            if n > best[0]:
                best = (n, m[i])
    return best


def resolver(im, ra0, dec0, paridad=0, log=print):
    """Solution of the photo `im` that contains (ra0, dec0). Raises SinSolucion. paridad as in _candidata."""
    W, H = im.size
    det = detectar(im)
    if len(det) < MIN_CASADAS:
        raise SinSolucion(f"solo se detectan {len(det)} estrellas en la foto")
    best = (0, None, None)
    for r, g in RADIOS:
        cat = gaia(ra0, dec0, r, g, 500)
        if len(cat) < 80:
            cat = gaia(ra0, dec0, r, g + 2, 500)
        if len(cat) < MIN_CASADAS:
            continue
        P = tangente(cat[:, 0], cat[:, 1], ra0, dec0)
        for nd_, nc in ((40, 60), (40, 120), (40, 250), (80, 250), (80, 500), (150, 500)):
            if nc > 60 and nc / 2 >= len(P):
                continue
            c = _candidata(det[:nd_], P[:nc], W, H, paridad)
            if c and c[0] > best[0]:
                best = (c[0], c[1], r)
        if best[0] >= 12:
            break
    if best[0] < 6:
        raise SinSolucion(f"ningún encaje con Gaia pasa de {best[0]} estrellas")
    sol = refinar(det, best[1], ra0, dec0, W, H, log)
    x, y = a_pixel(sol, ra0, dec0)[0]
    if not (0 <= x <= W and 0 <= y <= H):
        raise SinSolucion(f"la foto casa con el cielo, pero 'coords' cae fuera de ella ({x:.0f}, {y:.0f} px): ¿son las de este objeto?")
    return sol


def refinar(det, X, ra0, dec0, W, H, log=print):
    """Refit with every star, tangent plane moved to the centre of the photo."""
    tree = cKDTree(det)
    c0 = (ra0, dec0)
    for vuelta in range(3):
        J = X[:2].T                                          # px = J @ (xi, eta) + X[2]
        xi, eta = np.linalg.solve(J, np.array([W / 2, H / 2]) - X[2])
        c1 = tuple(float(v) for v in del_plano(xi, eta, *c0))
        esc = 1 / np.sqrt(abs(np.linalg.det(J)))
        if vuelta == 0:
            rad = np.ceil(np.hypot(W, H) / 2 * esc * 1.05 * 100) / 100
            if not 0.01 < rad < 15:
                raise SinSolucion(f"el campo saldría de {2 * rad:.2f}°, imposible")
            cat = gaia(round(c1[0], 3), round(c1[1], 3), rad, 19, 3000)
        # same map, now from the plane tangent at c1: refit on a grid of the photo
        g = np.array([[x, y] for x in (0, W / 2, W) for y in (0, H / 2, H)], float)
        t = np.linalg.solve(J, (g - X[2]).T)
        X = _afin(tangente(*del_plano(t[0], t[1], *c0), *c1), g)
        c0 = c1
        P = tangente(cat[:, 0], cat[:, 1], *c0)
        for tol in (12, 8, 5, 3, 3):
            q = np.c_[P, np.ones(len(P))] @ X
            dd, j = tree.query(q)
            back = cKDTree(q).query(det)[1]
            k = (dd < tol) & (back[np.minimum(j, len(det) - 1)] == np.arange(len(P)))
            if k.sum() < 6:
                raise SinSolucion("el encaje se deshace al afinarlo")
            X = _afin(P[k], det[j[k]])
    q = np.c_[P, np.ones(len(P))] @ X
    dd, j = tree.query(q)
    k = (dd < 3) & (cKDTree(q).query(det)[1][j] == np.arange(len(P)))
    J = X[:2].T
    cd = np.linalg.inv(J)
    # the contract fixes the origin at the centre of the photo; `descentre` says how far X[2] stayed from it, in px
    s = np.linalg.svd(cd)[1]
    esc = float(np.sqrt(abs(np.linalg.det(cd))) * 3600)
    dentro = (q[:, 0] > 0) & (q[:, 1] > 0) & (q[:, 0] < W) & (q[:, 1] < H)
    azar = dentro.sum() * len(det) * np.pi * 9 / (W * H)
    sol = {
        "centro": [float(v) for v in c0], "cd": cd.tolist(), "w": W, "h": H, "casadas": int(k.sum()), "azar": round(float(azar), 1),
        "residuo": round(float(np.sqrt((dd[k] ** 2).mean()) * esc), 2), "escala": round(esc, 4),
        "giro": round(float(np.degrees(np.arctan2(J[0, 1], -J[1, 1])) % 360), 2),   # north, clockwise from «up»
        "espejada": bool(np.linalg.det(cd) < 0), "descentre": round(float(np.hypot(*(X[2] - [W / 2, H / 2]))), 3),
    }
    log(f"  astrometría: {sol['casadas']} estrellas casadas (por azar saldrían {sol['azar']}), residuo {sol['residuo']}″, "
        f"{sol['escala']}″/px, giro {sol['giro']}°, {'ESPEJADA' if sol['espejada'] else 'no espejada'}")
    if sol["casadas"] < MIN_CASADAS or sol["casadas"] < 5 * azar or s[0] / s[1] > 1.02 or sol["residuo"] > 2.5 * esc:
        raise SinSolucion(f"encaje poco fiable: {sol['casadas']} casadas, {azar:.1f} por azar, residuo {sol['residuo']}″, ejes {s[0] / s[1]:.3f}")
    return sol


def cielo_json(sol, crop, tope_kb=25, estrellas=1000):
    """The dictionary of the contract: Gaia stars around the photo (radius = 3 times its long side)."""
    radio = min(3 * max(sol["w"], sol["h"]) * sol["escala"] / 3600, 20)
    ra, de = sol["centro"]
    g = 13.0
    cat = gaia(round(ra, 3), round(de, 3), round(radio, 2), g, estrellas)
    while len(cat) < min(300, estrellas) and g < 18:
        g += 1.5
        cat = gaia(round(ra, 3), round(de, 3), round(radio, 2), g, estrellas)
    st = [[round(float(a), 4), round(float(d), 4), round(float(m), 1)] for a, d, m in cat]
    out = {"v": 1, "centro": [round(ra, 5), round(de, 5)], "cd": [[float(f"{v:.6g}") for v in f] for f in sol["cd"]],
           "w": sol["w"], "h": sol["h"], "crop": [round(v, 1) for v in crop], "estrellas": st,
           "fuente": f"Gaia DR3 (ESA/Gaia/DPAC), gaiadr3.gaia_source; {sol['casadas']} estrellas casadas, residuo {sol['residuo']}″"}
    while len(texto(out).encode()) > tope_kb * 1024 and len(st) > 100:
        del st[-20:]
    return out


def texto(c):
    return json.dumps(c, ensure_ascii=False, separators=(",", ":")) + "\n"


def a_pixel(c, ra, dec):
    """(x, y) px of full.jpg of a point of the sky, with a cielo.json."""
    t = tangente(np.atleast_1d(ra), np.atleast_1d(dec), *c["centro"])
    return np.linalg.solve(np.array(c["cd"]), t.T).T + [c["w"] / 2, c["h"] / 2]


if __name__ == "__main__":
    import sys
    print(json.dumps(resolver(Image.open(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3]), int((sys.argv + [0])[4])), indent=1))
