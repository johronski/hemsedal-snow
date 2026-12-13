# Snö- och solläget (hemsedal-snow): bygge, beslut och erfarenheter

Hobbyprojekt. Sidan visar vänner vad som är öppet, hur mycket snö det är och var solen ligger i åtta skidorter: Hemsedal, Tänndalen (enklare vy), Kläppen, Trysil och Les Contamines (alla 5 dec 2026), Niseko (9 dec), Furano (10 dec) och Åre (12 dec 2026). Ordningen står i `orter.json`, inställningarna per ort i `orter/<id>.jsonc` och fakta per ort i `docs/orter/<id>.md`.

- Publik sida: https://johronski.github.io/hemsedal-snow/ (GitHub Pages från `main` / rot). Vänner har installerat den som app, så en trasig commit på main når alla direkt.
- Repo: github.com/johronski/hemsedal-snow (publikt).
- Språk: svensk text på sidan, i commits och i kommentarer.

Innehåll: 1 Arbetssätt · 2 Filer · 3 Skrapan och workflowen · 4 Sidan (gemensamt) · 5 Orterna och hur man lägger till en ort · 6 Designbeslut · 7 Erfarenheter · 8 Kvar att göra.

## 1. Arbetssätt för Claude-sessioner

### Regler

- **Utvecklingspaus 7–13 dec 2026** (användarens beslut 6 dec kväll): gör inga ändringar i repot om inte användaren uttryckligen ber om det. Svara på frågor som vanligt.
- **Nya funktioner byggs på en gren** tills användaren godkänner (beslut 6 dec 2026, efter ett kort försök med en `/beta/`-mapp på main). Skapa grenar bara när användaren ber om det. Visa skärmdumpar och ge testlänk (se Git).
- **Hämta alltid (`git pull`) före ändringar**: workflowen committar `data.json` och `wxlog.json` på main varje timme (sedan 13 dec 2026 inte längre `index.html`: reservdatan är borttagen).
- **Efter ändring i `index.html`**: sätt `VERSION` (”ÅÅÅÅ-MM-DD hh:mm”, tid för ändringen) högst upp i skriptet. Sidfoten visar ”Sidans version: 8 dec 2026 kl. 19:30 · main” (`#ver`); via raw.githack står ”gren <namn>”, och raden överst (`#fetchbar`) får ”· Testversion: <gren>” (`BRANCH` läses ur adressen). Syfte (användaren 8 dec): se om det är cachen eller koden som laggar.
- **Efter ändring i `orter/` eller `orter.json`**: kör `python3 scripts/orter.py` (bäddar in inställningarna i sidan och skriver väljaren m.m.), och sätt `VERSION` om `index.html` ändrats. Testerna fångar en sida som inte är i takt med ortfilerna.
- Redigera inte `data.json` för hand.
- **Spara algoritmer som ger nytta** (användarens beslut 12 dec 2026): när en kontroll, beräkning eller arbetsgång skrivs i en session och troligen behövs igen (vid nästa ort, omskrivning eller säsong), spara den som skript i `scripts/` (verktyg) eller `tests/` (kontroller) med en docstring om när och hur den används, peka på den här i CLAUDE.md och kör den en gång innan commit. Spara inte engångsjobb (t.ex. omvandlingen till ortfilerna). Skriv inte ”skriptet sparades inte; skriv ett likadant”: spara det i stället.

### Behörighet och nät

- Sessionen kan pusha men kan inte skapa repon, slå på Pages, använda GraphQL eller ta bort grenar (403). Användaren tar bort grenar på GitHub.
- Sessionens shell når inte SkiStar, Open-Meteo, github.io eller skidorternas sidor; WebFetch fungerar ofta. **Testa skrapan genom att köra workflowen och läsa loggen.**
- Starta datahämtningen: `gh api repos/johronski/hemsedal-snow/actions/workflows/update-data.yml/dispatches -X POST -f ref=main`
- Bygg terräng: `gh api repos/johronski/hemsedal-snow/actions/workflows/build-terrain.yml/dispatches -X POST -f ref=main -f 'inputs[ort]=tanndalen'`
- Se körningar: `gh api repos/johronski/hemsedal-snow/actions/runs --jq '.workflow_runs[:5][]|[.event,.status,.conclusion,.created_at]|@tsv'`; logg: `gh run view <id> -R johronski/hemsedal-snow --log`.
- GitHubs API svarar ibland 500/504 på `dispatches` (10 dec 2026): försök igen efter 20 s och kontrollera med `actions/runs?branch=…` att inget startats dubbelt. Overpass kan svara fel från alla fyra speglarna samtidigt (502/504): kör `build-terrain.yml` igen efter några minuter.

### Git, grenar och testlänk

- **Klonen hämtar bara main** (10 dec 2026): `git fetch origin` uppdaterar inte grenarna, så `origin/<gren>` kan saknas. Hämta uttryckligen: `git fetch origin <gren>:refs/remotes/origin/<gren>`.
- **Sammanslagning**: `git merge --no-ff --no-commit origin/<gren>`, behåll mains `data.json`/`wxlog.json`. (Före 13 dec 2026 krockade reservdataraden i `index.html` nästan alltid; den finns inte längre.) Använd `git pull --no-rebase` före push (en rebase plattade en gång ut en sammanslagning).
- **Testlänk** (användarens förslag 8 dec 2026): `https://raw.githack.com/johronski/hemsedal-snow/<gren>/index.html` (lägg till `?ort=…`). Grenens filer (även `data.json` och terrängfilerna) serveras; Open-Meteo hämtas direkt. Ge länken när grenen är pushad och nämn begränsningarna: grenens `data.json` uppdateras inte av workflowen (hämta in main med `git merge main` för färsk data); ”Senast hämtat” kan ändå se färskt ut (räknar mains körning via GitHubs API); en ny push syns efter några minuter (cache); egen webbplats (egna sparade val); installera inte som app; extern gratistjänst för utveckling.
- **Sond på en gren** (Kläppen 9 dec, Furano 10 dec 2026): ändra `update-data.yml` på grenen så att den bara kör ett utskriftsskript (`permissions: contents: read`, committar inget), starta med `ref=<gren>` och läs loggen. Workflowen läses från grenen; cron-job.org startar bara main. En vanlig körning med `ref=<gren>` committar på grenen. Återställ workflowen med `git checkout origin/main -- .github/workflows/update-data.yml`.
- **Artefakter går inte att hämta** (`gh run download` når inte blob.core.windows.net): skriv ut hela filer i loggen, `tar czf - out | base64 -w 2000` mellan markörer (en rad med hela filen försvinner ur loggen), och plocka ut med `awk '/Z B64START\r?$/…'` (matcha inte den ekade kommandoraden) + `base64 -d`.

### Testa sidan

- **Testerna i repot** (12 dec 2026), kör båda före varje push: `python3 tests/test_skrapan.py` (tolkarna med påhittade utdrag, `main()` utan nät, larmet och `orter.py --check`; under en sekund) och `PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers python3 tests/test_sidan.py` (synlig text för alla orter vid tre tider och två bredder mot `tests/snapshots/`, plus skriptfel och bredd; ca 35 s). En avsedd ändring på sidan ger skillnader: granska dem och kör `--update` (bara vissa orter: ange deras `id`). Fixturen `tests/fixtures/data.json` är `data.json` från 12 dec 2026 kl. 15:41; byt den bara med avsikt, eftersom alla bilder då ändras. `test_sidan.py` kontrollerar också att sidans anrop till Open-Meteo (prognos, toppen, dalen) har samma parametrar som skrapans (`meteo_for`, `wx_url`, `wx_levels`); avsiktliga skillnader (`past_days`, `forecast_days`) undantas. Det hittade 13 dec 2026 att `dal` i ortfilerna för Tänndalen och Furano inte följt med när terrängen kompletterades 12 dec. Testerna ersätter inte en DOM-jämförelse vid större omskrivningar (nedan, `tests/jamfor_dom.py`).
- **Utan nät** (13 dec 2026): `PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers python3 tests/test_utan_nat.py` (ca 40 s) kör sidan med riktig service worker: med nät, långsamt nät (data.json dröjer 12 s), fel från servern, utan nät och nätet tillbaka, och kontrollerar raden överst och att listorna ritas. Kör när `sw.js` eller laddningen (avsnitt 11 i `index.html`) ändras.
- **Lokalt**: `python3 -m http.server 18765` (8765/8766 gick inte att binda 10 dec: ”Address already in use” utan lyssnare) och Playwright med Chromium i `/opt/pw-browsers`, `timezone_id` Europe/Stockholm och `service_workers='block'`.
- **Tid**: `page.clock.set_fixed_time(...)` med ett `datetime` med tidszon. Ett tal tolkas som **sekunder** (Python): millisekunder gav år ~59 000, och jämförelserna 5 dec testade först bara läget utanför säsongen.
- **Mocka** Open-Meteo (påhittade svar i ortens tidszon, med `past_days`/`forecast_days`) och GitHub i `page.route`. Hanteraren får (route, request): använd en closure, inte `lambda r, t=t: …` (requesten skriver över t). `tests/test_sidan.py` visar hur (fast klocka, påhittad Open-Meteo och GitHub).
- **Täckning**: alla orter (`?ort=hemsedal|tanndalen|are|klappen|trysil|contamines|niseko|furano`), 390 px och dator, ljust och mörkt, och 360 px vid ändringar i rubriken eller väljaren. Kontrollera skriptfel och att `scrollWidth` = bredden.
- **Tider**: öppet, stängt, före säsongen, julafton, tidig åkning, non-stop, kvällsåkning, efter säsongen. Bra exempel: Hemsedal fre 11 dec 18:30 (kvällsåkning); Tänndalen 15 dec (stängd vardag i förhandssäsongen), tors 31 dec 08:00 (morgonåkning), fre 12 feb 19:30 (kvällsåkning); Kläppen 12 dec 16:45 (förlängd åkning); Trysil 17 feb 07:30 (Corduroy), mån 4 jan 18:00 (kvällsåkning till 19), 16 feb 11:00 (sol per område); Furano se `docs/orter/furano.md`.
- **Jämför DOM mot förra versionen**: `PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers python3 tests/jamfor_dom.py [ref]` (12 dec 2026; standard `origin/main`) jämför hela DOM:en och titeln för alla orter, tre tider, 390 och 1280 px och två ortbyten (50 fall, ca 1 min) mot en tillfällig worktree av ref. Klick (sök, filter, Soligast först, Visa stängda) och skärmdumpar pixel för pixel får skrivas till vid behov. Bakgrund: med samma `data.json` (`document.body.innerHTML` utan script-taggar): många tider, båda bredderna och klick (Bara öppna, sök, svårighetsgrad, Soligast först, Visa stängda, ortbyten). Vid städning utan avsedd ändring jämförs även skärmdumpar pixel för pixel. Ortbyte ska ge samma DOM och titel som en färsk sida; kända ofarliga undantag är tomma `class=""`, klassordning och dolda rester.
- **Skripten utan nät**: `update_data.py` kan köras med påhittade svar (Open-Meteo, SLAO, Trysils snödjup) och jämföras mot förra `data.json`; `build_terrain.py` med påhittad OSM och höjdmodell (falsk `rasterio`) och jämförelse av logg och terrängfiler (städningen 5 dec).
- Testa inte i överkant (användarens önskemål 10 dec 2026).
- **Pistkartor 2026/27** (från användaren 12 dec 2026): Kläppen, Hemsedal, Trysil, Åre, Duved, Björnen och Niseko United som webp i användarens Google Drive, mappen ”Snö- och solläget – pistkartor 2026-27” (sök på titeln med Drive-anslutningen; mapp-id `18XjXFqewEgwzkxvhbhA6ETO2BMXbQe2h`). Läggs inte i repot (officiella bilder, publikt repo). Används för att kontrollera terräng, områden och upplysta nedfarter (gula stjärnor eller gulkantade nattpister). Sedan 12 dec också `tanndalen-2026-27.pdf` och `les-contamines-trolig-2021-22.jpg` (troligen 2021/22, 1200 px). Kartorna hämtas med Drive-anslutningens `download_file_content`: bilden visas och sparas som fil.
- **PDF från användaren** (pistkartor): pypdf/pdftoppm saknar japanska typsnitt här; PyMuPDF (`pip install pymupdf`) renderar och ger ord med läge.

## 2. Filer

| Fil | Vad |
|---|---|
| `index.html` | Hela sidan: HTML, CSS och JS. Ritar först med förra besökets `data.json` ur service workerns cache och hämtar sedan en ny (avsnitt 4, Hämtning). Skriptet är indelat i numrerade avsnitt (inställningar, tillstånd, tid, öppettider, nedräkning, sol, snödjup, `renderTop`, `renderLists`, laddning) med en översikt överst. |
| `data.json` | Data som skrapan skriver (fälten står per ort i `docs/orter/<ort>.md`). |
| `wxlog.json` | Väderlogg (avsnitt 3). Sidan läser den inte. |
| `scripts/update_data.py` | Skrapan (avsnitt 3). Bara standardbiblioteket. |
| `terrain.json` (Hemsedal), `terrain-<ort>.json` (tanndalen, klappen, trysil, contamines, niseko, furano, are) | Statisk terrängdata per nedfart: punkter med lutning (`s`), väderstreck nedför (`a`, 0 = norr) och horisontprofil (`h`, var 10:e grad, tiondels grader). Under `lifts` alla lifttyper: färdriktning uppåt (`up`, 0 = norr) och punkter med horisont från ögonhöjd. |
| `scripts/build_terrain.py` | Engångsskript (numpy + rasterio) som bygger terrängfilerna (avsnitt 4, Terrängdata). Argument: ortens namn (standard `hemsedal`), inställningar i `terrang` i `orter/<id>.jsonc`. |
| `orter/<id>.jsonc` | En fil per ort (JSON med //-kommentarer): namn, tidszon, prognos- och dalpunkt, solens mittpunkt, sidans inställningar (`sida`), pistkarta och kameror, källor, lavinprognos, öppettider, Tänndalens nedfarter och terrängbyggets inställningar (`terrang`). Delarna förklaras i `scripts/orter_cfg.py`; kommentarerna bär källor och beslut. |
| `scripts/orter_cfg.py` | Läser ortfilerna (tar bort kommentarerna) för skrapan, `build_terrain.py`, `check_sources.py`, `orter.py` och testerna. |
| `orter.json`, `scripts/orter.py` | Orternas ordning i väljaren. `orter.py` bäddar in ortfilerna i `index.html` (`<script type="application/json" id="orter">`, utan kommentarer och terrängbygge), skriver väljaren, `description`/`og:description`, ortlistan i `manifest.webmanifest` och README och terrängfilerna i `sw.js` (höjer `CACHE`), och kontrollerar ortfilerna och det som fortfarande är kod per ort; `--check` ändrar inget. |
| `scripts/check_sources.py` | Larmet (avsnitt 3). |
| `scripts/foretkoll.py` | Räknar om föret dag för dag ur `wxlog.json` med sidans `foret()`, och jämför med en annan version (avsnitt 4, Föret). |
| `scripts/solkoll.py` | Solminuter med klart väder per nedfart, för att kontrollera bedömda lägen (avsnitt 4, Terrängdata). |
| `tests/` | `test_skrapan.py`, `test_sidan.py`, `fixtures/data.json` och `snapshots/`, `test_utan_nat.py` (riktig service worker utan nät) och `jamfor_dom.py` för DOM-jämförelse mot en annan version (avsnitt 1, Testa sidan). |
| `docs/orter/<ort>.md` | Fakta, källor och beslut per ort (avsnitt 5). |
| `manifest.webmanifest`, `sw.js`, `icons/` | PWA (avsnitt 4). |
| `scripts/make_icons.py` | Ritar ikonerna med Pillow (egen design: fjäll, sol och snö). Allt viktigt inom mittersta 80 %, så att ikonen tål rund beskärning. |
| `.github/workflows/update-data.yml` | Kör skrapan och committar `data.json` och `wxlog.json` om något ändrats (avsnitt 3). |
| `.github/workflows/build-terrain.yml` | Kör `build_terrain.py` manuellt för vald ort (indata `ort`) och committar terrängfilen. Workflowen heter ”Bygg terrängdata”. Läs loggen: där syns matchade och saknade namn. |

## 3. Skrapan och workflowen

### Schema

- cron-job.org startar `update-data.yml` (`workflow_dispatch`) varje timme vid minut 7. GitHubs eget schema (`29 * * * *`) startade aldrig 4 dec 2026, varken efter byte av minut (17 → 23) eller när användaren själv ändrade filen (→ 29); det ligger kvar som reserv och startade första gången 9 dec 02:57 svensk tid, så dubbla körningar per timme kan bli vanligare.
- cron-job.org använder en fintrimmad åtkomstnyckel med bara Actions: Read and write för repot. Den går ut efter ett år: förnya och byt i cron-job.org. Bekräftad 4 dec 2026 kl. 19:36 (svar 204). Felsökning: 401/403 = fel eller utgången nyckel, 422 = fel adress eller body.

### Regler

- Varje källa för sig: fallerar en behålls dess gamla värden.
- Filen skrivs bara när datan ändrats; tidsstämplarna räknas inte som ändring.
- **Exit-kod 2** = SkiStar (Hemsedal) gick inte att läsa. Workflowen committar ändå (t.ex. ny prognos) men markerar körningen som misslyckad, och sidan räknar bara lyckade körningar som färsk kontroll. Förut betydde en lyckad körning inte att SkiStar lästes. Övriga orter påverkar inte exit-koden.
- `sourcesOk` listar de källor som lästes; `fetched` och `forecastFetched` per ort.
- **Två körningar efter varandra krockar** (9 dec 2026): `concurrency: update-data` låter den andra vänta, men `actions/checkout` hämtar den commit som gällde när körningen startade, så pushen får ”rejected (fetch first)”. Därför `git pull --rebase -X theirs` före `git push` (användarens beslut 9 dec; i en rebase är ”theirs” körningens egna, nyare värden).
- Workflowen avgör ändring med `git diff --cached` (en ny fil syns inte i `git diff`). Steget heter ”Hämta data för alla orter”.
- **Open-Meteo från GitHub** (sedan minst 8 dec 2026 kl. 17): TLS-handskakningen stannar ibland (”The handshake operation timed out” efter 30 s, oftast Tänndalens prognos), annars svarar den på 0,2 s. `get()` gör tre försök à 10 s för `api.open-meteo.com` (inte vid HTTP-fel) och loggar ”Omförsök 2/3 …”.
- Gemensamma hjälpare: `meteo_url(…, tz)`, `meteo_into()`, `add_history()`, `today(tz)`, `DIFF` (SkiStar och Kläppen), `ORTER` och en slinga i `main()` för `sourcesOk`/`fetched`. Loggraden vid fel: ”Prognosen för <ort> misslyckades”. Varje orts konstanter ligger vid dess funktioner. Prognospunkt, tidszon, namn och terrängfil per ort läses ur ortfilerna (`CFG`, `meteo_for()`), så `ORTER`, `names` och `WX_*` räknas fram; källornas adresser och tolkarnas konstanter ligger kvar vid deras funktioner.

### Larm när en källa är nere (12 dec 2026)

- `update_data.py` sätter `failSince` (tid) på orten när huvudkällan i `oks` inte gick att läsa (Hemsedal: SkiStar, på toppnivå) och tar bort den när källan fungerar igen. Fältet ändras bara vid växling, så det ger inte en commit varje timme. Sidan läser det inte.
- Workflowen kör sedan `scripts/check_sources.py --issues` (`continue-on-error`, `permissions: issues: write`): nere minst 6 h (`ALERT_H`) → issue ”Källa nere: <Ort>” med länk till körningen; fungerar igen → kommentar och stängt. Ärendena känns igen på titeln. Ett issue ger mejl om användarens notiser för repot är påslagna.
- Skriptet använder REST-API:t (`gh api`), inte `gh issue`, som går via GraphQL. Utan `--issues` listar det bara orter som är nere (fungerar i sessionen).
- Bakgrund: Kläppens HTML ändrades 7 dec och gav 0 rader i två dygn.

### Väderlogg (`wxlog.json`, 6 dec 2026)

- **Varför**: validera föret i efterhand (fre–sön 4–6 dec ”stämde sådär”). Sidans timvärden hämtas bara i webbläsaren, och sessionen når inte Open-Meteo.
- **Tre höjder per ort** (användarens önskemål 6 dec kväll, efter en söndag som var mjuk nere men −3° på toppen): `topp` (sidans prognospunkt), `dal` (lägsta punkten på nedfarter och liftar i terrängfilen) och `mitt` (närmast mitt emellan), med egna koordinater (`wx_levels()`), så att Open-Meteo väljer en modellruta på rätt höjd (med bara annan `elevation` räknas i stort sett bara temperaturen om, och inversioner syns inte). Höjder: Hemsedal 1450/1039/634, Tänndalen 1000/880/759, Kläppen 600/481/359, Trysil 1100/758/416, Les Contamines 2000/1585/1161, Niseko 1150/709/275, Furano 1050/663/257, Åre 1300/…/396 m (mitt räknas ur terrängfilen).
- **`update_wxlog()`** körs först i `main()`, i egen try, och påverkar varken `data.json` eller exit-koden. Samma timvärden som sidans `dayUrl` (temperatur, upplevd temperatur, vind, byar, riktning, moln, snöfall, regn) med `past_days=3` (första gången `WX_BACKFILL` = 30 dygn) och `forecast_days=1` (sidan hämtar sju dygn bakåt för föret; loggen är ändå sammanhängande). Befintliga timmar skrivs över, så prognos blir efterhandsvärde.
- **Format**: `{"keys": [t,f,w,g,d,c,s,r], "orts": {ort: {höjd: {lat, lon, elev, "hours": {"2026-12-06T09:00": [...]}, "morning": {datum: {fetched, hours}}}}}}` (höjd = `topp`/`mitt`/`dal`; första versionen hade bara toppen direkt under orten och flyttas automatiskt). En timme per rad. `morning` = dagens prognos från första körningen kl. 07–10 i ortens tid (`WX_TZ`), för att jämföra prognos och utfall. Högst 400 dygn, ca 4 MB per säsong.
- **Räkna om föret**: `python3 scripts/foretkoll.py` (avsnitt 4, Föret). Ortens `new24` finns i `history`/git-historiken om det behövs.

## 4. Sidan (index.html), gemensamt för orterna

### Struktur

- **`ORTS`** byggs ur ortfilerna (12 dec 2026; `CFG` = den inbäddade `<script id="orter">`), liksom `MAPS`, `DAL`, `AVAL`/`AVAL_NO` och `SLOPES_T`. Fälten (sidans egna namn under `sida`): `tz`, `lat`/`lon` (solen), `terrain`, `season`, `st` (status per nedfart: listor med statusetiketter, ”Bara öppna” och tvåspaltig layout), `full` (Hemsedals fulla vy med säsongsgraf; hette `O.sun` före 5 dec), `areas`, `slopeArea`, `noData`, `jp`, `map`, `srcs2`.
- Terrängfilerna hämtas vid start till `TER`; `all()` sätter `T` för vald ort och gör `D` av `RAW`: Hemsedal `D = RAW`, Tänndalen `viewT(RAW)`, övriga `viewS(RAW)`, i samma form med status i `skistar.status`. Gemensamt: `viewBase()`, `liftStatus()`.
- Hemsedal-delar döljs med `html[data-ort]:not([data-ort=hemsedal])`. Element som inte gäller Hemsedal har klassen `t-only`; deras innehåll (pistkartekort och källor) byts med `alt()` till `O.map`/`O.srcs2`, så andra orter tillför inga nya element. Fasta texter som skiljer sig byts också med `alt()` och läggs tillbaka vid byte till Hemsedal.
- Hjälpare: `meteoUrl(lat, lon, höjd, tz)`, `mapCard()` (utan webbkameror blir rubriken ”Pistkarta”), `sources()`, `sunRow()`, `meteoDue()`.

### Väljare, titel och namn

- **Väljaren** `#ort` allra överst: länkar `?ort=…` i ordningen i `orter.json` (skrivs av `orter.py`): Hemsedal, Tänndalen, Åre, Kläppen, Trysil, Contamines, Niseko, Furano. Valet sparas (`hs-ort`) och läggs i adressen, så länken går att dela; adressen går före det sparade. Byte utan omladdning (`setOrt`, som också tömmer `sl-more`/`li-more` och Hemsedals dolda säsongsgraf och byter `FMT`). Under 440 px mindre länkar (padding 10 px, 14 px text); under 560 px tre per rad (3 + 3 + 2, `flex-basis` en tredjedel); från 561 px en rad, 561–720 px med 10 px sidmarginal (med åtta orter blev länkarna annars upp till 8 px för breda; 2 px kvar vid 561 px, som förut med sju).
- **Namnet** (användarens beslut 5 dec): appen heter ”Snö- och solläget” (`manifest.webmanifest` name/short_name, `apple-mobile-web-app-title`). Repot och adressen heter hemsedal-snow, rubriken på sidan är ortens namn. Installerade appar på iPhone behåller gamla namnet tills de läggs till igen; Android uppdaterar själv.
- **Titel och förhandsvisning** (10 dec): WhatsApp läser bara den fasta HTML:en, så den har `<title>Snö- och solläget</title>`, `description` och `og:`-taggar (titel, beskrivning med orterna, `icons/icon-512.png`). Skriptet sätter alltid ”Snö- och solläget: <Ort>” i fliken. Förhandsvisning per ort skulle kräva en sida per ort (förslag B, inte byggt). WhatsApp sparar förhandsvisningen per adress en tid.

### Tid

- Allt räknas i ortens tid (”väggtid”) via `Intl`, oavsett var besökaren är: `Europe/Oslo` (även Les Contamines, CET/CEST) och `Asia/Tokyo` (Niseko, Furano). `FMT` byts i `setOrt` (`fmtFor`), och Open-Meteo anropas med ortens `timezone`.
- `tzs()` lägger till ” japansk tid” efter klockslag i ortens tid (nedräkningens rad, dagens öppettider, mättiden, väderkortets rubrik, varningar). Svensk tid vid klockslagen läggs inte till (användarens beslut 8 dec).
- Kontrolltiden (”Senast hämtat”, ”Senast kontrollerat”, ”hämtat …”, prognosens ”Hämtat …”) visas i telefonens tid (`devWall`, `relDev`, `relC`).
- **Veckodag när datumen skiljer sig** (Niseko/Furano 00–08 japansk tid, alltså svensk kväll): ortens dagar skrivs med veckodag i stället för ”i dag”/”i morgon”/”i går” (`xday()`, `dname()`, `dayW()`, `rel(…, wd)`): öppettiderna (”Tor 10 dec 08:30–16:30 (japansk tid)”), nedräkningen, mättiden, varningen, solen, vädret, föret och prognostabellen (”tor 10/12”). Telefonens tider behåller i dag/i går.

### Öppettider och nedräkning

- Öppettiderna ligger i `oppettider` och säsongen i `sida.season` i `orter/<id>.jsonc` (formen förklaras i `index.html` avsnitt 1, källan i en kommentar i ortfilen). **Uppdatera alla inför varje säsong** (källor i `docs/orter/<ort>.md`).
- Pass med `x: true` (Nisekos och Furanos kvällsåkning) och `ext` (Kläppens och Åres förlängda åkning) räknas inte in i stängningen: `state()` hoppar över dem när pass kedjas, så nedräkningen går först till ordinarie stängning och sedan till passets slut med ”(kvällsåkning)” eller ”Förlängd åkning nu”. Under ett `ext`-pass kedjas inget (Åre: kvällsåkningen i andra liftar tar vid 18:00 när Björnen stänger; förut ”Stänger kl. 20:00 (förlängd åkning …)”). `O.earlyTxt` byter ”tidig åkning” (Åre: ”tidig start i vissa liftar”, eftersom VM8:an börjar 08:00 varje dag). `inRule` har `not` (undantagna datum). På helgdagar utan egna tider (`oppettider.red`) visas ”tiderna kan avvika”.
- **Nedräkningen** i ett eget mörkt band allra överst, i nyårsstil: grangrönt `#1E4D3A` när det är öppet, skiffer `#2B3640` när det är stängt. Vita siffror (upp till 132 px) i rutor med kolon: dygn (bara vid mer än 24 h), tim, min och sek; tickar varje sekund. Rubriken ”Liftarna stänger om” eller ”Liftarna öppnar om”, raden under ger klockslaget (”Öppnar i morgon kl. 09:00”). Pillret ”Öppet nu”/”Stängt nu” bara när det inte finns något att räkna ner till. Mer än 2 h kvar: kompakt band (klassen `far`, siffror upp till 56 px), så att första skärmen räcker till läget i backen. Skärmläsare får en dold text; `aria-live` meddelar bara när läget byts.
- **Säsongsetiketten** saknar årtal sedan 6 dec (”Säsongen öppnar 11 dec”, ”Säsong till 2 maj”); med årtal täckte installationsknappen slutet på mobil. Minst 20 px mellanrum provat 360–1280 px.

### Hämtning och varning för gammal data

- Sidan hämtar `data.json` var 10:e minut och när fliken blir synlig igen.
- **Ingen reservdata i sidan** (13 dec 2026, efter granskning av kodupplägget): `<script id="fallback">` och `embed_fallback.py` är borttagna. Reservdatan var halva sidan, gav en botcommit i `index.html` varje timme och krockade vid varje sammanslagning, och samma data laddades ner två gånger. I stället ritar sidan direkt med förra besökets `data.json` ur service workerns cache (`fromCache()`, `caches.match`) och hämtar sedan en ny. Vid allra första besöket finns ingen cache: tills datan kommit har `<html>` klassen `laddar`, som döljer allt utom väljaren och ”Laddar…” (annars syntes sidans fasta platshållare, Hemsedals text, i flera sekunder för andra orter). Misslyckas första hämtningen säger pillret ”Kunde inte hämta läget. Försök igen om en stund.”, och sidan försöker igen var 10:e minut.
- **Raden utan ny data** (13 dec 2026, användarens önskemål): `#fetchbar` får varningens färger (klassen `off`) och säger ”Ingen anslutning: visar läget från i dag kl. 07:07” (fel i nätet, eller svaret kom ur cachen), ”Väntar på nätet: …” (inget svar efter 8 s) eller ”Kunde inte hämta ny data: …” (servern svarade med fel). Tillståndet ligger i `NET`. Service workern märker svar ur cachen med `X-Fran-Cache: 1`, eftersom sidan annars inte kan skilja dem från nya. Open-Meteo påverkar inte raden (prognosen faller tillbaka på `data.json` som förut). Gamla service workers (före 13 dec) märker inte svaren; de byts vid första besöket med nät.
- **Prognos och timvärden hämtas direkt från Open-Meteo** i webbläsaren (CORS tillåts), högst var 30:e minut; svaret ersätter `forecast` och `hourly` från `data.json`, som används om anropet misslyckas. Prognos och sol är alltså färska även när workflowen står still. SkiStar går inte att läsa så (ingen CORS, inget öppet API).
- **Kontrolltiden** är det senaste av `fetched` och senaste lyckade workflow-körning enligt GitHubs API. GitHubs API (60 anrop/h per IP) anropas bara när `data.json` är äldre än 70 min och högst var 15:e minut per enhet; svaret cachas i localStorage.
- **`#fetchbar`** (5 dec): smal rad ovanför nedräkningen, 13 px i dämpad färg, ”Senast hämtat i dag kl. 07:07” (samma kontrolltid som varningen).
- **Varningen** räknas från senaste lyckade kontroll, inte från ortens mättid (SkiStar verkar mäta en gång på morgonen). Den visas under öppettid om kontrollen är äldre än 3 h; när backen är stängd om senaste kontroll gjordes mer än 90 min före stängning; och om ortens rapport inte uppdaterats i dag mer än 2 h efter öppning (Tänndalen: liftlistans tid).
- **Stängd backe**: rutor och listor märks ”senaste rapport” och visas i neutral färg.

### Snöläget i rubriken (10 dec 2026)

- Rubriken säger var snön är mätt, raden under (`#snowsub`) ger resten. Varje plats hålls ihop på en rad (`.nw`).
- Orter med pist och terräng (Hemsedal, Tänndalen, Kläppen): ”Hemsedal: 70 cm i pisterna” och ”Utanför pisterna: 3 cm – nästan ingen snö” (under 10 cm ”nästan ingen snö”, annars `ZONES` i gemener).
- Orter med flera mätpunkter (`D.snowSites`): spannet i rubriken (”Trysil: 8–14 cm snö”) och platserna på raden under (per ort i `docs/orter/`).
- Förut ”70 cm snö” med terrängen sist i ”Mätt av …” och snedstreck utan förklaring (”14 / 8”); ”I terrängen … cm.” är borttaget ur ”Mätt av …”.
- **Snödjup i ord** (bara dator, i rubrikytan, ersatte snömätstaven 4 dec): dom (”Bra snötäcke i pisterna”; ”i pisterna” inte för orter med mätpunkter), nivåstapel 0–150 cm med zonerna Tunt <30, Okej 30–60, Bra 60–100 och Rikligt ≥100 cm (egna tumregler), och trend mot mätningen för en vecka sedan (”Oförändrat sedan 30 nov.”, ”Upp 14 cm sedan 21 jan.”). Staven togs bort: den upprepade talet, 12 cm blev en stump och vit snö på ljusblått syntes dåligt.

### Faktarutor, väder och föret

- **Faktarutorna** är fyra: liftar, nedfarter, ”Nysnö senaste 24(/72) h” och ”Väntad snö 5 dygn”; 4 i bredd, 2 × 2 under 560 px. ”Mätt av …” (`#intro`) står direkt under.
  - Nysnö är ortens mätning bakåt. Väntad snö är Open-Meteos prognos från nu (timvärden från innevarande timme, sedan dygnsprognosen, till och med dag 5; utan timvärden hela dygnsprognosen), med ”ca” (”0 cm” utan ca). Förut räknades den från midnatt, så redan fallen snö räknades två gånger (Tänndalen 8 dec: 12 cm mot 8 cm).
  - Open-Meteo räknar om nederbörd till snödjup med fast förhållande; kall torr snö blir luftigare, så prognosens cm är snarast en nedre gräns i kyla (6 cm mot uppmätta 12 cm samma dygn).
- **Väderblocket** gäller samma tid som solen (`SUN.win`/`SUN.label`), i ordningen:
  1. Vindvarning `#windhint`: byar minst 20 m/s → ”Blåsigt på toppen i dag … De övre liftarna kan stänga.”, minst 25 m/s → ”Hård vind på toppen … Toppliftarna kan vara stängda.” Byarna under åkfönstret, annars dygnets; inte en stängd dag. 15 m/s var för lågt (alla dagar i början av december).
  2. Föret `#foret` (”Föret i morgon (vår uppskattning)”, fotnot om att det är en uppskattning och inget om pistning).
  3. Väderkortet `#today`: rubrik efter fönstret (”Väder på toppen i dag, kl. 09:00–15:30”, ”… resten av dagen (till kl. 15:30)”, ”… i morgon”, med `hm()`), och en mening (`words()`) med temperatur, vind i ord (SMHI:s skala på medelvind; byar om minst 10 m/s), rådande riktning, himmel, snöfall/regn och ”Känns som” (om minst 4° kallare). Mängder: ”ca 6 cm snö”, ”under 1 cm snö” (användarens val), ”ca 3 mm regn”; inför åkdagen ”Före öppning väntas ca 7 cm snö.” (från nu, högst 18 h före första åktimmen). Texten gäller bara toppen (användarens val).
  4. Timtabellen `#hrsbox` (”Timme för timme i morgon”/”… resten av dagen”): temperatur, vind, byar, ”Från” (N, NO, O, SO, S, SV, V, NV; ”–” under 1 m/s), himmel (🌨️/🌧️ vid minst 0,2 per timme) och raderna ”Snö cm” och ”Regn mm” med en decimal när något faller (ikonerna går knappt att skilja i 14 px). Med dalens värden två grupper med rubrikrad (`th.hgrp`, `scope=rowgroup`): ”Toppen (1450 m)” och ”Dalen (634 m)” med bara Temp (en lös rad ”Dal” var svår att förstå). På mobil (under 761 px) ihopfälld bakom ”Timme för timme … Visa ▾” (`#hrs-tog`, `aria-expanded`, valet i `hs-hrs`), 46 px i stället för ca 290; på dator alltid synlig. På 390 px får 7 timmar plats, längre dagar rullar inom tabellen. Källan står en gång, under tabellen.
  5. Länken ”Prognos för kommande dagar ↓” (`#prognos`) och lavinraden (`#aval`, under säsongen; per ort i `docs/orter/`): länk ur `AVAL` (`[namn, adress, ev. not]`), eller förklaring ur `AVAL_NO` för orter utan prognos (Kläppen, Trysil; Åre: Lavinprognoser, södra Jämtlandsfjällen; grenen `lavin` sammanslagen 10 dec 2026 kväll). Länkarna går till översiktssidor eftersom adresser per region inte gick att bekräfta (utom Furano).
- **Rådande vindriktning** (`mainDir`): vindvektorernas summa viktad med styrkan; under hälften av den totala styrkan → ”i växlande riktning”, snitt under 2 m/s → ingen riktning.
- **Reserv** `#wxfb`: saknas timvärden visas dagsprognosen ur `D.forecast` för samma dag, märkt ”Gäller hela dygnet” (viktigt i appen utan täckning). Väderkort och timtabell döljs om timvärden saknas för fönstret.
- **Under kvällsåkning** (pass med `ev` eller `ext`) gäller väderblocket, föret och timtabellen resten av kvällen (”… resten av kvällen (till kl. 19:00 …)”, ”Föret i kväll”). Solen räknar inte kvällsåkning.
- **Data**: eget anrop (`dayUrl`: ortens prognosadress utan `daily`, med `hourly=temperature_2m,apparent_temperature,wind_speed_10m,wind_gusts_10m,wind_direction_10m,cloud_cover,snowfall,rain`, `past_days=7` (sedan 13 dec 2026, förut 3), `forecast_days=3`) i samma takt som `loadMeteo`, för toppen (`HRS`) och dalen (`DAL[ort]`, samma punkt som `dal` i väderloggen, till `HRSD`). Bara i webbläsaren, inget i `data.json`.
- **Föret** (`foret()`), grov och robust tumregel (användarens val 13 dec 2026: ”svårt att få en precis modell, bättre att den är robust och ger en grov indikation”). Bygger bara på det vädermodellen träffar hyggligt: temperatur, nederbörd (snö eller regn) och vind; inte på molnighet eller sol. Varje text säger skälet (”regn i går, sedan frost”), så att läsaren kan bedöma när regeln har fel. Underlag: timvärdena 72 h före åkfönstret, 7 dygn för is efter regn (`dayUrl` hämtar `past_days=7` sedan 13 dec), och åkfönstret. **Plusgrad** = minst +0,5° (`FORET_PLUS`, samma gräns bakåt och under dagen; förut +1° bakåt). **Regn** = minst 0,2 mm i timmen vid minst −2° (modellen ger ibland ”regn” i sträng kyla). **Frost efteråt** = minst en timme på högst −1° efter senaste plustimmen. **Kort upptining** = högst två plustimmar och inget regn. **Blåsigt** = medelvind minst 8 m/s under snöfallet senaste dygnet, vägd med mängden (`FORET_WIND`; torr snö börjar oftast driva vid 4–11 m/s, i snitt 7,7 m/s i 10 m höjd enligt Li & Pomeroy 1997, Kanadas prärie). **Is underst** = minst 1 mm regn de senaste sju dygnen, frost någon gång efteråt och under 10 cm snö sedan dess (oberoende av senare upptining). Ordningen, första som stämmer:
  1. Regn minst 0,5 mm under åkdagen → ”Nysnö, men blöt och tung när regnet kommer.” (vid nysnö) eller ”Blött och tungt: regn eller blötsnö under dagen.”
  2. Nysnö minst 5 cm senaste dygnet (modellen eller ortens `new24` samma dag) → blåsigt: ”Nysnö, men det blåste när den föll: troligen packad och ojämn, mjukare i skyddade lägen.”; annars ”Nysnö senaste dygnet, mjukt och fint.” (högst −2°) eller ”… kan bli tung när det blir mildare.” + is underst (eller efter längre plusgrader och frost utan regn, under 10 cm snö sedan)
  3. Minst två timmar med plusgrader under åkdagen → ”Hårt på morgonen, mjukare när det blir plusgrader.” (natten före under 0, lägsta de sex timmarna före öppning) eller ”Blött och tungt i plusgraderna.” + is underst
  4. Kort upptining och frost efteråt → ”Kan vara skare efter en kort stund med plusgrader i går.” + is underst
  5. Upptining och frost efteråt, dagen minst −2° → ”Hård och isig bas efter regn/plusgrader i går, kan bli kornigt och halt under dagen.” (inte knutet till solen)
  6. Upptining och frost efteråt, kallare → ”Troligen hårt och isigt: regn/plusgrader i går, sedan frost.”
  7. Upptining utan frost efteråt → ”Mjukt eller fuktigt efter regn/plusgrader i går.” + is underst
  8. Is underst, ingen upptining de senaste tre dygnen → ”Vanligt vinterföre ovanpå. Isigt underlag möjligt (regn 2 dec).”
  9. Högst −12° → ”Kallt och torrt, snön kan kännas trög.”
  10. Annars ”Vanligt vinterföre, inga plusgrader de senaste tre dygnen.”
  - **Is underst** som tillägg: ” Isigt underlag möjligt (regn 2 dec).” Bara regn ger tillägget vid plusgrader i dag, eftersom dagliga plusgrader och nattfrost är vanlig dygnsrytm.
  - **Användarens rapporter, Hemsedal 4–6 dec 2026** (lämnade 13 dec; använd vid varje ändring av regeln, och be om nya):
    - Fre 4 dec, uppe: hårt på morgonen, kornigt från lunch på isig yta, ”lite lurigt och halkigt”. Väder: regn 2 dec natt (1,4 mm topp, 2,9 mm dal), sedan frost; toppen −1,8 till −2,8°, mest klart.
    - Lör 5 dec: ”fint vinterföre som jag minns det”. Toppen en timme på +0,5° kl. 13.
    - Sön 6 dec, uppe (där de öppna liftarna låg) och nere: ”hård skorpa, mjukt, isigt underst”; uppe ungefär som fredag; nere hårt på morgonen tills skorpan kördes sönder, sedan snabbt uppåkt med slaskhögar, värre längre ner, men åkbart (användaren 13 dec kl. 10). Dalen plusgrader från kl. 06, toppen −2,5 till −3,6°.
    - Regeln 13 dec kl. 09:45 ger: fre topp ”Hård och isig bas …, kan bli kornigt och halt under dagen.”; lör topp ”Vanligt vinterföre ovanpå. Isigt underlag möjligt (regn för tre dagar sedan).”; sön topp ”Kan vara skare … Isigt underlag möjligt (regn 2 dec).”; sön dal ”Hårt på morgonen, mjukare … Isigt underlag möjligt (regn 2 dec).” Söndagen nere stämmer: ”hårt på morgonen” gällde tills skorpan kördes sönder, och ”mjukare” motsvarar slasket efteråt. Missar fortfarande: lördagen i dalen (”mjukare” mot ”fint vinterföre”); ändra inte på en enda dag.
    - Bakgrund: förslag 1 tog bort ”kornigt” och gjorde det beroende av sol; fredagen visade att det blev kornigt med solen 7° över horisonten, så kornigt bygger nu på upptining, frost och en dag nära nollan.
  - ”I går” räknas från dagen man läser; framtida tider blir ”i kväll”/”senare i dag”/”i natt”, äldre än tre dagar ett datum. Körs för toppen och dalen: ”Toppen (1450 m): …” och ”Dalen (634 m): …”, eller en rad ”Toppen och dalen (… och … m): …” när texten är densamma; utan dalens värden bara toppen.
  - **Pröva ändringar**: `python3 scripts/foretkoll.py <ort> [från] [till] [--ref origin/main]` kör sidans `foret()` (ur `index.html`, med Node) dag för dag på `wxlog.json` för toppen och dalen och visar skillnaden mot en annan version; `--alla` alla orter, bara ändrade dagar. Åkfönstret = ortens ordinarie pass; ortens uppmätta nysnö finns inte i loggen (räknas som 0). Utfall 13 dec 2026 (8 orter × 2 höjder × 24 dagar = 384): main → robust 71 ändrade dagar (före ändringarna efter användarens rapporter samma förmiddag; efter dem: isigt underlag 59 och kornigt 28 av 384 dagar). Söndag 6 dec Hemsedal-toppen ”Vanligt vinterföre” → ”Kan vara skare …” (användaren: hård skorpa, isigt underst); 6 nysnödagar i Åre och Tänndalen med 10–15 m/s medelvind blev ”blåste när den föll”; 24 dagar med is efter regn 4–7 dygn bakåt (Tänndalen, Åre, Kläppen, Trysil, Furano), där main sa ”vanligt vinterföre”.
  - Testernas påhittade väder hänger på timmen (timmar sedan 1 dec), inte på platsen i svaret, så att `past_days` kan ändras utan att bilderna förskjuts.
- **Femdagarsprognosen** (”Prognos vid toppen per dygn”, under listorna): väderkolumn efter snittmolnigheten under dagens ordinarie öppettid (annars 09–15:30): ☀️ under 30 %, ⛅ växlande, ☁️ över 70 % (med U+FE0F, annars blir ☀ och ☁ svartvita). Snö i hela cm, under 0,5 cm ”–”. Vind som ”11 (16)” (medel och byar, m/s i rubriken; med enheten i varje cell blev tabellen 14 px för bred); 💨 vid byar minst 20 m/s. Under 390 px är `.fc` 14 px med 2 px sidmarginal (`@media (max-width:389px)`); annars blev sidan 16–21 px för bred på 360 px. Med extremt breda påhittade värden (”💨 15 (26)” och ”−12° / −19°” samma dag) blir sidan 9–14 px för bred även på 390 px; inte sett med riktiga värden.

### Sol

- **Fönster** (`updateSun`): resten av dagen när backen är öppen, annars dagens pass om det inte är slut, annars morgondagens. Har dagen inget pass används nästa åkdags klockslag på den dagen, från tidigast nu; rubriken får ”(backen stängd)” och sammanfattningen ”Backen är stängd i morgon, nästa åkdag är lör 12 dec.” (`SUN.closed`). Ingen åkdag inom 14 dagar → ”Ingen solprognos: ingen åkdag de närmaste två veckorna.” och inga solrader. Kvällsåkning och `ext` räknas inte.
- **Beräkning** per kvart: solens höjd och riktning (förenklad NOAA-algoritm med refraktion). En punkt är solbelyst om solen står över horisontprofilen i den riktningen och sluttningen lutar mot solen. Andelen solbelysta punkter vägs med klart väder (1 − molnighet), och snittet blir tid: ”Sol ca 1 h 15 min” (avrundat till kvart) eller ”Ingen sol”. Visa inte procent (”Skugga 0 %” och ”Sol till stängning” var svåra att förstå).
- **Klockslag** (`win`, `sunSpan`): perioder då minst halva nedfarten har sol och molnigheten är under 70 %, avrundade till halvtimme (kvart om perioden annars blir tom), aldrig utanför fönstret (`SUN.win`). Perioder som möts slås ihop; två skrivs ”kl. 10–11 och 13–13:30”, fler blir första–sista. Klockslaget kan saknas fast tiden finns. Raden: ”☀ Sol ca 45 min, kl. 10–11” eller ”Ingen sol”.
- **Liftar** (alla typer sedan 5 dec): bara skugga från fjällen och moln. ”I ansiktet” = solen inom ±60° från färdriktningen uppåt (även i släplift). ”☀ Sol i ansiktet kl. 11–13”, ”☀ Sol kl. 9–16:30, i ansiktet 11–16:30” eller ”Ingen sol: …”. Tid räknas med `spanLen` (kvartarnas perioder överlappar ±12,5 min; summering gav upp till 9 h 15 min på en dag med 6,5 h åktid).
- **Varför ingen sol** (`noSunWhy()`): ”solen är under horisonten” → ”skugga från fjällen” (`geo` under 5 %) → ”molnigt” bara om molnen tar bort mer än hälften av solen (`v` under halva `geo`) → annars ”bara en kort stund” (`v` minst 5 % men under 5 min). Liftarna har också `geo`. Rader utan terrängdata: ”Ingen solprognos (saknar kartdata)” (`noSun()`); noten under listorna nämner ”kartdatan från OpenStreetMap”. Användaren vill behålla en indikation på rader utan sol eller prognos. Saknas kartdata för alla nedfarter säger solrutan ”Ingen solprognos för nedfarterna än …” i stället för att skylla på fjällen.
- **Sammanfattningen** överst räknar öppna nedfarter (när backen är stängd: öppna enligt senaste rapporten); ”Visa för alla nedfarter” byter till alla (`hs-sunall`); finns ingen öppen räknas alla och knappen döljs. Den visar de tre soligaste med klockslag, eller varför dagen är solfri (samma regel som raderna; sammanfattningen tittar på nedfarten med mest `geo`). Har orten minst två områden med (öppna) nedfarter med soldata nämns bara det soligaste området, rangordnat på snittet: ”soligast bland de öppna är Turistsenteret, med sol i 5 av 5 öppna nedfarter (mest ca 4 h).” ”Soligast först” sorterar listan.
- Metodnoten under listorna (”Sol räknas för de 21 av 21 nedfarter …”) räknar fram talen.
- **Upplyst för kvällsåkning** (12 dec 2026, användarens önskemål för alla orter): terrängfilens `lit` (namnlista) från OSM:s `lit`/`piste:lit` på matchade vägar (`is_lit()`), plus `lit_add`/`lit_remove` per ort. `build_terrain.py <ort> --lit` (workflowen: kryssrutan ”Bara upplysta nedfarter”) skriver bara `lit` i den befintliga terrängfilen och rör inget annat. Sidan (`litOf`, `litToday()`) visar ”Upplyst för kvällsåkning” på nedfartsraden de dagar backen har öppet efter kl. 17 i ortens tid (kvällsåkning, non-stop, förlängd åkning), och noten under listorna säger källan (`O.litSrc`, `O.litOnly`). Furano: inte när Furapuris not redan säger det. Läget 12 dec: Hemsedal 9 (OSM), Tänndalen 5 (tanndalen.com: Renslingan, Hamrasnabben, Renen, Headstråket och delar av Santa Cruz; OSM har inga), Kläppen 14, Trysil 18, Les Contamines 1 (Les Morgiers; visas aldrig, stänger 16:15), Furano 4 (B1, C1, F5, F6), Åre 12, Niseko 10 (OSM saknar belysning i Hirafu; `lit_add` från Niseko Uniteds pistkarta 2026/27, gulkantade nattpister: Family, Sennoki, Alpen, Super, Beginners Access, Green, Furiko, Kogen, Boyo, Kokutai; inte topppartierna, Holiday eller de svarta).
- Formuleringar ska säga hur länge det är sol (”Sol i backarna resten av dagen (till kl. 15:30)”), inte ”Sol till …”, som kan läsas som tiden tills solen kommer. Soltexten använder `#7A5A12` (ockra `#B7862B` duger för ikoner men inte för text).

### Listor och områden

- Nedfarter och liftar visas med status (orter med `st`). Med ”Bara öppna” ingen etikett på öppna rader, bara avvikelser (”Delvis öppen”). ”Bara öppna” är förvalt när backen är öppen; besökarens eget val sparas. Filter med 0 träffar döljs. En hopfälld lista utan öppna säger ”Inga öppna … just nu.”.
- **Ordning**: öppna först, sedan stängda med en tunn avdelare ”Stängda” (`withSep`, `li.sep`, `aria-hidden`). Inom samma status nummerordning när båda namnen börjar med ett nummer (`numCmp`), annars källans ordning. Inte med ”Soligast först”.
- På mobil fälls bara stängda ihop (”Visa N stängda”); öppna visas alltid.
- **Pistkartan**: varje nedfart och lift är en länk till ortens pistkarta (`MAPS`) i ny flik som täcker hela raden (`.pl::after`), liftarna med typen inom länken. Skärmläsare hör ”…, öppnar pistkartan”. Kartorna har ingen adress per nedfart. En lift utan typ visas utan ”· typ”.
- **Områden** (orter med `O.areas`, listan ger ordningen; användarens önskemål 9 dec): rubrik per område, ”Fageråsen · 3 av 26 öppna” (`li.grp`, hela bredden), räknat på hela området oberoende av filter. Kräver att raderna har område (`a`); rader utan hamnar sist under ”Övrigt”. Med ”Soligast först” grupperas inte nedfarterna.
  - Alla områden visas, även utan öppna eller synliga rader (”Høgegga · 0 av 15 öppna”), utom vid sökning; en tom lista säger först ”Inga öppna … just nu”.
  - Rubriken är en knapp (`.grpbtn`, `aria-expanded`, ▾/▸, minst 44 px) som fäller in området; valet sparas per ort, lista och område (`hs-grp`, ”trysil|li|Turistsenteret”). Vid sökning visas alla träffar. Fokus stannar på rubriken.
  - Solen per område (`areaSun`): ”☀ sol i 4 av 26, mest ca 1 h” (antal med sol enligt `sunTime` och längsta tiden), ”ingen sol” bara när ingen får sol. Förut ett snitt, som dolde att några nedfarter fick sol (Fageråsen 10 dec). Liftarna: tiden med sol utan moln (`win`).
  - Områden utan rader i källan visas dämpade utan knapp (`li.grp-none`) med texten i `O.noData[key]` och länk till kartan (inte vid sökning).

### PWA, installera och dela

- **Service workern** hämtar nätet först för allt på egna sidan och faller tillbaka på cachen utan täckning; andra adresser (Open-Meteo, GitHub) går förbi. Svar ur cachen får rubriken `X-Fran-Cache: 1` (13 dec 2026). Byt `CACHE` i `sw.js` när listan över förhämtade filer (`PRE`) ändras (nu v9, med `terrain-are.json`); terrängfilerna i `PRE` skrivs av `orter.py`, som också höjer `CACHE` (bara filer som finns: en saknad fil får installationen att misslyckas). Sedan v6 sparas bara startsidan (`/hemsedal-snow/`, `index.html`, med `?ort=`) som `'./'`, allt annat under sin sökväg, och `/beta/` går förbi (förut kunde en annan sida under `/hemsedal-snow/` visas i stället för startsidan utan täckning; kontrollerat med riktig service worker).
- **”Installera som app”** (`#install`, absolut placerad uppe till höger i rubrikytan under nedräkningen, i höjd med säsongsetiketten; flyttad från sidfoten på användarens begäran 5 dec). Under 380 px ”Installera app”. I Chrome/Edge öppnas webbläsarens installationsruta (`beforeinstallprompt`); i Safari på iPhone och andra webbläsare fälls instruktionen ut (Dela → Lägg till på hemskärmen). Döljs i appen och efter installation. Pushnotiser finns inte (kräver en server).
- **Dela** (`#sharebtn`, 6 dec, ”enkelt dela appen med vänner”): delar `…/?ort=<ort>` med titeln ”Snö- och solläget: <Ort>” via `navigator.share`; annars kopieras länken (”Länken är kopierad …” i `#sharehelp`), och nekas kopieringen visas den. Rutan stängs vid ortbyte. I appen ersätter Dela installationsknappen (appen saknar adressrad); i webbläsaren bredvid Installera från 560 px (under 560 px finns inte plats, och webbläsaren har egen delning).

### Terrängdata (`build_terrain.py`)

- Nedfarternas lägen från OpenStreetMap (Overpass) och höjdmodellen Copernicus GLO-90 som GeoTIFF från AWS (Open-Meteos höjd-API stoppar efter ca 1 000 punkter, 429). Skriptet frågar alla Overpass-speglar och tar svaret med flest element (speglarna svarar olika: Trysil 5 dec 397 resp. 525 element).
- Sex punkter per nedfart; lutning och väderstreck över ±90 m; horisont till 10 km med jordkrökning (`margin` för längre, se Niseko).
- Inställningarna per ort står i `terrang` i `orter/<id>.jsonc` (`fil` = terrängfilen). `ALIAS` (namn som gäller flera orter) ligger kvar i skriptet.
- Namnmatchning per ort (`names`): `ALIAS` (officiellt namn → OSM-namn), `"list"` (”nummer namn” mot namn eller `piste:ref`/`ref`; en namngiven OSM-nedfart matchas bara på namn, utom fall som pistkartan bekräftar, `REF_OK`), `"plain"` (`match_plain()`, se Les Contamines), `osm_map` (Furano). `osm_name()` (prövar `name:en` när `en: True`), `prefix_match()`.
- **Liftar** (alla typer): typen måste stämma med OSM:s `aerialway` (`OSM_TYPES`: Stollift → chair_lift/mixed_lift, Gondol → gondola/mixed_lift/cable_car, Ankar-/Knapp-/Släp-/Replift → drag_lift, t-bar, j-bar, platter, rope_tow, Rullband → magic_carpet). `want_lift` har en lista per namn, så typen väljer vid krock (TC/TK du Signal). Ögonhöjd 8 m i stol och kabin, 1,7 m stående (`LIFT_EYE`, `LIFT_EYE_GROUND`). Stationer och master räknas inte. Loggraden ”typen stämmer inte … eller redan matchad” gäller oftast en andra OSM-väg för samma lift. `lift_alias`, `lift_prefix`, `lift_osm_type` per ort.
- Skriptet avbryter inte när inga nedfarter matchar men liftar finns. Bygg om bara när nedfarter eller liftar tillkommer eller byter namn.
- Fler nedfarter med sol kräver att de ritas in i OpenStreetMap.
- **Placeringsmetoder och hur säkra de är för solen** (granskat 12 dec 2026 med sidans solregel i Python, klart väder 09–15:30, 15 dec/15 jan/15 feb/15 mar):
  - Solen styrs av **sluttningens väderstreck och horisonten**, inte av exakt läge: höjdmodellen är 90 m och väderstrecket räknas över ±90 m, så ett läge som är fel med under ca 100 m på samma sluttning ger nästan samma sol. Fel sida av en ås, en ravin eller en annan sluttning ger helt fel sol.
  - Felet är störst mitt i vintern, när solen står lågt och några graders skillnad i riktning eller horisont avgör: 118 Järvbacken längs B44 (förut) gav 180/245/368/390 min, OSM:s Förbacken (rätt linje) 120/202/358/390. Alltså ca 30 % fel i december, nästan inget från februari.
  - Rangordning: (1) OSM-linje med namn eller ref (bäst; fel bara om OSM ritat fel), (2) namnlös OSM-linje som pistkartan pekar ut (`osm_ids`; bra om kartan är entydig, Ripan/Valles äventyrsbana inbördes oklart men samma sluttning), (3) `along_lift` (rimligt för barnbackar och parker på liftens sluttning; fel om nedfarten svänger runt en ås), (4) `same_as` (en annan nedfarts linje; godtagbart bara när de delar sluttning), (5) `line_between` (rak linje mellan två liftars ändar; grövst, kan skära över terräng). Gissa aldrig utan pistkarta.
  - Terrängfilens `approx` listar nedfarter placerade med (2)–(5); sidan säger ”För N av dem är läget bedömt med ortens pistkarta, så solen är ungefärlig, särskilt mitt i vintern.” (alla orter, även Hemsedal och Tänndalen). Läget 12 dec 2026 kväll: Åre 25 av 93, Tänndalen 11 av 39, Kläppen 5 av 40, Les Contamines 5 av 48, Trysil 3 av 79, Hemsedal 2 av 43. Varje bedömning har en kommentar i ortfilen om kartan och skälet, och de som inte gick att placera står där med skäl.
  - `along_lift` kräver att OSM-liftens typ stämmer med liftens (12 dec 2026; Trysil har både knappliften och ett rullband som heter ”Eventyr”). Åres terrängfil blev oförändrad med kontrollen.
  - Solkontroll: `python3 scripts/solkoll.py <id> [namn …|--approx]` räknar solminuter med klart väder 09–15:30 den 15 dec, jan, feb och mar (sidans regel: solen över horisonten och sluttningen mot solen, per kvart) för den bedömda nedfarten och grannarna på samma sluttning.
  - Kontrollera en bedömd linje med solminuter mot grannar på samma sluttning (exempel 12 dec: Ripan, Valles äventyrsbana och Rödhaken 228–270 min 15 dec, alla sydvända; parkerna längs Bräckeliften 150–262 som Rödkulleleden och Bräckeleden). Avviker en bedömd nedfart kraftigt från grannarna är placeringen troligen fel.
  - Byt en bedömd linje mot OSM:s så fort någon ritar in nedfarten; logga (`log_ends`) visar då en ny namngiven väg.
- **Efter ombyggnad av en terrängfil**: kör `tests/test_sidan.py`. Har lägsta punkten flyttat säger Open-Meteo-kontrollen att dalen skiljer sig; uppdatera då `dal` i ortfilen med kommandot i avsnitt 5 (steg 3), och kör `orter.py`.

## 5. Orterna

Fakta, källor, öppettider och beslut per ort står i `docs/orter/<ort>.md` (flyttat ur den här filen 12 dec 2026). Läs ortens fil innan du ändrar något som gäller orten, och skriv nya fakta där. Datan per ort ligger i `data.json` under ortens nyckel (Hemsedal på toppnivå). Bara Hemsedal påverkar exit-koden.

| Ort (`id`) | Källa för status | Vy |
|---|---|---|
| Hemsedal (`hemsedal`) | SkiStars väder-sida | full (säsongsgraf) |
| Tänndalen (`tanndalen`) | tanndalen.com (liftar), SLAO (snö) | enklare: ingen status per nedfart |
| Åre (`are`) | SkiStars pistkartmodul, fem områden | `st`, områden |
| Kläppen (`klappen`) | klappen.se | `st` |
| Trysil (`trysil`) | SkiStars pistkartmodul, fyra områden | `st`, områden |
| Les Contamines (`contamines`) | lescontamines.net | `st` |
| Niseko (`niseko`) | Grand Hirafu | `st`, japansk tid |
| Furano (`furano`) | Furapuri (Prince Hotels) | `st`, japansk tid |

### Lägga till en ort

Bygg på en gren som användaren bett om, och slå ihop först när användaren godkänt (avsnitt 1). Gör stegen i ordning.

**1. Undersök först, bygg inget**
- **Källan**: finns status per lift och nedfart, snödjup och en tid för rapporten? Läs robots.txt och använd inget den stänger. Hellre ortens egen sida än mellanhänder. Sessionens shell når inte källorna: läs med WebFetch, och för rå HTML gör en sond på grenen (avsnitt 1) och läs loggen.
- **Öppettider och säsong** med källa: ordinarie tider, kvällsåkning, tidig åkning, julafton och helgdagar.
- **Pistkartan**: be användaren lägga den i Drive-mappen (avsnitt 1). Den behövs för områden, nedfarter som OSM saknar och upplysta nedfarter.
- **Lavinprognos** för regionen, eller en förklaring till varför det inte finns någon.
- Fråga användaren om det som är ett val: områden, namn i väljaren, plats i väljaren.

**2. Bygg**
1. **Ortfilen**: lägg till `id` i `ordning` i `orter.json` där orten ska stå i väljaren och skapa `orter/<id>.jsonc`. Kopiera en ort med samma källtyp (SkiStar: `trysil`/`are`, egen HTML: `klappen`, japansk tid: `niseko`/`furano`) och fyll i: `namn`, `kort` om väljaren ska ha ett kortare namn, `tidszon`, `prognos` (toppen; text, t.ex. `"1100"`), `sol`, `sida` (sidans fält, se `orter_cfg.py` och avsnitt 4), `karta`, `kallor`, `lavin`, `oppettider` med källan i en kommentar och `terrang` (`fil`, `center`, `search`, `tiles`, `names`, `log_ends: true`). `dal` fylls i när terrängfilen finns (steg 3). Kör `python3 scripts/orter.py`: den bäddar in filen i sidan, skriver väljaren, beskrivningarna, manifestet och README, och listar allt som saknas. Väljaren får länken direkt, så det här får bara ligga på grenen. Väljaren är provad för åtta orter (3 + 3 + 2 under 560 px, en rad från 561 px); med fler, kontrollera 360, 390, 561 och 720 px och justera CSS:en.
2. **Skrapan** (`scripts/update_data.py`): en tolk och `update_<id>(data)` med källornas adresser som konstanter och prognosen från `meteo_for("<id>")`, varje källa i egen `try` så att gamla värden behålls, `sourcesOk`, och loggning av varje rad och okända värden. SkiStar: återanvänd `parse_lpv` och `parse_trysil_snow` som Trysil och Åre. Lägg orten i `oks` i `main()` (huvudkällan där avgör `fetched` och larmet); `ORTER`, `names` och väderloggens `WX_*` räknas fram ur ortfilerna. Skriv ett test för tolken i `tests/test_skrapan.py` med ett kort påhittat utdrag i källans form.
3. **Terrängen**: lägg orten bland valen i `build-terrain.yml`, pusha grenen, kör workflowen med `ref=<gren>` och läs loggen (matchade och saknade namn, OSM-vägarnas ändar). Saknade nedfarter placeras med pistkartan enligt rangordningen i avsnitt 4, Terrängdata (`osm_ids`, `along_lift`, `same_as`, `line_between` i `terrang`, med en kommentar om kartan och skälet); gissa aldrig utan pistkarta. Orientera kartan med två eller tre liftar vars ändar finns i terrängfilen, och kontrollera varje bedömning med `scripts/solkoll.py`. Därefter upplysta nedfarter (`--lit`, `lit_add`). Hämta grenen (`git pull`) och kör `orter.py` igen när terrängfilen finns: då kommer den in i `sw.js` och `CACHE` höjs. Fyll i `dal`: `python3 -c "import sys; sys.path.insert(0,'scripts'); import update_data as u; print(u.wx_levels('<id>', u.meteo_for('<id>'))['dal'])"`.
4. **Sidan** (`index.html`): inget per ort utom nya specialfall i `viewS`, och bara om orten mäter snö på ett nytt sätt. Kör `orter.py` och sätt `VERSION`.
5. **`docs/orter/<id>.md`**: källor, beslut, öppettider med källa, prognos- och dalpunkt, terräng och fälten i `data.json`. Ta en befintlig ort med samma källtyp som mall. `python3 scripts/orter.py` ska nu säga ”Allt stämmer”.
6. **Data på grenen**: kör `update-data.yml` med `ref=<gren>` (committar på grenen) och läs loggen för orten.

**3. Testa**
- `python3 tests/test_skrapan.py` och `python3 tests/test_sidan.py`. Väntad skillnad: väljaren (orten syns överst i varje bild). Allt annat för befintliga orter ska vara oförändrat; förklara varje annan skillnad innan `--update`.
- Lägg in ortens del av grenens `data.json` i fixturen (bara den nyckeln, inte resten) och kör `python3 tests/test_sidan.py --update <id>`; granska bilderna.
- Ortens egna tider (öppet, stängt, kvällsåkning, tidig åkning, julafton, före och efter säsongen), 390 px och dator, ljust och mörkt, med skärmdumpar till användaren och testlänk (avsnitt 1).
- Utan orten i `data.json` (så ser main ut tills skrapan kört): ”0 cm” och ”0 / 0” utan skriptfel.

**4. Slå ihop, efter godkännande**
- Som i avsnitt 1 (behåll mains `data.json` och `wxlog.json`), och kör båda testerna igen före push.
- Starta `update-data.yml` på main direkt efter pushen och kontrollera loggen och sidan. Väderloggen hämtar 30 dygn bakåt första gången.
- Uppdatera CLAUDE.md: ortlistan i inledningen och tabellen ovan, avsnitt 8, och grenen i listan över grenar att ta bort.

## 6. Designbeslut

- **Ljus skandinavisk palett** (CSS-variabler med `light-dark()`), varje par kontrollerat mot WCAG AA: snövit bakgrund `#F7F6F2`, rubrikyta i fjällhimmel `#E4EEF3`, skiffertext `#1F2D38`; fjordblå knapp `#3B6E8F`, falurött `#A23B2E` som accent, grangrönt `#2F6B4F` för Öppen. `--last` (`#6E8FA5` / `#7FA3BC`) klarar 3:1 för den streckade linjen.
- **Pistfärger** efter norsk standard, dämpade: grön `#2E8B57`, blå `#2F6DB5`, röd `#C8372D`, svart `#1F2D38`, park ockra `#B7862B`. Liftar visas som grå ring (formen skiljer, inte färgen).
- **Ingen egen pistkarta**: officiella bilder får inte bäddas in, och en egen skiss vilseledde. Sidan länkar till ortens karta och webbkameror.
- Snödjupet visas bara en gång på mobilens första skärm, i rubriken.
- Hårt mellanslag mellan tal och enhet (i skriptet `' '`, konstanten `NB`, eftersom tecknet direkt i koden kan bli vanligt mellanslag när filen skrivs om), riktiga minustecken i temperaturer, ordet ”nedfarter” överallt.
- Systemtypsnitt, inga externa typsnitt. Svårighetsgraden finns som skärmläsartext. Klickytor minst 44 px.

## 7. Erfarenheter

- `[hidden]` slås ut av egna `display`-regler. Därför finns `[hidden]{display:none!important}`.
- Klassnamn kan krocka mellan sektioner (`.now` i både rubriken och säsongsraderna). Välj unika namn.
- Undvik `em` för kolumner som ska linjera mellan element med olika teckenstorlek (gamla stapeldiagrammets axel låg 13 px fel).
- Källornas HTML ändras utan förvarning (Kläppen 7 dec). Logga varje rad och okända värden, så syns det i loggen.
- Overpass svarar ofta 502/504/429 och speglarna ger olika svar; skriptet provar alla.

## 8. Kvar att göra och idéer

- **Pistkartor som behövs** (12 dec 2026): Furano 2026/27 (finns inte i Drive-mappen; behövs för A1, B2, C2, K3, F7 och för att bekräfta D2, B1, C1) och Les Contamines i bättre upplösning och från i år (för Écureuils och Ludopark). Tänndalen kan få fler nedfarter om OSM:s Familjebacken, Örnsvängen och Pelikanen kopplas till kartans 7, 8, 17, 19 och 20 (fråga användaren eller någon som känner backen).
- **Furano**: bekräfta de medelsäkra kopplingarna (D2, B1, C1) och de fem okopplade (A1, B2, C2, K3, F7) mot pistkartan 2026/27. Kvällsåkningens startdag (nu 26 dec, källan säger mitten av december). Följ i loggen hur ofta Prince Hotels robotskydd stoppar.
- **Otaru**: oklart om användaren menar Kiroro (ca 35 min från Otaru; `kiroro.co.jp/en/dashboard/` är ren HTML med 9 liftar med status och tider, 24 numrerade nedfarter, snödjup topp/dal och tider: lättast av alla undersökta), Asarigawa Onsen (sajten gick inte att läsa med WebFetch) eller Otaru Tenguyama (en åklift, ingen statussida, ingen kvällsåkning i år: inte värd en ort).
- **Föret på grenen `foret` (13 dec 2026), väntar på godkännande**: robust variant (avsnitt 4, Föret): samma plusgradsgräns, skare efter kort upptining, isigt underlag efter regn, regn bara vid minst −2°, blåsig nysnö, is underst efter regn upp till sju dygn bakåt, kornigt efter upptining och frost nära nollan (utan sol) och minst två plustimmar för ”mjukare”; solreglerna från förslag 1 borttagna. Användarens rapporter för 4–6 dec står i avsnitt 4, Föret. Utvärdera vidare mot användarens rapporter från backen.
- **SkiStar och skrapans upplägg** (användarens beslut 13 dec 2026): inga fler SkiStar-orter nu. Ingen gemensam SkiStar-tolk för Trysil och Åre just nu, vi avvaktar (bedömning samma dag: den är den enda delen med verklig nytta, eftersom ett fel i SkiStars HTML annars lagas på två ställen; flytt av källorna till ortfilerna (`kalla`) och en fil per källtyp lönar sig först med fler orter av samma källtyp, och Bydalen och Kiroro behöver egna tolkar ändå). Ta upp frågan igen om SkiStar ändrar sin sida, om fler SkiStar-orter blir aktuella eller om skrapan börjar kännas besvärlig.
- **Väntande förslag** (inte utan uttrycklig begäran): regn i mm i femdagarsprognosen; länk till Météo-France för Les Contamines; samla metodnoterna under ”Om uppgifterna” (behåll metodtexterna); Chamonix (separata områden, troligen knappar för att välja område som filtrerar listorna, antalet och solen; undersök först en källa med status per lift och område).
- **Grenen `utan-nat` sammanslagen 13 dec 2026** (användarens godkännande): reservdatan borttagen, raden utan ny data, Open-Meteo-kontrollen i `test_sidan.py` och `dal` för Tänndalen och Furano (avsnitt 4, Hämtning). Följ de första dagarna att workflowens körningar lyckas utan steget för reservdatan. Från granskningen samma dag, inte byggt: dela `update_data.py` per källtyp först när den passerar ca 2 000 rader (tolkarna ska då anropa `common.get`, så att testernas `mock.patch.object` fortfarande träffar); Hemsedal på toppnivå i `data.json` får vara kvar; arkivera `wxlog.json` som `wxlog-2026-27.json` vid säsongsslut (skrapan börjar en ny fil och hämtar 30 dygn bakåt).
- **Besöksstatistik** (undersökt 10 dec 2026, användaren avvaktar): finns inte i dag. GitHub Pages räknar inga besök, och sidan har ingen mätning. GitHubs trafik-API (`gh api repos/johronski/hemsedal-snow/traffic/views`, fungerar med sessionens behörighet) gäller bara repot på github.com (14 dagar: 19 visningar, 1 unik = användaren). `traffic/clones` (ca 2 000) är workflowens körningar, inte besökare. Förslag om användaren vill: GoatCounter (gratis för icke-kommersiellt bruk, inga kakor, ingen samtyckesruta; användaren skapar kontot). Alternativ: Cloudflare Web Analytics (gratis, kakfri, inriktad på prestanda). Att tänka på: ortbyte sker utan omladdning (`setOrt`), så sidan måste skicka en egen träff per ort (t.ex. `/?ort=niseko`) även vid byte; träffar utan nät i appen försvinner; reklamblockerare ger för låga siffror; en rad i sidfoten om att besök räknas anonymt. Bygg på en gren.
- Gruppera öppna nedfarter i Hemsedal efter område eller lift (kräver en egen tabell, SkiStars statussida grupperar inte).
- Trysil: fråga SkiStar om SnowGraph per område visar pistmaskinens snitt eller terrängsensorn; gäller det pisterna kan rubriken säga ”i pisterna”.
- Tänndalen: säsongsgraf (bara SLAO:s historik från 4 dec 2026).
- Förnya GitHub-nyckeln för cron-job.org innan den går ut (1 år).
- Uppdatera öppettider och säsong för alla orter inför 2027/28.
- Grenar som användaren ska ta bort på GitHub: `morgonkoll`, `probe-tanndalen`, `probe-pistkarta`, `foret-hojd`, `vader-dal`, `niseko`, `niseko-ux`, `omraden`, `omraden-sol`, `niseko-sortering`, `probe-klappen`, `probe-furano`, `lavin`, `are`, `underhall`, `orter-konfig`, `utan-nat`.
