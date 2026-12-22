"""
Sizes of a deep-sky photograph from its full-resolution original: original.jpg, full.jpg (2400 px wide), crop.jpg
(1600x1200) and thumb.jpg (800x600). The -800.jpg copy for phones is tools/miniaturas.py's job.

JPEG q94 4:4:4, chosen on M82 and PK 164 (22-XII-2026): at the old q82 the dark sky broke into 8 px blocks once
the shadows were lifted; at q94 they are gone and the crop weighs 170-230 KB.
"""
import io
import os
import shutil

import numpy as np
from PIL import Image, ImageCms
from scipy import ndimage as nd
from scipy.optimize import minimize

Image.MAX_IMAGE_PIXELS = None
FULL_W, CROP, THUMB = 2400, (1600, 1200), (800, 600)
CALIDAD = 94
MAX_ORIG = 8e6              # same limit as publish_from_inbox.py


def abrir(path):
    """RGB, in sRGB whatever the profile of the file (a 16-bit TIFF is read as 8 bits)."""
    with Image.open(path) as im:
        icc = im.info.get("icc_profile")
        im = im.copy()
    if im.mode.startswith("I;16") or im.mode in ("I", "F"):
        a = np.asarray(im, float)
        im = Image.fromarray(np.clip(a / (65535 if a.max() > 255 else 255 if a.max() > 1 else 1) * 255, 0, 255).astype("uint8"))
    im = im.convert("RGB")
    if icc:
        prof = ImageCms.ImageCmsProfile(io.BytesIO(icc))
        if "srgb" not in ImageCms.getProfileDescription(prof).lower():
            im = ImageCms.profileToProfile(im, prof, ImageCms.createProfile("sRGB"), outputMode="RGB")
    return im


def _jpg(im, path, q=CALIDAD):
    im.save(path, "JPEG", quality=q, subsampling=0, optimize=True, progressive=True)


def buscar_recorte(orig, crop):
    """[x, y, w, h] of a published crop inside the original (px of the original), and the mean difference that is left."""
    W, H = orig.size
    asp = crop.height / crop.width
    f = max(1, round(W / 670))
    L = orig.convert("L")
    g = np.asarray(L.resize((W // f, H // f), Image.LANCZOS), float)
    cl = crop.convert("L")
    G, G2 = np.fft.rfft2(g), np.fft.rfft2(g * g)
    best = (-1,)
    for frac in np.arange(0.15, min(1, H / (W * asp)) + 1e-6, 0.005):
        w, h = int(g.shape[1] * frac), int(g.shape[1] * frac * asp)
        if h > g.shape[0]:
            break
        t = np.asarray(cl.resize((w, h), Image.LANCZOS), float)
        t -= t.mean()
        s = (slice(0, g.shape[0] - h + 1), slice(0, g.shape[1] - w + 1))
        K = np.conj(np.fft.rfft2(np.ones((h, w)), g.shape))
        m = np.fft.irfft2(G * K, g.shape)[s] / (w * h)
        v = np.fft.irfft2(G2 * K, g.shape)[s] / (w * h) - m * m
        z = np.fft.irfft2(G * np.conj(np.fft.rfft2(t, g.shape)), g.shape)[s] / np.sqrt(np.maximum(v, 1e-2) * w * h * (t * t).sum())
        i = np.unravel_index(z.argmax(), z.shape)
        if z[i] > best[0]:
            best = (z[i], i[1] * f, i[0] * f, w * f)
    sm = lambda a: nd.gaussian_filter(np.asarray(a, float), 1.5)[::4, ::4]
    ref = sm(cl)

    def err(q):
        x, y, w = q
        if x < 0 or y < 0 or w < 50 or x + w > W or y + w * asp > H:
            return 1e6
        return np.abs(sm(L.resize(crop.size, Image.LANCZOS, box=(x, y, x + w, y + w * asp))) - ref).mean()
    x0 = [float(v) for v in best[1:]]
    x0[2] = min(x0[2], W - x0[0] - 2, (H - x0[1]) / asp - 2)
    r = minimize(err, x0, method="Nelder-Mead", options={"xatol": .05, "fatol": 1e-4, "initial_simplex": [
        x0, [x0[0] + f, x0[1], x0[2] - f], [x0[0], x0[1] + f, x0[2] - f], [x0[0], x0[1], x0[2] - 2 * f]]})
    x, y, w = r.x
    return [round(x), round(y), round(w), round(w * asp)], float(r.fun)


def recorte_auto(orig, frac=0.4):
    """Where to crop when nobody says: a 4:3 box of `frac` of the width around the brightest diffuse patch."""
    W, H = orig.size
    a = np.asarray(orig.convert("L").resize((600, round(H * 600 / W)), Image.LANCZOS), float)
    a = nd.gaussian_filter(nd.median_filter(a, 9), 18)
    b = a - np.median(a)
    cy, cx = nd.center_of_mass(np.where(b > b.max() * 0.5, b, 0))
    w = min(W * frac, H / 0.75)
    h = w * 0.75
    x = min(max(cx * W / 600 - w / 2, 0), W - w)
    y = min(max(cy * W / 600 - h / 2, 0), H - h)
    return [int(x), int(y), int(w), int(h)]


def escribir(original, dest, recorte):
    """Writes the four files; returns {name: bytes}. `recorte` in px of the original."""
    im = abrir(original)
    x, y, w, h = recorte
    box = (x, y, min(x + w, im.width), min(y + h, im.height))
    if im.width > FULL_W:
        full = im.resize((FULL_W, round(im.height * FULL_W / im.width)), Image.LANCZOS)
    else:
        full = im
    _jpg(full, os.path.join(dest, "full.jpg"))
    _jpg(im.resize(CROP, Image.LANCZOS, box=box), os.path.join(dest, "crop.jpg"))
    _jpg(im.resize(THUMB, Image.LANCZOS, box=box), os.path.join(dest, "thumb.jpg"))
    out = os.path.join(dest, "original.jpg")
    names = ["full.jpg", "crop.jpg", "thumb.jpg"]
    if im.width > FULL_W:
        with Image.open(original) as src:
            # already a clean sRGB JPEG: the very same bytes, recompressing could only lose
            tal_cual = (src.format == "JPEG" and os.path.getsize(original) <= MAX_ORIG and src.mode == "RGB" and "exif" not in src.info
                        and "comment" not in src.info and not any(d[:4] in (b"Exif", b"http", b"Phot") for _, d in src.applist)
                        and (not src.info.get("icc_profile") or "srgb" in ImageCms.getProfileDescription(ImageCms.ImageCmsProfile(io.BytesIO(src.info["icc_profile"]))).lower()))
        if tal_cual:
            if os.path.abspath(original) != os.path.abspath(out):
                shutil.copyfile(original, out)
        else:
            for q in (96, 94, 92, 90, 86, 80):
                _jpg(im, out, q)
                if os.path.getsize(out) <= MAX_ORIG:
                    break
        names.append("original.jpg")
    elif os.path.isfile(out) and os.path.abspath(original) != os.path.abspath(out):
        os.remove(out)
    return {n: os.path.getsize(os.path.join(dest, n)) for n in names}


def diferencia(a, b):
    """Mean signed difference per channel and mean absolute difference between two images of the same framing (0-255)."""
    a, b = a.convert("RGB"), b.convert("RGB")
    if a.size != b.size:
        b = b.resize(a.size, Image.LANCZOS)
    d = np.asarray(a, float) - np.asarray(b, float)
    return d.mean((0, 1)).round(2).tolist(), round(float(np.abs(d).mean()), 2)
