"""Pruebas de salud_fuentes.py y de su sección en el resumen diario. Sin red.

  python tools/test_salud_fuentes.py
"""
import os
import sys
import json
import shutil
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import curacion as cu
import salud_fuentes as sf
import resumen_diario as rd

T0 = datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc)
ERR = "HTTP Error 404: Not Found"


def fail(name="X", error=ERR, official=True):
    return (name, 0, official, error)


def ok(name="X"):
    return (name, 5, True, None)


def run(state, start, runs, every_hours, *results):
    """`runs` pasadas separadas `every_hours` horas. Devuelve (estado, hora de la última)."""
    now = start
    for i in range(runs):
        now = start + timedelta(hours=every_hours * i)
        state = sf.update(state, list(results), now)
    return state, now


def down_state(name="X"):
    return run(sf.load("no-existe.json"), T0, 25, 3, fail(name))     # 25 pasadas, 72 h justas


def kinds(state, now):
    return [(a["name"], a["kind"]) for a in sf.alerts(state, now)]


class ThresholdTests(unittest.TestCase):
    def test_tres_dias_y_ocho_pasadas_avisa(self):
        state, now = run({}, T0, 8, 11, fail())                        # 8 pasadas, 77 h
        self.assertEqual(kinds(state, now), [("X", "down")])

    def test_siete_pasadas_no_avisan_aunque_pasen_dias(self):
        state, now = run({}, T0, 7, 24, fail())
        self.assertEqual(kinds(state, now), [])

    def test_muchas_pasadas_en_menos_de_tres_dias_no_avisan(self):
        state, now = run({}, T0, 24, 3, fail())                        # 69 h
        self.assertEqual(kinds(state, now), [])
        self.assertEqual(kinds(state, T0 + timedelta(hours=72)), [("X", "down")])

    def test_503_sueltos_de_youtube_no_avisan(self):
        state = {}
        for i in range(80):                                            # 10 días, 4 fallos de cada 40
            state = sf.update(state, [fail() if i % 10 == 0 else ok()], T0 + timedelta(hours=3 * i))
            self.assertEqual(kinds(state, T0 + timedelta(hours=3 * i)), [])

    def test_un_exito_reinicia_la_racha(self):
        state, now = run({}, T0, 7, 12, fail())
        state = sf.update(state, [ok()], now + timedelta(hours=12))
        state, now = run(state, now + timedelta(hours=24), 7, 12, fail())
        self.assertEqual(state["sources"]["X"]["fail_count"], 7)
        self.assertEqual(kinds(state, now), [])

    def test_fuente_nueva_que_nunca_respondio_avisa(self):
        state, now = down_state()
        alert = sf.alerts(state, now)[0]
        self.assertIsNone(alert["last_ok"])
        self.assertIn("no ha respondido nunca", sf.describe(alert))
        self.assertIn(ERR, sf.describe(alert))

    def test_sin_error_tambien_cuenta(self):
        state, now = run({}, T0, 25, 3, fail(error=None))
        self.assertEqual(kinds(state, now), [("X", "down")])
        self.assertNotIn("None", sf.describe(sf.alerts(state, now)[0]))


class OncePerOutageTests(unittest.TestCase):
    def test_un_aviso_por_caida_y_un_recordatorio_a_los_14_dias(self):
        state, now = down_state()
        state = sf.mark_sent(state, sf.alerts(state, now), now)
        for days in (1, 7, 13):
            self.assertEqual(kinds(state, now + timedelta(days=days)), [], days)
        later = now + timedelta(days=14)
        self.assertEqual(kinds(state, later), [("X", "reminder")])
        state = sf.mark_sent(state, sf.alerts(state, later), later)
        for days in (1, 14, 60):
            self.assertEqual(kinds(state, later + timedelta(days=days)), [], days)

    def test_sin_enviar_el_aviso_sigue_pendiente(self):
        state, now = down_state()
        sf.alerts(state, now)
        state = sf.update(state, [fail()], now + timedelta(days=1))
        self.assertEqual(kinds(state, now + timedelta(days=1)), [("X", "down")])

    def test_recuperada_se_dice_una_vez(self):
        state, now = down_state()
        state = sf.mark_sent(state, sf.alerts(state, now), now)
        back = now + timedelta(hours=3)
        state = sf.update(state, [ok()], back)
        self.assertEqual(kinds(state, back), [("X", "recovered")])
        self.assertIn("recuperada", sf.describe(sf.alerts(state, back)[0]))
        self.assertIn("01-12-2026", sf.describe(sf.alerts(state, back)[0]))
        state = sf.update(state, [fail()], back + timedelta(hours=3))  # un 503 antes del correo no la borra
        self.assertEqual(kinds(state, back + timedelta(hours=3)), [("X", "recovered")])
        state = sf.mark_sent(state, sf.alerts(state, back), back)
        state = sf.update(state, [ok()], back + timedelta(hours=6))
        self.assertEqual(kinds(state, back + timedelta(hours=6)), [])

    def test_recuperada_sin_aviso_previo_no_se_dice(self):
        state, now = down_state()
        state = sf.update(state, [ok()], now)
        self.assertEqual(kinds(state, now), [])

    def test_segunda_caida_vuelve_a_avisar(self):
        state, now = down_state()
        state = sf.mark_sent(state, sf.alerts(state, now), now)
        state = sf.update(state, [ok()], now)
        state, again = run(state, now + timedelta(hours=3), 25, 3, fail())
        self.assertEqual(kinds(state, again), [("X", "down")])        # sustituye al «recuperada» no enviado
        state = sf.mark_sent(state, sf.alerts(state, again), again)
        self.assertEqual(kinds(state, again), [])


class ConfigAndFileTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        self.path = os.path.join(self.dir, "estado.json")

    def test_fuente_retirada_desaparece(self):
        state, now = run({}, T0, 25, 3, fail("X"), ok("Y"))
        state = sf.update(state, [ok("Y")], now)
        self.assertEqual(list(state["sources"]), ["Y"])
        self.assertEqual(kinds(state, now), [])

    def test_resultados_vacios_no_borran_el_estado(self):
        state, now = down_state()
        self.assertEqual(sf.update(state, [], now)["sources"], state["sources"])

    def test_nombres_repetidos_se_suman(self):
        state = sf.update({}, [fail("X"), ok("X")], T0)
        self.assertEqual(state["sources"]["X"]["fail_count"], 0)

    def test_update_no_modifica_el_estado_recibido(self):
        state, now = down_state()
        before = json.dumps(state, sort_keys=True)
        sf.update(state, [ok()], now)
        sf.mark_sent(state, sf.alerts(state, now), now)
        self.assertEqual(json.dumps(state, sort_keys=True), before)

    def test_guardar_y_leer(self):
        state, now = down_state()
        sf.save(state, self.path)
        self.assertEqual(sf.load(self.path), state)
        self.assertEqual(os.listdir(self.dir), ["estado.json"])

    def test_escritura_atomica(self):
        state, _ = down_state()
        sf.save(state, self.path)
        with mock.patch("json.dump", side_effect=OSError("disco lleno")):
            with self.assertRaises(OSError):
                sf.save({"version": 1, "sources": {}}, self.path)
        self.assertEqual(sf.load(self.path), state)
        self.assertEqual(os.listdir(self.dir), ["estado.json"])

    def test_estado_ausente_o_roto_no_lanza(self):
        empty = {"version": 1, "sources": {}}
        self.assertEqual(sf.load(self.path), empty)
        for junk in ("{ roto", "[1,2]", '{"sources": 3}', "\udcff"):
            with open(self.path, "w", encoding="utf-8", errors="surrogatepass") as f:
                f.write(junk)
            self.assertEqual(sf.load(self.path), empty, repr(junk))
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump({"sources": {"X": {"fail_since": 7, "fail_count": "9", "recovery": {}}, "Y": None}}, f)
        state = sf.load(self.path)
        self.assertEqual(sf.alerts(state, T0), [])
        self.assertEqual(sf.update(state, [fail("X")], T0)["sources"]["X"]["fail_count"], 1)


class DigestTests(unittest.TestCase):
    """La sección en el resumen diario: main() entero con SMTP falso y ficheros temporales."""
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        self.health = os.path.join(self.dir, "salud.json")
        for name, value in (("STATE_FILE", os.path.join(self.dir, "enviados.json")),):
            p = mock.patch.object(rd, name, value)
            p.start()
            self.addCleanup(p.stop)
        for name, value in (("CANDIDATAS_FILE", os.path.join(self.dir, "cand.json")),
                            ("DIGESTS_FILE", os.path.join(self.dir, "digests.json"))):
            p = mock.patch.object(cu, name, value)
            p.start()
            self.addCleanup(p.stop)
        env = mock.patch.dict(os.environ, {"GMAIL_APP_PASSWORD": "abcdefghijklmnop", "RESUMEN_USER": "a@b.c"})
        env.start()
        self.addCleanup(env.stop)

    def down(self, name="Fuente <mala> & co"):
        """Estado con una caída ya vencida respecto al reloj real."""
        state, _ = run({}, datetime.now(timezone.utc) - timedelta(days=4), 25, 3, fail(name, "boom <script>"))
        sf.save(state, self.health)

    def main(self, *extra, send=None):
        sent = []

        def fake(subject, body, user, to, password, body_text=None, digest_id=None):
            sent.append((body, body_text))

        with mock.patch.object(rd, "send", send or fake), \
             mock.patch.object(sys, "argv", ["x", "--salud", self.health, *extra]), \
             mock.patch("builtins.print"):
            self.assertEqual(rd.main(), 0)
        return sent

    def read(self):
        with open(self.health, "rb") as f:
            return f.read()

    def test_con_aviso_html_escapado_y_texto(self):
        self.down()
        (body, text), = self.main()
        self.assertIn("Fuentes con problemas", body)
        self.assertIn("Fuente &lt;mala&gt; &amp; co", body)
        self.assertIn("boom &lt;script&gt;", body)
        self.assertNotIn("<script>", body)
        self.assertIn("Fuentes con problemas:\n- Fuente <mala> & co: no da entradas", text)
        # enviado: queda marcado y no se repite al día siguiente
        self.assertEqual(sf.alerts(sf.load(self.health)), [])
        (body, text), = self.main()
        self.assertNotIn("Fuentes con problemas", body + text)

    def test_si_el_correo_no_sale_no_se_marca(self):
        self.down()
        before = self.read()

        def boom(*a, **k):
            raise OSError("sin red")

        with self.assertRaises(OSError):
            self.main(send=boom)
        self.assertEqual(self.read(), before)

    def test_preview_no_guarda_estado(self):
        self.down()
        before = self.read()
        out = os.path.join(self.dir, "p.html")
        self.assertEqual(self.main("--preview", out), [])
        with open(out, encoding="utf-8") as f:
            self.assertIn("Fuentes con problemas", f.read())
        self.assertEqual(self.read(), before)

    def test_sin_avisos_no_hay_seccion_ni_se_crea_el_estado(self):
        (body, text), = self.main()
        self.assertNotIn("Fuentes con problemas", body + text)
        self.assertFalse(os.path.exists(self.health))

    def test_estado_roto_o_fallo_interno_no_impiden_el_correo(self):
        with open(self.health, "w", encoding="utf-8") as f:
            f.write("{ roto")
        self.assertEqual(len(self.main()), 1)
        with mock.patch.object(sf, "alerts", side_effect=RuntimeError("fallo")):
            self.assertEqual(len(self.main()), 1)
        self.down()
        with mock.patch.object(sf, "save", side_effect=OSError("disco")):
            self.assertEqual(len(self.main()), 1)

    def test_la_seccion_no_cambia_el_lector_de_respuestas(self):
        state, now = down_state("Fuente 3 (publica todas)")
        cand = {"id": "u1", "title": "Uno", "source": "S", "url": "https://x/1", "date": "2026-11-14",
                "reason": "motivo", "score": None, "publish": {}}
        text = rd.render_text([], [cand, cand, cand], "CB-20261114-abcdef", "14-11-2026", sf.alerts(state, now))
        quoted = "\n".join("> " + line for line in text.split("\n"))
        reply = cu.parse_reply("publica 2\n\nEl lun, 1 dic 2026, CabraSpace escribió:\n" + quoted, 3)
        self.assertEqual((reply.action, reply.numbers), ("publish", [2]))


if __name__ == "__main__":
    unittest.main()
