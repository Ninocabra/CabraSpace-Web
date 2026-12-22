"""
Bitácora by weeks: the fusion of repeated entries, the weeks, and that Python (first paint) and the browser (repaint) give the same text.

    python -m unittest discover -s tools -p "test_bitacora.py"        (the comparison needs Node; without it, it is skipped)

CABRA_ATLAS_DIR: another folder for the two scripts (to break a copy of them and see the comparison fail).
"""
import collections
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import build_latest  # noqa: E402
import sanear  # noqa: E402
from atlas3 import bitacora as bit  # noqa: E402

ATLAS = os.environ.get("CABRA_ATLAS_DIR") or os.path.join(os.path.dirname(HERE), "atlas")
NODE = """
const fs = require('fs'), [dir, inp] = process.argv.slice(1), L = require(dir + '/pieza-fusion.js'), B = require(dir + '/pieza-bitacora.js');
const q = JSON.parse(fs.readFileSync(inp, 'utf8'));
const out = { keys: q.urls.map(L.key), home: {}, items: {}, pages: [], rows: {}, set: [] };
const row = r => [r.k, r.t, r.s, r.cat, r.by, r.url, r.date, r.rel, r.star, r.img];
for (const lang of ['es', 'en']) {
  const rows = B.allRows(q.data, lang);
  out.home[lang] = L.items(L.homeRows(q.latest, lang), lang, true);
  out.items[lang] = L.items(rows, lang); out.rows[lang] = rows.map(row);
  for (const [today, sel, k] of q.states) out.pages.push(B.paint(rows, lang, today, sel, k));
}
for (const d of q.extra) { const rows = B.allRows(d, 'es'); out.set.push([rows.map(row), B.paint(rows, 'es', '2026-12-31', '', 'all')]); }
fs.writeFileSync(q.out, JSON.stringify(out));
"""


def entry(n, date="2026-12-15", url=None, **kw):
    e = {"title_es": f"T{n}", "title_en": f"E{n}", "summary_es": f"S{n}", "summary_en": f"Z{n}", "category_es": "SCRIPTS", "category_en": "SCRIPTS",
         "date": date, "url": url if url is not None else f"https://example.org/{n}"}
    e.update(kw)
    return e


def fused(hw=(), sw=(), yt=()):
    return bit.all_rows("es", {"hw": list(hw), "sw": list(sw), "yt": list(yt)})


V = "3AJGHisck7c"
SAME = [f"https://www.youtube.com/watch?v={V}", f"http://youtube.com/watch?v={V}&t=30s", f"https://m.youtube.com/watch?app=desktop&v={V}",
        f"https://youtu.be/{V}?si=abc", f"https://www.youtube.com/shorts/{V}", f"https://www.youtube.com/live/{V}?feature=share",
        f"https://www.youtube-nocookie.com/embed/{V}", f"  https://youtu.be/{V}#t=3  ", f"https://music.youtube.com/watch?v={V}"]
OTHER = ["https://www.youtube.com/watch?v=3ajGHisck7c", f"https://evil.example/?u=https://youtu.be/{V}", f"https://www.youtube.com/watch?v={V}x",
         "https://www.youtube.com/@canal", "https://pixinsight.com/forum/index.php?threads/a.1/", "https://pixinsight.com/forum/index.php?threads/b.2/",
         "https://example.org/a", "https://example.org/A", "https://example.org/a?page=2", "https://example.org/#/ruta"]
CANON = [("https://www.example.org/a/?utm_source=x&utm_medium=y", "http://example.org/a"), ("https://example.org/a?b=1&fbclid=9#parte", "https://EXAMPLE.org/a?b=1"),
         ("https://news.google.com/rss/articles/CB?oc=5", "https://news.google.com/rss/articles/CB")]


class Fusion(unittest.TestCase):
    def test_same_video_in_every_url_form(self):
        self.assertEqual({bit.key(u) for u in SAME}, {"yt:" + V})

    def test_different_links_stay_apart(self):
        self.assertEqual(len({bit.key(u) for u in OTHER + SAME[:1]}), len(OTHER) + 1)

    def test_tracking_is_ignored_and_the_rest_is_not(self):
        for a, b in CANON:
            self.assertEqual(bit.key(a), bit.key(b))

    def test_no_link_is_never_fused(self):
        self.assertEqual(len(fused(hw=[entry(1, url=""), entry(2, url="javascript:alert(1)"), entry(3, url="")])), 3)

    def test_who_gives_what(self):
        r, = fused(hw=[entry("hw", "2026-12-14", SAME[0], source="Canal")], sw=[entry("sw", "2026-12-15", SAME[3])],
                   yt=[entry("yt", None, SAME[4], author="Autor", published_relative="hace 1 m")])
        self.assertEqual((r["t"], r["s"], r["url"], r["by"], r["date"], r["k"]), ("Tsw", "Ssw", SAME[3], "Canal", "2026-12-14", ["sw", "hw", "yt"]))

    def test_no_visible_duplicates_in_the_real_data(self):
        for lang in ("es", "en"):
            for rows in (bit.all_rows(lang), bit.home_rows(lang)):
                n = collections.Counter(bit.key(r["url"]) or id(r) for r in rows)
                self.assertEqual([k for k, c in n.items() if c > 1], [])
        self.assertEqual(len(bit.home_rows("es")), 4)

    def test_nothing_is_lost_in_the_real_data(self):
        raw = [x for _, f in bit.FILES for x in bit.load(f)]
        self.assertGreater(len(raw), 100)
        self.assertEqual({bit.key(x["url"]) for x in raw}, {bit.key(r["url"]) for r in bit.all_rows("es")})
        weeks = bit.by_week(bit.all_rows("es"))
        self.assertEqual(sum(map(len, weeks.values())), sum(1 for r in bit.all_rows("es") if r["date"]))
        for w, rows in weeks.items():
            big, med, rest = bit.front(rows)
            self.assertCountEqual([id(r) for r in rows], [id(r) for r in [big] + med + rest], w)

    def test_latest_json(self):
        with tempfile.TemporaryDirectory() as d:
            for n, x in (("novedades.json", [entry(i, f"2026-12-{20 - i}", f"https://youtu.be/{V[:-1]}{i}") for i in range(5)]),
                         ("equipamiento.json", [entry(f"h{i}", f"2026-12-{20 - i}", f"https://www.youtube.com/watch?v={V[:-1]}{i}") for i in range(3)]
                          + [entry(f"q{i}", "2026-11-0" + str(i + 1)) for i in range(5)])):
                with open(os.path.join(d, n), "w", encoding="utf-8") as f:
                    json.dump(x, f)
            old = bit.ROOT, build_latest.ROOT
            bit.ROOT = build_latest.ROOT = d
            try:
                build_latest.main()
                j = bit.load("latest.json")
            finally:
                bit.ROOT, build_latest.ROOT = old
            self.assertEqual([x["title_es"] for x in j["software"]], ["T0", "T1", "T2"])
            self.assertEqual([x["kinds"] for x in j["software"]], [["sw", "hw"]] * 3)
            self.assertEqual([x["title_es"] for x in j["hardware"]], ["Tq4", "Tq3", "Tq2"])
            self.assertEqual([r["k"] for r in bit.home_rows("es", j)], [["sw", "hw"]] * 3 + [["hw"]])


class Weeks(unittest.TestCase):
    def test_iso_week(self):
        self.assertEqual([bit.week(d) for d in ("2026-12-20", "2026-12-21", "2026-12-27", "2027-01-03", "2027-01-04", "2024-12-30")],
                         ["2026-51", "2026-52", "2026-52", "2026-53", "2027-01", "2025-01"])
        self.assertEqual(bit.span("2026-53", "es"), "del 28 de diciembre de 2026 al 3 de enero de 2027")

    def test_the_big_one(self):
        both = SAME[0]
        hw = [entry("new", "2026-12-20"), entry("both", "2026-12-15", both), entry("img", "2026-12-16", image="atlas/img/x.webp")]
        sw = [entry("sw", "2026-12-15", both), entry("star", "2026-12-14", destacada=True)]
        big = lambda a, b: bit.front(fused(hw=a, sw=b))[0]["t"]      # noqa: E731
        self.assertEqual(big(hw, sw), "Tstar")
        self.assertEqual(big(hw, sw[:1]), "Tsw")
        self.assertEqual(big(hw, []), "Timg")
        self.assertEqual(big(hw[:2], []), "Tnew")

    def test_medium_ones_change_section(self):
        rows = fused(hw=[entry(i, "2026-12-20", category_es="CÁMARAS") for i in range(4)] + [entry("mount", "2026-12-14", category_es="MONTURAS")],
                     sw=[entry("soft", "2026-12-14")])
        big, med, _ = bit.front(rows)
        self.assertEqual((big["t"], [m["t"] for m in med]), ("T0", ["Tsoft", "Tmount"]))

    def test_one_two_forty_and_no_date(self):
        for n in (1, 2, 3, 10, 13, 14, 40):
            p = bit.paint(fused(hw=[entry(i) for i in range(n)] + [entry("x", "2026-02-31"), entry("y", None)]), "es", "2026-12-16")
            self.assertEqual(p["plate"].count("target="), n)
            self.assertIn("la semana en curso", p["head"])
            self.assertNotIn("Tx", p["plate"])
        self.assertEqual(bit.paint([], "es", "2026-12-16")["plate"], "")

    def test_hostile_text(self):
        p = bit.paint(fused(hw=[entry(1, title_es='<img src=x onerror="a">', url='https://a.b/"onx', source="<b>", image="//evil/x.png")]), "es", "2026-12-16")
        self.assertNotIn("<img", p["plate"])
        self.assertNotIn("onx", p["plate"])
        self.assertNotIn("<b>", p["plate"])


class Sanear(unittest.TestCase):
    def test_invented_words(self):
        x = sanear.sanitize_item({"id": "manquellas", "url": "https://a.b/manquellas", "title_es": "Eliminar Manquellas de polvo", "title_en": "manquellas",
                                  "summary_es": "eliminar los molestos manquellas de polvo", "tags": ["Cámara astrophotography"], "destacada": True, "image": "atlas/img/x.webp"})
        self.assertEqual((x["title_es"], x["summary_es"], x["tags"]), ("Eliminar Motas de polvo", "eliminar las molestas motas de polvo", ["Cámara de astrofotografía"]))
        self.assertEqual((x["id"], x["url"], x["title_en"]), ("manquellas", "https://a.b/manquellas", "manquellas"))
        self.assertIs(x["destacada"], True)

    def test_a_day_that_is_not_one_becomes_today(self):
        today = datetime.date(2026, 12, 23)
        for bad in (None, "", "2026-02-31", "18-12-2026", "Tue, 22 Dec", "0500-01-01", "9999-12-31", "2026-12-25", 20261220):
            self.assertEqual(sanear.fix_date(bad, today), "2026-12-23", bad)
        for good in ("2026-12-24", "2026-12-23", "2019-01-01"):
            self.assertEqual(sanear.fix_date(good, today), good)
        now = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
        self.assertEqual(sanear.sanitize_item({"title_es": "A", "date": "2027-13-01"})["date"], now)
        self.assertNotIn("date", sanear.sanitize_item({"title": "a course", "pubDate": "x"}))

    def test_the_published_data_is_clean(self):
        for _, f in bit.FILES:
            for x in bit.load(f):
                for k, v in x.items():
                    if k.endswith("_es") or k == "tags":
                        self.assertEqual(sanear.fix_es(v), v)

    def test_the_robots_keep_the_mark(self):
        """scraper.py, scraper_equipment.py and procesar_respuestas.py: load, prepend something new and save."""
        import curacion
        import procesar_respuestas
        import scraper
        import scraper_equipment
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "db.json")
            for mod, name, save in ((scraper, "DB_FILE", scraper.save_database), (scraper_equipment, "DB_FILE", scraper_equipment.save_database),
                                    (procesar_respuestas, "EQUIPO_FILE", procesar_respuestas._save_equipo)):
                with open(f, "w", encoding="utf-8") as h:
                    json.dump([entry(1, destacada=True, id="1")], h)
                old = getattr(mod, name)
                setattr(mod, name, f)
                try:
                    with open(f, encoding="utf-8") as h:
                        db = mod.load_database() if hasattr(mod, "load_database") else json.load(h)
                    db, _ = curacion.publish_items(db, [{"url": "https://n.ew/", "date": "2026-12-20", "title": "N"}])
                    save(db)
                finally:
                    setattr(mod, name, old)
                with open(f, encoding="utf-8") as h:
                    self.assertEqual([x.get("destacada") for x in json.load(h)], [None, True], mod.__name__)


class Broken(unittest.TestCase):
    """What comes from the robots is broken: nothing stops, and the home is not left empty."""
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.old = bit.ROOT, build_latest.ROOT
        bit.ROOT = build_latest.ROOT = self.dir.name

    def tearDown(self):
        bit.ROOT, build_latest.ROOT = self.old
        self.dir.cleanup()

    def put(self, name, text):
        with open(os.path.join(self.dir.name, name), "w", encoding="utf-8") as f:
            f.write(text)

    def latest(self):
        build_latest.main()
        with open(os.path.join(self.dir.name, "latest.json"), "rb") as f:
            raw = f.read()
        self.assertNotIn(b"\r", raw)
        return json.loads(raw)

    def test_load(self):
        for text, want in (("null", []), ("[null, 3, {}]", [{}]), ("7", []), ("{", []), ('{"a": 1}', {"a": 1})):
            self.put("x.json", text)
            self.assertEqual(bit.load("x.json"), want, text)
        self.assertEqual(bit.load("not-there.json"), [])

    def test_latest_keeps_what_it_had(self):
        self.put("novedades.json", json.dumps([entry(1)]))
        self.put("equipamiento.json", json.dumps([entry(2)]))
        first = self.latest()
        self.assertEqual([len(first["software"]), len(first["hardware"])], [1, 1])
        self.put("novedades.json", "null")
        self.put("equipamiento.json", json.dumps([entry(3)]))
        self.assertEqual([x["title_es"] for k in ("software", "hardware") for x in self.latest()[k]], ["T1", "T3"])

    def test_a_title_in_one_language_only(self):
        for lang, x in (("es", entry(1, title_es="")), ("en", entry(1, title_en=None))):
            self.assertEqual(bit.row("hw", x, lang)["t"], "E1" if lang == "es" else "T1")


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class SameInTheBrowser(unittest.TestCase):
    def test_python_and_javascript_agree(self):
        data = {k: bit.load(f) for k, f in bit.FILES}
        latest = bit.load("latest.json")
        rows = {lang: bit.all_rows(lang) for lang in ("es", "en")}
        weeks = sorted(bit.by_week(rows["es"]))
        day = lambda w: (bit.monday(w) + datetime.timedelta(days=6)).isoformat()      # noqa: E731
        states = [[day(weeks[-1]), "", "all"], [day(weeks[-1]), "2026-99", "all"], [day(weeks[-1]), "2020-01", "all"]]
        states += [[day(w), w, k] for w in weeks for k in ("all", "hw", "sw", "yt")]
        full = [entry(i, f"2026-12-{14 + i % 7}", category_es=f"C{i % 5}", image="atlas/img/x.webp" if i == 9 else None) for i in range(40)]
        extra = [{"hw": full, "sw": [entry("z", "2026-12-31"), entry("w", "2027-01-01")], "yt": []}, {"hw": [], "sw": [], "yt": []},
                 {"hw": full[:5], "sw": [entry("s", "2026-12-14", destacada=True), entry("bad", "2026-02-31")], "yt": []},
                 {"hw": [entry("a", "2026-12-14", u, source=f"C{i}") for i, u in enumerate(SAME)], "sw": [], "yt": [entry("b", None, SAME[3], author="A")]},
                 {"hw": [entry("n", title_es=""), entry("o", "0500-01-01"), entry("p", "9999-12-31", title_es=None)], "sw": [], "yt": []},
                 {"hw": [entry("q", title_es="<b>&'\"", source="Ñ<", summary_es="", category_es="CÁMARAS")], "sw": [entry(1, url="ftp://x")], "yt": []}]
        urls = SAME + OTHER + [u for p in CANON for u in p] + [x["url"] for k in data for x in data[k]] + ["", "x"]
        row = lambda r: [r[f] for f in ("k", "t", "s", "cat", "by", "url", "date", "rel", "star", "img")]      # noqa: E731
        with tempfile.TemporaryDirectory() as d:
            inp, out = os.path.join(d, "in.json"), os.path.join(d, "out.json")
            with open(inp, "w", encoding="utf-8") as f:
                json.dump({"data": data, "latest": latest, "states": states, "extra": extra, "urls": urls, "out": out}, f)
            subprocess.run(["node", "-e", NODE, os.path.abspath(ATLAS), inp], check=True)
            with open(out, encoding="utf-8") as f:
                js = json.load(f)
        self.assertEqual(js["keys"], [bit.key(u) for u in urls])
        for lang in ("es", "en"):
            self.assertEqual(js["home"][lang], bit.items(bit.home_rows(lang), lang, home=True))
            self.assertEqual(js["rows"][lang], [row(r) for r in rows[lang]])
            self.assertEqual(js["items"][lang], bit.items(rows[lang], lang))
        mine = [bit.paint(rows[lang], lang, t, sel, k) for lang in ("es", "en") for t, sel, k in states]
        self.assertEqual(len(js["pages"]), len(mine))
        self.assertGreater(len(mine), 300)
        for a, b in zip(js["pages"], mine):
            self.assertEqual(a, b)
        for (r, p), x in zip(js["set"], extra):
            y = bit.all_rows("es", x)
            self.assertEqual(r, [row(e) for e in y])
            self.assertEqual(p, bit.paint(y, "es", "2026-12-31"))


if __name__ == "__main__":
    unittest.main()
