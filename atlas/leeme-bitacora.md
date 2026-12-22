## Bitácora por semanas (Atlas III, 22-XII-2026)

`bitacora.html` y `-en`: una página por semana ISO (de lunes a domingo), con una noticia grande, dos medianas y el resto en breve. Arriba, la
tira de densidad: una barra por semana, que también sirve para saltar.

| Fichero | Qué es |
|---|---|
| `tools/atlas3/bitacora.py` | La fusión de repetidas (`fuse`), las semanas y el primer pintado. Lo usan `build_atlas.py` y `tools/build_latest.py`. Solo librería estándar (corre en la Action). |
| `atlas/pieza-fusion.js` | Lo mismo en el navegador: ficha, fusión y filas de una lista. Repinta la lista corta de la portada (`#home-log`). |
| `atlas/pieza-bitacora.js` · `.css` | Las semanas en el navegador: repinta con los datos del día y lleva la navegación. |
| `tools/test_bitacora.py` | Compara Python y JavaScript, letra a letra, con los JSON reales. **Lo que cambie en uno cambia en el otro.** |

**Direcciones.** `#semana-2026-51` · `#semana-2026-51-equipo` · `#equipo` · `#software` · `#cursos` (EN: `#week-…`, `#equipment`, `#software`,
`#courses`; cada página entiende las dos). El botón atrás funciona. Una semana sin entradas lleva a la anterior que las tenga.

**Repetidas.** Mismo vídeo = mismo identificador de YouTube en cualquiera de sus formas de URL; en lo demás, la URL sin protocolo, `www.`,
parámetros de seguimiento ni ancla. Se funden al pintar, los JSON no se tocan. Título, resumen y enlace vienen juntos de Software; si no, de
Equipo; si no, de Cursos. El canal lo pone quien lo diga y la fecha es la más antigua. En `latest.json` van una vez, con `"kinds": ["sw", "hw"]`.

**La noticia grande**, en este orden: la marcada · la que está en Software y en Equipo · la más reciente con imagen · la más reciente. Las
medianas cambian de sección y, si no hay otra, de categoría.

- **Marcar una**: en su entrada de `equipamiento.json` o `novedades.json`, añadir `"destacada": true` (sin comillas en `true`). Con dos marcadas
  en la misma semana, la más reciente es la grande y la otra, mediana. Los robots la conservan (`test_the_robots_keep_the_mark`).
- **Ponerle imagen**: `"image": "atlas/img/lo-que-sea.webp"`, un fichero de esta web (webp, jpg o png); una dirección externa se ignora.

**Cursos.** `youtube_courses.json` no trae fecha, solo «hace 3 años». No entran en ninguna semana, salvo los que también están en Software o en
Equipo, que sí tienen día. Todos están en el filtro Cursos.

**Erratas de la traducción automática**: `ERRATAS` en `tools/sanear.py`. Solo palabras que no existen en español. Se aplica cada vez que un robot
guarda; para limpiar lo ya publicado hay que pasar `sanitize_db` por el fichero.
