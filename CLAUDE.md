# Snö- och solläget (Hemsedal-sidan): bygge, beslut och erfarenheter

Hobbyprojekt. Sidan visar vänner vad som är öppet och hur mycket snö det är i Hemsedal just nu, och sedan 5 dec 2026 även i Tänndalen (enklare vy), Kläppen, Trysil och Les Contamines (Frankrike) (se nedan).

- Publik sida: https://johronski.github.io/hemsedal-snow/
- Repo: github.com/johronski/hemsedal-snow (publikt, GitHub Pages från `main` / rot)
- Språk: svensk text på sidan, i commits och i kommentarer.

## Filer

| Fil | Vad |
|---|---|
| `index.html` | Hela sidan i en fil: HTML, CSS och JS. Läser `data.json` med fetch, annars reservdata i `<script id="fallback">`. Skriptet är indelat i numrerade avsnitt (inställningar, tillstånd, tid, öppettider, nedräkning, sol, snödjup, `renderTop`, `renderLists`, laddning) med en översikt överst. |
| `data.json` | Data som skriptet skriver. Redigera inte för hand. |
| `scripts/update_data.py` | Bara standardbiblioteket. Skrapar SkiStar (Hemsedal och Trysil), Tänndalens liftlista och SLAO-flödet, klappen.se och lescontamines.net, och hämtar prognos från Open-Meteo för alla fem orterna. |
| `terrain.json`, `terrain-tanndalen.json`, `terrain-klappen.json`, `terrain-trysil.json`, `terrain-contamines.json` | Statisk terrängdata per nedfart (en fil per ort): punkter med lutning (`s`), väderstreck nedför (`a`, 0 = norr) och horisontprofil (`h`, var 10:e grad, tiondels grader). Under `lifts` finns liftarna (alla typer sedan 5 dec 2026): färdriktning uppåt (`up`, 0 = norr) och punkter med horisont sedd från ögonhöjd (8 m i stol och kabin, 1,7 m stående). Byggs av `build_terrain.py`. |
| `scripts/build_terrain.py` | Engångsskript (numpy + rasterio). Argument: `hemsedal` (standard), `tanndalen`, `trysil`, `klappen` eller `contamines`, inställningar i `ORTS`. Hämtar nedfarternas lägen från OpenStreetMap (Overpass) och höjdmodellen Copernicus GLO-90 från AWS. Namn som skiljer sig mellan OSM och SkiStar/pistkartan läggs i `ALIAS` (officiellt namn → OSM-namn). Tänndalens nedfartslista är `MAP_T`. |
| `manifest.webmanifest`, `sw.js`, `icons/` | PWA (5 dec 2026). Service workern hämtar nätet först för allt på egna sidan och faller tillbaka på cachen utan täckning. Andra adresser (Open-Meteo, GitHub) går förbi. Byt `CACHE` i `sw.js` om listan över förhämtade filer ändras. |
| `scripts/make_icons.py` | Ritar ikonerna med Pillow (egen design: fjäll, sol och snö). Allt viktigt inom mittersta 80 % så att ikonen tål rund beskärning. |
| `.github/workflows/build-terrain.yml` | Kör `build_terrain.py` manuellt för vald ort (indata `ort`: hemsedal, tanndalen, trysil, klappen, contamines) och committar terrängfilen. Starta: `gh api repos/johronski/hemsedal-snow/actions/workflows/build-terrain.yml/dispatches -X POST -f ref=main -f 'inputs[ort]=tanndalen'` |
| `scripts/embed_fallback.py` | Lägger in `data.json` som reservdata i `index.html`. Kör efter varje ändring av sidan. |
| `.github/workflows/update-data.yml` | Startas varje timme vid minut 7 av cron-job.org (`workflow_dispatch`), och kan också startas manuellt. GitHubs eget schema (`29 * * * *`) startar aldrig men ligger kvar som reserv. Committar `data.json` och `index.html` om något ändrats. |

## Datakällor

- **SkiStar** `…/hemsedal/winter-in-hemsedal/weather-and-slopes/`:
  - snödjup för terräng och nedfarter, samt nysnö 24/72 h;
  - ”Updated: Today HH:MM”, där Today, Yesterday och ”30 Nov” tolkas;
  - öppna liftar och nedfarter (X / Y);
  - status per namn: Open, Closed, On hold, Partially open.
- **Open-Meteo**: femdagarsprognos med lat 60.85, lon 8.50 och höjd 1450. Hämtar snöfall, max/min-temperatur, maxvind och byar i m/s per dag, och molnighet per timme (`hourly.time`, `hourly.cloud`).
- **Freeride.se**: förra säsongens snödjup i nedfarterna vid toppen (`lastSeason`, 20 mätningar 22 dec 2025–3 maj 2026). Värdena är statiska och ligger i `LAST_SEASON` i `update_data.py`, som skriver dem till `data.json` vid varje körning. Freeride visar bara innevarande säsong, så fler fjolårsvärden går inte att hämta där. 22 dec–1 jan och 26 apr–3 maj kom från en sökmotors kopia av freeride.com. Länken under säsongsgrafen går till Freeride.
- Fält i `data.json`:
  - `names`, `slopes` (n, d = g/b/r/k/o), `lifts` (n, t), `season` (open/close);
  - `skistar{…}`, `forecast[{date,snow,tmax,tmin,wind,gust}]`;
  - `lastSeason`, `history` (en post per dag);
  - `fetched`, `forecastFetched`, `sourcesOk`.

## Tänndalen (5 dec 2026)

- **Väljare allra överst** (`#ort`, två länkar `?ort=hemsedal` / `?ort=tanndalen`). Valet sparas i localStorage (`hs-ort`) och läggs i adressen, så att länken går att dela. Adressen går före det sparade valet. Byte sker utan omladdning (`setOrt`).
- **Enklare vy**: nedräkning, snödjup (rubrik och snödjup i ord), öppna liftar och nedfarter (antal), nysnö 24 h, liftlista med status, nedfartslista utan status med sol, prognos, pistkarta/webbkameror och källor. Ingen säsongsgraf.
- **Nedfarterna** (5 dec 2026): alla 57 enligt Tänndalens pistkarta 2026/27 (PDF `tanndalen.com/media/ahjpjfk2/tanndalen_pistkarta_2026-2027_webb.pdf`), med nummer, namn och färg (`SLOPES_T` i sidan, `MAP_T` i `build_terrain.py`: ändra båda). Namnen skrivs ”2 Fjället”; tio saknar namn på kartan och heter ”Nr 17” osv. (17, 19, 22–27 i Krokskogen och 23). Kartans färger: grön cirkel = mycket lätt, blå = lätt, röd = medelsvår, svart romb = svår (13/16/22/6). OSM:s svårighetsgrader stämde inte (inga svarta), så färgen kommer från kartan.
  - **Ingen status per nedfart**: tanndalen.com och SLAO ger bara antal (”3 av 57 öppna”), och skiresort.info/peakvisor har inte heller status. Visa aldrig gissad status (t.ex. utifrån öppna liftar). Listan har ingen statusetikett, ”Bara öppna” gäller bara liftarna, och på mobil visas de tio första med knappen ”Visa alla 57 nedfarter”.
  - **Sol** som i Hemsedal, med Tänndalens läge (`ORTS.tanndalen.lat/lon` 62.555/12.24) och `terrain-tanndalen.json`. Sammanfattningen och ”Soligast först” räknar alla nedfarter med terrängdata (det finns inga öppna att välja), och sammanfattningen säger det. Stolliftarna L2 TP Express och L10 Hamra Komfort får solrad; båda går uppåt mot sydväst (227–228°) och får sol i ansiktet mitt på dagen från februari.
  - **Terrängdata**: 28 av 57 nedfarter finns i OSM med kartans namn (alias för OSM:s stavningar Srållan, Svanslöparen, Santa Crus). Saknas bl.a. Hip-Hop, Myksvängen, Renlöpan, Tännlöpan, Busklöpan, de namnlösa och nästan hela Hamra-sidan under Big Bench. Fem OSM-namn finns inte på kartan och matchas inte (Blåbärsliden, Familjebacken, Örnsvängen, Pelikanen, Vigelsvängen): de ligger troligen på några av kartans nedfarter, men gissa inte. Fem OSM-nedfarter runt 62.537/12.30 (Bananen, Huvudbacke, Elefantstigen, Lejonstigen, Överfarten) ligger utanför Tänndalens område och är inte med. Svansjön på kartan är västra änden vid L1 Lången.
  - Nästan alla nedfarter vetter mot nordost. Mitt i vintern får därför nästan inga sol: med klart väder kl. 9–15 får 3 av 28 minst en kvart den 15 dec och 11 den 15 jan, mest Twist och Fjället. Från början av februari får alla sol. Solfria dagar förklaras som i Hemsedal (”solen står för lågt och skyms av fjällen”).
- **Källor**:
  - Liftar: `https://www.tanndalen.com/en/on-site/tdidag` (”Tänndalen today”). Varje lift är en rad med symbolbild (`liftsymbols/<Typ>.svg`, alt = typ), namn (”L1. Lången”, sparas som ”L1 Lången”) och en Font Awesome-ikon: `fa-check` = öppen, `fa-times` = stängd. Okända ikoner loggas. ”Liftar uppdaterad: dd/mm/yyyy hh:mm:ss” ger statusens tid. 18 liftar: L1–L12, R1–R3 (rullband), S1–S3 (stormliftar). Sidans egen räknare (`var openLifts`, `numberOfLifts = '/15'`) utelämnar stormliftarna; vår sida räknar listan (x / 18). Den svenska adressen `/sv/pa-plats/tdidag` finns inte (404). robots.txt tillåter sidan.
  - Snödjup: SLAO-flödet `https://velitftp.swedencentral.cloudapp.azure.com/ftp/shared/TanndalenSlaoFtp.json`, samma som tanndalen.com läser in (via `/umbraco/…`, som robots.txt stänger, därför hämtas flödet direkt). Ger `SnowDepthSlopes`, `SnowDepthTerrain`, `SnowDepthNatural24`, `SlopesOpen` och `DateUpdated` (UTC, mäts ungefär en gång per dag).
  - Prognos: Open-Meteo, lat 62.54, lon 12.30, höjd 1000 m (topphöjden ca 1040 m).
  - Undersökta men inte använda: skiresort.info (samma SLAO-värde, onödig mellanhand) och freeride.com (svarar 403 till skript).
- **data.json** `tanndalen{lifts[{n,t,s}], liftsUpdated, liftsOpen, liftsTotal, slopesTotal, snow{slope,terrain,new24,slopesOpen,updated}, history, forecast, hourly, forecastFetched, fetched, failing, sourcesOk}`. Varje källa för sig: fallerar en behålls dess gamla värden. Tänndalen påverkar inte exit-koden. `failing` ändras bara när liftlistan börjar eller slutar fungera; sidan räknar GitHubs senaste lyckade körning som kontroll av Tänndalen bara när `failing` är falskt.
- **Öppettider** i `HOURS_T` (samma form som `HOURS`, plus `days` och `none` i `base`). 2026/27 för allmänheten: helger 09–15 7 nov–13 dec, stängt 14–18 dec, dagligen 09–15 19 dec–7 feb (julafton 09–14), 09–16 8 feb–3 maj (från 19 apr bara delar av området). Kvällsåkning 19–21 i Hamra (tis och fre v. 52–53, tis v. 1, fre v. 6–12, tis v. 7–9). Morgonåkning 07:30–09 torsdagar v. 52–13 (bara L12 Vigelliften). Säsongen (`ORTS.tanndalen.season`) 7 nov–3 maj. **Uppdatera inför varje säsong** från tanndalen.com → Öppettider.
- **Varning**: som för Hemsedal, men ”inte uppdaterat i dag” räknas från liftlistans tid.
- **Kod**: `ORTS` har inställningarna per ort, även terrängfil och läge för solen (`terrain`, `lat`, `lon`); båda terrängfilerna hämtas vid start till `TER`, och `all()` sätter `T` för vald ort. `O.full` betyder Hemsedals fulla vy (säsongsgraf och Hemsedals egna delar; hette `O.sun` före 5 dec 2026). `all()` gör `D` av `RAW` (Hemsedal: `D = RAW`; Tänndalen: `viewT(RAW)`, övriga: `viewS(RAW)`, i samma form, med status i `skistar.status`). Hemsedal-delar döljs med selektorer på `html[data-ort]:not([data-ort=hemsedal])`; element som inte gäller Hemsedal har klassen `t-only`. Fasta texter som skiljer sig byts med `alt()` och läggs tillbaka vid byte till Hemsedal.
- **Hemsedal-vyn ändrades inte**: DOM-ögonblicksbilder (32 lägen) och skärmdumpar (44, med `#ort` dold) var identiska före och efter. Byte Tänndalen → Hemsedal ger samma DOM som en färsk Hemsedal-sida (bortsett från tomma `class=""`).
- **Sol i Tänndalen (5 dec 2026), Hemsedal oförändrad**: 130 DOM-ögonblicksbilder (10 tider, 2 bredder, klick) var identiska utanför Tänndalens dolda `t-only`-delar (sidfotens källor), och 40 skärmdumpar (ljust/mörkt, båda bredderna) var pixelidentiska. Byte åt båda hållen ger samma DOM som en färsk sida. `setOrt` tömmer nu även `sl-more`/`li-more` och Hemsedals dolda säsongsgraf.
- **Namnet** (användarens beslut 5 dec 2026): appen heter ”Snö- och solläget” (`manifest.webmanifest` name/short_name, `apple-mobile-web-app-title`). Fliktiteln är ”Snö- och solläget: <Ort>”. Repot och adressen heter fortfarande hemsedal-snow, och rubriken på sidan är ortens namn. Redan installerade appar på iPhone behåller det gamla namnet tills de läggs till på hemskärmen igen; Android uppdaterar namnet själv efter en tid.

## Trysil och Kläppen (5 dec 2026)

- **Trysil (SkiStar)**: väder-sidan ger bara antal och ”Updated:”. Status per lift och nedfart kommer från SkiStars pistkartmodul, en lista per område: `https://www.skistar.com/Lpv/PistMap?lang=en&area=<turistsenteret|hoyfjellssenteret|skihytta|hogegga>`. Gruppen ”Deviations” upprepar rader och hoppas över. Status läses ur klassen (`--is-open`/`--is-closed`); ”Partially open” får not från `--is-info` (”Lower part open”), stängda med annan text får not (”Closed due to competition/training”). Snödjup per område från `Lpv/SnowGraph?area=trysil` (djup, 24 h, 72 h). Hela listan (`area=trysil`) har dessutom 16 namngivna ”nedfarter” (Twister, Magic Moose …) och dubbletter av liftar som inte står i något område: de tas inte med. Det är sommarens cykelleder i Trysil Bike Arena (SkiStars cykelsida: ”Magic Moose (10)”, blå, samma nummer och färg), alltså ingen skidåkning.
  - Namn: nedfarter som bara har nummer heter ”17 Turistsenteret” (användarens beslut 5 dec), namngivna ”84 Vihammerskogen”. Høyfjellssenteret kallas Fageråsen. Liftar med nummer: ”T7 Trysilgondolen” (namnen är inte unika utan nummer). 40 liftar, 81 nedfarter. Numren är unika över de fyra områdena.
  - Snödjup i rubriken: både Turistsenteret och Fageråsen (användarens beslut).
  - Öppettider 2026/27: 09–15:30 till 12 feb (julafton 09–14), 09–16:30 13 feb–18 apr. Kvällsåkning 09–19 mån/ons/fre 21 dec–2 apr (inte 24 och 26 mar). Corduroy 07–09 ons och lör 13 feb–3 apr samt 25–26 mar. Områden: Turistsenteret 27 nov (dagligen från 4 dec), Fageråsen 12 dec, Skihytta och Høgegga 18 dec, alla stänger 18 apr. Källa `…/trysil/winter-in-trysil/weather-and-slopes/opening-hours-lifts/`.
  - Prognos: lat 61.31, lon 12.20, höjd 1100 m (toppen ca 1130 m).
- **Kläppen**: `https://www.klappen.se/en/klappen-today/` (ren HTML; robots.txt stänger bara `/umbraco/`). Rad per nedfart/lift: ikon `check-green` = öppen, `cross-red` = stängd, `piste-marking <färg|lift|offpist|ski>` med nummer/bokstav, namn. 41 nedfarter (”1 Skidskolebacken”), 22 liftar. Snödjup pist/terräng/nysnö och antal öppna på samma sida. Ingen tid för statusen (”Updated” gäller infotexten). Inget SLAO-flöde hittat. Lifttyper finns inte på sidan: `KL_TYPES` i `update_data.py` kommer från OSM (Gladan är enda stolliften).
  - Öppettider 2026/27 (`klappen.se/om-klappen/oppettider/liftarnas/`): säsong 11 dec–4 apr; 09–15:30 till 7 feb, 09–16:30 8 feb–4 apr; julafton 09–15:30; gondolen, Beckasin, Ripan södra och Ärlan till 18:00 (Ärlan 10–18). Nedräkningen ska gå till ordinarie stängning, 18-liftarna visas som förlängd åkning (användarens beslut).
  - Pistkarta: `klappen.se/media/fo0mdpjo/pistkarta-klappens-skidomrad.pdf`. Prognos: lat 61.04, lon 13.33, höjd 600 m (toppen 657 m).
- **Sidan** (5 dec 2026): väljaren har fyra länkar i ordningen Hemsedal, Tänndalen, Kläppen, Trysil. Under 440 px krymper länkarna (padding 10 px, 14 px text) så att alla får plats på 390 px.
  - `ORTS.klappen`/`ORTS.trysil` har `st: true` (status per nedfart: Hemsedals listor med statusetiketter, ”Bara öppna” och tvåspaltig layout) men `full: false` (ingen säsongsgraf). `viewS()` gör om `RAW.klappen`/`RAW.trysil` till samma form som Hemsedals data; antalet öppna räknas i listorna. Trysil har `n72` (nysnö 24/72 h).
  - Innehållet i Tänndalens `t-only`-delar (pistkartekort och källor) byts med `alt()` till `O.map`/`O.srcs2`. Så tillkom inga nya element, och Hemsedals och Tänndalens DOM är oförändrade.
  - Trysil: rubriken ”Trysil: 14 / 8 cm snö” (Turistsenteret / Fageråsen, `slope2`). Raden under faktarutorna ger alla fyra områden. Nivå och trend räknas på Turistsenteret. Noter från SkiStar visas under namnet, översatta i `NOTE_TXT` (okända visas som de är).
  - Kläppen: passet `ext` (förlängd åkning i vissa liftar, 15:30/16:30–18:00) räknas inte in när nedräkningen räknar ut stängningen (`state()` hoppar över `ext` när pass kedjas). Under passet står ”Förlängd åkning nu”, och nedräkningen går till 18:00. Solen räknar inte `ext`. Kläppen anger ingen tid för status och mätning, så sidan visar ”Enligt Kläppen, hämtat …” och ”sidan anger ingen tid”. Domherren Norr och Syd är replift (rope_tow i OSM). En lift utan typ visas utan ”· typ”.
  - En hopfälld lista utan öppna rader säger ”Inga öppna … just nu.” i stället för ”Inga … matchar.”.
  - **Test 5 dec 2026**: Hemsedal och Tänndalen gav 379 DOM-ögonblicksbilder (15 tider, 2 bredder, klick på Bara öppna, Soligast först, svårighetsgrad, Visa stängda och sök) som var identiska före och efter. 120 skärmdumpar (ljust och mörkt, båda bredderna, `#ort` dold) var pixelidentiska. Kläppen och Trysil: 346 lägen utan skriptfel och med scrollWidth 390. Alla 48 byten mellan orterna (2 tider, 2 bredder) gav samma DOM och titel som en färsk sida. Bra tider att prova: Kläppen 12 dec 16:45 (förlängd åkning); Trysil 17 feb 07:30 (Corduroy) och mån 4 jan 18:00 (kvällsåkning till 19).
- **data.json** `trysil{lifts[{n,t,s}], slopes[{n,d,a}], status, notes, liftsOpen/Total, slopesOpen/Total, updated, snow{område:{depth,new24,new72}}, history, forecast, hourly, …}` och `klappen{lifts, slopes, status, snow{slope,terrain,new24}, …}`. Påverkar inte exit-koden. Ny lifttyp: Gondol, Replift.
- **Terräng** (`terrain-trysil.json`, `terrain-klappen.json`): `names: "list"` matchar ”nummer namn” mot OSM på namn (exakt) eller nummer (`piste:ref`/`ref`, eller ett OSM-namn som bara är ett nummer). En namngiven OSM-nedfart matchas bara på namn, utom fall som pistkartan bekräftar (`REF_OK`). Trysils nummer är unika över de fyra områdena och matchas över hela orten; OSM-lägets närmaste område loggas bara. SkiStars områden är inte geografiska: pistkartan 2026/27 visar t.ex. 14 vid Skihytta och 78 mitt i backen, båda i Turistsenterets lista. Namnträffar måste ligga i rätt område. Kläppen behöver två höjdrutor (N60 och N61).
  - **Overpass-speglarna svarar olika** (5 dec 2026 för Trysil: 397 resp. 525 element; nedfart 24 fanns bara i det större). Skriptet frågar alla speglar och tar svaret med flest element.
  - Trysil: 77 av 81 och alla 5 stolliftar. Saknas: 21 Eventyr, 20 Fun Ride, 79 Snowpark, 82 Offpiste. Pistkartan (användaren 5 dec) bekräftade att OSM:s ”Fun Ride” (ref 81) är kartans 81 vid Fun Ride-skylten i Høyfjellssenteret, och att ”Self timer” (ref 60) är kartans 60 vid tidtagningen i Turistsenteret.
  - Kläppen: 35 av 41. Saknas: 10 Skogssnigeln, 41 Kläppen Blue Line och snowparkerna 36–39. Gladan (stollift) matchad, går uppåt österut (101°).

## Les Contamines (5 dec 2026)

- **Undersökning och beslut**: användaren bad om en undersökning och sedan om bygget (5 dec). Full vy som Kläppen/Trysil (`st: true`, `full: false`). Namnet i väljaren är ”Contamines”, rubriken och fliken ”Les Contamines”.
- **Status**: `https://www.lescontamines.net/ouverture.html` (skidområdets egen sida, ren HTML). Listan `listSecteurs` har en `secteur` per sektor (Village, Montjoie, Roselette, Tierces, Hauteluce) med `<li class='ouverture'>` per lift och nedfart. Statusikon `icons/<X>.png` med `id="list…"` och klass `iconRM` (lift) eller `iconPiste` (nedfart): `O` öppen, `F` stängd, `P` prognos (”prévision d'ouverture”: sätts på kvällen för liftar som väntas öppna nästa åkdag), `H` utanför säsongen. **P räknas som stängd** med noten ”Väntas öppna nästa åkdag” (`NOTE_TXT`). Lifttyp ur ikonen: TC Gondol, TSD/TS Stollift, TK Släplift (téléski, sidan skiljer inte ankar- och knapplift), TLC Replift. Nedfartens färg ur svårighetsikonens `alt` (V/B/R/N), Ludopark har `S` = park (`o`). Text i `messageLumiplan` (oftast tom) sparas som not och visas på franska. Okända ikoner loggas. 25 liftar, 50 nedfarter (9 gröna, 12 blå, 19 röda, 9 svarta, 1 park), **inga nummer**. Sidan anger ingen tid för statusen.
  - Namnen står med versaler utan accenter. `co_name()` gör ”TC DE LA GORGE” → ”TC de la Gorge” och ”LA GREVETTAZ” → ”La Grevettaz”; accenter från pistkartan/OSM i `CO_ACCENT` (Frédzé, Bûche, Foyères, Écureuils, Prés, Véleray, Télébaby …). Liftnamnen behåller typen först, annars är de inte unika (TC du Signal / TK du Signal, TC / TK de la Ruelle).
  - robots.txt: `/json/`, `/xml/` m.fl. är stängda för alla, och AI-sökrobotar (anthropic-ai, GPTBot …) helt. Vår skrapa läser bara HTML-sidorna, en gång i timmen. Använd inte JSON-flödena som sidans eget skript läser.
- **Snödjup**: `https://www.lescontamines.net/meteo.html`. ”Bulletin neige” ger mätställen i versaler med höjd och djup (”AIGUILLE 2450m ❄ 78 cm”, Signal 1880, Ruelle 1600, Étape 1450, Village 1160). Den automatiska mätningen vid Signal ger tid (`updated`, flera gånger per dag) och nysnö 24 h. Rubriken: ”Les Contamines: 56 / 78 cm snö” (Signal / Aiguille, `slope2`). Raden under faktarutorna ger alla mätställen. Nivå och trend räknas på Signal. Tiden i ”Mätt av …” gäller den automatiska mätningen; bulletinens värden kan skilja någon cm.
- **Tid**: Frankrike har samma tid och sommartid som Oslo, så `Europe/Oslo` ger rätt väggtid, mättider och prognos. `red` är tom (inga egna tider för helgdagar).
- **Öppettider** `HOURS_C` (2026/27, `lescontas.ski/fr/horaires-hiver`): delvis öppet 5–6 dec och 12–18 dec, hela området 19 dec–10 apr (enligt guide-ski.fr delvis från 29 mar, inte bekräftat). Liftarna öppnar 08:50–10:00 och har olika sista uppfart; nedräkningen går till 16:00 till 31 jan och 16:15 därefter (de flesta liftarna). Säsongen `ORTS.contamines.season` 5 dec–10 apr. **Uppdatera inför varje säsong.**
- **Prognos**: lat 45.79, lon 6.68, höjd 2000 m (Col du Joly; området 1164–2487 m).
- **Terräng** (`terrain-contamines.json`, `names: "plain"`, `match_plain()`): exakt namnträff utan inledande artikel (`norm_fr`, ”les” före ”le”), inom `in_contamines()` (utesluter Saint-Gervais/Megève väster om 6.655 norr om 45.795 och Les Saisies väster om 6.625, där samma namn finns). Har OSM-vägen en svårighet måste den stämma med källans färg (`DIFF_FR`: novice grön, easy blå, intermediate röd, advanced svart). Alias: Col Signal → Route Col-Signal, Route Col Ruelle → Route Col - Ruelle, liften Col → Col du Joly. 43 av 50 nedfarter och alla 8 stolliftar. Saknas: Écureuils, Chon Gorge, Chon Lay (OSM har Retour Gorge/Retour Lay, troligen samma men inte bekräftat), Les Coins Bas och Haut (OSM har bara ”Coins”, delas inte utan att gissa), Ludopark, La Ruelle. En höjdruta (N45 E006). Mont Blanc ligger 11–12 km bort mot öst-nordost, utanför 10 km-horisonten, men horisont till 30 km skilde bara mot 0–70°, där solen inte står under öppettid på vintern.
- **Väljaren**: fem länkar. Under 560 px radbryts den: tre överst och två centrerade under (`flex-basis` en tredjedel). Hemsedals, Tänndalens, Kläppens och Trysils DOM (utom väljaren) var identisk före och efter i 64 lägen (8 tider, 2 bredder), ortbyten till och från Contamines gav samma DOM och titel som en färsk sida, och skärmdumpar under väljaren skilde bara på kantutjämning (57 pixlar, högst 7/255) på mobil, där väljaren blev 46 px högre.
- **data.json** `contamines{lifts[{n,t,s}], slopes[{n,d,a}], status, notes, liftsOpen/Total, slopesOpen/Total, snow{sites{namn:{alt,depth}}, new24, updated}, history, forecast, hourly, …}`. Påverkar inte exit-koden.
- Undersökta men inte använda: Skiplan (`genererOpenData.php` 404 för orten), skipass.com/skiinfo (mellanhänder), lescontamines.com (turistbyrån, länkar till .net-sidan).

## Skriptets regler

- Om en källa fallerar behålls de gamla värdena.
- Filen skrivs bara när datan har ändrats. Tidsstämplarna räknas inte som ändring.
- Exit-kod 2 betyder att SkiStar inte gick att läsa. Workflowen committar ändå, till exempel en ny prognos, men markerar körningen som misslyckad. Sidan räknar bara lyckade körningar som en färsk kontroll.

## Sidans logik (index.html)

- **Tid**: allt räknas i Oslo-tid (”väggtid”) via `Intl` med `Europe/Oslo`, oavsett var besökaren är. Les Contamines har samma tid (CET/CEST). En ort i annan tidszon skulle kräva tidszon per ort.
- **Öppettider**: ligger i konstanten `HOURS` överst i skriptet och följer SkiStars sida om öppettider. **Den måste uppdateras varje säsong.** 2026/27:
  - ordinarie 09:00–15:30 till 5 feb, sedan 09:00–16:30;
  - julafton 09:00–14:00;
  - non-stop till 19:00 på måndagar 21–28 dec, tisdagar och onsdagar 22 dec–17 mar samt torsdagar 18–25 feb;
  - tidig åkning (”Corduroy”) på lördagar 26 dec–20 mar, 07:30–09:00;
  - kvällsåkning 18–20 fredag 11 dec och fredagar 25 dec–19 mar;
  - på helgdagar utan egna tider (`HOURS.red`) visas ”tiderna kan avvika”.
- **Varning för gammal data**: den räknas från senaste lyckade kontroll mot SkiStar, inte från SkiStars mättid. Kontrolltiden är det senaste av `fetched` och senaste lyckade workflow-körning enligt GitHubs API. Varningen visas:
  - under öppettid om kontrollen är äldre än 3 h;
  - när backen är stängd om senaste kontroll gjordes mer än 90 min före stängning;
  - om SkiStars rapport inte har uppdaterats i dag, mer än 2 h efter öppning.
- **Notis allra överst** (`#fetchbar`, 5 dec 2026): ”Senast hämtat i dag kl. 07:07”, alltså samma kontrolltid som varningen använder. Smal rad ovanför nedräkningen, 13 px i dämpad färg.
- **PWA**: knappen ”Installera som app” uppe till höger i rubrikytan, direkt under nedräkningen och i höjd med säsongsetiketten (`#install`, absolut placerad, 5 dec 2026; flyttad från sidfoten på användarens begäran). Under 380 px står det ”Installera app”, annars krockar den med etiketten. Instruktionen fälls ut som en ruta under knappen. I Chrome/Edge öppnar den webbläsarens installationsruta (`beforeinstallprompt`). Safari på iPhone saknar en sådan, där fäller knappen ut instruktionen (Dela → Lägg till på hemskärmen), liksom i andra webbläsare innan rutan finns. Knappen döljs i appen och efter installation. Pushnotiser finns inte: det kräver en server som skickar och håller reda på prenumeranter.
- **Dela** (`#sharebtn`, 6 dec 2026, användarens önskemål ”enkelt dela appen med vänner”): delar länken till vald ort (`…/?ort=trysil`) med titeln ”Snö- och solläget: <Ort>”. Telefonens delningsmeny (`navigator.share`) om den finns; avbryter man händer inget. Annars kopieras länken (”Länken är kopierad …” i `#sharehelp`), och nekas kopieringen visas länken. Rutan stängs vid ortbyte. Placering: i appen ersätter Dela installationsknappen (appen saknar adressrad). I webbläsaren står den bredvid Installera från 560 px; under 560 px finns inte plats bredvid säsongsetiketten, och webbläsaren har egen delning. Kontroll: 480 lägen (5 orter, 6 tider, 4 bredder, app/webbläsare, ljust/mörkt) gav samma DOM utanför `#install` som före, utan skriptfel.
- **Säsongsetiketten** saknar årtal sedan 6 dec 2026 (”Säsongen öppnar 11 dec”, ”Säsong till 2 maj”). Med årtal täckte ”Installera som app” slutet av etiketten på mobil. Kontroll: 560 lägen (5 orter, 7 tider, 360–1280 px, app/webbläsare) utan krock, minst 20 px mellanrum. Under 360 px (och för Hemsedal/Tänndalen redan på 360 px) blir sidan bredare än skärmen av andra skäl.
- **GitHubs API** (60 anrop/h per IP) anropas bara när `data.json` är äldre än 70 min, och högst var 15:e minut per enhet. Svaret cachas i localStorage.
- **Stängd backe**: rutor och listor märks ”senaste rapport” och visas i neutral färg. ”Bara öppna” är förvalt bara när backen är öppen, och besökarens eget val sparas.
- **Listor**: med ”Bara öppna” visas ingen etikett på öppna rader, bara avvikelser som ”Delvis öppen”. Nedfarter med terrängdata visar ”Ingen sol” eller ”☀ Sol ca 45 min, kl. 10–11” (användarens önskemål 4 dec 2026, ersätter att bara soliga visades). Öppna sorteras först. På mobil fälls bara stängda ihop (”Visa N stängda”), öppna visas alltid. Filter med 0 träffar döljs.
- Sidan hämtar ny data var 10:e minut och när fliken blir synlig igen.
- **Prognos och molnighet hämtas direkt från Open-Meteo** i webbläsaren (CORS tillåts), högst var 30:e minut. Svaret ersätter `forecast` och `hourly` från `data.json`, och om anropet misslyckas används `data.json`. Prognos och sol är alltså färska även när GitHubs schema står still. SkiStar går inte att läsa så: sidan saknar CORS och det finns inget öppet API.
- **Prognosen** har en väderkolumn: snittmolnighet under dagens ordinarie öppettid (annars 09–15:30) ger ☀️ sol (under 30 %), ⛅ växlande eller ☁️ mulet (över 70 %). Symbolerna har U+FE0F, annars blir ☀ och ☁ svartvita bredvid färgade ⛅. Snö visas i hela cm och under 0,5 cm som ”–”.
- **Vind i ord**: om dagens byar enligt prognosen är minst 20 m/s visas en ruta under faktarutorna: ”Blåsigt på toppen i dag … De övre liftarna kan stänga.” Vid minst 25 m/s står det ”Hård vind på toppen … Toppliftarna kan vara stängda.” Prognosens vindkolumn visar medelvind och byar inom parentes, ”11 (16)”, med m/s i rubriken. Med enheten i varje cell blev tabellen 14 px för bred på 390 px. Dagar med byar på minst 20 m/s märks med 💨. Gränserna är egna tumregler. 15 m/s var för lågt: då märktes alla dagar i början av december.
- **Nedräkning** i ett eget mörkt band allra överst, i nyårsstil. Bandet är grangrönt `#1E4D3A` när det är öppet och skiffer `#2B3640` när det är stängt. Siffrorna är vita (upp till 132 px) i rutor med kolon emellan. Den visar stora siffror för dygn (bara vid mer än 24 h), tim, min och sek. Den tickar varje sekund. Rubriken är ”Liftarna stänger om” (grön) eller ”Liftarna öppnar om”, och raden under visar klockslaget, till exempel ”Öppnar i morgon kl. 09:00”. Pillret ”Öppet nu”/”Stängt nu” visas bara när det inte finns något att räkna ner till. När det är mer än 2 h kvar blir bandet kompakt (klassen `far`, siffror upp till 56 px), så att första skärmen på mobilen räcker till läget i backen. Skärmläsare får en dold text, och den dolda `aria-live`-zonen meddelar bara när läget byts.
- **Sol per nedfart** räknas i sidan:
  - Fönstret är tiden till stängning när backen är öppen. Annars är det nästa dags ordinarie öppettid. Kvällsåkning räknas inte.
  - För varje kvart räknas solens höjd och riktning ut, med en förenklad NOAA-algoritm och refraktion.
  - En punkt räknas som solbelyst om solen står över horisontprofilen i den riktningen och sluttningen lutar mot solen.
  - Andelen solbelysta punkter vägs med klart väder (1 − molnighet). Snittet över fönstret räknas om till tid och visas i klartext: ”Sol ca 1 h 15 min” (avrundat till kvart) eller ”Ingen sol”. Visa inte procent: ”Skugga 0 %” och ”Sol till stängning” var svåra att förstå.
  - **Klockslag** (`win`, `sunSpan`): perioder då minst halva nedfarten har sol och molnigheten är under 70 %. Avrundas till halvtimme (kvart om perioden annars blir tom). Två perioder skrivs ”kl. 10–11 och 13–13:30”, fler slås ihop till första–sista. Klockslaget kan saknas fast tiden finns (t.ex. sol på mindre än halva nedfarten).
  - **Avrundning** (5 dec 2026): `sunSpan` avrundar först varje period, men aldrig utanför fönstret (`SUN.win`; förut kunde det stå ”till 16:30” när liftarna stänger 16:15), och slår sedan ihop perioder som möts eller överlappar (förut kunde det bli ”kl. 12:45–13:15 och 13–13:30”). Först därefter blir fler än två perioder första–sista. 20 000 slumpade fall: inga överlapp kvar, 10 % fick ändrad text (ihopslagna eller två perioder i stället för ett för brett spann).
  - **Liftar** (alla typer sedan 5 dec 2026, förut bara stolliftar): bara skugga från fjällen och moln räknas. ”I ansiktet” betyder att solen står inom ±60° från färdriktningen uppåt, där man kan sola på väg upp. Raden blir ”☀ Sol i ansiktet kl. 11–13”, ”☀ Sol kl. 9–16:30, i ansiktet 11–16:30” eller ”Ingen sol: …”. Stolliftarna ligger lågt (650–1340 m) och är i skugga mitt i vintern. De får sol från februari, Roniheisen först.
  - En sammanfattning överst visar de soligaste nedfarterna med klockslag, eller förklarar varför dagen är solfri: solen är under horisonten, skyms av fjällen eller döljs av moln. Den räknar bara öppna nedfarter (när backen är stängd: öppna enligt senaste rapporten). Knappen ”Visa för alla nedfarter” byter till alla, och valet sparas (`hs-sunall`). Finns ingen öppen nedfart räknas alla och knappen döljs. Knappen ”Soligast först” sorterar listan.

## Designbeslut

- **Ljus skandinavisk palett** (CSS-variabler med `light-dark()`). Varje par är kontrollerat mot WCAG AA:
  - snövit bakgrund `#F7F6F2`, rubrikyta i fjällhimmel `#E4EEF3`, skiffertext `#1F2D38`;
  - fjordblå knapp `#3B6E8F`, falurött `#A23B2E` som accent, grangrönt `#2F6B4F` för Öppen.
- **Pistfärgerna** följer norsk standard men är dämpade: grön `#2E8B57`, blå `#2F6DB5`, röd `#C8372D`, svart `#1F2D38`. Park är ockra `#B7862B`.
- **Liftar** visas som grå ring, alltså skiljer formen och inte färgen.
- **Ingen egen pistkarta.** Officiella bilder får inte bäddas in, och en egen skiss vilseledde. Sidan länkar till SkiStars karta och SkiStars webbkameror (`…/weather-and-slopes/webcams-hemsedal/`).
- Snödjupet visas bara en gång på mobilens första skärm, i rubriken.
- **Snödjup i ord** (bara dator, i rubrikytan, ersatte snömätstaven 4 dec 2026): en dom (”Tunt snötäcke”), en nivåstapel 0–150 cm med zonerna Tunt <30, Okej 30–60, Bra 60–100 och Rikligt ≥100 cm, och en trendrad (”Oförändrat sedan 30 nov.” eller ”Upp 14 cm sedan 21 jan.”, mot mätningen för en vecka sedan). Gränserna är egna tumregler, inte SkiStars. Staven togs bort: den upprepade bara talet, 12 cm blev en stump på 0–150-skalan och vit snö på ljusblått syntes dåligt.
- **Snödjup över säsongen** är en linje på en tidsaxel från säsongsstart till stängning. I år (SkiStar, heldragen) och förra säsongen (Freeride.se, streckad, flyttad ett år framåt) ligger på samma säsongsdatum, med en markering för i dag. Raden ovanför ger domen och trenden även på mobil. Fotnoten säger när det saknas fjolårsdata för dagens datum. Gör inget jämförelsetal (”X cm mer än i fjol”) förrän det finns fjolårsdata från SkiStar själv, alltså från `history` nästa säsong.
- Hårt mellanslag (` `) mellan tal och enhet, riktiga minustecken i temperaturer, ordet ”nedfarter” överallt.
- Systemtypsnitt, inga externa typsnitt. Svårighetsgraden finns som skärmläsartext. Klickytor är minst 44 px.

## Arbetssätt för Claude-sessioner

- Sessionen kan pusha till repot men kan inte skapa repon, slå på Pages, använda GraphQL eller ta bort grenar (403). Skapa grenar bara när användaren ber om det (se Testversioner); användaren tar bort dem.
- Starta workflowen via REST:
  `gh api repos/johronski/hemsedal-snow/actions/workflows/update-data.yml/dispatches -X POST -f ref=main`
- Se körningar: `gh api repos/johronski/hemsedal-snow/actions/runs --jq '.workflow_runs[:5][]|[.event,.status,.conclusion,.created_at]|@tsv'`
- Sessionens nätverk når inte SkiStar, Open-Meteo eller github.io. Testa skraparen genom att köra workflowen och läsa loggen (`gh run view <id> -R johronski/hemsedal-snow --log`).
- **Testa alla orterna** (`?ort=tanndalen`, `?ort=klappen`, `?ort=trysil`, `?ort=contamines`). Tänndalens tider att prova: helgvardag i förhandssäsongen (15 dec), morgonåkning (tors 31 dec 08:00) och kvällsåkning (fre 12 feb 19:30).
- **Testa sidan lokalt** med `python3 -m http.server 8765` och Playwright (Chromium finns i `/opt/pw-browsers`):
  - mobil 390 px och dator, ljust och mörkt läge;
  - simulera tider med `page.clock.set_fixed_time(...)`: öppet, stängt, före säsongen, julafton, tidig åkning och non-stop;
  - kontrollera att `scrollWidth` är 390 på mobil och att det inte finns några skriptfel.
- Efter ändring i `index.html`: kör `python3 scripts/embed_fallback.py` innan commit.
- **Vid städning eller omskrivning utan avsedd ändring**: spara först DOM-ögonblicksbilder (`document.body.innerHTML` utan script-taggar) för många tider (öppet, stängt, före säsongen, julafton, tidig åkning, non-stop, kvällsåkning, efter säsongen), båda bredderna och några klick (Bara öppna, sök, svårighetsgrad, Soligast först, Visa stängda). Servera en fast kopia av `data.json` och stoppa anropen till Open-Meteo och GitHub, så blir bilderna identiska mellan körningar. Jämför efteråt, och jämför skärmdumpar pixel för pixel mot den gamla versionen.
- Workflowen committar `data.json` varje gång datan ändras. Hämta därför alltid (`git pull`) före ändringar.

## Testversioner (6 dec 2026)

- **Grenar**: nya funktioner som användaren vill se innan vännerna gör det byggs på en egen gren (användarens beslut 6 dec 2026, efter ett kort försök med en `/beta/`-mapp på main). Pages publicerar bara main, så grenen syns inte på nätet: visa skärmdumpar. Sessionen kan inte ta bort grenar (403), så användaren tar bort dem på GitHub efter sammanslagning. Grenar som finns: `morgonkoll` (väder på toppen, föret, lavinlänkar).
- **Sammanslagning**: workflowen committar `index.html` (reservdatan) på main varje timme, så grenens `index.html` krockar på raden `<script … id="fallback">`. Ta mains version av den raden, eller kör `embed_fallback.py` efter sammanslagningen.
- **sw.js v6**: förut sparades varje navigering som `'./'`, så en annan sida under `/hemsedal-snow/` (t.ex. en `/beta/`-mapp) kunde visas utan täckning i stället för startsidan. Nu sparas bara startsidan (`/hemsedal-snow/`, `index.html`, med `?ort=`) som `'./'`, allt annat under sin sökväg, och allt under `/beta/` går förbi (ligger kvar, ofarligt). Kontrollerat med riktig service worker under `/hemsedal-snow/`: gamla sw.js visade felet, efter uppdatering till v6 rensades v5, `/beta/` hamnade aldrig i cachen, och startsidan, `?ort=trysil` och `index.html` visade den skarpa sidan utan nät.

## Väder på toppen, föret och lavinlänkar (gren `morgonkoll`, 6 dec 2026, inte sammanslagen)

- **Användarens önskemål**: det en skidåkare vill veta på morgonen och under dagen. Största luckorna var väder timme för timme och föret.
- **Två rutor** (användarens önskemål 6 dec): `#today` med rubrik, mening och föret, och `#hrsbox` med timtabellen (”Timme för timme i morgon”/”… resten av dagen”; längre rubrik bröts mitt i klockslaget på 390 px). De visas och döljs tillsammans.
- **Kortet** (`#today`, under faktarutorna): rubrik efter solens fönster (`SUN.win`/`SUN.label`: ”Väder på toppen i dag, kl. 9–15:30”, ”… resten av dagen (till kl. 15:30)”, ”… i morgon”). En mening med temperatur, vind i ord (SMHI:s skala på medelvind; byar om minst 10 m/s), himmel (samma 30/70 %-gränser som prognosen), snöfall/regn och ”Känns som” (om minst 4° kallare). Tabell per timme: temperatur, vind, byar, himmel (🌨️/🌧️ vid minst 0,2 per timme), och raderna ”Snö cm” och ”Regn mm” med en decimal när något faller under fönstret (de två ikonerna går knappt att skilja i 14 px). Mängder i meningen (användarens önskemål 6 dec: snö i cm, regn i mm): ”ca 6 cm snö”, ”under 1 cm snö” (användarens val), ”ca 3 mm regn”; inför åkdagen först ”Före öppning väntas ca 7 cm snö.” (från nu, högst 18 h före första åktimmen). Snö i cm är Open-Meteos omräkning av nederbörd med ett fast förhållande, så verkligt djup varierar med snötypen; därav ”ca”. Döljs om timvärden saknas för fönstret (t.ex. åkdagen är mer än tre dagar bort, eller anropet misslyckas).
- **Data**: eget anrop till Open-Meteo (`dayUrl`: ortens prognosadress utan `daily`, med `hourly=temperature_2m,apparent_temperature,wind_speed_10m,wind_gusts_10m,cloud_cover,snowfall,rain`, `past_days=3`, `forecast_days=3`), i samma takt som `loadMeteo`. Bara i webbläsaren, inget i `data.json`. Höjden är ortens topphöjd.
- **Föret** (`foret()`), egen tumregel i den här ordningen: nysnö minst 5 cm senaste dygnet (modellen eller ortens `new24` om den mätts samma dag) → ”Nysnö …”; plusgrader under åkdagen → ”Hårt på morgonen, mjukare …” om natten före var under 0 (lägsta de sex timmarna före öppning), annars ”Blött och tungt”; plusgrader eller regn de senaste tre dygnen följt av minst −1° → ”Troligen hårt och isigt: regn/plusgrader i går, sedan frost.”; utan frost efteråt → ”Mjukt eller fuktigt …”; högst −12° → ”Kallt och torrt …”; annars ”Vanligt vinterföre …”. ”I går” osv. räknas från dagen man läser, inte åkdagen; framtida tider blir ”i kväll”/”senare i dag”/”i natt”. Fotnoten säger att det är en uppskattning och inget om pistning.
- **Lavinlänkar** (`#aval`, under säsongen): Hemsedal → Varsom (region Hallingdal), Tänndalen → Lavinprognoser (västra Härjedalsfjällen), Les Contamines → Météo-Frances bulletin för Mont Blanc-massivet via chamonix.com. Att Les Contamines hör till Mont Blanc-massivet bekräftades 6 dec 2026: användaren öppnade Météo-Frances lavinbulletin från ortens sida på meteofrance.com och fick ”MASSIF : Mont-Blanc”. Den öppnas där som en tillfällig `blob:`-PDF som inte går att länka till, så länken går fortsatt till chamonix.com, som visar samma bulletin. Bulletinen har också ett avsnitt om snökvaliteten per höjd och väderstreck (”Qualité de la neige”), skrivet av Météo-France. Länkarna går till översiktssidor, eftersom adresser per region inte gick att bekräfta. Kläppen och Trysil saknar regional prognos.
- **Kontroll**: 160 lägen per version (5 orter, 8 tider, 390/1280 px, app/webbläsare), med och utan påhittade Open-Meteo-svar: DOM utanför `#today`/`#aval` identisk med main, inga skriptfel, scrollWidth = bredden. Scenarier provade: kallt och blåsigt, regn och sedan frost, vårväder, nysnö, regn i kväll inför morgondagen. På 390 px får 7 timmar plats; längre dagar rullar inom tabellen.

## Nedfartsnummer i Hemsedal och länk till pistkartan (5 dec 2026)

- **Nummer**: `update_hemsedal_numbers()` i `update_data.py` läser SkiStars pistkartmodul `Lpv/PistMap?lang=en&area=hemsedal` med samma `parse_lpv()` som Trysil och sparar `data.json` `slopeNr` = {namn: nummer}, bara för namn i `slopes`. Första körningen: 47 av 47. Modulen har fem nedfarter som väder-sidan saknar (Broadway, High Line, Sentrumsstien, Silverstone, The Rock); de tas inte med. Numren är inte unika (1 Trolløypa och 1 Broadway), så de används bara för visning. Påverkar inte exit-koden (`sourcesOk` får `skistar-numbers`).
- **Sidan**: `slopeName(n)` ger ”1 Trolløypa” i listan, i solsammanfattningen och i sökningen (sök ”11” hittar 11 Turistløypa). Statusen och solen slås fortfarande upp på namnet utan nummer.
- **Pistkartan**: varje nedfart (alla orter) är en länk till ortens pistkarta (`MAPS`) i ny flik. Länken täcker hela raden (`.pl::after`). Liftarna länkar också dit sedan 6 dec 2026 (användarens önskemål), med typen inom länken. Skärmläsare hör ”…, öppnar pistkartan”. SkiStars karta har ingen adress per nedfart, så länken går till kartsidan.
- **Kontroll**: med testdatan (utan `slopeNr`) var alla 1 445 lägen identiska med baslinjen när länken togs bort ur DOM.

## Varför solprognos saknas (5 dec 2026)

- Användarens önskemål: en rad utan solprognos ska säga varför.
- **Rader utan beräkning** (`noSun()` i `renderLists`): nedfart eller lift utan terrängdata → ”Ingen solprognos: saknas i OpenStreetMap”. (Fram till sent 5 dec fick andra lifttyper än stollift ”görs bara för stolliftar”; nu räknas alla typer, se nedan.)
- **”Ingen sol” med orsak** (`noSunWhy()`): ”Ingen sol: solen är under horisonten”, ”… skugga från fjällen” (`geo` under 5 %), ”… molnigt” eller ”… bara en kort stund” (nedfarter: `v` minst 5 % men under 5 minuter). Liftarna har också `geo` (andel kvartar i sol utan moln).
- **Ingen åkdag inom 14 dagar** (efter säsongen): sammanfattningen säger ”Ingen solprognos: ingen åkdag de närmaste två veckorna.” och raderna får ingen solrad. Innan terrängdatan har laddats visas inget.
- Noten under listorna: ”… som finns i OpenStreetMap. Övriga visar varför de saknar solprognos.”
- **Kontroll**: 1 780 lägen (rättad klocka, se Erfarenheter) var identiska med den städade versionen när de nya texterna och länkarna normaliserades bort.

## Sol för alla lifttyper (5 dec 2026, kväll)

- Användarens önskemål: solprognos för alla lifttyper, inte bara stolliftar.
- `build_terrain.py` tar med alla liftar i `data.json`. Typen måste stämma med OSM:s `aerialway` (`OSM_TYPES`: Stollift → chair_lift/mixed_lift, Gondol → gondola/mixed_lift/cable_car, Ankar-/Knapp-/Släp-/Replift → drag_lift, t-bar, j-bar, platter, rope_tow, Rullband → magic_carpet). Namn utan typ kan krocka (TC/TK du Signal), så `want_lift` har en lista per namn och typen väljer. Ögonhöjd 8 m i stol och kabin, 1,7 m stående (`LIFT_EYE`, `LIFT_EYE_GROUND`). Stationer och master (andra `aerialway`) räknas inte.
- **Matchat 5 dec**: Hemsedal 17 av 22 (saknas Valle 1, Valle 2, Totteskogheisen, Fjellnest 1 och 2), Tänndalen 11 av 18 (saknas L5 Parkliften, L9 Fäbodknappen, R2, R3, S1–S3), Trysil 29 av 40 (bl.a. Hygglo 2, Eventyr 2, Stormyra 2 och flera rullband: OSM har ”Stormyra II” och ”Hyggloheisene”, som prefixmatchningen ger den redan matchade liften), Kläppen 18 av 22 (Beckasin och Falken Norr/Syd), Les Contamines 21 av 25 (TC de la Gorge, TC de Montjoie Lay, TK Pierre Blanche, TK du Plan). Loggraden ”typen stämmer inte … eller redan matchad” gäller oftast en andra OSM-väg för samma lift.
- Sidan räknar alla liftar i `T.lifts` på samma sätt: skugga från fjällen och moln, och ”i ansiktet” när solen står inom ±60° från färdriktningen uppåt (gäller även i släplift, man står vänd uppför). Liftar som saknas i OSM får ”Ingen solprognos: saknas i OpenStreetMap”.

## Städning 5 dec 2026

- **index.html**: `O.sun` → `O.full`. Hjälpfunktioner i stället för upprepningar: `meteoUrl(lat, lon, höjd)` (prognosadressen), `mapCard()` och `sources()` (pistkartekort och källor för Kläppen, Trysil och Les Contamines), `sunRow()` (solraden i listorna), `meteoDue()` och `add()` i `sunWindow` för båda listorna. CSS: `html[data-ort]:not([data-ort=hemsedal])` i stället för fyra uppräknade orter. Utdaterade kommentarer rättade.
- **update_data.py**: `meteo_url()`, `meteo_into()` för alla fem orterna (även Hemsedal och Tänndalen), `add_history()`, `today()`, en gemensam `DIFF` (SkiStar och Kläppen), `ORTER` och en slinga i `main()` för `sourcesOk`/`fetched`. Tänndalens konstanter ligger nu vid Tänndalens funktioner, `KL_TYPES` vid Kläppens. Loggraden för en misslyckad prognos heter nu ”Prognosen för <ort> misslyckades”.
- **Andra omgången** (samma kväll): `viewBase()` och `liftStatus()` för de gemensamma delarna i `viewT`/`viewS`, noten under listorna byggd steg för steg, enklare `alt()`. `build_terrain.py`: `osm_name()`, `prefix_match()`, oanvänd numpy-import borttagen. Workflowsteget heter ”Hämta data för alla orter”. Samma 1 445 lägen och 60 skärmdumpar identiska. `build_terrain.py` kontrollerades med påhittad OSM och höjdmodell (falsk `rasterio`) för alla fem orterna: samma logg och terrängfiler före och efter.
- **Kontroll**: 1 445 DOM-ögonblicksbilder (5 orter, 17 tider, 2 bredder, klick och alla ortbyten) och 60 skärmdumpar (ljust/mörkt) var identiska före och efter, och baslinjen gav samma resultat två gånger. `update_data.py` gav samma data.json som före städningen med påhittade svar (Open-Meteo, SLAO, Trysils snödjup) och utan nät. `build_terrain.py` ändrades inte (kräver rasterio och nät).

## Terrängdata (terrain.json)

Tänndalens terrängdata (`terrain-tanndalen.json`) beskrivs under Tänndalen ovan.

- 41 av 47 nedfarter finns i OSM. Valleløypa 1, Valleløypa 2, Panoramaløypa och parkerna saknas. De visas utan solvärde.
- Sex punkter per nedfart. Lutning och väderstreck räknas över ±90 m, och horisonten går ut till 10 km med jordkrökning.
- De flesta nedfarterna är nordvända. Mitt i vintern når solen (högst cirka 7° över horisonten) knappt backarna, och då ligger alla i skugga. Solløypa och Hjemveien är undantag.
- Alla fem stolliftar matchade i OSM (4 dec 2026). Hollvin Express, Tindenheisen och Lodge Express går upp mot söder, Roniheisen och Skarsnuten mot väst-nordväst.
- Bygg om bara om nedfarter eller liftar tillkommer eller byter namn. Kör workflowen ”Bygg terrängdata” och läs loggen, där syns matchade och saknade namn.

## Erfarenheter

- **GitHubs schema startade aldrig** (4 dec 2026), bara manuella körningar gick. Det hjälpte inte att byta minut (17 → 23), och inte heller att användaren själv ändrade filen på github.com (→ 29). Därför används en extern väckarklocka (cron-job.org) som startar `workflow_dispatch` varje timme. Den använder en fintrimmad åtkomstnyckel med bara Actions: Read and write för det här repot. Nyckeln går ut: förnya den och byt den i cron-job.org. Schemat i filen får ligga kvar som reserv. Väckarklockan bekräftades fungera 4 dec 2026 kl. 19:36: svaret var 204, körningen lyckades och både SkiStar och Open-Meteo lästes. Felsök i cron-job.org: 401/403 betyder fel eller utgången nyckel, 422 betyder fel adress eller body.
- `[hidden]` slås ut av egna `display`-regler. Därför finns `[hidden]{display:none!important}`.
- Klassnamn kan krocka mellan sektioner, som när `.now` användes både i rubriken och i säsongsraderna. Välj unika namn.
- SkiStar verkar mäta snön en gång på morgonen. Varningen bygger därför på när vi senast kontrollerade, inte på mättiden.
- En lyckad körning betydde tidigare inte att SkiStar lästes. Därav exit-koden och den misslyckade körningen.
- Overpass svarar ofta 502/504/429. Skriptet provar flera speglar.
- Open-Meteos höjd-API räknar varje koordinat som ett anrop och stoppar efter cirka 1 000 punkter (429). Höjdmodellen läses därför direkt som GeoTIFF från AWS.
- Formuleringar om sol ska säga hur länge det är sol (”Sol i backarna resten av dagen (till kl. 15:30)”). Skriv inte ”Sol till …”, som kan läsas som tid tills solen kommer.
- Ockra (`#B7862B`) duger för ikoner men inte för text. Soltexten använder `#7A5A12`.
- Freeride.se och SkiStar mäter olika: 4 dec 2026 visade Freeride (via Fnugg) 60 cm när SkiStar visade 12 cm. `lastSeason` från Freeride går därför bara att jämföra ungefär med SkiStars värden, och den har inga mätningar före 22 dec. Freeride hade samma värde (84 cm) varje dag 22 dec–1 jan, så siffran uppdaterades troligen sällan.
- Gamla stapeldiagrammets axel låg 13 px fel, eftersom kolumnbredder i `em` räknades med olika teckenstorlek i rader och axel. Undvik `em` för kolumner som ska linjera mellan element med olika teckenstorlek.
- Ett hårt mellanslag skrivet direkt i koden kan bli ett vanligt mellanslag när filen skrivs om. Skriptet använder därför `'\u00a0'` (konstanten `NB`).
- **Playwrights `clock.set_fixed_time` tolkar ett tal som sekunder** (Python). Millisekunder gav år ~59 000: alla tider blev samma läge utanför säsongen utan solrader, så jämförelserna 5 dec testade först bara det. Skicka ett `datetime` med tidszon. Efter rättningen gav 1 780 lägen (1 225 med solrader) samma DOM före och efter städningen.
- `--last` mörkades (`#6E8FA5` / `#7FA3BC`) så att den streckade linjen klarar 3:1 mot bakgrunden.

## Kvar att göra / idéer

- Gruppera öppna nedfarter efter område eller lift. Det kräver en egen tabell från nedfart till område, eftersom SkiStars statussida inte grupperar dem.

- Förnya GitHub-nyckeln för cron-job.org innan den går ut (1 år).
- Uppdatera `HOURS` och `season` inför 2027/28, och `HOURS_T`/`HOURS_K`/`HOURS_TR`/`HOURS_C` och `ORTS.<ort>.season` för Tänndalen, Kläppen, Trysil och Les Contamines.
- Tänndalen: säsongsgraf (bara SLAO:s historik från 4 dec 2026). Fler nedfarter med sol kräver att de ritas in i OpenStreetMap.
- Grenarna `probe-tanndalen` och `probe-pistkarta` ska tas bort på GitHub (sessionen får 403 vid borttagning).
