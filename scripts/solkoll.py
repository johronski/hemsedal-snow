#!/usr/bin/env python3
"""Solkontroll för nedfarter (12 dec 2026): solminuter med klart väder enligt sidans regel.

Per kvart 09:00–15:30 i ortens tid, den 15 dec, 15 jan, 15 feb och 15 mar: andelen av nedfartens punkter där solen står
över horisontprofilen och sluttningen lutar mot solen (som sidans sunWindow, utan moln). Används för att kontrollera en
bedömd placering (osm_ids, along_lift, same_as, line_between) mot grannar på samma sluttning: avviker den kraftigt är
placeringen troligen fel (CLAUDE.md avsnitt 4, Terrängdata). * = bedömt läge (terrängfilens approx).

  python3 scripts/solkoll.py tanndalen                       alla nedfarter i orten
  python3 scripts/solkoll.py tanndalen "47 Komfort" "48 Headstråket"   bara de namnen
  python3 scripts/solkoll.py tanndalen --approx              bara de bedömda

Bara standardbiblioteket. Förenklad NOAA-algoritm med refraktion, som sidan; skiljer någon minut från sidan.
"""
import datetime as dt
import json
import math
import os
import sys
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import orter_cfg  # noqa: E402

RAD = math.pi / 180
DAYS = ((2026, 12), (2027, 1), (2027, 2), (2027, 3))


def sunpos(t, lat, lon):
    """Solens höjd och riktning (grader, 0 = norr) vid tiden t (UTC)."""
    n = t.timestamp() / 86400 + 2440587.5 - 2451545.0
    L = (280.46 + 0.9856474 * n) % 360
    g = (357.528 + 0.9856003 * n) % 360
    lam = L + 1.915 * math.sin(g * RAD) + 0.02 * math.sin(2 * g * RAD)
    eps = 23.439 - 0.0000004 * n
    dec = math.asin(math.sin(eps * RAD) * math.sin(lam * RAD))
    ra = math.atan2(math.cos(eps * RAD) * math.sin(lam * RAD), math.cos(lam * RAD))
    ha = ((280.46061837 + 360.98564736629 * n) % 360 + lon - ra / RAD) * RAD
    alt = math.asin(math.sin(lat * RAD) * math.sin(dec) + math.cos(lat * RAD) * math.cos(dec) * math.cos(ha))
    az = math.atan2(-math.sin(ha), math.tan(dec) * math.cos(lat * RAD) - math.sin(lat * RAD) * math.cos(ha))
    a = alt / RAD
    if a > -1:
        a += 1.02 / math.tan((a + 10.3 / (a + 5.11)) * RAD) / 60  # refraktion
    return a, (az / RAD) % 360


def minutes(pts, day, tz):
    tot = 0
    for q in range(26):  # kvartar 09:00–15:30, mitt i kvarten
        lt = dt.datetime.combine(day, dt.time(9, 0), tzinfo=tz) + dt.timedelta(minutes=15 * q + 7.5)
        lit = 0
        for p in pts:
            alt, az = sunpos(lt.astimezone(dt.timezone.utc), p["lat"], p["lon"])
            inc = math.cos(p["s"] * RAD) * math.sin(alt * RAD) + math.sin(p["s"] * RAD) * math.cos(alt * RAD) * math.cos((az - p["a"]) * RAD)
            if alt > p["h"][int(round(az / 10)) % 36] / 10 and inc > 0:
                lit += 1
        tot += 15 * lit / len(pts)
    return round(tot)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print(__doc__)
        return 1
    c = orter_cfg.load(args[0])
    with open(os.path.join(orter_cfg.ROOT, c["terrang"]["fil"]), encoding="utf-8") as f:
        t = json.load(f)
    tz, approx = ZoneInfo(c["tidszon"]), set(t.get("approx", []))
    names = args[1:] or [n for n in t["slopes"] if "--approx" not in sys.argv or n in approx]
    print(f"{c['namn']}: solminuter med klart väder 09–15:30 den 15 dec / jan / feb / mar (* = bedömt läge)")
    for n in names:
        p = t["slopes"].get(n)
        if not p:
            print(f"  {n:38} (finns inte i terrängfilen)")
            continue
        ms = [minutes(p, dt.date(y, m, 15), tz) for y, m in DAYS]
        print(f"  {n:38} {'*' if n in approx else ' '} {p[0]['z']:>5}→{p[-1]['z']:<5} riktning {round(sum(q['a'] for q in p) / len(p)):>3}°"
              f"  {' / '.join(str(x) for x in ms)} min")
    return 0


if __name__ == "__main__":
    sys.exit(main())
