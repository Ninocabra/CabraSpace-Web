"""
Samples for choosing how a deep-sky plate opens: borrador-<slug>-<modo>.html (Spanish), one per object and per mode it admits.

    python tools/atlas3/muestras_dso.py                 every deep-sky object x every mode
    python tools/atlas3/muestras_dso.py m82             only that object
    python tools/atlas3/muestras_dso.py inbox/ngc1      an object still in inbox/, after tools/preparar_dso.py: what Nino looks at to choose
    python tools/atlas3/muestras_dso.py --borrar        remove them

They are the real pages (build_atlas.py) with the real frame (sync_nav.py), only with another name and another mode. They do not get into
the site: .gitignore leaves them out, sync_nav.py and seo_inject.py skip the prefix «borrador-», and they carry noindex.
"""
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import build_atlas as b      # noqa: E402
import sync_nav              # noqa: E402
from atlas3 import cielo_pagina      # noqa: E402


def del_buzon(folder):
    """The entry of a package, with its files where they are (inbox/<slug>/), as build_atlas.py wants them."""
    try:
        rel = os.path.relpath(os.path.abspath(folder), b.ROOT).replace(os.sep, "/")
    except ValueError:                    # another drive
        rel = ".."
    if rel.startswith(".."):
        sys.exit(f"'{folder}' tiene que estar dentro de {b.ROOT}: las muestras enlazan sus fotos")
    with open(os.path.join(folder, "ficha.json"), encoding="utf-8") as f:
        o = json.load(f)
    for d, keys in [(o, ("thumb", "og", "cielo"))] + [(m, ("src", "full", "orig", "poster")) for m in o.get("media") or []]:
        for k in keys:
            if d.get(k):
                d[k] = f"{rel}/{os.path.basename(d[k])}"
    return o


def main(args):
    if "--borrar" in args:
        gone = glob.glob(os.path.join(b.ROOT, "borrador-*-*.html"))
        gone = [p for p in gone if os.path.basename(p)[:-5].rsplit("-", 1)[1] in cielo_pagina.MODOS]
        for p in gone:
            os.remove(p)
        print(f"{len(gone)} muestras borradas")
        return
    packages = [del_buzon(a) for a in args if os.path.isfile(os.path.join(a, "ficha.json"))]
    args = [a for a in args if not os.path.isfile(os.path.join(a, "ficha.json"))] + [o["slug"] for o in packages]
    obs, n = b.load_obs(packages), 0
    unknown = set(args) - {o["slug"] for o in obs if o["kind"] == "deep-sky"}
    if unknown:
        sys.exit(f"no es un objeto de cielo profundo publicado ni una carpeta con ficha.json: {', '.join(sorted(unknown))}")
    for o in obs:
        if o["kind"] != "deep-sky" or (args and o["slug"] not in args):
            continue
        for modo in cielo_pagina.MODOS:
            que = cielo_pagina.falta(b, o, modo)
            if que:
                print(f"  {o['slug']} · {modo}: no se puede ({que})")
                continue
            real, name = b.obs_page(o), f"borrador-{o['slug']}-{modo}.html"
            copy = dict(o, modo=modo)
            html = b.build_obs_page(copy, [copy if x is o else x for x in obs], "es")
            html = html.replace('<meta charset="UTF-8">', '<meta charset="UTF-8">\n  <meta name="robots" content="noindex">', 1)
            b.write(name, sync_nav.process(real, html))          # the frame of the real page: its section and its English twin
            print(f"  {name}")
            n += 1
    print(f"{n} muestras escritas en {b.ROOT}")


if __name__ == "__main__":
    main(sys.argv[1:])
