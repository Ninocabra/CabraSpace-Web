## Cielo profundo: las tres maneras de abrir una lámina (datos)

Cada `kind: "deep-sky"` de `obs/observaciones.json` lleva `modo`: `relato` (1), `vuelo` (2) u `hoja` (3). Es
**obligatorio** y lo elige Nino para cada objeto; el que prefiere es el relato. Los datos de los tres modos se preparan siempre: cambiar de modo es cambiar una palabra.

### Subir un objeto nuevo

```powershell
python tools/preparar_dso.py inbox/<slug> --original "<foto a tamaño completo>"   # fotos, cielo y propuesta de pasos
# a mano, en ficha.json: título, foco y marca de cada paso, mirados sobre la foto
python tools/preparar_dso.py inbox/<slug> --solo pasos --modo relato              # rehace solo una parte y pone el modo
python tools/atlas3/muestras_dso.py inbox/<slug>    # las tres maneras, con su foto: se le enseñan a Nino para que elija
python tools/publish_from_inbox.py
```

`ficha.json` necesita `coords` (para el modo vuelo) y `story` en ES y EN (para relato y hoja). Sin `modo`, el publicador lo
pregunta en la terminal; si no hay terminal sale con código 3 y un texto «PREGUNTAR A NINO: …», y el paquete se queda en `inbox/`.
Recomienda siempre el relato. Si aún le falta algo (los títulos de los pasos), lo dice y no propone otra en su lugar.
Al reemplazar una lámina con la misma foto se conservan sus derivados, sus pasos y su modo; si la foto cambia, se rehacen
(y hay que revisar el foco y las marcas de los pasos). Si además cambia el encuadre, el foco y las marcas se quitan y el paquete espera en
`inbox/` hasta que se pongan mirando la foto nueva.
Con un slug publicado en vez de la carpeta, `preparar_dso.py` trabaja sobre `obs/<slug>/`.

### Qué se guarda

| Campo | Qué es |
|---|---|
| `media[0].orig` | `original.jpg`, la foto a tamaño completo. Solo se descarga al pulsar «Abrir original» en la lupa |
| `cielo` | `cielo.json`: `centro` [AR, Dec], `cd` (px desde el centro de full.jpg → ξ este, η norte, en grados), `w`, `h`, `crop` [x, y, w, h] en px de full.jpg, `estrellas` [AR, Dec, G] |
| `pasos` | `foco` [x, y, zoom]; `marca` opcional; `es` y `en` con `t` (título) y `p` (texto). Los `p` unidos con un espacio son el relato, letra a letra: lo comprueba `tools/check_relatos.py` |
| `ajustes.recorte` | encuadre de crop.jpg en px del original |

`marca`, todo en fracciones de crop.jpg (x y `r`, `rx`, `ry` del ANCHO; y del ALTO; `ang` en grados, sentido horario):
`{"tipo":"circulo","cx","cy","r"}` · `{"tipo":"elipse","cx","cy","rx","ry","ang"}` · `{"tipo":"linea","puntos":[[x,y],[x,y],…]}`, con `"flechas":true` si sale hacia los dos lados.
Solo se marca lo que se ve en la foto.

`atlas/cielo-base.json` (lo escribe `tools/atlas3/cielo_base.py`): el cielo a simple vista. `estrellas` es una lista plana de enteros
[AR, Dec, mag, AR, Dec, mag…] en centésimas de grado y décimas de magnitud, de más a menos brillante; `nombres` [[nº de estrella, es, en]];
`lineas` {"UMa": [[AR, Dec, AR, Dec…]]} en centésimas de grado (la AR puede pasar de 0-36000 para que ninguna línea salte en 0 h);
`const` {"UMa": [es, en, AR, Dec]}. Estrellas del Bright Star Catalogue; figuras y nombres de d3-celestial (BSD de 3 cláusulas,
licencia en `tools/atlas3/datos/`).

La astrometría (`tools/atlas3/dso_cielo.py`) busca escala, giro y paridad contra Gaia DR3 sin más dato que las coordenadas del
objeto. Exige 20 estrellas casadas y cinco veces más de las que saldrían por azar; si no, no escribe `cielo.json`. El ajuste es
lineal, como pide el contrato: la distorsión del telescopio deja unos segundos de arco en los bordes.

Pruebas: `python tools/atlas3/test_dso.py`; con `--mutar`, el control en rojo.
