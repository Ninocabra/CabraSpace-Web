"""
Spectrum engraving (StellarChemistry page header, 17-12-2026): the light of a star split by a prism, drawn as an Atlas plate.

What StellarChemistry reads, in one picture: the chemistry of a star is written in its spectrum. A star on the left, engraved
with its four rays; its beam (two parallel lines) enters a prism, hatched on its shaded face; out of the other face the light
fans (dotted rays) onto a tall plate, the spectrum, finely hatched across, with its dark absorption lines and, beside each one,
the element that makes it: Ca, Fe, H, Mg, Na, H. Wavelength runs down the plate, violet at the top and red at the bottom, at the
real positions (380-700 nm). Element symbols only, no words: the same drawing serves ES and EN.

The SVG is monochrome black on transparent and is used as a CSS mask (atlas2.css .grab), so the page paints it with
var(--gold) and night mode turns it red by itself. Same plate size as profundidad-planos.svg (400 x 440).

    python tools/grabado_espectro.py   ->   atlas/img/espectro-prisma.svg
"""
import math
import random
from pathlib import Path

W, H = 400, 440
OUT = Path(__file__).resolve().parent.parent / "atlas" / "img" / "espectro-prisma.svg"

rng = random.Random(1814)                               # Fraunhofer maps the dark lines of the solar spectrum, 1814
SW = {"o": 2.1, "h": 1.25, "f": 0.8, "d": 1.1}

STAR = (40.0, 160.0)
PRISM = [(152.0, 138.0), (230.0, 276.0), (74.0, 276.0)]  # apex, bottom right, bottom left (the base points down)
PLATE = (300.0, 44.0, 344.0, 404.0)                      # x0, y0, x1, y1: the spectrum, wavelength down
NM0, NM1 = 380.0, 700.0
# absorption lines: (nm, relative width, label or ""); labels on the right of the plate, all language-neutral
LINES = [(393.4, 1.0, ""), (396.8, 1.0, "Ca"), (430.8, 0.8, "Fe"), (486.1, 1.0, "H"), (517.3, 0.8, "Mg"),
         (527.0, 0.5, ""), (589.0, 0.9, ""), (589.6, 0.9, "Na"), (656.3, 1.1, "H")]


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

    def rect(self, x0, y0, x1, y1):
        self.dots.append(f"M{f(x0)} {f(y0)}H{f(x1)}V{f(y1)}H{f(x0)}Z")

    def text(self, x, y, s, size=12):
        self.txt.append(f'<text x="{f(x)}" y="{f(y)}" font-size="{size}">{s}</text>')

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


def lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def y_of(nm):
    y0, y1 = PLATE[1] + 8, PLATE[3] - 8
    return y0 + (nm - NM0) / (NM1 - NM0) * (y1 - y0)


def main():
    L = Layer()
    sx, sy = STAR
    # the star: an engraved four-point star with a halo and a few faint neighbours
    L.dot(sx, sy, 4.2)
    for a in range(8):
        t = a * math.pi / 4
        r = 19 if a % 2 == 0 else 10
        L.line("h" if a % 2 == 0 else "f", (sx + 6.5 * math.cos(t), sy + 6.5 * math.sin(t)), (sx + r * math.cos(t), sy + r * math.sin(t)))
    L.circle("f", sx, sy, 9.5)
    for _ in range(9):
        x, y = rng.uniform(14, 120), rng.uniform(60, 250)
        if x > 64 and y > 150:                          # nothing inside or against the prism
            continue
        if math.hypot(x - sx, y - sy) > 28:
            L.dot(x, y, rng.choice([.6, .7, .9, 1.1]))
    # the beam: two parallel lines from the star to the left face of the prism
    apex, br, bl = PRISM
    hit = lerp(bl, apex, .52)                            # where the beam meets the left face
    ux, uy = hit[0] - sx, hit[1] - sy
    n = math.hypot(ux, uy)
    nx, ny = -uy / n * 3.2, ux / n * 3.2
    start = (sx + ux / n * 24, sy + uy / n * 24)
    L.line("o", (start[0] + nx, start[1] + ny), (hit[0] + nx, hit[1] + ny))
    L.line("o", (start[0] - nx, start[1] - ny), (hit[0] - nx, hit[1] - ny))
    # the prism: outline, an inner bevel and the right face hatched (the shaded side), the beam inside as a dotted path
    L.poly("o", PRISM)
    inner = [lerp(v, ((apex[0] + br[0] + bl[0]) / 3, (apex[1] + br[1] + bl[1]) / 3), .2) for v in PRISM]
    L.poly("f", inner)
    for i in range(1, 22):
        t = i / 22
        a = lerp(apex, br, t)
        b = lerp(inner[0], inner[1], t)
        L.line("f", a, b)
    for i in range(1, 16):
        t = i / 16
        L.line("f", lerp(br, bl, t), lerp(inner[1], inner[2], t))
    exit_ = lerp(apex, br, .55)
    L.line("d", hit, exit_)
    # the fan: dotted rays from the exit face to the plate, violet bent most (top), red least (bottom)
    x0, y0, x1, y1 = PLATE
    for k in range(9):
        y = y0 + 10 + k * (y1 - y0 - 20) / 8
        L.line("d", exit_, (x0, y))
    L.line("h", exit_, (x0, y0 + 10))
    L.line("h", exit_, (x0, y1 - 10))
    # the plate: double frame, fine hatching across (the continuum), the absorption lines and their elements
    L.poly("o", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    L.poly("f", [(x0 + 4, y0 + 4), (x1 - 4, y0 + 4), (x1 - 4, y1 - 4), (x0 + 4, y1 - 4)])
    y = y0 + 8
    while y < y1 - 8:
        L.line("f", (x0 + 6, y), (x1 - 6, y))
        y += 3.2
    for nm, w, lab in LINES:
        yy = y_of(nm)
        L.rect(x0 + 4, yy - 1.1 * w, x1 - 4, yy + 1.1 * w)
        if lab:
            L.line("f", (x1 + 2, yy), (x1 + 9, yy))
            L.text(x1 + 12, yy + 4.5, lab, size=13)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
           f'<g fill="none" stroke="#000" stroke-linecap="round" stroke-linejoin="round">{L.svg()}</g></svg>\n')
    OUT.write_text(svg, encoding="utf-8")
    print(f"{OUT.name}: {len(svg) / 1024:.1f} KB")


if __name__ == "__main__":
    main()
