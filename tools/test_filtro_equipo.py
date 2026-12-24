"""Pruebas del filtro de noticias de equipo: dedup por modelo, tipo de contenido y memoria de decisiones.
Sin red y sin claves reales: la IA se simula en urlopen, así que se ejercita el código de los tres proveedores.

    python -m unittest discover -s tools -p "test_filtro_equipo.py" -v
"""
import contextlib
import copy
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
import urllib.error
from datetime import timedelta
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import curacion as cu
import filtro_equipo as fe

with contextlib.redirect_stdout(io.StringIO()):
    import scraper_equipment as se

ORIGIN = "Celestron Origin Tutorial: Introducing the Origin Web App with Dr. Sasse"
DRACO = "DWARFLAB Draco - Full In-Depth Review"
KEY = "CLAVE-FALSA-123"


def day(n=0):
    return (cu.utcnow() - timedelta(days=n)).strftime("%Y-%m-%d")


def item(title, source="Celestron", kind="mfg", url=None, **kw):
    d = {"title": title, "source": source, "url": url or "https://ex.com/" + re.sub(r"\W+", "-", title.lower()),
         "date": day(), "is_youtube": False, "is_mfg": kind == "mfg", "is_press": kind == "press", "body_content": ""}
    d["id"] = d["url"]
    d.update(kw)
    return d


def entry(title, tags=(), source_type="official", **kw):
    return {"id": "https://ex.com/db/" + title, "url": "https://ex.com/db/" + title, "title_en": title, "title_es": title,
            "tags": list(tags), "source_type": source_type, "source": "x", "date": day(9), "category_en": "TELESCOPES", **kw}


def answer(content_type="new_product", relevant=True, tags=("ZWO",), **kw):
    """Lo que contesta la IA. content_type=None: respuesta sin ese campo."""
    d = {"relevant": relevant, "title_es": "T-ES", "title_en": "T-EN", "summary_es": "s", "summary_en": "s",
         "category_es": "TELESCOPIOS", "category_en": "TELESCOPES", "tags": list(tags), **kw}
    if content_type is not None:
        d["content_type"] = content_type
    return d


def http_error(code):
    return urllib.error.HTTPError("https://api/x?key=" + KEY, code, "err " + KEY, {}, None)


class Pipeline(unittest.TestCase):
    """Ejecuta main() entera contra ficheros temporales."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.db_file, self.cands, self.vistas, self.decisions = (
            os.path.join(self.dir, n) for n in ("eq.json", "cand.json", "vistas.json", "dec.json"))
        self.write_db([])
        # main() también consulta las tiendas y anota la salud de las fuentes: aquí, ni red ni ficheros del repo.
        for patcher in (mock.patch.object(se.tiendas, "collect", lambda state, **k: ([], {}, [])),
                        mock.patch.object(se.tiendas, "STATE_FILE", os.path.join(self.dir, "tiendas.json")),
                        mock.patch.object(se.salud_fuentes, "save", lambda state: None)):
            patcher.start()
            self.addCleanup(patcher.stop)

    def write_db(self, db):
        with open(self.db_file, "w", encoding="utf-8") as f:
            json.dump(db, f)

    def run_main(self, items, ai, keys=("GEMINI",), env=None):
        """ai: función(título, proveedor) -> dict (respuesta), str (texto crudo) o excepción."""
        self.asked = []

        class Resp(io.BytesIO):
            def __enter__(self):
                return self

        def fake_urlopen(req, *a, **k):
            body = json.loads(req.data.decode())
            provider = next(p for p in ("generativelanguage", "groq", "deepseek") if p in req.full_url)
            gemini = provider == "generativelanguage"
            text = body["contents"][0]["parts"][0]["text"] if gemini else body["messages"][1]["content"]
            title = re.search(r'Title: "(.*)"', text).group(1)
            if gemini and "score" in body["generationConfig"]["responseSchema"]["properties"]:
                out = {**answer(), "score": 6}
            else:
                self.asked.append((title, provider))
                self.last_request = body
                out = ai(title, provider)
            if isinstance(out, Exception):
                raise out
            out = out if isinstance(out, str) else json.dumps(out)
            return Resp(json.dumps({"candidates": [{"content": {"parts": [{"text": out}]}}]} if gemini else
                                   {"choices": [{"message": {"content": out}}]}).encode())

        environ = {f"{p}_API_KEY": KEY if p in keys else "" for p in ("GEMINI", "GROQ", "DEEPSEEK")}
        environ.update({"CANDIDATAS_FILE": self.cands, "VISTAS_FILE": self.vistas} if env is None else env)
        buf = io.StringIO()
        with mock.patch.dict(os.environ, environ), mock.patch.object(se, "DB_FILE", self.db_file), \
                mock.patch.object(cu, "DECISIONES_FILE", self.decisions), \
                mock.patch.object(se, "SOURCES", [{"name": "x", "url": "u", "is_youtube": False}]), \
                mock.patch.object(se, "fetch_feed_items", lambda s: copy.deepcopy(items)), \
                mock.patch.object(se, "GITHUB_REPOS", []), mock.patch.object(se, "GITLAB_REPOS", []), \
                mock.patch.object(se, "regenerate_markdown_catalog"), mock.patch("time.sleep"), \
                mock.patch.object(se.urllib.request, "urlopen", fake_urlopen), contextlib.redirect_stdout(buf):
            se.main()
        self.log = buf.getvalue()
        self.assertNotIn(KEY, self.log)              # los registros de Actions son públicos
        with open(self.db_file, encoding="utf-8") as f:
            return [e["url"] for e in json.load(f)]

    def candidates(self):
        return {c["title"]: c for c in cu.load_candidatas(self.cands)["candidates"]}

    def remembered(self):
        return {e["url"]: e["reason"] for e in cu.load_json(self.vistas, {"seen": []})["seen"]}

    def assertPublished(self, it, db):
        self.assertIn(it["url"], db)
        self.assertNotIn(it["title"], self.candidates())

    def assertCandidateOnly(self, it, db):
        self.assertNotIn(it["url"], db)
        self.assertIn(it["title"], self.candidates())


class ModelTests(unittest.TestCase):
    def test_etiquetas_inventadas_no_son_modelos(self):
        for tag in ("Dr. Sasse", "astrobackyard", "CMOS", "The Space Koala", "Gaia DR4", "2026", "IOAA-jr 2026", "f/3",
                    "Bortle 8", "102mm telescope", "12 inch", "Versión 1.4.5", "ASIAIR V3.0", "NGC 7000", "M42", "Sh2-155",
                    "4K camera", "PHD2 Guiding", "IMX571", "telescopio inteligente", "The origin of the Moon", "Draco constellation"):
            self.assertEqual(fe.extract_models(tag), set(), tag)

    def test_reconoce_modelos_y_sus_variantes(self):
        for text, want in {"SVBONY SV580: New 80mm f/4.5": {"sv580"}, "Askar SQA70 Pro": {"sqa70pro"}, "SQA70pro": {"sqa70pro"},
                           "Seestar S30 Plus vs S30 Pro": {"s30plus", "s30pro"}, "ToupTek ATLAS SH20": {"sh20"},
                           "ZWO ASI 2600MM": {"asi2600mm"}, "Celestron Origin": {"origin"}, "Vaonis Vespera 3": {"vespera3"},
                           "Vaonis Vespera Pro 2 review": {"vesperapro2"}, "Inspire 100AZ": {"inspire100az"},
                           "Cat A-51 WIFD": {"a51"}, "SkyPilot 127": {"skypilot127"}, "Dwarf Mini": {"dwarfmini"}}.items():
            self.assertEqual(fe.extract_models(text), want, text)
        self.assertEqual(fe.extract_models("Draco review", "Dwarflab (YouTube)"), {"draco"})

    def test_newton_de_askar_y_enfocador_waf(self):
        """N160 y N210 también son nebulosas de la Nube Grande de Magallanes; WAF, un cortafuegos web."""
        yt = "Askar / Sharpstar (YouTube)"
        for text, ctx, want in (
                ("Askar N160: Almost TOO FAST!", "", {"n160"}), ("Askar N160 & N210 Demonstration Video", "", {"n160", "n210"}),
                ("Sharpstar's new N210", "", {"n210"}), ("Astro News: Seestar S50 Pro, Askar N210", "", {"s50pro", "n210"}),
                ("N160 In-Depth Review", yt, {"n160"}), ("N210", "Askar N210 Telescopio", {"n210"}),
                ("The Orion Nebula with the Askar N160", "", {"n160"}),                  # marca delante: es el telescopio
                ("Askar WAF vs ZWO EAF vs Sesto Senso 3", "", {"waf", "sestosenso3"}), ("WAF Demonstration", yt, {"waf"}),
                # nada de esto es un producto
                ("N160 en la Nube de Magallanes", "", set()), ("N160 review", "", set()), ("N44 with ZWO ASI2600", "", {"asi2600"}),
                ("Cloudflare WAF bypass", "", set()), ("N44 and N159", "Askar", set()), ("Askar N159", "", set()),
                # la nebulosa, fotografiada con un Askar: la marca está en el titular o en las etiquetas
                ("N160 nebula in the LMC", "Askar 130PHQ", set()), ("N160 with my Askar 130PHQ", "", set()),
                ("N160 con el FRA400", "Askar", {"fra400"}),
                ("Tarantula and N160, Askar FRA600", "", {"fra600"}),
                # revisión del 23-12: la marca detrás, u otras cosas en el titular, no quitan que sea el telescopio...
                ("Probando el N160 de Askar con mi ZWO ASI2600", "", {"n160", "asi2600"}),
                ("El nuevo N160 de Askar: Nebulosa de Orión", "", {"n160"}), ("Askar nuevos N160 y N210", "", {"n160", "n210"}),
                ("Askar N160 - N210: Orion Nebula", "", {"n160", "n210"}), ("Askar N160 vs Askar 103APO", "", {"n160"}),
                ("N160 First Light with ZWO ASI2600", yt, {"n160", "asi2600"}), ("N160 First Light: Orion Nebula", yt, {"n160"}),
                ("El N160 de Askar en la Nube de Magallanes", "", {"n160"}),
                ("N160 First Light — Askar's Fastest Scope Yet", "Nebula Photos", {"n160"}),         # el canal, no el objeto
                ("N160 First Light with ZWO ASI2600", "Askar", {"n160", "asi2600"}),
                ("N160 Review with Askar WAF", "", {"n160", "waf"}), ("N210 with the Askar 0.8x Reducer", "", {"n210"}),
                ("Askar Newtoniano N160: Nube de Magallanes", "", {"n160"}), ("Askar 103APO vs N160", "", {"n160"}),
                ("Testing the N160, a 160mm Newtonian", "Askar 160mm", {"n160"}),
                # ... y otro telescopio de Askar en el titular dice que N160 es lo fotografiado
                ("Askar 130PHQ: N160 in 12 hours", "", set()), ("Con mi Askar FRA400: N160", "", {"fra400"}),
                ("N160 with my Askar", "Astrobackyard", set()), ("Nebulosa N160 en 12 horas", "Askar", set()),
                ("N160 in 12 hours", "Askar 71F", set())):
            self.assertEqual(fe.extract_models(text, ctx), want, text)

    def test_modelos_askar_en_una_entrada(self):
        self.assertEqual(fe.entry_models(entry("In-Depth Review: a fast Newtonian", ["Askar", "N160"])), {"n160"})
        self.assertEqual(fe.entry_models(entry("Deep into the Tarantula region", ["Askar", "N160"])), set())
        self.assertEqual(fe.entry_models(entry("N160 with my Askar 130PHQ", ["Askar", "N160"])), set())
        self.assertEqual(fe.entry_models(entry("N160 in 12 hours", ["Askar"], title_es="Nebulosa N160 en 12 horas")), set())
        self.assertEqual(fe.entry_models(entry("The Askar N160 on the Tarantula Nebula", ["Askar", "N160"])), {"n160"})
        known = fe.extract_known_models([entry("Askar N160 & N210: which one?", ["Askar"])])
        self.assertEqual(known, {"n160", "n210"})
        self.assertTrue(fe.is_duplicate_product_introduction("Introducing the Askar N160", known)[0])
        self.assertFalse(fe.is_duplicate_product_introduction("First look at N160 in the Large Magellanic Cloud", known)[0])

    def test_modelos_como_los_escribe_el_titular(self):
        self.assertEqual(fe.readable_models("dwarfmini, s30pro", "Seestar S30 Pro vs DWARF Mini"), "DWARF Mini, S30 Pro")
        self.assertEqual(fe.readable_models("s30pro", "Seestar S30 Profile"), "S30PRO")       # no a media palabra

    def test_origin_web_app_pasa_la_dedup(self):
        known = fe.extract_known_models([entry("Celestron unveils Origin", ["Celestron Origin", "Dr. Sasse"])], "official")
        self.assertIn("origin", known)
        self.assertFalse(fe.is_duplicate_product_introduction(ORIGIN, known, is_official=True)[0])
        # sin la palabra «Tutorial» pasa igual: lo que la salva es ser una app, no un relanzamiento
        self.assertFalse(fe.is_duplicate_product_introduction("Introducing the Celestron Origin Web App", known)[0])
        self.assertTrue(fe.is_duplicate_product_introduction("Introducing the Celestron Origin", known)[0])

    def test_segundo_anuncio_del_mismo_modelo(self):
        known = {"sv580", "s30pro"}
        dup = lambda t, **k: fe.is_duplicate_product_introduction(t, known, **k)[0]
        self.assertTrue(dup("Introducing the SVBONY SV580"))
        self.assertTrue(dup("ZWO Seestar S30 Pro: telescopio inteligente por debajo de 700 dólares", require_intro=False))
        self.assertFalse(dup("Introducing the Seestar S30 Plus"))                             # otra variante
        self.assertFalse(dup("Introducing Seestar S80, bigger than the S30 Pro"))             # uno nuevo entre conocidos
        self.assertFalse(dup("New firmware for the Seestar S30 Pro", require_intro=False))

    def test_una_mencion_oficial_no_veta_el_anuncio_posterior(self):
        first_light = entry("First Light with Svbony SV580 Telescope and SC591CC Camera")
        self.assertEqual(fe.extract_known_models([first_light], "official"), set())
        self.assertEqual(fe.extract_known_models([first_light]), {"sv580", "sc591cc"})        # para terceros sí cuenta
        self.assertEqual(fe.extract_known_models([entry("SV999", content_type="tutorial")], "official"), set())
        self.assertEqual(fe.extract_known_models([entry("SV999", content_type="new_product")], "official"), {"sv999"})


class PublishTests(Pipeline):
    def test_producto_nuevo_oficial_se_publica_en_los_tres_proveedores(self):
        for p in ("GEMINI", "GROQ", "DEEPSEEK"):
            with self.subTest(p):
                self.write_db([])
                it = item("Introducing the SVBONY SV999")
                self.assertPublished(it, self.run_main([it], lambda t, _: answer("new_product"), keys=(p,)))
                self.assertIn("- new_product: the announcement", json.dumps(self.last_request))    # se le pide el tipo
                if p == "GEMINI":
                    schema = self.last_request["generationConfig"]["responseSchema"]
                    self.assertIn("content_type", schema["required"])
                    self.assertEqual(schema["properties"]["content_type"]["enum"], list(fe.CONTENT_TYPES))

    def test_oficial_que_no_es_novedad_va_a_candidatas(self):
        for p in ("GEMINI", "GROQ", "DEEPSEEK"):
            for kind in ("tutorial", "sale", "review", "event", "other"):
                with self.subTest(provider=p, kind=kind):
                    self.setUp()
                    it = item(f"Celestron {kind} video")
                    db = self.run_main([it], lambda t, _: answer(kind), keys=(p,))
                    self.assertCandidateOnly(it, db)
                    self.assertEqual(self.remembered(), {it["url"]: "candidata_" + kind})
                    self.assertEqual(self.candidates()[it["title"]]["publish"]["title_es"], "T-ES")   # texto de la IA

    def test_sin_tipo_o_tipo_desconocido(self):
        for kind in (None, "noticia", 7):
            with self.subTest(kind):
                self.setUp()
                it, ytb = item("Celestron thing"), item("Celestron NexStar thoughts", "Un youtuber", "reviewer")
                db = self.run_main([it, ytb], lambda t, _: answer(kind))
                self.assertCandidateOnly(it, db)
                self.assertPublished(ytb, db)                                     # terceros: como siempre
        self.assertEqual(fe.normalize_content_type(" New Product "), "new_product")

    def test_terceros_y_releases_de_software_como_hoy(self):
        ytb = item("Celestron NexStar review", "Un youtuber", "reviewer")
        press = item("Vaonis telescope tested", "Space", "press")
        rel = item("INDI Library Release v9", "GitHub Releases (INDI Library)")
        db = self.run_main([ytb, press, rel], lambda t, _: answer("other" if "INDI" in t else "review"))
        for it in (ytb, press, rel):
            self.assertPublished(it, db)

    def test_sin_ia_lo_oficial_no_se_publica(self):
        it, rel = item("Celestron mount video"), item("INDI Library Release v9", "GitHub Releases (INDI Library)")
        db = self.run_main([it, rel], lambda t, _: http_error(500))
        self.assertCandidateOnly(it, db)
        self.assertPublished(rel, db)

    def test_repeticion_descartada_dentro_de_la_misma_pasada(self):
        a, b = item("Introducing the SVBONY SV999"), item("SVBONY launches SV999 worldwide", "Svbony (YouTube)", is_youtube=True)
        db = self.run_main([a, b], lambda t, _: answer("new_product"))
        self.assertEqual(db, [a["url"]])
        self.assertEqual(self.remembered(), {b["url"]: "duplicado"})

    def test_comparativa_de_youtuber_con_modelos_conocidos_se_publica(self):
        self.write_db([entry("ZWO launches Seestar S30 Plus"), entry("Introducing Dwarf Mini")])
        it = item("Seestar S30 Plus vs Dwarf Mini", "Un youtuber", "reviewer")
        self.assertIn(it["url"], self.run_main([it], lambda t, _: answer("review")))


class MemoryTests(Pipeline):
    def test_draco_rechazado_no_se_vuelve_a_preguntar(self):
        self.write_db([entry("Dwarflab unveils Draco", ["Draco"])])
        before = self.run_main([], None)
        it = item(DRACO, "The Space Koala", "reviewer", is_youtube=True)
        self.assertEqual(self.run_main([it], lambda t, _: answer("review", tags=["Dwarflab", "Draco", "CMOS"])), before)
        self.assertEqual(len(self.asked), 1)
        self.assertEqual(self.remembered(), {it["url"]: "duplicado"})
        # otra pasada: la IA contestaría otras etiquetas y otro tipo, y el vídeo ha cambiado de título
        it["title"] = "Something else entirely about telescopes"
        self.assertEqual(self.run_main([it], lambda t, _: answer("update", tags=["the space koala", "novedad"])), before)
        self.assertEqual(self.asked, [])

    def test_etiquetas_raras_no_cuelan_un_duplicado(self):
        self.write_db([entry("Dwarflab unveils Draco", ["Draco"])])
        it = item(DRACO, "The Space Koala", "reviewer", is_youtube=True)
        self.assertNotIn(it["url"], self.run_main([it], lambda t, _: answer("review", tags=["the space koala", "deep-sky imaging"])))

    def test_no_relevante_se_recuerda_y_sigue_de_candidata(self):
        it = item("Nine SPIDER 5-meter radio telescopes installed", "PrimaLuceLab")
        no = lambda t, _: answer("event", relevant=False)
        self.run_main([it], no)
        self.run_main([it], no)
        self.assertEqual(self.asked, [])
        self.assertIn(it["title"], self.candidates())
        self.assertEqual(self.remembered(), {it["url"]: "ia_no_relevante"})

    def test_fallo_transitorio_se_reintenta(self):
        it = item("Introducing the SVBONY SV999")
        for bad in (http_error(429), http_error(500), http_error(403), TimeoutError(KEY), "{no es json", "{}", '{"relevant": null}'):
            with self.subTest(repr(bad)[:40]):
                self.setUp()
                self.assertEqual(self.run_main([it], lambda t, _: bad, keys=("GEMINI", "GROQ", "DEEPSEEK")), [])
                self.assertEqual({p for _, p in self.asked}, {"generativelanguage", "groq", "deepseek"})
                self.assertEqual(self.remembered(), {})
                self.assertEqual(self.run_main([it], lambda t, _: answer("new_product")), [it["url"]])

    def test_descarte_por_cupo_no_se_recuerda(self):
        items = [item(f"Celestron NexStar thoughts {i}", "Un youtuber", "reviewer") for i in "abc"]
        with mock.patch.object(se, "MAX_OTHER_ITEMS", 1):
            self.run_main(items, lambda t, _: answer("review"))
        self.assertEqual(self.remembered(), {})
        with mock.patch.object(se, "MAX_ITEMS_TO_PROCESS", 0):
            self.run_main(items, lambda t, _: answer("review"))
        self.assertEqual(self.remembered(), {})

    def test_memoria_corrupta_ni_se_pisa_ni_para_el_run(self):
        for bad in ("{roto", "[]", '{"seen": [{"url": "u"}]}', '{"seen": 3}'):
            with self.subTest(bad):
                self.write_db([])
                with open(self.vistas, "w", encoding="utf-8") as f:
                    f.write(bad)
                a, b = item("Introducing the SVBONY SV999"), item("Celestron tutorial video")
                db = self.run_main([a, b], lambda t, _: answer("tutorial" if "tutorial" in t else "new_product"))
                self.assertEqual(db, [a["url"]])
                self.assertIn("AVISO: vistas.json ilegible", self.log)
                with open(self.vistas, encoding="utf-8") as f:
                    self.assertEqual(f.read(), bad)

    def test_modo_seco_no_escribe(self):
        self.write_db([entry("Introducing the SVBONY SV999")])
        dup = item("SVBONY launches SV999")
        default = os.path.join(self.dir, "por_defecto.json")
        with mock.patch.object(fe, "SEEN_FILE", default), mock.patch.object(cu, "CANDIDATAS_FILE", self.cands):
            self.run_main([dup], None, keys=(), env={"VISTAS_FILE": "", "CANDIDATAS_FILE": ""})
            self.assertEqual(sorted(os.listdir(self.dir)), ["eq.json"])
            self.run_main([dup], None, keys=(), env={"VISTAS_FILE": self.vistas, "CANDIDATAS_FILE": ""})
        self.assertEqual(self.remembered(), {dup["url"]: "duplicado"})            # redirigida: sí
        self.assertFalse(os.path.exists(default))

    def test_sin_candidatas_no_se_recuerda_lo_que_se_perderia(self):
        with open(self.cands, "w", encoding="utf-8") as f:
            f.write("{roto")
        self.run_main([item("Celestron tutorial video")], lambda t, _: answer("tutorial"))
        self.assertEqual(self.remembered(), {})

    def test_caducidad_tope_y_escritura(self):
        self.assertGreater(fe.SEEN_EXPIRY_DAYS, max(se.MFG_BLOG_MAX_AGE_DAYS, se.PRESS_MAX_AGE_DAYS, se.OTHER_MAX_AGE_DAYS))
        mem = fe.SeenMemory(self.vistas, now=cu.utcnow() - timedelta(days=fe.SEEN_EXPIRY_DAYS + 1))
        mem.remember(item("vieja"), "duplicado")
        self.assertTrue(mem.save())
        mem = fe.SeenMemory(self.vistas, now=cu.utcnow() - timedelta(days=46))
        self.assertIn(item("vieja")["url"], mem)
        mem.remember(item("reciente"), "duplicado")
        mem.save()
        mem = fe.SeenMemory(self.vistas)
        self.assertEqual(list(mem.entries), [item("reciente")["url"]])
        for i in range(5):
            mem.remember(item(f"n{i}"), "duplicado")
        with mock.patch.object(fe, "MAX_SEEN", 5):
            mem.save()
        self.assertEqual(set(self.remembered()), {item(f"n{i}")["url"] for i in range(5)})    # cae la más antigua
        self.assertFalse(fe.SeenMemory(self.vistas).save())                       # sin cambios no reescribe: ni commit
        with mock.patch("os.replace", side_effect=OSError):                       # atómica: un corte no deja el fichero a medias
            mem.remember(item("otra"), "duplicado")
            self.assertRaises(OSError, mem.save)
        self.assertEqual(len(self.remembered()), 5)


class RepeatedVideoTests(Pipeline):
    """Vídeos de youtubers sobre un modelo ya cubierto: candidatas, nunca publicados solos (Nino, 23-12-2026)."""
    REASON = "Vídeo de youtuber sobre un modelo que la Bitácora ya cubre: "
    BEFORE = "Unboxing the ZWO Seestar S30 Pro"          # lo caza la dedup previa a la IA
    AFTER = "ZWO Seestar S30 Pro after six months"       # sin verbo de anuncio: lo caza la posterior

    def setUp(self):
        super().setUp()
        self.write_db([entry("ZWO launches Seestar S30 Pro", ["S30 Pro"])])
        self.before = self.run_main([], None)

    def video(self, title, source="Un youtuber", **kw):
        return item(title, source, "reviewer", is_youtube=True, **kw)

    def assertOffered(self, it, db, models="S30 Pro"):
        self.assertEqual(db, self.before)
        self.assertEqual(self.candidates()[it["title"]]["reason"], self.REASON + models)
        self.assertEqual(self.candidates()[it["title"]]["publish"]["source_type"], "reviewer")

    def test_antes_de_la_ia_y_segunda_pasada(self):
        it = self.video(self.BEFORE)
        for _ in range(2):
            self.assertOffered(it, self.run_main([it], None))
            self.assertEqual(self.asked, [])
            self.assertEqual(self.remembered(), {it["url"]: "duplicado"})
        self.assertEqual(len(self.candidates()), 1)

    def test_despues_de_la_ia_y_segunda_pasada(self):
        it = self.video(self.AFTER)
        finish = se.finish_curation
        with mock.patch.object(se, "finish_curation", side_effect=finish) as closing:
            self.assertOffered(it, self.run_main([it], lambda t, _: answer("review", summary_es="redactado por la IA")))
            self.assertEqual(len(self.asked), 1)
        self.assertEqual(len(closing.call_args[0][1]), 1)
        self.run_main([it], None)
        self.assertEqual(self.asked, [])
        self.assertEqual(len(self.candidates()), 1)

    def test_aprovecha_el_registro_redactado(self):
        """Sin la clave de Gemini nadie vuelve a redactar la candidata: lo que queda es lo que escribió Groq."""
        it = self.video(self.AFTER)
        self.assertOffered(it, self.run_main([it], lambda t, _: answer("review", summary_es="redactado"), keys=("GROQ",)))
        self.assertEqual(self.candidates()[it["title"]]["publish"]["summary_es"], "redactado")

    def test_modelo_que_solo_nombra_la_ia(self):
        it = self.video("Is this smart telescope worth it?")
        self.assertOffered(it, self.run_main([it], lambda t, _: answer("review", title_en="The S30 Pro, reviewed")))
        self.setUp()
        self.assertOffered(it, self.run_main([it], lambda t, _: answer("review", title_en="Worth it?", title_es="El S30 Pro, a fondo")))

    def test_sin_ia_se_ofrece_y_se_reintenta(self):
        it = self.video(self.AFTER)
        self.assertOffered(it, self.run_main([it], lambda t, _: http_error(500)))
        self.assertEqual(self.remembered(), {})

    def test_por_cupo(self):
        it, other = self.video(self.BEFORE), self.video("Celestron NexStar thoughts")
        for limit in ("MAX_OTHER_ITEMS", "MAX_ITEMS_TO_PROCESS"):
            with self.subTest(limit), mock.patch.object(se, limit, 0):
                self.setUp()
                for _ in range(2):
                    self.assertOffered(it, self.run_main([it, other], None))
                    self.assertEqual(self.remembered(), {it["url"]: "duplicado"})
                self.assertIn("límite", self.candidates()[other["title"]]["reason"])
                self.assertEqual(len(self.candidates()), 2)
        with mock.patch.object(se, "MAX_OTHER_ITEMS", 0):       # sin verbo de anuncio: mismo motivo, pero sin darlo por decidido
            self.setUp()
            it = self.video(self.AFTER)
            self.assertOffered(it, self.run_main([it], None))
            self.assertEqual(self.remembered(), {})
        self.assertIn(it["url"], self.run_main([it], lambda t, _: answer("update")))        # era una actualización (la candidata la quita el resumen)

    def test_titular_sin_palabras_clave(self):
        """El pre-filtro no conoce Seestar ni Askar: «Seestar S30 Pro vs S50 Pro» se perdía sin llegar a la dedup."""
        it = self.video("Seestar S30 Pro: six months later")
        lost = [self.video("Seestar S30 Pro next to my Bambu P2S"),
                self.video("Six months later"), item("Seestar S30 Pro: a year on", "Un foro", "reviewer")]
        for i in [it, *lost]:
            self.assertFalse(se.strict_prefilter_ok(i), i["title"])
        for limit in (0, 5):
            with self.subTest(limit), mock.patch.object(se, "MAX_ITEMS_TO_PROCESS", limit):
                self.setUp()
                for _ in range(2):
                    self.assertOffered(it, self.run_main([it, *lost], None))
                    self.assertEqual(self.asked, [])
                    self.assertEqual(self.remembered(), {it["url"]: "duplicado"})
                self.assertEqual(list(self.candidates()), [it["title"]])

    def test_modelo_que_la_bitacora_no_tiene(self):
        """El pre-filtro no conoce ArcBlue, WarpAstron ni Askar: sus vídeos se perdían en silencio (medido el 23-12-2026)."""
        offered = {"ArcBlue C42 First Look": "C42", "WarpAstron WD-20E: Absolute Encoder. Absolute Precision?": "WD-20E",
                   "5 Months With the Askar 131F: Why It Became My Favorite Scope": "Askar 131F",
                   "Askar FRA 300 in the field": "Askar FRA 300", "Seestar S99 Pro next to the S30 Pro": "S99 Pro",
                   "Askar 131F vs Seestar S30 Pro": "Askar 131F", "A month with Askar's 131F": "Askar 131F",
                   "Askar 131F: First Light on HH1": "Askar 131F", "Askar 120 has landed": "Askar 120"}
        lost = [self.video(t) for t in (
            "Bambu Lab P2S 3D Printer with AMS2 Pro Unboxing", "6 Easy 3D Printed Parts for the P2S",
            "Estuve a punto de PERDERLO TODO | UGREEN NAS DXP4800 GT", "Motion of HH1 and HH2 in NGC 1999 (2011-2026)",
            "The Bow Shock of Pulsar J0437-4715", "ASTROMAX QUANTUM: THE MIDDLE FEELS BEST!! #zwo #seestars50",
            "First Prints with the P2S #3dprinting #bambulabp2s #p2s", "Askar 2026 lineup", "Seestar 100 hours on M31",
            "RTX5090 vs M4 for BlurX", "DSO Hunt: PK164", "SN2026abc in M101", "AR4299 crosses the disk",
            "Seestar 12 months later", "Seestar did 12 galaxies", "Seestar 60 seconds vs 10 seconds", "Askar 10 tips for beginners", "Imaging RCW86",
            "Massive X10 Solar Flare Hits Earth!", "Capturing Comet C2025 A6", "Astrophotography on the S25 Ultra!",
            "Creality K1C for Astro Parts", "SEESTAR AND 40 GALAXIES",
            "Milky Way Shootout - Seestar vs. Full Rig", "YOUR SEESTAR COLORS ARE WRONG!! EASY FIX", "Six months later",
            "ArcBlue C42 giveaway")] + [item("ArcBlue C42: a year on", "Un foro", "reviewer")]
        videos = [self.video(t) for t in offered]
        for i in videos + lost:
            self.assertFalse(se.strict_prefilter_ok(i), i["title"])
        for limit in ("MAX_ITEMS_TO_PROCESS", "MAX_OTHER_ITEMS", None):
            with self.subTest(limit), mock.patch.multiple(se, **{limit or "MAX_DB_SIZE": 0 if limit else 250}):
                self.setUp()
                for _ in range(2):
                    self.assertEqual(self.run_main(videos + lost, None), self.before)
                    self.assertEqual((self.asked, self.remembered()), ([], {v["url"]: "modelo_nuevo" for v in videos}))
                    self.assertEqual(len(cu.load_candidatas(self.cands)["candidates"]), len(offered))
                self.assertEqual({t: c["reason"] for t, c in self.candidates().items()},
                                 {t: "Vídeo de youtuber sobre un modelo que la Bitácora no tiene: " + m for t, m in offered.items()})

    def test_modelo_rechazado_no_se_publica_si_cambia_el_titular(self):
        it = self.video("ArcBlue C42 First Look", url="https://yt.test/v1")
        self.run_main([it], None)
        os.remove(self.cands)                                   # el dueño ya contestó que no
        renamed = self.video("ArcBlue C42 Smart Telescope First Look", url=it["url"])
        self.assertTrue(se.strict_prefilter_ok(renamed))
        self.assertEqual(self.run_main([renamed], lambda t, _: answer("review")), self.before)
        self.assertEqual((self.asked, self.candidates()), ([], {}))

    def test_modelo_sin_codigo_que_ya_se_conoce(self):
        self.assertEqual(se.unknown_models("Askar FRA 300 in the field", "Un youtuber", {"fra300"}), "")
        self.assertEqual(se.unknown_models("Askar 131F and Askar 71F", "Un youtuber", {"71f"}), "Askar 131F")

    def test_motivo_de_una_entrada_de_blog(self):
        for url, reason in (("https://x.test/en/blog/news-1/", "Entrada nueva en el blog de Baader"),
                            ("https://x.test/en/part-1.html", "Producto nuevo en la web oficial de Baader")):
            self.assertEqual(se.relaxed_reason({"title": "x", "url": url, "brand": "Baader"}, "tienda"), reason)

    def test_prensa_oficiales_y_foros_repetidos_siguen_sin_ofrecerse(self):
        db = [entry("ZWO launches Seestar S30 Pro", ["S30 Pro"], content_type="new_product")]
        others = [item("ZWO Seestar S30 Pro smart telescope tested", "Space", "press"),
                  item("Introducing the Seestar S30 Pro", "ZWO (YouTube)", is_youtube=True), item("ZWO launches the S30 Pro", "ZWO"),
                  item("Unboxing my ZWO Seestar S30 Pro", "Un foro", "reviewer")]
        for limits in ({}, {"MAX_ITEMS_TO_PROCESS": 0}, {"MAX_PRESS_ITEMS": 0, "MAX_OTHER_ITEMS": 0}):
            with self.subTest(limits), mock.patch.multiple(se, **limits or {"MAX_OTHER_ITEMS": 5}):
                self.setUp()
                self.write_db(db)
                self.assertEqual(self.run_main(others, lambda t, _: answer("new_product")), self.before)
                self.assertEqual(self.candidates(), {})
                if "MAX_ITEMS_TO_PROCESS" in limits:                              # lo que no cupo no se da por decidido
                    self.assertEqual(self.remembered(), {})
        after = [item("ZWO telescope tested", "Space", "press"), item("ZWO telescope", "ZWO (YouTube)", is_youtube=True)]
        self.assertEqual(self.run_main(after, lambda t, _: answer("new_product", title_en="Seestar S30 Pro")), self.before)
        self.assertEqual(len(self.asked), 2)
        self.assertEqual(self.candidates(), {})

    def test_relleno_no_se_ofrece(self):
        it = self.video(self.BEFORE + " #shorts")
        for limit in (0, 5):
            with self.subTest(limit), mock.patch.object(se, "MAX_ITEMS_TO_PROCESS", limit):
                self.setUp()                                       # sin esto la segunda vuelta lo salta por recordado
                self.run_main([it], None)
                self.assertEqual((self.candidates(), self.remembered()), ({}, {}))
                self.assertEqual("Skipping engagement" in self.log, limit == 5)

    def test_fuente_silenciada(self):
        cu.save_json(self.decisions, {"decisions": [
            {"date": day(1), "title": "t", "url": f"https://ex.com/{i}", "source": "Un youtuber", "decision": "rechazada"}
            for i in range(cu.SRC_MIN_DECISIONS)]})
        muted, heard = self.video(self.BEFORE), self.video("First look: ZWO Seestar S30 Pro", "Otro youtuber")
        self.assertOffered(heard, self.run_main([muted, heard], None))
        self.assertNotIn(muted["title"], self.candidates())
        self.assertIn(muted["url"], self.remembered())

    def test_lo_ya_decidido_por_correo_no_vuelve(self):
        it = self.video(self.BEFORE)
        cu.save_json(self.decisions, {"decisions": [
            {"date": day(1), "title": "t", "url": it["url"], "source": "Un youtuber", "decision": "rechazada"}]})
        self.run_main([it], None)
        self.assertEqual(self.candidates(), {})

    def test_sin_candidatas_disponibles_no_se_pierde(self):
        a, b = self.video(self.BEFORE), self.video(self.AFTER)
        with open(self.cands, "w", encoding="utf-8") as f:
            f.write("{roto")
        self.assertEqual(self.run_main([a, b], lambda t, _: answer("review")), self.before)
        self.assertEqual(self.remembered(), {})
        os.remove(self.cands)                                                     # arreglado: la siguiente pasada los ofrece
        db = self.run_main([a, b], lambda t, _: answer("review"))
        for it in (a, b):
            self.assertOffered(it, db)

    def test_una_actualizacion_de_un_modelo_cubierto_se_sigue_publicando(self):
        it = self.video("New firmware for the ZWO Seestar S30 Pro")
        self.assertIn(it["url"], self.run_main([it], lambda t, _: answer("update")))


class CatalogTests(unittest.TestCase):
    def test_el_catalogo_agrupa_por_modelo_aunque_la_etiqueta_lleve_espacios(self):
        import scraper_equipment as sc
        db = [entry("ZWO Seestar S30 Pro", tags=("ZWO", "Autofocus", "S30 Pro"), category_en="TELESCOPES")]
        with tempfile.TemporaryDirectory() as tmp:
            os.mkdir(os.path.join(tmp, "tools"))
            with mock.patch.object(sc, "__file__", os.path.join(tmp, "tools", "scraper_equipment.py")), \
                    contextlib.redirect_stdout(io.StringIO()):
                sc.regenerate_markdown_catalog(db)
            with open(os.path.join(tmp, "catalogo_productos.md"), encoding="utf-8") as f:
                text = f.read()
        self.assertIn("**Modelo: S30 Pro**", text)
        self.assertNotIn("Modelo: Autofocus", text)


class DigestTests(unittest.TestCase):
    def test_una_fuente_no_copa_los_huecos(self):
        def cand(src, i, score):
            return {"id": f"{src}{i}", "status": "pending", "score": score, "digest": None, "source": src, "date": day()}
        filler = [cand("Svbony (YouTube)", i, 9) for i in range(20)]
        others = [cand(f"F{i}", i, 4) for i in range(5)]
        sel = cu.select_for_digest({"candidates": filler + others}, set(), {})
        self.assertEqual(len(sel), cu.MAX_DIGEST_ITEMS)
        self.assertEqual(sum(c["source"].startswith("F") for c in sel), 5)        # las demás caben todas
        sel = cu.select_for_digest({"candidates": filler + others}, set(), {}, limit=8)
        self.assertEqual(sum(c["source"].startswith("Sv") for c in sel), cu.MAX_PER_SOURCE)
        self.assertEqual([c["score"] for c in sel], sorted((c["score"] for c in sel), reverse=True))
        self.assertEqual(cu.select_for_digest({"candidates": filler}, set(), {"Svbony (YouTube)": {"action": "mute"}}), [])


if __name__ == "__main__":
    unittest.main()
