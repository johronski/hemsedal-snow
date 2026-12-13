#!/usr/bin/env python3
"""Historiskt väder i väderloggens format (13 dec 2026), för att pröva föret mot rapporter från tidigare säsonger.

Hämtar Open-Meteos arkiv med tidigare prognoser (historical-forecast-api, samma modeller och timvärden som
sidan och väderloggen) för ortens tre höjder (topp, mitt, dal enligt wx_levels i update_data.py) och skriver
en fil i wxlog.json:s format, som foretkoll.py kan läsa med --wxlog <fil>.

Sessionens shell når inte Open-Meteo: kör skriptet i en sond på en gren (CLAUDE.md avsnitt 1, Sond på en gren)
med --skriv-ut, som skriver filen komprimerad i loggen mellan B64START och B64END, och plocka ut den:
  awk '/Z B64START\\r?$/{f=1;next}/Z B64END\\r?$/{f=0}f' logg | sed 's/^.*Z //' | tr -d '\\r\\n' | base64 -d | gunzip

  python3 scripts/vaderhistorik.py contamines 2024-12-01 2025-04-15 2025-11-15 2026-01-31 --ut rapporter/wx-contamines.json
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


def url_for(ort, lat, lon, elev, a, b):
    base = u.wx_url(u.meteo_for(ort), 1, lat, lon, elev)
    q = base.split("?", 1)[1]
    q = re.sub(r"&?(past_days|forecast_days)=\d+", "", q)
    return f"{HOST}?{q}&start_date={a}&end_date={b}"


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    out = sys.argv[sys.argv.index("--ut") + 1] if "--ut" in sys.argv else None
    if out in args:
        args.remove(out)
    ort, spans = args[0], list(zip(args[1::2], args[2::2]))
    levels = u.wx_levels(ort, u.meteo_for(ort))
    doc = {"keys": list(u.WX_KEYS), "source": "Open-Meteo historical-forecast-api", "orts": {ort: {}}}
    for lv, (lat, lon, elev) in levels.items():
        hours = {}
        for a, b in spans:
            url = url_for(ort, lat, lon, elev, a, b)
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
