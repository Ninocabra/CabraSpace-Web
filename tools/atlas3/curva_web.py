"""
Escribe obs/<slug>/curva.json de los tránsitos que ya estaban publicados (los nuevos lo traen en su paquete del buzón).

    python tools/atlas3/curva_web.py                 todos los tránsitos de obs/observaciones.json
    python tools/atlas3/curva_web.py <slug> ...      solo esos
    python tools/atlas3/curva_web.py --comprobar     no escribe: dice si los que hay salen iguales

Aquí no hay ninguna cuenta: la hace CabraTransit (transitlab/curva_web.py), el mismo código que mete curva.json en los
paquetes nuevos, y este guion solo lo llama. Lo busca en --cabratransit, en la variable CABRATRANSIT o en
~/Documents/PixInsight/CabraTransit. El ajuste de cada noche se localiza con el 'source' de la ficha (el informe de donde
salió su Rp/R*); si la carpeta se movió, se busca por nombre bajo la primera carpeta de esa ruta que siga existiendo.
Solo lee los datos. Lo que escribe se contrasta con la ficha (transitos.errores) y, si no cuadra, no se escribe.
"""
import argparse
import json
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import transitos  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(AQUI))
OBS = os.path.join(ROOT, "obs", "observaciones.json")


def origen(o):
    """Path of the fit behind a plate: ..._ajuste.json (one night) or ..._combinado_....json."""
    f = o["facts"].get("Rp_Rs_conjunto") or o["facts"]["Rp_Rs"]
    m = re.match(r"(.+?)_informe\.txt:\d+", f["source"])
    if not m:
        raise SystemExit(f"{o['slug']}: su Rp/R* no dice de qué informe sale")
    p = m.group(1).replace("\\", "/") + (".json" if "_combinado_" in m.group(1) else "_ajuste.json")
    if os.path.isfile(p):
        return p
    raiz = os.path.dirname(p)
    while not os.path.isdir(raiz) and os.path.dirname(raiz) != raiz:
        raiz = os.path.dirname(raiz)
    hallados = []
    for d, subs, files in os.walk(raiz):
        if os.path.relpath(d, raiz).count(os.sep) >= 3:
            subs[:] = []
        if os.path.basename(p) in files:
            hallados.append(os.path.join(d, os.path.basename(p)))
    if len(hallados) != 1:
        raise SystemExit(f"{o['slug']}: {len(hallados)} ficheros {os.path.basename(p)} en disco; hace falta uno")
    return hallados[0]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slugs", nargs="*")
    ap.add_argument("--cabratransit", default=os.environ.get("CABRATRANSIT")
                    or os.path.join(os.path.expanduser("~"), "Documents", "PixInsight", "CabraTransit"))
    ap.add_argument("--comprobar", action="store_true")
    a = ap.parse_args()
    lab = os.path.join(a.cabratransit, "transitlab")
    if not os.path.isfile(os.path.join(lab, "curva_web.py")):
        sys.exit(f"no encuentro transitlab/curva_web.py en {a.cabratransit}")
    sys.path.insert(0, lab)
    sys.modules.pop("curva_web", None)
    import curva_web as ct                  # CabraTransit's, not this file (it runs as __main__)
    if os.path.dirname(os.path.abspath(ct.__file__)) != os.path.abspath(lab):
        sys.exit(f"se ha importado otro curva_web: {ct.__file__}")
    raw = open(OBS, encoding="utf-8").read()
    data = json.loads(raw)
    hechas, mal = 0, 0
    for o in data:
        if o["kind"] != "transit" or (a.slugs and o["slug"] not in a.slugs):
            continue
        try:
            doc = ct.construir(origen(o))
            texto = ct.volcar(doc)
        except ct.SinCurva as ex:
            print(f"SIN CURVA  {o['slug']}: {ex}")
            mal += 1
            continue
        errores = transitos.errores(doc, o)
        dest = os.path.join(ROOT, "obs", o["slug"], transitos.NOMBRE)
        if a.comprobar:
            hay = open(dest, encoding="utf-8").read() if os.path.isfile(dest) else None
            if hay != texto:
                errores.append("no hay curva.json" if hay is None else "el curva.json publicado no es el que sale hoy de los datos")
        if errores:
            print(f"NO CUADRA  {o['slug']}\n    " + "\n    ".join(errores))
            mal += 1
            continue
        if not a.comprobar:
            with open(dest, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(texto)
            nombre = f"{o['slug']}/{transitos.NOMBRE}"
            if nombre not in o["files"]:
                o["files"].append(nombre)
        hechas += 1
        print(f"{'IGUAL' if a.comprobar else 'ESCRITA'}  {o['slug']}  {len(texto.encode('utf-8'))} bytes, {len(doc['puntos'])} puntos de {doc['bin_min']} min")
    nuevo = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
    if not a.comprobar and nuevo != raw:
        with open(OBS, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(nuevo)
    print(f"{hechas} bien, {mal} mal")
    return 1 if mal else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
