#!/usr/bin/env python3
"""Väderpunkter (topp, mitt, dal) ur en lifts stationer i OpenStreetMap (13 dec 2026), för vaderhistorik.py --punkter.

Används när en användarrapport gäller en backe utan ortfil (Bad Gastein): i stället för uppskattade lägen tas liftens
ändar och mellanstationer ur OSM (Overpass), och höjden ur Open-Meteos höjd-API (samma höjdmodell som vädret).
Skriver en rad för --punkter: "topp:lat,lon,höjd mitt:… dal:…" (mitt = stationen närmast mitt emellan). Sessionens
shell når varken Overpass eller Open-Meteo: kör i en sond (CLAUDE.md avsnitt 1).

  python3 scripts/liftpunkter.py "Stubnerkogel" 47.105 13.115 [radie i m, standard 4000]
"""
import json
import re
import sys
import time
import urllib.parse
import urllib.request

OVERPASS = ("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter",
            "https://overpass.private.coffee/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter")


def get(url, data=None, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": "hemsedal-snow (github.com/johronski)"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode()
        except Exception as e:  # noqa: BLE001 - nästa försök eller spegel
            print(f"  {url[:60]}: {e}", file=sys.stderr)
            time.sleep(3)
    return None


def main():
    name, lat, lon = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
    rad = int(sys.argv[4]) if len(sys.argv) > 4 else 4000
    q = f'[out:json][timeout:60];way(around:{rad},{lat},{lon})["aerialway"]["name"~"{name}",i];out geom;'
    ways = None
    for m in OVERPASS * 2:  # speglarna svarar ibland 502/504 eller HTML (CLAUDE.md avsnitt 7)
        raw = get(m, urllib.parse.urlencode({"data": q}).encode(), tries=1)
        try:
            ways = json.loads(raw)["elements"]
            break
        except (TypeError, ValueError, KeyError):
            print(f"  {m}: inget JSON-svar: {(raw or '')[:200]!r}", file=sys.stderr)
            time.sleep(5)
    if ways is None:
        sys.exit("Overpass svarade inte")
    ends = []
    for w in ways:
        g = w.get("geometry") or []
        print(f"  OSM {w['id']} {w['tags'].get('name')} ({w['tags'].get('aerialway')}), {len(g)} punkter", file=sys.stderr)
        for p in (g[0], g[-1]) if g else ():
            if not any(abs(p["lat"] - a) < 0.001 and abs(p["lon"] - b) < 0.001 for a, b in ends):
                ends.append((p["lat"], p["lon"]))
    if len(ends) < 2:
        sys.exit("Hittade inte liften")
    el = json.loads(get("https://api.open-meteo.com/v1/elevation?latitude=" + ",".join(f"{a:.5f}" for a, _ in ends)
                        + "&longitude=" + ",".join(f"{b:.5f}" for _, b in ends)))["elevation"]
    pts = sorted(zip(el, ends))
    for z, (a, b) in pts:
        print(f"  station {a:.5f},{b:.5f} {z:.0f} m", file=sys.stderr)
    lo, hi = pts[0], pts[-1]
    mid = min(pts[1:-1] or [pts[len(pts) // 2]], key=lambda p: abs(p[0] - (lo[0] + hi[0]) / 2))
    f = lambda k, p: f"{k}:{p[1][0]:.4f},{p[1][1]:.4f},{p[0]:.0f}"
    print(" ".join((f("topp", hi), f("mitt", mid), f("dal", lo))))


if __name__ == "__main__":
    main()
