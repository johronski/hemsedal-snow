# Hemsedal – pistkarta och snödjup

En enkel webbsida med snödjup, säsongsstart, schematisk pistkarta och en sökbar lista över alla nedfarter och liftar i Hemsedal.

**Öppna sidan:** https://johronski.github.io/hemsedal-snow/

## Så uppdateras sidan

- GitHub Actions (`.github/workflows/update-data.yml`) kör `scripts/update_data.py` varje timme.
- Skriptet läser snödjup, nysnö och status för liftar och nedfarter från [SkiStar](https://www.skistar.com/en/ski-destinations/hemsedal/winter-in-hemsedal/weather-and-slopes/) och en femdagarsprognos för toppen från [Open-Meteo](https://open-meteo.com/) (CC BY 4.0). Allt sparas i `data.json`.
- Sidan läser `data.json` när den öppnas. Om en källa inte svarar behålls de senaste värdena.
- Kör manuellt: fliken Actions → "Uppdatera snödata" → Run workflow.

## Bra att veta

- Pistkartan är schematisk med ungefärliga positioner. Använd [SkiStars officiella pistkarta](https://www.skistar.com/en/ski-destinations/hemsedal/winter-in-hemsedal/piste-maps/) i backen.
- Om SkiStar ändrar sin sida kan skriptet sluta hitta värdena. Då syns det i Actions-loggen ("SkiStar misslyckades"), och sidan visar datumet för senaste lyckade mätning.
