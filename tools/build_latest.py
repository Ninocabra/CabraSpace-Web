"""
Genera latest.json: un resumen ligero (3 software + 3 equipamiento) para el dashboard de la
home. Asi la portada no descarga novedades.json + equipamiento.json enteros (~217 KB) solo para
mostrar 6 tarjetas. Se ejecuta al final del scraper (ver .github/workflows/scraper.yml).

Uso:  python tools/build_latest.py     (desde la raiz del repo)
"""
import os
import json
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from atlas3 import bitacora as bit  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Campos que consume el dashboard (index.js). Nada mas, para que el fichero sea minusculo.
FIELDS = ("title_es", "title_en", "category_es", "category_en", "date", "url")
N = 3


def slim(rows, k, n):
    """The n most recent entries whose first list is k, with the lists they come from ("kinds")."""
    return [dict({f: r["raw"].get(f, "") for f in FIELDS}, date=r["date"], kinds=r["k"]) for r in rows if r["k"][0] == k][:n]


def main():
    # One entry per piece of news (D2): a video that is in both files goes once, under Software, with "kinds": ["sw", "hw"].
    rows = bit.fuse([bit.row(k, x, "es") for k, f in (("sw", "novedades.json"), ("hw", "equipamiento.json")) for x in bit.load(f)])
    for k, f in (("sw", "novedades.json"), ("hw", "equipamiento.json")):
        if not any(k in r["k"] for r in rows):
            print(f"  AVISO: {f} falta, no se lee o viene vacio")
    old = bit.load("latest.json")
    old = old if isinstance(old, dict) else {}           # a list that does not come leaves the home with what it had, never empty
    latest = {
        "software": slim(rows, "sw", N) or old.get("software") or [],
        "hardware": slim(rows, "hw", N) or old.get("hardware") or [],
    }
    out = os.path.join(ROOT, "latest.json")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(latest, f, ensure_ascii=False, indent=2)
    print(f"latest.json: {len(latest['software'])} software + {len(latest['hardware'])} hardware")


if __name__ == "__main__":
    main()
