"""
Imágenes sociales (Open Graph, 1200 x 630) de las portadas de sección: img/og/<seccion>-<es|en>.jpg
Composición: tools/og/plantilla.html (la carta de Capricornio o el grabado de la sección, la marca y el lema en Bodoni).
Las enlaza tools/seo_inject.py (og:image y twitter:image); las fichas de observación siguen con su foto.

Uso (desde la raíz del repo; necesita Chrome y Pillow, y red para las fuentes de Google):
    python tools/og_cards.py            # las 10 (5 secciones x ES/EN)
    python tools/og_cards.py portada    # solo una sección

Sirve el repo por http en un puerto libre (una máscara CSS por file:// no carga en Chrome), captura cada variante con
Chrome sin cabeza a PNG y la guarda como JPEG (< 300 KB cada una, comprobado al final).
No forma parte de la regeneración habitual (build_atlas -> sync_nav -> seo_inject): las imágenes se versionan.
"""
import http.server
import os
import subprocess
import sys
import tempfile
import threading
import functools

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHROME = os.environ.get("CHROME", r"C:\Program Files\Google\Chrome\Application\chrome.exe")
SECTIONS = ("portada", "herramientas", "observaciones", "bitacora", "scripts")   # scripts: cabrascripts, 17-12-2026
OUT = os.path.join(ROOT, "img", "og")
MAX_KB = 300


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def main():
    wanted = sys.argv[1:] or SECTIONS
    os.makedirs(OUT, exist_ok=True)
    handler = functools.partial(Quiet, directory=ROOT)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        for s in wanted:
            for lang in ("es", "en"):
                png = os.path.join(tmp, f"{s}-{lang}.png")
                url = f"http://127.0.0.1:{port}/tools/og/plantilla.html?s={s}&l={lang}"
                subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
                                "--window-size=1200,630", "--virtual-time-budget=15000", f"--screenshot={png}", url],
                               check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
                im = Image.open(png).convert("RGB")
                if im.size != (1200, 630):               # headless adds the window chrome on some builds: crop to the page
                    im = im.crop((0, 0, 1200, 630))
                out = os.path.join(OUT, f"{s}-{lang}.jpg")
                im.save(out, "JPEG", quality=86, optimize=True, progressive=True, subsampling=0)
                kb = os.path.getsize(out) / 1024
                flag = "" if kb < MAX_KB else "  <-- > 300 KB"
                bad += kb >= MAX_KB
                print(f"  {os.path.relpath(out, ROOT)}  {kb:.0f} KB{flag}")
    srv.shutdown()
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
