"""Correo cuando algo de AstroWeather falla, empeora o se arregla.

Lee lo que el programa publica en su repo de datos (público) y compara con lo ya avisado, guardado en
tools/avisos_astroweather_estado.json. Vive aquí y no en el programa a propósito: así también avisa si el
programa se para, y la contraseña de Gmail ya está en este repo.

Uso:
  python tools/avisos_astroweather.py                  # envía si hay algo que contar y guarda el estado
  python tools/avisos_astroweather.py --preview f.html # solo escribe el correo que saldría; no envía ni guarda

Reglas:
  - Sale un correo si aparece un fallo, si uno pasa de aviso a rojo o si uno se arregla. Que cambie el texto
    del motivo no cuenta: lleva horas y cifras que se mueven solas.
  - Un fallo tiene que durar para contarse (WAIT_H) y faltar RESOLVED_H horas para darse por arreglado, porque
    hay sensores que van y vienen cada día. Lo que no parpadea se cuenta en el acto (AT_ONCE).
  - Con algo en rojo sin arreglar, un recordatorio cada REMINDER_DAYS días.
  - El estado se guarda DESPUÉS de enviar: si el correo no sale, la pasada siguiente lo reintenta.

Los registros de Actions de este repo son públicos: aquí se imprimen cuentas, nunca direcciones ni el texto.
"""
import html
import json
import os
import re
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import resumen_diario as rd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE_FILE = os.path.join(ROOT, "tools", "avisos_astroweather_estado.json")
ADDRESS_FILE = os.path.join(ROOT, ".github", "workflows", "resumen_diario.yml")
DATA = "https://raw.githubusercontent.com/Ninocabra/CabraSpace-AstroWeather-Data/main/"
PAGE = "https://cabraspace.com/astroforecast.html"

# El programa corre cada 30 min y `ahora.json` cambia en cada pasada. El reloj de fuera ha dejado huecos de
# hasta 2 h sin que hubiera nada roto; más de 3 es que está parado.
STOPPED_H = 3
# Ensayado con las 746 versiones de `marcador.json` del 26-10 al 23-12-2026: sin esperas y con 24 h para darlo por
# arreglado habrían salido 57 correos en 58 días, casi todos de la cámara y el fotómetro yendo y viniendo; con
# estas, 14, y los cortes de verdad (el del 22-11) siguen saliendo.
WAIT_H = {"aviso": 72, "rojo": 6}
RESOLVED_H = 72
# Las fuentes ya traen su espera de origen (tres periodos sin dato nuevo) y el resto no son lecturas.
AT_ONCE = ("fuente:", "clave:", "examen", "parado", "sin_comprobar", "informe", "general")
REMINDER_DAYS = 7
LEVELS = ("ok", "aviso", "rojo")
OK = {"nivel": "ok"}
RED = "#a63d2f"

SENSORS = {"techo": "Techo de AstroCamp", "cloudwatcher": "CloudWatcher (detector de nubes)",
           "estacion": "Estación meteorológica de AstroCamp", "fotometro": "Fotómetro (brillo del cielo)",
           "allsky": "Cámara de todo el cielo"}
# Un trabajo puede traer varias fuentes, y cada una se cuenta aparte: que una lleve días callada no puede
# tapar que hoy se calle otra. Las que comparten título salen juntas en una línea del correo.
FEEDS = {"ecmwf": "Modelo europeo (ECMWF)", "ecmwf_025": "Modelo europeo, malla de 25 km",
         "icon": "Modelo alemán (ICON)", "gfs": "Modelo estadounidense (GFS)", "meteofrance": "Modelo francés",
         "aerosol": "Polvo y aerosoles (CAMS)", "aerosol_especies": "Aerosoles por especies (CAMS)"}
JOBS = {"polvo": "Sensor de polvo de AstroCamp", "aemet": "AEMET, resumen diario",
        "aemet_horario": "AEMET, datos por horas", "ensemble": "Previsión europea por conjuntos (EPS)",
        "weathernext": "WeatherNext (Google)", "forecast": "Modelos de previsión",
        "prediccion": "Nuestra previsión", "publicar": "Previsión de la noche que pinta la web",
        "sombra": "Fórmula nueva en pruebas"}
PARTS = {"nota": "Acierto de la previsión", "sensores": "Sensores", "fuentes": "Fuentes de datos",
         "credenciales": "Claves", "allsky_corte": "Cámara de todo el cielo, corte nocturno",
         "curva_techo": "Curva del techo", "formulas": "Comparación de fórmulas"}


# --- qué falla ahora ---------------------------------------------------------------------------------------

def _level(block):
    """Nivel de un trozo del informe. Uno que no se entiende cuenta como aviso: callarlo sería lo peor."""
    level = block.get("nivel", "ok") if isinstance(block, dict) else "aviso"
    return level if level in LEVELS else "aviso"


def _health_problems(health):
    found = {}

    def add(key, title, block):
        level = _level(block)
        if level == "ok":
            return
        reason = str((block if isinstance(block, dict) else {}).get("motivo") or "sin explicación")
        found[key] = {"nivel": level, "titulo": title, "motivo": reason}

    for name, part in health.items():
        if not isinstance(part, dict):
            continue
        title = PARTS.get(name, name)
        before = len(found)
        if name == "sensores" and "nivel" not in part:
            for sensor, block in part.items():
                add(f"sensor:{sensor}", SENSORS.get(sensor, sensor), block)
            continue
        if name == "fuentes":
            for source, block in (part.get("calladas") or {}).items():
                job = (block.get("trabajo") if isinstance(block, dict) else None) or source
                add(f"fuente:{source}", FEEDS.get(source) or JOBS.get(job, source), block)
        elif name == "credenciales":
            for secret, block in (part.get("claves") or {}).items():
                add(f"clave:{secret}", f"Clave de {secret.split('_')[0]}", block)
        elif name == "formulas":        # el examen y el resto se calculan aparte: pueden fallar los dos
            add("examen", "Examen de las fórmulas", part.get("examen", OK))
            add(name, title, part)
            continue
        if len(found) == before:        # el trozo entero está mal y ninguna de sus piezas lo explica
            add(name, title, part)
    if not found:                       # el nivel general manda: si dice que algo falla, algo se cuenta
        add("general", "Salud general", {"nivel": _level(health), "motivo": "el informe no dice qué falla"})
    return found


def problems(ahora, marcador, noche, now):
    """{clave: {nivel, titulo, motivo}} con todo lo que falla ahora mismo."""
    found = {}
    health = marcador.get("salud") if isinstance(marcador, dict) else None
    if isinstance(health, dict) and "nivel" in health:
        found.update(_health_problems(health))
    else:
        found["informe"] = {"nivel": "rojo", "titulo": "Informe de salud",
                            "motivo": "el programa no publica un informe que se pueda leer"}
    try:
        read = datetime.fromisoformat(ahora["leido_utc"])
        hours = (now - read).total_seconds() / 3600
        stopped = f"no publica nada desde el {read:%d-%m-%Y %H:%M} UTC" if hours > STOPPED_H else None
    except (KeyError, TypeError, ValueError):
        stopped = "la última publicación no lleva una hora que se pueda leer"
    if stopped:
        found["parado"] = {"nivel": "rojo", "titulo": "El programa está parado", "motivo": stopped}
    blind = []
    for night in (noche.get("noches") or []) if isinstance(noche, dict) else []:
        hours = night.get("horas") or []
        count = sum(h.get("seguro_para_abrir", True) is None for h in hours)
        if count:
            blind.append(f"noche del {night.get('noche')}: {count} de {len(hours)} horas")
    if blind:
        found["sin_comprobar"] = {"nivel": "aviso", "titulo": "Horas sin comprobar si es seguro abrir",
                                  "motivo": "falta algún dato de viento, lluvia o tormenta; " + "; ".join(blind)}
    return found


# --- qué hay que contar --------------------------------------------------------------------------------------

def _stamp(now):
    return now.isoformat(timespec="seconds")


def _when(text):
    try:
        when = datetime.fromisoformat(text)
        return when if when.tzinfo else when.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def load_state(path=None):
    """Lo ya avisado. Sin fichero, o ilegible, se empieza de cero: se avisa de más, nunca de menos."""
    try:
        with open(path or STATE_FILE, encoding="utf-8") as f:
            raw = json.load(f)
        items = {k: {"avisado": v["avisado"], "desde": v["desde"], "titulo": str(v["titulo"]),
                     "rojo_desde": v.get("rojo_desde"), "ausente_desde": v.get("ausente_desde")}
                 for k, v in raw["incidencias"].items() if v["avisado"] in (None, *LEVELS) and _when(v["desde"])}
        return {"version": 1, "ultimo_correo": raw.get("ultimo_correo"), "incidencias": items}
    except FileNotFoundError:
        pass
    except Exception as e:
        print(f"AVISO: estado ilegible ({type(e).__name__}); se empieza de cero.")
    return {"version": 1, "ultimo_correo": None, "incidencias": {}}


def save_state(state, path=None):
    """Escritura atómica: o queda el fichero nuevo entero o se conserva el anterior."""
    path = path or STATE_FILE
    with open(path + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        json.dump(state, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")
    os.replace(path + ".tmp", path)


def _lasted(since, now, key, level):
    wait = 0 if key.startswith(AT_ONCE) else WAIT_H[level]
    since = _when(since)
    return since is not None and now - since >= timedelta(hours=wait)


def step(state, current, now):
    """(estado nuevo, noticias). No toca el estado recibido. `noticias` trae las claves nuevas, las que han
    empeorado y los títulos arreglados, y si toca recordatorio; todo vacío quiere decir que no hay correo."""
    items = {k: dict(v) for k, v in state["incidencias"].items()}
    news = {"nuevas": [], "peores": [], "arregladas": [], "recordatorio": False}
    for key, problem in current.items():
        level = problem["nivel"]
        item = items.setdefault(key, {"avisado": None, "desde": _stamp(now), "titulo": problem["titulo"],
                                      "rojo_desde": None, "ausente_desde": None})
        item["ausente_desde"] = None
        item["rojo_desde"] = (item["rojo_desde"] or _stamp(now)) if level == "rojo" else None
        if item["avisado"] != "rojo" and _lasted(item["rojo_desde"], now, key, "rojo"):
            news["peores" if item["avisado"] else "nuevas"].append(key)
            item["avisado"] = "rojo"
        elif item["avisado"] is None and _lasted(item["desde"], now, key, "aviso"):
            news["nuevas"].append(key)
            item["avisado"] = level
    for key in [k for k in items if k not in current]:
        gone = _when(items[key]["ausente_desde"])
        if items[key]["avisado"] is None:       # se fue antes de durar lo bastante: como si no hubiera estado
            del items[key]
        elif gone is None:
            items[key].update(ausente_desde=_stamp(now), rojo_desde=None)
        elif now - gone >= timedelta(hours=RESOLVED_H):
            title = items.pop(key)["titulo"]
            if title not in news["arregladas"]:
                news["arregladas"].append(title)
    last = _when(state.get("ultimo_correo"))
    news["recordatorio"] = (any(p["nivel"] == "rojo" and items[k]["avisado"] for k, p in current.items())
                            and last is not None and now - last >= timedelta(days=REMINDER_DAYS))
    return {"version": 1, "ultimo_correo": state.get("ultimo_correo"), "incidencias": items}, news


def told(state, current):
    """De lo que falla ahora, lo que ya se ha contado o se cuenta en este correo: lo demás aún está en espera."""
    return {k: p for k, p in current.items() if state["incidencias"][k]["avisado"]}


def something_to_tell(news):
    return any(news.values())


# --- el correo -------------------------------------------------------------------------------------------------

def _count(n, one, many):
    return f"{n} {one if n == 1 else many}"


def subject(news, current):
    fresh, pending = _groups(news, current)
    if fresh:
        return f"AstroWeather · {fresh[0]['titulo'] if len(fresh) == 1 else f'{len(fresh)} fallos nuevos'}"
    if news["arregladas"]:
        head = (f"arreglado: {news['arregladas'][0]}" if len(news["arregladas"]) == 1
                else f"{len(news['arregladas'])} fallos arreglados")
        return f"AstroWeather · {head}"
    return f"AstroWeather · {_count(len(pending), 'fallo sigue', 'fallos siguen')} sin arreglar"


def _groups(news, current):
    """(lo nuevo o peor, lo que sigue), del más grave al menos. Las tres estaciones de AEMET son una línea."""
    fresh = news["nuevas"] + news["peores"]
    parts = ({}, {})
    for key in sorted(current, key=lambda k: (-LEVELS.index(current[k]["nivel"]), current[k]["titulo"], k)):
        problem = current[key]
        line = parts[key not in fresh].setdefault((problem["nivel"], problem["titulo"]), {**problem, "veces": 0})
        line["veces"] += 1
    return [list(part.values()) for part in parts]


def _line(problem):
    many = f" (y {problem['veces'] - 1} más del mismo origen)" if problem["veces"] > 1 else ""
    return problem["motivo"] + many


def render_text(news, current):
    out = []
    for title, group in zip(("NUEVO O PEOR", "SIGUE PENDIENTE"), _groups(news, current)):
        if group:
            out += [title] + [f"- [{p['nivel']}] {p['titulo']}: {_line(p)}" for p in group] + [""]
    if news["arregladas"]:
        out += ["ARREGLADO"] + [f"- {t}" for t in news["arregladas"]] + [""]
    if not current:
        out += ["No queda ningún fallo.", ""]
    return "\n".join(out + [PAGE])


def render_html(news, current):
    e = html.escape
    font = "Arial,sans-serif"

    def heading(text):
        return (f'<h2 style="font:bold 13px {font};letter-spacing:.12em;text-transform:uppercase;color:{rd.GOLD};'
                f'border-bottom:1px solid {rd.LINE};padding-bottom:6px;margin:26px 0 10px">{e(text)}</h2>')

    def row(problem):
        colour = RED if problem["nivel"] == "rojo" else rd.GOLD
        return (f'<div style="border-left:4px solid {colour};padding:2px 0 2px 12px;margin:0 0 14px">'
                f'<div style="font-size:17px">{e(problem["titulo"])}'
                f'<span style="font:bold 11px {font};color:{colour};margin-left:8px">'
                f'{"ROJO" if problem["nivel"] == "rojo" else "AVISO"}</span></div>'
                f'<div style="font:14px/1.45 {font};color:#3d3830">{e(_line(problem))}</div></div>')

    fresh, pending = _groups(news, current)
    title = subject(news, current).split(" · ", 1)[1]
    parts = [f'<div style="background:{rd.PAPER};padding:24px 12px;font-family:Georgia,serif;color:{rd.INK}">'
             f'<div style="max-width:640px;margin:0 auto">'
             f'<div style="font:12px/1 {font};letter-spacing:.18em;color:{rd.GOLD};text-transform:uppercase">'
             f'CabraSpace · AstroWeather</div>'
             f'<h1 style="font-weight:normal;font-size:24px;margin:8px 0 4px">{e(title[:1].upper() + title[1:])}</h1>']
    for title, group in (("Nuevo o peor", fresh), ("Sigue pendiente", pending)):
        if group:
            parts.append(heading(title) + "".join(map(row, group)))
    if news["arregladas"]:
        parts.append(heading("Arreglado") + "".join(
            f'<div style="font:14px/1.6 {font};color:#3d3830">{e(t)}</div>' for t in news["arregladas"]))
    if not current:
        parts.append(f'<div style="font:14px {font};color:#3d3830;margin-top:20px">No queda ningún fallo.</div>')
    parts.append(f'<div style="font:12px/1.5 {font};color:{rd.MUTED};border-top:1px solid {rd.LINE};margin-top:28px;'
                 f'padding-top:12px">Sale solo cuando algo cambia, y cada {REMINDER_DAYS} días si queda algo en rojo. '
                 f'<a href="{PAGE}" style="color:{rd.GOLD}">Ver la página</a></div></div></div>')
    return "".join(parts)


# --- la pasada -------------------------------------------------------------------------------------------------

def fetch(name, tries=3, wait=10):
    """Un JSON publicado. Si no se puede descargar, la pasada falla: GitHub avisa de los workflows en rojo."""
    for attempt in range(1, tries + 1):
        try:
            request = urllib.request.Request(DATA + name, headers={"User-Agent": "cabraspace-avisos"})
            with urllib.request.urlopen(request, timeout=30) as answer:
                return json.loads(answer.read().decode("utf-8"))
        except Exception as error:
            if attempt == tries:
                raise RuntimeError(f"no se pudo leer {name}: {type(error).__name__}") from None
            time.sleep(wait)


def address():
    """La misma cuenta que el resumen diario, leída de su workflow: un solo sitio que cambiar, y pasada por
    `env` GitHub la escribiría en el registro."""
    with open(ADDRESS_FILE, encoding="utf-8") as f:
        text = f.read()
    user, to = (re.search(rf"^\s*{name}:\s*(\S+@\S+)\s*$", text, re.M) for name in ("RESUMEN_USER", "RESUMEN_TO"))
    if not user:
        raise RuntimeError("no encuentro RESUMEN_USER en resumen_diario.yml")
    return user.group(1), (to or user).group(1)


def main(argv=None, now=None):
    argv = sys.argv[1:] if argv is None else argv
    now = now or datetime.now(timezone.utc)
    current = problems(fetch("ahora.json"), fetch("marcador.json"), fetch("noche.json"), now)
    state = load_state()
    new_state, news = step(state, current, now)
    listed = told(new_state, current)
    print(f"{len(current)} fallos ahora, {len(current) - len(listed)} en espera · "
          f"{len(news['nuevas'])} nuevos, {len(news['peores'])} peores, "
          f"{len(news['arregladas'])} arreglados · recordatorio: {'sí' if news['recordatorio'] else 'no'}")
    if "--preview" in argv:
        path = argv[argv.index("--preview") + 1]
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"<!doctype html><meta charset='utf-8'><title>{html.escape(subject(news, listed))}</title>"
                    + render_html(news, listed))
        print("Vista previa escrita; no se envía ni se guarda nada.")
        return 0
    if something_to_tell(news):
        password = os.environ.get("GMAIL_APP_PASSWORD", "").strip()
        if not password:
            print("ERROR: falta GMAIL_APP_PASSWORD; no se envía.")
            return 1
        user, to = address()
        try:
            rd.send(subject(news, listed), render_html(news, listed), user, to, password, render_text(news, listed),
                    sender="CabraSpace AstroWeather")
        except Exception as e:      # sin traza: la de un destinatario rechazado lleva su dirección
            print(f"ERROR: el correo no ha salido ({type(e).__name__}); se reintenta en la próxima pasada.")
            return 1
        new_state["ultimo_correo"] = _stamp(now)
        print("Correo enviado.")
    if new_state != state:
        save_state(new_state)
    return 0


if __name__ == "__main__":
    sys.exit(main())
