# Tomamu

Fakta, källor och beslut för orten (30 dec 2026). Gemensamma delar: CLAUDE.md.

- **Beslut** (användaren 30 dec 2026: ”jag skall själv till tomamu. bygg på testlänk”): byggt på `claude/project-thread-q360pc`. Sist i väljaren, så att de andra orterna behåller sin plats. Inga områden: 6 liftar är få, och nummerordningen håller ihop de två bergen (1–17 Tomamu Mountain, 18–29 Tower Mountain).
- **Källa**: `https://www.snowtomamu.jp/winter/en/ski/ski-slope/condition/` (engelska; ren HTML från WordPress). robots.txt stänger bara `/wp-admin/`.
  - **Liftarna** (6): statusen står bara som klass på namnet i kartan, `lift-name tower is-stopped`. Klasserna finns i `/assets/ski/css/condition.css`: `is-running` (i drift), `is-schedule` (väntas gå → ”Öppnar snart”), `is-survey` (vädret undersöks → ”Pausad”), `is-tempstop` (tillfälligt stopp → ”Pausad”), `is-stopped` (stängd, också efter stängning). Sedda med riktig data: `is-stopped` (30 dec 2026 kl. 19 japansk tid) och `is-running` (31 dec kl. 09:20, alla sex); övriga är provade med påhittade utdrag. Okända klasser loggas och räknas som stängda. Sidan anger inga tider per lift för dagen.
  - **Nedfarterna** (29): namn, nummer, `is-running`/`is-stopped` och ”Groomed/Ungroomed/Partly Groomed [Night/Early Morning/Daytime]” (när den pistades, inte kvällsåkning). Opistad och delvis pistad får noten ”Opistad (helt eller delvis)”. Svårigheten ur kartans klass: `lv00` First Timer och `lv01` Beginner → grön, `lv02` → röd, `lv03` → svart. Nedfarternas status ändras inte på kvällen, bara liftarnas.
  - Källan skriver ”hotaru street”, pistkartan ”Hotalu Street” (`TO_NAMES`).
  - **Snön**: snödjup på toppen och vid basen, nysnö 24 h (en siffra, sidan säger inte var den mäts) och snökvalitet. Tre tider: väder och snö (`snow.updated`, flera gånger per dag), liftarna (`updated`) och nedfarterna (ca kl. 04, sparas inte).
  - TOMAMU Slopestyle Park, Adventure Mountain och pudderområdet (kräver anmälan) är inte med.
  - Datumen skrivs ibland utan nollor (”2027.1.2”, tidigare ”2026.12.30”). Tolken krävde två siffror och läste ingen snö från nyår; rättat 2 jan 2027.
  - Nysnö 20–29 dec 2026 och 1–2 jan 2027 är hämtad från powder.zone, se `rapporter/nysno-historik.json`.
- `sourcesOk`: `tomamu`, `tomamu-snow`, `open-meteo`. Dalen saknar egen nysnö, så föret i dalen använder ortens enda siffra.
- **Färgerna**: grön, röd, svart som de andra japanska orterna. Tomamus karta ritar medel i blått, vilket noten under listorna säger; på sidan betyder blått ”lätt”.
- **Öppettider 2026/27** (`/winter/en/ski/ski-slope/`, läst 30 dec 2026): 1 dec–5 apr. Sidan visar 09:00–15:30 och kvällsåkning till 18:00 26 dec–31 mar (`x: true`).
  - UNKAI Gondola 09:00–15:00 (1–25 dec och 1–5 apr), annars till 15:30; 20 jan–10 feb går den från 07:45 men inte för skidåkare före 09:00. Tomamu Express 09:00–15:30 och Powder Express 09:30–15:30, båda till 31 mar. Romance Chair 09:00–16:00, från 26 dec 16:30, till 31 mar. Tower Express 08:45–15:30, 26 dec–31 mar till 18:00. Nipo Chair 09:00–16:00, 26 dec–31 mar till 17:00, i april till 15:30.
  - Inga avvikande tider för helgdagar hittade.
- **Prognos**: Powder Express topp, 43.0782/142.5973, 1171 m (ortens höjd för högsta åkbara punkten; 1174 m i GLO-90; berget är 1 239 m). Dalen: 43.0657/142.6238, 591 m.
- **Terräng**: 29 av 29 nedfarter och 6 av 6 liftar, alla på namn i OSM; inget är bedömt. Backarna vetter mot öst och syd, så klart väder ger sol nästan hela dagen.
  - Upplysta (`lit_add`): pistkartans gula ”Nighttime Slopes”: 22, 23, 24, 25, 27, 28 och 29. OSM har bara 22, 24 och 25.
- **Lavin**: ingen prognos. Japan Avalanche Networks sex områden (läst 30 dec 2026) är Hakuba, Myoko, Kagura Tanigawa Hotaka, Central Hokkaido, SW Hokkaido och Tateyama. Central Hokkaido gäller Tokachi, Daisetsuzan och norra Yubari-kedjan med Furano (Hokkaido Wilds); Tomamu nämns inte.
- **Pistkarta** från användaren 30 dec 2026 (engelsk PDF 2026/27, bara bild, läggs inte i repot). Länk: `/assets/ski/pdf/areamap/map2627-en-02.pdf`. Ingen webbkamerasida hittad.
- **data.json** `tomamu{lifts[{n,t,s}], slopes[{n,d}], status, notes, updated, liftsOpen/Total, slopesOpen/Total, snow{slope,slope2,new24,quality,updated}, newSnow, history, forecast, hourly, …}`.
