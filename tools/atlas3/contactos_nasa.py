"""
Contact times of the solar eclipse of 12-08-2026 from one place, from NASA's Besselian elements. Control of the times in obs/observaciones.json.

    python tools/atlas3/contactos_nasa.py --lat 40.505 --lon -0.522 --height 1350      # Fortanete

Against the IGN table read on 23-12-2026: Fortanete, Teruel and Burgos agree within 1 s in C1, C2 and C3 (the IGN rounds to the second).
"Eclipse Predictions by Fred Espenak, NASA's GSFC": eclipse.gsfc.nasa.gov/SEbeselm/SEbeselm2001/SE2026Aug12Tbeselm.html
The page predicts with delta T = 71.4 s; the real one was 69.1 s, and that is the one used here. Another eclipse: change the elements.
Needs numpy; the web build does not import this file.
"""
import argparse

import numpy as np

T0 = 18.0                                              # TT hours of 12-08-2026
X = (0.475593, 0.5189288, -0.0000773, -0.0000088)
Y = (0.771161, -0.2301664, -0.0001245, 0.0000037)
DEC = (14.79667, -0.012065, -0.000003)
L1 = (0.537954, 0.0000940, -0.0000121)                 # penumbra
L2 = (-0.008142, 0.0000935, -0.0000121)                # umbra
MU = (88.74776, 15.003093)
TAN_F1, TAN_F2 = 0.0046141, 0.0045911
TT_UTC = 69.184                                        # 37 leap seconds + 32.184
DELTA_T = 69.1                                         # TT - UT1 in August 2026


def poly(c, t):
    return sum(k * t ** i for i, k in enumerate(c))


def contacts(lat, lon, height):
    """{c1..c4: seconds of the day, UTC}; c2 and c3 only where the eclipse is total."""
    utc = np.arange(15 * 3600, 21 * 3600 - 70, 0.1)     # where the elements are valid: 15 to 21 h TT
    t = (utc + TT_UTC) / 3600 - T0
    phi = np.radians(lat)
    u = np.arctan(0.99664719 * np.tan(phi))
    r_sin = 0.99664719 * np.sin(u) + height / 6378140 * np.sin(phi)
    r_cos = np.cos(u) + height / 6378140 * np.cos(phi)
    d, h = np.radians(poly(DEC, t)), np.radians(poly(MU, t) + lon - 0.00417807 * DELTA_T)
    xi, eta = r_cos * np.sin(h), r_sin * np.cos(d) - r_cos * np.cos(h) * np.sin(d)
    zeta = r_sin * np.sin(d) + r_cos * np.cos(h) * np.cos(d)
    m = np.hypot(poly(X, t) - xi, poly(Y, t) - eta)
    partial = np.nonzero(m < poly(L1, t) - zeta * TAN_F1)[0]
    total = np.nonzero(m < -(poly(L2, t) - zeta * TAN_F2))[0]
    out = {"c1": utc[partial[0]], "c4": utc[partial[-1]]} if len(partial) else {}
    if len(total):
        out.update(c2=utc[total[0]], c3=utc[total[-1]])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True, help="degrees, east positive")
    ap.add_argument("--height", type=float, default=0.0, help="metres")
    a = ap.parse_args()
    c = contacts(a.lat, a.lon, a.height)
    if not c:
        raise SystemExit("no eclipse from there")
    for k in sorted(c):
        print("%s  %02d:%02d:%04.1f UTC" % (k, c[k] // 3600, c[k] % 3600 // 60, c[k] % 60))


if __name__ == "__main__":
    main()
