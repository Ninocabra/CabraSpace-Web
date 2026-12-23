# cabraspace.com: cómo se cambia esta web

Norma del proyecto. Se lee antes de tocar nada y manda sobre cualquier idea nueva. Las decisiones son de Nino, con su fecha; solo él las
cambia, y entonces se cambian aquí. El cómo técnico está en `atlas/LEEME.md` y en las notas `atlas/leeme-*.md`.

## 1. Láminas de cielo profundo (23-12-2026)

1. **Con cada imagen nueva se le pregunta a Nino cómo se abre**, siempre entre tres maneras: **relato**, **vuelo** u **hoja**. No se elige por
   él ni se publica sin su respuesta. `tools/publish_from_inbox.py` se para y hace la pregunta.
2. **El relato es la que más valora** y la que se recomienda. M82 y PK 164+31.1 van en relato.
3. Las tres se dejan preparadas para cada objeto, aunque se use una (`tools/preparar_dso.py`). Al preguntarle se le **enseñan** las tres con
   su foto, no se le describen: `python tools/atlas3/muestras_dso.py inbox/<slug>`.
4. En el relato, cada paso lleva título, encuadre y marca puestos a mano y mirados sobre la foto. Solo se marca lo que se ve en ella, y el
   texto es el relato con sus fuentes, palabra por palabra.
5. **Nada de grabados hechos a partir de una foto**, ni en las láminas ni en la portada ni en otro sitio. Se probaron y no funcionan. No se
   vuelven a proponer. Los dibujos de instrumentos y paisajes que ya adornan las páginas son otra cosa y se quedan.

## 2. Lo aprobado es el patrón (23-12-2026)

Estas piezas están bien como están. Lo nuevo de cada clase entra en ellas con sus datos, sin rediseñarlas ni hacer una variante:

| Pieza | Qué se conserva | Lo nuevo entra por |
|---|---|---|
| Eclipse | La página se apaga al bajar, con las horas reales | `scene` en `obs/observaciones.json` |
| Tránsitos | Gabinete a escala, mismos ejes, curvas medidas | `curva.json` del paquete de CabraTransit |
| Bitácora | Por semanas, cada noticia una sola vez | los robots; nada a mano |
| Herramientas | Fichas que se prueban, y un clic abre la herramienta | `TOOLS` en `build_atlas.py` y `tools/atlas3/fichas.json` |
| Papel y carbón | Cambia con la puesta de Sol en la zona del visitante; la noche roja, solo a mano | nada que hacer |

Un cambio de aspecto en cualquiera de ellas se le enseña antes de darlo por bueno.

## 3. Toda pieza nueva

1. **Escala sola:** una observación más son datos, no código. Si hoy hay dos y mañana cien, tiene que seguir siendo ligera y amena.
2. **No cansa:** lo que se abre o se anima no obliga a repetirlo, y con «menos movimiento» se queda quieto.
3. **Se lee:** contraste de 4,5 a 1 o más, y texto de lectura de 13 px o más. Los rótulos ornamentales en mayúsculas pueden ser menores.
4. **Vale en todo:** papel, carbón y noche roja; español e inglés; 390, 1440, 1920 y 3440 px. Nada se pisa ni se desborda.
5. **Cero redundancia:** una cosa se cuenta en un sitio. Nada de dos caminos a lo mismo.
6. **La foto manda.** Ningún efecto la tapa ni la sustituye.
7. **Cada dato con su fuente.** Lo no comprobado se dice; no se rellena con lo plausible.

## 4. Cómo se trabaja

1. En una rama con su copia de trabajo, nunca directamente en `main`: `main` es la web publicada.
2. Las páginas se generan. Se edita el generador y se ejecuta `build_atlas.py`, `sync_nav.py` y `seo_inject.py`, en ese orden.
3. Antes de enseñarlo: `bash tools/atlas3/pruebas.sh <url local>` en verde, revisión externa del código y **mirar las páginas**.
4. Una norma que se pueda comprobar con una prueba, se comprueba con una prueba. Las del apartado 1 están en `tools/atlas3/test_dso.py`
   (clase `Norma`) y en `tools/atlas3/prueba_cielo.mjs`.
5. **Nino lo ve y lo aprueba antes de publicar.** Sin su sí no se sube nada a `main`. Al publicar, primero se trae lo que hayan subido los
   robots y se vuelve a generar.
