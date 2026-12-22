"""Uniones entre scraper_equipment.main(), las tiendas, la salud de las fuentes y las candidatas. Sin red.

python -m unittest discover -s tools -p "test_integracion_equipo.py" -v
"""
import json
import os
import unittest
from unittest import mock

import test_filtro_equipo as tf
from test_filtro_equipo import answer, cu, day, entry, item, se

import salud_fuentes as sf
import tiendas


def store_item(title, brand="Player One"):
    return item(title, source=f"{brand} (tienda)", is_store=True, brand=brand)


class StoreTests(tf.Pipeline):
    def setUp(self):
        super().setUp()
        self.photo, self.health = (os.path.join(self.dir, n) for n in ("tiendas.json", "salud.json"))

    def run_stores(self, found, health=(("Player One", 112, None),), feed=(), ai=None, collect=None, **kw):
        state = {"stores": {"h": {"seen": ["x"]}}}
        collect = collect or (lambda old, **k: (list(found), state, list(health)))
        with mock.patch.object(tiendas, "collect", collect), mock.patch.object(tiendas, "STATE_FILE", self.photo), \
                mock.patch.object(sf, "STATE_FILE", self.health), \
                mock.patch.object(sf, "save", lambda s: self._dump(self.health, s)):
            return self.run_main(list(feed), ai or (lambda t, p: answer()), **kw)

    @staticmethod
    def _dump(path, data):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)

    def test_producto_de_tienda_llega_al_correo_y_no_se_publica(self):
        it = store_item("Neptune 676M SQR USB3.0 Mono Camera (IMX676)")
        db = self.run_stores([it])
        self.assertCandidateOnly(it, db)
        cand = self.candidates()[it["title"]]
        self.assertIn("web oficial de Player One", cand["reason"])
        self.assertEqual(cand["publish"]["source_type"], "official")
        self.assertTrue(os.path.exists(self.photo))

    def test_la_ia_no_puede_descartar_un_producto_de_tienda(self):
        it = store_item("Zenith Core X-100", "William Optics")
        with mock.patch.object(se, "process_candidate_with_gemini", lambda *a: {**answer(), "score": 0}):
            self.run_stores([it])
        cand = self.candidates()[it["title"]]
        self.assertEqual(cand["status"], "pending")
        doc = cu.load_candidatas(self.cands)
        self.assertEqual(len(cu.select_for_digest(doc, set(), {it["source"]: {"action": "mute"}})), 1)

    def test_lo_que_la_bitacora_ya_cubre_se_ofrece_avisando(self):
        self.write_db([entry("Introducing the ZWO Seestar S30 Plus", tags=("ZWO", "S30 Plus"))])
        self.run_stores([store_item("Seestar S30 Plus Smart Telescope", "Seestar"), store_item("Seestar S90", "Seestar")])
        reasons = {k: c["reason"] for k, c in self.candidates().items()}
        self.assertIn("ya habla de ese modelo", reasons["Seestar S30 Plus Smart Telescope"])
        self.assertNotIn("ya habla", reasons["Seestar S90"])

    def test_si_no_se_guardan_las_candidatas_la_foto_no_avanza(self):
        real = cu.save_json

        def broken(path, data):
            if path == self.cands:
                raise OSError("disco")
            return real(path, data)
        with mock.patch.object(cu, "save_json", broken):
            self.run_stores([store_item("Neptune 676M")])
        self.assertFalse(os.path.exists(self.photo))

    def test_en_seco_no_se_consultan_ni_se_escribe(self):
        def boom(*a, **k):
            raise AssertionError("consultó las tiendas en seco")
        self.run_stores([], collect=boom, keys=(), env={"CANDIDATAS_FILE": self.cands, "VISTAS_FILE": self.vistas, "TIENDAS_FILE": ""})
        self.assertNotIn("consultó", self.log)
        self.assertFalse(os.path.exists(self.photo) or os.path.exists(self.health))

    def test_un_fallo_de_las_tiendas_no_para_lo_demas(self):
        def boom(*a, **k):
            raise RuntimeError("foto rota")
        it = item("Celestron introduces the CGX-9 mount")
        db = self.run_stores([], collect=boom, feed=[it])
        self.assertPublished(it, db)
        self.assertFalse(os.path.exists(self.photo))

    def test_la_salud_recoge_fuentes_y_tiendas_con_su_error(self):
        self.run_stores([], health=(("Vaonis", 42, None), ("Lunt", 0, "HTTP 403")), feed=[item("ZWO AM9 mount")])
        with open(self.health, encoding="utf-8") as f:
            src = json.load(f)["sources"]
        self.assertEqual(set(src), {"x", "Vaonis (tienda)", "Lunt (tienda)"})
        self.assertEqual((src["Lunt (tienda)"]["fail_count"], src["Lunt (tienda)"]["last_error"]), (1, "HTTP 403"))
        self.assertEqual(src["Vaonis (tienda)"]["fail_count"], 0)


class BrandTests(unittest.TestCase):
    def test_marcas_que_la_prensa_descartaba(self):
        for b in ("Askar", "Sharpstar", "Svbony", "PlaneWave", "Lunt", "Atik", "Moravian", "ZWO", "Sky-Watcher"):
            self.assertTrue(se.check_press_relevance(f"{b} unveils new telescope"), b)
        self.assertTrue(se.check_press_relevance("Celestron’s new Origin smart telescope"))
        self.assertTrue(se.check_press_relevance("Sky-Watcher Introduces Heliostar 50: A Compact Solar Telescope"))

    def test_marca_solo_como_palabra_completa(self):
        self.assertIsNone(se.brand_in_title("Lluvia de Gemínidas esta noche"))

    def test_el_error_de_una_fuente_queda_anotado(self):
        with mock.patch.object(se.urllib.request, "urlopen", side_effect=OSError("HTTP Error 404")), \
                mock.patch("builtins.print"):
            self.assertEqual(se.fetch_feed_items({"name": "QHY", "url": "https://x", "is_youtube": False}), [])
        self.assertEqual(se.FEED_ERRORS["QHY"], "HTTP Error 404")


# Las clases importadas de test_filtro_equipo no se repiten aquí
def load_tests(loader, tests, pattern):
    suite = unittest.TestSuite()
    for cls in (StoreTests, BrandTests):
        suite.addTests(loader.loadTestsFromTestCase(cls))
    return suite


if __name__ == "__main__":
    unittest.main()
