"""
HR diagram engraving (StellarPopulations page header, 20-12-2026): the Hertzsprung-Russell diagram drawn as an Atlas plate.

What StellarPopulations draws, in one picture: every star of the photo placed by its temperature and its true brightness. A
framed plate with its axes (brightness up, temperature falling to the right) and a faint dotted grid; along the top, the
spectral classes O B A F G K M; the main sequence as a diagonal band of stars, large and bright at the top left, small and dim
at the bottom right; the red giants climbing to the right with their clump, a few supergiants along the top (two of them with
rays), the white dwarfs low on the left, and the Sun marked with its symbol on the main sequence at class G. Letters and the
solar symbol only, no words: the same drawing serves ES and EN.

The SVG is monochrome black on transparent and is used as a CSS mask (atlas2.css .grab), so the page paints it with
var(--gold) and night mode turns it red by itself. Same plate size as profundidad-planos.svg and espectro-prisma.svg (400 x 440).

    python tools/grabado_hr.py   ->   atlas/img/hr-diagrama.svg
"""
import math
import random
from pathlib import Path

W, H = 400, 440
OUT = Path(__file__).resolve().parent.parent / "atlas" / "img" / "hr-diagrama.svg"

rng = random.Random(1911)                               # Hertzsprung's first colour-magnitude diagrams, 1911
SW = {"o": 2.1, "h": 1.25, "f": 0.8, "d": 1.1}

PLATE = (52.0, 58.0, 372.0, 396.0)                      # x0, y0, x1, y1 of the diagram
CLASSES = [("O", 78), ("B", 118), ("A", 160), ("F", 200), ("G", 236), ("K", 276), ("M", 330)]


def f(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


class Layer:
    def __init__(self):
        self.p = {"o": [], "h": [], "f": [], "d": []}
        self.dots, self.txt = [], []

    def line(self, key, a, b):
        self.p[key].append(f"M{f(a[0])} {f(a[1])}L{f(b[0])} {f(b[1])}")

    def poly(self, key, pts, close=True):
        d = "M" + "L".join(f"{f(x)} {f(y)}" for x, y in pts)
        self.p[key].append(d + ("Z" if close else ""))

    def circle(self, key, cx, cy, r):
        self.p[key].append(f"M{f(cx - r)} {f(cy)}a{f(r)} {f(r)} 0 1 0 {f(2 * r)} 0a{f(r)} {f(r)} 0 1 0 {f(-2 * r)} 0")

    def dot(self, cx, cy, r):
        self.dots.append(f"M{f(cx - r)} {f(cy)}a{f(r)} {f(r)} 0 1 0 {f(2 * r)} 0a{f(r)} {f(r)} 0 1 0 {f(-2 * r)} 0")

    def text(self, x, y, s, size=12):
        self.txt.append(f'<text x="{f(x)}" y="{f(y)}" font-size="{size}" text-anchor="middle">{s}</text>')

    def svg(self):
        out = []
        for k in ("f", "h", "d", "o"):
            if self.p[k]:
                op = {"o": "", "h": ' stroke-opacity=".85"', "f": ' stroke-opacity=".6"', "d": ' stroke-dasharray="1.2 3.6"'}[k]
                out.append(f'<path stroke-width="{f(SW[k])}"{op} d="{"".join(self.p[k])}"/>')
        if self.dots:
            out.append(f'<path fill="#000" stroke="none" d="{"".join(self.dots)}"/>')
        if self.txt:
            out.append('<g fill="#000" stroke="none" font-family="Georgia, \'Times New Roman\', serif" font-style="italic">'
                       + "".join(self.txt) + "</g>")
        return "".join(out)


def ms(t):
    """The main sequence, t = 0 (hot, bright, top left) to 1 (cool, dim, bottom right)."""
    x = 74 + 262 * t
    y = 92 + 270 * t + 18 * math.sin(math.pi * t)
    return x, y


def star(L, x, y, r, rays=0.0):
    L.dot(x, y, r)
    if rays:
        for a in range(8):
            t = a * math.pi / 4
            rr = rays if a % 2 == 0 else rays * .55
            L.line("h" if a % 2 == 0 else "f", (x + (r + 2) * math.cos(t), y + (r + 2) * math.sin(t)),
                   (x + rr * math.cos(t), y + rr * math.sin(t)))


def main():
    L = Layer()
    x0, y0, x1, y1 = PLATE
    # the plate: double frame and a faint dotted grid
    L.poly("o", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    L.poly("f", [(x0 - 5, y0 - 5), (x1 + 5, y0 - 5), (x1 + 5, y1 + 5), (x0 - 5, y1 + 5)])
    for _, cx in CLASSES:
        L.line("d", (cx, y0 + 4), (cx, y1 - 4))
    for k in range(1, 4):
        yy = y0 + k * (y1 - y0) / 4
        L.line("d", (x0 + 4, yy), (x1 - 4, yy))
    # ticks on the left (brightness) and at the bottom (temperature), and the two arrows outside the frame
    for k in range(1, 12):
        yy = y0 + k * (y1 - y0) / 12
        L.line("h" if k % 2 == 0 else "f", (x0, yy), (x0 + (8 if k % 2 == 0 else 4), yy))
    for _, cx in CLASSES:
        L.line("h", (cx, y1), (cx, y1 - 7))
    ax = x0 - 22
    L.line("h", (ax, y1 - 30), (ax, y0 + 30))
    L.poly("h", [(ax - 4, y0 + 40), (ax, y0 + 30), (ax + 4, y0 + 40)], close=False)
    ay = y1 + 22
    L.line("h", (x0 + 30, ay), (x1 - 30, ay))
    L.poly("h", [(x1 - 40, ay - 4), (x1 - 30, ay), (x1 - 40, ay + 4)], close=False)
    # the spectral classes along the top
    for s, cx in CLASSES:
        L.text(cx, y0 - 14, s, size=14)
    # the main sequence: a band of stars along the curve, larger at the hot end
    for i in range(340):
        t = rng.random() ** 0.8
        x, y = ms(t)
        n = rng.gauss(0, 1) * (6 + 6 * t)
        x += n * .6
        y -= n * .8
        r = 2.5 - 1.8 * t + rng.uniform(-.2, .2)
        L.dot(x, y, max(.5, r))
    # the Sun, on the main sequence at class G
    sx, sy = ms((236 - 74) / 262)
    L.circle("o", sx, sy, 6.5)
    L.dot(sx, sy, 1.6)
    # the red giants: from the subgiants up to the right, with their clump
    for i in range(60):
        u = rng.random() ** 1.3
        x = 244 + 86 * u + rng.gauss(0, 4)
        y = 262 - 100 * u + rng.gauss(0, 6)
        L.dot(x, y, 1.0 + 1.7 * u + rng.uniform(-.2, .2))
    for i in range(30):
        L.dot(rng.gauss(266, 5), rng.gauss(222, 4), rng.uniform(1.1, 1.7))
    # supergiants along the top, two of them engraved with rays
    for x in (98, 140, 182, 222, 262, 300, 342):
        L.dot(x + rng.uniform(-6, 6), y0 + 26 + rng.uniform(-6, 10), rng.uniform(2.6, 3.6))
    star(L, 118, y0 + 22, 4.2, rays=13)
    star(L, 326, y0 + 32, 4.6, rays=14)
    # the white dwarfs, low on the left
    for i in range(16):
        L.dot(rng.gauss(132, 14), rng.gauss(352, 9), rng.uniform(.6, 1.0))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
           f'<g fill="none" stroke="#000" stroke-linecap="round" stroke-linejoin="round">{L.svg()}</g></svg>\n')
    OUT.write_text(svg, encoding="utf-8")
    print(f"{OUT.name}: {len(svg) / 1024:.1f} KB")


if __name__ == "__main__":
    main()
