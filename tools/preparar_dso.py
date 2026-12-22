"""
Prepara un objeto de cielo profundo para las cuatro maneras de abrir su lámina, de una vez.

    python tools/preparar_dso.py <slug | carpeta de inbox> [--original foto.tif] [--modo grabado|vuelo|relato|hoja]
                                 [--solo fotos,grabado,cielo,pasos] [--rehacer]

Con un slug trabaja sobre lo publicado (obs/<slug>/ y observaciones.json); con una carpeta, sobre un paquete que aún
está en inbox/ (su ficha.json). Escribe:
  fotos    con --original: full.jpg (2400 px), crop.jpg (1600x1200), thumb.jpg y original.jpg. El encuadre es el del crop.jpg
           que haya; si no hay, se centra en el objeto. Sin --original no toca las fotos que ya existen.
  grabado  grabado.webp, la máscara del grabado, con la trama de "ajustes": {"grabado": {…}} de la ficha (dso_grabado.py)
  cielo    cielo.json: dónde cae la foto en el cielo, resuelto con Gaia DR3 a partir de "coords"
  pasos    propuesta de "pasos" con el relato partido por frases, para poner a mano título, foco y marca
Lo que falla se dice y no impide lo demás. Al final dice qué maneras admite el objeto y cuál toca para alternar.
Sin --rehacer, los pasos que siguen casando con el relato se respetan. Necesita Pillow, numpy y scipy.
"""
import argparse
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "atlas3"))
import dso_modos  # noqa: E402

OBS_JSON = os.path.join(ROOT, "obs", "observaciones.json")
PARTES = ("fotos", "grabado", "cielo", "pasos")
FOTOS = ("full.jpg", "crop.jpg", "thumb.jpg", "original.jpg")


def dump(data):
    return json.dumps(data, ensure_ascii=False, indent=1) + "\n"


def escribir_json(path, data):
    with open(path + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        f.write(dump(data))
    os.replace(path + ".tmp", path)


class Objeto:
    """An entry and its folder, either published (paths 'obs/<slug>/x') or in a package (bare names)."""

    def __init__(self, o, carpeta, publicado):
        self.o, self.carpeta, self.publicado = o, carpeta, publicado
        self.foto_nueva = False          # the photos were remade in this run: a solution from before is no longer good

    def ruta(self, valor):
        return os.path.join(ROOT, valor) if self.publicado else os.path.join(self.carpeta, os.path.basename(valor))

    def valor(self, nombre):
        return f"obs/{self.o['slug']}/{nombre}" if self.publicado else nombre

    def anotar(self, nombre):
        """Adds the file to the list of the entry."""
        v = f"{self.o['slug']}/{nombre}" if self.publicado else nombre
        files = self.o.setdefault("files", [])
        if v not in files:
            files.append(v)

    def quitar(self, nombre):
        self.o["files"] = [f for f in self.o.get("files", []) if os.path.basename(f) != nombre]

    def foto(self):
        m = next((m for m in self.o.get("media") or [] if m.get("type") == "image"), None)
        if m is None:
            raise ValueError("la ficha no tiene ninguna foto en 'media'")
        return m


def leer(path):
    """The photo in memory and the file closed: on Windows an open file would keep the package from being moved."""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    with Image.open(path) as im:
        return im.convert("RGB")


def poner_tras(o, clave, valor, tras):
    """Sets o[clave]; if it is new, right after `tras`, so that the diff of the JSON stays readable."""
    if clave in o or tras not in o:
        o[clave] = valor
        return
    items = list(o.items())
    i = [k for k, _ in items].index(tras) + 1
    o.clear()
    o.update(items[:i] + [(clave, valor)] + items[i:])


def hacer_fotos(ob, original, log):
    import dso_fotos as F
    m = ob.foto()
    aj = ob.o.get("ajustes") or {}
    if not original:
        faltan = [k for k in ("src", "full") if not m.get(k) or not os.path.isfile(ob.ruta(m[k]))]
        if faltan:
            raise ValueError(f"faltan fotos ({', '.join('media[0].' + k for k in faltan)}); pásame la foto entera con --original")
        log("  fotos: sin --original, se quedan las que hay")
        return
    if not os.path.isfile(original):
        raise ValueError(f"no existe {original}")
    im = F.abrir(original)
    viejo = ob.ruta(m["src"]) if m.get("src") else None
    if aj.get("recorte"):
        rec = aj["recorte"]
        if rec[0] < 0 or rec[1] < 0 or rec[0] + rec[2] > im.width + 1 or rec[1] + rec[3] > im.height + 1:
            raise ValueError(f"'ajustes.recorte' {rec} se sale de la foto de {im.width}x{im.height}")
    elif viejo and os.path.isfile(viejo):
        rec, dif = F.buscar_recorte(im, leer(viejo))
        if dif > 6:
            raise ValueError(f"el recorte publicado no se encuentra dentro del original (diferencia media {dif:.1f} de 255): ¿es la misma foto?")
        log(f"  fotos: el recorte que había está en {rec} del original (diferencia media {dif:.2f} de 255)")
    else:
        rec = F.recorte_auto(im)
        log(f"  fotos: recorte propuesto {rec}; míralo, y si no convence cambia 'ajustes.recorte'")
    ob.foto_nueva = True
    pesos = F.escribir(original, ob.carpeta, rec)
    aj["recorte"] = rec
    poner_tras(ob.o, "ajustes", aj, "media")
    m["src"], m["full"] = ob.valor("crop.jpg"), ob.valor("full.jpg")
    if "original.jpg" in pesos:
        poner_tras(m, "orig", ob.valor("original.jpg"), "full")
    else:
        m.pop("orig", None)
        ob.quitar("original.jpg")
    ob.o["thumb"] = ob.valor("thumb.jpg")
    ob.o.setdefault("og", ob.valor("crop.jpg"))
    for n in pesos:
        ob.anotar(n)
    log("  fotos: " + ", ".join(f"{n} {b / 1024:.0f} KB" for n, b in pesos.items()))
    dicho = re.findall(r"(\d{3,5})\s*[x×]\s*(\d{3,5})", json.dumps([ob.o.get("facts"), ob.o.get("facts_display")], ensure_ascii=False))
    if any((int(a), int(b)) != im.size for a, b in dicho):
        log(f"  AVISO: la ficha anuncia un tamaño que no es el del original ({im.width} × {im.height} px)")


def hacer_grabado(ob, log):
    import dso_grabado as D
    aj = (ob.o.get("ajustes") or {}).get("grabado")
    ink = D.tinta(leer(ob.ruta(ob.foto()["src"])), aj)
    b = D.guardar(ink, os.path.join(ob.carpeta, "grabado.webp"))
    poner_tras(ob.o, "grabado", ob.valor("grabado.webp"), "media")
    ob.anotar("grabado.webp")
    log(f"  grabado: trama «{(aj or D.DEFECTO)['trama']}», {b / 1024:.0f} KB" + ("" if aj else " (trama por defecto: míralo y ajústala en 'ajustes.grabado')"))


def hacer_cielo(ob, log):
    import dso_cielo as C
    import dso_fotos as F
    path = os.path.join(ob.carpeta, "cielo.json")
    try:
        if not ob.o.get("coords"):
            raise C.SinSolucion("la ficha no tiene 'coords'")
        m = ob.foto()
        full = leer(ob.ruta(m["full"]))
        sol = C.resolver(full, *C.grados(ob.o["coords"]), log=log)
        rec = (ob.o.get("ajustes") or {}).get("recorte")
        if rec and m.get("orig"):
            k = full.width / leer(ob.ruta(m["orig"])).width
            crop = [v * k for v in rec]
        else:
            crop, dif = F.buscar_recorte(full, leer(ob.ruta(m["src"])))
            if dif > 6:
                raise C.SinSolucion("el recorte no se encuentra dentro de la foto entera")
        c = C.cielo_json(sol, crop)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(C.texto(c))
    except Exception as ex:
        if isinstance(ex, C.SinRed) and not ob.foto_nueva and ob.o.get("cielo"):
            raise C.SinRed(f"{ex}; se queda el cielo.json que había") from ex
        # an old solution must not survive a photo it no longer describes
        if os.path.isfile(path):
            os.remove(path)
        ob.o.pop("cielo", None)
        ob.quitar("cielo.json")
        raise
    poner_tras(ob.o, "cielo", ob.valor("cielo.json"), "grabado" if "grabado" in ob.o else "media")
    ob.anotar("cielo.json")
    log(f"  cielo: {len(c['estrellas'])} estrellas alrededor, {os.path.getsize(path) / 1024:.0f} KB")


def hacer_pasos(ob, rehacer, log):
    o = ob.o
    if o.get("pasos") and not rehacer and all(dso_modos.pasos_plano(o["pasos"], l) == dso_modos.relato_plano(o.get("story"), l) for l in ("es", "en")):
        log(f"  pasos: los {len(o['pasos'])} que hay siguen siendo el relato; no se tocan")
        return
    nuevos = dso_modos.proponer_pasos(o.get("story"))
    if not nuevos:
        raise ValueError("no hay relato ('story') en los dos idiomas con los mismos párrafos")
    if o.get("pasos"):
        log("  pasos: AVISO, los que había ya no casaban con el relato; se rehacen y se pierden sus títulos y marcas")
    o["pasos"] = nuevos
    log(f"  pasos: propuestos {len(nuevos)}; falta poner a mano título, foco y marca de cada uno")


def preparar(ob, original=None, partes=PARTES, rehacer=False, log=print):
    """Runs the parts asked for; returns {part: reason} of those that failed. The entry is changed in memory."""
    hacer = {"fotos": lambda: hacer_fotos(ob, original, log), "grabado": lambda: hacer_grabado(ob, log),
             "cielo": lambda: hacer_cielo(ob, log), "pasos": lambda: hacer_pasos(ob, rehacer, log)}
    fallos = {}
    for p in partes:
        try:
            hacer[p]()
        except Exception as ex:                    # each part on its own: said, and on with the next one
            fallos[p] = f"{ex}" if isinstance(ex, (ValueError, RuntimeError)) or ex.__class__.__name__ in ("SinSolucion", "SinRed") else f"{ex.__class__.__name__}: {ex}"
            log(f"  {p}: NO SE HA PODIDO: {fallos[p]}")
    return fallos


def abrir(que):
    """(Objeto, function that saves it, published plates)."""
    pub = json.load(open(OBS_JSON, encoding="utf-8"))
    ficha = os.path.join(que, "ficha.json")
    if os.path.isfile(ficha):
        o = json.load(open(ficha, encoding="utf-8"))
        return Objeto(o, os.path.abspath(que), False), lambda: escribir_json(ficha, o), pub
    o = next((x for x in pub if x["slug"] == que), None)
    if o is None:
        sys.exit(f"'{que}' no es un slug publicado ni una carpeta con ficha.json")
    return Objeto(o, os.path.join(ROOT, "obs", que), True), lambda: escribir_json(OBS_JSON, pub), pub


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("que", help="slug publicado o carpeta de inbox")
    ap.add_argument("--original", help="la foto a tamaño completo (TIFF, PNG o JPEG)")
    ap.add_argument("--modo", choices=dso_modos.MODOS)
    ap.add_argument("--solo", help="partes, separadas por comas: " + ",".join(PARTES))
    ap.add_argument("--rehacer", action="store_true", help="rehace también los pasos que ya estaban bien")
    a = ap.parse_args()
    partes = [p.strip() for p in a.solo.split(",")] if a.solo else list(PARTES)
    if set(partes) - set(PARTES):
        ap.error(f"--solo admite {','.join(PARTES)}")
    ob, guardar, pub = abrir(a.que)
    if ob.o.get("kind") != "deep-sky":
        sys.exit(f"'{ob.o.get('slug')}' no es de cielo profundo")
    print(ob.o["slug"])
    fallos = preparar(ob, a.original, partes, a.rehacer)
    adm = dso_modos.admite(ob.o, ob.ruta)
    mal_modo = a.modo and adm[a.modo]
    if a.modo and not mal_modo:
        poner_tras(ob.o, "modo", a.modo, "kind")
    guardar()
    if ob.publicado and ("fotos" in partes and a.original):
        subprocess.run([sys.executable, "-X", "utf8", os.path.join(ROOT, "tools", "miniaturas.py"), "--todas", "--solo", ob.o["slug"]], cwd=ROOT, check=False)
    print()
    if mal_modo:
        print(f"No se pone el modo «{a.modo}»: {mal_modo}")
    print(dso_modos.pregunta(ob.o, pub, ob.ruta)[0])
    print(f"  Modo puesto: {ob.o.get('modo') or 'NINGUNO (elígelo con --modo; sin él no se publica)'}")
    return 1 if fallos or mal_modo else 0


if __name__ == "__main__":
    sys.exit(main())
