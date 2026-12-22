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
        for i, k, v in ((1, "marca", {"tipo": "circulo", "cx": 1.4, "cy": .5, "r": .1}), (1, "marca", {"tipo": "cuadro"}), (0, "foco", [.5, .5, 0])):
            o = copy.deepcopy(M82)
            o["pasos"][i][k] = v
            self.assertTrue(M.errores_pasos(o), (k, v))

    def test_frases(self):
        self.assertEqual(M.frases("Según J. P. Phillips et al. Es raro [1]. Está a 3,5 Mpc [2, inf.]. ¿Y luego? Nada."),
                         ["Según J. P. Phillips et al. Es raro [1].", "Está a 3,5 Mpc [2, inf.].", "¿Y luego?", "Nada."])

    def test_la_propuesta_es_el_relato(self):
        for o in OBS:
            if o.get("story"):
                q = dict(o, pasos=M.proponer_pasos(o["story"]))
                self.assertEqual(M.errores_pasos(q, borrador=True), [], o["slug"])
                self.assertTrue(M.errores_pasos(q))          # no titles yet: not good enough for «relato»


class Recomendar(unittest.TestCase):
    def rec(self, usados, posibles=M.MODOS):
        return M.recomendar("x", [{"slug": f"s{i}", "kind": "deep-sky", "modo": m} for i, m in enumerate(usados)], posibles)

    def test_no_repite_la_anterior_y_va_a_la_menos_usada(self):
        self.assertEqual(self.rec(["grabado", "vuelo"]), "relato")
        self.assertEqual(self.rec(["vuelo", "relato", "hoja"]), "grabado")
        self.assertEqual(self.rec(["grabado", "vuelo", "relato", "hoja"]), "grabado")
        self.assertEqual(self.rec(["vuelo", "relato", "hoja", "grabado", "vuelo", "relato", "hoja"], ("hoja", "vuelo")), "vuelo")
        self.assertEqual(self.rec(["hoja"], ("hoja",)), "hoja")
        self.assertIsNone(self.rec(["hoja"], ()))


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

    def paquete(self, slug="m82", de="m82", quitar=("modo", "grabado", "cielo", "pasos", "ajustes"), **extra):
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
                self.assertIn("PREGUNTAR A NINO: ¿De cuál de las 4 maneras", out)
                for t in ("1 · grabado", "2 · vuelo", "5 · relato", "6 · hoja", "falta la solución astrométrica", "Recomendada para alternar: hoja"):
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
        code, out = self.publicar(tty=True, respuestas=["vuelo", "1"])          # «vuelo» is not possible: asked again
        self.assertEqual(code, 0, out)
        o = self.data["ngc1"]
        self.assertEqual((o["modo"], o["grabado"], o["media"][0]["full"]), ("grabado", "obs/ngc1/grabado.webp", "obs/ngc1/full.jpg"))
        self.assertTrue(os.path.isfile(os.path.join(self.tmp, "obs", "ngc1", "grabado.webp")))
        self.assertNotIn("cielo", o)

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
        nombres = ("grabado.webp", "cielo.json", "original.jpg", "crop-800.jpg")
        antes = {n: self.leer("obs", "m82", n) for n in nombres}
        code, out = self.publicar()
        self.assertEqual(code, 0, out)
        self.assertFalse(os.path.isdir(d))
        o, viejo = self.data["m82"], M82
        for k in ("modo", "grabado", "cielo", "pasos", "ajustes", "media"):
            self.assertEqual(o.get(k), viejo[k], k)
        self.assertEqual(o["subtitle"]["es"], "nuevo")
        self.assertEqual({n: self.leer("obs", "m82", n) for n in nombres}, antes)
        self.solver.assert_not_called()

    def test_reemplazar_con_otra_foto_rehace_lo_derivado(self):
        d = self.paquete(_publicador={"reemplazar": True})
        for n in ("crop.jpg", "full.jpg"):
            im = Image.open(os.path.join(d, n))
            im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            im.save(os.path.join(d, n), quality=90)
        viejo = self.leer("obs", "m82", "grabado.webp")
        code, out = self.publicar()
        self.assertEqual(code, 0, out)
        o = self.data["m82"]
        self.assertEqual(o["modo"], "grabado")
        self.assertNotEqual(self.leer("obs", "m82", "grabado.webp"), viejo)
        self.assertNotIn("cielo", o)                         # the old solution is not true of this photo
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "obs", "m82", "cielo.json")))
        self.assertNotIn("orig", o["media"][0])
        self.assertNotIn("recorte", o["ajustes"])
        self.assertIn("revisa que el foco", out)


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
    ("atlas3/dso_cielo.py", "if not (0 <= x <= W and 0 <= y <= H):", "if False:"),
    ("preparar_dso.py", "    with Image.open(path) as im:\n        return im.convert(\"RGB\")", "    global im\n    im = Image.open(path)\n    return im"),
    ("atlas3/dso_modos.py", "        if a != b:", "        if len(a) > 2 * len(b):"),
    ("atlas3/dso_modos.py", "cand.remove(ult[-1])", "pass"),
    ("atlas3/dso_modos.py", "ult.count(m), -hace(m)", "-ult.count(m), -hace(m)"),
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


def mutar():
    vivos = 0
    for i, (f, a, b) in enumerate([(None, "", "")] + MUTACIONES):
        tmp = tempfile.mkdtemp(prefix="mut-")
        try:
            shutil.copytree(TOOLS, os.path.join(tmp, "tools"), ignore=shutil.ignore_patterns("__pycache__", "cache", "og", "atlas2", "*.json"))
            for s in ("m82", "pk164"):
                shutil.copytree(os.path.join(ROOT, "obs", s), os.path.join(tmp, "obs", s))
            shutil.copy2(os.path.join(ROOT, "obs", "observaciones.json"), os.path.join(tmp, "obs"))
            if f:
                p = os.path.join(tmp, "tools", *f.split("/"))
                s = open(p, encoding="utf-8").read()
                if s.count(a) != 1:
                    print(f"  ?? {f}: «{a.strip()}» sale {s.count(a)} veces; la mutación ya no vale")
                    vivos += 1
                    continue
                with open(p, "w", encoding="utf-8", newline="\n") as h:
                    h.write(s.replace(a, b))
            r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(tmp, "tools", "atlas3", "test_dso.py")], capture_output=True, text=True, encoding="utf-8")
            rojo = r.returncode != 0
            bien = rojo if f else not rojo
            vivos += not bien
            print(f"  {'ok' if bien else 'MAL'}  {'roja' if rojo else 'verde'}  " + (f"{f}: {b.strip() or '(borrado)'}" if f else "sin mutar"), flush=True)
            if not f and rojo:
                print(r.stderr[-3000:])
                return 1
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    print(f"mutaciones: {len(MUTACIONES)}, {vivos} sin detectar")
    return 1 if vivos else 0


if __name__ == "__main__":
    if "--mutar" in sys.argv:
        sys.exit(mutar())
    unittest.main(warnings="ignore")
