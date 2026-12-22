/* CabraSpace · Atlas III — paper, carbon and night. Small and BLOCKING: tools/sync_nav.py links it in the <head> of every page: the class
   is on <body> before the first paint (set in the microtask that follows its creation).
   Modes:   body.papel · (no class) carbon · body.night-vision.   <html data-tema> = the choice, <html data-modo> = what is seen.
   Choice:  auto (default) · papel · carbon · noche. Auto: Sun above the visitor's horizon -> paper; Sun down -> carbon. Never night.
   Storage: 'night-vision' = 'enabled' | 'disabled' (the old key, shared with cabraplanes/: night is that key and nothing else) and
            'cabra-tema' = 'auto' | 'papel' | 'carbon' (what to return to when night is switched off, here or there).
   Place:   the time zone of the browser -> its reference city (ZONAS). No location permission, nothing leaves the browser.
   Event:   document 'cabra:tema', detail {modo, eleccion}, inside the change (repaint canvases there). The menu lives in atlas2.js §3.
   Maintained in atlas/leeme-tema.md. Tests: tools/atlas3/test_tema.mjs, test_sol.py. */
(function () {
  'use strict';
  // ZONAS: tools/atlas3/zonas.py (tzdata 2026c, 542 names). Generated: do not edit.
  var ZONAS = [
    ' CubaHhFG EgyptImX0 EireMPRA GBM7S7 GB-EireM7S7 HongkongHZj- IcelandO6Ok IranJfaA IsraelJ2Xe JamaicaGuG8 JapanJfnz KwajaleinFVsH LibyaJDUC NZ8JtS NZ-CHAT7C0Y NavajoKHBk PRCIyl7 PolandMEVQ PortugalK7Qj ROCH-l7 ROKJyl- SingaporeEHiM TurkeyKUWg W-SUMoY0',
    'Africa/ AbidjanEvRW AccraEyS6 Addis_AbabaFUYB AlgiersJqSc AsmaraGTYD AsmeraGTYD BamakoG2Qu BanguiEmV2 BanjulGBPY BissauFwPi BlantyreBcXc BrazzavilleDPUX BujumburaDYWk CairoImX0 CasablancaJKQy CeutaJhRJ ConakryFZP_ DakarGNPQ Dar_es_SalaamD0YH DjiboutiFuYu DoualaEiTf El_AaiunIKQ4 FreetownFPQ4 GaboroneAEWB HarareBIW- Johannesburg9-WW JubaEqX4 KampalaE7XC KhartoumGWXD KigaliDmWr KinshasaDPUX LagosF4Sg LibrevilleE8Tc LomeF1SK LuandaCiUC LubumbashiCFWR LusakaBgWZ MalaboEgTW MaputoA0XE Maseru9TWR Mbabane9zW_ MogadishuEPZE MonroviaF3QS NairobiDtXu NdjamenaFzUU NiameyGBST NouakchottGvPe OuagadougouG0Rv Porto-NovoF5SY Sao_TomeE7TB TimbuktuG2Qu TripoliJDUC TunisJqTk WindhoekAYUp',
    'America/ AdakMB0X AnchorageNe4j AnguillaGwIH AntiguaGkIU AraguainaCyKc Argentina/Buenos_Aires8gJ0 Argentina/Catamarca9dHs Argentina/ComodRivadavia9dHs Argentina/Cordoba9AI6 Argentina/JujuyAIHx Argentina/La_Rioja9UHi Argentina/Mendoza8xHO Argentina/Rio_Gallegos60HK Argentina/SaltaACHw Argentina/San_Juan99HR Argentina/San_Luis8tHm Argentina/Tucuman9uHy Argentina/Ushuaia5WHT ArubaG1HC AsuncionA7J7 AtikokanLiDq AtkaMB0X BahiaC2M7 Bahia_BanderasHKBi BarbadosG7Iq BelemDsKZ BelizeGpEM Blanc-SablonM6JD Boa_VistaEWIf BogotaEoGZ BoiseKu9- Buenos_Aires8gJ0 Cambridge_BayOtBj Campo_GrandeAuJc CancunHNEa CaracasFjHh Catamarca9dHs CayenneErJz CaymanH5FQ ChicagoKcES ChihuahuaIYBZ Ciudad_JuarezJ1BV Coral_HarbourLiDq Cordoba9AI6 Costa_RicaFdE_ Coyhaique6yGt CrestonLl9x CuiabaBeJN CuracaoF-HM DanmarkshavnQ4PD DawsonO56M Dawson_CreekMo9M DenverKHBk DetroitKhFA DominicaGTIY EdmontonMSAP EirunepeD1HD El_SalvadorGDEC EnsenadaJ99s Fort_NelsonNG8z Fort_WayneKIEg FortalezaDVM7 Glace_BayLIIm GodthabO6K3 Goose_BayMPIi Grand_TurkHRH1 GrenadaFyIU GuadeloupeGcIX GuatemalaGMD_ GuayaquilDkFg GuyanaF8J2 HalifaxL2IC HavanaHhFG HermosilloIdAo Indiana/IndianapolisKIEg Indiana/KnoxKXEc Indiana/MarengoK4Ef Indiana/PetersburgK5EV Indiana/Tell_CityK0Ea Indiana/VevayK7Er Indiana/VincennesK7ET Indiana/WinamacKVEc IndianapolisKIEg InuvikOl7F IqaluitO1HR JamaicaGuG8 JujuyAIHx JuneauNB78 Kentucky/LouisvilleK3Ek Kentucky/MonticelloJqEu Knox_INKXEc KralendijkF-HT La_PazBVHU LimaCCG6 Los_AngelesJP9g LouisvilleK3Ek Lower_PrincesGvII MaceioCZMZ ManaguaF-Ef ManausDbIm MarigotGvIH MartiniqueGMIb MatamorosI6Cv MazatlanHiBW Mendoza8xHO MenomineeL7ES MeridaHME8 MetlakatlaMh7a Mexico_CityH6Ce MiquelonLQJL MonctonLHI0 MonterreyI5CT Montevideo8dJM MontrealKuFk MontserratGhIQ NassauH_G2 New_YorkKRGa NipigonKuFk NomeO92I NoronhaDUN4 North_Dakota/BeulahLTCE North_Dakota/CenterLRCJ North_Dakota/New_SalemLOCI NuukO6K3 OjinagaIiBq PanamaFUFj PangnirtungO1HR ParamariboE-JW PhoenixJIAd Port-au-PrinceGzGr Port_of_SpainFkIX Porto_AcreCWHY Porto_VelhoCiI9 Puerto_RicoGzHp Punta_Arenas5mH3 Rainy_RiverLtCy Rankin_InletNuDl RecifeCqMh ReginaLyBo ResolutePlDK Rio_BrancoCWHY Rosario9AI6 Santa_IsabelJ99s SantaremDiJZ Santiago8sH5 Santo_DomingoGzHD Sao_PauloAPKs ScoresbysundP5Oi ShiprockKHBk SitkaN06_ St_BarthelemyGtIK St_JohnsLWJv St_KittsGnIL St_LuciaGGIc St_ThomasGyH_ St_VincentG8Ia Swift_CurrentLxBI TegucigalpaGHEW ThuleQ2HO Thunder_BayKuFk TijuanaJ99s TorontoKuFk TortolaGyI2 VancouverLn8v VirginGzHp WhitehorseNZ71 WinnipegLtCy YakutatNN6J YellowknifeMSAP',
    'Antarctica/ Casey3jjP Davis3MeK DumontDUrville3fo0 Macquarie5Zq- Mawson3Wbz McMurdo1wsA Palmer3yI7 Rothera3WHV South_Pole1wsA Syowa3IYK Troll2qSX Vostok1qir',
    'Arctic/ LongyearbyenQGUe',
    'Asia/ AdenG4ZC AlmatyKqeA AmmanJ4Xl AnadyrOCtt AqtauL1Z_ AqtobeLxb4 AshgabatK0bG AshkhabadK0bG AtyrauLRaF BaghdadJIZ4 BahrainICa2 BakuKOZw BangkokGEhr BarnaulMQfE BeirutJNXh BishkekKndo BruneiErk5 CalcuttaHbfy ChitaMCjt ChoibalsanLZir ChongqingIyl7 ChungkingIyl7 ColomboF9ec DaccaHngG DamascusJJXp DhakaHngG DiliCklm DubaiI1an DushanbeK6cu FamagustaJZXS GazaI_XX HarbinIyl7 HebronI_Xd Ho_Chi_MinhFmip Hong_KongHZj- HovdLagS IrkutskMFiR IstanbulKUWg JakartaD6iq JayapuraDho7 JerusalemJ2Xe KabulJTcy KamchatkaMMqw KarachiHzcc KashgarKwfq KathmanduIPfT KatmanduIPfT KhandygaNtnK KolkataHbfy KrasnoyarskMqge Kuala_LumpurEai1 KuchingEKjN KuwaitIfZe MacaoHYjt MacauHYjt MagadanNOpi MakassarDHko ManilaGMl2 MuscatHmbI NicosiaJaXM NovokuznetskMUfl NovosibirskMgf5 OmskMgdc OralM4aA Phnom_PenhFuiX PontianakE4jD PyongyangKAlo QatarI1aB QostanayMOc4 QyzylordaL4cN RangoonGihA RiyadhHwZR SaigonFmip SakhalinLQoR SamarkandKHca SeoulJyl- ShanghaiIyl7 SingaporeEHiM SrednekolymskOdq9 TaipeiH-l7 TashkentKXcz TbilisiKbZ8 TehranJfaA Tel_AvivJ2Xe ThimbuINg8 ThimphuINg8 TokyoJfnz TomskMvfQ Ujung_PandangDHko UlaanbaatarLZir Ulan_BatorLZir UrumqiKwfq Ust-NeraOAoW VientianeGuiA VladivostokKqml YakutskNmmP YangonGihA YekaterinburgMybc YerevanKMZ5',
    'Atlantic/ AzoresJzO7 BermudaJ7I0 CanaryITPk Cape_VerdeGPOT FaeroeNmR4 FaroeNmR4 Jan_MayenO6Ok MadeiraJAPV ReykjavikO6Ok South_Georgia5bMR St_HelenaBbRF Stanley5_J6',
    'Australia/ ACT8npm Adelaide8dno Brisbane9nq2 Broken_Hill94oE Canberra8npm Currie7Np9 DarwinC7ma Eucla97mH Hobart7Np9 LHI98q_ LindemanAvpQ Lord_Howe98q_ Melbourne8Aoo NSW8npm NorthC7ma Perth94kE Queensland9nq2 South8dno Sydney8npm Tasmania7Np9 Victoria8Aoo West94kE Yancowinna94oE',
    'Brazil/ AcreCWHY DeNoronhaDUN4 EastAPKs WestDbIm',
    'Canada/ AtlanticL2IC CentralLtCy EasternKuFk MountainMSAP NewfoundlandLWJv PacificLn8v SaskatchewanLyBo YukonNZ71',
    'Chile/ Continental8sH5 EasterIsland9qB2',
    'Europe/ AmsterdamMGSv AndorraKjSN AstrakhanLKZe AthensK0Vr BelfastM7S7 BelgradeL4VL BerlinMHUE BratislavaLcUp BrusselsM0Sp BucharestL0WD BudapestLVV7 BusingenLXTV ChisinauLQWe CopenhagenMnU6 DublinMPRA GibraltarJjRI GuernseyLpRl HelsinkiNUW2 Isle_of_ManMYRR IstanbulKUWg JerseyLmRp KaliningradMdVL KievLyWv KirovNEZu KyivLyWv LisbonK7Qj LjubljanaLGUP LondonM7S7 LuxembourgLqT6 MadridKORZ MaltaJhUP MariehamnNTVG MinskMVWS MonacoKvTI MoscowMoY0 NicosiaJaXM OsloNRTq ParisLjSV PodgoricaKiV9 PragueLvUO RigaM-Vv RomeKdU5 SamaraMOZ- San_MarinoKxU5 SarajevoKxV0 SaratovM8ZK SimferopolL6XT SkopjeKeVU SofiaKlVn StockholmNLUy TallinnNMW0 TiraneKXVE TiraspolLQWe UlyanovskMZZi UzhgorodLyWv VaduzLSTd VaticanKdU5 ViennaLcUh VilniusMdW5 VolgogradLhZ4 WarsawMEVQ ZagrebLEUe ZaporozhyeLyWv ZurichLUTT',
    'Indian/ AntananarivoB7ZZ ChagosCxdS ChristmasCSif CocosCAhH ComoroCFYv Kerguelen6Md6 MaheDLap MaldivesEkdd MauritiusAwb7 MayotteC4ZC ReunionApap',
    'Mexico/ BajaNorteJ99s BajaSurHiBW GeneralH6Ce',
    'Pacific/ ApiaBw1J Auckland8JtS BougainvilleD6qS Chatham7C0Y ChuukFEps Easter9qB2 EfateBJsS EnderburyDe1J FakaofoCc1O FijiBFu0 FunafutiClu8 GalapagosDxE8 GambierAT73 GuadalcanalCbrA GuamGBom HonoluluHP3T JohnstonHP3T KantonDe1J KiritimatiEN3Z KosraeEvrc KwajaleinFVsH MajuroFCsu MarquesasCg6L MidwayIU0Q NauruD_sD NiueB61b Norfolk9YsO NoumeaAbs8 Pago_PagoBr1T PalauFDn9 PitcairnA97p PohnpeiFAqs PonapeFAqs Port_MoresbyCbp8 RarotongaAm3A SaipanGSow SamoaBr1T TahitiBL4m TarawaEItA TongatapuAn0m TrukFEps WakeH5sA WallisB_0c YapFEps',
    'US/ AlaskaNe4j AleutianMB0X ArizonaJIAd CentralKcES East-IndianaKIEg EasternKRGa HawaiiHP3T Indiana-StarkeKXEc MichiganKhFA MountainKHBk PacificJP9g SamoaBr1T'
  ];
  // /ZONAS
  var DIG = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_';
  var COLOR = { papel: '#f1e7d0', carbon: '#110d09', noche: '#050000' };   // --bg of each mode (atlas2-marco.css §1): the sheets are not loaded yet
  var D = document, R = D.documentElement, RAD = Math.PI / 180, DAY = 864e5, HORIZON = -0.833, memo = {}, shown = {}, timer = 0, last;

  function num(s) { return DIG.indexOf(s[0]) * 64 + DIG.indexOf(s[1]); }
  function place(zone) {   // {lat, lon, ciudad} or null (UTC, Etc/*, an unknown zone)
    for (var i = 0; i < ZONAS.length; i++) {
      var t = ZONAS[i].split(' '), g = t[0];
      if (g ? zone.indexOf(g) : zone.indexOf('/') >= 0) continue;
      for (var j = 1; j < t.length; j++) {
        var n = t[j].length - 4;
        if (t[j].slice(0, n) === zone.slice(g.length)) return { lat: num(t[j].slice(n)) / 10 - 90, lon: num(t[j].slice(n + 2)) / 10 - 180, ciudad: zone.split('/').pop().replace(/_/g, ' ') };
      }
    }
    return null;
  }
  function here() { try { return place(Intl.DateTimeFormat().resolvedOptions().timeZone || ''); } catch (e) { return null; } }

  // Geometric altitude of the Sun in degrees (NOAA Solar Calculator: declination and equation of time from Meeus' low-precision series)
  function altitude(ms, lat, lon) {
    var T = (ms / DAY + 2440587.5 - 2451545) / 36525, sin = function (d) { return Math.sin(d * RAD); }, cos = function (d) { return Math.cos(d * RAD); };
    var L = (280.46646 + T * (36000.76983 + T * 0.0003032)) % 360, M = 357.52911 + T * (35999.05029 - 0.0001537 * T);
    var e = 0.016708634 - T * (0.000042037 + 0.0000001267 * T);
    var C = sin(M) * (1.914602 - T * (0.004817 + 0.000014 * T)) + sin(2 * M) * (0.019993 - 0.000101 * T) + sin(3 * M) * 0.000289;
    var om = 125.04 - 1934.136 * T, lam = L + C - 0.00569 - 0.00478 * sin(om);
    var eps = 23 + (26 + (21.448 - T * (46.815 + T * (0.00059 - T * 0.001813))) / 60) / 60 + 0.00256 * cos(om);
    var dec = Math.asin(sin(eps) * sin(lam)), y = Math.pow(Math.tan(eps / 2 * RAD), 2);
    var eot = 4 / RAD * (y * sin(2 * L) - 2 * e * sin(M) + 4 * e * y * sin(M) * cos(2 * L) - y * y / 2 * sin(4 * L) - 1.25 * e * e * sin(2 * M));   // minutes
    var H = ((ms % DAY) / 60000 + eot) / 4 + lon - 180;
    return Math.asin(Math.min(1, sin(lat) * Math.sin(dec) + cos(lat) * Math.cos(dec) * cos(H))) / RAD;
  }
  function day(ms, p) {
    if (p) return altitude(ms, p.lat, p.lon) > HORIZON;
    var h = new Date(ms).getHours();          // no known place (UTC, Etc/*): the visitor's clock, day from 7 to 20 h
    return h >= 7 && h < 20;
  }
  // Next change of day(): steps of 10 minutes, then bisection. Looks 200 days ahead, so the polar night and the midnight Sun need
  // no special case: the answer is simply weeks away. null if nothing changes.
  function nextChange(ms, p) {
    var now = day(ms, p), step = 6e5;
    if (!p) { var d = new Date(ms), h = d.getHours(); d.setHours(now ? 20 : h < 7 ? 7 : 31, 0, 0, 0); return d.getTime(); }
    for (var a = ms, end = ms + 200 * DAY; a < end; a += step) {
      if (day(a + step, p) === now) continue;
      for (var b = a + step; b - a > 500;) { var m = (a + b) / 2; if (day(m, p) === now) a = m; else b = m; }
      return Math.ceil(b);
    }
    return null;
  }

  function get(k) { if (memo[k]) return memo[k]; try { return localStorage.getItem(k); } catch (e) { return null; } }
  function set(k, v) { try { localStorage.setItem(k, v); memo[k] = 0; } catch (e) { memo[k] = v; } }
  function choice() {
    if (get('night-vision') === 'enabled') return 'noche';
    var c = get('cabra-tema');
    return c === 'papel' || c === 'carbon' ? c : 'auto';
  }
  function modeOf(c) { return c === 'auto' ? (day(Date.now(), here()) ? 'papel' : 'carbon') : c; }

  function apply(c, mode) {
    var b = D.body, meta = D.querySelector('meta[name="theme-color"]');
    R.setAttribute('data-tema', c);
    R.setAttribute('data-modo', mode);
    R.style.colorScheme = mode === 'papel' ? 'light' : 'dark';
    if (!meta) { meta = D.createElement('meta'); meta.name = 'theme-color'; (D.head || R).appendChild(meta); }
    meta.content = COLOR[mode];
    if (!b) return;
    b.classList.toggle('papel', mode === 'papel');
    b.classList.toggle('night-vision', mode === 'noche');
    if (shown.modo === mode && shown.eleccion === c) return;
    shown = { modo: mode, eleccion: c };
    D.dispatchEvent(new CustomEvent('cabra:tema', { detail: { modo: mode, eleccion: c } }));
  }
  // Re-reads choice and Sun. With `slow` (the Sun set or rose with the page open) the cross-fade takes longer than after a click.
  function refresh(slow) {
    var mode = modeOf(choice());   // now() reads again: the callback runs later, even if skipped
    var still = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (shown.modo && shown.modo !== mode && !still && !D.hidden && D.startViewTransition) {
      R.classList.add('vt-tema');
      R.classList.toggle('vt-tema--sol', slow === true);
      var vt = last = D.startViewTransition(now), end = function () { if (vt === last) R.classList.remove('vt-tema', 'vt-tema--sol'); };
      vt.ready.catch(function () {});
      vt.finished.then(end, end);
    } else now();
    plan();
  }
  function plan() {   // to the next change, a minute at most: a laptop that sleeps does not leave it adrift
    clearTimeout(timer);
    if (choice() !== 'auto') return;
    var n = nextChange(Date.now(), here());
    timer = setTimeout(function () { refresh(true); }, Math.max(1000, Math.min(n ? n - Date.now() + 200 : 6e4, 6e4)));
  }

  window.CabraTema = {
    eleccion: choice,
    modo: function () { return shown.modo || modeOf(choice()); },
    elegir: function (c) {
      set('night-vision', c === 'noche' ? 'enabled' : 'disabled');
      if (c !== 'noche') set('cabra-tema', c);
      refresh();
    },
    // what «auto» does next, whatever the choice is now: {modo, cuando (ms) or null, ciudad or null}
    proximo: function () {
      var p = here(), t = Date.now();
      return { modo: day(t, p) ? 'carbon' : 'papel', cuando: nextChange(t, p), ciudad: p && p.ciudad };
    },
    sol: { lugar: place, altura: altitude, proximo: nextChange }
  };

  function now() { var c = choice(); apply(c, modeOf(c)); }
  now();
  if (!D.body) new MutationObserver(function (_, o) { if (D.body) { o.disconnect(); now(); } }).observe(R, { childList: true });
  D.addEventListener('DOMContentLoaded', plan);
  D.addEventListener('visibilitychange', function () { if (!D.hidden) refresh(); });
  window.addEventListener('pageshow', function (e) { if (e.persisted) refresh(); });
  window.addEventListener('storage', function (e) { if (!e.key || e.key === 'night-vision' || e.key === 'cabra-tema') refresh(); });
})();
