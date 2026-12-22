"""
Miniaturas ligeras de las curvas de luz para las rejillas (portada, Observaciones, «lámina anterior / siguiente»).

Por cada observación de obs/observaciones.json cuya miniatura (`thumb`) es un PNG (las curvas de tránsito, 1600 px y
600-850 KB), escribe al lado <nombre>-m.webp: 800 px de ancho (Lanczos), WebP con pérdida calidad 85. build_atlas.py la
usa en las rejillas si existe (thumb_src); la lámina de detalle sigue enlazando y mostrando el PNG original. No toca
observaciones.json.
Ronda 2 (etiqueta 4, 2-12-2026): además escribe <nombre>.webp, la misma curva a su tamaño completo (1600 px, WebP con pérdida
calidad 85, 140-185 KB frente a 600-860 KB del PNG; lossless no baja de 330 KB, no cumple). build_atlas.py lo sirve como src de la
lámina de detalle (plate_figures); el enlace de la lupa («Abrir original») sigue apuntando al PNG, que solo se descarga al pedirlo.
Jury r4 (arreglo 2, 2-12-2026): las fotos JPG que abren una página (el póster o la miniatura de la serie en Observaciones y la
primera imagen de cada lámina) llevan además <nombre>-800.jpg, 800 px, JPEG q94 4:4:4, para los móviles (build_atlas.py
mobile_srcset): la corona del eclipse, 2000 px y 99 KB, era el LCP de Observaciones y de su lámina en el móvil lento (3,1-3,5 s).
Medido en la corona a 800 px (energía de detalle fino frente a la reducción sin comprimir, 0,677): WebP q82 3 KB 0,209; WebP q97
15 KB 0,276; JPEG q90 23 KB 0,336; JPEG q94 40 KB 0,431. WebP alisa el grano y las serpentinas de la corona: no vale para fotos.
Medido con la curva de WASP-59 b ampliada x3: texto, símbolos y leyenda se leen igual en q85 y q90.
Por qué WebP y no JPG (medido el 12-11-2026 con la curva de WASP-59 b, 800 px): JPG q90 4:4:4 141 KB, JPG q82 4:4:4
106 KB, JPG q85 4:2:0 99 KB, WebP q80 61 KB, WebP q88 79 KB; ampliados al doble, el texto fino se lee igual en los cinco.

Uso (desde la raíz del repo; necesita Pillow, que ya está instalado en esta máquina):
    python tools/miniaturas.py            escribe las que falten o estén desfasadas (más viejas que su original)
    python tools/miniaturas.py --todas    las rehace todas
    python tools/miniaturas.py --solo <slug>   solo las de esa observación (lo usan preparar_dso.py y publish_from_inbox.py)
Después, la cadena de siempre: build_atlas.py -> sync_nav.py -> seo_inject.py.
Reproducible: mismo original y misma versión de Pillow -> mismo fichero.
"""
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WIDTH = 800
QUALITY = 85
FULL_QUALITY = 85          # <nombre>.webp at the original width (the plate page); same quality as the thumbnail, measured above


def small_name(rel):
    return os.path.splitext(rel)[0] + "-m.webp"          # build_atlas.py thumb_src() looks for this same name


def full_name(rel):
    return os.path.splitext(rel)[0] + ".webp"             # build_atlas.py plate_figures() looks for this same name


HERO_WIDTH = 800
HERO_QUALITY = 94


def hero_name(rel):
    return os.path.splitext(rel)[0] + "-800.jpg"         # build_atlas.py mobile_srcset() looks for this same name


def hero_photos(o):
    """JPG photos that open a page: the series card image (poster or thumb) and the plate's first image."""
    first = next((m for m in o.get("media", []) if m.get("type") == "image" and not m.get("fit")), None)
    out = [o.get("poster") or o.get("thumb"), first and first.get("src")]
    return [r for r in dict.fromkeys(out) if r and r.lower().endswith((".jpg", ".jpeg"))]


def make(src, dst, width=None, quality=QUALITY, fmt="WEBP"):
    from PIL import Image          # imported here: the rest of the site build does not need Pillow
    with Image.open(src) as im:
        im.load()
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            bg = Image.new("RGB", im.size, im.getpixel((0, 0))[:3])      # the plot's own background colour
            bg.paste(im, mask=im.getchannel("A"))
            im = bg
        else:
            im = im.convert("RGB")
        if width and width != im.width:
            h = round(im.height * width / im.width)
            im = im.resize((width, h), Image.LANCZOS)
        if fmt == "JPEG":
            im.save(dst, "JPEG", quality=quality, subsampling=0, optimize=True, progressive=True)
        else:
            im.save(dst, "WEBP", quality=quality, method=6)
    return im.width, im.height


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--todas", action="store_true", help="rehacerlas todas")
    ap.add_argument("--solo", metavar="SLUG", help="solo las de esta observación")
    a = ap.parse_args()
    try:
        import PIL  # noqa: F401
    except ImportError:
        sys.exit("Falta Pillow (pip install Pillow). La web funciona sin miniaturas: las rejillas usan el original.")
    data = json.load(open(os.path.join(ROOT, "obs", "observaciones.json"), encoding="utf-8"))
    if a.solo:
        data = [o for o in data if o["slug"] == a.solo]
        if not data:
            sys.exit(f"no hay ninguna observación '{a.solo}'")
    made = kept = 0
    for o in data:
        t = o.get("thumb")
        if not t or not t.lower().endswith(".png"):
            continue
        src = os.path.join(ROOT, t)
        if not os.path.isfile(src):
            print(f"  falta el original: {t}")
            continue
        for name, width, q in ((small_name(t), WIDTH, QUALITY), (full_name(t), None, FULL_QUALITY)):
            dst = os.path.join(ROOT, name)
            if not a.todas and os.path.isfile(dst) and os.path.getmtime(dst) >= os.path.getmtime(src):
                kept += 1
                continue
            w, h = make(src, dst, width, q)
            made += 1
            print(f"  {name}  {w}x{h}  {os.path.getsize(dst) / 1024:.0f} KB  (original {os.path.getsize(src) / 1024:.0f} KB)")
    for o in data:
        for t in hero_photos(o):
            src, dst = os.path.join(ROOT, t), os.path.join(ROOT, hero_name(t))
            if not os.path.isfile(src):
                continue
            from PIL import Image
            with Image.open(src) as im:
                if im.width <= HERO_WIDTH * 1.25:
                    if os.path.isfile(dst):          # the photo was replaced by a small one: drop the stale copy
                        os.remove(dst)
                    continue
            if not a.todas and os.path.isfile(dst) and os.path.getmtime(dst) >= os.path.getmtime(src):
                kept += 1
                continue
            w, h = make(src, dst, HERO_WIDTH, HERO_QUALITY, "JPEG")
            if os.path.getsize(dst) > 0.6 * os.path.getsize(src):      # saves too little to be worth a second file (M82, PK164)
                os.remove(dst)
                continue
            made += 1
            print(f"  {hero_name(t)}  {w}x{h}  {os.path.getsize(dst) / 1024:.0f} KB  (original {os.path.getsize(src) / 1024:.0f} KB)")
    print(f"miniaturas: {made} escritas, {kept} ya al día.")


if __name__ == "__main__":
    main()
