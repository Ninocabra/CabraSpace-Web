## Eclipse que apaga la página (Atlas III)

La lámina de un eclipse abre con una escena ligada al desplazamiento: la Luna tapa el Sol y la propia página (fondo, cabecera, orla) pasa de
papel a negro. En la totalidad solo queda la corona. Después vuelve la luz y la página recupera el modo del visitante.

| Fichero | Qué es |
|---|---|
| `obs/observaciones.json` → `scene` | Todos los datos: contactos, geometría, fotos, frases y nota. Sin este campo, la lámina sale como las demás |
| `tools/atlas3/eclipse.py` | El marcado (lo llama `build_obs_page`) |
| `atlas/pieza-eclipse.js` · `.css` | Comportamiento y aspecto |
| `tools/atlas3/contactos_nasa.py` | Horas de los cuatro contactos del 12-08-2026 con los elementos de la NASA; a 1 s de la tabla del IGN. Sirve de control |
| `tools/atlas3/contactos_eclipse.py` | Calcula contactos, ángulos y razón Luna/Sol para un lugar (necesita astropy; la web no lo usa) |
| `tools/atlas3/test_eclipse.mjs` | Pruebas en Chrome sin cabeza (con un servidor encendido; `--shots <carpeta>` deja las capturas) |

### Otro eclipse
Se añade su entrada en `observaciones.json` como la de 2026 (con `phases`: fotos recortadas igual, centradas en el Sol) y su `scene`:
- `contacts` c1-c4 en UTC. Primero, la tabla del IGN (**consultarla otra vez antes de publicar: la del 12-08-2026 la corrigió 7 s meses después**); lo que no dé, `contactos_nasa.py`. `contactos_eclipse.py` va unos 10 s adelantado: solo para los ángulos. La procedencia, en `contacts_source`.
- `start` y `end`: qué trozo se recorre (de la primera a la última fotografía).
- `moon.ratio` y `moon.contact_deg`: los da `contactos_eclipse.py`. Grados antihorarios desde la derecha con el cenit arriba. **Contrastar con
  las fotos**: valen para una montura altazimutal o una cámara nivelada; con montura ecuatorial hay que girarlos.
- `disc`: foto del Sol entero y su radio en fracción del ancho. `corona`: foto, versión grande, y centro y radio de la Luna en fracciones.
- Si el eclipse cruza las 00:00 UTC, las horas siguen contando (`24:10:00`); en pantalla sale 00:10.
- `lines`: frase desde cada hora (`{n}` = porcentaje cubierto, calculado). `note`: qué es foto, qué es dibujo y qué está interpolado.

### Reglas que no se ven
- La luz sale de los tokens de `atlas2-marco.css` §1, leídos de la hoja: si cambian allí, cambian aquí. El texto no se mezcla (a medio
  camino sería del color del papel): salta de tinta a crema donde las dos empatan (4:1).
- De noche no hay papel: la escena va del `--s2` de noche al negro.
- En carbón, la página abre en carbón y amanece con el primer desplazamiento; el cambio nunca dura menos de 0,8 s.
- Debajo de la escena, el JS pone las fases antes que la Fig. 1, para no ver la corona dos veces seguidas.
- Sin JavaScript o con «reducir movimiento» no hay escena: cabecera, corona y fases.
