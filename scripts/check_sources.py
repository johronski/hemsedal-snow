#!/usr/bin/env python3
"""Larm när en orts huvudkälla varit nere länge (12 dec 2026).

Läser failSince i data.json (skrivs av update_data.py: när ortens huvudkälla började fallera; Hemsedal på
toppnivå) och orternas namn i orter/<id>.jsonc. Workflowen kör skriptet efter varje uppdatering:
  - nere minst ALERT_H timmar och inget öppet ärende → öppnar issue ”Källa nere: <Ort>”
  - fungerar igen (ingen failSince) och ärendet är öppet → stänger det med en kommentar
Ärendena känns igen på titeln. Ett issue ger mejl om notiserna för repot är påslagna på GitHub.

  python3 scripts/check_sources.py           lista orter som är nere (ändrar inget)
  python3 scripts/check_sources.py --issues  öppna och stäng ärenden med gh (GH_TOKEN krävs)

Påverkar aldrig sidan eller data.json. Bara standardbiblioteket och gh.
"""
import datetime as dt
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALERT_H = float(os.environ.get("ALERT_H", "6"))
PREFIX = "Källa nere: "


def down(data, orter, now):
    """{ort-id: (namn, failSince, timmar)} för orter med failSince; nere[id][2] >= ALERT_H ger larm."""
    out = {}
    for o in orter:
        d = data if o["id"] == "hemsedal" else data.get(o["id"], {})
        since = d.get("failSince")
        if since:
            h = (now - dt.datetime.fromisoformat(since)).total_seconds() / 3600
            out[o["id"]] = (o["namn"], since, h)
    return out


def gh(*args):
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout


def main():
    with open(os.path.join(ROOT, "data.json"), encoding="utf-8") as f:
        data = json.load(f)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import orter_cfg
    orter = orter_cfg.all_orter()
    now = dt.datetime.now(dt.timezone.utc)
    nere = down(data, orter, now)
    for i, (n, since, h) in nere.items():
        print(f"{n}: nere sedan {since} ({h:.1f} h){' – larm' if h >= ALERT_H else ''}")
    if not nere:
        print("Alla huvudkällor fungerar.")
    if "--issues" not in sys.argv:
        return 0

    # REST-API (gh issue … går via GraphQL, som Claude-sessionerna inte når)
    repo = os.environ.get("GITHUB_REPOSITORY", "johronski/hemsedal-snow")
    run = "{}/{}/actions/runs/{}".format(os.environ.get("GITHUB_SERVER_URL", "https://github.com"), repo,
                                         os.environ.get("GITHUB_RUN_ID", ""))
    issues = json.loads(gh("api", f"repos/{repo}/issues?state=open&per_page=100"))
    open_by = {x["title"][len(PREFIX):]: x["number"] for x in issues
               if x["title"].startswith(PREFIX) and "pull_request" not in x}
    names = {o["id"]: o["namn"] for o in orter}
    for i, (n, since, h) in nere.items():
        if h >= ALERT_H and n not in open_by:
            body = (f"Huvudkällan för {n} (`{i}`) har inte gått att läsa sedan {since} (svensk tid), "
                    f"i {h:.0f} timmar. Sidan visar senaste värdena med varning om gammal data.\n\n"
                    f"Läs loggen (”Hämta data för alla orter”): {run}\n\n"
                    "Ärendet stängs automatiskt när källan fungerar igen.")
            gh("api", f"repos/{repo}/issues", "-f", f"title={PREFIX}{n}", "-f", f"body={body}")
            print("Öppnade ärende:", PREFIX + n)
    for n, nr in open_by.items():
        i = next((k for k, v in names.items() if v == n), None)
        if i and i not in nere:
            gh("api", f"repos/{repo}/issues/{nr}/comments", "-f", f"body=Källan för {n} fungerar igen (körning {run}).")
            gh("api", "-X", "PATCH", f"repos/{repo}/issues/{nr}", "-f", "state=closed")
            print("Stängde ärende:", PREFIX + n)
    return 0


if __name__ == "__main__":
    sys.exit(main())
