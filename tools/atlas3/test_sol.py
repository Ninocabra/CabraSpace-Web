"""Checks the Sun of atlas/tema.js against astropy (independent ephemeris): next sunrise / sunset, end to end from the time zone name.

    python -X utf8 tools/atlas3/test_sol.py            # exit 0 if every event is within its limit
    python -X utf8 tools/atlas3/test_sol.py --mutar    # control: breaks a COPY of tema.js in four ways; each one must fail

Two limits. A daily sunrise or sunset: 3 minutes. The first one after weeks of polar night or midnight Sun: the Sun grazes the horizon and a
hundredth of a degree moves the instant by minutes or by a whole day, so what is checked is astropy's altitude at the instant given by tema.js:
within 0.1 degrees of the horizon (a fifth of the Sun's disc).

Needs astropy, numpy and node. The coordinates here are typed from an atlas, not read from the table that is being checked (one exception, noted below).
"""
import json
import os
import subprocess
import sys

import astropy.units as u
import numpy as np
from astropy.coordinates import AltAz, EarthLocation, get_sun
from astropy.time import Time
from astropy.utils import iers

iers.conf.auto_download = False
iers.conf.auto_max_age = None
HERE = os.path.dirname(os.path.abspath(__file__))
TEMA = os.path.join(HERE, "..", "..", "atlas", "tema.js")
CITIES = {"Europe/Madrid": (40.4168, -3.7038), "Asia/Calcutta": (22.5726, 88.3639), "America/Argentina/Buenos_Aires": (-34.6037, -58.3816),
          "America/New_York": (40.7128, -74.0060), "Asia/Tokyo": (35.6528, 139.7447), "Australia/Sydney": (-33.8688, 151.2093),
          "Africa/Nairobi": (-1.2864, 36.8172), "Europe/Oslo": (59.9139, 10.7522), "Atlantic/Reykjavik": (64.1466, -21.9426),
          "Pacific/Auckland": (-36.8509, 174.7645), "Arctic/Longyearbyen": (78.0, 16.0), "Antarctica/McMurdo": (-77.8419, 166.6863)}
# Longyearbyen: the coordinates of zone.tab itself (the town is at 78.22 N, 25 km north; that alone moves the first sunrise of February by a day).
DATES = ["2026-03-20T12:00:00", "2026-06-21T12:00:00", "2026-09-23T00:00:00", "2026-12-22T00:00:00"]
LIMIT = 3.0          # minutes, events within two days
GRAZE = 0.1          # degrees, events further away (end of the polar night / midnight Sun)
HORIZON = -0.833

NODE = r"""
const fs = require('fs'), vm = require('vm');
const [src, cases] = JSON.parse(fs.readFileSync(0, 'utf8'));
const el = () => ({ setAttribute() {}, style: {}, classList: { toggle() {}, add() {}, remove() {} }, appendChild() {} });
const document = { documentElement: el(), body: el(), head: el(), hidden: false, querySelector: () => el(), createElement: el, addEventListener() {}, dispatchEvent() {} };
const window = { addEventListener() {} };
vm.runInNewContext(src, { document, window, Intl, Date, Math, CustomEvent: class {}, MutationObserver: class { observe() {} }, setTimeout() {}, clearTimeout() {},
  localStorage: { getItem: () => null, setItem() {} } });
const S = window.CabraTema.sol;
console.log(JSON.stringify(cases.map(([z, t]) => { const p = S.lugar(z); return p && { day: S.altura(t, p.lat, p.lon) > -0.833, next: S.proximo(t, p) }; })));
"""


def altitude(jd, lat, lon):
    """Degrees of the Sun's centre above the -0.833 horizon, astropy, no refraction."""
    t, loc = Time(jd, format="jd"), EarthLocation(lat=lat * u.deg, lon=lon * u.deg)
    return get_sun(t).transform_to(AltAz(obstime=t, location=loc, pressure=0 * u.hPa)).alt.deg - HORIZON


def reference(lat, lon, t0):
    """(is it day, next change in unix ms) from astropy: 5-minute grid up to 200 days, then a 1-second bisection."""
    def alt(jd):
        return altitude(jd, lat, lon)
    j0 = t0.jd
    up = bool(alt(j0) > 0)
    for block in range(100):
        grid = j0 + 2 * block + np.arange(0, 577) / 288
        hit = np.nonzero((alt(grid) > 0) != up)[0]
        if len(hit):
            a, b = grid[hit[0] - 1], grid[hit[0]]
            while (b - a) * 86400 > 1:
                m = (a + b) / 2
                a, b = (m, b) if (alt(m) > 0) == up else (a, m)
            return up, Time(b, format="jd").unix * 1000
    return up, None


def run(src, cases):
    out = subprocess.run(["node", "-e", NODE], input=json.dumps([src, cases]), capture_output=True, text=True, encoding="utf-8")
    if out.returncode:
        raise RuntimeError(out.stderr)
    return json.loads(out.stdout)


def check(src, refs, show=True):
    got, worst, graze, bad = run(src, [c for c, _ in refs]), 0, 0, 0
    for ((zone, t), (up, ref)), g in zip(refs, got):
        if not g or g["day"] != up or g["next"] is None or ref is None:
            bad += 1
            text = "WRONG STATE"
        elif ref - t > 2 * 864e5:
            err = float(altitude(Time(g["next"] / 1000, format="unix").jd, *CITIES[zone]))
            graze = max(graze, abs(err))
            bad += abs(err) > GRAZE
            text = f"polar: Sun at {err:+.3f} deg of the horizon ({(g['next'] - ref) / 60000:+.0f} min)"
        else:
            err = (g["next"] - ref) / 60000
            worst = max(worst, abs(err))
            bad += abs(err) > LIMIT
            text = f"error {err:+.2f} min"
        if show:
            when = Time(ref / 1000, format="unix").iso[:16] if ref else "never"
            print(f"  {zone:32s} {Time(t / 1000, format='unix').iso[:16]}  {'day  ' if up else 'night'} next {when} UTC  {text}")
    print(f"{len(refs)} cases, {bad} bad, worst daily error {worst:.2f} min, worst polar altitude {graze:.3f} deg")
    return bad


def main():
    src = open(TEMA, encoding="utf-8").read()
    refs = []
    for z, (lat, lon) in CITIES.items():
        for d in DATES:
            t = Time(d)
            refs.append(((z, round(t.unix * 1000)), reference(lat, lon, t)))
    if "--mutar" not in sys.argv:
        return 1 if check(src, refs) else 0
    ok = True
    for a, b in [("HORIZON = -0.833", "HORIZON = 0"), ("+ lon - 180", "- lon - 180"), ("+ eot) / 4", ") / 4"), ("DIG.indexOf(s[0]) * 64", "DIG.indexOf(s[0]) * 62")]:
        assert src.count(a) == 1, a
        print(f"mutation  {a}  ->  {b}:", end=" ")
        red = check(src.replace(a, b), refs, show=False) > 0
        print("   RED, as it should" if red else "   NOT DETECTED")
        ok &= red
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
