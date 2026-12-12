# Kläppen

Fakta, källor och beslut för orten (flyttat ur CLAUDE.md 12 dec 2026). Gemensamma delar: CLAUDE.md.


- **Källa**: `https://www.klappen.se/en/klappen-today/` (ren HTML; robots.txt stänger bara `/umbraco/`): status, snödjup pist/terräng/nysnö och antal öppna. 41 nedfarter (”1 Skidskolebacken”), 22 liftar. Ingen tid för statusen (”Updated” gäller infotexten), så sidan visar ”Enligt Kläppen, hämtat …” och ”sidan anger ingen tid”. Inget SLAO-flöde hittat.
- **HTML:en ändrades 7 dec 2026** (0 rader i två dygn): raden är `<div class="facility-row status-closed">`, pistmarkeringen `<span class="piste-marking-container"><span class="piste-marking green">…` (`green`/färg, `lift`, `offpist`, `ski`), namnet i `<div class="facility-text"><p>`, statusikonen `<img class="facility-status" src="…/cross-red.svg" alt="Closed" />` (`check-green` = öppen). Skidvägarna S01–S16 (`skiTransportRoute`) tas inte med. ”Expected to open 11 December” (`facility-message forecast`) används inte. `parse_klappen()` godtar gamla och nya formen (rättat 9 dec via sonden `probe-klappen`).
- **Lifttyper** finns inte på sidan: `KL_TYPES` i `update_data.py` kommer från OSM. Gladan är enda stolliften (uppåt österut, 101°); Domherren Norr och Syd är replift (rope_tow).
- **Öppettider 2026/27** (`oppettider` i `orter/klappen.jsonc`, `klappen.se/om-klappen/oppettider/liftarnas/`): säsong 11 dec–4 apr; 09–15:30 till 7 feb, 09–16:30 8 feb–4 apr; julafton 09–15:30. Gondolen, Beckasin, Ripan södra och Ärlan till 18:00 (Ärlan 10–18) som förlängd åkning (`ext`); nedräkningen går till ordinarie stängning (användarens beslut).
- **Prognos**: lat 61.04, lon 13.33, höjd 600 m (toppen 657 m).
- **Terräng**: två höjdrutor (N60 och N61). 40 av 41 nedfarter (saknas 10 Skogssnigeln). 12 dec 2026 placerades snowparken 36–39 längs Gladan (liften A) och 41 Blue Line som 40 Blåvingen, med pistkartan 2026/27 (Drive: klappen-2026-27.webp; kartan ses från väster, söder till höger). Solen stämmer med grannarna 31 Lostupet och 29 Race Arena (västvänt); 18 av 22 liftar (saknas Beckasin och Falken Norr/Syd).
- **Pistkarta**: `klappen.se/media/fo0mdpjo/pistkarta-klappens-skidomrad.pdf`. Ingen regional lavinprognos: lavinprognoser.se täcker inte Dalarna (Naturvårdsverket prioriterar andra områden, SVT). Sidan säger det i `#aval` (`AVAL_NO`).
- **data.json** `klappen{lifts, slopes, status, snow{slope,terrain,new24}, …}`.
