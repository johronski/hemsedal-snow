#!/usr/bin/env python3
"""Ögonblicksbilder av sidan: synlig text per ort, tid och bredd, jämförd med tests/snapshots/.

Sidan körs lokalt (http.server) i Chromium via Playwright med fast klocka, tests/fixtures/data.json och
påhittade svar från Open-Meteo och GitHub, så att resultatet bara beror på koden och terrängfilerna.
Kontrollerar också skriptfel och att sidan inte är bredare än skärmen.

  python3 tests/test_sidan.py            jämför (exit 1 vid skillnad)
  python3 tests/test_sidan.py --update   skriv nya ögonblicksbilder (granska diffen i git innan commit)
  python3 tests/test_sidan.py are klappen  bara de orterna

En avsedd ändring på sidan ger skillnader: granska dem och kör --update. Ändras terrängfiler eller
fixturen (tests/fixtures/data.json) ändras också bilderna. Byt fixturen bara med avsikt (cp data.json …).
Kräver Playwright med Chromium (/opt/pw-browsers i Claude-sessionerna).
"""
import datetime as dt
import difflib
import functools
import hashlib
import http.server
import json
import math
import os
import re
import sys
import threading
import urllib.parse
from zoneinfo import ZoneInfo

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SNAP = os.path.join(ROOT, "tests", "snapshots")
FIXTURE = os.path.join(ROOT, "tests", "fixtures", "data.json")
PORT = 18765
SE = ZoneInfo("Europe/Stockholm")
# Svensk tid. dag: Europa öppet, kvällsåkning i Niseko. kvall: Åre bys kvällsåkning (måndag), Japan natt.
# natt: Japan förmiddag, Europa stängt.
TIMES = {"dag": dt.datetime(2026, 12, 14, 11, 0, tzinfo=SE), "kvall": dt.datetime(2026, 12, 14, 19, 30, tzinfo=SE),
         "natt": dt.datetime(2026, 12, 15, 2, 30, tzinfo=SE)}
CASES = [("dag", 390), ("kvall", 390), ("natt", 390), ("dag", 1280)]


def orter():
    with open(os.path.join(ROOT, "orter.json"), encoding="utf-8") as f:
        return [o["id"] for o in json.load(f)["orter"]]


def val(key, i, lo, hi):
    """Påhittat men stabilt värde mellan lo och hi."""
    h = int(hashlib.md5(f"{key}:{i}".encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    return round(lo + (hi - lo) * (0.5 + 0.5 * math.sin(i / 5 + h * 6)), 1)


def meteo(url, now):
    """Svar som Open-Meteo: timvärden från midnatt past_days bakåt, dygnsvärden om daily efterfrågas."""
    q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
    tz = ZoneInfo(q.get("timezone", "GMT"))
    past, days = int(q.get("past_days", 0)), int(q.get("forecast_days", 7))
    start = dt.datetime.combine(now.astimezone(tz).date() - dt.timedelta(days=past), dt.time())
    n = (past + days) * 24
    hours = [(start + dt.timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(n)]
    rng = {"temperature_2m": (-14, 2), "apparent_temperature": (-20, -1), "wind_speed_10m": (0, 16),
           "wind_gusts_10m": (2, 27), "wind_direction_10m": (0, 359), "cloud_cover": (0, 100),
           "snowfall": (0, 1.2), "rain": (0, 0.4)}
    seed = q.get("latitude", "") + q.get("elevation", "")
    out = {"hourly": {"time": hours}}
    for v in q.get("hourly", "").split(","):
        if v:
            lo, hi = rng.get(v, (0, 10))
            out["hourly"][v] = [val(seed + v, i, lo, hi) for i in range(n)]
    if "daily" in q:
        d = [(start + dt.timedelta(days=past + i)).strftime("%Y-%m-%d") for i in range(days)]
        out["daily"] = {"time": d, "snowfall_sum": [val(seed + "s", i, 0, 9) for i in range(days)],
                        "temperature_2m_max": [val(seed + "x", i, -8, 3) for i in range(days)],
                        "temperature_2m_min": [val(seed + "n", i, -18, -6) for i in range(days)],
                        "wind_speed_10m_max": [val(seed + "w", i, 3, 14) for i in range(days)],
                        "wind_gusts_10m_max": [val(seed + "g", i, 8, 26) for i in range(days)]}
    return out


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    s = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def shoot(browser, ort, when, width, fixture, fetched):
    now = TIMES[when]
    ctx = browser.new_context(viewport={"width": width, "height": 900}, timezone_id="Europe/Stockholm",
                              locale="sv-SE", service_workers="block")
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def om(route, request):
        route.fulfill(status=200, content_type="application/json", body=json.dumps(meteo(request.url, now)))
    page.route("https://api.open-meteo.com/**", om)
    page.route("https://api.github.com/**", lambda route, request: route.fulfill(
        status=200, content_type="application/json",
        body=json.dumps({"workflow_runs": [{"updated_at": fetched}]})))
    page.route(f"http://127.0.0.1:{PORT}/data.json*", lambda route, request: route.fulfill(
        status=200, content_type="application/json", body=fixture))
    page.clock.set_fixed_time(now)
    page.goto(f"http://127.0.0.1:{PORT}/index.html?ort={ort}")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)
    text = page.evaluate("document.body.innerText")
    wide = page.evaluate("document.documentElement.scrollWidth")
    ctx.close()
    text = re.sub(r"Sidans version:[^\n]*", "Sidans version: –", text)
    text = "\n".join(x.rstrip() for x in text.splitlines() if x.strip()) + "\n"
    problems = [f"skriptfel: {e}" for e in errors]
    if wide > width:
        problems.append(f"sidan är {wide - width} px för bred")
    return text, problems


def main():
    update = "--update" in sys.argv
    only = [a for a in sys.argv[1:] if not a.startswith("--")]
    with open(FIXTURE, encoding="utf-8") as f:
        fixture = f.read()
    fetched = dt.datetime.fromisoformat(json.loads(fixture)["fetched"]).astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    os.makedirs(SNAP, exist_ok=True)
    srv = serve()
    fails = 0
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for ort in [o for o in orter() if not only or o in only]:
                for when, width in CASES:
                    name = f"{ort}-{when}-{width}.txt"
                    text, problems = shoot(browser, ort, when, width, fixture, fetched)
                    path = os.path.join(SNAP, name)
                    for pr in problems:
                        print(f"FEL {name}: {pr}")
                        fails += 1
                    if update:
                        with open(path, "w", encoding="utf-8") as f:
                            f.write(text)
                        continue
                    old = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
                    if old != text:
                        fails += 1
                        diff = list(difflib.unified_diff(old.splitlines(), text.splitlines(), "förut", "nu", lineterm="", n=1))
                        print(f"SKILLNAD {name}" + (" (ny bild saknas, kör --update)" if not old else ""))
                        print("\n".join(diff[:40]) + ("\n…" if len(diff) > 40 else ""))
            browser.close()
    finally:
        srv.shutdown()
    print(("Ögonblicksbilderna skrivna." if update else "Sidan: inga skillnader.") if not fails else f"{fails} fel eller skillnader.")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
