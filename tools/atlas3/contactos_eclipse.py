"""
Contact times and geometry of a total solar eclipse from one place, for the `scene` field of an eclipse in obs/observaciones.json.

    python tools/atlas3/contactos_eclipse.py --lat 40.505 --lon -0.522 --height 1350 --from 2026-08-12T17:20 --to 2026-08-12T19:35

Prints C1..C4 (UTC), the Moon/Sun radius ratio and, for each contact, the angle at which the Moon's centre lies seen from the
Sun's centre, in degrees counter-clockwise from the RIGHT with the zenith up (what `scene.moon.contact_deg` wants). It is what an
alt-azimuth mount or a level camera photographs, so check it against the phase photographs before using it.

Ephemeris: astropy's built-in one (ERFA, no download). Expect a few seconds against the IGN tables (lunar limb, radius of the Moon):
in 2026, Fortanete gives C1 17:36:32, C2 18:30:27, C3 18:32:09; the IGN table says 17:36:41, 18:30:38, 18:32:18. So: use the times of an
official table where there is one, and this for what the table does not give (the fourth contact when the Sun sets before it, the angles).
Its Moon runs about 10 s early: for the times that no table gives, contactos_nasa.py (within 1 s of the IGN) is better; this one is for the angles.
Needs astropy and numpy; the web build does not import this file.
"""
import argparse

import astropy.units as u
import numpy as np
from astropy.coordinates import AltAz, EarthLocation, get_body
from astropy.time import Time
from astropy.utils import iers

R_SUN_KM, R_MOON_KM = 695700.0, 1737.4


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True, help="degrees, east positive")
    ap.add_argument("--height", type=float, default=0.0, help="metres")
    ap.add_argument("--from", dest="t0", required=True)
    ap.add_argument("--to", dest="t1", required=True)
    a = ap.parse_args()
    iers.conf.auto_download = False
    iers.conf.auto_max_age = None             # a future eclipse: UT1 is extrapolated (well under a second of effect)
    iers.conf.iers_degraded_accuracy = "warn"

    site = EarthLocation(lat=a.lat * u.deg, lon=a.lon * u.deg, height=a.height * u.m)
    span = (Time(a.t1) - Time(a.t0)).to_value("s")
    t = Time(a.t0) + np.arange(0, span + 1) * u.s
    sun, moon = get_body("sun", t, site), get_body("moon", t, site)
    sep = sun.separation(moon).to_value("deg")
    rs = np.degrees(np.arcsin(R_SUN_KM / sun.distance.to_value("km")))
    rm = np.degrees(np.arcsin(R_MOON_KM / moon.distance.to_value("km")))
    frame = AltAz(obstime=t, location=site)
    s_h, m_h = sun.transform_to(frame), moon.transform_to(frame)
    ang = (90 - s_h.position_angle(m_h).to_value("deg")) % 360      # from the right, counter-clockwise, zenith up

    partial, total = np.nonzero(sep < rs + rm)[0], np.nonzero(sep < rm - rs)[0]
    if not len(partial):
        raise SystemExit("no eclipse in that interval")
    marks = {"c1": partial[0], "c4": partial[-1]}
    if len(total):
        marks.update(c2=total[0], c3=total[-1])
    for k in sorted(marks):
        i = marks[k]
        note = "  (below the horizon)" if s_h.alt.deg[i] < 0 else ""
        print(f"{k}  {t[i].isot[11:19]} UTC  moon at {ang[i]:.1f} deg  Sun altitude {s_h.alt.deg[i]:.1f} deg{note}")
    mid = int(np.argmin(sep))
    print(f"ratio {rm[mid] / rs[mid]:.4f}  smallest separation {sep[mid] / rs[mid]:.3f} solar radii")


if __name__ == "__main__":
    main()
