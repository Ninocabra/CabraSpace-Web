## Cielo profundo: las cuatro maneras de abrir una lámina (página)

El campo `modo` del objeto en `obs/observaciones.json` decide la entrada de su lámina; debajo va lo de siempre (relato, notas,
ficha, referencias y vecinas). Los datos se explican en `leeme-cielo-datos.md`. Subir un objeto no pide tocar código.

| `modo` | Qué ve el visitante | Necesita |
|---|---|---|
| `grabado` | El grabado tapa la foto; el cursor o el dedo la descubren y el rastro se queda. Hacia el 40 %, o con el botón, un clic o Intro, se abre entera | `grabado` |
| `vuelo` | De la constelación a simple vista a la foto, en su sitio, tamaño y giro | `cielo`, `coords`, `media[0].full`, `atlas/cielo-base.json` |
| `relato` | La foto quieta y el relato en pasos; cada paso mueve el encuadre y dibuja su marca | `pasos` |
| `hoja` | Desde 1900 px, foto a sangre con relato, notas y ficha al margen. Más estrecha, la lámina normal | nada más |

Sin `modo`, o si falta un fichero de los suyos, sale la lámina corriente (`cielo_pagina.falta` dice qué falta).

### Ficheros

- `tools/atlas3/cielo_pagina.py`: el marcado de las cuatro entradas y de la franja de la portada. `build_atlas.py` solo lo llama.
- `atlas/pieza-cielo.css`: lo común y las disposiciones anchas. `atlas/pieza-cielo-<modo>.css` y `.js`: solo los carga su modo.
- `tools/atlas3/muestras_dso.py`: escribe `borrador-<slug>-<modo>.html` para ver un objeto en las cuatro maneras. No se publican
  (`.gitignore`, `noindex`, fuera del sitemap). `--borrar` las quita.
- `tools/atlas3/prueba_cielo.mjs`: las prueba en Chrome (rastro, dedo, posición de la foto entre las estrellas, paso activo, anchos).

### Cómo funciona

- **Memoria del grabado**: `localStorage["cabra:desvelado:<slug>"]`, `"1"` si ya se abrió o la lista de puntos del rastro. La comparten
  la lámina ES, la EN y la franja. Un guion en la propia figura la lee antes de pintar, así que no parpadea.
- **Franja de la portada**: enseña sola el objeto más nuevo que tenga grabado. Si ninguno lo tiene, no sale.
- **Vuelo**: todo va con vectores, así que ni los polos ni las 0 h son casos especiales. Los textos salen de los datos. La solución
  de `cielo.json` es lineal: hacia los bordes de la foto las estrellas pueden quedar a unos píxeles por la óptica.
- **Relato**: los pasos son el relato, que no se repite debajo. El paso activo es el que más texto enseña en la zona libre.
- Todo se pinta con las variables de color y se repinta con el evento `cabra:tema`.

```powershell
python tools/atlas3/muestras_dso.py
python -m http.server 8814        # en otra terminal
node tools/atlas3/prueba_cielo.mjs --slug m82
```
