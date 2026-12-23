"""
Publicador: lleva a la web los paquetes que los programas dejan en inbox/.

Un paquete es una carpeta  inbox/<slug>/  con:
  - ficha.json : UNA entrada con el mismo formato que obs/observaciones.json, pero
                 con los ficheros nombrados sin ruta ("curva.png", no "obs/<slug>/curva.png").
                 Opcional: "_publicador": {"reemplazar": true} para sustituir una
                 observación que ya está en la web (sin eso, un slug repetido se rechaza).
                 Cielo profundo: además "modo" (relato, vuelo u hoja), que elige Nino. Ver abajo.
  - los ficheros que nombra la ficha (imágenes, vídeo y, en un tránsito, curva.json: tools/atlas3/transitos.py).

Uso, desde la raíz del repo:
    python tools/publish_from_inbox.py              valida, copia, regenera y SE PARA
    python tools/publish_from_inbox.py --comprobar  solo valida; no toca nada
    python tools/publish_from_inbox.py --subir      commit + push de lo que dejó la pasada anterior

Qué hace con cada paquete:
  - válido     -> copia a obs/<slug>/, entra en observaciones.json, el paquete va a inbox/_publicados/
  - no válido  -> no toca la web; el paquete va a inbox/_rechazados/ con MOTIVO.txt
  - cielo profundo sin "modo", o con uno que no admite -> lo pregunta en la terminal; si no hay terminal, sale con código 3 y un
                   texto «PREGUNTAR A NINO: …». El paquete se queda en inbox/ (no es un rechazo) y los demás siguen su curso.
Antes de preguntar prepara lo que falte (cielo, pasos) con tools/preparar_dso.py. Al reemplazar una lámina con la MISMA foto
se conservan sus derivados, sus pasos y su modo; si la foto cambia, se rehacen. Si además cambia el encuadre, el foco y las marcas de
los pasos se quitan y el paquete espera a que se pongan de nuevo.
Después ejecuta los tres comandos de siempre (build_atlas, sync_nav, seo_inject), comprueba que
cada página nueva existe, y enseña qué ha cambiado. NUNCA sube solo: eso es --subir.
"""
import argparse
import datetime
import filecmp
import html
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from atlas3 import transitos  # noqa: E402  (validates curva.json, the data of a transit's light curve)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INBOX = os.path.join(ROOT, "inbox")
OBS_DIR = os.path.join(ROOT, "obs")
OBS_JSON = os.path.join(OBS_DIR, "observaciones.json")
sys.path.insert(0, os.path.join(ROOT, "tools", "atlas3"))
import dso_modos  # noqa: E402

PREGUNTAR = 3            # exit code: a package waits for Nino to choose its mode
BUILD = ["tools/build_atlas.py", "tools/sync_nav.py", "tools/seo_inject.py"]

KINDS = ("deep-sky", "transit", "eclipse")
MEDIA_TYPES = ("image", "plot", "video")
MAX_BYTES = {".jpg": 8e6, ".jpeg": 8e6, ".png": 8e6, ".webp": 8e6, ".mp4": 30e6, ".json": 1e6}
DATA_FILES = {"transit": ("curva.json",), "deep-sky": ("cielo.json",)}          # the only .json a package may bring, by kind; each one has its validator
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,60}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# Only these paths may change in a publication; --subir refuses anything else.
PUBLISHABLE = re.compile(r"^(obs/|[a-z0-9-]+\.html$|sitemap\.xml$|atlas/indice-(es|en)\.json$)")


# ---------------------------------------------------------------- validation
def bilingual(o, key, errors, required=True):
    v = o.get(key)
    if v is None and not required:
        return
    if not isinstance(v, dict) or not all(isinstance(v.get(l), str) and v.get(l).strip() for l in ("es", "en")):
        errors.append(f"'{key}' debe tener texto en 'es' y en 'en'")


def validate(pkg_dir, ficha, known_slugs, published=()):
    """Returns the list of problems (empty = valid). Never modifies anything."""
    e = []
    slug = ficha.get("slug")
    if not isinstance(slug, str) or not SLUG_RE.match(slug):
        e.append("'slug' falta o no es válido (minúsculas, cifras y guiones)")
    elif slug != os.path.basename(pkg_dir):
        e.append(f"la carpeta se llama '{os.path.basename(pkg_dir)}' pero el slug es '{slug}'")
    if ficha.get("kind") not in KINDS:
        e.append(f"'kind' debe ser uno de {KINDS}")
    if not isinstance(ficha.get("object"), str) or not ficha["object"].strip():
        e.append("falta 'object' (qué se observó)")
    d = ficha.get("date_iso")
    if not isinstance(d, str) or not DATE_RE.match(d):
        e.append("'date_iso' debe ser AAAA-MM-DD")
    else:
        try:
            datetime.date.fromisoformat(d)
        except ValueError:
            e.append(f"'date_iso' no es una fecha real: {d}")
    for k in ("title", "subtitle", "description"):
        bilingual(ficha, k, e)
    bilingual(ficha, "title_html", e, required=False)

    # Every fact with a value must say where it came from: that is what makes the page checkable.
    facts = ficha.get("facts")
    if not isinstance(facts, dict) or not facts:
        e.append("faltan 'facts' (los datos, cada uno con su 'source')")
    else:
        for name, f in facts.items():
            if not isinstance(f, dict) or "value" not in f:
                e.append(f"el dato '{name}' debe ser {{\"value\": ..., \"source\": ...}}")
            elif f["value"] not in (None, "") and not (isinstance(f.get("source"), str) and f["source"].strip()):
                e.append(f"el dato '{name}' tiene valor pero no dice de dónde sale ('source')")
    fd = ficha.get("facts_display")
    if not isinstance(fd, dict) or not all(isinstance(fd.get(l), list) and fd.get(l) for l in ("es", "en")):
        e.append("'facts_display' debe tener filas en 'es' y en 'en'")
    else:
        for l in ("es", "en"):
            for row in fd[l]:
                if not (isinstance(row, list) and len(row) == 2 and all(isinstance(c, str) for c in row)):
                    e.append(f"'facts_display.{l}': cada fila debe ser [\"etiqueta\", \"valor\"]")
                    break

    # Files: bare names, present in the package, sane size, and every one used.
    files = ficha.get("files")
    if not isinstance(files, list) or not files:
        e.append("'files' debe listar los ficheros del paquete")
        files = []
    for name in files:
        if not isinstance(name, str) or "/" in name or "\\" in name or name.startswith("."):
            e.append(f"en 'files', '{name}' debe ser un nombre sin ruta")
            continue
        p = os.path.join(pkg_dir, name)
        ext = os.path.splitext(name)[1].lower()
        if not os.path.isfile(p):
            e.append(f"falta el fichero '{name}'")
        elif ext not in MAX_BYTES:
            e.append(f"'{name}': tipo no admitido (vale {', '.join(sorted(MAX_BYTES))})")
        elif os.path.getsize(p) > MAX_BYTES[ext]:
            e.append(f"'{name}' pesa {os.path.getsize(p) / 1e6:.1f} MB (máximo {MAX_BYTES[ext] / 1e6:.0f} MB)")
        elif os.path.getsize(p) == 0:
            e.append(f"'{name}' está vacío")
        if ext == ".json" and name not in DATA_FILES.get(ficha.get("kind"), ()):
            e.append(f"'{name}': no es un fichero de datos conocido para '{ficha.get('kind')}'")
    e += transitos.errores_paquete(pkg_dir, ficha)
    if ficha.get("modo") is not None and (ficha.get("kind") != "deep-sky" or ficha["modo"] not in dso_modos.MODOS):
        e.append(f"'modo' es solo de cielo profundo y debe ser uno de {dso_modos.MODOS}")
    if ficha.get("cielo") is not None and ficha["cielo"] not in files:
        e.append(f"'cielo' = {ficha['cielo']!r} no está en 'files'")
    ajustes = ficha.get("ajustes")
    if ficha.get("grabado") is not None or isinstance(ajustes, dict) and "grabado" in ajustes:
        e.append("'grabado': los grabados hechos a partir de la foto se retiraron el 23-12-2026; quita el campo y su fichero")
    listed = set(files)
    extra = sorted(set(os.listdir(pkg_dir)) - listed - {"ficha.json"})
    if extra:
        e.append(f"hay ficheros que 'files' no nombra: {', '.join(extra)}")

    refs = [("thumb", ficha.get("thumb")), ("og", ficha.get("og"))]
    media = ficha.get("media")
    if not isinstance(media, list) or not media:
        e.append("'media' debe tener al menos una figura")
        media = []
    for i, m in enumerate(media):
        if not isinstance(m, dict) or m.get("type") not in MEDIA_TYPES:
            e.append(f"media[{i}]: 'type' debe ser uno de {MEDIA_TYPES}")
            continue
        refs.append((f"media[{i}].src", m.get("src")))
        refs += [(f"media[{i}].{k}", m[k]) for k in ("full", "orig") if m.get(k)]
        if m["type"] == "video":
            refs.append((f"media[{i}].poster", m.get("poster")))
        else:
            bilingual(m, "alt", e)
        bilingual(m, "caption", e, required=False)
    for where, name in refs:
        if name not in listed:
            e.append(f"'{where}' = {name!r} no está en 'files'")

    # Nights that are part of a combined page live only there (Nino, 25-09-2026).
    nights = ficha.get("nights") or []
    for o in published:
        if (o.get("slug") != slug and o.get("kind") == "transit" == ficha.get("kind")
                and o.get("object") == ficha.get("object") and len(o.get("nights") or []) > 1
                and set(nights) & set(o["nights"])):
            e.append(f"la noche {', '.join(sorted(set(nights) & set(o['nights'])))} ya está en la página "
                     f"combinada '{o['slug']}'; las noches de un combinado solo se publican allí")
    meta = ficha.get("_publicador", {})
    if slug in known_slugs and not meta.get("reemplazar"):
        e.append(f"'{slug}' ya está en la web; para sustituirla, pon \"_publicador\": {{\"reemplazar\": true}}")
    return e


# ---------------------------------------------------------------- publishing
def to_site_paths(ficha):
    """Bare names -> the paths observaciones.json uses (files: '<slug>/x', the rest: 'obs/<slug>/x')."""
    slug = ficha["slug"]
    o = {k: v for k, v in ficha.items() if not k.startswith("_")}
    o["files"] = [f"{slug}/{n}" for n in ficha["files"]]
    web = lambda n: f"obs/{slug}/{n}"
    for k in ("thumb", "og", "cielo"):
        if o.get(k):
            o[k] = web(o[k])
    o["media"] = [{k: web(v) if k in ("src", "poster", "full", "orig") and v else v for k, v in m.items()} for m in ficha["media"]]
    return o


# ---------------------------------------------------------------- deep sky: derived files and the mode
def write_ficha(pkg, ficha):
    tmp = os.path.join(pkg, "ficha.json.tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(dump(ficha))
    os.replace(tmp, os.path.join(pkg, "ficha.json"))


def first_photo(o):
    return next((m for m in o.get("media") or [] if m.get("type") == "image"), {})


def same_file(a, b):
    try:
        return filecmp.cmp(a, b, shallow=False)
    except OSError:
        return False


def same_framing(a, b):
    """The same picture processed again, or another framing? Correlation of the two at 160 px: a reprocess gives > 0.99, a 40 px shift 0.90."""
    try:
        import numpy as np
        from PIL import Image
        v = []
        for p in (a, b):
            with Image.open(p) as im:
                v.append((im.width / im.height, np.log(np.asarray(im.convert("L").resize((160, 120), Image.BOX), float) + 8).ravel()))
        return abs(v[0][0] / v[1][0] - 1) < 0.01 and float(np.corrcoef(v[0][1], v[1][1])[0, 1]) > 0.97
    except (ImportError, OSError):
        return False


def inherit(pkg, ficha, old):
    """Replacing a plate: what the package does not bring and is still true comes from the published one. True if anything was taken."""
    before = dump(ficha)
    new, was = first_photo(ficha), first_photo(old)
    in_pkg, on_site = (lambda n: os.path.join(pkg, n)), (lambda p: os.path.join(ROOT, p))
    same_story = all(dso_modos.relato_plano(ficha.get("story"), l) == dso_modos.relato_plano(old.get("story"), l) for l in ("es", "en"))
    same_photo = bool(was.get("src")) and same_file(in_pkg(new.get("src") or ""), on_site(was["src"]))
    same_field = same_photo and bool(was.get("full")) and same_file(in_pkg(new.get("full") or ""), on_site(was["full"]))

    def take(owner, key, path):
        name = os.path.basename(path)
        if owner.get(key) or not os.path.isfile(on_site(path)) or os.path.exists(in_pkg(name)):
            return
        shutil.copy2(on_site(path), in_pkg(name))
        owner[key] = name
        if name not in ficha["files"]:
            ficha["files"].append(name)
    if not ficha.get("modo") and old.get("modo"):
        ficha["modo"] = old["modo"]                 # Nino already chose for this object
    if not ficha.get("pasos") and old.get("pasos") and same_story:
        ficha["pasos"] = old["pasos"]
        if not same_photo and same_framing(in_pkg(new.get("src") or ""), on_site(was.get("src") or "")):
            print(f"  AVISO {ficha['slug']}: la foto cambia; revisa que el foco y las marcas de los pasos sigan en su sitio")
        elif not same_photo:
            # the old marks would point somewhere else; without «foco» the steps do not pass, so the package waits until somebody looks at the photo
            ficha["pasos"] = [{k: v for k, v in p.items() if k not in ("foco", "marca")} for p in old["pasos"]]
            print(f"  AVISO {ficha['slug']}: cambia el encuadre; pon en ficha.json el foco y la marca de cada paso, mirados sobre la foto nueva")
    if same_field:
        if not ficha.get("ajustes") and old.get("ajustes"):
            ficha["ajustes"] = old["ajustes"]           # the framing of the crop, in pixels of the original
        if old.get("cielo") and ficha.get("coords") == old.get("coords"):
            take(ficha, "cielo", old["cielo"])
        if was.get("orig"):
            take(new, "orig", was["orig"])
    return dump(ficha) != before


def prepare(pkg, ficha):
    """Makes with preparar_dso.py the derived data the package still lacks. What cannot be made only closes its mode."""
    parts = [p for p in ("cielo", "pasos") if not ficha.get(p)]
    if not parts:
        return
    print(f"{ficha['slug']}: preparo {', '.join(parts)}")
    try:
        import preparar_dso
    except ImportError as ex:
        print(f"  no se puede preparar aquí ({ex})")
        return
    preparar_dso.preparar(preparar_dso.Objeto(ficha, pkg, False), partes=parts)


def ask_mode(ficha, texto, posibles, rec):
    """The mode typed in the terminal, or None if there is nobody to ask."""
    if not posibles or not (sys.stdin and sys.stdin.isatty()):
        return None
    print("\n" + texto)
    num = {str(i): m for i, m in enumerate(dso_modos.MODOS, 1)}
    while True:
        try:
            r = input(f"  Modo ({', '.join(posibles)}{f'; Intro = {rec}' if rec else ''}): ").strip().lower()
        except EOFError:                            # NUL counts as a terminal on Windows, but nobody answers
            return None
        r = num.get(r, r) or rec
        if r in posibles:
            return r
        print("  Ese no vale.")


def settle_mode(pkg, ficha, data, check_only):
    """None if the deep-sky package has a mode it admits; else the text of the question."""
    find = lambda n: os.path.join(pkg, n)
    old = next((o for o in data if o["slug"] == ficha["slug"]), None)
    if check_only and old and old.get("modo") and not ficha.get("modo"):
        print(f"{ficha['slug']}: al publicar se queda con el modo que tiene, «{old['modo']}», si lo sigue admitiendo (se mira entonces)")
        return None
    if not check_only:
        if old and old.get("kind") == "deep-sky":
            inherit(pkg, ficha, old)
        prepare(pkg, ficha)
        write_ficha(pkg, ficha)
    texto, posibles, rec = dso_modos.pregunta(ficha, data, find)
    if ficha.get("modo") in posibles:
        return None
    if ficha.get("modo"):
        texto = f"Pide el modo «{ficha['modo']}», pero {dso_modos.admite(ficha, find)[ficha['modo']]}.\n{texto}"
    r = None if check_only else ask_mode(ficha, texto, posibles, rec)
    if r is None:
        return texto + (f"\n  Para que las vea:   python tools/atlas3/muestras_dso.py inbox/{ficha['slug']}   (escribe borrador-{ficha['slug']}-<modo>.html)"
                        f"\n  Con su respuesta:  python tools/preparar_dso.py inbox/{ficha['slug']} --solo pasos --modo <modo>   y vuelve a publicar.")
    items = [(k, v) for k, v in ficha.items() if k != "modo"]
    ficha.clear()
    for k, v in items:
        ficha[k] = v
        if k == "kind":
            ficha["modo"] = r
    write_ficha(pkg, ficha)
    return None


def read_obs():
    raw = open(OBS_JSON, encoding="utf-8").read()
    data = json.loads(raw)
    if dump(data) != raw:
        sys.exit("observaciones.json no tiene el formato de siempre (indent=1, UTF-8); no lo toco")
    return data


def dump(data):
    return json.dumps(data, ensure_ascii=False, indent=1) + "\n"


def move_package(pkg_dir, where, stamp):
    dest = os.path.join(INBOX, where, f"{stamp}_{os.path.basename(pkg_dir)}")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.move(pkg_dir, dest)
    return dest


def git(*args):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        sys.exit(f"git {' '.join(args)} falló:\n{r.stderr}")
    return r.stdout


def dirty_paths():
    # --ignore-cr-at-eol is not available for status: diff tells real changes, status adds new files.
    # Against HEAD: what is already in the index counts too, or --subir would commit it unseen.
    changed = git("-c", "core.quotepath=off", "diff", "HEAD", "--no-renames", "--ignore-cr-at-eol", "--name-only").splitlines()
    new = git("-c", "core.quotepath=off", "ls-files", "--others", "--exclude-standard").splitlines()
    return sorted(set(changed + new))


def packages():
    if not os.path.isdir(INBOX):
        return []
    return sorted(os.path.join(INBOX, n) for n in os.listdir(INBOX)
                  if not n.startswith(("_", ".")) and os.path.isdir(os.path.join(INBOX, n)))


def publish(check_only):
    pkgs = packages()
    if not pkgs:
        print("El buzón está vacío: nada que publicar.")
        return 0
    if not check_only:
        dirty = dirty_paths()
        if dirty:
            sys.exit("El repo tiene cambios sin subir; publica con el repo limpio para no mezclarlos:\n  "
                     + "\n  ".join(dirty))

    data = read_obs()
    known = {o["slug"] for o in data}
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    ok, bad, wait = [], [], []
    for pkg in pkgs:
        try:
            ficha = json.load(open(os.path.join(pkg, "ficha.json"), encoding="utf-8"))
            errors = validate(pkg, ficha, known, data) if isinstance(ficha, dict) else ["ficha.json no es un objeto"]
        except FileNotFoundError:
            ficha, errors = None, ["falta ficha.json"]
        except json.JSONDecodeError as ex:
            ficha, errors = None, [f"ficha.json no es JSON válido: {ex}"]
        except (TypeError, AttributeError) as ex:       # a list where a name goes: this package is wrong, the others are not
            ficha, errors = None, [f"ficha.json tiene un campo de otro tipo: {ex}"]
        name = os.path.basename(pkg)
        if errors:
            bad.append((name, errors))
            if not check_only:
                dest = move_package(pkg, "_rechazados", stamp)
                open(os.path.join(dest, "MOTIVO.txt"), "w", encoding="utf-8").write("\n".join(errors) + "\n")
            continue
        if ficha["kind"] == "deep-sky":
            texto = settle_mode(pkg, ficha, data + [f for _, f in ok if f["slug"] not in known], check_only)
            if texto:
                wait.append((name, texto))
                continue
            errors = validate(pkg, ficha, known, data)
            if ficha.get("pasos"):
                modo = ficha.get("modo") or next(o.get("modo") for o in data if o["slug"] == ficha["slug"])      # --comprobar: the published one
                errors += dso_modos.errores_pasos(ficha, borrador=modo != "relato")
            if errors:                                          # what was prepared or inherited is checked like the rest
                wait.append((name, "El paquete no pasa la validación: " + "; ".join(errors)))
                continue
        ok.append((pkg, ficha))

    for name, errors in bad:
        print(f"RECHAZADO  {name}")
        for x in errors:
            print(f"    - {x}")
    for name, texto in wait:
        print(f"EN ESPERA  {name}  (sigue en inbox/)\nPREGUNTAR A NINO: {texto}")
    for pkg, ficha in ok:
        print(f"{'ACTUALIZA' if ficha['slug'] in known else 'NUEVA    '}  {ficha['slug']}")
    if check_only or not ok:
        if not check_only and bad:
            print("\nLos rechazados están en inbox/_rechazados/ con su MOTIVO.txt.")
        return PREGUNTAR if wait else 1 if bad else 0

    # Everything is copied aside first: a disk full or a file in use stops here, with the site as it was.
    aside = os.path.join(INBOX, "_copiando")
    shutil.rmtree(aside, ignore_errors=True)
    try:
        for pkg, ficha in ok:
            os.makedirs(os.path.join(aside, ficha["slug"]))
            for n in ficha["files"]:
                shutil.copy2(os.path.join(pkg, n), os.path.join(aside, ficha["slug"], n))
    except OSError as ex:
        shutil.rmtree(aside, ignore_errors=True)
        sys.exit(f"No se pudieron copiar los ficheros; la web sigue como estaba y los paquetes en inbox/: {ex}")
    for pkg, ficha in ok:
        slug = ficha["slug"]
        dest = os.path.join(OBS_DIR, slug)
        if os.path.isdir(dest):
            shutil.rmtree(dest)  # replacing: the package is the whole truth for this observation
        shutil.move(os.path.join(aside, slug), dest)
        entry = to_site_paths(ficha)
        if slug in known:   # replace in place: the diff of observaciones.json shows only what changed
            data = [entry if o["slug"] == slug else o for o in data]
        else:
            data.append(entry)
    shutil.rmtree(aside, ignore_errors=True)
    with open(OBS_JSON + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        f.write(dump(data))
    os.replace(OBS_JSON + ".tmp", OBS_JSON)

    for _, ficha in ok:                     # light copies (-m.webp, .webp, -800.jpg): the folder is new, so they are made again
        r = subprocess.run([sys.executable, "-X", "utf8", "tools/miniaturas.py", "--solo", ficha["slug"]], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        if r.returncode:
            print(f"AVISO: sin copias ligeras de {ficha['slug']} (la web usa los originales): {(r.stderr or r.stdout).strip()}")
    for script in BUILD:
        r = subprocess.run([sys.executable, "-X", "utf8", script], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        if r.returncode:
            sys.exit(f"{script} falló (el buzón sigue intacto; deshaz con 'git checkout -- . && git clean -fd -- obs *.html'):\n"
                     f"{r.stdout}\n{r.stderr}")

    # Did each observation really get its page? Exit 0 is not proof.
    missing = []
    for _, ficha in ok:
        page = ficha.get("page") or {"transit": f"transito-{ficha['slug']}.html",
                                     "deep-sky": f"cielo-{ficha['slug']}.html",
                                     "eclipse": f"{ficha['slug']}.html"}[ficha["kind"]]
        for p in (page, page.replace(".html", "-en.html")):
            full = os.path.join(ROOT, p)
            title = ficha["title"]["en" if p.endswith("-en.html") else "es"]
            text = open(full, encoding="utf-8").read() if os.path.isfile(full) else ""
            if title not in text and html.escape(title) not in text:
                missing.append(p)
    if missing:
        sys.exit("Se ejecutó todo pero estas páginas no salen o no llevan su título: " + ", ".join(missing))

    for pkg, _ in ok:
        move_package(pkg, "_publicados", stamp)
    changed = dirty_paths()
    print(f"\nListo y SIN SUBIR. Cambian {len(changed)} ficheros:")
    for p in changed:
        print(f"  {p}")
    print("\nRevisa en local (páginas de arriba). Si está bien:  python tools/publish_from_inbox.py --subir")
    print("Si no:  git checkout -- . && git clean -fd -- obs *.html   (el paquete sigue en inbox/_publicados/)")
    return PREGUNTAR if wait else 0


def upload():
    changed = dirty_paths()
    if not changed:
        print("No hay nada pendiente de subir.")
        return 0
    stray = [p for p in changed if not PUBLISHABLE.match(p)]
    if stray:
        sys.exit("Hay cambios que no son de una publicación; no subo nada:\n  " + "\n  ".join(stray))
    slugs = sorted({p.split("/")[1] for p in changed if p.startswith("obs/") and p.count("/") >= 2})
    git("add", "--", *changed)
    git("commit", "-q", "-m", f"Publicador: {', '.join(slugs) or 'observaciones'}")
    git("pull", "-q", "--rebase")
    git("push", "-q")
    print(f"Subido: {', '.join(slugs) or 'observaciones'}. Vercel lo publica en un par de minutos.")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--comprobar", action="store_true", help="solo valida los paquetes")
    g.add_argument("--subir", action="store_true", help="commit + push de la última publicación")
    a = ap.parse_args()
    sys.exit(upload() if a.subir else publish(a.comprobar))
