"""Pruebas de avisos_astroweather.py. Sin red y sin enviar nada.

  python tools/test_avisos_astroweather.py
"""
import contextlib
import copy
import io
import json
import os
import smtplib
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import avisos_astroweather as av

NOW = datetime(2026, 12, 23, 22, 0, tzinfo=timezone.utc)
EMPTY = {"version": 1, "ultimo_correo": None, "incidencias": {}}
OK = {"nivel": "ok", "motivo": "al dia"}


def health(**changes):
    parts = {"version": 2, "calculado_utc": "2026-12-23T21:32:48+00:00", "nota": dict(OK),
             "sensores": {"techo": dict(OK), "cloudwatcher": dict(OK)},
             "fuentes": {"nivel": "ok", "motivo": "todo al dia", "calladas": {}},
             "credenciales": {"nivel": "ok", "motivo": "-", "claves": {"AEMET_API_KEY": dict(OK)}},
             "allsky_corte": dict(OK), "curva_techo": dict(OK),
             "formulas": {"publicada": "vigente", "examen": dict(OK)}, "nivel": "ok"}
    parts.update(changes)
    levels = [p["nivel"] for p in walk(parts)]
    parts["nivel"] = max(levels, key=av.LEVELS.index)
    return parts


def walk(x):
    for v in x.values():
        if isinstance(v, dict):
            if "nivel" in v:
                yield v
            yield from walk(v)


def silent(job, level="aviso", reason="sin dato nuevo"):
    return {"nivel": level, "motivo": reason, "de": "fuente", "trabajo": job}


def look(report=None, read="2026-12-23T21:31:36+00:00", noche=None, now=NOW):
    return av.problems({"leido_utc": read}, {"salud": report or health()}, noche or {"noches": []}, now)


def one(level="aviso", title="X"):
    return {"k": {"nivel": level, "titulo": title, "motivo": "m"}}


def after(state, current, hours):
    return av.step(state, current, NOW + timedelta(hours=hours))


class ProblemTests(unittest.TestCase):
    def test_todo_bien_no_da_nada(self):
        self.assertEqual(look(), {})

    def test_un_sensor_en_rojo(self):
        found = look(health(sensores={"techo": dict(OK), "cloudwatcher": {"nivel": "rojo", "motivo": "0 lecturas"}}))
        self.assertEqual(list(found), ["sensor:cloudwatcher"])
        self.assertEqual(found["sensor:cloudwatcher"]["nivel"], "rojo")
        self.assertIn("CloudWatcher", found["sensor:cloudwatcher"]["titulo"])

    def test_cada_fuente_callada_se_cuenta_aparte_con_su_motivo(self):
        """`forecast` trae cinco modelos: que uno lleve días callado no puede tapar que hoy se calle otro."""
        calladas = {"meteofrance": silent("forecast", "aviso", "A"), "ecmwf": silent("forecast", "rojo", "B"),
                    "publicar": silent("publicar", "rojo", "C"), "nueva": silent("otro", "aviso", "D")}
        found = look(health(fuentes={"nivel": "rojo", "motivo": "4", "calladas": calladas}))
        self.assertEqual({k: (p["nivel"], p["titulo"], p["motivo"]) for k, p in found.items()}, {
            "fuente:meteofrance": ("aviso", "Modelo francés", "A"),
            "fuente:ecmwf": ("rojo", "Modelo europeo (ECMWF)", "B"),
            "fuente:publicar": ("rojo", "Previsión de la noche que pinta la web", "C"),
            "fuente:nueva": ("aviso", "nueva", "D")})
        first = {k: found[k] for k in ("fuente:meteofrance",)}
        state, _ = av.step(EMPTY, first, NOW)
        self.assertEqual(av.step(state, found, NOW)[1]["nuevas"], ["fuente:ecmwf", "fuente:publicar", "fuente:nueva"])

    def test_una_clave_caducada(self):
        claves = {"AEMET_API_KEY": {"nivel": "rojo", "motivo": "caduco"}}
        found = look(health(credenciales={"nivel": "rojo", "motivo": "-", "claves": claves}))
        self.assertEqual(found["clave:AEMET_API_KEY"]["titulo"], "Clave de AEMET")

    def test_un_trozo_que_no_se_pudo_calcular_no_se_calla(self):
        broken = {"nivel": "aviso", "motivo": "no se pudo calcular: ValueError"}
        for part in ("nota", "sensores", "fuentes", "credenciales", "allsky_corte", "curva_techo"):
            self.assertEqual(list(look(health(**{part: dict(broken)}))), [part], part)
        self.assertEqual(list(look(health(formulas={"publicada": "x", "examen": dict(broken)}))), ["examen"])
        self.assertEqual(list(look(health(formulas={**broken, "examen": dict(OK)}))), ["formulas"])
        self.assertEqual(list(look(health(formulas={**broken, "examen": dict(broken)}))), ["examen", "formulas"])
        self.assertEqual(list(look(health(formulas={"publicada": "x"}))), [])

    def test_un_trozo_nuevo_que_este_guion_no_conoce_tampoco(self):
        self.assertEqual(list(look(health(satelite={"nivel": "aviso", "motivo": "?"}))), ["satelite"])

    def test_un_nivel_general_malo_sin_explicacion_se_cuenta(self):
        report = health()
        report["nivel"] = "rojo"
        self.assertEqual(look(report)["general"]["nivel"], "rojo")

    def test_un_nivel_desconocido_cuenta_como_aviso(self):
        report = health(nota={"nivel": "critico", "motivo": "?"}) if "critico" in av.LEVELS else health()
        report["nota"] = {"nivel": "critico", "motivo": "?"}
        self.assertEqual(look(report)["nota"]["nivel"], "aviso")

    def test_sin_informe_de_salud(self):
        for marcador in ({}, {"salud": None}, [], {"salud": {"version": 2}}):
            found = av.problems({"leido_utc": "2026-12-23T21:31:36+00:00"}, marcador, {}, NOW)
            self.assertEqual(found["informe"]["nivel"], "rojo")

    def test_el_programa_parado(self):
        self.assertNotIn("parado", look(read="2026-12-23T19:00:00+00:00"))           # 3 h justas
        found = look(read="2026-12-23T18:59:00+00:00")
        self.assertEqual(found["parado"]["nivel"], "rojo")
        self.assertIn("23-12-2026 18:59 UTC", found["parado"]["motivo"])
        self.assertIn("parado", av.problems({}, {"salud": health()}, {}, NOW))
        self.assertIn("parado", look(read="2026-12-23T21:31:36"))                    # sin zona: no se adivina

    def test_horas_sin_comprobar(self):
        noche = {"noches": [{"noche": "2026-12-23", "horas": [{"seguro_para_abrir": s} for s in (True, None, False)]},
                            {"noche": "2026-12-24", "horas": [{"seguro_para_abrir": True}, {}]}]}
        found = look(noche=noche)
        self.assertEqual(list(found), ["sin_comprobar"])
        self.assertIn("noche del 2026-12-23: 1 de 3 horas", found["sin_comprobar"]["motivo"])
        self.assertNotIn("2026-12-24", found["sin_comprobar"]["motivo"])


class StepTests(unittest.TestCase):
    """Con una clave cualquiera ("k"), que lleva las esperas: 72 h en aviso, 6 h en rojo, 72 h para arreglarse."""

    def go(self, *passes, state=EMPTY, key="k"):
        """Pasadas (hora, nivel o None). Devuelve (estado, [(hora, qué se cuenta)])."""
        told = []
        for hours, level in passes:
            current = {key: one(level)["k"]} if level else {}
            state, news = after(state, current, hours)
            told += [(hours, kind) for kind in ("nuevas", "peores", "arregladas") if news[kind]]
        return state, told

    def test_un_aviso_se_cuenta_a_los_tres_dias_y_una_sola_vez(self):
        _, told = self.go(*((h, "aviso") for h in range(0, 400, 3)))
        self.assertEqual(told, [(72, "nuevas")])

    def test_un_rojo_a_las_seis_horas_y_una_sola_vez(self):
        _, told = self.go(*((h, "rojo") for h in range(0, 400, 3)))
        self.assertEqual(told, [(6, "nuevas")])

    def test_lo_que_no_parpadea_se_cuenta_en_el_acto(self):
        for key in ("clave:AEMET_API_KEY", "fuente:polvo", "examen", "parado", "sin_comprobar", "informe", "general"):
            for level in ("aviso", "rojo"):
                self.assertEqual(self.go((0, level), (3, level), key=key)[1], [(0, "nuevas")], (key, level))

    def test_un_parpadeo_diario_no_se_cuenta_nunca(self):
        """La cámara de todo el cielo, de octubre a diciembre: un día en aviso y otro bien."""
        passes = [(h, "aviso" if h // 24 % 2 == 0 else None) for h in range(0, 24 * 30, 3)]
        state, told = self.go(*passes)
        self.assertEqual((told, state["incidencias"]), ([], {}))

    def test_un_rojo_suelto_dentro_de_un_aviso_no_adelanta_el_correo(self):
        passes = [(h, "rojo" if h == 30 else "aviso") for h in range(0, 100, 3)]
        self.assertEqual(self.go(*passes)[1], [(72, "nuevas")])

    def test_empeorar_se_cuenta_y_mejorar_o_ir_y_venir_no(self):
        state, told = self.go(*((h, "aviso") for h in range(0, 75, 3)), *((h, "rojo") for h in range(75, 90, 3)))
        self.assertEqual(told, [(72, "nuevas"), (81, "peores")])
        _, told = self.go((90, "aviso"), *((h, "rojo") for h in range(93, 120, 3)), state=state)
        self.assertEqual(told, [])

    def test_empeorar_en_el_acto_lo_que_no_parpadea(self):
        self.assertEqual(self.go((0, "aviso"), (3, "rojo"), key="fuente:eps")[1], [(0, "nuevas"), (3, "peores")])

    def test_arreglado_tras_tres_dias_seguidos_sin_el(self):
        state, _ = self.go((0, "rojo"), (6, "rojo"))
        state, told = self.go(*((h, None) for h in range(9, 100, 3)), state=state)
        self.assertEqual((told, state["incidencias"]), ([(81, "arregladas")], {}))
        self.assertEqual(self.go((102, "rojo"), (108, "rojo"), state=state)[1], [(108, "nuevas")])

    def test_si_vuelve_antes_no_se_repite_y_la_cuenta_empieza_de_cero(self):
        state, _ = self.go((0, "rojo"), (6, "rojo"), (9, None), (78, "rojo"), (84, "rojo"), (87, None))
        self.assertEqual(self.go((156, None), state=state)[1], [])
        self.assertEqual(self.go((159, None), state=state)[1], [(159, "arregladas")])

    def test_que_cambie_el_motivo_no_avisa_ni_toca_el_estado(self):
        state, _ = self.go((0, "rojo"), (6, "rojo"))
        other = one("rojo")
        other["k"]["motivo"] = "otra cifra"
        again, news = after(state, other, 9)
        self.assertFalse(av.something_to_tell(news))
        self.assertEqual(again, state)

    def test_recordatorio_semanal_solo_con_algo_ya_contado_en_rojo(self):
        state, _ = self.go((0, "rojo"), (6, "rojo"))
        state["ultimo_correo"] = av._stamp(NOW)
        self.assertFalse(after(state, one("rojo"), 24 * 7 - 1)[1]["recordatorio"])
        self.assertTrue(after(state, one("rojo"), 24 * 7)[1]["recordatorio"])
        self.assertFalse(after(state, one("aviso"), 24 * 7)[1]["recordatorio"])
        waiting = {"otra": one("rojo")["k"]}
        self.assertFalse(after({**EMPTY, "ultimo_correo": av._stamp(NOW)}, waiting, 24 * 7)[1]["recordatorio"])

    def test_lo_que_espera_no_sale_en_el_correo_de_otro(self):
        current = {**one("aviso"), "parado": one("rojo")["k"]}
        state, news = after(EMPTY, current, 0)
        self.assertEqual((news["nuevas"], list(av.told(state, current))), (["parado"], ["parado"]))

    def test_no_toca_el_estado_que_recibe(self):
        state, _ = self.go((0, "aviso"))
        before = copy.deepcopy(state)
        after(state, one("rojo"), 3)
        after(state, {}, 3)
        self.assertEqual(state, before)
        self.assertEqual(EMPTY["incidencias"], {})


class MailTests(unittest.TestCase):
    def test_asunto_segun_lo_que_pasa(self):
        two = {**one("rojo", "A"), "z": one()["k"]}
        quiet = {"nuevas": [], "peores": [], "arregladas": ["Polvo"], "recordatorio": False}
        self.assertEqual(av.subject({**quiet, "nuevas": ["k"]}, one("rojo", "Clave de AEMET")),
                         "AstroWeather · Clave de AEMET")
        self.assertEqual(av.subject({**quiet, "nuevas": ["k"], "peores": ["z"]}, two), "AstroWeather · 2 fallos nuevos")
        self.assertEqual(av.subject(quiet, {}), "AstroWeather · arreglado: Polvo")
        reminder = {**quiet, "arregladas": [], "recordatorio": True}
        self.assertEqual(av.subject(reminder, two), "AstroWeather · 2 fallos siguen sin arreglar")

    def test_el_cuerpo_lo_cuenta_todo_y_escapa(self):
        old = {"nivel": "aviso", "titulo": "Vieja", "motivo": "m&m"}
        current = {**one("rojo", "A <b>"), "x": old, "y": {**old, "motivo": "otra"}, "z": {**old, "motivo": "otra"}}
        news = {"nuevas": ["k"], "peores": [], "arregladas": ["Polvo"], "recordatorio": False}
        page, text = av.render_html(news, current), av.render_text(news, current)
        self.assertIn("A &lt;b&gt;", page)
        self.assertNotIn("A <b>", page)
        self.assertIn("m&amp;m (y 2 más del mismo origen)", page)
        self.assertLess(page.index("Nuevo o peor"), page.index("Sigue pendiente"))
        self.assertEqual((page.count("Vieja"), text.count("Vieja")), (1, 1))
        self.assertEqual(av.subject({**news, "nuevas": ["x", "y", "z"]}, current), "AstroWeather · Vieja")
        for word in ("NUEVO O PEOR", "SIGUE PENDIENTE", "ARREGLADO", "Vieja", "Polvo"):
            self.assertIn(word, text)
        self.assertIn("No queda ningún fallo", av.render_text({**news, "nuevas": []}, {}))


class RunTests(unittest.TestCase):
    """La pasada entera, con la red y el correo de mentira."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = os.path.join(folder.name, "estado.json")
        silent_dust = {"a": silent("polvo", "rojo", "SECRETO-DEL-MOTIVO")}
        self.report = health(fuentes={"nivel": "rojo", "motivo": "1", "calladas": silent_dust})
        self.sent, self.log = [], io.StringIO()

    def go(self, hours=0, send=None, password="abcd efgh ijkl mnop", argv=()):
        now = NOW + timedelta(hours=hours)
        files = {"ahora.json": {"leido_utc": now.isoformat()}, "marcador.json": {"salud": self.report}, "noche.json": {}}
        with mock.patch.object(av, "STATE_FILE", self.path), mock.patch.object(av, "fetch", files.__getitem__), \
                mock.patch.object(av.rd, "send", send or (lambda *a, **k: self.sent.append((a, k)))), \
                mock.patch.dict(os.environ, {"GMAIL_APP_PASSWORD": password}), contextlib.redirect_stdout(self.log):
            return av.main(list(argv), now)

    def test_envia_una_vez_y_guarda(self):
        self.assertEqual([self.go(0), self.go(3), self.go(6)], [0, 0, 0])
        self.assertEqual(len(self.sent), 1)
        with open(self.path, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["ultimo_correo"], av._stamp(NOW))

    def test_sin_nada_que_contar_no_escribe_estado(self):
        self.report = health()
        self.assertEqual(self.go(), 0)
        self.assertEqual((self.sent, os.path.exists(self.path)), ([], False))

    def test_lo_que_espera_se_guarda_sin_enviar_y_sale_a_su_hora(self):
        self.report = health(nota={"nivel": "rojo", "motivo": "x"})
        self.go(0)
        self.assertEqual((self.sent, os.path.exists(self.path)), ([], True))
        self.go(3)
        self.assertEqual(self.sent, [])
        self.go(6)
        self.assertEqual([a[0] for a, _ in self.sent], ["AstroWeather · Acierto de la previsión"])

    def test_si_el_correo_no_sale_se_reintenta(self):
        def broken(*a, **k):
            raise smtplib.SMTPRecipientsRefused({"alguien@ejemplo.org": (550, b"no")})
        self.assertEqual(self.go(0, send=broken), 1)
        self.assertFalse(os.path.exists(self.path))
        self.assertNotIn("@", self.log.getvalue())
        self.assertEqual(self.go(0, password=""), 1)
        self.assertFalse(os.path.exists(self.path))
        self.go(3)
        self.assertEqual(len(self.sent), 1)

    def test_el_registro_publico_no_lleva_ni_direccion_ni_motivos(self):
        self.go()
        (args, kwargs) = self.sent[0]
        self.assertIn("@", args[2])
        self.assertEqual(kwargs["sender"], "CabraSpace AstroWeather")
        self.assertIn("SECRETO-DEL-MOTIVO", args[1])
        for word in ("@", "SECRETO-DEL-MOTIVO", "polvo", "abcd"):
            self.assertNotIn(word, self.log.getvalue())

    def test_la_vista_previa_ni_envia_ni_guarda(self):
        page = self.path + ".html"
        self.assertEqual(self.go(argv=("--preview", page)), 0)
        self.assertEqual((self.sent, os.path.exists(self.path), os.path.exists(page)), ([], False, True))

    def test_un_estado_roto_avisa_de_mas_y_no_de_menos(self):
        for broken in ("{", "[]", '{"incidencias": {"fuente:polvo": {"avisado": "raro"}}}'):
            with open(self.path, "w", encoding="utf-8") as f:
                f.write(broken)
            self.sent.clear()
            self.assertEqual(self.go(), 0)
            self.assertEqual(len(self.sent), 1, broken)

    def test_el_estado_guardado_se_lee_igual(self):
        state, _ = after(EMPTY, {"parado": one("rojo")["k"], "nota": one("rojo")["k"], "z": one()["k"]}, 0)
        state, _ = after(state, {"nota": one("rojo")["k"], "z": one()["k"]}, 3)
        self.assertEqual({k: v["avisado"] for k, v in state["incidencias"].items()},
                         {"parado": "rojo", "nota": None, "z": None})
        av.save_state(state, self.path)
        self.assertEqual(av.load_state(self.path), state)


class NetworkTests(unittest.TestCase):
    def test_un_rechazo_de_gmail_no_escribe_la_direccion_en_el_registro(self):
        for error in (smtplib.SMTPRecipientsRefused({"alguien@ejemplo.org": (550, b"5.1.1 no existe")}),
                      smtplib.SMTPSenderRefused(530, b"5.7.0 <alguien@ejemplo.org>", "alguien@ejemplo.org")):
            log, server = io.StringIO(), mock.MagicMock()
            server.return_value.__enter__.return_value.sendmail.side_effect = error
            with mock.patch.object(av.rd.smtplib, "SMTP", server), mock.patch("time.sleep"), \
                    contextlib.redirect_stdout(log), self.assertRaises(smtplib.SMTPException):
                av.rd.send("a", "b", "alguien@ejemplo.org", "alguien@ejemplo.org", "x" * 16)
            self.assertNotIn("alguien", log.getvalue())
            self.assertIn("5.", log.getvalue())             # la razón sí, que es la que sirve
            self.assertIn("<dirección>", log.getvalue())

    def test_sin_red_la_pasada_falla_a_la_tercera(self):
        with mock.patch.object(av.urllib.request, "urlopen", side_effect=OSError("x")) as net:
            with self.assertRaisesRegex(RuntimeError, "ahora.json: OSError"):
                av.fetch("ahora.json", wait=0)
        self.assertEqual(net.call_count, 3)

    def test_la_direccion_sale_del_workflow_del_resumen(self):
        user, to = av.address()
        self.assertRegex(user, r"^\S+@\S+$")
        self.assertRegex(to, r"^\S+@\S+$")


if __name__ == "__main__":
    unittest.main()
