## Papel, carbón y noche (Atlas III, pieza «tema»)

Tres aspectos y cuatro ajustes. **Automático** (por defecto): papel con el Sol sobre el horizonte del visitante, carbón con el Sol puesto.
Papel, Carbón y Noche elegidos a mano mandan y se recuerdan. La noche roja nunca entra sola.

| Fichero | Qué es |
|---|---|
| `atlas/tema.js` | Decide el modo y pone la clase en `<body>` antes del primer pintado. Sol (NOAA, −0,833°), tabla de zonas, temporizador, `window.CabraTema`, evento `cabra:tema` (`detail.modo`, `detail.eleccion`). |
| `atlas/atlas2.js` §3 | El menú de la cabecera. El marcado, `theme_menu()` en `tools/sync_nav.py`; los estilos, `atlas2-marco.css` §10. |
| `atlas/atlas2-marco.css` §1, §2, §6 | Los colores de cada modo, la isla de carbón y la cartulina de las fotos. |
| `tools/atlas3/zonas.py` | Escribe la tabla «zona horaria → coordenadas» dentro de `tema.js` desde el paquete `tzdata`. `--check` dice si está al día. |
| `tools/atlas3/test_sol.py`, `test_tema.mjs`, `contraste.mjs` | Pruebas (abajo). `navegador.mjs` es el Chrome que usan. |

- **Dónde está el visitante:** la zona horaria de su navegador → su ciudad de referencia. Sin permisos y sin enviar nada. Con UTC o `Etc/*` no hay ciudad:
  papel de 7 a 20 h de su reloj.
- **Por qué en `<head>` y no al abrir `<body>`:** un script externo en `<body>` deja pintar el fondo vacío mientras se descarga (medido con 1,2 s de
  retraso: fogonazo). En `<head>` nada se pinta hasta que se ejecuta. Lo enlaza `sync_nav.py`; las páginas ya no llevan script en línea.
- **Claves:** `night-vision` (`enabled`/`disabled`, la de siempre, compartida con `cabraplanes/`) es la noche y nada más. `cabra-tema` (`auto`, `papel`,
  `carbon`) es a lo que se vuelve al apagarla, aquí o allí. `cabraplanes/` no lleva papel: usa `atlas2.js` con su botón de la luna.
- **Un color nuevo:** con un token. Si en carbón es un literal, `var(--pozo, #070708)`: `--pozo`, `--sombra`, `--claro`, `--oro-rgb`, `--velo-rgb`,
  `--verde`, `--azul` y `--rojo` solo existen en papel; en carbón y en noche sale el literal.
- **Isla de carbón:** el panel de Astro Forecast, CabraSpace Web, AutoGHS, el simulador de PixelMath-teca, la lupa y lo que va sobre una foto siguen en
  carbón con la página en papel. La lista de selectores sale tres veces en `atlas2-marco.css`: añadir un sitio es añadirlo en las tres.
- **Fotos, capturas y curvas de luz:** en papel, sobre `--mat`. El fondo propio de las curvas PNG se funde con ella.

Pruebas, con un servidor en marcha:

```
python -X utf8 tools/atlas3/zonas.py --check
python -X utf8 tools/atlas3/test_sol.py                 # contra astropy; --mutar = control en rojo
node tools/atlas3/test_tema.mjs --base http://localhost:8811/     # --mutar = control en rojo
node tools/atlas3/contraste.mjs --base http://localhost:8811/     # --modo papel|carbon|noche, --w 390
```
