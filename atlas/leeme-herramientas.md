# Fichas de herramientas (Atlas III, pieza «herramientas»)

Cada ficha de la portada y de Herramientas web es la herramienta en pequeño: un mando que se mueve y, en el resto, un solo enlace.

## Cambiar una imagen

1. En `tools/atlas3/fichas.json`, pon otra letra en `"elegida"` del sitio (10.1, 10.2, 10.4, 10.5 o 10.6). Para una foto nueva, añade una candidata con su ruta, su encuadre y su texto alternativo ES y EN.
2. `python tools/atlas3/fichas.py`
3. La cadena de siempre: `build_atlas.py`, `sync_nav.py`, `seo_inject.py`.

Para verlas todas montadas y elegir por letra: `python tools/atlas3/fichas.py --borrador` y abrir `borrador-fichas.html` desde el servidor local. No se sube.

Las rutas `nerpio:…` cuelgan de la carpeta de originales escrita en `tools/atlas3/fichas.local.json`, que no se sube porque el repo es público. Si falta el disco, se queda la imagen anterior.

## Ficheros

| Fichero | Qué es |
|---|---|
| `tools/atlas3/fichas.json` | La elección de imágenes |
| `tools/atlas3/fichas.py` | Recorta y comprime; escribe `atlas/fichas/` |
| `tools/atlas3/csw_par.mjs` | Hace el antes y después de 10.2 con la propia CabraSpace Web |
| `tools/atlas3/leer_astro.py` | Lee XISF y TIFF sin comprimir |
| `tools/atlas3/herramientas.py` | El HTML de las fichas; lo llama `build_atlas.py` |
| `atlas/pieza-herramientas.css` y `.js` | Aspecto y comportamiento |
| `tools/atlas3/prueba_fichas.mjs` | La batería: `BASE=http://localhost:PUERTO/ node tools/atlas3/prueba_fichas.mjs` |

## Qué es de verdad en cada una

- **CabraPlanes**: ejemplo a escala (`AVION` en `herramientas.py`), no un avión real.
- **CabraSpace Web**: el «antes» es el máster lineal visto con AutoSTF; el «después», gradiente ABE, neutralizar fondo y AutoGHS, pulsados en la página.
- **Astro Forecast**: `ahora.json` y `noche.json`. Techos caducados a los 75 minutos y previsión a las 12 horas: «sin dato».
- **AutoGHS**: máster lineal reducido, guardado en asinh a 8 bits, con el fondo de los tres canales igualado. Lo estira `autoghs.js`, pasada a pasada.
- **Contaminación lumínica**: estrellas del Bright Star Catalogue hasta V 5,8. Límite por clase de Bortle: el centro del intervalo de cada una y, en la 9, su tope (`BORTLE` en `fichas.py`, con sus fuentes). Se lee al pasar por el mando.
- **PixelMath-teca**: las fórmulas se comprueban contra `pixelmath.html` al generar; si alguna cambia, `build_atlas.py` se para y lo dice.

## Añadir una herramienta

Una línea en `TOOLS` de `build_atlas.py`. Sin muestra propia sale con su grabado. La rejilla no deja huecos con 5, 6, 7 u 8 fichas.
