"""
The four ways a deep-sky plate can open («modo»), which ones an object admits, and which one is next.

Stdlib only: publish_from_inbox.py and check_relatos.py import it, and they must run without numpy.
Paths: `find(name)` receives the value written in the entry (bare name in a package, 'obs/<slug>/x' on the site)
and returns the absolute path, so the same checks serve for inbox/ and for obs/.
"""
import json
import os
import re

MODOS = ("grabado", "vuelo", "relato", "hoja")
QUE_ES = {
    "grabado": "1 · grabado: recibe un grabado y al bajar se desvela la foto; una vez desvelada, se queda.",
    "vuelo": "2 · vuelo: empieza en el cielo a simple vista y se acerca hasta la foto.",
    "relato": "5 · relato: la foto se queda quieta y cada frase señala su sitio.",
    "hoja": "6 · hoja: en pantalla ancha la lámina se abre entera, con foto, relato y notas a la vez.",
}
VENTANA = 8              # how many of the latest deep-sky plates count for the alternation
MARCAS = {"circulo": ("cx", "cy", "r"), "elipse": ("cx", "cy", "rx", "ry", "ang"), "linea": ("puntos",)}

# A sentence ends at . ! ? (or at the «[n].» of a call) and the next one starts with a capital or an opening sign.
# Initials («J. P. Phillips») and the usual abbreviations do not end a sentence.
_FIN = re.compile(r"(?<=[.!?…])\s+(?=[A-ZÁÉÍÓÚÑÜ¿¡«“])")
_ABREV = re.compile(r"(?:\b[A-ZÁÉÍÓÚÑ]|\b(?:et al|aprox|Dr|Dra|Sr|Sra|St|Fig|fig|Lám|Pl|vs|p\. ej|e\.g|i\.e))\.$")


def frases(parrafo):
    out = []
    for f in _FIN.split(parrafo.strip()):
        if out and _ABREV.search(out[-1]):
            out[-1] += " " + f
        else:
            out.append(f)
    return out


def relato_plano(story, lang):
    return " ".join(p.strip() for p in (story or {}).get(lang) or [])


def pasos_plano(pasos, lang):
    return " ".join((p.get(lang) or {}).get("p", "") for p in pasos or [])


def proponer_pasos(story):
    """First draft: one step per sentence, whole photo, no mark. If ES and EN do not split alike, one per paragraph."""
    es, en = (story or {}).get("es") or [], (story or {}).get("en") or []
    if not es or len(es) != len(en):
        return []
    pasos = []
    for a, b in zip(es, en):
        fa, fb = frases(a), frases(b)
        if len(fa) != len(fb) or " ".join(fa) != a.strip() or " ".join(fb) != b.strip():      # e.g. two spaces after a full stop
            fa, fb = [a.strip()], [b.strip()]
        for x, y in zip(fa, fb):
            pasos.append({"foco": [0.5, 0.5, 1], "es": {"t": "", "p": x}, "en": {"t": "", "p": y}})
    return pasos


def _num(v, lo, hi):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi


def errores_pasos(o, borrador=False):
    """Problems of o['pasos'] (empty list = right). The joined steps must BE the story, character by character.
    borrador: the titles may still be empty (the plate does not open in «relato» mode)."""
    pasos, e = o.get("pasos"), []
    if not isinstance(pasos, list) or not pasos:
        return ["no hay 'pasos'"]
    for i, p in enumerate(pasos, 1):
        if not isinstance(p, dict):
            e.append(f"paso {i}: no es un objeto")
            continue
        f = p.get("foco")
        if not (isinstance(f, list) and len(f) == 3 and _num(f[0], 0, 1) and _num(f[1], 0, 1) and _num(f[2], 1, 8)):
            e.append(f"paso {i}: 'foco' debe ser [x, y, zoom] con x, y de 0 a 1 y zoom de 1 a 8")
        for lang in ("es", "en"):
            d = p.get(lang)
            if not isinstance(d, dict) or not isinstance(d.get("p"), str) or not d["p"].strip():
                e.append(f"paso {i}: falta el texto en '{lang}'")
            elif not borrador and (not isinstance(d.get("t"), str) or not d["t"].strip()):
                e.append(f"paso {i}: falta el título en '{lang}'")
        m = p.get("marca")
        if m is not None:
            t = m.get("tipo") if isinstance(m, dict) else None
            extra = {"flechas"} if t == "linea" and isinstance(m.get("flechas"), bool) else set()      # an arrow at both ends
            if t not in MARCAS or set(m) - extra != {"tipo", *MARCAS[t]}:
                e.append(f"paso {i}: 'marca' debe ser {' o '.join(k + ' ' + str(list(v)) for k, v in MARCAS.items())}")
            elif t == "linea":
                pts = m["puntos"]
                if not (isinstance(pts, list) and len(pts) >= 2 and all(isinstance(q, list) and len(q) == 2 and all(_num(c, 0, 1) for c in q) for q in pts)):
                    e.append(f"paso {i}: 'puntos' debe tener dos o más [x, y] de 0 a 1")
            elif not all(_num(m[k], -180 if k == "ang" else 0, 180 if k == "ang" else 1) for k in MARCAS[t]):
                e.append(f"paso {i}: las medidas de 'marca' van de 0 a 1 (y 'ang' de -180 a 180)")
    if e:
        return e
    for lang in ("es", "en"):
        a, b = pasos_plano(pasos, lang), relato_plano(o.get("story"), lang)
        if a != b:
            k = next((j for j, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
            e.append(f"los pasos en '{lang}' no son el relato; se separan en el carácter {k}: "
                     f"pasos «…{a[max(0, k - 30):k + 30]}…», relato «…{b[max(0, k - 30):k + 30]}…»")
    return e


def errores_cielo(path):
    try:
        with open(path, encoding="utf-8") as f:
            c = json.load(f)
        (a, b), (d, e) = c["cd"]
        ok = c["v"] == 1 and len(c["centro"]) == 2 and abs(a * e - b * d) > 0 and c["w"] > 0 and c["h"] > 0
        ok = ok and len(c["crop"]) == 4 and len(c["estrellas"]) >= 20 and all(len(s) == 3 for s in c["estrellas"])
    except (OSError, ValueError, KeyError, TypeError) as ex:
        return [f"cielo.json no se puede leer ({ex.__class__.__name__})"]
    return [] if ok else ["cielo.json está incompleto"]


def admite(o, find):
    """{modo: None if the object admits it, else the reason why not}."""
    def hay(v):
        return isinstance(v, str) and v and os.path.isfile(find(v))
    m0 = next((m for m in o.get("media") or [] if isinstance(m, dict) and m.get("type") == "image"), {})
    story = o.get("story") or {}
    r = {}
    r["grabado"] = None if hay(o.get("grabado")) else "falta el grabado (grabado.webp)"
    if not hay(o.get("cielo")):
        r["vuelo"] = "falta la solución astrométrica (cielo.json)"
    else:
        r["vuelo"] = "; ".join(errores_cielo(find(o["cielo"]))) or None
    r["relato"] = "; ".join(errores_pasos(o)[:2]) or None
    r["hoja"] = None if hay(m0.get("full")) and relato_plano(story, "es") and relato_plano(story, "en") else \
        "faltan la foto entera (media[0].full) o el relato en los dos idiomas"
    return r


def recomendar(slug, publicadas, posibles):
    """Least used among the latest deep-sky plates, never the previous one if there is any other choice.
    `publicadas` in publication order. Ties: the one not used for longest, then the order of MODOS."""
    usados = [x.get("modo") for x in publicadas if x.get("kind") == "deep-sky" and x.get("slug") != slug and x.get("modo") in MODOS]
    ult = usados[-VENTANA:]
    cand = [m for m in MODOS if m in posibles]
    if len(cand) > 1 and ult and ult[-1] in cand:
        cand.remove(ult[-1])
    hace = lambda m: next((i for i, x in enumerate(reversed(usados)) if x == m), len(usados) + 1)
    return min(cand, key=lambda m: (ult.count(m), -hace(m), MODOS.index(m))) if cand else None


def pregunta(o, publicadas, find):
    """(text to show, admitted modes, recommended one)."""
    adm = admite(o, find)
    posibles = [m for m in MODOS if adm[m] is None]
    rec = recomendar(o.get("slug"), publicadas, posibles)
    usados = [f"{x['slug']} = {x['modo']}" for x in publicadas if x.get("kind") == "deep-sky" and x.get("modo") in MODOS and x.get("slug") != o.get("slug")][-4:]
    lines = [f"¿De cuál de las 4 maneras se sube «{(o.get('title') or {}).get('es') or o.get('slug')}»?"]
    for m in MODOS:
        lines.append("  " + QUE_ES[m] + ("" if adm[m] is None else f"\n      NO SE PUEDE TODAVÍA: {adm[m]}"))
    if usados:
        lines.append("  Las últimas: " + ", ".join(usados) + ".")
    lines.append(f"  Recomendada para alternar: {rec}." if rec else "  Ahora mismo no admite ninguna.")
    return "\n".join(lines), posibles, rec
