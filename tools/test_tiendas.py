"""Pruebas de tools/tiendas.py, sin red:  python -m unittest discover -s tools -p "test_tiendas.py" """
import copy
import json
import os
import ssl
import sys
import tempfile
import time
import unittest
import urllib.request
from datetime import datetime, timedelta, timezone
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tiendas as t   # noqa: E402

NOW = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)
SHOP = {"brand": "Marca", "kind": "shopify", "host": "shop.test"}
WP = {"brand": "Wepe", "kind": "wordpress", "host": "wp.test"}
MAP = {"brand": "Mapa", "kind": "sitemap", "host": "map.test", "product": r"^/[a-z]{2}/products/([^/]+)/?$",
       "prefer": "/us/", "title_strip": r"\s*\|.*$"}


def ago(days):
    return (NOW - timedelta(days=days)).isoformat()


def product(pid, title, created=400, published=None, handle=None, **extra):
    published = created if published is None else published
    return dict({"id": pid, "title": title, "handle": handle or f"p-{pid}", "created_at": ago(created),
                 "published_at": ago(published), "product_type": "", "tags": [], "body_html": "<p>Texto</p>"}, **extra)


OLD = [product(i, f"Viejo {i}") for i in range(1, 31)]


def shopify_page(products, url):
    page = int(url.rsplit("page=", 1)[1])
    return json.dumps({"products": products[(page - 1) * 250:page * 250]}).encode()


def sitemap(slugs, countries=("ca", "us")):
    locs = "".join(f"<url><loc>https://map.test/{c}/products/{s}</loc></url>" for s in slugs for c in countries)
    return (f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{locs}'
            "<url><loc>https://map.test/us/blogs/news</loc></url></urlset>").encode()


class Base(unittest.TestCase):
    def setUp(self):
        for name, value in (("SHOPIFY_PAUSE", 0),):
            p = mock.patch.object(t, name, value)
            p.start()
            self.addCleanup(p.stop)

    def run_with(self, sources, fetch, state=None, now=NOW):
        with mock.patch.object(t, "load_sources", lambda: sources):
            return t.collect(state or {}, now=now, fetch=fetch)

    def shop(self, products, state=None, now=NOW, src=SHOP):
        return self.run_with([src], lambda u, to: (shopify_page(products, u), {}), state, now)

    def map(self, slugs, state=None, now=NOW, page=None, src=MAP):
        self.opened = []

        def fetch(url, timeout):
            if url.endswith("/sitemap.xml"):
                return sitemap(slugs), {}
            self.opened.append(url)
            if page:
                return page(url), {}
            name = url.rsplit("/", 1)[1]
            return (f'<html><head><title>x</title><meta property="og:title" content="Telescopio {name} | Mapa">'
                    f'<meta property="og:description" content="Desc {name}"></head>').encode(), {}
        return self.run_with([src], fetch, state, now)

    def titles(self, result):
        return [i["title"] for i in result[0]]


class Dated(Base):
    def test_first_run_returns_last_45_days_by_creation(self):
        r = self.shop(OLD + [product(100, "Zenith X-100", 29, 8), product(101, "Justo dentro", 44),
                             product(102, "Justo fuera", 46), product(103, "Binoculares 10x42", 1460, 5)])
        self.assertEqual(sorted(self.titles(r)), ["Justo dentro", "Zenith X-100"])
        self.assertEqual(r[2], [("Marca", 34, None)])

    def test_item_shape(self):
        item = self.shop(OLD + [product(100, "Cámara &amp; <b>Nueva</b>", 3, handle="camara")])[0][0]
        self.assertEqual(item, {
            "id": "https://shop.test/products/camara", "url": "https://shop.test/products/camara",
            "title": "Cámara & Nueva", "date": "2026-12-19", "source": "Marca (tienda)", "brand": "Marca", "via": None,
            "is_youtube": False, "is_mfg": True, "is_store": True, "body_content": "Texto"})

    def test_second_run_is_silent_and_input_state_untouched(self):
        products = OLD + [product(100, "Nuevo", 3)]
        _, state, _ = self.shop(products)
        before = copy.deepcopy(state)
        self.assertEqual(self.titles(self.shop(products, state)), [])
        self.assertEqual(self.titles(self.shop(products + [product(101, "Otro", 0)], state)), ["Otro"])
        self.assertEqual(state, before)

    def test_unsaved_state_repeats_items(self):
        _, state, _ = self.shop(OLD)
        products = OLD + [product(100, "Nuevo", 1)]
        self.assertEqual(self.titles(self.shop(products, state)), ["Nuevo"])
        self.assertEqual(self.titles(self.shop(products, state)), ["Nuevo"])

    def test_long_draft_enters_but_republication_does_not(self):
        _, state, _ = self.shop(OLD)
        items, _, _ = self.shop(OLD + [product(100, "Borrador largo", 119, 2),
                                       product(101, "De 2022 republicado", 1460, 2),
                                       product(102, "Antiguo sin novedad", 119, 100)], state)
        self.assertEqual([(i["title"], i["date"]) for i in items], [("Borrador largo", "2026-12-20")])

    def test_seen_product_that_leaves_and_returns_is_not_new(self):
        p = product(100, "Va y viene", 100, 90)
        _, state, _ = self.shop(OLD + [p])
        _, state, _ = self.shop(OLD, state)
        self.assertEqual(self.titles(self.shop(OLD + [dict(p, published_at=ago(0))], state)), [])

    def test_reimport_with_new_ids_same_handles_is_not_new(self):
        _, state, _ = self.shop(OLD)
        again = [dict(p, id=p["id"] + 5000, created_at=ago(0), published_at=ago(0)) for p in OLD[:3]] + OLD[3:]
        self.assertEqual(self.shop(again, state)[0], [])

    def test_unreadable_date_passes_only_after_first_run(self):
        odd = product(100, "Sin fecha", 1, created_at="ayer")
        self.assertEqual(self.shop(OLD + [odd])[0], [])
        _, state, _ = self.shop(OLD)
        self.assertEqual([i["date"] for i in self.shop(OLD + [odd], state)[0]], ["2026-12-22"])

    def test_pagination_reads_everything(self):
        many = [product(i, f"Viejo {i}") for i in range(1, 251)] + [product(999, "En la página dos", 1)]
        r = self.shop(many)
        self.assertEqual(r[2][0][1], 251)
        self.assertEqual(self.titles(r), ["En la página dos"])

    def test_failure_on_second_page_keeps_photo(self):
        many = [product(i, f"Viejo {i}") for i in range(1, 252)]
        _, state, _ = self.shop(many)

        def fetch(url, timeout):
            if url.endswith("page=2"):
                raise t.FetchError("HTTP 500", 500)
            return shopify_page(many, url), {}
        items, new, health = self.run_with([SHOP], fetch, state)
        self.assertEqual((items, health[0][2]), ([], "HTTP 500"))
        self.assertEqual(new["stores"]["shop.test"]["seen"], state["stores"]["shop.test"]["seen"])


class WordPress(Base):
    def wp(self, products, state=None, total=None):
        body = json.dumps(products).encode()
        return self.run_with([WP], lambda u, to: (body, {"x-wp-total": str(total or len(products))}), state)

    def entry(self, pid, title, days, link=None):
        return {"id": pid, "date": ago(days)[:19], "link": link or f"https://wp.test/product/p{pid}/",
                "title": {"rendered": title}, "excerpt": {"rendered": "<p>Sensor</p>"}}

    def test_wordpress(self):
        old = [self.entry(i, f"Viejo {i}", 300) for i in range(5)]
        r = self.wp(old + [self.entry(50, "Neptune 676M &#8211; 2&#8243;", 21),
                           self.entry(51, "Enlace ajeno", 1, "https://malo.test/x")])
        self.assertEqual([(i["title"], i["date"], i["body_content"]) for i in r[0]],
                         [("Neptune 676M – 2″", "2026-12-01", "Sensor")])
        self.assertEqual(self.wp(old + [self.entry(50, "Neptune 676M", 21)], r[1])[0], [])

    def test_incomplete_catalog_against_header(self):
        r = self.wp([self.entry(i, f"Viejo {i}", 1) for i in range(5)], total=40)
        self.assertEqual(r[0], [])
        self.assertIn("incompleto", r[2][0][2])


class Protection(Base):
    """Una lectura mala no toca la foto; una avalancha la actualiza sin avisar."""

    def assert_photo_kept(self, body, state, expected):
        items, new, health = self.run_with([SHOP], lambda u, to: (body, {}), state)
        self.assertEqual(items, [])
        self.assertIn(expected, health[0][2])
        for key in ("seen", "count", "last_ok"):
            self.assertEqual(new["stores"]["shop.test"][key], state["stores"]["shop.test"][key])

    def test_bad_responses_keep_photo(self):
        _, state, _ = self.shop(OLD)
        good = shopify_page(OLD, "page=1")
        self.assert_photo_kept(b"", state, "JSON")
        self.assert_photo_kept(good[:-200], state, "JSON")
        self.assert_photo_kept(b'{"products": []}', state, "vacío")
        self.assert_photo_kept(b'{"error": 1}', state, "sin lista")
        self.assert_photo_kept(b"<html>mantenimiento</html>", state, "JSON")

    def test_shrunk_catalog_keeps_photo_and_no_avalanche_on_return(self):
        _, state, _ = self.shop(OLD)
        items, shrunk, health = self.shop(OLD[:10] + [product(100, "Nuevo", 1)], state)
        self.assertEqual(items, [])
        self.assertIn("encogido", health[0][2])
        self.assertEqual(shrunk["stores"]["shop.test"]["seen"], state["stores"]["shop.test"]["seen"])
        self.assertEqual(shrunk["stores"]["shop.test"]["count"], 30)
        # lo nuevo que venía en la lectura mala no se pierde: sale al volver
        items, back, health = self.shop(OLD + [product(100, "Nuevo", 1)], shrunk)
        self.assertEqual(([i["title"] for i in items], health[0][2]), (["Nuevo"], None))
        self.assertNotIn("shrink", back["stores"]["shop.test"])

    def test_persistent_shrink_is_accepted_without_forgetting(self):
        _, state, _ = self.shop(OLD)
        for i in range(t.SHRINK_ACCEPT_READS + 1):
            now = NOW + timedelta(hours=12 * i)
            _, state, health = self.shop(OLD[:10], state, now)
            if i < 6:
                self.assertIn("encogido", health[0][2])
        self.assertIsNone(health[0][2])
        self.assertEqual(state["stores"]["shop.test"]["count"], 10)
        self.assertEqual(self.shop(OLD, state)[0], [])
        self.assertIn("30", state["stores"]["shop.test"]["seen"])

    def test_many_quick_shrunk_reads_are_not_enough(self):
        _, state, _ = self.shop(OLD)
        for i in range(t.SHRINK_ACCEPT_READS + 3):
            _, state, health = self.shop(OLD[:10], state, NOW + timedelta(minutes=i))
        self.assertIn("encogido", health[0][2])

    def test_avalanche_updates_photo_and_returns_nothing(self):
        _, state, _ = self.shop(OLD)
        words = ("alfa beta gamma delta epsilon zeta eta theta iota kappa lambda mi ni xi omicron pi ro sigma tau "
                 "ypsilon fi ji psi omega").split()
        flood = OLD + [product(500 + i, f"{w} {i}", 0) for i, w in enumerate(words)]
        items, new, health = self.shop(flood, state)
        self.assertEqual(items, [])
        self.assertIn("rediseño", health[0][2])
        self.assertIn("alfa 0", health[0][2])
        self.assertEqual(self.shop(flood, new)[::2], ([], [("Marca", 54, None)]))

    def test_used_lots_do_not_count_as_avalanche(self):
        _, state, _ = self.shop(OLD)
        lots = [product(500 + i, f"Used - Cosa {i}", 0) for i in range(40)]
        self.assertEqual(self.titles(self.shop(OLD + lots + [product(900, "Nuevo", 0)], state)), ["Nuevo"])

    def test_small_first_photo_is_rejected(self):
        items, new, health = self.shop(OLD[:3], src=dict(SHOP, min=20))
        self.assertIn("demasiado pequeña", health[0][2])
        self.assertNotIn("seen", new["stores"]["shop.test"])


class Sitemap(Base):
    BASE = [f"viejo-{i}" for i in range(30)]

    def test_first_run_only_photo(self):
        items, state, health = self.map(self.BASE)
        self.assertEqual((items, self.opened, health), ([], [], [("Mapa", 30, None)]))
        self.assertEqual(len(state["stores"]["map.test"]["seen"]), 30)

    def test_new_url_once_per_country_with_page_title(self):
        _, state, _ = self.map(self.BASE)
        items, new, _ = self.map(self.BASE + ["draco"], state)
        self.assertEqual([(i["title"], i["url"], i["date"], i["body_content"]) for i in items],
                         [("Telescopio draco", "https://map.test/us/products/draco", "2026-12-22", "Desc draco")])
        self.assertEqual(self.opened, ["https://map.test/us/products/draco"])
        self.assertEqual(self.map(self.BASE + ["draco"], new)[0], [])

    def test_truncated_or_foreign_xml_keeps_photo(self):
        _, state, _ = self.map(self.BASE)
        for body in (sitemap(self.BASE)[:-40], b"", b"<sitemapindex/>", b"<!DOCTYPE x><urlset/>", b"<urlset/>"):
            items, new, health = self.run_with([MAP], lambda u, to: (body, {}), state)
            self.assertEqual(items, [])
            self.assertIsNotNone(health[0][2])
            self.assertEqual(new["stores"]["map.test"]["seen"], state["stores"]["map.test"]["seen"])

    def test_avalanche_opens_no_pages(self):
        _, state, _ = self.map(self.BASE)
        redesign = self.BASE + [f"nuevo-{i}" for i in range(40)]
        items, new, health = self.map(redesign, state)
        self.assertEqual((items, self.opened), ([], []))
        self.assertIn("rediseño", health[0][2])
        self.assertEqual(self.map(redesign, new)[0], [])

    def test_page_cap_defers_the_rest(self):
        names = ["alfa", "bravo", "coral", "delta", "eco", "fuego", "golf", "hotel", "india", "julia"]
        _, state, _ = self.map(self.BASE)
        got = []

        def page(url):
            return f"<title>{url.rsplit('/', 1)[1]}</title>".encode()
        for expected in (t.MAX_TITLE_PAGES, 2, 0):
            items, state, _ = self.map(self.BASE + names, state, page=page)
            self.assertEqual(len(self.opened), expected)
            got += [i["title"] for i in items]
        self.assertEqual(sorted(got), names)

    def failing(self, status):
        def page(url):
            raise t.FetchError(f"HTTP {status}", status)
        _, state, _ = self.map(self.BASE)
        out = []
        for _ in range(t.PAGE_ATTEMPTS + 1):
            items, state, _ = self.map(self.BASE + ["mi-montura"], state, page=page)
            out.append([i["title"] for i in items])
        return out, state["stores"]["map.test"]

    def test_unreadable_page_is_retried_then_announced_by_slug(self):
        out, st = self.failing(500)
        self.assertEqual(out, [[], [], ["mi montura"], []])
        self.assertNotIn("attempts", st)

    def test_missing_page_is_never_announced(self):
        self.assertEqual(self.failing(404)[0], [[], [], [], []])

    def test_open_box_slug_is_skipped_without_opening(self):
        _, state, _ = self.map(self.BASE)
        self.assertEqual(self.map(self.BASE + ["dwarf-3-open-box"], state)[0], [])
        self.assertEqual(self.opened, [])


class Noise(Base):
    def test_not_new_products(self):
        for title in ("Used - EclipSmart Filter", "USED - AZ-EQ5", "[Refurbished] Cat 51", "Certified Pre-Owned iEXOS-100",
                      "Dwarf 3 Open Box", "Celestron.com E-Gift Card", "[Bundle] Cat 91 & ZWO AM5N", "Atlas All Filters Bundle",
                      "[X] Ultra-Cat 56 & ZWO AM3 Full Package", "Vaonis Care", "Shipping Protection", "Extended Warranty",
                      "Replacement White Tube", "AM3 Motherboard", "Logo T-Shirt", "Eclipse Glasses — 1,000 Pack"):
            self.assertTrue(t.is_noise(title), title)
        self.assertTrue(t.is_noise("ZenithStar 103", "refurbished-zenithstar-103"))
        self.assertTrue(t.is_noise("Protección", type_="Warranty"))
        self.assertTrue(t.is_noise("Dew Heater", tags=["celestron_outlet"]))

    def test_when_in_doubt_it_passes(self):
        for title in ("Zenith Core X-100", "Atlas Dark Calibration Filter", "Elite Drawer OAG Kit", "Hestia - Solar Pack",
                      "LS152THa Premium Kit", "FF90 APO Refractor/FF90 APO Bundle", "Lithium Battery Pack 12V",
                      "[Prototype] Cat 61 WIFD", "Adapter that can be used with OAG", "Lens Care Case"):
            self.assertFalse(t.is_noise(title), title)

    def test_combinations_and_region_variants_of_known_products(self):
        known = {t._norm("BT 150mm ED Binocular"), t._norm("AM5N Mount")}
        for title in ("BT 150mm ED Binocular + U-Mount", "AM5N Mount & Tripod", "AM5N Mount (EU plug)", "AM5N Mount - US version"):
            self.assertTrue(t.is_repackaged(title, known), title)
        for title in ("BT 150mm ED Binocular", "Sidara Nano + Tripod", "AM7 Mount (EU)", "AM5N Mount Pro"):
            self.assertFalse(t.is_repackaged(title, known), title)

    def test_filter_is_applied(self):
        r = self.shop(OLD + [product(100, "Used - Cosa", 1), product(101, "Viejo 3 + Trípode", 1),
                             product(102, "Viejo 4 (EU plug)", 1), product(103, "Montura X", 1),
                             product(104, "Montura X (EU plug)", 1)])
        self.assertEqual(self.titles(r), ["Montura X"])


class Grouping(Base):
    ATLAS = [product(200 + i, f"Atlas {n} Filter", 2, 1) for i, n in
             enumerate(("Dark Calibration", "Solar", "Dual Band", "Light Pollution"))]

    def test_same_family_same_day_is_one_item_with_every_name(self):
        items = self.shop(OLD + self.ATLAS + [product(300, "Zenith Core X-100", 2, 1)])[0]
        self.assertEqual(sorted(i["title"] for i in items),
                         ["Atlas Filter: Dark Calibration, Dual Band, Light Pollution, Solar", "Zenith Core X-100"])
        body = next(i for i in items if i["title"].startswith("Atlas"))["body_content"]
        for p in self.ATLAS:
            self.assertIn(p["title"], body)
            self.assertIn(p["handle"], body)

    def test_other_day_or_other_family_stays_apart(self):
        other_day = [product(200, "Atlas Solar Filter", 9, 9), product(201, "Atlas Dual Band Filter", 2, 2)]
        self.assertEqual(len(self.shop(OLD + other_day)[0]), 2)
        self.assertFalse(t.same_family("Seestar S50 Pro Smart Telescope", "Seestar S30 Plus Smart Telescope", "Seestar"))
        self.assertFalse(t.same_family("Cat A-51 WIFD", "Zenith Core X-100", "William Optics"))

    def test_long_group_keeps_names_and_bounded_title(self):
        many = [product(200 + i, f"Atlas {'x' * 30}{i} Filter", 1) for i in range(8)]
        item, = self.shop(OLD + many)[0]
        self.assertLessEqual(len(item["title"]), t.MAX_TITLE)
        self.assertIn("(y 7 más)", item["title"])
        for p in many:
            self.assertIn(p["title"], item["body_content"])


class Isolation(Base):
    def test_one_store_failing_does_not_affect_others(self):
        def fetch(url, timeout):
            if "wp.test" in url:
                raise RuntimeError("explota")
            return shopify_page(OLD + [product(100, "Nuevo", 1)], url), {}
        broken = {"brand": "Rota", "kind": "loquesea", "host": "rota.test"}
        evil = {"brand": "Host", "kind": "shopify", "host": "a.test/x?"}
        items, _, health = self.run_with([WP, broken, evil, SHOP], fetch)
        self.assertEqual([i["title"] for i in items], ["Nuevo"])
        self.assertEqual([h[0] for h in health], ["Wepe", "Rota", "Host", "Marca"])
        self.assertIn("explota", health[0][2])
        self.assertTrue(health[1][2] and health[2][2])
        self.assertIsNone(health[3][2])

    def test_429_stops_the_queue_and_rotates_next_time(self):
        shops = [dict(SHOP, brand=b, host=f"{b}.test") for b in ("a", "b", "c")]
        asked = []

        def fetch(url, timeout):
            asked.append(url.split("/")[2])
            if asked[-1] == "a.test":
                raise t.FetchError("HTTP 429", 429)
            return shopify_page(OLD, url), {}
        _, state, health = self.run_with(shops, fetch)
        self.assertEqual(asked, ["a.test"])
        self.assertIn("aplazada", health[1][2])
        self.assertIn("aplazada", health[2][2])
        asked.clear()
        _, _, health = self.run_with(shops, fetch, state, NOW + timedelta(hours=4))
        self.assertEqual(asked, ["b.test", "c.test", "a.test"])
        self.assertEqual([h[2] for h in health], ["HTTP 429", None, None])

    def test_broken_config_is_reported(self):
        with mock.patch.object(t, "load_sources", side_effect=ValueError("json malo")):
            items, state, health = t.collect({"stores": {"x": {"seen": ["1"]}}}, now=NOW, fetch=None)
        self.assertEqual((items, state), ([], {"stores": {"x": {"seen": ["1"]}}}))
        self.assertIn("json malo", health[0][2])

    def test_hung_store_does_not_block(self):
        def fetch(url, timeout):
            if "wp.test" in url:
                time.sleep(1.5)
                return b"[]", {}
            return shopify_page(OLD, url), {}
        with mock.patch.object(t, "HARD_LIMIT", 0.4):
            start = time.monotonic()
            _, _, health = self.run_with([WP, SHOP], fetch)
        self.assertLess(time.monotonic() - start, 1.2)
        self.assertEqual([h[2] for h in health], ["sin tiempo en esta pasada", None])

    def test_budget_is_passed_to_requests(self):
        seen = []

        def fetch(url, timeout):
            seen.append(timeout)
            return shopify_page(OLD, url), {}
        self.run_with([SHOP], fetch)
        self.assertLessEqual(seen[0], t.REQUEST_TIMEOUT)
        with mock.patch.object(t, "TOTAL_BUDGET", 0):
            health = self.run_with([SHOP], fetch)[2]
        self.assertEqual((len(seen), health[0][2]), (1, "sin tiempo en esta pasada"))


class _FakeResponse:
    status = 200

    def __init__(self, body, headers=None):
        self.body, self.headers = body, headers or {}

    def read1(self, n):
        chunk, self.body = self.body[:n], self.body[n:]
        return chunk

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class RemoteDataIsHostile(Base):
    def test_only_https_of_expected_host(self):
        for url in ("https://map.test/a", "https://www.map.test/a"):
            self.assertTrue(t._same_site(url, "map.test"), url)
        for url in ("http://map.test/a", "https://malo.test/a", "https://map.test.malo.test/", "https://map.test@malo.test/",
                    "https://u@map.test/", "https://map.test:8443/", "javascript:alert(1)", "https://map.test:x/"):
            self.assertFalse(t._same_site(url, "map.test"), url)

    def test_foreign_urls_in_sitemap_are_ignored(self):
        body = sitemap(["a"]).replace(b"</urlset>", b"<url><loc>https://malo.test/us/products/b</loc></url></urlset>")
        recs = t.read_sitemap(MAP, t._Client(lambda u, to: (body, {}), time.monotonic() + 9))
        self.assertEqual([r["url"] for r in recs], ["https://map.test/us/products/a"])

    def test_redirect_outside_is_refused(self):
        req = urllib.request.Request("https://map.test/a")
        with self.assertRaises(t.FetchError):
            t._SameSiteRedirects().redirect_request(req, None, 302, "", {}, "https://malo.test/a")
        self.assertIsNotNone(t._SameSiteRedirects().redirect_request(req, None, 302, "", {}, "https://www.map.test/a"))

    def test_text_is_bounded_and_clean(self):
        self.assertEqual(t.clean_text("A &lt;script&gt;x&lt;/script&gt;\n\x07\u202eB<style>.a{}</style> &amp;amp; C", 99), "A x B & C")
        title = self.shop(OLD + [product(100, "Largo " * 200, 1)])[0][0]["title"]
        self.assertLessEqual(len(title), t.MAX_TITLE)

    def test_size_and_truncation_limits(self):
        def answer(body, headers=None):
            return mock.patch.object(t._opener, "open", lambda *a, **k: _FakeResponse(body, headers))
        with answer(b"hola", {"Content-Length": "4"}):
            self.assertEqual(t.http_fetch("https://x.test/", 5)[0], b"hola")
        with answer(b"hola", {"Content-Length": "40"}), self.assertRaisesRegex(t.FetchError, "truncada"):
            t.http_fetch("https://x.test/", 5)
        with mock.patch.object(t, "MAX_BYTES", 3), answer(b"hola"), self.assertRaisesRegex(t.FetchError, "grande"):
            t.http_fetch("https://x.test/", 5)

    def test_tls_is_verified(self):
        ctx = t._tls_context()
        self.assertEqual((ctx.verify_mode, ctx.check_hostname), (ssl.CERT_REQUIRED, True))


class StateFile(Base):
    def test_round_trip_missing_and_damaged(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "estado.json")
            self.assertEqual(t.load_state(path), {})
            _, state, _ = self.shop(OLD)
            self.assertEqual(os.listdir(d), [])
            t.save_state(path, state)
            self.assertEqual(t.load_state(path), state)
            self.assertEqual(os.listdir(d), ["estado.json"])
            with self.assertRaises(TypeError):
                t.save_state(path, {"stores": {"x": object()}})
            with mock.patch.object(t.os, "replace", side_effect=OSError("disco")), self.assertRaises(OSError):
                t.save_state(path, {"stores": {}})
            self.assertEqual(t.load_state(path), state)      # el anterior sigue entero
            self.assertEqual(os.listdir(d), ["estado.json"])  # y sin temporales
            for bad in ("{", "[]", '{"stores": []}'):
                with open(path, "w", encoding="utf-8") as f:
                    f.write(bad)
                with self.assertRaises(ValueError):
                    t.load_state(path)


class RealConfig(Base):
    CASES = {   # rutas reales vistas el 22-12-2026: (son producto, no lo son)
        "www.touptek-astro.com": (["/SkyEye-Plus/SkyEye26AC-Plus/", "/StellaVita/StellaVita-Pro/", "/telescopes/HOPE-D60/"],
                                  ["/", "/telescopes/", "/es-es/telescopes/HOPE-D60/", "/blog/atr533c", "/StellaVita/FAQ/",
                                   "/privacy/Alliance/", "/product-select/equipment-wizard/", "/de-de/blog/"]),
        "www.sharpstar-optics.com": (["/Products_1/UF300.html", "/Products_2/153.html"],
                                     ["/Products/53.html", "/product_detail_1_1/53.html", "/tagdetail/1.html", "/Products.html"]),
        "takahashi-europe.com": (["/catalog/telescopes/refractors/fc-76/", "/references/TKA31584/en"],
                                 ["/", "/news/x", "/catalog/", "/references/", "/references"]),
        "www.qhyccd.com": (["/minicam8-imx585/"], ["/fr/minicam8/", "/tag/x/", "/warranty/", "/black-friday-2026/"]),
        "www.rainbowastro.com": (["/rst-300/"], ["/ko/rst-300/", "/download/", "/contact-us/"]),
        "www.baader-planetarium.com": (["/en/t-2-bbhs-diagonal.html", "/en/blog/product-news-april-2026/"],
                                       ["/en/", "/de/x.html", "/en/blog/x.html", "/en/blog/", "/en/blog/tag/moravian/",
                                        "/en/blog/mapped-posts/iac-atlas-p-new-generation/", "/en/x/"]),
        "www.skywatcher.com": (["/post/advertisement/heliostar-150ha"], ["/post/advertisement/", "/product/x"]),
        "www.optolong.com": (["/cms/document/detail/id/612.html"], ["/cms/column/index/id/7.html"]),
        "www.dwarflab.com": (["/us/products/draco-smart-telescope"], ["/us/products", "/us/collections/accessories"]),
    }

    def test_every_source_is_complete(self):
        sources = t.load_sources()
        self.assertEqual(len({s["host"] for s in sources}), len(sources))
        for s in sources:
            self.assertIn(s["kind"], t.READERS)
            self.assertTrue(s["brand"] and s["min"] > 0)

    def test_product_patterns(self):
        sources = {s["host"]: s for s in t.load_sources()}
        self.assertEqual({h for h, s in sources.items() if s["kind"] == "sitemap"}, set(self.CASES))
        for host, (yes, no) in self.CASES.items():
            body = "<urlset>" + "".join(f"<url><loc>https://{host}{p}</loc></url>" for p in yes + no) + "</urlset>"
            if sources[host].get("html"):
                body = "<!DOCTYPE html>" + "".join(f"<a class='x' href='{p}#top'>t</a>" for p in yes + no)
            recs = t.read_sitemap(sources[host], t._Client(lambda u, to: (body.encode(), {}), time.monotonic() + 9))
            self.assertEqual([r["url"] for r in recs], [f"https://{host}{p}" for p in yes])

    def test_product_identity(self):
        """La ficha en inglés y sin idioma son la misma; la del blog y la del producto con el mismo nombre, no."""
        sources = {s["host"]: s for s in t.load_sources()}
        for host, paths, keys in (("takahashi-europe.com", ["/references/OU060/en", "/references/OU060", "/references/en", "/catalog/a/fc-76/en",
                                                             "/catalog/a/toa-130/"], ["ou060", "fc-76", "toa-130"]),
                                  ("www.baader-planetarium.com", ["/en/blog/part-1/", "/en/part-1.html"], ["blog/part-1", "part-1"])):
            body = "<urlset>" + "".join(f"<url><loc>https://{host}{p}</loc></url>" for p in paths) + "</urlset>"
            recs = t.read_sitemap(sources[host], t._Client(lambda u, to: (body.encode(), {}), time.monotonic() + 9))
            self.assertEqual([(r["keys"], r["slug"]) for r in recs], [([k], k.rsplit("/", 1)[-1]) for k in keys])

    def test_every_catalogue_is_asked_at_its_own_path(self):
        asked = []

        def fetch(url, timeout):
            asked.append(url.split("?")[0])
            raise t.FetchError("HTTP 500", 500)
        _, _, health = t.collect({}, now=NOW, fetch=fetch)
        for url in ("https://khanscope.com/collections/antlia-astronomy-filters/products.json",
                    "https://pegasusastro.com/wp-json/wp/v2/products", "https://www.zwoastro.com/wp-json/wp/v2/product",
                    "https://www.qhyccd.com/en/sitemap.xml", "https://www.celestron.com/products.json"):
            self.assertIn(url, asked)
        for s in t.load_sources():
            if s.get("path"):
                self.assertIn(f"https://{s['host']}{s['path']}", asked)
        self.assertEqual(len({h[0] for h in health}), len(t.load_sources()))    # la salud va por nombre

    def test_listing_page_without_opening_the_product(self):
        src = {"brand": "L", "kind": "sitemap", "host": "l.test", "path": "/list/", "html": True, "titles": False,
               "product": r"^/list/([^/]+)/?$", "via": "Tienda X"}
        asked = []

        def fetch(slugs):
            def f(url, timeout):
                asked.append(url)
                return "".join(f'<a href="{s}/">x</a>' for s in slugs + ["https://otra.test/list/z"]).encode(), {}
            return f
        old = [f"p{i}" for i in range(10)]
        items, state, _ = self.run_with([src], fetch(old))
        self.assertEqual(items, [])
        items, _, _ = self.run_with([src], fetch(old + ["heliostar-150ha"]), state)
        self.assertEqual([(i["title"].lower(), i["url"], i["via"]) for i in items],
                         [("heliostar 150ha", "https://l.test/list/heliostar-150ha/", "Tienda X")])
        self.assertEqual(set(asked), {"https://l.test/list/"})


if __name__ == "__main__":
    unittest.main()
