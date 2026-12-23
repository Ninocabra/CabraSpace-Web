"""
Pruebas de los datos de cielo profundo y del publicador. Sin red: el catálogo de Gaia se sustituye por uno inventado.

    python tools/atlas3/test_dso.py            las pruebas
    python tools/atlas3/test_dso.py --mutar    control en rojo: rompe el código de una en una (en una copia) y exige que fallen
"""
import contextlib
import copy
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
ROOT = os.path.dirname(TOOLS)
sys.path[:0] = [HERE, TOOLS]

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import check_relatos  # noqa: E402
import dso_cielo as C  # noqa: E402
import dso_fotos as F  # noqa: E402
import dso_modos as M  # noqa: E402
import preparar_dso  # noqa: E402
from atlas3 import cielo_pagina  # noqa: E402
import publish_from_inbox as P  # noqa: E402

OBS = json.load(open(os.path.join(ROOT, "obs", "observaciones.json"), encoding="utf-8"))
M82 = next(o for o in OBS if o["slug"] == "m82")


class Pasos(unittest.TestCase):
    def test_los_publicados_son_el_relato(self):
        fails, n = check_relatos.check_pasos(OBS)
        self.assertEqual(fails, [])
        self.assertGreaterEqual(n, 2)

    def test_detecta_una_palabra_perdida_o_repetida(self):
        for cambio in (lambda t: t.replace("galaxia ", "", 1), lambda t: t + " " + t.split()[-1], lambda t: t.replace(" [1]", "", 1)):
            o = copy.deepcopy(M82)
            o["pasos"][0]["es"]["p"] = cambio(o["pasos"][0]["es"]["p"])
            self.assertTrue(check_relatos.check_pasos([o])[0])

    def test_marca_y_foco_fuera_de_la_foto(self):
        for i, k, v in ((1, "marca", {"tipo": "circulo", "cx": 1.4, "cy": .5, "r": .1}), (1, "marca", {"tipo": "cuadro"}), (0, "foco", [.5, .5, 0]),
                        (1, "marca", {"tipo": "circulo", "cx": .4, "cy": .5, "r": .1, "flechas": True}),
                        (1, "marca", {"tipo": "linea", "puntos": [[.1, .1], [.2, .2]], "flechas": "no"})):
            o = copy.deepcopy(M82)
            o["pasos"][i][k] = v
            self.assertTrue(M.errores_pasos(o), (k, v))
        for flechas in ({}, {"flechas": True}):
            o = copy.deepcopy(M82)
            o["pasos"][1]["marca"] = {"tipo": "linea", "puntos": [[.1, .1], [.2, .2]], **flechas}
            self.assertEqual(M.errores_pasos(o), [])

    def test_frases(self):
        self.assertEqual(M.frases("Según J. P. Phillips et al. Es raro [1]. Está a 3,5 Mpc [2, inf.]. ¿Y luego? Nada."),
                         ["Según J. P. Phillips et al. Es raro [1].", "Está a 3,5 Mpc [2, inf.].", "¿Y luego?", "Nada."])

    def test_la_propuesta_es_el_relato(self):
        for o in OBS:
            if o.get("story"):
                q = dict(o, pasos=M.proponer_pasos(o["story"]))
                self.assertEqual(M.errores_pasos(q, borrador=True), [], o["slug"])
                self.assertTrue(M.errores_pasos(q))          # no titles yet: not good enough for «relato»


    def test_la_propuesta_con_dos_espacios(self):
        o = {"story": {"es": ["Uno.  Dos."], "en": ["One. Two."]}}
        o["pasos"] = M.proponer_pasos(o["story"])
        self.assertEqual(M.errores_pasos(o, borrador=True), [])


class Norma(unittest.TestCase):
    """What Nino decided on 23-XII-2026 (CLAUDE.md, «Láminas de cielo profundo»)."""

    def test_tres_maneras_y_ningun_grabado(self):
        self.assertEqual(M.MODOS, ("relato", "vuelo", "hoja"))
        self.assertEqual(cielo_pagina.MODOS, M.MODOS)
        for o in OBS:
            if o["kind"] == "deep-sky":
                self.assertIn(o.get("modo"), M.MODOS, o["slug"])
            self.assertNotIn("grabado", json.dumps([o.get("files"), list(o), list(o.get("ajustes") or {})]), o["slug"])

    def test_se_recomienda_el_relato_y_nunca_otro_en_su_lugar(self):
        find = lambda v: os.path.join(ROOT, v)
        texto, posibles, rec = M.pregunta(M82, OBS, find)
        self.assertEqual((posibles, rec), (["relato", "vuelo", "hoja"], "relato"))
        self.assertIn("Recomendada: relato.", texto)
        texto, posibles, rec = M.pregunta(dict(M82, pasos=M.proponer_pasos(M82["story"])), OBS, find)      # no titles yet
        self.assertEqual((posibles, rec), (["vuelo", "hoja"], None))
        self.assertIn("en cuanto tenga lo que le falta", texto)


class Astrometria(unittest.TestCase):
    """A made-up sky seen by a made-up telescope: the answer is known."""
    ESCALA, GIRO, W, H = 1.7, 217.0, 1500, 1000

    @classmethod
    def setUpClass(cls):
        rng = np.random.default_rng(11)
        n = 9000
        cls.obj = (150.0, 40.0)
        r, t = 1.6 * np.sqrt(rng.random(n)), rng.random(n) * 2 * np.pi
        ra, de = C.del_plano(r * np.cos(t), r * np.sin(t), *cls.obj)
        cls.cat = np.c_[ra, de, np.sort(7 + 9 * rng.random(n) ** 0.45)]
        g, s = np.radians(cls.GIRO), cls.ESCALA / 3600
        # north points GIRO degrees clockwise from «up», east 90 degrees counterclockwise from north
        cls.J = np.array([[-np.cos(g), np.sin(g)], [-np.sin(g), -np.cos(g)]]) / s
        cls.en = np.array([600.0, 700.0])                    # the object is not at the centre
        px = C.tangente(ra, de, *cls.obj) @ cls.J.T + cls.en
        a = rng.normal(20, 1.5, (cls.H, cls.W))
        for (x, y), m in zip(px, cls.cat[:, 2]):
            if 6 < x < cls.W - 7 and 6 < y < cls.H - 7 and m < 15:
                x0, y0 = int(x), int(y)
                yy, xx = np.mgrid[y0 - 6:y0 + 7, x0 - 6:x0 + 7]
                a[y0 - 6:y0 + 7, x0 - 6:x0 + 7] += 230 * 10 ** (-0.22 * (m - 9)) * np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / 4.5)
        cls.im = Image.fromarray(np.clip(a, 0, 255).astype("uint8"))

    def gaia(self, ra, dec, r, gmax, top):
        t = C.tangente(self.cat[:, 0], self.cat[:, 1], ra, dec)
        k = (np.hypot(*t.T) < r) & (self.cat[:, 2] < gmax)
        return self.cat[k][:top]

    def resolver(self, im, obj, paridad=0):
        with mock.patch.object(C, "gaia", self.gaia):
            return C.resolver(im, *obj, paridad, log=lambda *_: None)

    def test_solucion_conocida(self):
        s = self.resolver(self.im, self.obj)
        self.assertGreaterEqual(s["casadas"], C.MIN_CASADAS)
        self.assertAlmostEqual(s["escala"], self.ESCALA, delta=0.002)
        self.assertAlmostEqual(s["giro"], self.GIRO, delta=0.1)
        self.assertFalse(s["espejada"])
        self.assertLess(s["residuo"], 1.0)
        c = {"centro": s["centro"], "cd": s["cd"], "w": self.W, "h": self.H}
        self.assertLess(np.hypot(*(C.a_pixel(c, *self.obj)[0] - self.en)), 0.5)

    def test_control_en_rojo(self):
        espejo = Image.fromarray(np.asarray(self.im)[:, ::-1])
        for im, obj, par in ((self.im, self.obj, -1), (espejo, self.obj, 1), (self.im, (151.3, 40.4), 0)):
            with self.assertRaises(C.SinSolucion):
                self.resolver(im, obj, par)
        self.assertTrue(self.resolver(espejo, self.obj)["espejada"])
        rng = np.random.default_rng(5)                       # as many stars, somewhere else
        otro = self.cat.copy()
        otro[:, 0], otro[:, 1] = rng.permutation(otro[:, 0]), rng.permutation(otro[:, 1])
        with mock.patch.object(self, "cat", otro), self.assertRaises(C.SinSolucion):
            self.resolver(self.im, self.obj)

    def test_coordenadas_de_otro_objeto(self):
        """The sky is solved all the same, but the object is not in the photo."""
        with self.assertRaisesRegex(C.SinSolucion, "cae fuera"):
            self.resolver(self.im, (150.0, 40.5))

    def test_tres_estrellas_en_fila(self):
        P = np.array([[0, 0], [1, 0], [5, 0], [3, 90], [70, 20.]])
        self.assertIsNotNone(C._candidata(P + 100, P, 500, 500, 0))

    def test_un_cielo_encogido_no_cuenta_doble(self):
        rng = np.random.default_rng(2)
        cat = rng.random((400, 2)) * 1000
        t = C._triangulos(cat)[1][0]
        det = np.r_[(cat[t] - cat[t].mean(0)) * 0.02 + 250, [[20, 20], [480, 30], [30, 470]]]
        self.assertLessEqual(C._candidata(det, cat, 500, 500, 0)[0], len(det))

    def test_grados(self):
        ra, de = C.grados({"ra": "09h55m52.4s", "dec": "−00°40′30″"})
        self.assertAlmostEqual(ra, 148.96833, 4)
        self.assertAlmostEqual(de, -0.675, 6)


class Publicador(unittest.TestCase):
    """The real publisher on a site made of paper: observaciones.json, two plates and stub pages in a temporary folder."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="dso-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        j = lambda *a: os.path.join(self.tmp, *a)
        os.makedirs(j("tools"))
        shutil.copy2(os.path.join(TOOLS, "miniaturas.py"), j("tools"))
        for s in ("m82", "pk164"):
            shutil.copytree(os.path.join(ROOT, "obs", s), j("obs", s))
        self.obs = [copy.deepcopy(o) for o in OBS if o["kind"] == "deep-sky" and o["slug"] in ("m82", "pk164")]
        self.escribir()
        self.solver = mock.Mock(side_effect=C.SinSolucion("sin red en las pruebas"))
        for p in (mock.patch.multiple(P, ROOT=self.tmp, INBOX=j("inbox"), OBS_DIR=j("obs"), OBS_JSON=j("obs", "observaciones.json"), BUILD=[],
                                      dirty_paths=lambda: []),
                  mock.patch.object(preparar_dso, "ROOT", self.tmp), mock.patch.object(C, "resolver", self.solver)):
            p.start()
            self.addCleanup(p.stop)

    def escribir(self):
        with open(os.path.join(self.tmp, "obs", "observaciones.json"), "w", encoding="utf-8", newline="\n") as f:
            f.write(P.dump(self.obs))

    def paquete(self, slug="m82", de="m82", quitar=("modo", "cielo", "pasos", "ajustes"), **extra):
        """A raw package, as a program would leave it: photos and texts, nothing derived."""
        d = os.path.join(self.tmp, "inbox", slug)
        os.makedirs(d)
        o = copy.deepcopy(next(x for x in OBS if x["slug"] == de))
        for k in quitar:
            o.pop(k, None)
        o["slug"], o["files"] = slug, ["full.jpg", "crop.jpg", "thumb.jpg"]
        m = o["media"][0]
        m.pop("orig", None)
        m["src"], m["full"], o["thumb"], o["og"] = "crop.jpg", "full.jpg", "thumb.jpg", "crop.jpg"
        for n in o["files"]:
            shutil.copy2(os.path.join(ROOT, "obs", de, n), d)
        o.update(extra)
        json.dump(o, open(os.path.join(d, "ficha.json"), "w", encoding="utf-8"), ensure_ascii=False)
        for p in (f"cielo-{slug}.html", f"cielo-{slug}-en.html"):
            with open(os.path.join(self.tmp, p), "w", encoding="utf-8") as f:
                f.write(o["title"]["es"] + o["title"]["en"])
        return d

    def publicar(self, comprobar=False, tty=False, respuestas=()):
        out = io.StringIO()
        entrada = mock.Mock(isatty=lambda: tty)
        with contextlib.redirect_stdout(out), mock.patch.object(sys, "stdin", entrada), mock.patch("builtins.input", side_effect=list(respuestas) or EOFError):
            code = P.publish(comprobar)
        self.data = {o["slug"]: o for o in json.load(open(os.path.join(self.tmp, "obs", "observaciones.json"), encoding="utf-8"))}
        return code, out.getvalue()

    def leer(self, *p):
        with open(os.path.join(self.tmp, *p), "rb") as f:
            return f.read()

    def test_sin_modo_y_sin_terminal_pregunta_y_espera(self):
        for tty in (False, True):                            # True + EOFError: NUL on Windows says it is a terminal
            with self.subTest(tty=tty):
                shutil.rmtree(os.path.join(self.tmp, "inbox"), ignore_errors=True)
                d = self.paquete("ngc1")
                antes = self.leer("obs", "observaciones.json")
                code, out = self.publicar(tty=tty)
                self.assertEqual(code, P.PREGUNTAR)
                self.assertIn("PREGUNTAR A NINO: ¿De cuál de las 3 maneras", out)
                for t in ("1 · relato", "2 · vuelo", "3 · hoja", "falta el título", "falta la solución astrométrica", "Recomendada: relato, en cuanto",
                          "muestras_dso.py inbox/ngc1"):
                    self.assertIn(t, out)
                self.assertTrue(os.path.isdir(d))
                self.assertFalse(os.path.exists(os.path.join(self.tmp, "inbox", "_rechazados")))
                self.assertEqual(self.leer("obs", "observaciones.json"), antes)
                self.assertFalse(os.path.exists(os.path.join(self.tmp, "obs", "ngc1")))

    def test_comprobar_no_toca_el_paquete(self):
        d = self.paquete("ngc1")
        antes = self.leer("inbox", "ngc1", "ficha.json"), sorted(os.listdir(d))
        self.assertEqual(self.publicar(comprobar=True)[0], P.PREGUNTAR)
        self.assertEqual((self.leer("inbox", "ngc1", "ficha.json"), sorted(os.listdir(d))), antes)

    def test_en_la_terminal_se_elige(self):
        self.paquete("ngc1")
        code, out = self.publicar(tty=True, respuestas=["vuelo", "", "3"])      # «vuelo» is not possible, and Enter chooses nothing: asked again
        self.assertEqual(code, 0, out)
        self.assertEqual(out.count("Ese no vale."), 2)
        o = self.data["ngc1"]
        self.assertEqual((o["modo"], o["media"][0]["full"]), ("hoja", "obs/ngc1/full.jpg"))
        self.assertTrue(os.path.isfile(os.path.join(self.tmp, "obs", "ngc1", "full.jpg")))
        self.assertNotIn("cielo", o)

    def test_intro_es_el_relato_si_esta_listo(self):
        self.paquete("ngc1", pasos=copy.deepcopy(M82["pasos"]))
        code, out = self.publicar(tty=True, respuestas=[""])
        self.assertEqual(code, 0, out)
        self.assertEqual(self.data["ngc1"]["modo"], "relato")

    def test_el_grabado_ya_no_entra(self):
        for extra in ({"modo": "grabado"}, {"modo": "hoja", "grabado": "crop.jpg"}, {"modo": "hoja", "ajustes": {"grabado": {"trama": "buril"}}}):
            with self.subTest(extra=extra):
                shutil.rmtree(os.path.join(self.tmp, "inbox"), ignore_errors=True)
                self.paquete("ngc1", **extra)
                self.assertEqual(self.publicar()[0], 1)
                self.assertNotIn("ngc1", self.data)

    def test_modo_que_no_admite_espera(self):
        d = self.paquete("ngc1", modo="vuelo")
        code, out = self.publicar()
        self.assertEqual(code, P.PREGUNTAR)
        self.assertIn("Pide el modo «vuelo»", out)
        self.assertTrue(os.path.isdir(d))

    def test_modo_inventado_se_rechaza(self):
        self.paquete("ngc1", modo="cine")
        self.assertEqual(self.publicar()[0], 1)

    def test_reemplazar_con_la_misma_foto_conserva_lo_derivado(self):
        d = self.paquete(_publicador={"reemplazar": True}, subtitle={"es": "nuevo", "en": "new"})
        nombres = ("cielo.json", "original.jpg", "crop-800.jpg")
        antes = {n: self.leer("obs", "m82", n) for n in nombres}
        code, out = self.publicar()
        self.assertEqual(code, 0, out)
        self.assertFalse(os.path.isdir(d))
        o, viejo = self.data["m82"], M82
        for k in ("modo", "cielo", "pasos", "ajustes", "media"):
            self.assertEqual(o.get(k), viejo[k], k)
        self.assertEqual(o["subtitle"]["es"], "nuevo")
        self.assertEqual({n: self.leer("obs", "m82", n) for n in nombres}, antes)
        self.solver.assert_not_called()

    def test_comprobar_un_reemplazo_con_pasos_y_sin_modo(self):
        self.paquete(_publicador={"reemplazar": True}, pasos=copy.deepcopy(M82["pasos"]))
        self.assertEqual(self.publicar(comprobar=True)[0], 0)
        pasos = copy.deepcopy(M82["pasos"])
        pasos[0]["es"]["t"] = ""                              # the published mode is «relato»: the titles are needed
        shutil.rmtree(os.path.join(self.tmp, "inbox"))
        self.paquete(_publicador={"reemplazar": True}, pasos=pasos)
        self.assertEqual(self.publicar(comprobar=True)[0], P.PREGUNTAR)

    def test_reemplazar_con_otra_foto_rehace_lo_derivado(self):
        d = self.paquete(_publicador={"reemplazar": True})
        for n in ("crop.jpg", "full.jpg"):
            im = Image.open(os.path.join(d, n))
            im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            im.save(os.path.join(d, n), quality=90)
        antes = self.leer("obs", "observaciones.json")
        code, out = self.publicar()                          # the marks of the old framing would point somewhere else: it waits for new ones
        self.assertEqual(code, P.PREGUNTAR, out)
        self.assertIn("cambia el encuadre", out)
        self.assertEqual(self.leer("obs", "observaciones.json"), antes)
        ficha = json.loads(self.leer("inbox", "m82", "ficha.json"))
        self.assertEqual([(p["es"], p["en"]) for p in ficha["pasos"]], [(p["es"], p["en"]) for p in M82["pasos"]])     # titles and text are kept
        self.assertFalse([p for p in ficha["pasos"] if "foco" in p or "marca" in p])
        for p in ficha["pasos"]:
            p["foco"] = [.5, .5, 1]
        with open(os.path.join(d, "ficha.json"), "w", encoding="utf-8") as f:
            json.dump(ficha, f)
        code, out = self.publicar()
        self.assertEqual(code, 0, out)
        o = self.data["m82"]
        self.assertEqual(o["modo"], "relato")
        self.assertFalse([p for p in o["pasos"] if "marca" in p])
        self.assertNotIn("cielo", o)                         # the old solution is not true of this photo
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "obs", "m82", "cielo.json")))
        self.assertNotIn("orig", o["media"][0])
        self.assertNotIn("ajustes", o)                       # the framing of the old one

    def test_la_misma_foto_reprocesada_conserva_las_marcas(self):
        d = self.paquete(_publicador={"reemplazar": True})
        with Image.open(os.path.join(d, "crop.jpg")) as im:
            im = im.point(lambda v: int(255 * (v / 255) ** .8))
        im.save(os.path.join(d, "crop.jpg"), quality=90)
        code, out = self.publicar()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.data["m82"]["pasos"], M82["pasos"])
        self.assertIn("revisa que el foco", out)
    def test_lote_mixto_y_transito(self):
        """A plate waits and a transit goes on: published as always, and the exit code still asks."""
        espera = self.paquete("ngc1")
        t = copy.deepcopy(next(o for o in OBS if o["kind"] == "transit"))
        t["slug"], t["page"] = "transito-x", "transito-x.html"
        t.pop("nights", None)
        nombre = os.path.basename(t["media"][0]["src"])
        t["files"], t["thumb"], t["og"] = [nombre], nombre, nombre
        t["media"] = [{"type": "image", "src": nombre, "alt": {"es": "a", "en": "b"}}]
        d = os.path.join(self.tmp, "inbox", "transito-x")
        os.makedirs(d)
        shutil.copy2(os.path.join(ROOT, "obs", "m82", "thumb.jpg"), os.path.join(d, nombre))
        json.dump(t, open(os.path.join(d, "ficha.json"), "w", encoding="utf-8"))
        for p in ("transito-x.html", "transito-x-en.html"):
            open(os.path.join(self.tmp, p), "w", encoding="utf-8").write(t["title"]["es"] + t["title"]["en"])
        code, out = self.publicar()
        self.assertEqual(code, P.PREGUNTAR, out)
        self.assertTrue(os.path.isdir(espera))
        self.assertFalse(os.path.isdir(d))
        self.assertEqual(self.data["transito-x"]["media"][0]["src"], f"obs/transito-x/{nombre}")
        self.assertNotIn("modo", self.data["transito-x"])

    def test_vuelo_con_solucion(self):
        c = json.loads(self.leer("obs", "m82", "cielo.json"))
        self.solver.side_effect = None
        self.solver.return_value = {}
        self.paquete("ngc1", modo="vuelo")
        with mock.patch.object(C, "cielo_json", lambda sol, crop: dict(c, crop=crop)):
            code, out = self.publicar()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.data["ngc1"]["cielo"], "obs/ngc1/cielo.json")
        self.assertTrue(os.path.isfile(os.path.join(self.tmp, "obs", "ngc1", "cielo.json")))

    def test_pasos_que_no_son_el_relato_esperan(self):
        pasos = copy.deepcopy(M82["pasos"])
        pasos[0]["es"]["p"] += " Sobra."
        self.paquete("ngc1", modo="hoja", pasos=pasos)
        code, out = self.publicar()
        self.assertEqual(code, P.PREGUNTAR)
        self.assertIn("no son el relato", out)

    def test_un_fallo_al_copiar_deja_la_web_como_estaba(self):
        self.paquete(_publicador={"reemplazar": True})
        antes = sorted(os.listdir(os.path.join(self.tmp, "obs", "m82"))), self.leer("obs", "observaciones.json")
        real = shutil.copy2

        def copia(a, b, **k):
            if "_copiando" in str(b) and str(b).endswith("thumb.jpg"):
                raise OSError("disco lleno")
            return real(a, b, **k)
        with mock.patch.object(P.shutil, "copy2", copia), self.assertRaises(SystemExit):
            self.publicar()
        self.assertEqual((sorted(os.listdir(os.path.join(self.tmp, "obs", "m82"))), self.leer("obs", "observaciones.json")), antes)

    def test_sin_red_no_se_pierde_el_cielo_publicado(self):
        carpeta = os.path.join(self.tmp, "obs", "m82")
        for nueva, queda in ((False, True), (True, False)):
            ob = preparar_dso.Objeto(copy.deepcopy(M82), carpeta, True)
            ob.foto_nueva = nueva
            self.solver.side_effect = C.SinRed("503")
            self.assertIn("cielo", preparar_dso.preparar(ob, partes=("cielo",), log=lambda *_: None))
            self.assertEqual((os.path.isfile(os.path.join(carpeta, "cielo.json")), "cielo" in ob.o), (queda, queda))


class Muestras(unittest.TestCase):
    def test_un_paquete_del_buzon_se_ve_en_las_tres_maneras(self):
        """What Nino needs to choose: the pages of an object that is not published yet, with its own photos."""
        from atlas3 import muestras_dso as S
        d = tempfile.mkdtemp(prefix="buzon-", dir=os.path.join(ROOT, "obs"))              # inside the site: the pages link to it
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        o = copy.deepcopy(M82)
        o["slug"] = "ngc1"
        for q in [o] + o["media"]:
            for k in ("thumb", "og", "cielo", "src", "full", "orig"):
                if q.get(k):
                    shutil.copy2(os.path.join(ROOT, q[k]), d)
                    q[k] = os.path.basename(q[k])
        with open(os.path.join(d, "ficha.json"), "w", encoding="utf-8") as f:
            json.dump(o, f)
        pages = {}
        with mock.patch.object(S.b, "write", pages.__setitem__), contextlib.redirect_stdout(io.StringIO()):
            S.main([d])
        self.assertEqual(sorted(pages), ["borrador-ngc1-hoja.html", "borrador-ngc1-relato.html", "borrador-ngc1-vuelo.html"])
        rel = f"obs/{os.path.basename(d)}"
        for name, html in pages.items():
            self.assertIn(f'src="{rel}/', html, name)
            self.assertIn("noindex", html, name)
        self.assertIn(f'data-cielo="{rel}/cielo.json"', pages["borrador-ngc1-vuelo.html"])
        self.assertIn(f'data-orig="{rel}/original.jpg"', pages["borrador-ngc1-relato.html"])
        self.assertEqual([x["slug"] for x in S.b.load_obs([dict(M82, object="nuevo")]) if x["object"] == "nuevo" or x["slug"] == "m82"], ["m82"])
        with self.assertRaises(SystemExit):
            S.main(["no-existe"])
        for root in (os.path.join(d, "otra"), "Q:/web"):     # a package outside the site, or on another drive: its photos could not be linked
            with self.subTest(root=root), mock.patch.object(S.b, "ROOT", root), self.assertRaises(SystemExit):
                S.del_buzon(d)


class Indice(unittest.TestCase):
    def test_lo_que_ya_esta_en_el_indice_cuenta(self):
        d = tempfile.mkdtemp(prefix="git-")
        # git leaves its objects read-only, and Windows does not delete those as they are
        self.addCleanup(shutil.rmtree, d, onexc=lambda f, q, _: (os.chmod(q, 0o600), f(q)))
        g = lambda *a: subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x@x", *a], cwd=d, check=True, capture_output=True)
        g("init", "-q")
        open(os.path.join(d, "a.txt"), "w").write("1")
        g("add", "a.txt")
        g("commit", "-q", "-m", "x")
        open(os.path.join(d, "a.txt"), "w").write("2")
        g("add", "a.txt")
        open(os.path.join(d, "año nuevo.txt"), "w").write("2")
        with mock.patch.object(P, "ROOT", d):
            self.assertEqual(P.dirty_paths(), ["a.txt", "año nuevo.txt"])


class Fotos(unittest.TestCase):
    def test_encuentra_el_recorte(self):
        full = Image.open(os.path.join(ROOT, "obs", "m82", "full.jpg")).convert("RGB")
        box = (700, 500, 1500, 1100)
        crop = full.crop(box).resize((1600, 1200), Image.LANCZOS)
        rec, dif = F.buscar_recorte(full, crop)
        self.assertLess(max(abs(a - b) for a, b in zip(rec, (700, 500, 800, 600))), 2)
        self.assertLess(dif, 1)


# (file, original, broken): every one must turn the suite red
MUTACIONES = [
    ("atlas3/dso_cielo.py", "(L[:, 0] + L[:, 1] > 1.01 * L[:, 2])", "True"),
    ("atlas3/dso_cielo.py", "n = len(np.unique(j[i][dd[i] < 5]))", "n = int(k[i])"),
    ("atlas3/dso_modos.py", ' or " ".join(fa) != a.strip() or " ".join(fb) != b.strip():', ":"),
    ("preparar_dso.py", "isinstance(ex, C.SinRed) and not ob.foto_nueva", "False"),
    ("preparar_dso.py", "and not ob.foto_nueva and", "and"),
    ("publish_from_inbox.py", '            ficha["ajustes"] = old["ajustes"]', "            pass"),
    ("publish_from_inbox.py", '    if ficha.get("grabado") is not None or isinstance(ajustes, dict) and "grabado" in ajustes:', "    if False:"),
    ("publish_from_inbox.py", ' or isinstance(ajustes, dict) and "grabado" in ajustes:', ":"),
    ("publish_from_inbox.py", "[0, 1]) > 0.97", "[0, 1]) > 1.97"),
    ("publish_from_inbox.py", "[0, 1]) > 0.97", "[0, 1]) > -1.97"),
    ("publish_from_inbox.py", 'ficha.get("modo") or next(o.get("modo") for o in data if o["slug"] == ficha["slug"])', 'ficha.get("modo")'),
    ("build_atlas.py", 'if o["slug"] not in {e["slug"] for e in extra}]', "]"),
    ("atlas3/muestras_dso.py", '("src", "full", "orig", "poster")', '("src", "full", "poster")'),
    ("atlas3/muestras_dso.py", '    if rel.startswith(".."):', "    if False:"),
    ("publish_from_inbox.py", '"diff", "HEAD",', '"diff",'),
    ("publish_from_inbox.py", 'errors += dso_modos.errores_pasos(', "dso_modos.errores_pasos("),
    ("publish_from_inbox.py", "    except OSError as ex:\n        shutil.rmtree(aside", "    except KeyError as ex:\n        shutil.rmtree(aside"),
    ("atlas3/dso_cielo.py", "if not (0 <= x <= W and 0 <= y <= H):", "if False:"),
    ("preparar_dso.py", "    with Image.open(path) as im:\n        return im.convert(\"RGB\")", "    global im\n    im = Image.open(path)\n    return im"),
    ("atlas3/dso_modos.py", "        if a != b:", "        if len(a) > 2 * len(b):"),
    ("atlas3/dso_modos.py", "PREFERIDO if PREFERIDO in posibles else None", "posibles[0] if posibles else None"),
    ("atlas3/dso_modos.py", 'PREFERIDO = "relato"', 'PREFERIDO = "hoja"'),
    ("atlas3/dso_modos.py", 'MODOS = ("relato", "vuelo", "hoja")', 'MODOS = ("relato", "vuelo", "hoja", "grabado")'),
    ("atlas3/dso_modos.py", 'if not hay(o.get("cielo")):', "if False:"),
    ("atlas3/dso_cielo.py", "sim &= np.sign(det2) == paridad", "pass"),
    ("atlas3/dso_cielo.py", 'or sol["casadas"] < 5 * azar', ""),
    ("atlas3/dso_cielo.py", "np.arctan2(J[0, 1], -J[1, 1])", "np.arctan2(J[0, 1], J[1, 1])"),
    ("atlas3/dso_cielo.py", 'return ra, -de if coords["dec"].strip()[0] in "-−–" else de', "return ra, de"),
    ("atlas3/dso_fotos.py", "if z[i] > best[0]:", "if z[i] < best[0] or best[0] < 0:"),
    ("publish_from_inbox.py", "    return PREGUNTAR if wait else 0\n", "    return 0\n"),
    ("publish_from_inbox.py", "        return PREGUNTAR if wait else 1 if bad else 0\n", "        return 1 if bad else 0\n"),
    ("publish_from_inbox.py", '    if ficha.get("modo") in posibles:\n', '    if ficha.get("modo"):\n'),
    ("publish_from_inbox.py", "            inherit(pkg, ficha, old)\n", "            pass\n"),
    ("publish_from_inbox.py", "same_photo = bool(", "same_photo = True or bool("),
    ("publish_from_inbox.py", "same_field = same_photo and", "same_field = True or"),
    ("publish_from_inbox.py", "    if not check_only:\n        if old and", "    if True:\n        if old and"),
    ("publish_from_inbox.py", "        except EOFError: ", "        except KeyError: "),
    ("publish_from_inbox.py", '"tools/miniaturas.py", "--solo"', '"tools/nada.py", "--solo"'),
    ("check_relatos.py", 'fails += [(o["slug"], e) for e in', 'fails = [(o["slug"], e) for e in [] and'),
]


def una(f, a, b):
    """(line to print, detected?) of one mutation, in its own copy."""
    tmp = tempfile.mkdtemp(prefix="mut-")
    try:
        shutil.copytree(TOOLS, os.path.join(tmp, "tools"), ignore=shutil.ignore_patterns("__pycache__", "cache", "og"))
        for n in os.listdir(ROOT):                       # what build_atlas.py reads to write a page
            if n.endswith(".json"):
                shutil.copy2(os.path.join(ROOT, n), tmp)
        shutil.copytree(os.path.join(ROOT, "atlas"), os.path.join(tmp, "atlas"), ignore=shutil.ignore_patterns("*.webm", "*.mp4", "sp"))
        for s in ("m82", "pk164"):
            shutil.copytree(os.path.join(ROOT, "obs", s), os.path.join(tmp, "obs", s))
        shutil.copy2(os.path.join(ROOT, "obs", "observaciones.json"), os.path.join(tmp, "obs"))
        if f:
            p = os.path.join(tmp, "tools", *f.split("/"))
            with open(p, encoding="utf-8") as h:
                s = h.read()
            if s.count(a) != 1:
                return f"  ??   {f}: «{a.strip()}» sale {s.count(a)} veces; la mutación ya no vale", False
            with open(p, "w", encoding="utf-8", newline="\n") as h:
                h.write(s.replace(a, b))
        r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(tmp, "tools", "atlas3", "test_dso.py")], capture_output=True, text=True, encoding="utf-8")
        rojo = r.returncode != 0
        bien = rojo if f else not rojo
        cual = sorted({l.split()[1] for l in r.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:"))})
        return f"  {'ok ' if bien else 'MAL'}  {f or 'sin mutar'}: {' '.join((b or '(borrado)').split()) if f else ''}  -> {', '.join(cual) or 'verde'}", bien
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def mutar():
    from concurrent.futures import ThreadPoolExecutor
    mal = 0
    with ThreadPoolExecutor(max(2, (os.cpu_count() or 4) // 3)) as ex:
        for linea, bien in ex.map(lambda m: una(*m), [(None, "", "")] + MUTACIONES):
            mal += not bien
            print(linea, flush=True)
    print(f"mutaciones: {len(MUTACIONES)}, {mal} sin detectar")
    return 1 if mal else 0


if __name__ == "__main__":
    if "--mutar" in sys.argv:
        sys.exit(mutar())
    unittest.main(warnings="ignore")
