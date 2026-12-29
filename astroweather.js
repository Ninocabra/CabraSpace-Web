/* Astro Forecast AstroCamp -- la noche de Nerpio, leida del repo publico del motor.
 *
 * El motor (CabraSpace-AstroWeather) es privado; lo que predice es publico y
 * se reescribe cada 6 h en una URL fija. Aqui no se calcula NADA de fisica: si
 * un numero no viene en el JSON, no se pinta. Una pagina que recalcula lo que
 * ilustra acaba discrepando del motor que la alimenta -- incluida la cupula,
 * que dibuja trazas ya calculadas en el servidor, no efemerides propias.
 */
(function () {
  'use strict';

  var URL_NOCHE = 'https://raw.githubusercontent.com/Ninocabra/CabraSpace-AstroWeather-Data/main/noche.json';
  /* Los sensores del sitio, aparte. `noche.json` son 660 kB y cuesta 26 s de
     calculo, asi que se rehace cada 6 h -- que es cuando llega modelo nuevo --
     mientras que esto son 1,5 kB y se reescribe cada cuarto de hora en la
     ventana en la que alguien esta decidiendo si sube al observatorio. Si no
     esta o no responde, se usa el bloque que viene dentro de la noche: es el
     mismo formato, solo que mas viejo. */
  var URL_AHORA = 'https://raw.githubusercontent.com/Ninocabra/CabraSpace-AstroWeather-Data/main/ahora.json';
  var REPO = 'https://github.com/Ninocabra/CabraSpace-AstroWeather-Data';

  var PIE_ES = 'Previsión del motor propio de CabraSpace, calculada para AstroCamp (Nerpio). Cada número viaja con su procedencia dentro del ' +
    '<a href="' + URL_NOCHE + '" target="_blank" rel="noopener">JSON público</a> (' +
    '<a href="' + REPO + '" target="_blank" rel="noopener">repositorio</a>), que se reescribe cada 6 h. ' +
    'Proyecto personal en desarrollo, no un servicio meteorológico: <strong>no lo uses para decisiones de seguridad</strong>. ' +
    'Catálogo de objetos derivado de <a href="https://github.com/mattiaverga/OpenNGC" target="_blank" rel="noopener">OpenNGC</a> (Mattia Verga), CC BY-SA 4.0.';

  var PIE_EN = 'Forecast from the CabraSpace engine, computed for AstroCamp (Nerpio, Spain). Every number carries its provenance inside the ' +
    '<a href="' + URL_NOCHE + '" target="_blank" rel="noopener">public JSON</a> (' +
    '<a href="' + REPO + '" target="_blank" rel="noopener">repository</a>), rewritten every 6 h. ' +
    'A personal project under development, not a weather service: <strong>do not use it for safety decisions</strong>. ' +
    'Object catalogue derived from <a href="https://github.com/mattiaverga/OpenNGC" target="_blank" rel="noopener">OpenNGC</a> (Mattia Verga), CC BY-SA 4.0.';

  var T = {
    es: {
      cargando: 'Consultando la previsión…',
      error: 'No se ha podido leer la previsión ahora mismo. Se actualiza cada 6 horas; vuelve a intentarlo en un rato.',
      titulo: 'AstroCamp, <span>esta noche</span>',
      sitio: 'AstroCamp · Nerpio (Albacete) · 1.650 m · MPC I79',
      probTitulo: 'Condiciones, no comportamiento',
      abierto: 'Abierto', cerrado: 'Cerrado',
      ventana: 'ventana', local: 'local', localLargo: 'hora local de AstroCamp',
      veredictoTitulo: 'De dónde sale esta palabra',
      franjaTitulo: 'Cómo evoluciona la noche',
      vistaBoveda: 'Bóveda', vistaCupula: 'Cúpula 3D',
      sinDatoDesde: 'sin dato desde',
      sinNubes: 'La rejilla de nubes no llegó en la pasada que generó esta noche, así que la cúpula NO dibuja nubes: un cielo limpio aquí no significa que lo esté. Las franjas de arriba sí llevan la nubosidad prevista, que viene por otro camino.',
      vistaNota: 'La misma noche con otra proyección: la bóveda mira hacia arriba, con el cenit en el centro; la cúpula te pone de pie en AstroCamp mirando al horizonte. Arrastra para girar.',
      franjaHoy: 'Hoy', franjaManana: 'Mañana',
      franjaLuna: 'Luna', franjaNubes: 'nubes',
      franjaSinNube: 'cobertura esperada (WeatherNext, calibrada)',
      franjaOscura: 'oscuridad astronómica',
      franjaNota: 'Cada franja va del ocaso al orto y su ancho es la duración real de esa noche. ' +
        'El color es la nubosidad prevista hora a hora — verde despejado, ámbar parcial, rojo cubierto — ' +
        'y los números son el porcentaje de nubes cuando pasa del 20 %. Sobre esa base negra se suma cada estorbo ' +
        'con el color que tiene en la cúpula: gris la nube, azul la Luna, rojo la calima, amarillo el crepúsculo. ' +
        'Cuanto más claro, más tapado el cielo. La línea de abajo marca las horas en las que el motor dice que ' +
        'quien limita es la Luna, y la de arriba es el seeing: casi invisible cuando es bueno, clara cuando ' +
        'pasa de 1,9 segundos de arco. La zona central es la oscuridad astronómica. '+
        'Las horas del dibujo van en UTC, como todo lo medido de esta página; pasando '+
        'el ratón por encima sale la hora local de AstroCamp.',
      ahoraTechos: 'Ahora · techos abiertos', noResponde: 'no responde', lecturaRetrasada: 'lectura retrasada', retrasado: 'SIN ACTUALIZAR',
      deN: 'de', techosPl: 'techos',
      probCorta: 'de probabilidad de abrir',
      probCortaDespejado: 'de probabilidad de cielo despejado',
      techoEstaNoche: 'Esta noche', techoManana: 'Mañana',
      sinDatoTechos: 'el sitio no lo está diciendo ahora',
      techosTitulo: 'Esto es medida, no previsión',
      techosNota: 'Cuántos techos hay abiertos AHORA MISMO en el observatorio, leído de su propia página. No es una previsión ni tiene nada que ver con la de al lado: es lo que está pasando. Que estén cerrados de día es lo normal, y que estén abiertos es la señal más fuerte que hay de que la noche está saliendo bien — la abren personas que están mirando el cielo.',
      horasUtiles: 'h utilizables esperadas',
      horasUtilesOscuras: 'de ellas en oscuridad astronómica',
      horasTitulo: 'Por qué son dos números',
      horasExplica: 'La primera cuenta toda la ventana del producto, del ocaso menos una hora al orto más una, así que incluye el crepúsculo: por eso puede pasar de las horas de oscuridad astronómica. En crepúsculo se hace planetaria y objetos brillantes, no cielo profundo. La segunda es la parte que cae dentro de la oscuridad de verdad, y es la que cuenta para campo profundo.',
      noche: 'Noche del', luna: 'Luna', oscuridad: 'Oscuridad astronómica',
      cielo: 'Cielo más oscuro', seeing: 'Seeing', transparencia: 'Transparencia',
      tipico: 'típico',
      iluminada: 'iluminada', sinCalibrar: 'estimación sin calibrar',
      calima: 'calima', sinPolvo: 'sin desglose de polvo',
      horas: 'h', magArc: 'mag/arcsec²',
      consejos: 'Qué hacer esta noche',
      adquisicion: 'Por filtro y técnica', familias: 'Por familia de objeto',
      otros: 'Y además',
      referencias: 'De dónde sale cada consejo',
      perfil: 'Altura sobre el horizonte durante la noche',
      pulsaPerfil: 'Pulsa en el gráfico para ver qué pasa a esa hora.',
      aEsaHora: 'A las', altura: 'altura', rinde: 'rendimiento',
      limitaPor: 'limita', bajoHorizonte: 'bajo el horizonte',
      bajoMinimo: 'demasiado bajo para observar', cieloAhora: 'cielo',
      esDeDia: 'todavía es de día', solA: 'Sol a',
      yAdemas: 'y además el objeto está a', yTampocoNoche: 'y tampoco es noche cerrada',
      limita: { c: 'el cielo', l: 'la Luna', f: 'el fondo', a: 'la altura',
                n: 'nada', '-': 'la altura', x: 'sin puntuar' },
      sensores: 'Ahora mismo en AstroCamp',
      sinSensores: 'Los sensores del sitio no responden en este momento.',
      fotometro: 'Cielo medido', calibrado: 'calibrado',
      temp: 'Temperatura', humedad: 'Humedad', rocio: 'Margen de rocío',
      viento: 'Viento', presion: 'Presión', cieloIR: 'Cielo (IR)',
      indice: 'Índice de nubes', techos: 'Techos abiertos', seguridad: 'Estado',
      medidoHace: 'Medido hace', minutos: 'min', horasHace: 'h', viejo: 'lectura antigua',
      delArchivo: 'Completado desde nuestro archivo:',
      campos: { temperatura: 'temperatura', humedad: 'humedad', viento_ms: 'viento',
                presion: 'presión', punto_rocio: 'punto de rocío',
                cielo_ir: 'cielo IR', cielo_indice: 'índice de nubes' },
      afuera: 'Mirar afuera',
      afueraTitulo: 'Tres ventanas, y cada una contesta otra cosa',
      afueraNota: 'Las dos de arriba son MEDIDA y la de abajo es MODELO, y no conviene mezclarlas. ' +
        'La cámara dice qué hay sobre el observatorio ahora mismo, con segundos de retraso. El satélite ' +
        'dice qué hay sobre 800 km alrededor, con unos veinte minutos, que es lo que tarda EUMETSAT en ' +
        'procesar la imagen. El mapa no dice qué hay: dice qué se espera — y es la única de las tres ' +
        'que se puede equivocar.',
      sitio: 'AstroCamp',
      vistaPropia: 'Previsión', vistaCamara: 'En directo',
      mapaAhora: 'ahora', mapaReproducir: 'Reproducir', mapaPausar: 'Pausar',
      fuentePrevisto: 'Lo que se ESPERA · ECMWF',
      mapaNoche: 'Ir a la noche', mapaOscura: 'oscuridad astronómica',
      mapaCrepusculo: 'crepúsculo',
      nubesPie: '<b>El mapa.</b> Nubes previstas por el ECMWF, pintadas por nosotros. Fondo sin nubes: ' +
        '<a href="https://worldview.earthdata.nasa.gov/" target="_blank" rel="noopener">NASA EOSDIS GIBS</a>.',
      nubesSin: 'La previsión de nubes no ha llegado; se queda el satélite solo.',
      nubesTitulo: 'Por qué este mapa es nuestro y no de nadie',
      nubesNota: 'UNA SOLA FUENTE CADA VEZ, y la barra es el interruptor. En «ahora» ves el Meteosat limpio, ' +
        'sin nada encima: es una medida y no necesita ayuda. En cuanto avanzas una hora el satélite se apaga ' +
        '— no sabe lo que viene — y aparece el campo previsto del ECMWF sobre la costa dibujada por ' +
        'nosotros. Así nunca hay dos nubes discutiendo: la foto del presente no se mezcla con el pronóstico ' +
        'del futuro. El campo se ve suave porque LO ES: la resolución efectiva del modelo es aún más gruesa ' +
        'que su rejilla de 39 km, y afilarlo sería inventar detalle. La rejilla la publica el motor, no la ' +
        'baja tu navegador: son 465 puntos y el proveedor cobra por punto. La celda del centro es AstroCamp ' +
        'exacto, no una interpolación. Y donde el modelo no manda valor se ve una trama dorada, que ' +
        'significa «aquí no sabemos» y NO «aquí está despejado». ' +
        'LAS FLECHAS son el viento, y su color no es una escala inventada para el mapa: sale de los ' +
        'mismos umbrales de racha con los que el motor decide si se abre. Oro apagado es contexto; ' +
        'ámbar, rachas por encima de 30 km/h, donde el guiado sufre en focal larga; rojo, por encima de ' +
        '40, donde el techo cierra. Apuntan con el viento medio y se pintan con la racha: la dirección la ' +
        'marca el flujo, pero lo que cierra el techo es el golpe.',
      camaraAlt: 'Cámara todo-cielo de AstroCamp, en directo',
      camaraTitulo: 'Esto es la comprobación, no la previsión',
      camaraNota: 'La cámara todo-cielo del propio observatorio, en directo y refrescada cada minuto. ' +
        'La hora escrita arriba a la derecha es UTC y la pone la cámara, no esta página: si alguna vez se ' +
        'queda congelada, la propia imagen lo dice. Es la forma más directa de auditar el panel entero — ' +
        'si hay nube, se ve, y no hay que creerse ningún número.',
      camaraPie: '<b>La cámara.</b> Todo-cielo de AstroCamp (Nerpio), en directo.' +
        '<span class="aw-hora" id="aw-cam-hora"></span>',
      camaraHora: 'Fotograma de las {h} UTC · hace {m} min',
      camaraCongelada: 'Fotograma de las {h} UTC · la cámara llevaba {m} min sin refrescar',
      camaraVieja: 'Fotograma de las {h} UTC · leído hace {m} min',
      camaraCaida: 'La cámara no responde ahora mismo.',
      elegir: 'Qué quieres apuntar',
      recoTitulo: 'Recomendados para esta noche', evaluados: 'evaluados', alt: 'alt',
      clases: { narrowband: 'Banda estrecha', normal: 'Banda ancha normal',
                bajo_contraste: 'Bajo contraste', extremo_contraste: 'Contraste extremo',
                compacto_resolucion: 'Compactos, manda el seeing' },
      buscar: 'Busca un objeto: M31, Velo, NGC 7000…',
      sinResultados: 'Ningún objeto del catálogo coincide.',
      pista: 'Escribe el nombre de un objeto para ver su recorrido sobre la cúpula de esta noche y qué condiciones le tocan.',
      recorrido: 'Recorrido sobre la cúpula',
      horaCupula: 'Hora', maxAlt: 'Altura máxima', sepLuna: 'Separación a la Luna',
      mejorHora: 'Mejor momento', sobreMin: 'Horas sobre el mínimo',
      siDespeja: 'h si despeja', esperadas: 'h esperadas',
      pie: PIE_ES, generado: 'Generado',
      notaViento: 'La puerta de viento no está calibrada y el modelo se queda corto: trata el veredicto de abrir como optimista en viento.',
      notaVientoTitulo: 'La puerta de viento',
      tercil: { favorable: 'favorable', normal: 'normal', desfavorable: 'desfavorable' },
      veredicto: { recomendado: 'recomendado', posible: 'posible',
                   'poco rentable': 'poco rentable', 'no observable': 'no observable' },
      severidad: { evitar: 'evitar', aprovecha: 'aprovecha', cuidado: 'cuidado' },
      reproducir: 'Reproducir la noche', pausar: 'Pausar',
      quitar: 'Quitar', siDespejaCorto: 'si despeja',
      meridiano: 'meridiano', maxCorto: 'máx', minCorto: 'mín',
      minimo: 'de la Luna, mínimo', lunaCerca: 'la Luna manda en el encuadre',
      lunaAbajo: 'Luna bajo el horizonte',
      buscarFuera: 'Buscar «%s» en SIMBAD', resolviendo: 'Resolviendo…',
      noResuelto: 'SIMBAD no conoce ese nombre.',
      porCoordenadas: 'O escribe coordenadas: «10 45 03 -59 41 04» o «161.26 -59.68»',
      coordsMal: 'No entiendo esas coordenadas.',
      sinPuntuar: 'Objeto externo: la altura es geometría y sale del mismo tiempo sidéreo que la cúpula, pero el motor NO lo ha puntuado — no hay horas de SNR ni veredicto para él.',
      sinTrazaTitulo: 'De dónde sale esta curva',
      sinTraza: 'El motor lo puntúa, pero su recorrido no viaja en el fichero: solo los mejores de la noche lo llevan. La curva de altura y la separación a la Luna se calculan aquí, con el mismo tiempo sidéreo que la cúpula. Por eso el detalle de cada instante dice a qué altura está y qué cielo hay, pero no cuánto rinde ni qué lo limita.',
      horasQueTitulo: 'Qué son estas horas',
      horasQueSon: 'No son las horas que el objeto pasa sobre el horizonte: son las que RINDEN. Cada instante rinde más o menos según lo que le dejan el fondo de cielo, la altura, el seeing y el polvo o la bruma del aire: el 100 % es lo que da una hora de referencia de este sitio, y con un seeing mejor de lo habitual los objetos con detalle fino pueden superarlo. Luego se suman — dos horas malas pueden valer menos que una buena, y lo que sale son horas equivalentes a esa hora de referencia. «Si despeja» significa dando el cielo por despejado, sin descontar la probabilidad de nubes: es el techo de la noche para este objeto. Un cero no es un fallo de la cuenta — es que ni despejando del todo cuaja, y la frase de debajo dice qué lo impide.',
      coordenadas: 'coordenadas',
      clave: 'Qué color es qué cielo',
      claveTitulo: 'Cómo se lee la bóveda',
      claveSinPolvo: 'Sin desglose de polvo esta noche: el rojo sale corto. Sin saber qué parte del aerosol es polvo, se corrige entero por la altura del sitio como si fuera capa límite, y el polvo va por encima — el cielo se pinta más limpio de lo que está.',
      claveNota: 'El negro es el cielo más oscuro que da este sitio; encima solo se pinta lo que estorba, y su color dice qué es: azul la Luna, gris las nubes, rojo la calima, amarillo el día. En las nubes, cuanto más claras más tapan. El número es la magnitud por segundo de arco al cuadrado, y en la nube espesa engaña a propósito: sin ciudad debajo la nube OSCURECE el cielo — se traga el airglow en vez de reflejar farolas, medido aquí sobre 4.690 horas — así que sale oscurísimo y a la vez inservible.',
      muestras: {
        oscura: 'Lo más oscuro que da', lunaCerca: 'Luna llena, a 10°',
        lunaLejos: 'Luna llena, a 97°', nubeFina: 'Cirro fino (30 %)',
        nubeEspesa: 'Estrato espeso (90 %)', calima: 'Calima', dia: 'Día'
      },
      cupula: {
        luna: 'Luna',
        fueraModelo: 'DE DÍA — FUERA DEL MODELO',
        fueraModeloNota: 'el ajuste de crepúsculo llega hasta −8° de altura solar',
        cardinales: [[0, 'N'], [45, 'NE'], [90, 'E'], [135, 'SE'],
                     [180, 'S'], [225, 'SO'], [270, 'O'], [315, 'NO']]
      },
      transp: null
    },
    en: {
      cargando: 'Fetching the forecast…',
      error: 'The forecast could not be read right now. It refreshes every 6 hours; try again shortly.',
      titulo: 'AstroCamp, <span>tonight</span>',
      sitio: 'AstroCamp · Nerpio (Albacete, Spain) · 1,650 m · MPC I79',
      probTitulo: 'Conditions, not behaviour',
      abierto: 'Open', cerrado: 'Closed',
      ventana: 'window', local: 'local', localLargo: 'AstroCamp local time',
      veredictoTitulo: 'Where this word comes from',
      franjaTitulo: 'How the night unfolds',
      vistaBoveda: 'Zenith', vistaCupula: '3D dome',
      sinDatoDesde: 'no data since',
      sinNubes: 'The cloud grid did not arrive in the pass that generated tonight, so the dome draws NO clouds: a clear sky here does not mean the sky is clear. The strips above do carry the cloud forecast, which comes by another route.',
      vistaNota: 'The same night in another projection: the zenith view looks straight up, with the zenith at the centre; the dome puts you standing at AstroCamp looking at the horizon. Drag to turn.',
      franjaHoy: 'Tonight', franjaManana: 'Tomorrow',
      franjaLuna: 'Moon', franjaNubes: 'clouds',
      franjaSinNube: 'expected cover (WeatherNext, calibrated)',
      franjaOscura: 'astronomical darkness',
      franjaNota: 'Each strip runs from sunset to sunrise and its width is that night’s real duration. ' +
        'Colour is the hourly cloud forecast — green clear, amber partial, red overcast — and the numbers are ' +
        'cloud cover when it goes above 20%. Over that black base each obstacle adds its own dome colour: grey for ' +
        'cloud, blue for the Moon, red for dust, yellow for twilight. The lighter it gets, the more blocked the ' +
        'sky. The lower line marks the hours where the engine says the Moon is the limit, and the upper one is ' +
        'seeing: nearly invisible when good, clear once it passes 1.9 arcseconds. The central zone is ' +
        'astronomical darkness. All hours on the strip are UTC, like everything '+
        'measured on this page; hover over one to get AstroCamp local time.',
      ahoraTechos: 'Now · roofs open', noResponde: 'not responding', lecturaRetrasada: 'reading delayed', retrasado: 'NOT UPDATED',
      deN: 'of', techosPl: 'roofs',
      probCorta: 'chance of opening',
      probCortaDespejado: 'chance of clear sky',
      techoEstaNoche: 'Tonight', techoManana: 'Tomorrow',
      sinDatoTechos: 'the site is not reporting it right now',
      techosTitulo: 'This is measurement, not forecast',
      techosNota: 'How many roofs are open AT THIS MOMENT at the observatory, read from its own page. It is not a forecast and has nothing to do with the one next to it: it is what is happening. Closed during the day is normal, and open is the strongest signal there is that the night is turning out well — they are opened by people who are looking at the sky.',
      horasUtiles: 'h of expected usable time',
      horasUtilesOscuras: 'of them in astronomical darkness',
      horasTitulo: 'Why there are two numbers',
      horasExplica: 'The first counts the whole product window, from one hour before sunset to one hour after sunrise, so it includes twilight: that is why it can exceed the hours of astronomical darkness. Twilight is for planetary and bright targets, not deep sky. The second is the part that falls inside real darkness, and that is the one that counts for deep sky.',
      noche: 'Night of', luna: 'Moon', oscuridad: 'Astronomical darkness',
      cielo: 'Darkest sky', seeing: 'Seeing', transparencia: 'Transparency',
      tipico: 'typical',
      iluminada: 'illuminated', sinCalibrar: 'uncalibrated estimate',
      calima: 'dust haze', sinPolvo: 'no dust breakdown',
      horas: 'h', magArc: 'mag/arcsec²',
      consejos: 'What to do tonight',
      adquisicion: 'By filter and technique', familias: 'By object family',
      otros: 'And also',
      referencias: 'Where each piece of advice comes from',
      perfil: 'Altitude above the horizon through the night',
      pulsaPerfil: 'Click the chart to see what happens at that hour.',
      aEsaHora: 'At', altura: 'altitude', rinde: 'yield',
      limitaPor: 'limited by', bajoHorizonte: 'below the horizon',
      bajoMinimo: 'too low to observe', cieloAhora: 'sky',
      esDeDia: 'still daytime', solA: 'Sun at',
      yAdemas: 'and the target is at', yTampocoNoche: 'and it is not full night either',
      limita: { c: 'the sky', l: 'the Moon', f: 'the background', a: 'altitude',
                n: 'nothing', '-': 'altitude', x: 'not scored' },
      sensores: 'Right now at AstroCamp',
      sinSensores: 'The site sensors are not responding at the moment.',
      fotometro: 'Measured sky', calibrado: 'calibrated',
      temp: 'Temperature', humedad: 'Humidity', rocio: 'Dew margin',
      viento: 'Wind', presion: 'Pressure', cieloIR: 'Sky (IR)',
      indice: 'Cloud index', techos: 'Roofs open', seguridad: 'Status',
      medidoHace: 'Measured', minutos: 'min ago', horasHace: 'h ago', viejo: 'stale reading',
      delArchivo: 'Filled in from our archive:',
      campos: { temperatura: 'temperature', humedad: 'humidity', viento_ms: 'wind',
                presion: 'pressure', punto_rocio: 'dew point',
                cielo_ir: 'sky IR', cielo_indice: 'cloud index' },
      afuera: 'Look outside',
      afueraTitulo: 'Three windows, each answering something different',
      afueraNota: 'The top two are MEASUREMENT and the bottom one is MODEL, and they should not be read ' +
        'alike. The camera says what is over the observatory right now, seconds behind. The satellite says ' +
        'what is over 800 km around it, about twenty minutes behind — the time EUMETSAT takes to process ' +
        'the image. The map does not say what is there: it says what is expected, and it is the only one ' +
        'of the three that can be wrong.',
      sitio: 'AstroCamp',
      vistaPropia: 'Forecast', vistaCamara: 'Live',
      mapaAhora: 'now', mapaReproducir: 'Play', mapaPausar: 'Pause',
      fuentePrevisto: 'What is EXPECTED · ECMWF',
      mapaNoche: 'Jump to the night', mapaOscura: 'astronomical darkness',
      mapaCrepusculo: 'twilight',
      nubesPie: '<b>The map.</b> ECMWF forecast cloud, drawn by us. Cloud-free background: ' +
        '<a href="https://worldview.earthdata.nasa.gov/" target="_blank" rel="noopener">NASA EOSDIS GIBS</a>.',
      nubesSin: 'The cloud forecast did not arrive; the satellite is shown on its own.',
      nubesTitulo: 'Why this map is ours and nobody else’s',
      nubesNota: 'ONE SOURCE AT A TIME, and the slider is the switch. At “now” you see the satellite ' +
        'clean, with nothing on top: it is a measurement and needs no help. The moment you step one hour ' +
        'forward the satellite switches off — it does not know what is coming — and the ECMWF forecast ' +
        'field appears over a coastline we draw ourselves. That way there are never two clouds arguing: ' +
        'the photograph of the present is not mixed with the forecast of the future. The field looks ' +
        'smooth because IT IS: the model’s effective resolution is coarser still than its 39 km grid, and ' +
        'sharpening it would be inventing detail. The grid is published by the engine, not fetched by your ' +
        'browser: it is 465 points and the provider charges per point. The centre cell is AstroCamp exactly, ' +
        'not an interpolation. And where the model sends no value you see a gold hatch, which means “we ' +
        'do not know here” and NOT “it is clear here”. ' +
        'THE ARROWS are the wind, and their colour is not a scale invented for the map: it comes from the ' +
        'same gust thresholds the engine opens the roof by. Dim gold is context; amber, gusts above ' +
        '30 km/h, where guiding suffers at long focal length; red, above 40, where the roof closes. They ' +
        'point with the mean wind and are coloured by the gust: the flow sets the direction, but it is ' +
        'the gust that closes the roof.',
      camaraAlt: 'AstroCamp all-sky camera, live',
      camaraTitulo: 'This is the check, not the forecast',
      camaraNota: 'The observatory’s own all-sky camera, live and refreshed every minute. The timestamp ' +
        'burned into the top right is UTC and comes from the camera, not from this page: if it ever freezes, ' +
        'the image itself says so. It is the most direct way to audit the whole panel — if there is cloud, ' +
        'you can see it, and you do not have to believe any number.',
      camaraPie: '<b>The camera.</b> AstroCamp all-sky (Nerpio, Spain), live.' +
        '<span class="aw-hora" id="aw-cam-hora"></span>',
      camaraHora: 'Frame from {h} UTC · {m} min ago',
      camaraCongelada: 'Frame from {h} UTC · the camera had not refreshed for {m} min',
      camaraVieja: 'Frame from {h} UTC · read {m} min ago',
      camaraCaida: 'The camera is not responding right now.',
      elegir: 'What do you want to shoot',
      recoTitulo: 'Recommended for tonight', evaluados: 'scored', alt: 'alt',
      clases: { narrowband: 'Narrowband', normal: 'Plain broadband',
                bajo_contraste: 'Low contrast', extremo_contraste: 'Extreme contrast',
                compacto_resolucion: 'Compact, seeing rules' },
      buscar: 'Search an object: M31, Veil, NGC 7000…',
      sinResultados: 'No catalogue object matches.',
      pista: 'Type an object name to see its path across tonight’s dome and the conditions it gets.',
      recorrido: 'Path across the dome',
      horaCupula: 'Time', maxAlt: 'Peak altitude', sepLuna: 'Moon separation',
      mejorHora: 'Best moment', sobreMin: 'Hours above minimum',
      siDespeja: 'h if it clears', esperadas: 'h expected',
      pie: PIE_EN, generado: 'Generated',
      notaViento: 'The wind gate is uncalibrated and the model runs low: treat the open/close verdict as optimistic on wind.',
      notaVientoTitulo: 'The wind gate',
      tercil: { favorable: 'favourable', normal: 'typical', desfavorable: 'poor' },
      veredicto: { recomendado: 'recommended', posible: 'possible',
                   'poco rentable': 'low yield', 'no observable': 'not observable' },
      severidad: { evitar: 'avoid', aprovecha: 'make the most of it', cuidado: 'watch out' },
      reproducir: 'Play the night', pausar: 'Pause',
      quitar: 'Remove', siDespejaCorto: 'if it clears',
      meridiano: 'meridian', maxCorto: 'max', minCorto: 'min',
      minimo: 'from the Moon, minimum', lunaCerca: 'the Moon owns the frame',
      lunaAbajo: 'Moon below the horizon',
      buscarFuera: 'Look up “%s” in SIMBAD', resolviendo: 'Resolving…',
      noResuelto: 'SIMBAD does not know that name.',
      porCoordenadas: 'Or type coordinates: “10 45 03 -59 41 04” or “161.26 -59.68”',
      coordsMal: 'I cannot read those coordinates.',
      sinPuntuar: 'External target: the altitude is geometry, from the same sidereal time as the dome, but the engine has NOT scored it — no SNR hours and no verdict.',
      sinTrazaTitulo: 'Where this curve comes from',
      sinTraza: 'The engine does score it, but its track does not travel in the file: only the best of the night carry one. The altitude curve and the Moon separation are computed here, from the same sidereal time as the dome. That is why the per-moment detail gives altitude and sky but no yield and no limiting factor.',
      horasQueTitulo: 'What these hours are',
      horasQueSon: 'Not the hours the target spends above the horizon: the hours it YIELDS. Every moment yields more or less depending on what the sky background, the altitude, the seeing and any dust or haze in the air allow: 100 % is what a reference hour at this site gives, and when the seeing is better than usual, targets with fine detail can exceed it. Those moments are then added up — two poor hours can be worth less than one good one, and the result is hours equivalent to that reference hour. “If it clears” means taking the sky as clear, without discounting the chance of cloud: it is the ceiling of the night for this target. A zero is not a broken sum — it means it does not come through even under a fully clear sky, and the line below says what stops it.',
      coordenadas: 'coordinates',
      clave: 'Which colour is which sky',
      claveTitulo: 'How to read the dome',
      claveSinPolvo: 'No dust breakdown tonight: the red comes out short. With no split of the aerosol, all of it is corrected for site altitude as if it were boundary layer, and dust rides above — the sky is painted cleaner than it is.',
      claveNota: 'Black is the darkest sky this site gives; on top of it only what gets in the way is painted, and its colour says which: blue the Moon, grey the cloud, red the dust haze, yellow the daylight. For cloud, the paler the more it blocks. The number is the magnitude per square arcsecond, and on thick cloud it misleads on purpose: with no city below, cloud DARKENS the sky — it swallows the airglow instead of reflecting streetlights, measured here over 4,690 hours — so it reads very dark and is useless all the same.',
      muestras: {
        oscura: 'The darkest it gets', lunaCerca: 'Full Moon, 10° away',
        lunaLejos: 'Full Moon, 97° away', nubeFina: 'Thin cirrus (30%)',
        nubeEspesa: 'Thick stratus (90%)', calima: 'Dust haze', dia: 'Daytime'
      },
      cupula: {
        luna: 'Moon',
        fueraModelo: 'DAYTIME — OUTSIDE THE MODEL',
        fueraModeloNota: 'the twilight fit only reaches −8° of solar altitude',
        cardinales: [[0, 'N'], [45, 'NE'], [90, 'E'], [135, 'SE'],
                     [180, 'S'], [225, 'SW'], [270, 'W'], [315, 'NW']]
      },
      transp: [
        ['noche transparente', 'clear night'],
        ['transparencia media', 'medium transparency: fine for narrowband, not for deep broadband'],
        ['transparencia pobre', 'poor transparency'],
        ['calima', 'dust haze: milky sky, less contrast and faint targets do not build up']
      ],
      /* Las frases de `_reason` (targets.py) que explican el veredicto de cada objeto. Van aqui y no en
         el JSON con `_en` porque son mil objetos por noche con una docena de frases. Cada patron casa la
         frase ENTERA: si el motor la cambia, sale en castellano, nunca una traduccion a medias. */
      porque: [
        [/^no sube de (\d+) grados esta noche$/, 'it does not rise above $1° tonight'],
        [/^la Luna pasa a (\d+) grados: imposible para SB extremo$/,
          'the Moon passes $1° away: impossible for extremely low surface brightness'],
        [/^calima: los objetos extensos y débiles no cuajan$/,
          'dust haze: extended, faint targets do not come through'],
        [/^seeing desfavorable: los detalles finos se pierden$/, 'poor seeing: fine detail is lost'],
        [/^en OIII el cielo no llega a ([\d.]+) mag\/arcsec2 esta noche: las planetarias grandes no cuajan$/,
          'in OIII the sky does not reach $1 mag/arcsec² tonight: large planetary nebulae do not come through'],
        [/^el cielo no baja de ([\d.]+) mag\/arcsec2 esta noche: esta clase no cuaja$/,
          'the sky does not get as dark as $1 mag/arcsec² tonight: this class does not come through'],
        [/^poca altura o cielo demasiado brillante para rendir$/, 'too low, or the sky too bright, to yield much'],
        [/^([\d.]+) h equivalentes en OIII si despeja, ya contado el aerosol, que pide ([\d.]+) veces el tiempo de una noche sin él: mejor otra$/,
          '$1 equivalent hours in OIII if it clears, aerosol already counted: it takes $2 times as long as on a night without it; better another night'],
        [/^([\d.]+) h equivalentes si despeja$/, '$1 equivalent hours if it clears'],
        [/^([\d.]+) h equivalentes en OIII si despeja$/, '$1 equivalent hours in OIII if it clears'],
        [/^([\d.]+) h equivalentes si despeja, ya descontado el (\d+) % que quita el aerosol$/,
          '$1 equivalent hours if it clears, after the $2% taken by aerosol'],
        [/^([\d.]+) h equivalentes en OIII si despeja, ya descontado el (\d+) % que quita el aerosol$/,
          '$1 equivalent hours in OIII if it clears, after the $2% taken by aerosol']
      ]
    }
  };

  var ESCAPES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' };
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return ESCAPES[c]; }); }

  /* «M 31», «M31», «m  31» y «Messier 31» son el mismo objeto para quien
     escribe, y «ngc7000» tambien. Sin normalizar habia que acertar con la
     forma exacta del alias publicado, que es pedirle al visitante que adivine
     como lo escribimos nosotros. */
  function normaliza(texto) {
    return String(texto).toLowerCase().replace(/\s+/g, '').replace(/^messier/, 'm');
  }

  function num(v, d) {
    return (typeof v === 'number' && isFinite(v)) ? v.toFixed(d === undefined ? 1 : d) : null;
  }

  /* CONVERTIR DE UNIDAD ANTES DE COMPROBAR ES COMO UNA AUSENCIA SE VUELVE UN
     CERO. `num` protege bien -- devuelve null para lo que no es numero -- pero
     en JavaScript `null * 3.6` es 0, y para cuando `num` lo mira ya es un
     numero perfectamente valido. La noche del 31-08-2026 AstroCamp dejo de
     responder, `viento_ms` llego a null y el panel publico "VIENTO 0 km/h": el
     campo que alimenta la puerta de seguridad, diciendo calma absoluta cuando
     lo que habia era silencio. Es la tercera vez que este proyecto pinta la
     ausencia de dato como dato, y las tres en un sitio distinto. */
  function kmh(ms) {
    return (typeof ms === 'number' && isFinite(ms)) ? ms * 3.6 : null;
  }

  function fecha(iso, lang) {
    var d = new Date(iso.length === 10 ? iso + 'T12:00:00Z' : iso);
    if (isNaN(d.getTime())) { return esc(iso); }
    return d.toLocaleDateString(lang === 'en' ? 'en-GB' : 'es-ES',
      { weekday: 'long', day: 'numeric', month: 'long' });
  }

  /* NINGUNA HORA SIN ZONA, Y LA ZONA NO ES LA DEL VISITANTE.
     Hasta el 22-09-2026 `hora()` daba la hora del NAVEGADOR y la escribia sin
     etiqueta, dos cosas mal a la vez. Mal la etiqueta, porque la pagina esta
     llena de horas en UTC -- los sensores, el fotograma de la camara, el sello
     del JSON -- y una sin marcar al lado de otra marcada se lee como la misma
     cosa: "ventana 05:00-07:00" pegado a "10:30 UTC" invita a restar dos horas
     que ya estaban restadas. Y mal la zona, porque quien abre esto desde
     Chile veia la noche de Nerpio corrida seis horas.

     Asi que: `hora` es UTC, que es la convencion del motor y de todo lo
     medido, y `horaSitio` es la del observatorio -- Europe/Madrid, fija, no la
     del visitante -- para escribirla al lado donde cabe. Los numeros pelados
     que quedan en el dibujo de la franja son UTC como todo lo demas. */
  var TZ_SITIO = 'Europe/Madrid';

  function hora(iso) {
    var d = new Date(iso);
    return isNaN(d.getTime()) ? '--:--'
      : ('0' + d.getUTCHours()).slice(-2) + ':' + ('0' + d.getUTCMinutes()).slice(-2);
  }

  function horaSitio(iso) {
    // 24 h siempre: el navegador puede estar configurado en "09:39 PM" y
    // mezclar formatos en la misma tarjeta se lee como un error.
    var d = new Date(iso);
    return isNaN(d.getTime()) ? '--:--'
      : d.toLocaleTimeString('es-ES',
          { hour: '2-digit', minute: '2-digit', hour12: false, timeZone: TZ_SITIO });
  }

  /* Un rango en las dos zonas: "03:00-05:00 UTC · 05:00-07:00 local". El
     separador es el guion corto dentro de cada rango y el punto entre zonas,
     para que se vea de un golpe que son DOS lecturas de lo mismo y no cuatro
     horas distintas. */
  function rangoZonas(desde, hasta, t, guion) {
    var g = guion || '\u2013';
    return hora(desde) + g + hora(hasta) + ' UTC \u00b7 ' +
      horaSitio(desde) + g + horaSitio(hasta) + ' ' + t.local;
  }

  function tituloLocal(iso, t) {
    return ' title="' + esc(horaSitio(iso) + ' · ' + t.localLargo) + '"';
  }

  function traducirTransparencia(texto, t) {
    if (!t.transp || !texto) { return texto; }
    for (var i = 0; i < t.transp.length; i++) {
      if (texto.indexOf(t.transp[i][0]) === 0) { return t.transp[i][1]; }
    }
    return texto;
  }

  function clase(veredicto) {
    if (veredicto === 'recomendado') { return 'ok'; }
    if (veredicto === 'posible') { return 'mid'; }
    return 'low';
  }

  function celda(clave, valor, nota, limitante) {
    if (valor === null || valor === undefined) { return ''; }
    return '<div class="aw-cell' + (limitante ? ' limita' : '') + '">' +
      '<span class="k">' + esc(clave) + '</span>' +
      '<span class="v">' + valor + '</span>' +
      (nota ? '<span class="n">' + esc(nota) + '</span>' : '') + '</div>';
  }

  /* UNA CASILLA DE SENSOR, VIVA O RESCATADA.
     Cuando la fuente no responde NO se borra el dato: se conserva la ultima
     lectura y se marca. Borrarla dejaba el panel en dos casillas y quien lo
     miraba no podia saber si eso era el sitio o era la descarga; y ponerla sin
     marcar es peor todavia, porque un viento de hace ocho horas leido como si
     fuera de ahora es exactamente el error que este proyecto lleva tres
     capitulos persiguiendo.
     El aviso va ARRIBA, antes que el nombre y el numero, para que no se pueda
     leer el valor sin haber leido antes que no es de ahora. */
  function sensor(clave, valor, unidad, estado, cuando, rescatado, retrasado) {
    if (valor === null || valor === undefined) { return ''; }
    // `retrasado`: la lectura entera ha caducado (ver `lecturaCaducada`). Se
    // marca igual que un campo rescatado, pero el rotulo no culpa al sitio.
    var caido = !!rescatado || !!retrasado;
    var marca = rescatado || cuando;
    var rotulo = rescatado ? 'NO RESPONDE' : retrasado;
    // La hora va SIEMPRE que se sepa, y entera en el title: quien quiera saber
    // de cuando es la medida la ve, y quien no, no se come una fecha completa.
    return '<div class="aw-sensor ' + (estado || '') + (caido ? ' caido' : '') + '"' +
      (marca ? ' title="' + esc(String(marca).replace('T', ' ').slice(0, 16)) + ' UTC"' : '') +
      '>' + (caido ? '<span class="no-responde">' + esc(rotulo) + '</span>' : '') +
      '<span class="k">' + esc(clave) + '</span>' +
      '<span class="v">' + esc(valor) +
        (unidad ? ' <span class="u">' + esc(unidad) + '</span>' : '') + '</span>' +
      // Con su ZONA. La hora sale del JSON en UTC y el visitante la lee en la
      // suya: "19:49" a secas se entiende como la hora de su reloj, y en
      // verano son dos horas de diferencia -- suficiente para creer que un
      // sensor lleva parado media tarde cuando midio hace un minuto.
      (marca ? '<span class="cuando">' + esc(String(marca).slice(11, 16)) + ' UTC' +
               (caido ? esc(antiguedad(marca)) : '') + '</span>' : '') +
      '</div>';
  }

  /* LA HORA SOLA NO DICE QUE ES DE AYER. "10:21 UTC" a las 08:06 UTC de la
     mañana siguiente se lee como de esta mañana -- y para saber que no lo es
     hay que darse cuenta de que 10:21 aún no ha llegado hoy, que es una cuenta
     que nadie hace de un vistazo. Con AstroCamp caída 22 horas, el panel
     enseñaba viento y presión de ayer con una hora que parecía de hoy.
     La hora se queda -- se pidió expresamente y es la referencia exacta -- y al
     lado va lo que de verdad se lee: cuánto hace. */
  function antiguedad(iso) {
    var t0 = Date.parse(iso);
    if (isNaN(t0)) { return ''; }
    var h = (Date.now() - t0) / 3600000;
    if (h < 1.5) { return ''; }                    // "hace 1 h" no aporta nada
    if (h < 36) { return ' · ' + Math.round(h) + ' h'; }
    return ' · ' + Math.round(h / 24) + ' d';
  }

  /* NUESTRA LECTURA TAMBIEN CADUCA, Y ESO NO LO PUEDE DECIR EL MOTOR. Lo que
     el colector escribe en `ahora.json` (`fresco`, `antiguedad_min`, los
     techos) es verdad EN EL MOMENTO EN QUE LEYO; si despues deja de leer, el
     fichero sigue diciendo "18 techos, medido hace 1 min" para siempre. El
     26-10-2026 la pagina pinto "Cerrado, 14:14 UTC" a las 20:17 con los 18
     techos abiertos: el reloj de cron-job.org llevaba desde el 01-10 sin
     lanzar (su horario era solo abril-septiembre) y nadie miraba la hora del
     fichero contra la de ahora.
     75 min: el reloj lanza cada 30 min pero deja huecos de una hora en las
     horas impares de dia, y una pasada tarda hasta ~7 min. Pasado eso, el
     ultimo estado no se ensenia como el actual. */
  var LECTURA_CADUCA_MIN = 75;

  // Minutos desde nuestra ultima lectura si ya ha caducado; 0 si sigue valiendo.
  function lecturaCaducada(s) {
    var t0 = Date.parse((s && (s.leido_utc || s.medido_utc)) || '');
    if (isNaN(t0)) { return 0; }
    var min = (Date.now() - t0) / 60000;
    return min > LECTURA_CADUCA_MIN ? min : 0;
  }

  // Como `antiguedad`, pero sin callarse por debajo de hora y media: aqui el
  // retraso ES el mensaje.
  function edadSiempre(iso) {
    var t0 = Date.parse(iso);
    if (isNaN(t0)) { return ''; }
    var min = (Date.now() - t0) / 60000;
    return min < 90 ? ' · ' + Math.round(min) + ' min' : antiguedad(iso);
  }

  // -------------------------------------------------------- LA CÚPULA ------
  // El render vive en astroweather-dome.js: es el port del mockup del motor,
  // con su física. Aquí solo se le dan los datos y los textos.
  /* QUE VISTA SE ESTA MIRANDO. Vive aqui y no dentro del buscador porque la
     pinta `pintarCupula`, que es de modulo, y se recuerda entre visitas: quien
     prefiere la cupula 3D la prefiere siempre, y volver a la boveda en cada
     recarga es pedirle que elija dos veces. Un `localStorage` que falle -- modo
     privado, permisos -- no puede tumbar el panel: se cae a la boveda. */
  var VISTA = 'boveda';
  try {
    if (window.localStorage && localStorage.getItem('aw-vista') === 'cupula') {
      VISTA = 'cupula';
    }
  } catch (e) { VISTA = 'boveda'; }

  function guardarVista(v) {
    VISTA = v;
    try { if (window.localStorage) { localStorage.setItem('aw-vista', v); } }
    catch (e) { /* que no se pueda recordar no es motivo para no cambiarla */ }
  }

  function pintarCupula(destino, datos, objetos, indice, t) {
    var cielo = destino.querySelector('#aw-sky');
    var encima = destino.querySelector('#aw-over');
    if (!cielo || !encima || !window.AWDome) { return; }
    if (window.AWDome.fijarVista) { window.AWDome.fijarVista(VISTA); }
    window.AWDome.pintar(cielo, encima, datos.cupula, objetos, indice, t.cupula);
  }

  // ------------------------------------------------------------ BLOQUES ----  // ------------------------------------------------------------ BLOQUES ----
  /* ==================== LAS DOS FRANJAS DE LA NOCHE ==================
     La cabecera dice "92 %" para hoy y "92 %" para manana, y son dos noches
     que no se parecen en nada: hoy esta despejada hasta la 01:00 y se cubre
     al 100 % antes del amanecer; manana empieza con 39 % de nubes y se abre a
     cero a medianoche. Un numero por noche no puede contar eso, y es
     exactamente lo que hay que ver antes de decidir si merece la pena montar.

     QUE SE PINTA Y QUE NO, que aqui esta la unica decision de diseno que
     importa. El motor publica POR HORA: `nubes_previstas`, `p_utilizable` y
     `limita`. Publica POR NOCHE, un solo valor: seeing y transparencia. Asi
     que el seeing y la transparencia NO se dibujan a lo largo de la franja
     aunque de verdad cambien durante la noche -- dibujar una variacion que no
     esta medida seria inventarsela, que es la trampa que ya nos costo el
     panel del 29-08 -- y se quedan en sus casillas de abajo, que es donde el
     dato tiene el alcance que dice tener. Si se quieren en la franja, el
     arreglo es del MOTOR: publicar la serie horaria que ya tiene de ECMWF y
     de CAMS. */

  /* ============ LA PALETA DE LA FRANJA, Y COMO SE VUELVE ATRAS ==========
     UNA SOLA LINEA. Cambiar `PALETA_FRANJA` a 'semaforo' devuelve exactamente
     lo que habia antes; las dos implementaciones se quedan enteras y ninguna
     depende de la otra. Se pide asi a proposito: esto es una decision de
     lenguaje visual, no un arreglo, y las decisiones de lenguaje visual hay que
     poder deshacerlas despues de vivir con ellas un par de noches.

       'cupula'   base NEGRA -- la noche perfecta no tiene nada delante -- y
                  cada estorbo sumando su color y su intensidad, que es
                  literalmente lo que hace la boveda pixel a pixel: nube en
                  GRIS por cuanto cubre, Luna en AZUL por cuanto ilumina,
                  crepusculo en AMARILLO. Cuanto mas claro, mas tapado.
       'semaforo' verde despejado / ambar parcial / rojo cubierto.

     El motivo del cambio: en la cupula la Luna es AZUL y el amarillo es luz de
     dia. Tener la Luna dorada en la franja y azul tres bloques mas abajo es el
     mismo concepto con dos reglas, que es el patron que nos ha mordido tres
     veces este mes. Los colores no se copian aqui: se leen de `AWDome.paleta`,
     que es donde viven. */
  var PALETA_FRANJA = 'cupula';

  function paletaCupula() {
    return (window.AWDome && window.AWDome.paleta) || null;
  }

  // Suma un tinte sobre lo que ya hay, que es como compone la boveda el exceso
  // de brillo: cada cosa que estorba ACLARA el cielo, nunca lo oscurece.
  function sumarTinte(base, color, k) {
    for (var i = 0; i < 3; i++) {
      base[i] = Math.min(255, base[i] + color[i] * Math.max(0, Math.min(1, k)));
    }
  }

  /* LA NUBE DE UNA HORA, desde el 25-09-2026. Las noches de despues de hoy
     salen de WeatherNext 3, y sus terminos de uso no dejan republicar su nube
     cruda: el motor manda `nubes_previstas: null` y solo la probabilidad
     calibrada. Pintar null como 0 dibujaria una noche tapada como si fuera
     negra y limpia, asi que sin nube cruda se pinta lo que SI se publica:
     1 - p_despejado. Es un grado de cobertura esperado, no un porcentaje de
     nube, y por eso tampoco se rotula con cifras de nube. */
  function nubeHora(h) {
    if (typeof h.nubes_previstas === 'number') { return h.nubes_previstas / 100; }
    if (typeof h.p_despejado === 'number') { return 1 - h.p_despejado; }
    return 0;
  }

  function colorHora(h, noche) {
    var pal = paletaCupula();
    if (PALETA_FRANJA !== 'cupula' || !pal) {
      return colorNube(nubeHora(h));
    }
    var c = [10, 11, 14];                       // noche perfecta: casi negro
    sumarTinte(c, pal.nube, nubeHora(h) * 0.92);
    if (h.limita === 'luna') {
      sumarTinte(c, pal.luna, (noche.luna_iluminacion || 0) * 0.55);
    }
    /* LA CALIMA, en el rojo que la boveda ya le tiene reservado y que hasta hoy
       no se usaba en la franja porque el motor no publicaba el AOD por hora.
       Ahora si. El umbral de aire limpio, 0,07, es el MISMO que usa la boveda
       (`AOD_LIMPIO`): por debajo no hay nada que pintar. Esta noche va de 0,085
       a 0,192, o sea el aire se enturbia al doble mientras el panel decia
       "noche transparente" con un solo numero. */
    if (typeof h.aod === 'number') {
      sumarTinte(c, pal.polvo, Math.max(0, h.aod - 0.07) / 0.25 * 0.55);
    }
    return 'rgb(' + c.map(Math.round).join(',') + ')';
  }

  // Verde despejado, ambar parcial, rojo cubierto: los mismos tres colores
  // con los que la pagina ya semaforea los consejos.
  function colorNube(frac) {
    var paradas = [[95, 207, 149], [232, 173, 82], [240, 112, 90]];
    var x = Math.max(0, Math.min(1, frac)) * 2;
    var i = x < 1 ? 0 : 1, f = x - i;
    var a = paradas[i], b = paradas[i + 1];
    return 'rgb(' + a.map(function (v, k) {
      return Math.round(v + (b[k] - v) * f);
    }).join(',') + ')';
  }

  function franja(noche, rotulo, lang, t, msMax) {
    var cr = noche.crepusculo || {};
    var horas = noche.horas || [];
    if (!cr.ocaso || !cr.orto || !horas.length) { return ''; }
    var t0 = Date.parse(cr.ocaso), t1 = Date.parse(cr.orto), vano = t1 - t0;
    if (!(vano > 0)) { return ''; }
    // Las horas publicadas van de 18:00 a 06:00 UTC y el vano del ocaso al
    // orto: las de los extremos caen FUERA. No se recortan, se dejan en su
    // sitio real -- el degradado admite paradas fuera de rango y asi el color
    // del borde sigue siendo el que interpola de verdad.
    function pct(iso) { return (Date.parse(iso) - t0) / vano * 100; }
    function r1(x) { return Math.round(x * 10) / 10; }

    var degradado = horas.map(function (h) {
      return colorHora(h, noche) + ' ' + r1(pct(h.t_utc)) + '%';
    }).join(', ');

    /* EL SEEING VA EN SU PROPIO CARRIL Y NO EN EL COLOR, y no es por falta de
       sitio: el seeing no TIÑE el cielo, lo emborrona. La paleta de la boveda
       codifica brillo de fondo -- lo que se interpone entre tu y el objeto --
       y meter ahi la turbulencia seria decir que la mala definicion ilumina el
       cielo, que es falso. Carril propio, en gris neutro, y asi ademas se lee
       independiente: puede haber una noche negra con seeing malo.

       La escala son los terciles del motor: 1,35" favorable y 1,90"
       desfavorable. Con seeing bueno el carril es casi invisible, que es
       exactamente lo que hay que decir cuando no hay nada que avisar. */
    var conSeeing = horas.filter(function (h) {
      return typeof h.seeing_arcsec === 'number';
    });
    var seeing = '';
    if (conSeeing.length) {
      seeing = '<i class="see" style="background:linear-gradient(90deg,' +
        horas.map(function (h) {
          var a = typeof h.seeing_arcsec === 'number'
            ? Math.max(0, Math.min(1, (h.seeing_arcsec - 1.0) / 0.9)) : 0;
          return 'rgba(226,233,248,' + (a * 0.85).toFixed(2) + ') ' +
                 r1(pct(h.t_utc)) + '%';
        }).join(', ') + ')"></i>';
    }

    var velos = '', marcas = '';
    if (cr.astronomico_desde && cr.astronomico_hasta) {
      var d0 = Math.max(0, pct(cr.astronomico_desde));
      var d1 = Math.min(100, pct(cr.astronomico_hasta));
      velos = '<i class="crep" style="left:0;width:' + r1(d0) + '%"></i>' +
              '<i class="crep" style="left:' + r1(d1) + '%;width:' + r1(100 - d1) + '%"></i>' +
              '<i class="lin" style="left:' + r1(d0) + '%"></i>' +
              '<i class="lin" style="left:' + r1(d1) + '%"></i>';
      // Y SUS HORAS DEBAJO, que son las que se planifican. El ocaso y el orto
      // acotan la franja; lo que se apunta en la agenda es cuando empieza y
      // cuando se acaba la oscuridad astronomica, que es la parte en la que se
      // hace cielo profundo. Van mas claras que las de los extremos a
      // proposito: son la informacion, no el marco.
      marcas = '<span class="hh osc" style="left:' + r1(d0) + '%"' +
                 tituloLocal(cr.astronomico_desde, t) + '>' +
                 esc(hora(cr.astronomico_desde)) + ' UTC</span>' +
               '<span class="hh osc" style="left:' + r1(d1) + '%"' +
                 tituloLocal(cr.astronomico_hasta, t) + '>' +
                 esc(hora(cr.astronomico_hasta)) + ' UTC</span>';
    }

    /* La Luna, por TRAMOS y no de la primera a la ultima: si alguna vez deja
       de limitar en mitad de la noche -- se pone y vuelve a salir no, pero un
       tramo de nubes que pase a mandar si -- pintar de un extremo al otro
       diria que limito todo el rato. */
    var luna = '', tramo = null, primeraLuna = null;
    horas.forEach(function (h, i) {
      var esLuna = h.limita === 'luna';
      if (esLuna && tramo === null) {
        tramo = pct(h.t_utc);
        if (primeraLuna === null) { primeraLuna = tramo; }
      }
      if (tramo !== null && (!esLuna || i === horas.length - 1)) {
        var a = Math.max(0, tramo), b = Math.min(100, pct(h.t_utc));
        if (b > a) {
          luna += '<i class="luna" style="left:' + r1(a) + '%;width:' + r1(b - a) + '%"></i>';
        }
        tramo = null;
      }
    });
    if (luna && typeof noche.luna_iluminacion === 'number') {
      luna += '<b class="glifo" style="left:' + r1(Math.max(0, primeraLuna)) + '%">&#9790; ' +
        Math.round(noche.luna_iluminacion * 100) + '%</b>';
    }

    // Los numeros solo donde la nube ya cuenta: por debajo del 20 % el color
    // lo dice igual y la franja se llena de cifras que nadie lee.
    var cifras = horas.filter(function (h) {
      var x = pct(h.t_utc);
      return (h.nubes_previstas || 0) >= 20 && x >= 0 && x <= 100;
    }).map(function (h) {
      // Con nube y con unidad: un "47" suelto sobre una barra de colores no
      // dice de que es. Nino lo miro y pregunto exactamente eso.
      return '<b class="pct" style="left:' + r1(pct(h.t_utc)) + '%">&#9729; ' +
        Math.round(h.nubes_previstas) + '%</b>';
    }).join('');

    var dentro = horas.filter(function (h) {
      var x = pct(h.t_utc); return x >= 0 && x <= 100;
    });
    var pico = dentro.reduce(function (a, h) {
      return (h.nubes_previstas || 0) > (a.nubes_previstas || 0) ? h : a;
    }, dentro[0] || horas[0]);
    var conNube = horas.some(function (h) { return typeof h.nubes_previstas === 'number'; });
    var resumen = rotulo + ': ' + (conNube
      ? t.franjaNubes + ' ' +
        Math.round((dentro[0] || horas[0]).nubes_previstas || 0) + '% → ' +
        Math.round(pico.nubes_previstas || 0) + '%'
      : t.franjaSinNube) +
      (luna ? ' · ' + t.franjaLuna : '');

    return '<div class="aw-franja">' +
      '<span class="dia">' + esc(rotulo) + '<em>' + fecha(noche.noche, lang) + '</em></span>' +
      '<div class="pista" style="width:' + r1(vano / msMax * 100) + '%">' +
        '<div class="barra" role="img" aria-label="' + esc(resumen) + '">' +
          '<i class="nub" style="background:linear-gradient(90deg,' + degradado + ')"></i>' +
          velos + seeing + luna + cifras +
        '</div>' +
        '<span class="hh izq"' + tituloLocal(cr.ocaso, t) + '>' +
          esc(hora(cr.ocaso)) + ' UTC</span>' +
        '<span class="hh der"' + tituloLocal(cr.orto, t) + '>' +
          esc(hora(cr.orto)) + ' UTC</span>' + marcas +
      '</div></div>';
  }

  function bloqueFranjas(datos, t, lang) {
    var ns = (datos.noches || []).slice(0, 2);
    if (!ns.length) { return ''; }
    // El ANCHO es la duracion: dos noches de distinta longitud no pueden
    // ocupar lo mismo, o la comparacion de un vistazo miente.
    var vanos = ns.map(function (n) {
      var c = n.crepusculo || {};
      return (c.ocaso && c.orto) ? Date.parse(c.orto) - Date.parse(c.ocaso) : 0;
    });
    var msMax = Math.max.apply(null, vanos);
    if (!(msMax > 0)) { return ''; }
    var filas = ns.map(function (n, i) {
      return franja(n, i === 0 ? t.franjaHoy : t.franjaManana, lang, t, msMax);
    }).join('');
    if (!filas) { return ''; }
    return '<div class="aw-franjas paleta-' + PALETA_FRANJA + '"><span class="rotulo">' +
      esc(t.franjaTitulo) +
      '<span class="aw-info abajo" tabindex="0">?<span class="aw-pop"><b>' +
      esc(t.franjaTitulo) + '</b>' + esc(t.franjaNota) + '</span></span></span>' +
      filas + '</div>';
  }

  /* ------------------------------------------------------- EL SEMAFORO ----
     Tres cupulas gemelas: lo que el observatorio hace AHORA, lo que se espera
     ESTA NOCHE y lo que se espera MANANA. Sustituye (22-09-2026) a los tres
     bloques de tipografia grande que ocupaban 240 px y se envolvian mal --
     "Cerrado 0/18" caia a una fila propia y competia en tamano con la decision
     de la noche.

     LA CUPULA ES EL SEMAFORO. Abierta ensena la rendija con el cielo dentro;
     cerrada, la costura; sin dato, la costura a trazos y un "?". El color lo
     pone la columna con `currentColor`, porque cerrado AHORA y de dia es lo
     normal (gris) y cerrado PREVISTO para esta noche es malo (rojo): el mismo
     dibujo con dos significados que solo distingue el tono.

     Y EL ARCO DE "AHORA" NO ES UNA PROBABILIDAD. En las dos columnas de
     prevision el arco es la probabilidad de abrir; en la primera son los techos
     abiertos sobre el total. Es el precio de la simetria y solo se sostiene si
     el rotulo lo dice: por eso pone "techos abiertos" y no la hora. */
  function cupulaSVG(estado, size, pct) {
    var abierta = estado === 'abierto';
    // El arco va PEGADO a la silueta -- radio 28 sobre el casquete de 22 --
    // dentro del mismo viewBox: asi la cifra se dibuja sin costar ni un pixel
    // de alto, que es lo que hacia caro rodear la cupula con un circulo.
    var L = Math.PI * 28;
    var g = '<svg class="aw-cupula" width="' + size + '" height="' +
      Math.round(size * 0.875) + '" viewBox="0 0 64 56" fill="none" aria-hidden="true">' +
      '<path d="M4 46A28 28 0 0 1 60 46" stroke="rgba(255,255,255,.13)"' +
        ' stroke-width="3.4" stroke-linecap="round"/>';
    if (typeof pct === 'number' && isFinite(pct)) {
      g += '<path d="M4 46A28 28 0 0 1 60 46" stroke="currentColor" stroke-width="3.4"' +
        ' stroke-linecap="round" stroke-dasharray="' + L.toFixed(2) + '"' +
        ' stroke-dashoffset="' +
        (L * (1 - Math.max(0, Math.min(1, pct / 100)))).toFixed(2) + '" opacity=".92"/>';
    }
    g += '<rect x="3" y="46" width="58" height="4.5" rx="2.2" fill="currentColor" opacity=".55"/>' +
      '<path d="M10 46a22 22 0 0 1 44 0z" fill="currentColor" opacity="' +
        (abierta ? '.16' : '.11') + '"/>' +
      '<path d="M10 46a22 22 0 0 1 44 0" stroke="currentColor" stroke-width="2.2"' +
        ' stroke-linecap="round"/>';
    if (abierta) {
      g += '<path d="M27 30.5a5 5 0 0 1 10 0V46H27z" fill="#08080a"/>' +
        '<path d="M27 30.5a5 5 0 0 1 10 0V46" stroke="currentColor" stroke-width="1.6" opacity=".9"/>' +
        '<circle cx="31" cy="35" r="1" fill="#fff" opacity=".9"/>' +
        '<circle cx="34.2" cy="40.5" r=".8" fill="#fff" opacity=".65"/>' +
        '<circle cx="30" cy="43" r=".7" fill="#fff" opacity=".45"/>' +
        '<path d="M21.5 34.5V46M42.5 34.5V46" stroke="currentColor" stroke-width="1.5" opacity=".45"/>';
    } else if (estado === 'sindato') {
      g += '<path d="M32 24v22" stroke="currentColor" stroke-width="1.6" opacity=".35" stroke-dasharray="3 3"/>' +
        '<text x="32" y="43" text-anchor="middle" font-size="16" font-weight="800"' +
        ' fill="currentColor" opacity=".8" font-family="Inter,sans-serif">?</text>';
    } else if (estado === 'cerrado') {
      g += '<path d="M32 24v22" stroke="currentColor" stroke-width="1.6" opacity=".5"/>';
    }
    return g + '</svg>';
  }

  // La fecha de un rotulo de columna. La larga -- "martes, 22 de septiembre" --
  // parte en tres lineas dentro de un tercio del panel.
  function fechaCorta(iso, lang) {
    var d = new Date(String(iso).length === 10 ? iso + 'T12:00:00Z' : iso);
    if (isNaN(d.getTime())) { return String(iso); }
    return d.toLocaleDateString(lang === 'en' ? 'en-GB' : 'es-ES',
      { weekday: 'short', day: 'numeric', month: 'short' }).replace(/,/g, '');
  }

  function ayuda(titulo, texto, ladoIzq) {
    if (!texto) { return ''; }
    return '<span class="aw-info abajo' + (ladoIzq ? ' izq' : '') + '" tabindex="0">?' +
      '<span class="aw-pop"><b>' + esc(titulo) + '</b>' + esc(texto) + '</span></span>';
  }

  /* EL ROTULO ES UNA SOLA LINEA -- que es, y de cuando -- y va en dos trozos
     porque el segundo cambia de color cuando la fuente no responde. Que sea UNA
     linea no es cosmetica: con una o dos segun el largo del texto, las tres
     cupulas se colocaban a tres alturas distintas y la fila dejaba de leerse
     como una sola cosa. */
  function columnaSemaforo(o) {
    return '<div class="aw-sem-col ' + o.tono + (o.hoy ? ' hoy' : '') + '">' +
      '<span class="rotulo"><span class="que">' + esc(o.rotulo) + (o.ayuda || '') + '</span>' +
        (o.cuando ? '<span class="cuando">' + esc(o.cuando) + '</span>' : '') + '</span>' +
      cupulaSVG(o.estado, o.hoy ? 72 : 60, o.pct) +
      '<div class="palabra">' + o.palabra + '</div>' +
      '<div class="pie">' + o.pie + '</div>' +
      '</div>';
  }

  /* LA COLUMNA DE LA IZQUIERDA NO ES PREVISION: es el observatorio diciendo
     que esta haciendo. Y SIN DATO NO SE DICE NI ABIERTO NI CERRADO, se dice que
     no se sabe: una temperatura vieja sigue acotando la de ahora, pero un techo
     viejo no es una medida degradada -- es una DECISION discreta que toman
     personas y que cambia en un minuto. El dato se conserva en el JSON
     (`techos_estado_archivo`) pero aqui se pinta una raya y desde cuando
     estamos a ciegas. */
  function columnaTechos(datos, t) {
    var sen = datos.sensores || {};
    var arch = (sen.del_archivo || {}).techos;
    var caduca = lecturaCaducada(sen);
    var pie;
    if (sen.techos_total && !caduca) {
      var abiertos = sen.techos_abiertos || 0;
      pie = '<b class="n">' + abiertos + '</b> ' + esc(t.deN) + ' ' + sen.techos_total +
        ' ' + esc(t.techosPl) +
        (sen.medido_utc ? '<span class="cuando">' +
          esc(String(sen.medido_utc).slice(11, 16)) + ' UTC</span>' : '');
      return columnaSemaforo({
        rotulo: t.ahoraTechos,
        ayuda: ayuda(t.techosTitulo, t.techosNota, true),
        estado: abiertos > 0 ? 'abierto' : 'cerrado',
        tono: abiertos > 0 ? 'ok' : 'neu',
        pct: 100 * abiertos / sen.techos_total,
        palabra: esc(abiertos > 0 ? t.abierto : t.cerrado),
        pie: pie
      });
    }
    // Dos cegueras distintas con el mismo dibujo: el sitio no dice los techos
    // (`noResponde`) o somos NOSOTROS los que llevamos rato sin leer.
    var desde = caduca ? (sen.medido_utc || sen.leido_utc) : arch;
    pie = '<b class="n">' + esc(caduca ? t.lecturaRetrasada : t.noResponde) +
      '</b><span class="cuando">' +
      (desde
        ? esc(t.sinDatoDesde) + ' ' + esc(String(desde).slice(11, 16)) + ' UTC' +
          esc(caduca ? edadSiempre(desde) : antiguedad(desde))
        : esc(t.sinDatoTechos)) + '</span>';
    return columnaSemaforo({
      rotulo: t.ahoraTechos,
      ayuda: ayuda(t.techosTitulo, t.techosNota, true),
      estado: 'sindato', tono: 'sin', pct: null,
      palabra: '&mdash;', pie: pie
    });
  }

  /* UNA COLUMNA DE PREVISION. El corte Abierto/Cerrado lo decide el MOTOR y
     viaja en el JSON: si la palabra se decidiera aqui, el dia que el motor
     cambiara de umbral la pagina seguiria diciendo lo contrario con el mismo
     numero al lado. Sin `veredicto_abrir` no se inventa ninguna -- se ensena la
     cifra sola, que es lo que habia antes -- y la cupula se queda neutra.
     La VENTANA va debajo porque la palabra sin ella enganaba: "Abierto" con
     100 % de nubes a las 22 h era verdad y parecia mentira, porque el numero
     era el de las 03. */
  function columnaPrevision(n, rotulo, t, lang, hoy) {
    if (!n || typeof n.probabilidad_de_abrir !== 'number') { return ''; }
    var vd = n.veredicto_abrir;
    var pct = Math.round(n.probabilidad_de_abrir * 100);
    /* Las noches con nube de WeatherNext (modelo_nubes 'weathernext3') se
       calibran contra el fotometro de cielo: la cifra es la probabilidad de
       cielo DESPEJADO, no la de abrir el techo (eso es el ECMWF de hoy). */
    var esWN = /weathernext/i.test(String(n.modelo_nubes || ''));
    var pie = '<b class="n">' + pct + '%</b> ' +
      esc(esWN ? t.probCortaDespejado : t.probCorta) +
      ayuda(vd ? t.veredictoTitulo : t.probTitulo,
        (vd && vd.regla ? vd.regla + ' ' : '') + (n.probabilidad_definicion || ''), false) +
      /* LAS DOS ZONAS NO SE PARTEN POR LA MITAD. En la columna no caben en una
         linea, asi que cada rango va en su propia caja `nowrap`: el salto cae
         SIEMPRE entre UTC y local, que es donde se entiende, y nunca entre las
         dos horas de un mismo rango. */
      (vd && vd.ventana ? '<span class="cuando">' +
        '<span class="z">' + esc(t.ventana + ' ' + hora(vd.ventana.desde) + '–' +
          hora(vd.ventana.hasta) + ' UTC') + '</span>' +
        '<span class="z">' + esc(horaSitio(vd.ventana.desde) + '–' +
          horaSitio(vd.ventana.hasta) + ' ' + t.local) + '</span></span>' : '');
    return columnaSemaforo({
      rotulo: rotulo,
      cuando: fechaCorta(n.noche, lang),
      estado: vd ? (vd.abierto ? 'abierto' : 'cerrado') : 'neutro',
      tono: vd ? (vd.abierto ? 'ok' : 'no') : 'oro',
      pct: pct,
      palabra: vd ? esc(vd.abierto ? t.abierto : t.cerrado) : pct + '%',
      pie: pie,
      hoy: hoy
    });
  }

  function bloqueSemaforo(datos, noche, t, lang) {
    return '<div class="aw-semaforo">' +
      columnaTechos(datos, t) +
      columnaPrevision(noche, t.techoEstaNoche, t, lang, true) +
      columnaPrevision((datos.noches || [])[1], t.techoManana, t, lang, false) +
      '</div>';
  }

  function bloqueResumen(datos, noche, t, lang) {
    // Cual de las casillas es la que hoy estropea la noche. Lo decide el motor
    // -- la misma funcion que pinta los semaforos -- para que la casilla roja y
    // el semaforo rojo no puedan discrepar.
    var limita = (noche.consejos && noche.consejos.limitante) || null;
    var p = noche.probabilidad_de_abrir;
    var cielo = noche.cielo || {};
    var seeing = cielo.seeing || {};
    var transp = cielo.transparencia || {};
    var html = '<div class="aw-headline">' + bloqueSemaforo(datos, noche, t, lang);
    /* SE VA EL BLOQUE `aw-when` ENTERO, y las dos cosas que decia por separado.
       La fecha estaba abajo a la derecha diciendo "noche del lunes 31" mientras
       arriba del todo ya ponia "esta noche": la misma cosa dos veces y en dos
       esquinas. Ahora la fecha va donde estaba el rotulo.
       Y las horas utilizables se caen: la que vale para cielo profundo es la
       de oscuridad astronomica, que tiene su propia casilla justo debajo, y
       ahora ademas sus dos horas escritas en la base de la franja. */
    html += '</div>' + bloqueFranjas(datos, t, lang) + '<div class="aw-grid">';
    if (typeof noche.luna_iluminacion === 'number') {
      html += celda(t.luna, Math.round(noche.luna_iluminacion * 100) + '%',
        t.iluminada, limita === 'luna');
    }
    if (num(noche.oscuridad_astronomica_h) !== null) {
      // La duración sola no sirve para planificar: lo que se planifica es a
      // qué hora empieza y a qué hora se acaba.
      var cr = noche.crepusculo || {};
      var ventana = (cr.astronomico_desde && cr.astronomico_hasta)
        ? rangoZonas(cr.astronomico_desde, cr.astronomico_hasta, t, ' – ')
        : null;
      html += celda(t.oscuridad, num(noche.oscuridad_astronomica_h) + ' ' + t.horas,
        ventana, limita === 'oscuridad');
    }
    if (num(cielo.mag_cenit_mas_oscuro, 2) !== null) {
      // Se ensena el CORREGIDO contra el fotometro, con el crudo detras: el
      // fotometro es medida y el modelo es estimacion, asi que manda el primero.
      var corregido = num(cielo.mag_cenit_corregido, 2);
      // Y al lado, lo TIPICO. Un solo número no describe una noche con Luna:
      // el mejor instante y el habitual se llevan tres magnitudes, que es un
      // factor 16 de fondo, y enseñando solo el mejor se lee como si el cielo
      // estuviera así toda la noche.
      var tipico = num(cielo.mag_cenit_tipico_corregido, 1);
      if (tipico === null) { tipico = num(cielo.mag_cenit_tipico, 1); }
      var nota = t.magArc +
        (tipico !== null ? ' · ' + t.tipico + ' ' + tipico : '') +
        (corregido !== null ? ' · ' + t.calibrado : '');
      html += celda(t.cielo, corregido !== null ? corregido
                                                : num(cielo.mag_cenit_mas_oscuro, 2),
        nota, limita === 'cielo');
    }
    if (seeing.tercil) {
      html += celda(t.seeing, esc(t.tercil[seeing.tercil] || seeing.tercil),
        seeing.calibrado === false ? t.sinCalibrar : null, limita === 'seeing');
    }
    if (transp.veredicto) {
      // El pie dice de donde sale el numero Y si sabemos cuanto del aerosol es
      // polvo. Sin esa segunda parte, la ausencia de aviso de calima se lee
      // como "no hay calima", y del 27-08 al 01-09-2026 significo "no tenemos
      // el dato" en noches que si la tenian.
      var pie = null;
      if (transp.origen) {
        pie = 'AOD ' + num(transp.aod, 3) + ' · ' + transp.origen;
        if (transp.calima) pie += ' · ' + t.calima;
        else if (transp.especies === false) pie += ' · ' + t.sinPolvo;
      }
      html += celda(t.transparencia, esc(traducirTransparencia(transp.veredicto, t)),
        pie, limita === 'transparencia');
    }
    return html + '</div>';
  }

  /* EL IDIOMA DEL TEXTO QUE REDACTA EL MOTOR. Los rotulos de la pagina los
     traduce `T`; esto es para lo que llega ya escrito dentro del JSON -- los
     consejos, sus detalles y las referencias -- que desde el 31-08-2026 viaja
     en los dos idiomas con las claves `_en`.

     CON RESPALDO AL CASTELLANO A PROPOSITO: entre que se publica esta pagina y
     que el colector vuelve a generar el JSON hay una ventana en la que las
     claves inglesas no existen todavia. Durante esa ventana la version inglesa
     enseña el castellano, que es feo, pero enseñar un hueco en blanco donde iba
     el consejo es peor. */
  var LANG = 'es';

  function bil(obj, campo) {
    if (!obj) { return ''; }
    var ingles = LANG === 'en' ? obj[campo + '_en'] : null;
    return (ingles === undefined || ingles === null || ingles === '')
      ? (obj[campo] || '') : ingles;
  }

  /* El porque del veredicto llega solo en castellano; `t.porque` son sus traducciones. Sin tabla, o con
     una frase que no conoce, el texto del motor tal cual. */
  function porqueEn(texto, t) {
    var tabla = t.porque || [];
    for (var i = 0; i < tabla.length; i++) {
      if (tabla[i][0].test(texto)) { return texto.replace(tabla[i][0], tabla[i][1]); }
    }
    return texto;
  }

  function semaforo(fila) {
    return '<span class="aw-light ' + esc(fila.luz) + '" tabindex="0">' +
      '<span class="dot"></span>' +
      '<span class="name">' + esc(bil(fila, 'etiqueta')) + '</span>' +
      '<span class="short">' + esc(bil(fila, 'resumen')) + '</span>' +
      '<span class="aw-pop"><b>' + esc(bil(fila, 'etiqueta')) + '</b>' +
      esc(bil(fila, 'detalle')) + '</span></span>';
  }

  function filaSemaforos(etiqueta, filas, plegable) {
    if (!filas || !filas.length) { return ''; }
    var cuenta = { verde: 0, ambar: 0, rojo: 0 };
    filas.forEach(function (f) { cuenta[f.luz] = (cuenta[f.luz] || 0) + 1; });
    var luces = '<div class="aw-lights">' + filas.map(semaforo).join('') + '</div>';
    if (!plegable) {
      return '<div class="aw-lane-row"><span class="lbl">' + esc(etiqueta) +
        '</span>' + luces + '</div>';
    }
    // Plegada de entrada. El titular de arriba ya dice lo que se puede hacer;
    // esto es el detalle, y el detalle se abre cuando se quiere.
    return '<details class="aw-lane-row fold"><summary>' +
      '<span class="lbl">' + esc(etiqueta) + '</span>' +
      '<span class="cuenta">' +
        '<i class="verde"></i>' + cuenta.verde +
        '<i class="ambar"></i>' + cuenta.ambar +
        '<i class="rojo"></i>' + cuenta.rojo +
      '</span></summary>' + luces + '</details>';
  }

  /* De dónde sale cada correlación. Va dentro del JSON y se enseña aquí por la
     misma razón que la procedencia de cada número: se le está diciendo a
     alguien que cambie lo que iba a hacer esta noche.

     A UN "?" Y NO A UNA LÍNEA PROPIA. Era un `details` a lo ancho del bloque
     que, plegado, seguía gastando una línea entera para decir su propio
     título. La procedencia tiene que estar y tiene que ser accesible, pero no
     compite por altura con el consejo: es lo mismo que ya se hizo con la nota
     del viento en la cabecera de sensores. */
  function infoReferencias(refs, t) {
    if (!refs || !refs.length) { return ''; }
    return '<span class="aw-info abajo refs" tabindex="0">?<span class="aw-pop"><b>' +
      esc(t.referencias) + '</b>' +
      refs.map(function (r) {
        return '<span class="ref"><b>' + esc(bil(r, 'tema')) + '</b> ' +
          esc(bil(r, 'dice')) + '</span>';
      }).join('') + '</span></span>';
  }

  function bloqueConsejos(noche, t) {
    var c = noche.consejos;
    if (!c || !c.adquisicion) { return ''; }
    /* LAS DOS PLEGABLES, EN PARALELO. Son hermanas -- el mismo semáforo visto
       por filtro y visto por familia de objeto -- y apiladas gastaban dos
       líneas para decir lo mismo dos veces. Al lado se leen de una pasada, y
       la procedencia se va al "?" del extremo derecho de esa misma línea. Se
       ahorran tres líneas de altura sin quitar una sola cosa. */
    return '<div class="aw-plan"><h3>' + esc(t.consejos) + '</h3>' +
      (c.resumen ? '<p class="aw-headline-tip">' + esc(bil(c, 'resumen')) + '</p>' : '') +
      '<div class="aw-lane-pair">' +
        filaSemaforos(t.adquisicion, c.adquisicion, true) +
        filaSemaforos(t.familias, c.objetos, true) +
        infoReferencias(c.referencias, t) +
      '</div>' +
      filaSemaforos(t.otros, c.avisos, false) + '</div>';
  }

  function bloqueSensores(datos, t) {
    var s = datos.sensores;
    // La advertencia de la puerta de viento vive en el "?" del titulo. Estaba
    // como un parrafo al pie del bloque, y un aviso permanente que no cambia
    // nunca deja de leerse a los dos dias: ocupa el sitio de lo que si cambia.
    // Sigue estando y sigue siendo de seguridad, pero a un clic.
    var html = '<div class="aw-sensors"><h3>' + esc(t.sensores) +
      '<span class="aw-info izq" tabindex="0">?<span class="aw-pop"><b>' +
      esc(t.notaVientoTitulo) + '</b>' + esc(t.notaViento) + '</span></span></h3>';
    if (!s) { return html + '<div class="aw-stale">' + esc(t.sinSensores) + '</div></div>'; }

    html += '<div class="aw-sensor-grid">';
    // De donde salio cada valor: si la clave esta en `del_archivo`, ese campo
    // NO viene de la lectura de ahora sino de la ultima que hubo, y trae su
    // propia hora. Cada campo puede estar en un estado distinto -- AEMET sigue
    // dando temperatura cuando AstroCamp ya no da nada -- asi que se pregunta
    // uno a uno y no por el bloque entero.
    var arch = s.del_archivo || {};
    // El margen de rocio se DERIVA de temperatura y punto de rocio, asi que
    // esta caido si cualquiera de los dos lo esta.
    var rocioViejo = arch.punto_rocio || arch.temperatura;
    // Con la lectura entera caducada, TODAS las casillas llevan la marca.
    var ret = lecturaCaducada(s) ? t.retrasado : null;
    // El fotometro primero: es la unica medida DIRECTA del fondo de cielo que
    // hay en esta pagina, y todo lo demas del cielo es estimacion.
    html += sensor(t.fotometro, num(s.cielo_mag_medido, 2), t.magArc, 'good',
      s.cielo_mag_medido_utc, null, ret);
    html += sensor(t.temp, num(s.temperatura), '°C', '', s.medido_utc,
                   arch.temperatura, ret);
    html += sensor(t.humedad, num(s.humedad, 0), '%', s.humedad > 85 ? 'alert' : '',
                   s.medido_utc, arch.humedad, ret);
    html += sensor(t.rocio, num(s.margen_rocio), '°C',
      s.riesgo_rocio === 'crítico' ? 'alert' : (s.riesgo_rocio === 'bajo' ? 'good' : ''),
      s.medido_utc, rocioViejo, ret);
    html += sensor(t.viento, num(kmh(s.viento_ms), 0), 'km/h',
                   s.viento_ms >= 5.5 ? 'alert' : '', s.medido_utc, arch.viento_ms, ret);
    html += sensor(t.presion, num(s.presion, 0), 'hPa', '', s.medido_utc,
                   arch.presion, ret);
    // El IR crudo del CloudWatcher se retira: es la ENTRADA de la que el
    // fabricante deriva el índice de nubes que va al lado, y el índice es
    // además el que consume el motor. Dos números para lo mismo, y el crudo
    // necesita una escala que la página no da.
    html += sensor(t.indice, num(s.cielo_indice), '',
      s.cielo_despejado === true ? 'good' : '', s.medido_utc, arch.cielo_indice, ret);
    // Los techos ya NO van aquí: suben a la cabecera, del tamaño de la
    // previsión y a su lado, porque no son un sensor más -- son la respuesta
    // medida a la misma pregunta que la previsión contesta estimando.
    if (s.estado_seguridad) {
      html += sensor(t.seguridad, s.estado_seguridad, '',
        s.estado_seguridad === 'Safe' ? 'good' : 'alert', s.medido_utc, null, ret);
    }
    html += '</div>';

    // La edad se cuenta contra el reloj de QUIEN MIRA, no se copia de
    // `antiguedad_min`: esa es la que tenia cuando el colector leyo, y con el
    // colector parado seguia diciendo "hace 1 min" seis horas despues.
    var t0 = Date.parse(s.medido_utc || '');
    if (!isNaN(t0)) {
      var min = Math.max(0, (Date.now() - t0) / 60000);
      html += '<div class="aw-stale">' + esc(t.medidoHace) + ' ' +
        (min < 90 ? num(min, 0) + ' ' + esc(t.minutos)
                  : num(min / 60, 0) + ' ' + esc(t.horasHace)) +
        (ret || s.fresco === false ? ' · ' + esc(t.viejo) : '') + '.</div>';
    }
    // La lista de "completado desde el archivo" se retira: decia en una linea
    // al pie lo que ahora dice CADA casilla en su sitio, y obligaba a cruzar
    // dos cosas -- leer la lista y volver a buscar la casilla -- para saber si
    // el numero que estabas mirando era de ahora.
    if (s.incompleto) {
      html += '<div class="aw-stale incompleta">' + esc(s.incompleto) + '.</div>';
    }
    return html + '</div>';
  }

  /* ------------------------------------------------- MIRAR AFUERA --------
     Dos ventanas: la que ensena lo que HAY y la que ensena lo que VIENE. Ni
     una ni otra calculan nada -- son la unica parte de esta pagina que no sale
     del motor -- y por eso van juntas y aparte, detras de los sensores: son la
     prueba de campo de todo lo que se ha afirmado mas arriba.

     LA CAMARA NO SE PUEDE ENLAZAR DIRECTAMENTE, y conviene dejarlo escrito
     para que nadie "simplifique" esto de vuelta. El equipo sirve la imagen por
     HTTPS en el puerto 85 con un certificado AUTOFIRMADO: comprobado el
     21-09-2026 con openssl, `verify error num=18: self-signed certificate`, y
     ademas el CN es `acallsky.local`, que ni siquiera es el nombre del host.
     Son dos fallos de validacion a la vez, y un <img> no tiene manera de
     saltarselos: ningun navegador lo va a cargar. `curl` sin `-k` tampoco. Por
     eso pasa por un proxy de imagenes, que es lo mismo que hace el colector
     con `verify=False` desde Python, solo que aqui el que no valida es el
     proxy y no el visitante.

     Y EL SELLO DE MINUTO NO ES UN CAPRICHO: el equipo responde a `latest.jpg`
     -- un fichero cuyo contenido cambia cada pocos segundos -- con
     `Cache-Control: max-age=7776000`, noventa dias. Sin cambiar la URL, el
     navegador de quien visita la pagina ensenaria el cielo del dia que entro
     por primera vez. Es la misma marca redondeada que usa `arrancar()` para la
     prevision, aqui a un minuto en vez de a cinco.

     Si el proxy o la camara caen no se inventa nada: se queda el ultimo
     fotograma bueno, y como la camara le quema la hora UTC encima, la propia
     imagen confiesa su edad sin que esta pagina tenga que medirla. */
  var ALLSKY_ORIGEN = 'ssl:com2.astrocamp.es:85/indi-allsky/images/latest.jpg';
  var ALLSKY_PROXY = 'https://images.weserv.nl/?url=';
  var ALLSKY_MS = 60000;

  // Las coordenadas del sitio. Se quedan aunque Windy se haya ido: las usa el
  // recorte de respaldo de las bases cuando el campo de nubes no llega.
  var MAPA_SITIO = { lat: 38.166, lon: -2.327 };

  // El campo de nubes lo publica el MOTOR, no lo baja este navegador. Son 465
  // puntos y Open-Meteo cobra por punto: una tarde con visitas nos dejaria sin
  // servicio, y ademas la pagina estaria calculando por su cuenta y acabaria
  // discrepando del veredicto que tiene tres bloques mas arriba.
  var URL_NUBES = 'https://raw.githubusercontent.com/Ninocabra/' +
    'CabraSpace-AstroWeather-Data/main/nubes.json';
  // 110 ms por cuarto de hora: una hora de modelo cada 0,44 s y las 48 en unos
  // veinte segundos. A 350 y saltando horas enteras aquello era un pase de
  // diapositivas.
  var MAPA_PASO_MS = 110;

  function urlAllsky() {
    return ALLSKY_PROXY + encodeURIComponent(ALLSKY_ORIGEN) +
      '&w=1100&q=82&output=jpg&n=' + Math.floor(Date.now() / ALLSKY_MS);
  }

  /* Dos filas, y el corte entre ellas es el que separa lo MEDIDO de lo
     PREVISTO. Arriba, a dos columnas, las dos miradas de ahora: desde el suelo
     y desde el espacio. Abajo, a todo lo ancho, el modelo. Poner las tres en
     fila las habria dejado en 300 px, donde un mapa regional no dice nada, y
     ademas habria sugerido que las tres cosas son del mismo tipo. No lo son:
     dos se pueden comprobar mirando por la ventana y la tercera no. */
  function bloqueAfuera(t) {
    return '<div class="aw-outside"><h3>' + esc(t.afuera) +
      '<span class="aw-info izq" tabindex="0">?<span class="aw-pop"><b>' +
      esc(t.afueraTitulo) + '</b>' + esc(t.afueraNota) + '</span></span></h3>' +
      /* ARRIBA, LA CAMARA SOLA Y A TODO LO ANCHO. Aqui hubo un panel del
         Meteosat al lado; retirado el 21-09-2026 por decision de Nino. La
         division queda mas limpia -- arriba lo que SE VE desde el suelo,
         abajo lo que se ESPERA -- y la camara, que es la unica medida directa
         del cielo de Nerpio en esta pagina, deja de ir a media anchura.
         Lo que se pierde y conviene no olvidar: ya no hay observacion
         REGIONAL, solo la vertical del observatorio. */
      /* LAS DOS, UNA AL LADO DE LA OTRA: lo que se ve desde el suelo y lo que
         se espera sobre 1.300 km, a la misma altura y de un vistazo. Las dos
         cajas comparten proporcion para que los pies queden alineados; la que
         manda es la del MAPA, que sale de la rejilla del modelo y no se puede
         estirar sin mover las nubes de sitio. La camara se adapta con
         `contain`, o sea con dos filetes negros invisibles sobre un marco
         negro, en vez de recortarse horizonte. */
      '<div class="aw-panes">' +
        '<figure class="aw-pane">' +
          // Una etiqueta a la altura de las pestanias del mapa. No es adorno:
          // sin ella las dos cajas arrancan a alturas distintas y la fila se
          // ve torcida. Y de paso dice lo que es, que es lo que hace la
          // pestania del otro lado.
          '<div class="aw-tabs"><span class="aw-tab fija">' +
            esc(t.vistaCamara) + '</span></div>' +
          '<div class="aw-frame aw-eye">' +
            '<img id="aw-allsky" src="' + esc(urlAllsky()) + '" alt="' +
            esc(t.camaraAlt) + '" decoding="async" referrerpolicy="no-referrer">' +
          '</div>' +
          '<figcaption class="aw-cap">' + t.camaraPie +
            '<span class="aw-info izq" tabindex="0">?<span class="aw-pop"><b>' +
            esc(t.camaraTitulo) + '</b>' + esc(t.camaraNota) + '</span></span>' +
          '</figcaption>' +
        '</figure>' +
        '<figure class="aw-pane">' +
          /* Aqui hubo dos pestanias, la nuestra y la de Windy. Windy se
             retiro el 21-09-2026: estuvo detras de la suya para poder
             compararlos una noche, la comparacion se hizo y gano el nuestro.
             Queda una etiqueta fija, como la de la camara, que ademas es lo
             que mantiene las dos cajas a la misma altura. */
          '<div class="aw-tabs"><span class="aw-tab fija">' +
            esc(t.vistaPropia) + '</span></div>' +
          '<div class="aw-frame aw-map">' +
            '<img id="aw-base-dia" alt="" decoding="async">' +
            '<img id="aw-base-noche" alt="" decoding="async">' +
            '<canvas id="aw-mapa-nubes"></canvas>' +
            '<span class="aw-sitio"><i></i><span>' + esc(t.sitio) + '</span></span>' +
            '<span class="aw-fuente" id="aw-fuente"></span>' +
            // El dia y la hora, EN la imagen. En una animacion de 48 horas lo
            // primero que se pierde es donde estas, y bajar la vista a la
            // barra para averiguarlo rompe justo lo que la animacion tiene de
            // util: ver el tiempo moverse sin dejar de mirar.
            '<span class="aw-sello" id="aw-sello"></span>' +
          '</div>' +
          '<div class="aw-tiempo">' +
            '<button type="button" id="aw-play" aria-label="' +
              esc(t.mapaReproducir) + '">▶</button>' +
            '<div class="aw-pista" id="aw-pista">' +
              '<input type="range" id="aw-hora" min="0" max="0" value="0" ' +
                'aria-label="' + esc(t.afuera) + '">' +
              '<div class="aw-bandas" id="aw-bandas"></div>' +
              '<div class="aw-marcas" id="aw-marcas"></div>' +
            '</div>' +
            '<button type="button" class="aw-noche" id="aw-ir-noche" hidden>' +
              esc(t.mapaNoche) + '</button>' +
            '<span id="aw-hora-rot"></span>' +
          '</div>' +
          '<figcaption class="aw-cap" id="aw-mapa-pie">' + t.nubesPie +
            '<span class="aw-info izq" tabindex="0">?<span class="aw-pop"><b>' +
            esc(t.nubesTitulo) + '</b>' + esc(t.nubesNota) + '</span></span>' +
          '</figcaption>' +
        '</figure>' +
      '</div></div>';
  }

  /* CUIDADO CON MEDIR UNA CAJA QUE TODAVIA NO EXISTE. Un `|| 452` no basta:
     solo salta si el valor es 0, y en una pestania de fondo o con el panel
     todavia sin colocar `getBoundingClientRect` devuelve 1 pixel, que es
     verdadero y se cuela. Visto en vivo el 21-09-2026: con esa medida de 1
     pixel se le pidio a EUMETSAT una imagen de 5 x 3, y el navegador la
     acepto tan contento -- `naturalWidth: 5` -- sin un solo error en consola.
     Un fallo que no se queja es el peor que hay, asi que aqui se descarta
     cualquier medida por debajo de un minimo razonable. */
  function medir(elemento, anchoPorDefecto, altoPorDefecto) {
    var r = elemento.getBoundingClientRect();
    if (!(r.width > 80) || !(r.height > 40)) {
      return [anchoPorDefecto, altoPorDefecto];
    }
    return [r.width, r.height];
  }

  /* Cambia el `src` solo cuando la nueva imagen YA esta decodificada. A pelo
     deja el hueco vacio los segundos que tarda en bajar, y un parpadeo
     periodico se nota mucho mas que la imagen vieja que sustituye. Si la
     descarga falla, `onload` no llega y se queda la anterior, que es lo
     correcto: vale mas el ultimo cielo real que un hueco negro. */
  function intercambiar(img, url) {
    var previa = new Image();
    previa.onload = function () { img.src = previa.src; };
    previa.src = url;
  }

  // Un fallo mudo parece un fallo nuestro: si la imagen no llega, el hueco
  // dice por que en vez de quedarse negro sin explicacion.
  function vigilar(img, mensaje) {
    var marco = img.parentNode;
    img.addEventListener('error', function () {
      if (marco.querySelector('.aw-caida')) { return; }
      img.style.visibility = 'hidden';
      var aviso = document.createElement('div');
      aviso.className = 'aw-caida';
      aviso.textContent = mensaje;
      marco.appendChild(aviso);
    });
    img.addEventListener('load', function () {
      img.style.visibility = '';
      var caido = marco.querySelector('.aw-caida');
      if (caido) { marco.removeChild(caido); }
    });
  }

  /* EL MAPA. Tres capas que tienen que cuadrar al pixel: las bases sin nubes
     de la NASA de fondo, el campo del ECMWF encima y la marca del sitio. La
     caja de coordenadas la manda la REJILLA que publica el motor, y las otras
     dos se adaptan a ella. Al reves -- elegir un recorte bonito y luego
     colocar el campo dentro -- es como se consigue un mapa desplazado que
     nadie detecta, porque una nube 25 km mas al este sigue pareciendo una
     nube.

     Desde que se retiro Windy no queda un solo tercero que cargue al abrir la
     pagina salvo los que sirven pixeles: NASA para el fondo, el proxy de la
     camara, y nuestro propio repo de datos. */
  function hhmmUtc(d) {
    return ('0' + d.getUTCHours()).slice(-2) + ':' +
           ('0' + d.getUTCMinutes()).slice(-2);
  }

  /* La hora del fotograma sale de `ahora.json`, o sea del MOTOR, y no de la
     cabecera de la imagen. La imagen llega por un proxy -- el certificado de
     la camara no lo acepta ningun navegador -- y lo que el proxy sella es
     cuando la bajo EL: medido el 21-09-2026, nueve segundos de diferencia.
     Nueve segundos dan igual mientras todo funcione, y un reloj sirve justo
     para cuando no funciona: con la camara congelada el proxy seguiria
     diciendo "hace 0 minutos" sobre la imagen de anoche.

     DOS RELOJES Y NO UNO, y la diferencia importa porque el primer aviso que
     dio esta pagina fue FALSO. Decia "la camara lleva 32 minutos sin
     refrescar" y la camara estaba perfectamente: su ultimo fotograma era de
     hacia medio minuto. Lo que tenia 32 minutos era NUESTRA LECTURA -- el
     colector publica `ahora.json` cada pocos minutos y a veces se retrasa --,
     asi que el aviso le estaba echando la culpa a la camara del retraso del
     que la lee.

     Se arregla separando las dos edades, que ya viajan las dos en el fichero:

       `leido_utc - allsky_utc`  cuanto de viejo estaba el fotograma CUANDO
                                 miramos. Esto si es la camara, y no depende
                                 de lo puntual que sea el colector.
       `ahora - leido_utc`       cuanto hace que miramos. Esto somos nosotros.

     Solo la primera enciende el aviso rojo. La segunda cambia la frase para
     decir que la informacion es vieja, que no es lo mismo ni de lejos. */
  var CAMARA_PARADA_MIN = 20;
  var LECTURA_VIEJA_MIN = 25;

  /* LA HORA TIENE QUE DESCRIBIR LA IMAGEN QUE HAY DEBAJO, y durante un rato
     no lo hizo. El rotulo salia de `allsky_utc`, que viene del motor y por
     tanto es tan viejo como la ultima publicacion -- diez minutos o mas --,
     mientras que la imagen que se ensenia se baja en cada refresco y es de
     hace segundos. Resultado: un pie que decia "hace 10 min" bajo una foto de
     hace uno. Lo pillo Nino, no yo, y mirando la foto: "no estoy seguro de que
     esto sea de hace diez minutos".

     Asi que la hora del rotulo pasa a salir del `Last-Modified` de la imagen
     QUE SE ESTA VIENDO. Sigue siendo la del proxy y no la de la camara -- son
     segundos de diferencia --, pero es la de ESA imagen.

     Y el aviso de camara parada se queda donde estaba, en la comparacion del
     motor, porque ahi el proxy no sirve: con la camara congelada seguiria
     sellando con la hora de ahora. Cada reloj para lo suyo. */
  function horaDeLaImagen(url) {
    return fetch(url, { method: 'HEAD' })
      .then(function (r) {
        var lm = r.ok ? r.headers.get('last-modified') : null;
        var d = lm ? new Date(lm) : null;
        return (d && !isNaN(d.getTime())) ? d : null;
      })
      .catch(function () { return null; });
  }

  function rotularCamara(caja, t, sensores, deLaImagen) {
    var rot = caja.querySelector('#aw-cam-hora');
    if (!rot) { return; }
    var iso = sensores && sensores.allsky_utc;
    var d = iso ? new Date(iso) : null;
    if (deLaImagen) { d = deLaImagen; }
    if (!d || isNaN(d.getTime())) { rot.textContent = ''; return; }
    var leido = sensores && sensores.leido_utc ? new Date(sensores.leido_utc) : null;
    if (leido && isNaN(leido.getTime())) { leido = null; }

    /* El aviso de camara parada sigue saliendo del motor: es la unica fuente
       que puede detectarlo, porque compara la hora de la camara con la de la
       lectura. El proxy no sirve para eso -- con la camara congelada seguiria
       sellando la hora de ahora -- pero si sirve, y mejor que nadie, para
       decir de cuando es la imagen que se esta viendo. */
    var cam = (sensores && sensores.allsky_utc) ? new Date(sensores.allsky_utc) : null;
    if (cam && isNaN(cam.getTime())) { cam = null; }
    var retraso = (leido && cam)
      ? Math.max(0, Math.round((leido.getTime() - cam.getTime()) / 60000)) : null;
    // Y la edad que se rotula es la de la imagen de debajo, no la del motor.
    var nuestra = Math.max(0, Math.round((Date.now() - d.getTime()) / 60000));

    var plantilla, minutos;
    if (retraso !== null && retraso > CAMARA_PARADA_MIN) {
      plantilla = t.camaraCongelada; minutos = retraso;
      if (cam) { d = cam; }
      rot.className = 'aw-hora alerta';
    } else if (nuestra > LECTURA_VIEJA_MIN) {
      plantilla = t.camaraVieja; minutos = nuestra;
      rot.className = 'aw-hora';
    } else {
      plantilla = t.camaraHora; minutos = nuestra;
      rot.className = 'aw-hora';
    }
    rot.textContent = plantilla
      .replace('{h}', hhmmUtc(d)).replace('{m}', minutos);
  }

  /* Las noches, sobre la barra de 48 horas. De esas 48, las que deciden si se
     monta el telescopio son las ~18 que caen de noche; una barra lisa las
     esconde entre las otras treinta. Los limites NO se calculan aqui: salen
     del crepusculo que publica el motor, que es el mismo que usa el veredicto
     de arriba. Calcularlos por nuestra cuenta seria la forma segura de acabar
     con dos ocasos distintos en la misma pagina. */
  function pintarNoches(caja, t, datos, horas) {
    var tira = caja.querySelector('#aw-bandas');
    if (!tira || horas.length < 2) { return null; }
    var t0 = new Date(horas[0]).getTime();
    var t1 = new Date(horas[horas.length - 1]).getTime();
    if (!(t1 > t0)) { return null; }
    var arranques = [];

    function banda(desde, hasta, clase, titulo) {
      if (!desde || !hasta) { return; }
      var a = new Date(desde).getTime(), b = new Date(hasta).getTime();
      if (isNaN(a) || isNaN(b) || b <= t0 || a >= t1) { return; }
      var i = Math.max(0, (a - t0) / (t1 - t0));
      var f = Math.min(1, (b - t0) / (t1 - t0));
      if (f <= i) { return; }
      var d = document.createElement('i');
      d.className = 'aw-banda ' + clase;
      d.style.left = (i * 100).toFixed(2) + '%';
      d.style.width = ((f - i) * 100).toFixed(2) + '%';
      d.title = titulo;
      tira.appendChild(d);
      // Todos los arranques de oscuridad, no solo el primero: el boton tiene
      // que poder llevar a la noche SIGUIENTE cuando ya estas en una.
      if (clase === 'oscura') {
        arranques.push((a - t0) / 3600000);
      }
    }

    var noches = (datos && datos.noches) || [];
    for (var k = 0; k < noches.length; k++) {
      var c = noches[k].crepusculo || {};
      banda(c.ocaso, c.astronomico_desde, 'crepusculo', t.mapaCrepusculo);
      banda(c.astronomico_desde, c.astronomico_hasta, 'oscura', t.mapaOscura);
      banda(c.astronomico_hasta, c.orto, 'crepusculo', t.mapaCrepusculo);
    }
    arranques.sort(function (a, b) { return a - b; });
    return arranques;
  }

  /* LA COSTA, dibujada por nosotros. Existe porque el fondo del futuro no
     puede ser el satelite: el satelite ES nubes, y poner nubes previstas
     encima de nubes observadas es pedirle a quien mira que distinga dos cosas
     blancas sin decirle cual es cual. Al avanzar la barra el satelite se apaga
     y hace falta ALGO que siga diciendo donde esta uno; eso es la costa.

     Natural Earth 1:10m, dominio publico, recortada una vez a la caja del mapa
     y guardada al lado: 9 trazos, 1.331 puntos, 20 kB. Bajar los 10 MB del
     original en cada visita para quedarse con esto no tendria ningun sentido.

     La proyeccion es la misma que la del satelite y la del campo -- lineal en
     longitud y latitud, que es lo que sirve EUMETSAT con `crs=CRS:84` --, asi
     que las tres capas cuadran sin nada que ajustar. */
  /* LAS DOS BASES SIN NUBES. Este era el nudo de todo el bloque: el fondo no
     puede ser una imagen que YA tiene nubes, porque entonces pintar encima las
     previstas obliga a distinguir dos cosas blancas sin decir cual es cual.
     Pero quitar el fondo y dejar solo la costa tiraba lo que hacia bonito al
     mapa -- la tierra como es -- y con ella la referencia.

     La salida es un fondo que es tierra DE VERDAD y no tiene ni una nube: los
     mosaicos de la NASA, que son composiciones de muchos dias justamente para
     quitarlas. Via GIBS, sin clave, sin coste y con el recorte que le pidas.
     Comprobado el 21-09-2026 sobre nuestra caja: 83 kB el de dia, 100 kB el de
     noche.

     Y son DOS porque la pagina se usa de noche: `BlueMarble_NextGeneration` es
     color natural a 500 m, y `VIIRS_Black_Marble` son las luces. Esa segunda
     no es decoracion en una web de astronomia -- esas luces SON la
     contaminacion luminica, y Nerpio es el hueco oscuro del centro. Se funden
     con la hora que toque, que la sabemos porque el motor publica el
     crepusculo. */
  var GIBS = 'https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi';
  var GIBS_DIA = 'BlueMarble_NextGeneration';
  var GIBS_NOCHE = 'VIIRS_Black_Marble';

  function urlBase(capa, bbox, ancho, alto) {
    var px = Math.min(Math.round(ancho * 2), 1400);
    return GIBS + '?SERVICE=WMS&REQUEST=GetMap&VERSION=1.1.1&SRS=EPSG:4326' +
      '&FORMAT=image/jpeg&LAYERS=' + encodeURIComponent(capa) +
      '&WIDTH=' + px + '&HEIGHT=' + Math.round(px * alto / ancho) +
      // WMS 1.1.1 con EPSG:4326 va en orden longitud, latitud. En 1.3.0 es al
      // reves, y ese cambio de orden es el clasico que deja el mapa en el mar.
      '&BBOX=' + bbox.map(function (v) { return v.toFixed(4); }).join(',');
  }

  /* Cuanto de noche es, de 0 a 1, en un instante. No se calcula aqui ninguna
     efemeride: se interpola entre el ocaso y la oscuridad astronomica que
     publica el motor, que son los mismos limites con los que estan pintadas
     las bandas de la barra y el veredicto de arriba. */
  function nocturnidad(ms, noches) {
    for (var k = 0; k < (noches || []).length; k++) {
      var c = noches[k].crepusculo || {};
      var ocaso = +new Date(c.ocaso), d0 = +new Date(c.astronomico_desde);
      var d1 = +new Date(c.astronomico_hasta), orto = +new Date(c.orto);
      if (!(ms >= ocaso - 1 && ms <= orto + 1)) { continue; }
      if (ms >= d0 && ms <= d1) { return 1; }
      if (ms < d0) { return d0 > ocaso ? (ms - ocaso) / (d0 - ocaso) : 1; }
      return orto > d1 ? 1 - (ms - d1) / (orto - d1) : 1;
    }
    return 0;
  }

  var URL_COSTA = 'astroweather-costa.json';

  function pintarCosta(ctx, costa, bbox, ancho, alto) {
    if (!costa || !costa.lineas) { return; }
    var dx = bbox[2] - bbox[0], dy = bbox[3] - bbox[1];
    if (!(dx > 0) || !(dy > 0)) { return; }
    ctx.save();
    ctx.lineWidth = Math.max(1, ancho / 900);
    ctx.strokeStyle = 'rgba(207, 171, 74, 0.45)';
    ctx.lineJoin = 'round';
    for (var k = 0; k < costa.lineas.length; k++) {
      var linea = costa.lineas[k];
      ctx.beginPath();
      for (var p = 0; p < linea.length; p++) {
        var x = (linea[p][0] - bbox[0]) / dx * ancho;
        var y = (bbox[3] - linea[p][1]) / dy * alto;
        if (p === 0) { ctx.moveTo(x, y); } else { ctx.lineTo(x, y); }
      }
      ctx.stroke();
    }
    ctx.restore();
  }

  /* LAS FLECHAS DEL VIENTO. Menos que Windy a proposito: 16 x 8 sobre el mapa
     entero, una cada ~60 px. Windy llena la pantalla y a partir de cierta
     densidad las flechas dejan de informar y se convierten en textura.

     El color NO sale de una escala inventada para el mapa: sale de los
     umbrales de racha del motor, que viajan dentro del fichero. Por debajo del
     primero, oro apagado -- es contexto, no aviso. Del primero al segundo,
     ambar: ahi el guiado sufre en focal larga. Del segundo para arriba, rojo:
     ahi el techo cierra. Son los mismos numeros y los mismos colores que el
     veredicto de la cabecera, para que no puedan contarse dos historias.

     Y apuntan con el viento MEDIO mientras se pintan con la RACHA, que no es
     un descuido: la direccion la marca el flujo, pero lo que cierra el techo
     es el golpe. */
  function pintarViento(ctx, viento, k, base, ancho, alto) {
    if (!viento || !viento.campos) { return; }
    var k0 = Math.floor(k), f = k - k0;
    var serieU = viento.campos.u, serieV = viento.campos.v, serieR = viento.campos.racha;
    if (!serieU[k0]) { return; }
    var k1 = (f > 0.001 && serieU[k0 + 1]) ? k0 + 1 : k0;
    var g = f > 0.001 ? f : 0;

    function val(serie, i, off) {
      var a = serie[k0].charCodeAt(i) - base - off;
      var b = serie[k1].charCodeAt(i) - base - off;
      return a * (1 - g) + b * g;
    }

    // Una de cada dos cuando la caja es estrecha: en un movil, 128 flechas
    // sobre 340 px no son un mapa de viento, son ruido.
    var salto = ancho < 1200 ? 2 : 1;
    var paso = ancho / viento.nx;
    var largoMax = Math.min(paso * 0.62, 40) * (salto > 1 ? 1.5 : 1);
    var umbral = viento.umbrales || {};
    ctx.save();
    ctx.lineCap = 'round';
    for (var j = 0; j < viento.ny; j += salto) {
      for (var i = 0; i < viento.nx; i += salto) {
        var idx = j * viento.nx + i;
        var u = val(serieU, idx, viento.offset);
        var v = val(serieV, idx, viento.offset);
        var racha = val(serieR, idx, 0);
        var vel = Math.sqrt(u * u + v * v);
        if (!(vel > 0.3)) { continue; }
        // La fila j = 0 es la del SUR, y en el lienzo el sur esta abajo.
        var x = (i + 0.5) * paso;
        var y = alto - (j + 0.5) * (alto / viento.ny);
        // 12 m/s ya es la flecha entera: por encima lo que informa es el
        // color, y seguir alargando solo emborrona el mapa.
        /* ESCALA DE RAIZ Y CON SUELO. Con la escala lineal la mediana del
           viento -- 2 m/s, medido sobre la pasada de hoy -- daba una flecha de
           SEIS pixeles: no es que se leyera mal, es que casi no estaba. La
           raiz levanta el extremo flojo sin tocar el orden, y el suelo del
           30 % garantiza que toda flecha dibujada se vea. El precio es que el
           largo deja de ser proporcional, asi que el largo es indicativo y
           quien manda para decidir es el COLOR, que si sale de un umbral. */
        var largo = largoMax * (0.3 + 0.7 * Math.sqrt(Math.min(1, vel / 12)));
        var nx = u / vel, ny = -v / vel;   // v hacia el norte = hacia arriba
        var peligro = racha >= (umbral.cierre || 11.1);
        var aviso = !peligro && racha >= (umbral.degradado || 8.3);
        var x0 = x - nx * largo / 2, y0 = y - ny * largo / 2;
        var x1 = x + nx * largo / 2, y1 = y + ny * largo / 2;
        var p = Math.max(4, largo * 0.34), a = 2.4;

        function trazo() {
          ctx.beginPath();
          ctx.moveTo(x0, y0);
          ctx.lineTo(x1, y1);
          // La punta, para que se vea HACIA donde sopla y no solo el eje.
          ctx.moveTo(x1, y1);
          ctx.lineTo(x1 - nx * p + ny * p / a, y1 - ny * p - nx * p / a);
          ctx.moveTo(x1, y1);
          ctx.lineTo(x1 - nx * p - ny * p / a, y1 - ny * p + nx * p / a);
          ctx.stroke();
        }

        /* DOS PASADAS: primero un contorno oscuro y encima el color. Es el
           truco de toda la vida de la cartografia, y aqui no es adorno: este
           mapa cambia de fondo segun la hora -- tierra ocre de dia, luces de
           ciudad de noche -- y una flecha de un solo color se perdia sobre el
           continente justo cuando hacia falta. Con el contorno se lee igual
           sobre el mar oscuro, sobre la tierra clara y sobre una nube blanca,
           sin tener que gritar con el color. */
        var gordo = peligro || aviso ? 3.6 : 3.0;
        // El contorno, casi opaco: debajo puede haber luces de ciudad, que es
        // lo mas brillante del mapa, y un halo timido ahi no separa nada.
        ctx.strokeStyle = 'rgba(4, 6, 10, 0.78)';
        ctx.lineWidth = gordo + 2.8;
        trazo();
        ctx.strokeStyle = peligro ? 'rgba(240, 120, 120, 1)'
                        : aviso ? 'rgba(240, 186, 78, 1)'
                        : 'rgba(244, 234, 206, 0.95)';
        ctx.lineWidth = gordo;
        trazo();
      }
    }
    ctx.restore();
  }

  /* LAS MARCAS DE LA BARRA. Una barra de 48 horas sin rotulos obliga a
     contar cuadraditos para saber si estas en esta noche o en la siguiente,
     que es justo la pregunta. Se ponen las horas de seis en seis y el DIA en
     cada medianoche, porque el salto de dia es el unico sitio donde uno se
     pierde de verdad.

     El dia va a la derecha de su marca, no centrado: centrado, el rotulo de
     la medianoche se sale por la izquierda en la primera y por la derecha en
     la ultima, y recortarlo deja "mié" convertido en "ié". */
  var MARCA_CADA_H = 6;

  function pintarMarcas(caja, horas, lang) {
    var tira = caja.querySelector('#aw-marcas');
    if (!tira || horas.length < 2) { return; }
    tira.innerHTML = '';
    var t0 = new Date(horas[0]).getTime();
    var t1 = new Date(horas[horas.length - 1]).getTime();
    if (!(t1 > t0)) { return; }
    var idioma = lang === 'en' ? 'en-GB' : 'es-ES';

    for (var k = 0; k < horas.length; k++) {
      var d = new Date(horas[k]);
      var h = d.getHours();
      var medianoche = (h === 0);
      if (!medianoche && h % MARCA_CADA_H !== 0) { continue; }
      var pct = (d.getTime() - t0) / (t1 - t0) * 100;
      var m = document.createElement('i');
      m.className = 'aw-marca' + (medianoche ? ' dia' : '');
      m.style.left = pct.toFixed(2) + '%';
      tira.appendChild(m);
      var r = document.createElement('span');
      r.className = 'aw-rot' + (medianoche ? ' dia' : '');
      r.style.left = pct.toFixed(2) + '%';
      r.textContent = medianoche
        ? d.toLocaleDateString(idioma, { weekday: 'short', day: 'numeric' })
        : ('0' + h).slice(-2);
      tira.appendChild(r);
    }
  }

  function montarMapa(caja, t, datos) {
    var capa = caja.querySelector('.aw-frame.aw-map');
    if (!capa) { return; }
    var lienzo = capa.querySelector('#aw-mapa-nubes');
    var barra = caja.querySelector('#aw-hora');
    var rotulo = caja.querySelector('#aw-hora-rot');
    var boton = caja.querySelector('#aw-play');
    var tiempo = caja.querySelector('.aw-tiempo');
    var pie = caja.querySelector('#aw-mapa-pie');

    var medida = medir(capa, 921, 546);
    // El lienzo, en pixeles de DISPOSITIVO. Sin esto el campo sale borroso en
    // cualquier pantalla densa, que hoy son casi todas. Con tope en 2: a 3x la
    // superficie se triplica y no se gana nada visible.
    var dpr = Math.min(window.devicePixelRatio || 1, 2);
    lienzo.width = Math.round(medida[0] * dpr);
    lienzo.height = Math.round(medida[1] * dpr);

    /* Sin campo no hay mapa que pintar, pero SI hay fondo: las bases de la
       NASA no dependen del motor. Se dejan puestas y se retira la barra, que
       sin horas no lleva a ningun sitio. */
    function sinCampo(bbox) {
      if (tiempo) { tiempo.hidden = true; }
      if (pie) { pie.insertBefore(document.createTextNode(' ' + t.nubesSin), pie.firstChild); }
      var caja2 = bbox || [MAPA_SITIO.lon - 7.5, MAPA_SITIO.lat - 3.5,
                           MAPA_SITIO.lon + 7.5, MAPA_SITIO.lat + 3.5];
      var d = capa.querySelector('#aw-base-dia');
      var n = capa.querySelector('#aw-base-noche');
      if (d) { d.src = urlBase(GIBS_DIA, caja2, medida[0], medida[1]); }
      if (n) { n.src = urlBase(GIBS_NOCHE, caja2, medida[0], medida[1]); }
    }

    var sello = '?t=' + Math.floor(Date.now() / 300000);
    fetch(URL_NUBES + sello, { cache: 'no-cache' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .catch(function () { return null; })
      /* OJO con el nombre: aqui dentro `datos` es la PREVISION de la noche y
         `nubes` es el campo del mapa. Llamar `datos` a los dos -- que es lo que
         habia -- dejaba el crepusculo fuera de alcance sin un solo error. */
      .then(function (nubes) {
        if (!nubes || !nubes.rejilla || !window.AWNubes) { sinCampo(); return; }
        var r = nubes.rejilla;
        // La caja EXACTA de la rejilla. El satelite se pide con ella y el campo
        // se pinta sobre ella, asi que no hay nada que alinear a ojo.
        var bbox = [r.lon0, r.lat0,
                    r.lon0 + (r.nx - 1) * r.paso,
                    r.lat0 + (r.ny - 1) * r.paso];

        var horas = nubes.horas || [];
        if (!horas.length) { sinCampo(bbox); return; }
        barra.max = String(horas.length - 1);

        // Las noches se pintan con el crepusculo del motor, que viene en la
        // prevision, no en el campo de nubes. Si la prevision no llego, la
        // barra sigue funcionando: simplemente sale lisa.
        var nochesDe = pintarNoches(caja, t, datos, horas) || [];
        pintarMarcas(caja, horas, LANG);
        var sello = capa.querySelector('#aw-sello');
        /* LA SIGUIENTE NOCHE QUE TENGA POR DELANTE, no siempre la primera.
           Estando ya dentro de una noche, un boton que te deja donde estas no
           hace nada, y con dos noches en 48 horas lo que se quiere es saltar
           de una a la otra. Se busca el primer arranque de oscuridad que este
           por delante de donde estas; si no queda ninguno, vuelve al primero,
           que es lo que hace util pulsarlo dos veces. */
        var irNoche = caja.querySelector('#aw-ir-noche');
        if (irNoche && nochesDe.length) {
          irNoche.hidden = false;
          irNoche.addEventListener('click', function () {
            parar();
            var aqui = +barra.value;
            var destino = null;
            for (var i = 0; i < nochesDe.length; i++) {
              // Un margen de un cuarto de hora para que, parado justo en el
              // arranque, el boton lleve a la siguiente y no se quede quieto.
              if (nochesDe[i] > aqui + 0.25) { destino = nochesDe[i]; break; }
            }
            if (destino === null) { destino = nochesDe[0]; }
            // Al cuarto de hora HACIA ARRIBA, no al mas cercano: redondeando
            // al mas cercano, una oscuridad que empieza a las 21:36 dejaba el
            // mapa en las 21:30, seis minutos antes de que empezara. Un boton
            // que dice "ir a la noche" no puede dejarte en el crepusculo.
            destino = Math.max(0, Math.min(horas.length - 1, Math.ceil(destino * 4) / 4));
            barra.value = String(destino);
            pintar(destino);
          });
        }

        var ctx = lienzo.getContext('2d');
        var chip = caja.querySelector('#aw-fuente');
        var baseDia = capa.querySelector('#aw-base-dia');
        var baseNoche = capa.querySelector('#aw-base-noche');
        var costa = null;
        if (baseDia) { baseDia.src = urlBase(GIBS_DIA, bbox, medida[0], medida[1]); }
        if (baseNoche) { baseNoche.src = urlBase(GIBS_NOCHE, bbox, medida[0], medida[1]); }
        fetch(URL_COSTA, { cache: 'force-cache' })
          .then(function (c) { return c.ok ? c.json() : null; })
          .catch(function () { return null; })
          .then(function (c) { costa = c; pintar(+barra.value); });

        /* PASOS DE CUARTO DE HORA. El modelo es HORARIO: lo que va en medio se
           interpola en el tiempo entre las dos horas vecinas, y eso no es
           ciencia nueva -- no inventa estructura espacial, solo cruza dos
           campos del mismo modelo --, pero hay que decirlo y esta dicho en la
           nota. A cambio, la reproduccion deja de ser un pase de diapositivas
           de 48 saltos y se mueve. */
        barra.step = '0.25';
        var campos = {};
        function campoDe(k) {
          if (!campos[k]) {
            campos[k] = window.AWNubes.descodificar(nubes.campos.total[k],
                                                    nubes.codificacion);
          }
          return campos[k];
        }
        function mezcla(k) {
          var k0 = Math.floor(k), f = k - k0;
          var a = campoDe(k0);
          if (f < 0.001 || k0 + 1 >= horas.length) { return a; }
          var b = campoDe(k0 + 1), salida = new Array(a.length);
          for (var i = 0; i < a.length; i++) {
            // Un hueco en cualquiera de las dos puntas sigue siendo un hueco:
            // promediar con "no se sabe" produciria un numero que nadie dijo.
            salida[i] = (a[i] === null || b[i] === null)
              ? null : a[i] * (1 - f) + b[i] * f;
          }
          return salida;
        }

        /* EL INTERRUPTOR. En la casilla 0 manda la MEDIDA: el satelite entero y
           el lienzo vacio, sin un solo pixel de modelo encima. A partir de la
           casilla 1 manda el MODELO: el satelite se apaga -- no sabe lo que
           viene -- y queda la costa con el campo previsto.

           Nunca las dos a la vez, y esa es toda la idea. Pintar nubes
           previstas sobre nubes observadas obliga a distinguir dos cosas
           blancas sin decir cual es cual, y ademas mentia: al mover la barra a
           +12 h, la foto de debajo seguia siendo la de ahora. */
        var t0ms = +new Date(horas[0]);
        function pintar(k) {
          k = Math.max(0, Math.min(horas.length - 1, +k || 0));
          var esAhora = (k < 0.001);
          var cuando = t0ms + k * 3600000;
          // Las bases de la NASA se funden con la hora que se esta mirando: de
          // dia el color natural, de noche las luces. Debajo del Meteosat
          // cuando manda el Meteosat, asi que el cambio no se ve en "ahora".
          if (baseNoche) {
            baseNoche.style.opacity = nocturnidad(cuando, datos && datos.noches);
          }
          // El chip dice SIEMPRE lo mismo, y por eso sigue: desde que se
          // retiro el Meteosat todo lo que hay en este mapa es prevision, y un
          // mapa que se parece a una foto tiene que decir que no lo es.
          if (chip) { chip.textContent = t.fuentePrevisto; }
          ctx.clearRect(0, 0, lienzo.width, lienzo.height);
          // La primera casilla es AHORA, y se dice: una barra que empieza en
          // una hora cualquiera invita a leer el mapa como si fuera medida.
          var iso = new Date(cuando).toISOString();
          rotulo.textContent = hora(iso) + ' UTC' + (esAhora ? ' · ' + t.mapaAhora : '');
          if (sello) {
            sello.textContent =
              new Date(cuando).toLocaleDateString(LANG === 'en' ? 'en-GB' : 'es-ES',
                { weekday: 'short', day: 'numeric', month: 'short' }) +
              ' · ' + hora(iso) + ' UTC' + (esAhora ? ' · ' + t.mapaAhora : '');
            sello.className = 'aw-sello' + (esAhora ? ' ahora' : '');
          }
          window.AWNubes.pintar(ctx, {
            campo: mezcla(k), nx: r.nx, ny: r.ny,
            ancho: lienzo.width, alto: lienzo.height,
            /* 0,35 de celda, y el numero sale de medir, no de probar a ojo.
               Sobre el mapa real, con celdas de 45 px: sin desenfoque el
               flanco de una nube pasa del 10 % al 90 % en 29 px -- un canto --
               y hay mesetas planas de 96 px; a 0,35 el flanco se abre a 129 px
               y la meseta baja a 59. Mas alla no compensa: a 0,5 la meseta
               cae a 28 pero el pico de opacidad se desploma de 105 a 72,
               porque difuminar reparte y las nubes finas se desvanecen.
               Se calcula y no se fija: la celda mide distinto en pantalla
               segun el ancho del marco. */
            suavizado: Math.round(lienzo.width / (r.nx - 1) * 0.35),
            // Compensa lo que el desenfoque se lleva del pico: con 0,85 y
            // difuminado, una nube cerrada se quedaba en translucida.
            opacidadMax: 0.95,
          });
          /* LA COSTA VA ENCIMA DEL CAMPO, no debajo, y se vio midiendo: con
             la costa abajo, en Cabo de Gata -- 64 % de nube prevista a +8 h --
             los 169 pixeles del entorno eran velo y NINGUNO era oro. El velo
             llega a alfa 185 sobre un filete de un pixel y se lo traga entero.
             Justo donde hay nubes, que es donde uno mira, desaparecia la unica
             referencia geografica que queda con el satelite apagado. */
          pintarCosta(ctx, costa, bbox, lienzo.width, lienzo.height);
          pintarViento(ctx, nubes.viento, k, nubes.codificacion.base,
                       lienzo.width, lienzo.height);
        }
        pintar(0);
        barra.addEventListener('input', function () { parar(); pintar(+barra.value); });

        var reloj = null;
        function parar() {
          if (!reloj) { return; }
          clearInterval(reloj); reloj = null;
          boton.textContent = '▶';
          boton.setAttribute('aria-label', t.mapaReproducir);
        }
        boton.addEventListener('click', function () {
          if (reloj) { parar(); return; }
          boton.textContent = '❘❘';
          boton.setAttribute('aria-label', t.mapaPausar);
          reloj = setInterval(function () {
            var k = +barra.value + 0.25;
            if (k > horas.length - 1) { k = 0; }
            barra.value = String(k);
            pintar(k);
          }, MAPA_PASO_MS);
        });
      });
  }

  function montarAfuera(caja, t, datos) {
    montarMapa(caja, t, datos);
    rotularCamara(caja, t, datos && datos.sensores);

    /* LA CAMARA. Sello de minuto y a correr; la hora va quemada en el pixel,
       asi que la propia imagen confiesa su edad sin que la pagina la mida. */
    var ojo = caja.querySelector('#aw-allsky');
    if (ojo) { vigilar(ojo, t.camaraCaida); }

    function refrescarCamara() {
      if (!ojo) { return; }
      var url = urlAllsky();
      intercambiar(ojo, url);
      // La hora, de la MISMA url que se acaba de pedir. El HEAD sale de cache
      // -- es la imagen que el navegador ya tiene -- asi que no es una
      // descarga mas, son unas cabeceras.
      horaDeLaImagen(url).then(function (cuando) {
        rotularCamara(caja, t, datos && datos.sensores, cuando);
      });
    }
    refrescarCamara();

    setInterval(refrescarCamara, ALLSKY_MS);
    // Volver a la pestania es justo el momento en el que lo pegado es mas
    // viejo: quien vuelve lo hace para mirar el cielo de AHORA.
    document.addEventListener('visibilitychange', function () {
      if (document.hidden) { return; }
      refrescarCamara();
    });
  }

  // Los colores de las trazas. Son los del mockup del motor: elegidos para
  // distinguirse entre sí sobre un cielo azul o naranja, que es lo que hay
  // debajo.
  var COLORES = ['#5fcf95', '#e8ad52', '#7fb0ef', '#c79ada', '#f0705a',
                 '#79cfc2', '#b9c473', '#e08aa6', '#6fc3dd', '#d0a86b'];
  var MAX_OBJETOS = 6;

  function bloqueElegir(t) {
    return '<div class="aw-pick"><h3>' + esc(t.elegir) + '</h3>' +
      '<div class="aw-buscador">' +
        '<div class="aw-search">' +
        '<input type="search" id="aw-q" autocomplete="off" placeholder="' + esc(t.buscar) + '">' +
        '<div class="aw-results" id="aw-res" hidden></div></div>' +
        '<select id="aw-reco" class="aw-reco" aria-label="' + esc(t.recoTitulo) + '"></select>' +
      '</div>' +
      '<div id="aw-chosen"><div class="aw-hint">' + esc(t.pista) + '</div></div></div>';
  }

  // ------------------------------------------------ CLAVE DE COLOR --------
  function bloqueClave(cupula, t) {
    if (!window.AWDome || !window.AWDome.muestras) { return ''; }
    var filas;
    try { filas = window.AWDome.muestras(cupula); } catch (e) { return ''; }
    /* SIN DESGLOSE DE POLVO, EL ROJO SALE CORTO, y hasta hoy nada lo decia.
       La bóveda no pinta la calima desde `dust_alert` sino desde `aod_site`,
       que es continuo. Y `extinction.evaluate` corrige el aerosol por la
       altura del sitio: sin saber qué parte es polvo, rebaja TAMBIÉN el polvo
       — que viaja por encima del observatorio y no se rebaja —, así que
       `aod_site` sale por debajo y el render se ve más limpio de lo que está.
       Medido el 01-09-2026: un 14 % en la k.

       Aquí importa más que en la tabla, porque allí faltaba un aviso y aquí
       está mal el PÍXEL, que es lo que la gente mira.

       `=== false` a propósito y no un `!`: `undefined` es un payload anterior
       al 03-09-2026, y de ese no sabemos si había desglose o no. Callar es lo
       único honesto ahí; inventarse el aviso sería el mismo error al revés. */
    var transp = (cupula && cupula.transparency) || {};
    var aviso = transp.species_resolved === false
      ? '<div class="aviso">' + esc(t.claveSinPolvo) + '</div>' : '';
    return '<div class="aw-key"><span class="lbl">' + esc(t.clave) +
      ' · ' + window.AWDome.muestraAltitud + '°' +
      '<span class="aw-info abajo" tabindex="0">?<span class="aw-pop"><b>' +
      esc(t.claveTitulo) + '</b>' + esc(t.claveNota) + '</span></span></span>' +
      filas.map(function (f) {
        return '<div class="sw">' +
          '<i style="background:rgb(' + f.rgb.join(',') + ')"></i>' +
          '<span>' + esc(t.muestras[f.clave] || f.clave) + '</span>' +
          '<b>' + f.mag.toFixed(1) + '</b></div>';
      }).join('') + aviso + '</div>';
  }

  /* LA VENTANA QUE SE PINTA, y la pintan los dos: la línea de tiempo y los
     perfiles. No es que se hayan cuadrado a mano, es que miden lo mismo — por
     eso el cursor de arriba cae en la misma vertical que el de abajo.

     Va de una hora antes de la oscuridad astronómica a una hora después. NO es
     la ventana del producto, que va de una hora antes de la puesta a una hora
     después de la salida: esa es la correcta para contar horas utilizables —
     el crepúsculo sirve para planetaria — pero pintada ocupa media gráfica con
     un cielo en el que no se hace cielo profundo, y aplasta la noche de verdad
     contra el centro. */
  var MARGEN_VENTANA_MS = 3600 * 1000;

  function ventanaNoche(marcos) {
    var n = marcos.length;
    if (!n) { return { desde: 0, hasta: 0 }; }
    var completa = { desde: 0, hasta: n - 1 };
    var primero = -1, ultimo = -1;
    marcos.forEach(function (m, i) {
      if (m.dark) { if (primero < 0) { primero = i; } ultimo = i; }
    });
    if (primero < 0) { return completa; }
    var ms = marcos.map(function (m) { return new Date(m.t).getTime(); });
    if (!isFinite(ms[primero]) || !isFinite(ms[ultimo])) { return completa; }
    var v = { desde: 0, hasta: n - 1 };
    for (var i = 0; i < n; i++) {
      if (ms[i] <= ms[primero] - MARGEN_VENTANA_MS) { v.desde = i; }
    }
    for (var j = n - 1; j >= 0; j--) {
      if (ms[j] >= ms[ultimo] + MARGEN_VENTANA_MS) { v.hasta = j; }
    }
    return (v.hasta - v.desde >= 2) ? v : completa;
  }

  /* EL EJE DE TIEMPO, y hasta hoy no era de tiempo: era lineal en INDICE DE
     MARCO mientras la rejilla del motor es ADAPTATIVA -- 30 minutos en el
     crepusculo y 10 en la noche cerrada (`night.adaptive_hours(10, 30)`). Cada
     paso de media hora se dibujaba con el mismo ancho que uno de diez, o sea
     que el crepusculo salia estirado al triple y la noche aplastada, y la
     curva de altura -- que es suave, es geometria -- llegaba con un CODO en
     cada cambio de rejilla, a las 22:07 y a las 06:57.

     No era la interpolacion, era el eje: la curva estaba bien y el sitio donde
     se pintaba cada punto, mal. Ahora la posicion sale del instante, asi que
     una hora de reloj mide lo mismo en toda la grafica, la linea de tiempo de
     arriba y los perfiles de abajo siguen midiendo lo mismo (que es lo que
     mantiene los dos cursores en la misma vertical) y los codos desaparecen
     solos. */
  function escalaTiempo(marcos, v) {
    var ms = marcos.map(function (m) { return new Date(m.t).getTime(); });
    var t0 = ms[v.desde], t1 = ms[v.hasta];
    var ancho = t1 - t0;
    if (!isFinite(ancho) || ancho <= 0) {
      // Sin instantes utilizables se cae al indice, que es lo que habia: peor
      // reparto, pero nunca una division por cero ni una curva sin dibujar.
      var n = Math.max(1, v.hasta - v.desde);
      return function (j) { return Math.max(0, Math.min(1, (j - v.desde) / n)); };
    }
    return function (j) { return Math.max(0, Math.min(1, (ms[j] - t0) / ancho)); };
  }

  // Sitio para respirar arriba y abajo de la curva, en unidades del viewBox.
  // Estan aqui fuera porque el eje de alturas, que se dibuja en HTML, tiene que
  // usar exactamente los mismos numeros o las etiquetas no caen en sus rayas.
  var PERFIL_TOP = 6, PERFIL_BOT = 4;

  function perfilY(a) {
    return PERFIL_TOP + (90 - Math.max(0, Math.min(90, a))) / 90 *
      (100 - PERFIL_TOP - PERFIL_BOT);
  }

  /* Suavizado monotono de Fritsch-Carlson, y la diferencia con una spline
     cualquiera importa: una Catmull-Rom se pasa de largo en los picos e INVENTA
     alturas que el objeto nunca alcanza, justo encima del maximo, que es el
     punto que la gente lee. Esta no puede — entre dos muestras se queda acotada
     por ellas. Suave y sin mentir. */
  function curvaSuave(pts) {
    var n = pts.length;
    if (n < 2) { return n ? 'M' + pts[0][0].toFixed(2) + ' ' + pts[0][1].toFixed(2) : ''; }
    var dx = [], m = [], i;
    for (i = 0; i < n - 1; i++) {
      dx.push(pts[i + 1][0] - pts[i][0]);
      m.push((pts[i + 1][1] - pts[i][1]) / (dx[i] || 1e-6));
    }
    var tg = [m[0]];
    for (i = 1; i < n - 1; i++) {
      if (m[i - 1] * m[i] <= 0) { tg.push(0); }
      else {
        var w1 = 2 * dx[i] + dx[i - 1], w2 = dx[i] + 2 * dx[i - 1];
        tg.push((w1 + w2) / (w1 / m[i - 1] + w2 / m[i]));
      }
    }
    tg.push(m[n - 2]);
    var d = 'M' + pts[0][0].toFixed(2) + ' ' + pts[0][1].toFixed(2);
    for (i = 0; i < n - 1; i++) {
      var h = dx[i] / 3;
      d += ' C' + (pts[i][0] + h).toFixed(2) + ' ' + (pts[i][1] + tg[i] * h).toFixed(2) +
           ' ' + (pts[i + 1][0] - h).toFixed(2) + ' ' + (pts[i + 1][1] - tg[i + 1] * h).toFixed(2) +
           ' ' + pts[i + 1][0].toFixed(2) + ' ' + pts[i + 1][1].toFixed(2);
    }
    return d;
  }

  // -------------------------------------------------- LÍNEA DE TIEMPO -----
  // Una barra con la oscuridad astronómica marcada, no un control deslizante
  // pelado: lo que se quiere ver de un vistazo es CUÁNTO de la noche es noche
  // de verdad y dónde estás dentro de ella.
  function bloqueTiempo(marcos, indice, t, v) {
    var n = v.hasta - v.desde;
    if (n < 1) { return ''; }
    var frac = escalaTiempo(marcos, v);
    var pos = function (i) { return frac(i) * 100; };
    var partes = [];
    // Tres regímenes, no dos: día, crepúsculo y noche cerrada. Antes solo se
    // pintaba la noche y los dos extremos quedaban en negro, que es justo el
    // color de lo contrario de lo que son.
    function banda(clase2, desde, hasta) {
      if (hasta <= desde) { return; }
      partes.push('<div class="' + clase2 + '" style="left:' + pos(desde) +
        '%;width:' + (pos(hasta) - pos(desde)) + '%"></div>');
    }
    var regimen = function (f) {
      // `sky_mag_trustworthy` es falso donde el ajuste de crepúsculo ya no
      // llega (Sol por encima de −8°): eso es de día a todos los efectos.
      if (f.sky_mag_trustworthy === false) { return 'dia'; }
      return f.dark ? 'noche' : 'crepusculo';
    };
    var actual = regimen(marcos[v.desde]), desde = v.desde;
    for (var k = v.desde + 1; k <= v.hasta + 1; k++) {
      var r = (k <= v.hasta) ? regimen(marcos[k]) : null;
      if (r !== actual) {
        banda(actual, desde, k - 1);
        actual = r; desde = k - 1;
      }
    }
    // Marcas cada hora de reloj, no cada cuatro muestras: con el eje en tiempo
    // real "cada cuatro" reparte las etiquetas a distancias distintas segun la
    // rejilla, y una escala que no es regular se lee como si el tiempo tampoco
    // lo fuera. La etiqueta sigue siendo la del motor -- hora del sitio -- y
    // no una que calcule aqui con la zona horaria del visitante.
    var HORA = 3600000;
    var cuando = marcos.map(function (m) { return new Date(m.t).getTime(); });
    var salto = (cuando[v.hasta] - cuando[v.desde]) > 10 * HORA ? 2 * HORA : HORA;
    var ultima = -Infinity;
    for (var i = v.desde; i <= v.hasta; i++) {
      if (cuando[i] - ultima < salto) { continue; }
      ultima = cuando[i];
      partes.push('<div class="tick" style="left:' + pos(i) + '%"></div>');
      partes.push('<span class="lbl" style="left:' + pos(i) + '%">' +
        esc(marcos[i].label) + '</span>');
    }
    partes.push('<div class="cur" id="aw-cur" style="left:' + pos(indice) + '%"></div>');
    // Los mandos van ENCIMA y la pista sola en su línea, a lo ancho. Estaban
    // los tres en fila, así que la pista era más estrecha que las gráficas de
    // los objetos por lo que ocupaban el botón y la hora, y los dos cursores
    // no caían en la misma vertical aunque midieran lo mismo.
    return '<div class="aw-timeline">' +
      '<div class="mandos">' +
        '<button type="button" class="aw-play" id="aw-play" aria-label="' +
          esc(t.reproducir) + '" title="' + esc(t.reproducir) + '">▶</button>' +
        '<span class="now" id="aw-t-lab">' + esc(marcos[indice].label) + '</span>' +
      '</div>' +
      '<div class="track" id="aw-track" role="slider" tabindex="0" ' +
        'aria-valuemin="' + v.desde + '" aria-valuemax="' + v.hasta +
        '" aria-valuenow="' + indice + '" aria-label="' + esc(t.horaCupula) + '">' +
        partes.join('') + '</div></div>';
  }

  /* Etiquetas que no se pisan. Cuántas horas caben depende del ancho REAL, y
     eso no se sabe cuando se arma el HTML: en el móvil las diez horas de la
     noche salían una encima de otra, «07 22:07 23:07 00:07». Se pintan todas y
     después se apaga la que solape con la anterior, MEDIDO. Las marcas se
     quedan: son de un píxel y no estorban, y sin ellas la escala pierde el
     detalle que la etiqueta ya no da. */
  function aclararEtiquetas(pista) {
    if (!pista) { return; }
    var limites = pista.getBoundingClientRect();
    var primera = pista.querySelector('.lbl');
    // Si la pista no da ni para una etiqueta es que todavía no está pintada, o
    // está dentro de algo oculto: TODAS caen en el mismo punto y esta función
    // las apagaría todas menos una, para siempre, porque nadie la vuelve a
    // llamar. Medir ahí no es medir. El observador de tamaño la repite en
    // cuanto hay ancho de verdad.
    if (!primera || limites.width < primera.getBoundingClientRect().width) { return; }
    var derecha = -Infinity;
    [].slice.call(pista.querySelectorAll('.lbl')).forEach(function (el) {
      el.style.display = '';
      // Centrada sobre su marca, salvo en los extremos: la primera va pegada
      // al borde de la pista, así que centrada se sale por la izquierda y se
      // leía «07» donde ponía 21:07.
      el.style.transform = 'translateX(-50%)';
      var caja = el.getBoundingClientRect();
      if (!caja.width) { return; }
      if (caja.left < limites.left) { el.style.transform = 'translateX(0)'; }
      else if (caja.right > limites.right) { el.style.transform = 'translateX(-100%)'; }
      caja = el.getBoundingClientRect();
      if (caja.left < derecha + 7) { el.style.display = 'none'; }
      else { derecha = caja.right; }
    });
  }

  // ------------------------------------------------- PERFIL POR OBJETO ----
  // Los tonos de "qué lo limita". Bajados de saturación respecto a los de
  // antes: aquí son un fondo, no un aviso, y el aviso ya lo da el veredicto de
  // la cabecera.
  var TINTE_LIMITA = { c: '#c2666b', l: '#c9a052', f: '#c9a052', a: '#8b909e',
                       n: '#5fb478', '-': 'rgba(255,255,255,0.05)' };

  // Cada SVG necesita ids propios para sus degradados: dos objetos en la misma
  // página compartirían la definición y el segundo saldría del color del
  // primero.
  var perfilSeq = 0;

  function perfilSvg(objeto, color, t, v, minAlt, marcos) {
    var alt = objeto.alt || [];
    var desde = v.desde, hasta = Math.min(v.hasta, alt.length - 1);
    if (hasta - desde < 1) { return ''; }
    var W = 100, H = 100, base = perfilY(0);
    // La escala es la de la VENTANA ENTERA, la misma que la línea de tiempo, y
    // no la del tramo que este objeto tenga serie: los dos cursores tienen que
    // caer en la misma vertical. Si la serie se queda corta, la curva termina
    // antes, que es lo honesto; lo que no puede es reescalarse para llenar.
    var frac = escalaTiempo(marcos, v);
    var x = function (i) { return frac(i) * W; };
    // El trozo de eje que representa cada muestra va de la mitad del hueco
    // anterior a la mitad del siguiente. Con la rejilla adaptativa NO son
    // todos iguales: una muestra de crepúsculo vale media hora y una de noche
    // cerrada diez minutos.
    var izq = function (j) { return j <= desde ? x(desde) : (x(j - 1) + x(j)) / 2; };
    var der = function (j) { return j >= hasta ? x(hasta) : (x(j) + x(j + 1)) / 2; };
    var id = 'awp' + (++perfilSeq);

    var puntos = [];
    for (var i = desde; i <= hasta; i++) { puntos.push([x(i), perfilY(alt[i])]); }
    var curva = curvaSuave(puntos);
    // El área bajo la curva, cerrada por el horizonte. Sirve de recorte: los
    // colores de "qué lo limita" van DENTRO, así que el borde de arriba es la
    // curva y no la escalera de barras que había.
    var area = curva + ' L' + x(hasta).toFixed(2) + ' ' + base.toFixed(2) +
               ' L' + x(desde).toFixed(2) + ' ' + base.toFixed(2) + ' Z';

    var franjas = '';
    for (var j = desde; j <= hasta; j++) {
      var codigo = (objeto.limita || '').charAt(j) || '-';
      // Se solapan un pelin. Pegadas justas, el borde compartido cae en un pixel
      // fraccionario y el antialias deja una raya mas clara en cada junta: el
      // relleno salia con una empalizada de lineas verticales de arriba abajo.
      var a = izq(j) - 0.04, b = der(j) + 0.04;
      franjas += '<rect x="' + a.toFixed(2) + '" y="0" width="' +
        (b - a).toFixed(2) + '" height="' + H + '" fill="' +
        TINTE_LIMITA[codigo] + '"/>';
    }

    function hito(i) {
      if (i === null || i === undefined || i < desde || i > hasta) { return ''; }
      return '<line class="hito max" x1="' + x(i).toFixed(2) + '" x2="' + x(i).toFixed(2) +
        '" y1="' + PERFIL_TOP + '" y2="' + base.toFixed(2) +
        '" vector-effect="non-scaling-stroke"/>';
    }

    var rayas = [90, 60, 30, 0].map(function (a) {
      return '<line class="grid" x1="0" x2="' + W + '" y1="' + perfilY(a).toFixed(2) +
        '" y2="' + perfilY(a).toFixed(2) + '"/>';
    }).join('');
    var minimo = (typeof minAlt === 'number')
      ? '<line class="min" x1="0" x2="' + W + '" y1="' + perfilY(minAlt).toFixed(2) +
        '" y2="' + perfilY(minAlt).toFixed(2) + '"/>' : '';

    var hits = '';
    for (var k = desde; k <= hasta; k++) {
      hits += '<rect class="hit" data-i="' + k + '" x="' + izq(k).toFixed(2) +
        '" y="0" width="' + (der(k) - izq(k)).toFixed(2) + '" height="' + H + '"/>';
    }

    return '<svg viewBox="0 0 ' + W + ' ' + H + '" preserveAspectRatio="none" role="img">' +
      '<defs>' +
        '<clipPath id="' + id + 'a" clipPathUnits="userSpaceOnUse">' +
          '<path d="' + area + '"/></clipPath>' +
        // El desvanecido: el color de lo que limita pesa abajo y se disuelve
        // hacia arriba, para que la curva se lea por encima de su propio fondo.
        '<linearGradient id="' + id + 'f" x1="0" y1="0" x2="0" y2="1">' +
          '<stop offset="0" stop-color="#fff" stop-opacity="0.07"/>' +
          '<stop offset="1" stop-color="#fff" stop-opacity="0.62"/></linearGradient>' +
        '<mask id="' + id + 'm" maskUnits="userSpaceOnUse" x="0" y="0" width="' + W +
          '" height="' + H + '">' +
          '<rect x="0" y="0" width="' + W + '" height="' + H + '" fill="url(#' + id + 'f)"/>' +
        '</mask>' +
        // Y el color del objeto tiñe el área entera, muy flojo, para que cada
        // carril se distinga del de al lado sin depender solo de la línea.
        '<linearGradient id="' + id + 'c" x1="0" y1="0" x2="0" y2="1">' +
          '<stop offset="0" stop-color="' + color + '" stop-opacity="0.22"/>' +
          '<stop offset="1" stop-color="' + color + '" stop-opacity="0.01"/></linearGradient>' +
      '</defs>' +
      rayas + minimo +
      '<g clip-path="url(#' + id + 'a)" mask="url(#' + id + 'm)">' + franjas + '</g>' +
      '<path d="' + area + '" fill="url(#' + id + 'c)"/>' +
      hito(objeto.i_max) +
      '<path d="' + curva + '" fill="none" stroke="' + color +
        '" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"' +
        ' vector-effect="non-scaling-stroke"/>' +
      '<line class="cursor" x1="0" x2="0" y1="' + PERFIL_TOP + '" y2="' + base.toFixed(2) +
        '" vector-effect="non-scaling-stroke"/>' + hits + '</svg>';
  }

  /* El eje de alturas va en HTML y no dentro del SVG, y no por gusto: el SVG se
     estira con `preserveAspectRatio="none"` — que es justo lo que le permite
     ocupar el mismo ancho exacto que la línea de tiempo — y ahí dentro
     cualquier texto se estira con él y sale deformado. */
  function ejeHtml() {
    return '<div class="aw-eje" aria-hidden="true">' +
      [90, 60, 30, 0].map(function (a) {
        return '<span style="top:' + perfilY(a).toFixed(2) + '%">' + a + '°</span>';
      }).join('') + '</div>';
  }

  // La etiqueta va FUERA del SVG, en HTML: dentro se estira con
  // `preserveAspectRatio="none"` y el texto sale deformado. Y va ENCIMA de la
  // curva, que es donde no pisa nada.
  function hitosHtml(objeto, marcos, t, v) {
    var i = objeto.i_max;
    if (i === null || i === undefined || i < v.desde || i > v.hasta || !marcos[i]) {
      return '';
    }
    return '<div class="aw-hitos"><span class="hito max" style="left:' +
      (escalaTiempo(marcos, v)(i) * 100).toFixed(2) + '%">' +
      num(objeto.alt[i], 0) + '° · ' + esc(marcos[i].label) + '</span></div>';
  }

  /* Ascension recta y declinacion en el formato que se teclea en una montura:
     horas la primera, grados la segunda. Los decimales van en el `title`, que
     es lo que hace falta para pegar en un plate solve. */
  function sexagesimal(grados, esHora) {
    if (typeof grados !== 'number' || !isFinite(grados)) { return ''; }
    var v = esHora ? ((grados % 360) + 360) % 360 / 15 : Math.abs(grados);
    var a = Math.floor(v);
    var m = Math.floor((v - a) * 60);
    var sg = Math.round((((v - a) * 60) - m) * 60);
    if (sg === 60) { sg = 0; m += 1; }
    if (m === 60) { m = 0; a += 1; }
    var dd = function (x) { return (x < 10 ? '0' : '') + x; };
    return esHora
      ? a + 'h ' + dd(m) + 'm ' + dd(sg) + 's'
      : (grados < 0 ? '−' : '+') + a + '° ' + dd(m) + '′ ' + dd(sg) + '″';
  }

  function coordenadasHtml(objeto, t) {
    if (typeof objeto.ra !== 'number' || typeof objeto.dec !== 'number') { return ''; }
    return '<span class="q coord" title="' + esc(t.coordenadas) + ': ' +
      num(objeto.ra, 4) + '° / ' + num(objeto.dec, 4) + '° (J2000)">' +
      esc(sexagesimal(objeto.ra, true)) + ' · ' +
      esc(sexagesimal(objeto.dec, false)) + '</span>';
  }

  function minimoLuna(objeto) {
    var serie = objeto.sep_luna || [];
    var vivos = serie.filter(function (v) { return typeof v === 'number'; });
    if (!vivos.length) {
      return typeof objeto.separacion_luna === 'number' ? objeto.separacion_luna : null;
    }
    return Math.min.apply(null, vivos);
  }

  function carril(objeto, color, t, marcos, v, minAlt) {
    return '<div class="aw-lane" data-obj="' + esc(objeto.nombre) + '">' +
      '<div class="head">' +
        '<i class="dot" style="background:' + color + '"></i>' +
        '<span class="n">' + esc(objeto.nombre) +
          // La procedencia de la curva, al lado del nombre y plegada: era un
          // párrafo de tres líneas explicando un detalle de fontanería nuestro
          // que al que mira el gráfico no le cambia nada de lo que va a hacer.
          (objeto.sinTraza
            ? '<span class="aw-info izq abajo" tabindex="0">?<span class="aw-pop"><b>' +
              esc(t.sinTrazaTitulo) + '</b>' + esc(t.sinTraza) + '</span></span>'
            : '') + '</span>' +
        // Las coordenadas, para TODOS y no solo para los de fuera: es lo
        // primero que hace falta para apuntar, y tenerlas solo en los que el
        // motor no conoce era justo al reves de lo util.
        coordenadasHtml(objeto, t) +
        // Y qué son esas horas, a un clic. «0,0 h si despeja» sin explicar no
        // dice nada: no son horas de reloj, son horas EQUIVALENTES de una hora
        // de referencia, y el cero es una respuesta y no una casilla vacía.
        (objeto.externo ? ''
          : '<span class="q">' + num(objeto.horas_si_despeja) + ' ' + t.horas + ' ' +
              esc(t.siDespejaCorto) +
              '<span class="aw-info izq abajo" tabindex="0">?<span class="aw-pop"><b>' +
              esc(t.horasQueTitulo) + '</b>' + esc(t.horasQueSon) + '</span></span></span>' +
            '<span class="aw-tag ' + clase(objeto.veredicto) + '">' +
              esc(t.veredicto[objeto.veredicto] || objeto.veredicto) + '</span>') +
        // La separación mínima a la Luna en toda la noche: es la que decide si
        // el objeto es viable con esta fase, y por debajo de 40° el halo manda
        // sobre el encuadre entero en banda ancha.
        (minimoLuna(objeto) !== null
          ? '<span class="q luna' + (minimoLuna(objeto) < 40 ? ' cerca' : '') + '">☾ ' +
            num(minimoLuna(objeto), 0) + '° ' + esc(t.minimo) + '</span>'
          : '') +
        '<button type="button" class="quitar" data-quitar="' + esc(objeto.nombre) +
          '" aria-label="' + esc(t.quitar) + ' ' + esc(objeto.nombre) + '" title="' +
          esc(t.quitar) + '">×</button>' +
      '</div>' +
      hitosHtml(objeto, marcos, t, v) +
      '<div class="aw-profile">' + perfilSvg(objeto, color, t, v, minAlt, marcos) +
        ejeHtml() + '</div>' +
      (objeto.externo ? '<p class="aw-externo">' + esc(t.sinPuntuar) + '</p>' : '') +
      // El porqué del veredicto, que es lo que se ha venido a leer cuando el
      // veredicto es malo: «el cielo no baja de 20.0 mag/arcsec2 esta noche».
      (objeto.porque ? '<p class="aw-porque">' + esc(porqueEn(objeto.porque, t)) + '</p>' : '') +
      '<div class="aw-detail" data-detalle="' + esc(objeto.nombre) + '"></div>' +
    '</div>';
  }

  // ------------------------------------------- OBJETOS DE FUERA -----------
  // El catálogo del motor son 44 objetos curados. Para todo lo demás se
  // resuelve el nombre contra SIMBAD (servicio Sesame del CDS, que admite CORS)
  // o se aceptan coordenadas a mano.
  var SESAME = 'https://cds.unistra.fr/cgi-bin/nph-sesame/-oI/SNV?';

  function resolverNombre(nombre) {
    return fetch(SESAME + encodeURIComponent(nombre))
      .then(function (r) { return r.ok ? r.text() : Promise.reject(r.status); })
      .then(function (txt) {
        // Sesame devuelve texto con una linea "%J <ra> <dec> ..." en grados.
        var m = txt.match(/%J\s+([-+]?\d+\.?\d*)\s+([-+]?\d+\.?\d*)/);
        if (!m) { return null; }
        var oficial = txt.match(/%I\.0\s+(.+)/);
        return { ra: parseFloat(m[1]), dec: parseFloat(m[2]),
                 nombre: (oficial ? oficial[1].trim() : nombre) };
      });
  }

  function leerCoordenadas(texto) {
    var limpio = texto.replace(/[,;]/g, ' ').replace(/[hdms'"°]/gi, ' ').trim();
    var n = limpio.split(/\s+/).map(parseFloat);
    if (n.some(isNaN)) { return null; }
    if (n.length === 2) {                       // grados decimales
      return dentro(n[0], n[1]);
    }
    if (n.length === 6) {                       // sexagesimal: h m s  g m s
      var ra = (Math.abs(n[0]) + n[1] / 60 + n[2] / 3600) * 15;
      var signo = (texto.trim().split(/\s+/)[3] || '').indexOf('-') === 0 ? -1 : 1;
      var dec = signo * (Math.abs(n[3]) + n[4] / 60 + n[5] / 3600);
      return dentro(ra, dec);
    }
    return null;
  }

  function dentro(ra, dec) {
    if (!isFinite(ra) || !isFinite(dec)) { return null; }
    if (dec < -90 || dec > 90) { return null; }
    return { ra: ((ra % 360) + 360) % 360, dec: dec };
  }

  /* Un objeto que el motor no ha puntuado: se le calcula DÓNDE está, que es
     geometría del mismo tiempo sidéreo que ya viaja en el JSON, y nada más. No
     hay horas de SNR ni veredicto, y la ficha lo dice: inventarlos aquí sería
     exactamente lo que esta página no hace. */
  function objetoExterno(nombre, ra, dec, cupula) {
    var alt = [], az = [];
    (cupula.lst || []).forEach(function (lst) {
      var h = window.AWDome.aHorizonte(ra, dec, lst, cupula.site.lat);
      alt.push(Math.round(h[0] * 10) / 10);
      az.push(Math.round(h[1] * 10) / 10);
    });
    var iMax = 0, iMin = null;
    alt.forEach(function (a, i) {
      if (a > alt[iMax]) { iMax = i; }
      // El minimo util es el mas BAJO estando arriba: marcar -4 grados no
      // ayuda a planificar nada, solo dice que el objeto se ha puesto.
      if (a > 0 && (iMin === null || a < alt[iMin])) { iMin = i; }
    });
    var iMer = iMax;
    for (var j = 1; j < az.length; j++) {
      var antes = (az[j - 1] - 180 + 180) % 360 - 180;
      var ahora = (az[j] - 180 + 180) % 360 - 180;
      if (((antes <= 0 && ahora > 0) || (ahora <= 0 && antes > 0))
          && Math.abs(antes) < 90 && Math.abs(ahora) < 90) {
        iMer = Math.abs(ahora) < Math.abs(antes) ? j : j - 1;
        break;
      }
    }
    // Y su separación a la Luna, que es geometría igual que la altura.
    var sep = [];
    (cupula.frames || []).forEach(function (f, i) {
      sep.push(f.moon_alt !== undefined && window.AWDome.separacion
        ? Math.round(window.AWDome.separacion(alt[i], az[i], f.moon_alt, f.moon_az) * 10) / 10
        : null);
    });
    return { nombre: nombre, ra: ra, dec: dec, externo: true, sep_luna: sep,
             tipo: 'externo', clase: 'sin puntuar', alias: [], nota: '',
             alt: alt, az: az, rend: alt.map(function () { return 0; }),
             limita: alt.map(function () { return 'x'; }).join(''),
             horas_si_despeja: null, horas_esperadas: null,
             altura_maxima: alt[iMax], separacion_luna: null,
             mejor_hora: null, veredicto: null, porque: '',
             i_max: iMax, i_min: iMin, i_meridiano: iMer };
  }

  /* Un objeto que el motor SI ha puntuado pero que no viaja con su traza hora
     a hora: los ~940 que quedan por debajo de los 40 mejores. La geometria se
     calcula aqui igual que la de un objeto de fuera -- mismo tiempo sidereo,
     misma cupula -- y encima se le pegan los numeros del motor, que existen.

     La diferencia con `objetoExterno` no es cosmetica: aquel dice "no hay
     veredicto" y este lo tiene. Meterlos a todos por el mismo sitio era
     publicar como desconocido algo que el motor habia calculado y que estaba
     en el mismo fichero. */
  function objetoPuntuado(ficha, cupula) {
    var o = objetoExterno(ficha.nombre, ficha.ra, ficha.dec, cupula);
    o.externo = false;
    o.sinTraza = true;
    o.tipo = ficha.tipo || o.tipo;
    o.clase = ficha.clase || o.clase;
    o.alias = ficha.alias || [];
    o.horas_si_despeja = ficha.horas_si_despeja;
    o.horas_esperadas = ficha.horas_esperadas;
    o.veredicto = ficha.veredicto || null;
    o.porque = ficha.porque || '';
    return o;
  }

  // ------------------------------------------------------------ MONTAJE ---
  function montarBuscador(caja, datos, t, lang) {
    var noche = datos.noches[0];
    var catalogo = noche.objetos || [];
    /* EL UNIVERSO QUE SE PUEDE BUSCAR, y hasta hoy no era el catálogo: era la
       lista de recomendaciones. El motor puntúa ~1.000 objetos cada noche y
       publicaba solo los que sacaban horas, así que un objeto se caía del
       buscador EXACTAMENTE cuando la respuesta era interesante — M31 con Luna
       llena no aparecía, se iba a SIMBAD, y volvía pintado como «el motor NO lo
       ha puntuado». Lo había puntuado: cero, y con el motivo escrito.
       Ahora el JSON trae los ~1.000 con su veredicto y su porqué. */
    var universo = noche.catalogo || noche.ranking || [];
    var marcos = (datos.cupula && datos.cupula.frames) || [];
    var entrada = caja.querySelector('#aw-q');
    var lista = caja.querySelector('#aw-res');
    var destino = caja.querySelector('#aw-chosen');
    if (!entrada) { return; }

    var elegidos = [];          // los objetos en pantalla, en orden de llegada
    var indice = 0;             // el instante que mira la cúpula
    var reproduciendo = null;

    function color(i) { return COLORES[i % COLORES.length]; }

    function pintarResultados() {
      var q = entrada.value.trim().toLowerCase();
      if (!q) { lista.hidden = true; return; }
      var qs = normaliza(q);
      var puestos = elegidos.map(function (o) { return o.nombre; });
      function nombresDe(o) { return [o.nombre].concat(o.alias || []); }
      function coincide(o) {
        if (puestos.indexOf(o.nombre) !== -1) { return false; }
        return nombresDe(o).some(function (a) {
          return String(a).toLowerCase().indexOf(q) !== -1 ||
                 normaliza(a).indexOf(qs) !== -1;
        });
      }
      // Primero los que llevan traza; detras, el resto de lo evaluado.
      var hits = catalogo.filter(coincide);
      var vistos = hits.map(function (o) { return o.nombre; });
      universo.forEach(function (r) {
        if (vistos.indexOf(r.nombre) === -1 && coincide(r)) { hits.push(r); }
      });
      // Con mil objetos detras, quien teclea el nombre EXACTO tiene que verlo
      // el primero: si no, «M31» sale por debajo de cualquier cosa mejor
      // puntuada que lleve «m31» dentro. Empate resuelto por el orden de
      // llegada, que ya viene ordenado por lo que rinde esta noche.
      function precision(o) {
        var nombres = nombresDe(o).map(normaliza);
        if (nombres.indexOf(qs) !== -1) { return 0; }
        if (nombres.some(function (x) { return x.indexOf(qs) === 0; })) { return 1; }
        return 2;
      }
      hits = hits.map(function (o, i) { return [precision(o), i, o]; })
        .sort(function (a, b) { return (a[0] - b[0]) || (a[1] - b[1]); })
        .map(function (par) { return par[2]; })
        .slice(0, 12);
      var html = hits.map(function (o) {
        // Las horas y el veredicto juntos: «0,0 h» a secas se lee como un fallo
        // del buscador, y es una respuesta.
        return '<button type="button" data-n="' + esc(o.nombre) + '">' +
          '<span class="n">' + esc(o.nombre) + '</span>' +
          '<span class="h">' + num(o.horas_si_despeja) + ' ' + t.horas +
          (o.veredicto ? ' <i class="' + clase(o.veredicto) + '">' +
            esc(t.veredicto[o.veredicto] || o.veredicto) + '</i>' : '') +
          '</span></button>';
      }).join('');
      if (!hits.length) { html += '<div class="none">' + esc(t.sinResultados) + '</div>'; }
      // Siempre, no solo cuando no hay resultados: el catálogo son 44 objetos
      // curados y quien busca «Barnard 33» o una supernova de ayer tiene que
      // poder salir fuera sin adivinar que existe la opción.
      html += '<button type="button" class="fuera" data-fuera="1">' +
        esc(t.buscarFuera.replace('%s', entrada.value.trim())) + '</button>' +
        '<div class="pista">' + esc(t.porCoordenadas) + '</div>';
      lista.innerHTML = html;
      lista.hidden = false;
    }

    // La separación a la Luna EN ESE INSTANTE, que es la que cambia: la Luna
    // se mueve y el objeto también. Y con la Luna bajo el horizonte se dice,
    // porque entonces el número es geometría sin consecuencias.
    function sepTexto(objeto, m, i, t) {
      var s2 = (objeto.sep_luna || [])[i];
      if (typeof s2 !== 'number') { return ''; }
      if (!(m.moon_alt > 0)) {
        return ' · ' + esc(t.lunaAbajo);
      }
      return ' · ☾ ' + num(s2, 0) + '°' +
        (s2 < 40 ? ' (' + esc(t.lunaCerca) + ')' : '');
    }

    function detalleDe(objeto, i) {
      var m = marcos[i];
      if (!m) { return ''; }
      var a = (objeto.alt || [])[i], codigo = (objeto.limita || '').charAt(i) || '-';
      if (a === undefined) { return ''; }
      if (a < 0) {
        return '<b>' + esc(m.label) + '</b> ' + esc(t.bajoHorizonte) +
          ' (' + num(a, 0) + '°).';
      }
      if (codigo === '-') {
        // Dos causas distintas que decian lo mismo. A las 21:09 el objeto
        // estaba a 12 grados Y todavia no era de noche, y el mensaje solo
        // hablaba de la altura: quien lo leia no podia saber si esperando
        // mejoraba o no.
        var deDia = m.sky_mag_trustworthy === false;
        var claro = !m.dark;
        if (deDia) {
          return '<b>' + esc(m.label) + '</b> ' + esc(t.esDeDia) +
            ' (' + esc(t.solA) + ' ' + num(m.sun_alt, 0) + '°), ' +
            esc(t.yAdemas) + ' ' + num(a, 0) + '°.';
        }
        if (claro) {
          return '<b>' + esc(m.label) + '</b> ' + num(a, 0) + '°: ' +
            esc(t.bajoMinimo) + ', ' + esc(t.yTampocoNoche) +
            ' (' + esc(t.solA) + ' ' + num(m.sun_alt, 0) + '°).';
        }
        return '<b>' + esc(m.label) + '</b> ' + num(a, 0) + '°: ' +
          esc(t.bajoMinimo) + '.';
      }
      var cielo = (m.sky_mag !== undefined && m.sky_mag !== null)
        ? ' · ' + esc(t.cieloAhora) + ' ' + num(m.sky_mag, 1) : '';
      // Sin traza no hay rendimiento por instante NI que lo limita, y decir
      // "rinde 0 %, limita sin puntuar" era rellenar el hueco con un cero
      // inventado: el motor no ha calculado ese numero para este objeto.
      if (codigo === 'x') {
        return '<b>' + esc(m.label) + '</b> ' + esc(t.altura) + ' ' + num(a, 0) + '°' +
          cielo + sepTexto(objeto, m, i, t) + '.';
      }
      return '<b>' + esc(m.label) + '</b> ' + esc(t.altura) + ' ' + num(a, 0) + '°, ' +
        esc(t.rinde) + ' ' + num(((objeto.rend || [])[i] || 0) * 100, 0) + ' %, ' +
        esc(t.limitaPor) + ' ' + esc((t.limita && t.limita[codigo]) || codigo) +
        cielo + sepTexto(objeto, m, i, t) + '.';
    }

    var ventana = ventanaNoche(marcos);
    var fraccion = escalaTiempo(marcos, ventana);
    indice = Math.max(ventana.desde, Math.min(ventana.hasta, indice));

    // Solo mueve el cursor y repinta: no reconstruye el HTML, que es lo que
    // haría perder el foco y el scroll cada vez que corre la animación.
    function irA(i) {
      // Se clava a la ventana pintada. Fuera de ella el cursor se salia del
      // dibujo y seguia moviendose sin que se viera, que es peor que no
      // moverse.
      indice = Math.max(ventana.desde, Math.min(ventana.hasta, i));
      var etiqueta = destino.querySelector('#aw-t-lab');
      var cursor = destino.querySelector('#aw-cur');
      var pista = destino.querySelector('#aw-track');
      if (etiqueta && marcos[indice]) { etiqueta.textContent = marcos[indice].label; }
      var pct = fraccion(indice) * 100;
      if (cursor) { cursor.style.left = pct + '%'; }
      if (pista) { pista.setAttribute('aria-valuenow', indice); }
      destino.querySelectorAll('.aw-profile .cursor').forEach(function (linea) {
        // La MISMA fraccion que el cursor de arriba. Antes llevaba un margen de
        // 4 unidades que el SVG habia dejado de tener, asi que el cursor del
        // perfil no caia sobre su propia curva: se iba un 4 % a la derecha al
        // principio de la noche y convergia hacia el final.
        var xx = pct;
        linea.setAttribute('x1', xx); linea.setAttribute('x2', xx);
      });
      elegidos.forEach(function (o) {
        var caja2 = destino.querySelector('[data-detalle="' + o.nombre.replace(/"/g, '') + '"]');
        if (caja2) { caja2.innerHTML = detalleDe(o, indice); }
      });
      pintarCupula(destino, datos, elegidos, indice, t);
    }

    function repintarTodo() {
      var vacio = !elegidos.length;
      /* LA BOVEDA SE PINTA AUNQUE NO HAYA NINGUN OBJETO ELEGIDO. Antes, sin
         elegir nada, aqui solo quedaba una linea de texto gris y lo mas
         llamativo de la pagina no existia hasta que alguien adivinaba que
         habia que escribir un nombre. Ahora la boveda esta desde el principio,
         con su linea de tiempo viva: se puede recorrer la noche y ver girar el
         cielo sin escribir nada, y la pista se lee al lado explicando que se
         le puede pedir.

         Y NO es pintar la ausencia de dato como si fuera dato -- que es la
         trampa que ya nos mordio el 29-08 -- porque lo que se dibuja es cielo
         medido y no un relleno: si el motor no ha publicado cupula, `marcos`
         viene vacio y se cae a la pista de siempre. Lo unico que falta aqui es
         la eleccion del visitante, y eso lo dice la pista. */
      if (vacio && !marcos.length) {
        destino.innerHTML = '<div class="aw-hint">' + esc(t.pista) + '</div>';
        return;
      }
      destino.innerHTML =
        (vacio ? '<div class="aw-hint">' + esc(t.pista) + '</div>' : '') +
        // Y si la rejilla de nubes no llego, DECIRLO. Un cielo limpio dibujado
        // por falta de dato se lee igual que uno limpio de verdad, y esa
        // confusion vale una noche de trabajo perdida.
        (datos.cupula && datos.cupula.clouds_available === false
          ? '<div class="aw-stale">' + esc(t.sinNubes) + '</div>' : '') +
        '<div class="aw-chosen">' +
          '<div class="aw-dome-wrap">' +
            '<div class="aw-vista" role="group">' +
              '<button type="button" data-vista="boveda"' +
                (VISTA === 'boveda' ? ' class="on"' : '') + '>' + esc(t.vistaBoveda) + '</button>' +
              '<button type="button" data-vista="cupula"' +
                (VISTA === 'cupula' ? ' class="on"' : '') + '>' + esc(t.vistaCupula) + '</button>' +
              '<span class="aw-info abajo" tabindex="0">?<span class="aw-pop"><b>' +
                esc(t.vistaCupula) + '</b>' + esc(t.vistaNota) + '</span></span>' +
            '</div>' +
            '<div class="aw-dome-stack' + (VISTA === 'cupula' ? ' gira' : '') + '">' +
              '<canvas class="aw-dome" id="aw-sky"></canvas>' +
              '<canvas class="aw-dome" id="aw-over"></canvas>' +
            '</div>' +
          '</div>' +
          '<div class="aw-side">' + bloqueClave(datos.cupula, t) + '</div>' +
        '</div>' +
        bloqueTiempo(marcos, indice, t, ventana) +
        (vacio ? '' :
          '<div class="aw-lanes">' +
            elegidos.map(function (o, i) {
              return carril(o, color(i), t, marcos, ventana,
                            datos.cupula && datos.cupula.min_altitude);
            }).join('') +
          '</div>');

      var pila = destino.querySelector('.aw-dome-stack');
      if (window.ResizeObserver && pila) {
        new ResizeObserver(function () {
          if (pila.clientWidth > 0) {
            irA(indice);
            aclararEtiquetas(destino.querySelector('#aw-track'));
          }
        }).observe(pila);
      }
      setTimeout(function () {
        irA(indice);
        aclararEtiquetas(destino.querySelector('#aw-track'));
      }, 60);
      if (window.AWDome && !window.AWDome.listaViaLactea()) {
        window.AWDome.pendiente.push(function () { irA(indice); });
      }
    }

    // Un nombre puede venir de tres sitios: de los 40 con traza, del catálogo de
    // la noche (que lleva coordenadas y veredicto, pero no traza) o de fuera.
    // Se resuelve aqui una vez en vez de en cada sitio que anade.
    function anadirPorNombre(nombre) {
      var conTraza = catalogo.filter(function (o) { return o.nombre === nombre; })[0];
      if (conTraza) { return anadir(conTraza); }
      var puntuado = universo.filter(function (r) { return r.nombre === nombre; })[0];
      if (puntuado) { return anadir(objetoPuntuado(puntuado, datos.cupula)); }
    }

    function anadir(objeto) {
      if (elegidos.length >= MAX_OBJETOS) { elegidos.shift(); }
      elegidos.push(objeto);
      // Se abre en el mejor momento del PRIMER objeto que entra; después no se
      // mueve solo, que sería quitarle el sitio a quien estaba mirando algo.
      if (elegidos.length === 1 && objeto.mejor_hora && marcos.length) {
        var objetivo = new Date(objeto.mejor_hora).getTime(), dist = Infinity;
        marcos.forEach(function (m, i) {
          var d = Math.abs(new Date(m.t).getTime() - objetivo);
          if (d < dist) { dist = d; indice = i; }
        });
      }
      entrada.value = '';
      lista.hidden = true;
      repintarTodo();
    }

    function quitar(nombre) {
      elegidos = elegidos.filter(function (o) { return o.nombre !== nombre; });
      repintarTodo();
    }

    // El desplegable: lo que el motor ha puntuado como mejor ESTA NOCHE sobre el
    // catalogo entero, no una lista de favoritos. Agrupado por clase, que es lo
    // que decide con que se saca.
    // El desplegable sigue siendo de RECOMENDADOS: el catálogo entero incluye
    // ahora lo que puntúa cero, y una lista de mil con ochocientos ceros no
    // recomienda nada. Lo que puntúa cero se encuentra buscándolo, que es
    // cuando alguien pregunta por él.
    var ranking = universo.filter(function (r) {
      return r.horas_si_despeja > 0;
    }).slice(0, 150);
    var reco = caja.querySelector('#aw-reco');
    if (reco) {
      var grupos = {};
      ranking.forEach(function (r) { (grupos[r.clase] = grupos[r.clase] || []).push(r); });
      var html = '<option value="">' + esc(t.recoTitulo) +
        (noche.catalogo_evaluado
          ? ' (' + noche.catalogo_evaluado + ' ' + esc(t.evaluados) + ')' : '') +
        '</option>';
      Object.keys(grupos).forEach(function (clase) {
        html += '<optgroup label="' + esc(t.clases[clase] || clase) + '">';
        grupos[clase].forEach(function (r) {
          html += '<option value="' + esc(r.nombre) + '">' + esc(r.nombre) +
            ' \u2014 ' + num(r.horas_si_despeja) + ' ' + t.horas + ' \u00b7 ' +
            esc(t.alt) + ' ' + num(r.altura_maxima, 0) + '\u00b0 \u00b7 \u263e ' +
            num(r.separacion_luna, 0) + '\u00b0</option>';
        });
        html += '</optgroup>';
      });
      reco.innerHTML = html;
      reco.addEventListener('change', function () {
        var elegido = ranking.filter(function (r) { return r.nombre === reco.value; })[0];
        reco.value = '';
        if (elegido) { anadirPorNombre(elegido.nombre); }
      });
    }

    entrada.addEventListener('input', pintarResultados);
    entrada.addEventListener('focus', pintarResultados);
    function avisoEnLista(texto) {
      lista.innerHTML = '<div class="none">' + esc(texto) + '</div>';
      lista.hidden = false;
    }

    function buscarFuera() {
      var texto = entrada.value.trim();
      if (!texto) { return; }
      // Primero coordenadas: si lo que hay escrito ya ES una posición, no hace
      // falta molestar a SIMBAD ni depender de que responda.
      var coords = leerCoordenadas(texto);
      if (coords) {
        return anadir(objetoExterno(texto, coords.ra, coords.dec, datos.cupula));
      }
      avisoEnLista(t.resolviendo);
      resolverNombre(texto).then(function (r) {
        if (!r) { return avisoEnLista(t.noResuelto); }
        anadir(objetoExterno(r.nombre, r.ra, r.dec, datos.cupula));
      }).catch(function () { avisoEnLista(t.noResuelto); });
    }

    lista.addEventListener('click', function (e) {
      var boton = e.target.closest('button[data-n]');
      if (boton) { return anadirPorNombre(boton.getAttribute('data-n')); }
      if (e.target.closest('button[data-fuera]')) { buscarFuera(); }
    });
    entrada.addEventListener('keydown', function (e) {
      if (e.key !== 'Enter') { return; }
      e.preventDefault();
      var primero = lista.querySelector('button[data-n]');
      if (primero) { anadirPorNombre(primero.getAttribute('data-n')); }
      else { buscarFuera(); }
    });
    document.addEventListener('click', function (e) {
      if (!caja.querySelector('.aw-search').contains(e.target)) { lista.hidden = true; }
    });

    destino.addEventListener('click', function (e) {
      var cambio = e.target.closest('button[data-vista]');
      if (cambio) {
        guardarVista(cambio.getAttribute('data-vista'));
        return repintarTodo();
      }
      var fuera = e.target.closest('button[data-quitar]');
      if (fuera) { return quitar(fuera.getAttribute('data-quitar')); }
      var celda = e.target.closest('rect.hit');
      if (celda) { return irA(parseInt(celda.getAttribute('data-i'), 10)); }
      var boton = e.target.closest('#aw-play');
      if (boton) {
        if (reproduciendo) {
          clearInterval(reproduciendo); reproduciendo = null;
          boton.textContent = '▶'; boton.title = t.reproducir;
        } else {
          boton.textContent = '❚❚'; boton.title = t.pausar;
          reproduciendo = setInterval(function () {
            irA(indice >= ventana.hasta ? ventana.desde : indice + 1);
          }, 550);
        }
        return;
      }
      var pista = e.target.closest('#aw-track');
      if (pista) {
        // De donde se ha pinchado al marco MAS CERCANO en la misma escala en
        // que esta pintado. Con la regla vieja -- repartir por indice -- un
        // clic en mitad de la noche caia en otra hora distinta de la que
        // marcaba el dedo, y cuanto mas adaptativa la rejilla, mas lejos.
        var caja2 = pista.getBoundingClientRect();
        var objetivo = (e.clientX - caja2.left) / caja2.width;
        var cerca = ventana.desde, dist = Infinity;
        for (var q2 = ventana.desde; q2 <= ventana.hasta; q2++) {
          var d2 = Math.abs(fraccion(q2) - objetivo);
          if (d2 < dist) { dist = d2; cerca = q2; }
        }
        irA(cerca);
      }
    });
    destino.addEventListener('keydown', function (e) {
      if (!e.target.closest('#aw-track')) { return; }
      if (e.key === 'ArrowRight') { irA(indice + 1); e.preventDefault(); }
      if (e.key === 'ArrowLeft') { irA(indice - 1); e.preventDefault(); }
    });

    /* ARRASTRAR PARA GIRAR, y solo en la cupula. En la boveda se ve el cielo
       ENTERO de una vez, asi que no hay hacia donde mirar y el gesto no
       significaria nada. Un ancho de pantalla equivale al campo de vision, que
       es lo que hace que el cielo siga al dedo en vez de deslizarse. */
    var arrastre = null, dedos = {}, pellizco = null;

    function separacionDedos() {
      var ids = Object.keys(dedos);
      if (ids.length < 2) { return 0; }
      var a = dedos[ids[0]], b = dedos[ids[1]];
      return Math.sqrt(Math.pow(a.x - b.x, 2) + Math.pow(a.y - b.y, 2));
    }

    destino.addEventListener('pointerdown', function (e) {
      if (VISTA !== 'cupula' || !window.AWDome || !window.AWDome.vista) { return; }
      var pila = e.target.closest('.aw-dome-stack');
      if (!pila) { return; }
      dedos[e.pointerId] = { x: e.clientX, y: e.clientY };
      // DOS DEDOS SON UN PELLIZCO, no dos arrastres. Se cancela el arrastre en
      // curso: si no, el primer dedo seguiria girando el cielo mientras el
      // segundo hace zoom y el gesto haria dos cosas a la vez.
      if (Object.keys(dedos).length === 2) {
        arrastre = null;
        pellizco = { d: separacionDedos(), fov: window.AWDome.vista.fov };
        return;
      }
      arrastre = { x: e.clientX, y: e.clientY,
                   az: window.AWDome.vista.az, alt: window.AWDome.vista.alt,
                   w: pila.clientWidth || 320, h: pila.clientHeight || 320 };
      try { pila.setPointerCapture(e.pointerId); } catch (err) { /* da igual */ }
    });
    destino.addEventListener('pointermove', function (e) {
      if (dedos[e.pointerId]) { dedos[e.pointerId] = { x: e.clientX, y: e.clientY }; }
      if (pellizco) {
        var d = separacionDedos();
        // Dedos que se separan = campo mas estrecho = acercarse.
        if (d > 4 && pellizco.d > 4) {
          window.AWDome.fijarVista('cupula', undefined, undefined,
                                   pellizco.fov * pellizco.d / d);
          irA(indice);
        }
        return;
      }
      if (!arrastre) { return; }
      // LOS DOS EJES, que es lo que hace que esto sea orientar y no solo girar:
      // horizontal cambia el rumbo, vertical la elevacion. El lienzo es
      // cuadrado, asi que el mismo campo de vision sirve de escala para los
      // dos y el cielo se mueve lo mismo en las dos direcciones.
      var fov = window.AWDome.vista.fov;
      var giro = (e.clientX - arrastre.x) / arrastre.w * fov;
      var sube = (e.clientY - arrastre.y) / arrastre.h * fov;
      window.AWDome.fijarVista('cupula', arrastre.az - giro, arrastre.alt + sube);
      irA(indice);
    });
    function soltar(e) {
      delete dedos[e.pointerId];
      if (Object.keys(dedos).length < 2) { pellizco = null; }
      arrastre = null;
    }
    destino.addEventListener('pointerup', soltar);
    destino.addEventListener('pointercancel', soltar);

    /* LA RUEDA, para el escritorio. `passive: false` es obligatorio: sin el, el
       navegador ignora el `preventDefault` y la pagina se desplaza a la vez que
       el cielo se acerca, que es la peor de las dos cosas. Se multiplica y no se
       suma porque el zoom se percibe en proporcion: un paso del 12 % se siente
       igual de grande con campo ancho que estrecho. */
    destino.addEventListener('wheel', function (e) {
      if (VISTA !== 'cupula' || !window.AWDome || !window.AWDome.vista) { return; }
      if (!e.target.closest('.aw-dome-stack')) { return; }
      e.preventDefault();
      var f = window.AWDome.vista.fov * (e.deltaY > 0 ? 1.12 : 1 / 1.12);
      window.AWDome.fijarVista('cupula', undefined, undefined, f);
      irA(indice);
    }, { passive: false });

    /* EL CURSOR ARRANCA EN LA PRIMERA HORA QUE EL MODELO SABE PINTAR, y no en
       el primer marco. La ventana empieza una hora ANTES de la oscuridad
       astronomica, y ahi `sky_mag_trustworthy` es falso: la cupula abria con
       el circulo gris de "fuera del modelo", que es honesto pero es justo lo
       contrario de llamar la atencion. Medido sobre la noche del 31-08: 51 de
       59 marcos son fiables y el primero es el indice 4, o sea abre en 21:36
       en vez de en 19:36. El crepusculo sigue ahi, a un paso del cursor. */
    for (var p0 = ventana.desde; p0 <= ventana.hasta; p0++) {
      if (marcos[p0] && marcos[p0].sky_mag_trustworthy) { indice = p0; break; }
    }

    // Y UNA PRIMERA PINTADA, que antes no existia. `repintarTodo` solo corria
    // al anadir o quitar un objeto, asi que al cargar la pagina lo unico que
    // habia en `#aw-chosen` era la pista que `bloqueElegir` deja escrita en el
    // HTML. Esa pista se queda como respaldo para el instante anterior a que
    // corra el JS; a partir de aqui manda esto.
    repintarTodo();
  }

  /* LA CAMARA Y EL SATELITE NO DEPENDEN DEL MOTOR, asi que tampoco se caen con
     el. Si `noche.json` no llega -- GitHub tosiendo, la red del visitante, una
     pasada a medio escribir -- lo que se pierde es la PREVISION; el cielo de
     ahora mismo se sigue pudiendo mirar, y es justo cuando mas falta hace no
     quedarse a ciegas. Visto en vivo el 21-09-2026: una descarga fallida
     dejaba la pagina con una linea de disculpa y nada mas, teniendo las dos
     imagenes a un fetch de distancia y perfectamente sanas. */
  function soloAfuera(t) {
    return '<div class="aw-body"><div class="aw-state">' + esc(t.error) +
      '</div>' + bloqueAfuera(t) + '</div>';
  }

  function render(datos, t, lang) {
    var noche = datos.noches && datos.noches[0];
    if (!noche) { return soloAfuera(t); }

    // Mañana va en la cabecera, pequeño y a la derecha: es contexto de la
    // decisión de hoy -- si hoy no sale, ¿espero a mañana? -- y al final de la
    // página llegaba cuando ya la habías tomado.
    var html = '<div class="aw-head"><h2>' + t.titulo + '</h2>' +
      '<span class="aw-site">' + esc(t.sitio) + '</span></div>' +
      '<div class="aw-body">';
    // El orden importa: primero como esta la noche, luego lo que dicen los
    // sensores AHORA -- que es lo que confirma o desmiente la prevision -- y
    // solo despues el plan, que se decide con las dos cosas delante.
    html += bloqueResumen(datos, noche, t, lang);
    html += bloqueSensores(datos, t);
    html += bloqueAfuera(t);
    html += bloqueConsejos(noche, t);
    html += bloqueElegir(t);

    html += '<div class="aw-foot">' + t.pie;
    (datos.atribucion || []).forEach(function (a) {
      if (a && a.cita) {
        html += '<br><span class="aw-cita">' + esc(a.cita) + '</span>';
      }
    });
    if (datos.generado_utc) {
      html += '<br>' + esc(t.generado) + ': ' +
        esc(String(datos.generado_utc).replace('T', ' ').slice(0, 16)) + ' UTC.';
    }
    return html + '</div></div>';
  }

  /* LO MEDIDO SE REFRESCA SOLO; LA PREVISION NO. Una pestania abierta a las
     21:00 seguia diciendo "Abierto, 21:00 UTC" a las 03:00, que es el mismo
     error que `lecturaCaducada` acaba de quitar, solo que esta vez lo ponia
     el navegador y no el colector. Cada AHORA_MS se vuelve a pedir
     `ahora.json` y se repintan SOLO los techos y los sensores: la prevision,
     la cupula y el buscador tienen estado (vista, objeto elegido, zoom) y
     cambian dos veces al dia, no merecen perderlo.
     Se repinta aunque la descarga falle: con el mismo dato, el reloj sigue
     corriendo y pasado el umbral la marca de "retrasada" tiene que salir. Y
     solo se toca el DOM si el HTML cambia, para no cerrar un "?" abierto. */
  var AHORA_MS = 120000;

  function vigilarAhora(caja, datos, t) {
    // Se compara con lo ultimo que se GENERO, no con `outerHTML`: el navegador
    // normaliza el marcado (entidades, SVG) y nunca coincidiria.
    var TECHOS = '.aw-semaforo > .aw-sem-col', SENSORES = '.aw-sensors';
    var ultimo = {};
    ultimo[TECHOS] = columnaTechos(datos, t);
    ultimo[SENSORES] = bloqueSensores(datos, t);
    function cambiar(sel, html) {
      var el = caja.querySelector(sel);
      if (!el || ultimo[sel] === html) { return; }
      ultimo[sel] = html;
      el.outerHTML = html;
    }
    function repintar() {
      cambiar(TECHOS, columnaTechos(datos, t));
      cambiar(SENSORES, bloqueSensores(datos, t));
    }
    function refrescar() {
      // Sello de minuto: GitHub raw ya cachea 5 min por su lado, y un sello
      // mas largo que el periodo haria que dos vueltas pidieran lo mismo.
      fetch(URL_AHORA + '?t=' + Math.floor(Date.now() / 60000), { cache: 'no-cache' })
        .then(function (r) { return r.ok ? r.json() : null; })
        .catch(function () { return null; })
        .then(function (ahora) {
          // `datos` es el mismo objeto que lee el rotulo de la camara, asi
          // que su "leido hace" se actualiza en su proxima vuelta sin mas.
          if (ahora && ahora.sensores) { datos.sensores = ahora.sensores; }
          repintar();
        });
    }
    setInterval(refrescar, AHORA_MS);
    document.addEventListener('visibilitychange', function () {
      if (!document.hidden) { refrescar(); }
    });
  }

  function arrancar() {
    var caja = document.getElementById('astroweather');
    if (!caja) { return; }
    // La panorámica de la Vía Láctea (ESO / Serge Brunier, CC BY 4.0) tarda en
    // decodificarse. Hasta que llega, la cúpula dibuja el perfil medido liso,
    // que es exactamente lo que dibujaba antes de tenerla.
    if (window.AWDome && !window.AWDome.listaViaLactea()) {
      window.AWDome.cargarViaLactea('img/astroweather-milkyway.png');
    }
    var lang = caja.getAttribute('data-lang') === 'en' ? 'en' : 'es';
    LANG = lang;
    var t = T[lang];
    caja.innerHTML = '<div class="aw-state">' + esc(t.cargando) + '</div>';

    // Marca de tiempo redondeada a cinco minutos: la URL se mantiene estable
    // dentro de esa ventana -- así sigue siendo cacheable y no se castiga al
    // CDN -- y pasada la ventana el visitante no puede quedarse con una
    // previsión vieja pegada en su navegador. `cache: 'no-cache'` solo no
    // bastaba: revalida contra un borde que a su vez tiene su propia copia.
    var sello = '?t=' + Math.floor(Date.now() / 300000);
    Promise.all([
      fetch(URL_NOCHE + sello, { cache: 'no-cache' }).then(function (r) {
        if (!r.ok) { throw new Error('HTTP ' + r.status); }
        return r.json();
      }),
      // Este NO puede tumbar la pagina: sin sensores frescos se ensena la
      // prevision con los que traiga dentro, que es peor pero no es nada.
      fetch(URL_AHORA + sello, { cache: 'no-cache' })
        .then(function (r) { return r.ok ? r.json() : null; })
        .catch(function () { return null; })
    ])
      .then(function (respuestas) {
        var datos = respuestas[0], ahora = respuestas[1];
        if (ahora && ahora.sensores) { datos.sensores = ahora.sensores; }
        caja.innerHTML = render(datos, t, lang);
        montarAfuera(caja, t, datos);
        if (datos.noches && datos.noches[0]) {
          montarBuscador(caja, datos, t, lang);
          vigilarAhora(caja, datos, t);
        }
      })
      .catch(function (e) {
        caja.innerHTML = soloAfuera(t);
        montarAfuera(caja, t, null);
        if (window.console) { console.warn('[astroweather]', e); }
      });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', arrancar);
  } else {
    arrancar();
  }
})();
