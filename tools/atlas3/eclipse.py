"""
Atlas III, piece «eclipse»: the plate of a total eclipse opens with a scene tied to the scroll in which the Moon covers the Sun and the
page itself goes dark. Everything comes from the `scene` field of the eclipse in obs/observaciones.json (see atlas/leeme-eclipse.md); an
eclipse without it is printed as any other plate. Behaviour: atlas/pieza-eclipse.js. Look: atlas/pieza-eclipse.css.

Without JavaScript, or with prefers-reduced-motion, the section is just the head of the plate: the class `ecl-on` that turns the scene on
is written by a one-line script in <head>, before the first paint, so nothing jumps.
"""
import html
import json


def _t(lang, es, en):
    return es if lang == "es" else en


# The class goes on before the first paint. svh/lvh are needed to pin the scene without jumps when the phone's address bar hides.
HEAD_JS = ("\n  <script>if (!matchMedia('(prefers-reduced-motion: reduce)').matches && window.CSS && CSS.supports('height', '1lvh')) "
           "document.documentElement.classList.add('ecl-on');</script>")


def has_scene(o):
    return o["kind"] == "eclipse" and bool(o.get("scene"))


def head_and_js(pieza):
    """(extra_head, extra_js) of the page. If the script does not arrive, the class comes off and the plate is the plain one."""
    head, js = pieza("eclipse")
    js = js.replace(" defer>", " defer onerror=\"document.documentElement.classList.remove('ecl-on')\">")
    return head + HEAD_JS, js


def scene_data(o, lang, size):
    """What the script needs, as JSON. Sources stay in the data file; nothing here is written by hand."""
    s = o["scene"]
    cw, ch = size(s["corona"]["src"]) or (3, 2)
    data = {
        "contacts": [s["contacts"][k] for k in ("c1", "c2", "c3", "c4")],
        "deg": s["moon"]["contact_deg"], "ratio": s["moon"]["ratio"],
        "start": s["start"], "end": s["end"],
        "corona": {k: s["corona"][k] for k in ("src", "large", "cx", "cy", "r") if k in s["corona"]} | {"h": round(ch / cw, 5)},
        "lines": [[ln["t"], ln[lang]] for ln in s["lines"]],
        "photos": [[p["time"], p["src"]] for p in o.get("phases") or []],
        "stop": _t(lang, "Parar", "Stop"),
    }
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def scene_block(o, lang, head_html, desc, size):
    """The first section of the plate: its head (breadcrumb, cartela, h1) inside the scene, then its
    introduction (already escaped). `size(rel)` gives (width, height)."""
    s = o["scene"]
    w, h = size(s["disc"]["src"]) or (600, 600)
    return f"""
<section class="ecl" id="escena" data-disco="{s['disc']['r']}" aria-label="{_t(lang, 'El eclipse, de principio a fin', 'The eclipse, start to finish')}">
  <div class="ecl-fija">
    <div class="ecl-corona" aria-hidden="true"></div>
    <div class="ecl-in">
      <div class="ecl-sol" aria-hidden="true"><img src="{s['disc']['src']}" alt="" width="{w}" height="{h}" loading="lazy"><i></i></div>
      <div class="wrap">
        <div class="pag-cab">
          <div class="pag-tx">
            {head_html}
          </div>
        </div>
      </div>
      <div class="wrap ecl-pie">
        <div class="ecl-tx" aria-hidden="true"><span class="ecl-h"><b></b> UTC</span><p class="ecl-f"></p></div>
        <div class="ecl-mando">
          <button type="button" class="btn-linea ecl-ver">{_t(lang, 'Ver el eclipse', 'Watch the eclipse')}</button>
          <a class="ecl-salta" href="#lamina">{_t(lang, 'Saltar la escena', 'Skip the scene')}</a>
        </div>
        <div class="ecl-foto" aria-hidden="true"><span class="ecl-marco"></span><span class="fell">{_t(lang, 'Fotografía', 'Photograph')} · <b></b></span></div>
      </div>
    </div>
  </div>
  <script type="application/json" class="ecl-datos">{scene_data(o, lang, size)}</script>
</section>
<div class="wrap ecl-tras" id="lamina" tabindex="-1">
  <p class="entradilla">{desc}</p>
</div>"""


def scene_note(o, lang):
    note = (o["scene"].get("note") or {}).get(lang)
    return f'<p class="ecl-nota">{html.escape(note)}</p>' if note else ""
