"""
Line engraving of a deep-sky photo, same framing as crop.jpg, saved as an alpha mask (grabado.webp, 1600 px wide).

Each object chooses its «trama» (hatching) and its parameters in tools/atlas3/ajustes_dso.json. Lengths in px of the
1600 px image; positions as fractions of the crop. Tramas:
  disco    lines along the axis of an inclined galaxy, plus a fan of lines for the outflow (M82)
  buril    strokes that follow the filaments and turn around the centre, thicker where there is more light (planetary
           nebulae, shells, any diffuse object: the default)
  anillos  rings around the centre whose thickness is the light and which bend with the relief
  punteado stippling: dots, closer where there is more light
Ink = light: the page paints the mask with one of its tokens.
"""
import os

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd

from dso_cielo import detectar

ANCHO = 1600
SS = 3                       # strokes are drawn at 3x and reduced
G = nd.gaussian_filter
DEFECTO = {"trama": "buril"}


def smooth(x, a, b):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def local(t, sigma, amount):
    """Local contrast: keeps dust lanes and shells readable inside bright areas."""
    m = G(t, sigma)
    return np.clip(m + (t - m) * amount, 0, 1)


def lineas(phase, tone, period, soft=0.9):
    d = np.abs((phase / period) % 1 - 0.5) * 2
    return np.clip((tone - d) * period / (2 * soft) + 0.5, 0, 1) * np.clip(tone * 12, 0, 1)


def estrellas(a, umbral=0.16, dentro=None, minimo=0):
    """(stars [x, y, radius on paper], photo without them). Same detector as the astrometry: knots of the object are not stars.
    Inside the object (`dentro`, 0-1 map) only the stars drawn with a radius of at least `minimo` count."""
    H, W = a.shape[:2]
    det = detectar(Image.fromarray((a * 255).round().astype("uint8")), 4000, con_flujo=True)
    lum = a.max(2)
    base = np.median(lum)
    limpia, L = a.copy(), []
    for x, y, f in det:
        iy, ix = min(H - 1, int(round(y))), min(W - 1, int(round(x)))
        r = min(9.0, 1.2 + 0.36 * np.sqrt(f / 255 * 1.8))
        if dentro is not None and dentro[iy, ix] > 0.05 and r < minimo:
            continue
        q = min(26, int(4 + 1.0 * np.sqrt(f / 255)))         # px of the photo that belong to the star
        y0, y1, x0, x1 = max(0, iy - q - 4), min(H, iy + q + 5), max(0, ix - q - 4), min(W, ix + q + 5)
        yy, xx = np.mgrid[y0:y1, x0:x1]
        rr = np.hypot(yy - y, xx - x)
        ring = limpia[y0:y1, x0:x1][(rr > q) & (rr < q + 4)]
        k = 1 - smooth(rr, q - 1.5, q + 1.5)
        limpia[y0:y1, x0:x1] = limpia[y0:y1, x0:x1] * (1 - k[..., None]) + np.median(ring, 0) * k[..., None]
        if lum[iy, ix] - base > umbral:
            L.append((x, y, r))
    return np.array(L).reshape(-1, 3), limpia


def poner_estrellas(ink, L):
    """Every star as a dot, with a little clear halo over the hatching; the bright ones with the four thin rays of the old charts."""
    H, W = ink.shape
    R = 34
    for x, y, r in L[::-1]:
        iy, ix = int(round(y)), int(round(x))
        y0, y1, x0, x1 = max(0, iy - R), min(H, iy + R + 1), max(0, ix - R), min(W, ix + R + 1)
        yy, xx = np.mgrid[y0:y1, x0:x1]
        dy, dx = np.abs(yy - y), np.abs(xx - x)
        d = np.hypot(dy, dx)
        s = np.clip(r * 0.6 - d + 0.5, 0, 1)
        if r > 3.4:
            k = r * 2.6
            s = np.maximum.reduce([s, np.clip(1.1 - dy - dx / k, 0, 1), np.clip(1.1 - dx - dy / k, 0, 1)])
        ink[y0:y1, x0:x1] = np.maximum(ink[y0:y1, x0:x1] * np.clip((d - r * 0.6 - 1.5) / 1.5, 0, 1), s)
    return ink


def _coords(h, w, centro):
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    return xx - centro[0] * w, yy - centro[1] * h


# ---------------------------------------------------------------- tramas
def disco(a, centro=(0.5, 0.5), angulo=0, radio_disco=(400, 145), radio_viento=(206, 364), periodo=6.6, periodo_viento=8.6,
          suelo=0.10, luz=0.80, umbral=0.16):
    """An inclined galaxy with an outflow across the disc. angulo: of the major axis, degrees clockwise from the horizontal."""
    h, w = a.shape[:2]
    x, y = _coords(h, w, centro)
    t = np.deg2rad(angulo)
    u, v = np.cos(t) * x + np.sin(t) * y, -np.sin(t) * x + np.cos(t) * y
    zone = 1 - smooth(np.minimum(np.hypot(u / radio_disco[0], v / radio_disco[1]), np.hypot(u / radio_viento[0], v / radio_viento[1])), 0.8, 1.05)
    L, a = estrellas(a, umbral, zone, 4.5)
    lum = a @ [0.3, 0.45, 0.25]
    d = np.clip((lum - suelo) / luz, 0, 1) ** 0.95
    d = nd.grey_opening(d, size=(3, 3))
    d = local(G(d, 0.9), 19, 2.4) * 0.86
    red = np.clip(a[..., 0] - 0.5 * (a[..., 1] + a[..., 2]) - 0.035, 0, 1)
    red = local(G(nd.grey_opening(red, size=(5, 5)), 1.4) * 2.1, 17, 2.2)
    ink = lineas(v + 31 * G(d, 14), d * zone, periodo)
    th = np.arctan2(u, np.abs(v) + 72)                       # the wind opens outwards from the nucleus
    wind = np.clip(red * 1.25, 0, 0.8) * zone * (1 - smooth(d, 0.18, 0.42))
    ink = np.maximum(ink, lineas(th * 400, wind, periodo_viento))
    return poner_estrellas(ink, L)


MINIMO_DENTRO = 2.4          # radius on paper below which a star inside the object is left to the hatching


def _tono(a, suelo, luz, gamma, fondo_px, contraste):
    """Light of the (starless) photo above the sky, 0-1."""
    mx = 0.6 * a.max(2) + 0.4 * a.mean(2)
    t = np.clip((G(nd.grey_opening(mx, size=(3, 3)), 1.3) - np.median(mx) - suelo) / luz, 0, 1) ** gamma
    return local(t, fondo_px, contraste)


def _zona(h, w, centro, radio, borde):
    x, y = _coords(h, w, centro)
    r = np.hypot(x, y)
    return x, y, r, 1 - smooth(r, radio * (1 - borde), radio)


def buril(a, centro=(0.5, 0.5), radio=520, borde=0.25, suelo=0.02, luz=0.45, gamma=0.8, fondo_px=30, contraste=2.0, giro=0.6,
          separacion=(5.2, 12.0), grosor=(0.7, 0.80), minimo=0.05, largo=420, cruzado=0.0, interior=None, radio_interior=(110, 200),
          umbral=0.16, semilla=3):
    """Evenly spaced strokes along a flow: around the centre (weight `giro`) and along the filaments of the photo.
    interior: angle (degrees) the strokes take inside radio_interior, like the parallels of a globe, instead of closing in rings."""
    h, w = a.shape[:2]
    x, y, r, zone = _zona(h, w, centro, radio, borde)
    L, a = estrellas(a, umbral, zone, MINIMO_DENTRO)
    t = _tono(a, suelo, luz, gamma, fondo_px, contraste)
    t = t * zone
    s = G(t, 2.5)
    gx, gy = nd.sobel(s, 1), nd.sobel(s, 0)
    Jxx, Jyy, Jxy = (G(q, 9) for q in (gx * gx, gy * gy, gx * gy))
    coh = np.hypot(Jxx - Jyy, 2 * Jxy)
    # double-angle vectors: directions without sign can be averaged. Along the filament = perpendicular to the gradient
    fx, fy = -(Jxx - Jyy), -2 * Jxy
    k = coh / (coh + np.percentile(coh[t > minimo], 60) + 1e-12)
    n = np.hypot(fx, fy) + 1e-12
    th = 2 * (np.arctan2(y, x) + np.pi / 2)
    cx, cy = np.cos(th), np.sin(th)
    if interior is not None:
        q = 1 - smooth(r, *radio_interior)
        cx, cy = cx * (1 - q) + np.cos(2 * np.deg2rad(interior)) * q, cy * (1 - q) + np.sin(2 * np.deg2rad(interior)) * q
    vx = fx / n * k * (1 - giro) + cx * giro * (1 - 0.5 * k)
    vy = fy / n * k * (1 - giro) + cy * giro * (1 - 0.5 * k)
    vx, vy = G(vx, 6), G(vy, 6)
    ang = np.arctan2(vy, vx) / 2
    im = Image.new("L", (w * SS, h * SS), 0)
    dr = ImageDraw.Draw(im)
    _trazos(dr, t, ang, separacion, grosor, minimo, largo, semilla)
    if cruzado:                                              # second pass across the first one, only in the lights
        _trazos(dr, np.clip((t - cruzado) / (1 - cruzado), 0, 1), ang + np.deg2rad(62), (separacion[0] * 1.5, separacion[1]), (grosor[0], grosor[1] * 0.5),
                minimo, largo * 0.5, semilla + 1)
    ink = np.asarray(im.resize((w, h), Image.LANCZOS), float) / 255
    return poner_estrellas(ink, L)


def _trazos(dr, t, ang, sep, grosor, minimo, largo, semilla):
    """Evenly spaced streamlines (Jobard & Lefer 1997) whose separation and thickness follow the tone."""
    h, w = t.shape
    rng = np.random.default_rng(semilla)
    ocupado = np.zeros((h, w), bool)
    dsep = sep[1] + (sep[0] - sep[1]) * np.clip(t / 0.6, 0, 1) ** 0.7
    seeds = np.argwhere(t[::3, ::3] > minimo) * 3
    seeds = seeds[np.argsort(-t[seeds[:, 0], seeds[:, 1]] + rng.normal(0, 0.15, len(seeds)))]
    paso = 2.0
    yy, xx = np.mgrid[-14:15, -14:15]
    rr = np.hypot(yy, xx)
    for sy, sx in seeds:
        if ocupado[sy, sx]:
            continue
        tramos = []
        for sentido in (1, -1):
            px, py, prev, tramo = float(sx), float(sy), None, []
            for _ in range(int(largo / paso / 2)):
                iy, ix = int(round(py)), int(round(px))
                if not (0 <= iy < h and 0 <= ix < w) or ocupado[iy, ix] or t[iy, ix] < minimo * 0.6:
                    break
                tramo.append((px, py, t[iy, ix], dsep[iy, ix]))
                d = np.array([np.cos(ang[iy, ix]), np.sin(ang[iy, ix])])
                d = d * sentido if prev is None else (d if d @ prev >= 0 else -d)
                prev = d
                px, py = px + paso * d[0], py + paso * d[1]
            tramos.append(tramo)
        linea = tramos[1][::-1] + tramos[0][1:]
        if len(linea) < 7:
            continue
        L = np.array(linea)
        n = len(L)
        punta = np.clip(np.minimum(np.arange(n), np.arange(n)[::-1]) / 7, 0, 1) ** 0.7        # the burin enters and leaves
        g = (grosor[0] + (grosor[1] * L[:, 3] - grosor[0]) * np.clip(L[:, 2], 0, 1)) * (0.25 + 0.75 * punta)
        g = nd.gaussian_filter1d(g, 2.5) / 2 * SS
        eje = nd.gaussian_filter1d(L[:, :2], 1.5, axis=0, mode="nearest") * SS + SS / 2
        tg = np.gradient(eje, axis=0)
        nor = np.c_[-tg[:, 1], tg[:, 0]] / np.maximum(np.hypot(*tg.T), 1e-6)[:, None] * g[:, None]
        dr.polygon([tuple(q) for q in np.r_[eje + nor, (eje - nor)[::-1]]], fill=255)       # one outline per stroke: clean edges
        for i in range(0, n, 2):
            cx, cy, e = int(round(L[i, 0])), int(round(L[i, 1])), L[i, 3]
            y0, y1, x0, x1 = max(0, cy - 14), min(h, cy + 15), max(0, cx - 14), min(w, cx + 15)
            ocupado[y0:y1, x0:x1] |= rr[y0 - cy + 14:y1 - cy + 14, x0 - cx + 14:x1 - cx + 14] < e * 0.92


def anillos(a, centro=(0.5, 0.5), radio=520, borde=0.25, suelo=0.02, luz=0.45, gamma=0.8, fondo_px=30, contraste=2.4, periodo=6.6, relieve=26,
            achatado=1.0, umbral=0.16):
    h, w = a.shape[:2]
    x, y, r, zone = _zona(h, w, centro, radio, borde)
    L, a = estrellas(a, umbral, zone, MINIMO_DENTRO)
    t = _tono(a, suelo, luz, gamma, fondo_px, contraste)
    ink = lineas(np.hypot(x, y * achatado) + relieve * G(t, 11), np.clip(t, 0, 0.86) * zone, periodo)
    return poner_estrellas(ink, L)


def punteado(a, centro=(0.5, 0.5), radio=520, borde=0.25, suelo=0.02, luz=0.45, gamma=0.8, fondo_px=30, contraste=2.2, separacion=(2.7, 15),
             punto=(0.8, 1.5), minimo=0.02, umbral=0.16, semilla=3):
    h, w = a.shape[:2]
    zone = _zona(h, w, centro, radio, borde)[3]
    L, a = estrellas(a, umbral, zone, MINIMO_DENTRO)
    t = _tono(a, suelo, luz, gamma, fondo_px, contraste) * zone
    rng = np.random.default_rng(semilla)
    im = Image.new("L", (w * SS, h * SS), 0)
    dr = ImageDraw.Draw(im)
    ocupado = np.zeros((h * 2, w * 2), bool)
    sep = np.clip(separacion[0] / np.sqrt(np.clip(t, 1e-3, 1)), separacion[0], separacion[1])
    P = rng.permutation(np.argwhere(np.repeat(np.repeat(t > minimo, 2, 0), 2, 1)))
    M = 32
    yy, xx = np.mgrid[-M:M + 1, -M:M + 1]
    rr = np.hypot(yy, xx) / 2
    for py, px in P:
        if ocupado[py, px]:
            continue
        s, v = sep[py // 2, px // 2], t[py // 2, px // 2]
        y0, y1, x0, x1 = max(0, py - M), min(2 * h, py + M + 1), max(0, px - M), min(2 * w, px + M + 1)
        ocupado[y0:y1, x0:x1] |= rr[y0 - py + M:y1 - py + M, x0 - px + M:x1 - px + M] < s
        e, cx, cy = (punto[0] + (punto[1] - punto[0]) * v) * SS, px / 2 * SS, py / 2 * SS
        dr.ellipse([cx - e, cy - e, cx + e, cy + e], fill=255)
    ink = np.asarray(im.resize((w, h), Image.LANCZOS), float) / 255
    return poner_estrellas(ink, L)


TRAMAS = {"disco": disco, "buril": buril, "anillos": anillos, "punteado": punteado}


def tinta(foto, ajustes=None):
    """Ink 0-1 of a photo (PIL image, the crop) with {"trama": name, parameter: value…}."""
    aj = dict(ajustes or DEFECTO)
    trama = TRAMAS[aj.pop("trama")]
    im = foto.convert("RGB")
    if im.width != ANCHO:
        im = im.resize((ANCHO, round(im.height * ANCHO / im.width)), Image.LANCZOS)
    a = np.asarray(im, float) / 255
    if "centro" not in aj:
        aj["centro"] = centro_auto(a)
    return np.clip(trama(a, **aj), 0, 1)


def centro_auto(a):
    """Centre of the brightest diffuse patch, as fractions of the photo."""
    b = G(nd.median_filter(a[::4, ::4].mean(2), 9), 12)
    b = b - np.median(b)
    cy, cx = nd.center_of_mass(np.where(b > b.max() * 0.5, b, 0))
    return round(cx / b.shape[1], 4), round(cy / b.shape[0], 4)


def guardar(ink, path, tope_kb=150):
    """Alpha-only WebP under the size limit (the colour channels are plain black). Returns the weight in bytes."""
    a = Image.fromarray((ink * 255).round().astype("uint8"))
    im = Image.merge("RGBA", [Image.new("L", a.size, 0)] * 3 + [a])
    for q in (70, 55, 40, 30, 20, 10):
        im.save(path, "WEBP", quality=1, alpha_quality=q, method=6)
        if os.path.getsize(path) <= tope_kb * 1024:
            break
    return os.path.getsize(path)


def vista(ink, tinta_rgb=(233, 190, 84), papel=(20, 19, 18)):
    """How the page will show it, to look at it."""
    k = ink[..., None]
    return Image.fromarray((np.array(papel) * (1 - k) + np.array(tinta_rgb) * k).round().astype("uint8"))
