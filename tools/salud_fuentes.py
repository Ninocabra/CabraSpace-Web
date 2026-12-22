"""Salud de las fuentes de noticias: avisa cuando una deja de dar entradas. Sin red.

Cada pasada del scraper llama a update() con lo que ha devuelto cada fuente; el resumen diario llama a
alerts() y, SOLO si el correo ha salido, a mark_sent(). El estado vive en tools/salud_fuentes_estado.json
(lo guardan en el repo los workflows).

  state = update(load(), [(nombre, nº de entradas, es_oficial, error o None), ...])
  save(state)

Reglas:
  - Cae una fuente que lleva >= MIN_DAYS días Y >= MIN_RUNS pasadas seguidas sin dar entradas. Las dos
    condiciones: YouTube devuelve 503 sueltos (3-4 de cada 40 pasadas) y eso no debe avisar.
  - Un aviso por caída, un único recordatorio REMINDER_DAYS días después, y un «recuperada» (una vez).
  - Una fuente que ya no está en los resultados (retirada de la configuración) desaparece del estado.
"""
import os
import json
from datetime import datetime, timedelta, timezone

STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "salud_fuentes_estado.json")
MIN_DAYS = 3
MIN_RUNS = 8
REMINDER_DAYS = 14
MAX_ERROR_LEN = 200


def _now(now):
    now = now or datetime.now(timezone.utc)
    return now if now.tzinfo else now.replace(tzinfo=timezone.utc)


def _parse(stamp):
    """Fecha ISO -> datetime con zona, o None si falta o está rota."""
    try:
        return _now(datetime.fromisoformat(stamp))
    except (TypeError, ValueError):
        return None


def _stamp(when):
    return when.isoformat(timespec="seconds")


def _entry(raw):
    """Entrada de una fuente con todos sus campos y tipos sanos, venga lo que venga del fichero."""
    raw = raw if isinstance(raw, dict) else {}
    clean = {k: (raw.get(k) if _parse(raw.get(k)) else None)
             for k in ("first_seen", "last_ok", "fail_since", "alerted_at", "reminded_at")}
    count = raw.get("fail_count")
    clean["fail_count"] = count if isinstance(count, int) and count > 0 else 0
    clean["official"] = bool(raw.get("official"))
    error = raw.get("last_error")
    clean["last_error"] = error if isinstance(error, str) else None
    rec = raw.get("recovery")
    clean["recovery"] = ({"down_since": rec["down_since"], "at": rec["at"]}
                         if isinstance(rec, dict) and _parse(rec.get("down_since")) and _parse(rec.get("at"))
                         else None)
    return clean


def _clean(state):
    sources = state.get("sources") if isinstance(state, dict) else None
    sources = sources if isinstance(sources, dict) else {}
    return {"version": 1, "sources": {name: _entry(raw) for name, raw in sources.items()}}


def load(path=None):
    """Estado guardado. Ausente o roto -> estado vacío: nunca lanza."""
    path = path or STATE_FILE      # se mira al llamar: así una prueba puede poner otro fichero
    try:
        with open(path, encoding="utf-8") as f:
            return _clean(json.load(f))
    except FileNotFoundError:
        return _clean(None)
    except Exception as e:
        print(f"AVISO: estado de salud de fuentes ilegible ({type(e).__name__}); se empieza de cero.")
        return _clean(None)


def save(state, path=None):
    """Escritura atómica: o queda el fichero nuevo entero o se conserva el anterior."""
    path = path or STATE_FILE
    tmp = f"{path}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            json.dump(state, f, ensure_ascii=False, indent=1, sort_keys=True)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def _is_due(entry, now):
    since = _parse(entry["fail_since"])
    return bool(since) and entry["fail_count"] >= MIN_RUNS and now - since >= timedelta(days=MIN_DAYS)


def update(state, results, now=None, keep=None):
    """Aplica una pasada y devuelve el estado nuevo (no toca el recibido).
    results = [(nombre, nº de entradas, es_oficial, error o None), ...] con TODAS las fuentes configuradas.
    keep(nombre) -> True: fuente que esta pasada no se pudo consultar; se conserva como estaba, no se da por retirada.
    Una lista vacía no dice nada de la configuración (fallo al cargarla): el estado se deja como está."""
    now = _now(now)
    old = _clean(state)["sources"]
    if not results:
        return {"version": 1, "sources": old}

    merged = {}     # dos fuentes con el mismo nombre cuentan como una
    for name, count, official, error in results:
        prev = merged.get(name, (0, False, None))
        merged[name] = (prev[0] + count, prev[1] or bool(official), prev[2] or error)

    sources = {n: e for n, e in old.items() if keep and keep(n) and n not in merged}
    for name, (count, official, error) in merged.items():
        e = old.get(name) or _entry(None)
        e["first_seen"] = e["first_seen"] or _stamp(now)
        e["official"] = official
        if count > 0:
            if e["alerted_at"]:     # se avisó de la caída: queda pendiente decir que ha vuelto
                e["recovery"] = {"down_since": e["fail_since"] or e["alerted_at"], "at": _stamp(now)}
            e.update(last_ok=_stamp(now), fail_since=None, fail_count=0, last_error=None,
                     alerted_at=None, reminded_at=None)
        else:
            e["fail_since"] = e["fail_since"] or _stamp(now)
            e["fail_count"] += 1
            e["last_error"] = str(error)[:MAX_ERROR_LEN] if error else None
        sources[name] = e
    return {"version": 1, "sources": sources}


def alerts(state, now=None):
    """Avisos que aún no se han enviado. kind: «down», «reminder» o «recovered»."""
    now = _now(now)
    found = []
    for name, e in sorted(_clean(state)["sources"].items()):
        kind = None
        if _is_due(e, now):
            sent = _parse(e["alerted_at"])
            if not sent:
                kind = "down"
            elif not e["reminded_at"] and now - sent >= timedelta(days=REMINDER_DAYS):
                kind = "reminder"
        elif e["recovery"]:
            kind = "recovered"
        if not kind:
            continue
        since = e["recovery"]["down_since"] if kind == "recovered" else e["fail_since"]
        found.append({"name": name, "kind": kind, "since": since, "runs": e["fail_count"],
                      "official": e["official"], "error": e["last_error"], "last_ok": e["last_ok"]})
    return found


def mark_sent(state, sent, now=None):
    """Anota que los avisos `sent` (salida de alerts) han salido en un correo. Devuelve el estado nuevo."""
    now = _now(now)
    new = _clean(state)
    for alert in sent:
        e = new["sources"].get(alert["name"])
        if not e:
            continue
        if alert["kind"] == "down":
            e["alerted_at"] = _stamp(now)
            e["recovery"] = None    # la caída nueva sustituye a un «recuperada» que no llegó a salir
        elif alert["kind"] == "reminder":
            e["reminded_at"] = _stamp(now)
        elif alert["kind"] == "recovered":
            e["recovery"] = None
    return new


def describe(alert):
    """Frase en español (sin escapar) para el correo."""
    def day(stamp):
        when = _parse(stamp)
        return when.strftime("%d-%m-%Y") if when else "?"

    if alert["kind"] == "recovered":
        return f"{alert['name']}: recuperada, vuelve a dar entradas (fallaba desde el {day(alert['since'])})."
    lead = "sigue sin dar entradas" if alert["kind"] == "reminder" else "no da entradas"
    text = f"{alert['name']}: {lead} desde el {day(alert['since'])} ({alert['runs']} pasadas seguidas)"
    if not alert["last_ok"]:
        text += "; no ha respondido nunca"
    text += f". Último error: {alert['error']}" if alert["error"] else "."
    return text
