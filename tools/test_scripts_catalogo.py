"""
Prueba del catálogo de Scripts PixInsight (17-12-2026). Falla si:
  - falta un script en el catálogo (cabrascripts.html / cabrascripts-en.html): cada script de SCRIPTS (tools/build_atlas.py) Y cada
    página de script que haya en la raíz (las que llevan la cartela «Tabula IV · Nº …») tiene que tener su tarjeta;
  - un enlace del catálogo no lleva a su página: la tarjeta apunta a un fichero que no existe, o a una página cuyo <h1> no es ese
    script, o a la del otro idioma;
  - el catálogo pierde el ancla #instalar (ES y EN; enlaces de fuera apuntan ahí) o la EN pierde #install (la de su antigua página);
  - una página de script no entra en sitemap.xml.
Uso, desde la raíz del repo y después de los tres comandos:   python tools/test_scripts_catalogo.py
Salida 0 = todo bien; 1 = fallos (los lista).
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_atlas as B  # noqa: E402

# each card is bounded by its own </a> (revision H9: .*? must not run into the next card)
CARD = re.compile(r'<a class="herr herr--mayor scr" href="([^"#]+)">((?:(?!</a>).)*)</a>', re.S)
H2 = re.compile(r'<h2 class="herr-t">(.*?)</h2>', re.S)
ETQ = re.compile(r'<span class="etq">([^<]*)</span>')
COMMENT = re.compile(r"<!--.*?-->", re.S)
TAG = re.compile(r"<[^>]+>")


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


def main():
    bad = []
    pages_on_disk = sorted(f for f in os.listdir(ROOT) if f.endswith(".html") and "Tabula IV <i>·</i> Nº" in read(f))
    sitemap = read("sitemap.xml")
    for lang in B.LANGS:
        cat = B.fname(B.SCRIPTS_INDEX, lang)
        html = COMMENT.sub("", read(cat))
        found = [(href, TAG.sub("", (H2.search(body) or [None, ""])[1]), (ETQ.search(body) or [None, ""])[1]) for href, body in CARD.findall(html)]
        cards = {href: name for href, name, _ in found}
        if len(found) != len(B.SCRIPTS):
            bad.append(f"{cat}: {len(found)} tarjetas para {len(B.SCRIPTS)} scripts")
        if len(cards) != len(found):
            bad.append(f"{cat}: dos tarjetas llevan a la misma página")
        for href, name, etq in found:
            spec = next((x for x in B.SCRIPTS if B.fname(x["page"], lang) == href), None)
            if spec and not etq.endswith(" " + spec["version"]):
                bad.append(f"{cat}: la tarjeta de {name} dice «{etq}», la versión es {spec['version']}")
        for s in B.SCRIPTS:
            want = B.fname(s["page"], lang)
            if want not in cards:
                bad.append(f"{cat}: falta {s['name']} (ninguna tarjeta enlaza {want})")
            elif cards[want] != s["name"]:
                bad.append(f"{cat}: la tarjeta de {want} se titula «{cards[want]}», no {s['name']}")
        for href, name in cards.items():
            if not os.path.exists(os.path.join(ROOT, href)):
                bad.append(f"{cat}: {name} enlaza {href}, que no existe")
                continue
            target = read(href)
            m = re.search(r"<h1[^>]*>(.*?)</h1>", target, re.S)
            if not m or TAG.sub("", m.group(1)).strip() != name:
                bad.append(f"{cat}: {name} enlaza {href}, cuyo título es «{TAG.sub('', m.group(1)) if m else '(sin h1)'}»")
            if f'<html lang="{lang}">' not in target:
                bad.append(f"{cat}: {name} enlaza {href}, que no está en {lang}")
            if f"https://cabraspace.com/{href}</loc>" not in sitemap:
                bad.append(f"sitemap.xml: falta {href}")
        for f in pages_on_disk:
            if f.endswith("-en.html") == (lang == "en") and f not in cards:
                bad.append(f"{cat}: la página de script {f} existe pero el catálogo no la lista")
        for anchor in ["instalar"] + (["install"] if lang == "en" else []):
            n = html.count(f'id="{anchor}"')
            if n != 1:
                bad.append(f"{cat}: el ancla #{anchor} aparece {n} veces (tiene que ser 1)")
    print(f"catálogo: {len(B.SCRIPTS)} scripts × {len(B.LANGS)} idiomas; páginas de script en disco: {', '.join(pages_on_disk)}")
    for b in bad:
        print("FALLO", b)
    print("OK" if not bad else f"{len(bad)} fallos")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
