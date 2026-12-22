## Gabinete de tránsitos (Atlas III, propuesta 4)

En Observaciones, los tránsitos ya no son miniaturas de la gráfica: cada planeta cruza su estrella a escala (Rp/R★ y altura
del cruce del ajuste, limbo oscurecido con sus coeficientes) sobre su curva medida, y todas comparten ejes y un mando de tiempo.

| Fichero | Qué es |
|---|---|
| `obs/<slug>/curva.json` | Los datos: puntos medidos (promedios, sin la línea base), modelo, geometría y su origen. ≤ 8 KB. Va en `files`, no en `media`. |
| `tools/atlas3/transitos.py` | Valida ese JSON contra la ficha, calcula la escala común y escribe el HTML (gabinete y figura «El cruce, a escala» de cada lámina). |
| `tools/atlas3/curva_web.py` | Rehace los `curva.json` de lo ya publicado llamando a CabraTransit (`transitlab/curva_web.py`). Aquí no hay ninguna cuenta duplicada. `--comprobar` no escribe. |
| `atlas/pieza-transitos.css` · `.js` | Aspecto y movimiento. Sin JavaScript se ve igual, con el planeta a mitad de tránsito. |
| `tools/atlas3/test_transitos.py` | Batería (`python -m pytest tools/atlas3/test_transitos.py`), con mutaciones que tienen que ponerla en rojo. |

**Una observación nueva entra sola**: su paquete del buzón trae `curva.json` (lo mete CabraTransit) y `publish_from_inbox.py` lo
valida. Si no lo trae, la lámina sale en el mismo gabinete con su miniatura de siempre.

- **Orden**: de la mayor caída de brillo a la menor (la del modelo, con limbo; no es (Rp/R★)²). Sin curva, al final.
- **Mismo planeta, una casilla**: la representa la lámina con más noches y las demás se enlazan debajo.
- **Escala común** (`escalas`): un tránsito mucho más largo o profundo que los demás no la cambia; ese usa un múltiplo entero
  y lo dice («Otra escala: brillo ×4»).
- **Más de 15 planetas**: 12 a la vista y el resto en un `<details>`. Solo se mueven las casillas que están en la ventana.
- **Promedios**: el ancho cabe tres veces en el ingreso (T12); los que tienen más del doble del error habitual (casi siempre, muy pocas
  tomas) no se dibujan (`pocas_tomas` dice cuántos). Un punto fuera de la gráfica deja una barra en el borde.
- **Altura del cruce**: del ajuste propio, que parte de la geometría publicada; en un tránsito sin ingreso o sin egreso los datos no
  la fijan y se dice que es la publicada (`geometria.origen`).
- `.vt-pieza` (en `atlas2.js`, `pic()`): un SVG que hace de imagen compartida en el paso de folio.
