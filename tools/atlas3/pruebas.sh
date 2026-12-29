#!/bin/bash
# Every test of the site, in waves (Git Bash on Windows, from the root of the repo, with the site generated and served):
#   bash tools/atlas3/pruebas.sh http://localhost:8820/
# The server needs a real backlog: python's http.server refuses connections when several browsers load at once (see tools/atlas3/servir.py).
# RELATOS=<path of RELATOS.md> when the repo is not beside propuestas-estetica (a worktree). Exit code 1 if anything fails or stays mute.
B=${1:?usage: pruebas.sh <base url>}
O=$(mktemp -d); trap 'rm -rf "$O"' EXIT
python -X utf8 tools/atlas3/muestras_dso.py > /dev/null || exit 1
P=$(ls ./*.html | sed 's|^\./||' | grep -v '^borrador-')
half() { echo "$P" | awk -v k="$1" 'NR % 2 == k' | paste -sd,; }

run() {
  local n=$1 r f; shift
  "$@" > "$O/$n.txt" 2>&1; r=$?
  f=$(grep -cE "FALLO[ :]|FAIL |Traceback" "$O/$n.txt")
  [ -s "$O/$n.txt" ] || f="no output"
  if [ "$r" = 0 ] && [ "$f" = 0 ]; then echo "ok    $n"; else echo "FAIL  $n · exit $r · $f"; cp "$O/$n.txt" "$O/$n.bad"; fi
}

run indice node tools/atlas3/test_indice.mjs      # it measures its speed: alone
run transitos python -X utf8 -m pytest -q tools/atlas3/test_transitos.py &
run relatos python -X utf8 tools/check_relatos.py ${RELATOS:+--relatos "$RELATOS"} &
run dso python -X utf8 tools/atlas3/test_dso.py &
run sol bash -c 'python -X utf8 tools/atlas3/test_sol.py && echo done' &
run catalogo python -X utf8 tools/test_scripts_catalogo.py &
run perfiles node tools/atlas3/test_perfil_chrome.mjs &
for t in bitacora coffeebreak_slug curacion filtro_equipo integracion_equipo revision_equipo salud_fuentes tiendas; do
  run $t python -X utf8 tools/test_$t.py &
done
run pages-a node tools/check_site.mjs --base "$B" --concurrency 2 --only "$(half 0)" &
run pages-b node tools/check_site.mjs --base "$B" --concurrency 2 --only "$(half 1)" &
wait
run tema node tools/atlas3/test_tema.mjs --base "$B" &
run cielo-m82 node tools/atlas3/prueba_cielo.mjs --base "$B" --slug m82 &
run cielo-pk164 node tools/atlas3/prueba_cielo.mjs --base "$B" --slug pk164 &
run buscador node tools/atlas3/probar_buscador.mjs --base "$B" --solo interaccion &
run camara node tools/atlas3/test_camara.mjs --base "$B" &
run union node tools/atlas3/test_union.mjs --base "$B" &
wait
BASE=$B run fichas node tools/atlas3/prueba_fichas.mjs &
run buscador-paginas node tools/atlas3/probar_buscador.mjs --base "$B" --solo paginas &
wait
# the scene of the eclipse measures its speed: alone
run eclipse-es node tools/atlas3/test_eclipse.mjs --base "$B"
run eclipse-en node tools/atlas3/test_eclipse.mjs --base "$B" --page eclipse-2026-en.html

bad=$(ls "$O"/*.bad 2> /dev/null)
if [ -n "$bad" ]; then echo; grep -hE "FALLO[ :]|FAIL |Error" $bad | cut -c1-260 | head -30; exit 1; fi
echo "ALL OK"
