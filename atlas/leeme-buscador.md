## Índice de materias (Atlas III, buscador, 22-XII-2026)

UN buscador para toda la web. Se abre con «/», con la lupa de la cabecera (o su línea en el cajón móvil) y desde el campo de cada catálogo,
que entra con su sección puesta (etiqueta que se quita para buscar en todo). Sustituye a los cinco buscadores sueltos que había
(Equipamiento, Software, Cursos, PixelMath-teca y Coffee Break): sus campos siguen en su sitio, pero llevan aquí.

| Fichero | Qué es |
|---|---|
| `atlas/pieza-buscador.js` · `.css` | La hoja (`<dialog class="bus">`), el teclado y las entradas. En todas las páginas: los enlaza `sync_nav.py`. |
| `atlas/pieza-buscador-motor.js` | El motor, sin DOM. Se descarga al abrir el índice. |
| `atlas/indice-es.json` · `-en.json` | Lo ESTÁTICO (láminas, herramientas, scripts, fórmulas, guías). Los escribe `tools/atlas3/indice.py`, que corre al final de `build_atlas.py`. No se editan. |
| `tools/atlas3/test_indice.mjs` | Batería del motor en Node; con `--mutar`, el control en rojo. |
| `tools/atlas3/probar_buscador.mjs` | Prueba en Chrome (teclas, foco, catálogos, `#q=`, tiempos) y capturas. |

- **Lo vivo no va en el índice**: `equipamiento.json`, `novedades.json`, `youtube_courses.json` y `fragments_data.json` los cambian los robots
  sin regenerar el HTML, así que los lee el navegador al abrir el buscador. Antes de abrirlo no se descarga nada de esto.
- **Una observación, herramienta, script o fórmula nueva** entra sola al ejecutar los tres comandos. Un catálogo nuevo: su código en `ORD`
  y `doc()` del motor, en `PAG`/`VIVO`/`TXT` de `pieza-buscador.js`, y `data-indice="…"` en su campo.
- **`<catálogo>.html#q=palabras`** filtra la lista de esa página, desde cualquier sitio. La página pregunta a `window.cabraFiltro(q)(entrada)`,
  que es la MISMA comparación del índice: por eso «Ver los 12 en la lista» enseña 12. Si el script no carga, el campo filtra como siempre.
- **`pixelmath.html#f-<id>`** abre esa fórmula. No cambies las líneas `{ id: '…', name: …` de `pixelmath*.html`: las leen `indice.py` y CabraSpace Web.
- **Cómo busca**: sin acentos ni mayúsculas, por principio de palabra, todas las palabras (Y), «M82» = «M 82», «Hα» = «Ha» = «H-alfa»,
  «OIII» = «O III», plurales, y una errata en palabras de 5 letras o más, solo si sin corregir no hay nada (y lo dice).
  Orden: secciones con la palabra en un título, luego las demás, y Software y Equipo siempre al final; dentro, primero título; en esos dos, lo reciente antes.
- **Materias sugeridas**: las calcula `topics()` con las etiquetas de los catálogos que salen en títulos de más secciones. `GENRE` solo quita
  palabras que nombran un tipo de artículo («tutorial», «novedades»).
