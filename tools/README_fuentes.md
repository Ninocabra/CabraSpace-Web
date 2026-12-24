# Fuentes del scraper de equipamiento

El scraper (`scraper_equipment.py`) prioriza **canales oficiales de fabricantes** sobre reviewers/foros.
Las fuentes oficiales viven en **`fabricantes_fuentes.json`** y los reviewers de YouTube en `creadores.json`.

## Añadir un fabricante (canal oficial)

Edita `fabricantes_fuentes.json` y añade una entrada. Cada marca puede tener `rss`, `youtube_channel_id`, o ambos:

```json
{ "name": "Askar", "rss": "https://www.askarlens.com/blogs/news.atom", "youtube_channel_id": "UCxxxxxxxxxxxxxxxxxxxxxx" }
```

- **`rss`**: URL del feed del blog. Muchas tiendas usan Shopify → prueba `https://DOMINIO/blogs/news.atom`. Si da 404, busca el enlace "RSS" en el blog del fabricante. Es opcional.
- **`youtube_channel_id`**: el ID del canal (empieza por `UC`, 24 caracteres). Opcional.

No inventes IDs: un ID incorrecto produce un feed vacío silencioso. Verifica siempre.

## Cómo obtener el `youtube_channel_id`

El feed RSS de YouTube **solo** funciona con el ID `UC...`, no con el `@handle`. Para obtenerlo:

1. Abre el canal en tu navegador (ya tienes las cookies aceptadas, sin muro de consentimiento).
2. `Ctrl+U` (ver código fuente) → busca (`Ctrl+F`) `"channelId"` o `externalId`. El valor `UC...` es el ID.
3. Pega ese ID en el JSON y comprueba que `https://www.youtube.com/feeds/videos.xml?channel_id=UC...` devuelve XML con vídeos.

## Marcas sin canal oficial vigilado (a 22-12-2026)

Ya están: iOptron, Baader Planetarium, Bresser y Optolong (YouTube); Askar / Sharpstar (un canal conjunto).
Optolong: hasta el 24-12-2026 se leía por error `UC85vsvmySOJb-sMZP8z8lxA` («Astro Space», un canal brasileño ajeno).
Takahashi: donde anuncia es `takahashijapan.jp/feed/`, pero su robots.txt veta los programas de IA y el robot resume con IA: no se lee.

Pendientes (complétalos con el método de arriba):

- Antlia Filters
- Astro-Physics
- Sky-Watcher Global (además del USA)
- Vaonis, Dwarflab, Rainbow Astro y Pegasus Astro: su canal conocido no sirve (tabla de abajo).

## Retirado el 22-12-2026

Criterio: el feed está roto o no tiene nada en más de 18 meses. Publicar poco no basta para retirar.

| Fuente | Medida (22-12-2026) |
|---|---|
| Pegasus Astro (blog) | 200; última entrada 26-07-2024 |
| Pegasus Astro (YouTube) | 200; 0 vídeos |
| Player One (YouTube) | 200; último vídeo 11-09-2023 |
| William Optics (YouTube) | 200; último vídeo 24-11-2022 |
| Lunt Solar Systems (YouTube) | 200; último vídeo 06-05-2025 |
| QHYCCD (blog) | 404 desde el 18-12-2026; la web nueva es estática y no publica RSS |
| Vaonis (YouTube) | 200; último vídeo 21-02-2012 |
| Dwarflab (YouTube) | 200; 1 vídeo, de 14-11-2012 |
| Rainbow Astro (YouTube) | 200; último vídeo 24-04-2023 |

Planewave no se ha retirado: `planewave.com/feed/` redirige a una tienda (HTML) y la empresa publica ahora en
`https://observable.space/feed/?post_type=news` (mucho contenido corporativo; lo filtra la IA).
Lunt (blog) se mantiene aunque su única entrada es de 16-04-2025: es la única fuente oficial que queda de la marca.
QHYCCD (YouTube) se mantiene: último vídeo 08-07-2025; cumple los 18 meses el 08-01-2027.
QHYCCD Astro (YouTube) es su canal nuevo, añadido el 24-12-2026 (un vídeo, de 28-01-2026).

Probados y **no añadidos** (no son noticias de producto de astrofotografía): Vixen (`global.vixen.co.jp/en/feed/`,
avisos de mantenimiento; último producto en 2023), Atik (`atik-cameras.com/feed/`, guías de sensores, historia e
imagen de laboratorio) y Officina Stellare (`officinastellare.com/feed/`, contratos de espacio y defensa).

## Aviso de fuentes caídas (`salud_fuentes.py`)

Si una fuente lleva al menos 3 días y 8 pasadas seguidas sin dar entradas, el resumen diario añade «Fuentes con
problemas»: un aviso por caída, un recordatorio a los 14 días y un «recuperada». El aviso solo se da por enviado
si el correo sale. Estado: `tools/salud_fuentes_estado.json`. Pruebas: `python tools/test_salud_fuentes.py`.

## Prensa especializada y Google News (`prensa_fuentes.json`, desde 13-11-2026)

Los blogs oficiales publican poco (medido 13-11-2026: ≤1 entrada en 14 días en casi todos) y varios
canales oficiales de YouTube no sirven por RSS (tabla «Retirado»).
Los **anuncios de marca** llegan antes y mejor por la prensa que los cubre. Cada entrada es una consulta de
Google News (`google_news`, con `when:7d`) o un RSS de revista (`rss`). Reglas:

- **Consultas de Google News cortas** (Google corta hacia las 32 palabras; las nuestras quedan en unas 26): lo que sobra se ignora sin
  avisar, `when:7d` incluido. Medido 22-12-2026 con la consulta de marcas de 55 palabras: 35 resultados desde 2016,
  1 de la última semana; partida en tres, todos de la última semana. Máximo 5 consultas (Google da 429).
- Ventana de **7 días**, cupo de **6** por ejecución (`MAX_PRESS_ITEMS`), orden: blogs oficiales → prensa → YouTube oficial → terceros.
- Filtro (`check_press_relevance`): marca conocida en el titular **y** tipo de equipo o código de modelo (S30, Gen3…).
- Se descarta todo artículo sobre un **modelo con número ya cubierto** (reseñas y «vs» del mismo lanzamiento).
- Medios bloqueados (tiendas que inundan Google News): `PRESS_BLOCKED_PUBLISHERS` en el script.
- La fuente mostrada es el medio real (Space, Digital Camera World…), separado del titular de Google News.

## Cómo se prioriza (lógica del motor)

- Los oficiales se procesan **antes** que los terceros; dentro de oficiales, los **blogs/releases** van antes que el **YouTube oficial** (centrado en engagement).
- Ventana de antigüedad: **45 días** solo para **blogs/releases oficiales** (`MFG_BLOG_MAX_AGE_DAYS`; publican poco y un anuncio no caduca en 2 semanas), **3 días** para todo lo demás incluido el YouTube oficial, reviewers y foros. La deduplicación por URL evita re-añadir el backfill inicial.
- Filtro de ruido (`is_engagement_noise`): descarta de **cualquier** fuente el contenido de engagement (eventos, webcasts, "what's up", historias personales, "blue moon", giveaways…) antes de gastar IA. Los canales oficiales de YouTube publican mucho de esto.
- Cuota: máximo **5** items de terceros por ejecución (`MAX_OTHER_ITEMS`), reservando el resto a oficiales.
- Deduplicación por origen: un anuncio **oficial** puede entrar aunque un reviewer ya hubiera cubierto ese modelo; un vídeo de un youtuber sobre un modelo ya cubierto no se publica solo, pero se ofrece como candidata en el correo (`CURACION.md`, «repetido»); la prensa repetida se descarta. Los Askar N160, N210 y WAF solo cuentan como modelos si aparece la marca (N160 es también una nebulosa); un Newton nuevo de esa serie se añade a `_ASKAR_N` en `filtro_equipo.py`. Cada entrada guarda `source_type` (`official`/`reviewer`).
