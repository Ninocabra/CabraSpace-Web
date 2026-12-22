"""Un caso por cada fallo cierto de la revisión adversarial del 22-12-2026. Sin red.

python -m unittest discover -s tools -p "test_revision_equipo.py" -v
"""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

import test_integracion_equipo as ti
from test_filtro_equipo import answer, cu, entry, item, se
from test_integracion_equipo import store_item

import resumen_diario as rd
import salud_fuentes as sf
import tiendas as t

NOW = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)


class StoreLossTests(ti.StoreTests):
    def test_accesorio_de_un_producto_ya_cubierto_no_se_pierde(self):
        self.write_db([entry("Introducing the Vaonis Atlas", tags=("Vaonis", "Atlas"))])
        it = store_item("Atlas Solar Filter", "Vaonis")
        self.run_stores([it])
        self.assertIn(it["title"], self.candidates())

    def test_un_nombre_que_parece_relleno_no_se_pierde(self):
        it = store_item("Night Sky Binocular 15x70", "Celestron")
        self.run_stores([it])
        self.assertIn(it["title"], self.candidates())

    def test_el_tope_de_candidatas_no_tira_las_de_tienda(self):
        full = [{**cu.make_candidate(item(f"n{i}", "Blog"), "r", {}), "score": 9} for i in range(cu.MAX_PENDING)]
        doc = {"candidates": full}
        new = cu.make_candidate(store_item("Neptune 676M"), "r", {})
        cu.add_candidates(doc, [new], set())
        self.assertIn(new["id"], [c["id"] for c in doc["candidates"]])
        self.assertEqual(len(doc["candidates"]), cu.MAX_PENDING)

    def test_si_las_tiendas_fallan_no_se_olvida_su_salud(self):
        def boom(*a, **k):
            raise ValueError("foto dañada")

        def bad_config(old, **k):
            return [], {}, [("tiendas_fuentes.json", 0, "JSONDecodeError")]
        for collect, alarm in ((boom, "Tiendas (sistema)"), (bad_config, "tiendas_fuentes.json (tienda)")):
            old = sf.update({}, [("Lunt (tienda)", 0, True, "HTTP 403"), ("Retirada", 0, True, None)])
            with mock.patch.object(sf, "load", lambda: old):
                self.run_stores([], collect=collect)
            with open(self.health, encoding="utf-8") as f:
                src = json.load(f)["sources"]
            self.assertIn("Lunt (tienda)", src)
            self.assertEqual(src[alarm]["fail_count"], 1)       # y el fallo general acaba en el correo
            self.assertNotIn("Retirada", src)

    def test_en_seco_no_depende_del_entorno_ni_del_repo(self):
        calls = []
        env = {"CANDIDATAS_FILE": "", "VISTAS_FILE": "", "TIENDAS_FILE": ""}
        with mock.patch.object(cu, "CANDIDATAS_FILE", self.cands), mock.patch.object(se.fe, "SEEN_FILE", self.vistas):
            self.run_stores([], collect=lambda *a, **k: calls.append(1), keys=(), env=env)
        self.assertEqual(calls, [])
        self.assertFalse(any(map(os.path.exists, (self.photo, self.health, self.cands, self.vistas))))


class PressTests(unittest.TestCase):
    def test_takahashi_solo_si_habla_de_telescopios(self):
        self.assertIsNone(se.relaxed_press_reason("Calderano and Takahashi win at WTT Finals"))
        for title in ("Takahashi announces the TOA-150C", "New Takahashi Mewlon unveiled", "Takahashi FSQ-106EDX5 is here"):
            self.assertIsNotNone(se.relaxed_press_reason(title), title)

    def test_el_motivo_distingue_web_oficial_y_distribuidor(self):
        it = store_item("Edge 4.5nm", "Antlia")
        self.assertIn("web oficial de Antlia", se.relaxed_reason(it, "tienda"))
        self.assertIn("de Antlia en Khan Scope", se.relaxed_reason({**it, "via": "Khan Scope"}, "tienda"))


class NetworkTests(unittest.TestCase):
    def test_todas_las_llamadas_a_la_ia_llevan_limite_de_tiempo(self):
        seen = []

        def fake(req, *a, **k):
            seen.append(k.get("timeout"))
            raise OSError("corte")
        with mock.patch.object(se.urllib.request, "urlopen", fake), mock.patch("time.sleep"), \
                contextlib.redirect_stdout(io.StringIO()):
            se.process_with_gemini(item("ZWO AM9"), "k")
            se.process_candidate_with_gemini(item("ZWO AM9"), "r", [], "k")
            se.process_with_groq(item("ZWO AM9"), "k")
            se.process_with_deepseek(item("ZWO AM9"), "k")
        self.assertEqual(len(seen), 4)
        self.assertTrue(all(seen), seen)

    def test_un_feed_no_puede_colar_enlaces_que_no_son_web(self):
        rss = ("<rss><channel>" + "".join(f"<item><title>T{i}</title><link>{u}</link></item>" for i, u in enumerate(
            ["javascript:alert(1)", "data:text/html,x", "https://ok.test/a", 'https://mal.test/"x'])) + "</channel></rss>").encode()
        atom = ('<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>A</title><link href="javascript:alert(1)"/></entry>'
                '<entry><title>B</title><link href="https://ok.test/b"/></entry></feed>').encode()
        got = []
        for data in (rss, atom):
            with mock.patch.object(se.urllib.request, "urlopen", lambda *a, **k: contextlib.closing(io.BytesIO(data))):
                got += [i["url"] for i in se.fetch_feed_items({"name": "x", "url": "https://x", "is_youtube": False})]
        self.assertEqual(got, ["https://ok.test/a", "https://ok.test/b"])
        self.assertFalse(t._same_site('https://shop.test/a"b', "shop.test"))

    def test_wordpress_con_un_multiplo_exacto_de_cien_y_sin_total(self):
        src = {"brand": "W", "kind": "wordpress", "host": "wp.test"}
        page = [{"id": i, "link": f"https://wp.test/p/{i}/", "title": {"rendered": f"P{i}"}, "date": "2020-01-01T00:00:00"}
                for i in range(1, 101)]

        def fetch(url, timeout):
            if "&page=1&" in url:
                return json.dumps(page).encode(), {}
            raise t.FetchError("HTTP 400", 400)
        with mock.patch.object(t, "load_sources", lambda: [src]):
            _, _, health = t.collect({}, now=NOW, fetch=fetch)
        self.assertEqual(health, [("W", 100, None)])

    def test_la_tienda_que_se_queda_sin_tiempo_va_primero_la_proxima(self):
        srcs = [{"brand": b, "kind": "shopify", "host": f"{b}.test"} for b in ("a", "b")]
        old = {"stores": {s["host"]: {"last_try": "2026-12-20T00:00:00Z"} for s in srcs}}

        def fetch(url, timeout):
            if "//b." in url:
                raise t.OutOfTime("sin tiempo en esta pasada")
            return json.dumps({"products": [{"id": 1, "title": "X", "handle": "x", "created_at": "2020-01-01T00:00:00Z",
                                             "published_at": "2020-01-01T00:00:00Z"}]}).encode(), {}
        with mock.patch.object(t, "load_sources", lambda: srcs), mock.patch.object(t, "SHOPIFY_PAUSE", 0):
            _, state, _ = t.collect(old, now=NOW, fetch=fetch)
        self.assertGreater(state["stores"]["a.test"]["last_try"], state["stores"]["b.test"].get("last_try", ""))


class SecondRoundTests(unittest.TestCase):
    """Segunda vuelta de la revisión: catálogos nuevos y efectos de los primeros arreglos."""

    def collect(self, srcs, fetch, state=None):
        with mock.patch.object(t, "load_sources", lambda: srcs), mock.patch.object(t, "SHOPIFY_PAUSE", 0):
            return t.collect(state or {}, now=NOW, fetch=fetch)

    @staticmethod
    def sitemap(n):
        return ("<urlset>" + "".join(f"<url><loc>https://m.test/p/x{i}</loc></url>" for i in range(n)) + "</urlset>").encode()

    def test_primera_foto_corta_cuenta_como_fallo_y_acaba_avisando(self):
        src = {"brand": "M", "kind": "sitemap", "host": "m.test", "product": "^/p/([^/]+)$", "min": 50, "titles": False}
        _, _, health = self.collect([src], lambda u, to: (self.sitemap(5), {}))
        self.assertEqual(health[0][1], 0)
        self.assertIn("demasiado pequeña", health[0][2])

    def test_sin_abrir_fichas_no_se_aplaza_nada(self):
        src = {"brand": "M", "kind": "sitemap", "host": "m.test", "product": "^/p/([^/]+)$", "titles": False}
        _, state, _ = self.collect([src], lambda u, to: (self.sitemap(100), {}))
        items, _, _ = self.collect([src], lambda u, to: (self.sitemap(112), {}), state)
        got = " ".join(i["title"] + i["body_content"] for i in items)
        self.assertEqual([n for n in range(100, 112) if f"x{n}" not in got], [])

    def test_wordpress_400_con_total_declarado_es_catalogo_incompleto(self):
        page = [{"id": i, "link": f"https://wp.test/p/{i}/", "title": {"rendered": f"P{i}"}, "date": "2020-01-01T00:00:00"}
                for i in range(100)]

        def fetch(url, timeout):
            if "&page=1&" in url:
                return json.dumps(page).encode(), {"x-wp-total": "250"}
            raise t.FetchError("HTTP 400", 400)
        _, state, health = self.collect([{"brand": "W", "kind": "wordpress", "host": "wp.test"}], fetch)
        self.assertIn("incompleto", health[0][2])
        self.assertFalse(state["stores"].get("wp.test", {}).get("seen"))

    def test_enlace_gigante_de_wordpress_se_ignora(self):
        page = [{"id": 1, "link": "https://wp.test/" + "a" * 5000, "title": {"rendered": "P"}, "date": "2020-01-01T00:00:00"},
                {"id": 2, "link": "https://wp.test/ok/", "title": {"rendered": "Q"}, "date": "2020-01-01T00:00:00"}]
        _, _, health = self.collect([{"brand": "W", "kind": "wordpress", "host": "wp.test"}],
                                    lambda u, to: (json.dumps(page).encode(), {}))
        self.assertEqual(health, [("W", 1, None)])

    def test_las_que_se_quedaron_sin_tiempo_van_primero_tambien_sin_shopify(self):
        srcs = [{"brand": f"b{i}", "kind": "sitemap", "host": f"b{i}.test", "product": "^/p/(.+)$"} for i in range(8)]
        state = {"stores": {s["host"]: {"last_try": "2026-12-21T00:00:00Z"} for s in srcs[:-1]}}
        asked = []

        def fetch(url, timeout):
            asked.append(url)
            raise t.FetchError("HTTP 500", 500)
        with mock.patch.object(t, "WORKERS", 1):
            self.collect(srcs, fetch, state)
        self.assertIn("//b7.test", asked[0])

    def test_html_malicioso_no_bloquea(self):
        import time
        start = time.monotonic()
        t.clean_text("<script>" * 25_000, 100)
        t._page_links(b"<a " * 700_000, "https://x.test/")
        se._strip_html("<" * 60_000)
        t.read_product_page({}, {"url": "u", "slug": "s"}, mock.Mock(get=lambda u: (b"<meta " * 160_000, {})))
        self.assertLess(time.monotonic() - start, 3)

    def test_feed_gigante_se_corta(self):
        with mock.patch.object(se, "MAX_FEED_BYTES", 100, create=True), contextlib.redirect_stdout(io.StringIO()), \
                mock.patch.object(se.urllib.request, "urlopen", lambda *a, **k: contextlib.closing(io.BytesIO(
                    b"<rss><channel><item><title>T</title><link>https://ok.test/a</link></item>" + b" " * 200 + b"</channel></rss>"))):
            self.assertEqual(se.fetch_feed_items({"name": "x", "url": "https://x", "is_youtube": False}), [])

    def test_takahashi_apellido_tampoco_pasa_el_filtro_estricto(self):
        self.assertFalse(se.check_press_relevance("Calderano and Takahashi win 2026 WTT Finals"))
        self.assertTrue(se.check_press_relevance("Takahashi unveils new TOA-150C refractor"))

    def test_registro_de_resumenes_con_tipos_malos_se_detecta_al_cargar(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "dig.json")
            for bad in ({"digests": []}, {"digests": {}, "processed": {}}):
                cu.save_json(path, bad)
                with self.assertRaises(RuntimeError):
                    cu.load_digests(path)


class MailTests(unittest.TestCase):
    def test_registro_de_resumenes_roto_el_correo_sale_sin_candidatas(self):
        with tempfile.TemporaryDirectory() as d:
            p = {n: os.path.join(d, n) for n in ("cand", "dig", "dec", "sent", "salud")}
            cu.save_json(p["cand"], {"candidates": [cu.make_candidate(item("ZWO AM9"), "r", answer())]})
            with open(p["dig"], "w") as f:
                f.write("{roto")
            mails = []
            with mock.patch.object(cu, "CANDIDATAS_FILE", p["cand"]), mock.patch.object(cu, "DIGESTS_FILE", p["dig"]), \
                    mock.patch.object(cu, "DECISIONES_FILE", p["dec"]), mock.patch.object(rd, "STATE_FILE", p["sent"]), \
                    mock.patch.object(sf, "STATE_FILE", p["salud"]), mock.patch.object(rd, "send", lambda *a: mails.append(a)), \
                    mock.patch.object(sys, "argv", ["x"]), contextlib.redirect_stdout(io.StringIO()), \
                    mock.patch.dict(os.environ, {"GMAIL_APP_PASSWORD": "x", "RESUMEN_USER": "a@b.c", "RESUMEN_TO": "a@b.c"}):
                self.assertEqual(rd.main(), 0)
            self.assertEqual(len(mails), 1)
            self.assertNotIn("[CB-", mails[0][0])
            self.assertTrue(os.path.exists(p["sent"]))        # lo enviado queda anotado: mañana no se repite

    def test_los_json_de_estado_usan_lf_tambien_en_windows(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "a.json")
            for save in (lambda: cu.save_json(path, {"a": [1]}), lambda: sf.save(sf.update({}, [("x", 1, True, None)]), path)):
                save()
                with open(path, "rb") as f:
                    self.assertNotIn(b"\r", f.read())


def load_tests(loader, tests, pattern):
    suite = unittest.TestSuite(StoreLossTests(n) for n in vars(StoreLossTests) if n.startswith("test_"))
    for cls in (PressTests, NetworkTests, SecondRoundTests, MailTests):
        suite.addTests(loader.loadTestsFromTestCase(cls))
    return suite


if __name__ == "__main__":
    unittest.main()
