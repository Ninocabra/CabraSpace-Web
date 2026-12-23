## Cielo profundo: las tres maneras de abrir una lámina (página)

El campo `modo` del objeto en `obs/observaciones.json` decide la entrada de su lámina; debajo va lo de siempre (relato, notas,
ficha, referencias y vecinas). Los datos se explican en `leeme-cielo-datos.md`. Subir un objeto no pide tocar código.

| `modo` | Qué ve el visitante | Necesita |
|---|---|---|
| `relato` | La foto quieta y el relato en pasos; cada paso mueve el encuadre y dibuja su marca | `pasos` |
| `vuelo` | De la constelación a simple vista a la foto, en su sitio, tamaño y giro | `cielo`, `coords`, `media[0].full`, `atlas/cielo-base.json` |
| `hoja` | Desde 1900 px, foto a sangre con relato, notas y ficha al margen. Más estrecha, la lámina normal | nada más |

Sin `modo`, o si falta un fichero de los suyos, sale la lámina corriente (`cielo_pagina.falta` dice qué falta).

### Ficheros

- `tools/atlas3/cielo_pagina.py`: el marcado de las tres entradas. `build_atlas.py` solo lo llama.
- `atlas/pieza-cielo.css`: lo común y las disposiciones anchas. `atlas/pieza-cielo-<modo>.css` y `.js`: solo los carga su modo.
- `tools/atlas3/muestras_dso.py`: escribe `borrador-<slug>-<modo>.html` para ver un objeto en las tres maneras. No se publican
  (`.gitignore`, `noindex`, fuera del sitemap). `--borrar` las quita.
- `tools/atlas3/prueba_cielo.mjs`: las prueba en Chrome (paso activo, que nada se pise, posición de la foto entre las estrellas, anchos).

### Cómo funciona

- **Vuelo**: todo va con vectores, así que ni los polos ni las 0 h son casos especiales. Los textos salen de los datos. La solución
  de `cielo.json` es lineal: hacia los bordes de la foto las estrellas pueden quedar a unos píxeles por la óptica.
- **Relato**: los pasos son el relato, que no se repite debajo. El paso activo es el que más texto enseña en la zona libre.
- Todo se pinta con las variables de color y se repinta con el evento `cabra:tema`.

```powershell
python tools/atlas3/muestras_dso.py
python -m http.server 8814        # en otra terminal
node tools/atlas3/prueba_cielo.mjs --slug m82
```
