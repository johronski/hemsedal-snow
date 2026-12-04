# Hemsedal-sidan: bygge, beslut och erfarenheter

Hobbyprojekt. Sidan visar vänner vad som är öppet och hur mycket snö det är i Hemsedal just nu.

- Publik sida: https://johronski.github.io/hemsedal-snow/
- Repo: github.com/johronski/hemsedal-snow (publikt, GitHub Pages från `main` / rot)
- Språk: svensk text på sidan, i commits och i kommentarer.

## Filer

| Fil | Vad |
|---|---|
| `index.html` | Hela sidan i en fil: HTML, CSS och JS. Läser `data.json` med fetch, annars reservdata i `<script id="fallback">`. |
| `data.json` | Data som skriptet skriver. Redigera inte för hand. |
| `scripts/update_data.py` | Bara standardbiblioteket. Skrapar SkiStar och hämtar prognos från Open-Meteo. |
| `scripts/embed_fallback.py` | Lägger in `data.json` som reservdata i `index.html`. Kör efter varje ändring av sidan. |
| `.github/workflows/update-data.yml` | Kör skripten varje timme (`17 * * * *`) och manuellt. Committar `data.json` och `index.html` om något ändrats. |

## Datakällor

- **SkiStar** `…/hemsedal/winter-in-hemsedal/weather-and-slopes/`:
  - snödjup för terräng och nedfarter, samt nysnö 24/72 h;
  - ”Updated: Today HH:MM”, där Today, Yesterday och ”30 Nov” tolkas;
  - öppna liftar och nedfarter (X / Y);
  - status per namn: Open, Closed, On hold, Partially open.
- **Open-Meteo**: femdagarsprognos med lat 60.85, lon 8.50 och höjd 1450. Hämtar snöfall, max/min-temperatur, maxvind och byar i m/s.
- **Freeride.se**: förra säsongens snödjup (`lastSeason`). Värdena är statiska.
- Fält i `data.json`:
  - `names`, `slopes` (n, d = g/b/r/k/o), `lifts` (n, t), `season` (open/close);
  - `skistar{…}`, `forecast[{date,snow,tmax,tmin,wind,gust}]`;
  - `lastSeason`, `history` (en post per dag);
  - `fetched`, `forecastFetched`, `sourcesOk`.

## Skriptets regler

- Om en källa fallerar behålls de gamla värdena.
- Filen skrivs bara när datan har ändrats. Tidsstämplarna räknas inte som ändring.
- Exit-kod 2 betyder att SkiStar inte gick att läsa. Workflowen committar ändå, till exempel en ny prognos, men markerar körningen som misslyckad. Sidan räknar bara lyckade körningar som en färsk kontroll.

## Sidans logik (index.html)

- **Tid**: allt räknas i Oslo-tid (”väggtid”) via `Intl` med `Europe/Oslo`, oavsett var besökaren är.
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
- **GitHubs API** (60 anrop/h per IP) anropas bara när `data.json` är äldre än 70 min, och högst var 15:e minut per enhet. Svaret cachas i localStorage.
- **Stängd backe**: rutor och listor märks ”senaste rapport” och visas i neutral färg. ”Bara öppna” är förvalt bara när backen är öppen, och besökarens eget val sparas.
- **Listor**: öppna sorteras först. På mobil fälls bara stängda ihop (”Visa N stängda”), öppna visas alltid. Filter med 0 träffar döljs.
- Sidan hämtar ny data var 10:e minut och när fliken blir synlig igen.

## Designbeslut

- **Ljus skandinavisk palett** (CSS-variabler med `light-dark()`). Varje par är kontrollerat mot WCAG AA:
  - snövit bakgrund `#F7F6F2`, rubrikyta i fjällhimmel `#E4EEF3`, skiffertext `#1F2D38`;
  - fjordblå knapp `#3B6E8F`, falurött `#A23B2E` som accent, grangrönt `#2F6B4F` för Öppen.
- **Pistfärgerna** följer norsk standard men är dämpade: grön `#2E8B57`, blå `#2F6DB5`, röd `#C8372D`, svart `#1F2D38`. Park är ockra `#B7862B`.
- **Liftar** visas som grå ring, alltså skiljer formen och inte färgen.
- **Ingen egen pistkarta.** Officiella bilder får inte bäddas in, och en egen skiss vilseledde. Sidan länkar till SkiStars karta.
- Snödjupet visas bara en gång på mobilens första skärm, i rubriken. Snöstaven syns bara på dator.
- Hårt mellanslag (` `) mellan tal och enhet, riktiga minustecken i temperaturer, ordet ”nedfarter” överallt.
- Systemtypsnitt, inga externa typsnitt. Svårighetsgraden finns som skärmläsartext. Klickytor är minst 44 px.

## Arbetssätt för Claude-sessioner

- Sessionen kan pusha till repot men kan inte skapa repon, slå på Pages eller använda GraphQL.
- Starta workflowen via REST:
  `gh api repos/johronski/hemsedal-snow/actions/workflows/update-data.yml/dispatches -X POST -f ref=main`
- Se körningar: `gh api repos/johronski/hemsedal-snow/actions/runs --jq '.workflow_runs[:5][]|[.event,.status,.conclusion,.created_at]|@tsv'`
- Sessionens nätverk når inte SkiStar, Open-Meteo eller github.io. Testa skraparen genom att köra workflowen och läsa loggen (`gh run view <id> -R johronski/hemsedal-snow --log`).
- **Testa sidan lokalt** med `python3 -m http.server 8765` och Playwright (Chromium finns i `/opt/pw-browsers`):
  - mobil 390 px och dator, ljust och mörkt läge;
  - simulera tider med `page.clock.set_fixed_time(...)`: öppet, stängt, före säsongen, julafton, tidig åkning och non-stop;
  - kontrollera att `scrollWidth` är 390 på mobil och att det inte finns några skriptfel.
- Efter ändring i `index.html`: kör `python3 scripts/embed_fallback.py` innan commit.
- Workflowen committar `data.json` varje gång datan ändras. Hämta därför alltid (`git pull`) före ändringar.

## Erfarenheter

- **Den schemalagda körningen startade inte** de första timmarna efter att workflowen lades till (4 dec 2026), bara manuella körningar gick. Det är vanligt att GitHub fördröjer nya scheman. Om det består: byt cron-minut och pusha workflow-filen igen, så registreras schemat på nytt. Annars krävs en extern trigger.
- `[hidden]` slås ut av egna `display`-regler. Därför finns `[hidden]{display:none!important}`.
- Klassnamn kan krocka mellan sektioner, som när `.now` användes både i rubriken och i säsongsraderna. Välj unika namn.
- SkiStar verkar mäta snön en gång på morgonen. Varningen bygger därför på när vi senast kontrollerade, inte på mättiden.
- En lyckad körning betydde tidigare inte att SkiStar lästes. Därav exit-koden och den misslyckade körningen.

## Kvar att göra / idéer

- Bekräfta att det schemalagda jobbet går av sig självt.
- Uppdatera `HOURS` och `season` inför 2027/28.
