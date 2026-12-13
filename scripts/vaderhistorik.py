#!/usr/bin/env python3
"""Historiskt väder i väderloggens format (13 dec 2026), för att pröva föret mot rapporter från tidigare säsonger.

Hämtar Open-Meteos arkiv med tidigare prognoser (historical-forecast-api, samma modeller och timvärden som
sidan och väderloggen) för ortens tre höjder (topp, mitt, dal enligt wx_levels i update_data.py) och skriver
en fil i wxlog.json:s format, som foretkoll.py kan läsa med --wxlog <fil>.

Sessionens shell når inte Open-Meteo: kör skriptet i en sond på en gren (CLAUDE.md avsnitt 1, Sond på en gren)
med --skriv-ut, som skriver filen komprimerad i loggen mellan B64START och B64END, och plocka ut den:
  awk '/Z B64START\\r?$/{f=1;next}/Z B64END\\r?$/{f=0}f' logg | sed 's/^.*Z //' | tr -d '\\r\\n' | base64 -d | gunzip

  python3 scripts/vaderhistorik.py contamines 2024-12-01 2025-04-15 2025-11-15 2026-01-31 --ut rapporter/wx-contamines.json

En plats som inte är en ort (t.ex. en användarrapport från en annan backe): --punkter med höjderna och --tz,
  python3 scripts/vaderhistorik.py gastein 2025-01-05 2025-01-31 --tz Europe/Vienna \
      --punkter topp:47.098,13.096,2200 mitt:47.106,13.112,1600 dal:47.114,13.130,1050
"""
import base64
import gzip
import json
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import update_data as u  # noqa: E402

HOST = "https://historical-forecast-api.open-meteo.com/v1/forecast"


def url_for(ort, lat, lon, elev, a, b, tz=None):
    if ort in u.CFG:
        base = u.wx_url(u.meteo_for(ort), 1, lat, lon, elev)
    else:  # ingen ortfil: samma timvärden som väderloggen
        base = u.wx_url(u.meteo_url(lat, lon, elev, tz or "Europe/Oslo"), 1, lat, lon, elev)
    q = base.split("?", 1)[1]
    q = re.sub(r"&?(past_days|forecast_days)=\d+", "", q)
    return f"{HOST}?{q}&start_date={a}&end_date={b}"


def main():
    argv = sys.argv[1:]
    opt = lambda k: argv[argv.index(k) + 1] if k in argv else None
    out, tz = opt("--ut"), opt("--tz")
    pts = []
    if "--punkter" in argv:
        i = argv.index("--punkter") + 1
        while i < len(argv) and not argv[i].startswith("--"):
            pts.append(argv[i])
            i += 1
    args = [a for a in argv if not a.startswith("--") and a not in (out, tz) and a not in pts]
    ort, spans = args[0], list(zip(args[1::2], args[2::2]))
    if pts:
        levels = {p.split(":")[0]: tuple(p.split(":")[1].split(",")) for p in pts}
    else:
        levels = u.wx_levels(ort, u.meteo_for(ort))
    doc = {"keys": list(u.WX_KEYS), "source": "Open-Meteo historical-forecast-api", "orts": {ort: {}}, "tz": tz}
    for lv, (lat, lon, elev) in levels.items():
        hours = {}
        for a, b in spans:
            url = url_for(ort, lat, lon, elev, a, b, tz)
            print(f"{ort} {lv} {a}–{b}: {url}", file=sys.stderr)
            rows = u.wx_rows(u.get(url, timeout=60))
            print(f"  {len(rows)} timmar", file=sys.stderr)
            hours.update(rows)
            time.sleep(1)
        doc["orts"][ort][lv] = {"lat": lat, "lon": lon, "elev": elev, "hours": hours}
    raw = json.dumps(doc, separators=(",", ":"))
    if out:
        os.makedirs(os.path.dirname(os.path.join(ROOT, out)) or ".", exist_ok=True)
        with open(os.path.join(ROOT, out), "w", encoding="utf-8") as f:
            f.write(raw + "\n")
    if "--skriv-ut" in sys.argv:
        b64 = base64.b64encode(gzip.compress(raw.encode())).decode()
        print("B64START")
        for i in range(0, len(b64), 2000):
            print(b64[i:i + 2000])
        print("B64END")


if __name__ == "__main__":
    main()
