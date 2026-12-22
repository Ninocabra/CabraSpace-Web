"""Table «time zone -> latitude and longitude of its reference city» for atlas/tema.js (Atlas III, automatic paper / carbon).

    python -X utf8 tools/atlas3/zonas.py            # rewrites the ZONAS block of atlas/tema.js
    python -X utf8 tools/atlas3/zonas.py --check    # exit 1 if the block is not what the installed tzdata gives

Source: the `tzdata` package (pip install tzdata), files zone.tab (one city per zone and country, ISO 6709 coordinates),
zone1970.tab (the zones that zone.tab lacks, if any) and tzdata.zi (links: old names such as Asia/Calcutta, which Chrome still returns).
Left out on purpose: UTC, GMT, Etc/* and the abbreviations (EST, CET, PST8PDT...): they name an offset, not a place; tema.js then falls back
to the local clock.

Format, one line per region:  Region/ CityABCD CityABCD ...   ABCD = latitude + 90 and longitude + 180 in tenths of a degree, two base-64 digits
each. A tenth of a degree is at most 12 s of clock in longitude: nothing next to the size of a time zone.
"""
import os
import re
import sys

import tzdata

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "atlas", "tema.js")
ZI = os.path.join(os.path.dirname(tzdata.__file__), "zoneinfo")
DIGITS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_"
OFFSETS = re.compile(r"^(Etc/.*|Factory|GMT.*|UTC|UCT|Universal|Zulu|Greenwich|CET|EET|MET|WET|EST|MST|HST|\w{3}\d\w{3})$")
# Old names whose link in tzdata.zi points to a zone that shares the clock but not the place (Iceland -> Abidjan): the city they mean.
SAME_PLACE = {"Africa/Asmera": "Africa/Asmara", "Africa/Timbuktu": "Africa/Bamako", "America/Coral_Harbour": "America/Atikokan",
              "Antarctica/South_Pole": "Antarctica/McMurdo", "Atlantic/Jan_Mayen": "Atlantic/Reykjavik", "Iceland": "Atlantic/Reykjavik",
              "Pacific/Ponape": "Pacific/Pohnpei", "Pacific/Truk": "Pacific/Chuuk", "Pacific/Yap": "Pacific/Chuuk"}
BEGIN, END = "  // ZONAS: tools/atlas3/zonas.py", "  // /ZONAS"


def degrees(iso):
    """'+4024' / '-1234567' (DDMM, DDDMM, DDMMSS, DDDMMSS) -> degrees."""
    sign, d = (-1 if iso[0] == "-" else 1), iso[1:]
    n = len(d) - (4 if len(d) >= 6 else 2)
    return sign * (int(d[:n]) + int(d[n:n + 2]) / 60 + (int(d[n + 2:]) / 3600 if len(d) >= 6 else 0))


def read_tab(name, col):
    out = {}
    for line in open(os.path.join(ZI, name), encoding="utf-8"):
        if line.startswith("#") or not line.strip():
            continue
        c = line.rstrip("\n").split("\t")
        lat, lon = re.match(r"([+-]\d+)([+-]\d+)$", c[1]).groups()
        out[c[col]] = (degrees(lat), degrees(lon))
    return out


def zones():
    """{zone or alias: (lat, lon)}"""
    z = {**read_tab("zone1970.tab", 2), **read_tab("zone.tab", 2)}
    links = {}
    for line in open(os.path.join(ZI, "tzdata.zi"), encoding="utf-8"):
        if line.startswith("L "):
            _, target, alias = line.split()
            links[alias] = target
    links.update(SAME_PLACE)
    lost = []
    for alias in links:
        if alias in z or OFFSETS.match(alias):
            continue
        t, seen = alias, set()
        while t not in z and t in links and t not in seen:
            seen.add(t)
            t = links[t]
        if t in z:
            z[alias] = z[t]
        else:
            lost.append(alias)
    if lost:
        print("  AVISO: alias sin coordenadas:", ", ".join(lost))
    return z


def pack(lat, lon):
    a, b = round((lat + 90) * 10), round((lon + 180) * 10)
    return "".join(DIGITS[v // 64] + DIGITS[v % 64] for v in (a, b))


def block():
    groups = {}
    for name, (lat, lon) in sorted(zones().items()):
        region, slash, city = name.partition("/")
        if not slash:
            region, city = "", name
        groups.setdefault(region + slash, []).append(city + pack(lat, lon))
    rows = [f"    '{g} {' '.join(c)}'" for g, c in sorted(groups.items())]
    n = sum(len(c) for c in groups.values())
    return (f"{BEGIN} (tzdata {tzdata.IANA_VERSION}, {n} names). Generated: do not edit.\n"
            "  var ZONAS = [\n" + ",\n".join(rows) + "\n  ];\n" + END)


def main():
    txt = open(OUT, encoding="utf-8", newline="").read().replace("\r\n", "\n")
    new = re.sub(re.escape(BEGIN) + r".*?" + re.escape(END), lambda m: block(), txt, count=1, flags=re.S)
    if "--check" in sys.argv:
        print("tema.js: tabla de zonas", "al día" if new == txt else "DESFASADA")
        return 0 if new == txt else 1
    open(OUT, "w", encoding="utf-8", newline="\n").write(new)
    print(f"atlas/tema.js: {len(zones())} zonas, tabla de {len(block().encode())} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
