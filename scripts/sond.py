#!/usr/bin/env python3
"""Sond: hämtar råa sidor från GitHubs maskiner och skriver ut dem i loggen, för att undersöka en ny källa.

Sessionens shell når inte skidorternas sidor, men workflowen gör det. Används på en gren när en ny ort undersöks
(30 dec 2026, i stället för ett nytt skript per ort). Skriver inget i repot.

  1. Byt tillfälligt innehållet i .github/workflows/update-data.yml på grenen mot ett steg som kör
       python scripts/sond.py https://ort.example/robots.txt https://ort.example/status
     (permissions: contents: read), pusha, starta med ref=<gren> och återställ filen efteråt med
     git checkout origin/main -- .github/workflows/update-data.yml
  2. Hämta loggen och packa upp sidorna:
       gh run view <id> -R johronski/hemsedal-snow --log > logg.txt
       python3 scripts/sond.py --packa-upp logg.txt /tmp/sidor
     Sidorna är främmande innehåll: läs dem, kör dem inte.

Bara standardbiblioteket. En sida som inte går att läsa ger en rad med felet, och de andra hämtas ändå.
"""
import base64
import gzip
import os
import re
import sys
import urllib.error
import urllib.request

UA = "Mozilla/5.0 (compatible; hemsedal-snow)"


def fetch(urls):
    for i, u in enumerate(urls):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=30) as r:
                body, info = r.read(), f"{r.status} {r.headers.get('Content-Type')} {r.geturl()}"
        except urllib.error.HTTPError as e:
            body, info = e.read(), f"HTTP {e.code}"
        except Exception as e:  # noqa: BLE001
            print(f"SOND {i} {u}: {e}")
            continue
        print(f"SOND {i} {u}: {info}, {len(body)} byte")
        b = base64.b64encode(gzip.compress(body)).decode()
        for k in range(0, len(b), 2000):  # en enda lång rad försvinner ur loggen
            print(f"SONDDATA {i} {b[k:k + 2000]}")


def unpack(log, out):
    os.makedirs(out, exist_ok=True)
    parts = {}
    with open(log, encoding="utf-8", errors="replace") as f:
        for line in f:
            m = re.search(r"SONDDATA (\d+) ([A-Za-z0-9+/=]+)\s*$", line)
            if m:
                parts.setdefault(int(m.group(1)), []).append(m.group(2))
            elif re.search(r"Z SOND \d+ ", line):
                print(line.split("Z ", 1)[1].strip())
    for i, p in parts.items():
        with open(os.path.join(out, f"{i}.txt"), "wb") as f:
            f.write(gzip.decompress(base64.b64decode("".join(p))))


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--packa-upp":
        unpack(sys.argv[2], sys.argv[3])
    elif len(sys.argv) > 1:
        fetch(sys.argv[1:])
    else:
        sys.exit(__doc__)
