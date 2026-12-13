"""
Depth engraving, option 1 (FieldDepth3D page header): successive planes in perspective, drawn as an Atlas plate.

What FieldDepth3D does, in one picture: the photograph is the mouth of a tunnel and, behind it, every object at its
distance. The photographic plate stands in front (double frame, its edge hatched as a lit surface); behind it, five
frames of the same size recede to a vanishing point, each with its stars, smaller and fainter the farther they are,
and a galaxy in the last one. From an eye in front, dotted lines of sight cross the plate to stars in the deep planes.
Under each plane, its distance as a power of ten (no words: the same drawing serves ES and EN).

The SVG is monochrome black on transparent and is used as a CSS mask (atlas2.css .grab), so the page paints it with
var(--gold) and night mode turns it red by itself.

    python tools/grabado_planos.py   ->   atlas/img/profundidad-planos.svg
"""
import math
import random
from pathlib import Path

W, H = 400, 440
OUT = Path(__file__).resolve().parent.parent / "atlas" / "img" / "profundidad-planos.svg"

VP = (394.0, 214.0)                                     # vanishing point
FRONT = [(58, 40), (196, 106), (196, 330), (58, 402)]    # the photo: TL, TR, BR, BL (left edge nearer, so taller)
SCALES = [1.0, 0.74, 0.54, 0.39, 0.28, 0.2]           # plane k = FRONT scaled towards VP
EXPS = ["10", "10³", "10⁵", "10⁷"]                      # labels of planes 2..5 (light years, as powers of ten)
EYE = (22.0, 222.0)

rng = random.Random(1838)                               # Wheatstone describes stereopsis, 1838
SW = {"o": 2.1, "h": 1.25, "f": 0.9, "d": 1.1}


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


def plane(k):
    s = SCALES[k]
    return [(VP[0] + (x - VP[0]) * s, VP[1] + (y - VP[1]) * s) for x, y in FRONT]


def at(q, u, v):
    """Point (u, v) in [0,1]^2 of the quad q (TL, TR, BR, BL), bilinear."""
    top, bot = lerp(q[0], q[1], u), lerp(q[3], q[2], u)
    return lerp(top, bot, v)


def star(L, x, y, r):
    L.dot(x, y, r)
    if r > 1.6:                                          # the brighter ones as engraved four-point stars
        L.line("h", (x - 3.4 * r, y), (x + 3.4 * r, y))
        L.line("h", (x, y - 3.4 * r), (x, y + 3.4 * r))


def main():
    L = Layer()
    planes = [plane(k) for k in range(len(SCALES))]
    # tunnel edges: dotted from the photo's corners to the last plane
    for c in range(4):
        L.line("d", planes[0][c], planes[-1][c])
    # the receding planes (back to front, so nothing hides: it is all line work)
    deep_stars = []
    for k in range(len(SCALES) - 1, 0, -1):
        q, s = planes[k], SCALES[k]
        L.poly("o" if k <= 2 else "h", q)
        n = 7 if k < len(SCALES) - 1 else 3
        for _ in range(n):
            u, v = rng.uniform(.14, .86), rng.uniform(.12, .88)
            x, y = at(q, u, v)
            r = max(0.9, 3.0 * math.sqrt(s))
            star(L, x, y, r)
            if k >= 3:
                deep_stars.append((x, y))
        if 2 <= k <= 5:
            bl = q[3]
            L.line("f", bl, (bl[0], bl[1] + 9 * math.sqrt(s) + 4))
            L.text(bl[0] - 4, bl[1] + 9 * math.sqrt(s) + 16, EXPS[k - 2], size=round(9 + 5 * math.sqrt(s)))
    # a galaxy in the last plane: an inclined ellipse with its core and a few hatched arms
    q = planes[-1]
    gx, gy = at(q, .5, .5)
    for i, (a, b) in enumerate([(9, 3.2), (6, 2.1), (3, 1.1)]):
        pts = [(gx + a * math.cos(t) * math.cos(-.5) - b * math.sin(t) * math.sin(-.5),
                gy + a * math.cos(t) * math.sin(-.5) + b * math.sin(t) * math.cos(-.5)) for t in [j * math.pi / 18 for j in range(36)]]
        L.poly("h" if i else "f", pts)
    L.dot(gx, gy, 1.1)
    # the photo: double frame, the band between hatched (a lit surface), its own stars as points of the same size
    q0 = planes[0]
    inner = [at(q0, u, v) for u, v in [(.07, .05), (.93, .05), (.93, .95), (.07, .95)]]
    L.poly("o", q0)
    L.poly("o", inner)
    for i in range(1, 30):
        t = i / 30
        a, b = lerp(q0[0], q0[3], t), lerp(inner[0], inner[3], t)      # left band
        L.line("f", a, b)
    for i in range(1, 12):
        t = i / 12
        L.line("f", lerp(q0[0], q0[1], t), lerp(inner[0], inner[1], t))
        L.line("f", lerp(q0[3], q0[2], t), lerp(inner[3], inner[2], t))
    for _ in range(26):
        x, y = at(inner, rng.uniform(.05, .95), rng.uniform(.04, .96))
        L.dot(x, y, rng.choice([.6, .7, .9, 1.2]))
    # the eye in front, and its lines of sight through the photo to the deep stars
    ex, ey = EYE
    L.poly("o", [(ex - 13 + 26 * j / 16, ey - 9 * math.sin(math.pi * j / 16)) for j in range(17)], close=False)
    L.poly("o", [(ex - 13 + 26 * j / 16, ey + 9 * math.sin(math.pi * j / 16)) for j in range(17)], close=False)
    L.circle("o", ex + 2, ey, 5.2)
    L.dot(ex + 2, ey, 2.6)
    for j in range(5):                                   # lashes, engraved
        a = math.pi * (0.2 + 0.15 * j)
        L.line("h", (ex + 13 * math.cos(math.pi - a) * .95, ey - 9 * math.sin(a) * .9),
               (ex + 17 * math.cos(math.pi - a), ey - 13 * math.sin(a)))
    for x, y in sorted(deep_stars, key=lambda p: p[1])[::3][:5]:
        L.line("d", (ex + 8, ey), (x, y))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
           f'<g fill="none" stroke="#000" stroke-linecap="round" stroke-linejoin="round">{L.svg()}</g></svg>\n')
    OUT.write_text(svg, encoding="utf-8")
    print(f"{OUT.name}: {len(svg) / 1024:.1f} KB")


if __name__ == "__main__":
    main()
