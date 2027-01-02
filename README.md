# Snö- och solläget

En enkel webbsida som visar vad som är öppet just nu i Hemsedal, Tänndalen, Åre, Kläppen, Trysil, Les Contamines, Niseko, Furano, Kiroro och Tomamu: liftar och nedfarter, snödjup, nedräkning till öppning eller stängning, prognos vid toppen och ungefär hur mycket sol varje nedfart får.

**Öppna sidan:** https://johronski.github.io/hemsedal-snow/

## Så uppdateras sidan

- `scripts/update_data.py` läser snödjup, nysnö och status för liftar och nedfarter från [SkiStar](https://www.skistar.com/en/ski-destinations/hemsedal/winter-in-hemsedal/weather-and-slopes/) och en femdagarsprognos för toppen från [Open-Meteo](https://open-meteo.com/) (CC BY 4.0). Allt sparas i `data.json`.
- Workflowen `.github/workflows/update-data.yml` kör skriptet varje timme. Den startas av en extern tjänst (cron-job.org), eftersom GitHubs eget schema inte startade.
- Sidan läser `data.json` när den öppnas och hämtar prognosen direkt från Open-Meteo. Om en källa inte svarar behålls de senaste värdena.
- Kör manuellt: fliken Actions → ”Uppdatera snödata” → Run workflow.

## Filer

- `index.html` – hela sidan: HTML, CSS och skript, med kommentarer.
- `data.json` – data från skriptet. Redigera inte för hand.
- `terrain.json` – lutning, väderstreck och horisont per nedfart, för solberäkningen. Byggs sällan med `scripts/build_terrain.py`.
- `CLAUDE.md` – beslut, erfarenheter och hur man testar.

## Bra att veta

- Sidan länkar till SkiStars officiella pistkarta och webbkameror i stället för att visa egna.
- Öppettiderna ligger i `HOURS` överst i skriptet i `index.html` och måste uppdateras inför varje säsong.
- Om SkiStar ändrar sin sida kan skriptet sluta hitta värdena. Då syns det i Actions-loggen (”SkiStar misslyckades”), och sidan varnar för att datan kan vara inaktuell.
