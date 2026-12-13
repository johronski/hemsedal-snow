#!/usr/bin/env python3
"""Ortens egen snörapport mot väderloggen (13 dec 2026): underlag för att pröva föret mot riktiga uppgifter.

Niseko (Grand Hirafu, t.ex. ”Powder snow”, ”Compacted snow”) och Furano (Prince Hotels 雪質, t.ex. ”packed snow”)
anger snöns beskaffenhet varje morgon i data.json (snow.quality), men data.json skrivs över. Skriptet går igenom
git-historiken för data.json och ger en rad per ort och rapportdag: ortens kvalitet och uppmätta nysnö (new24),
modellens snö och regn och temperaturspannet vid toppen och dalen de 24 timmarna före kl. 09 (ur wxlog.json),
och vad föret säger (scripts/foretkoll.py, sidans foret()).

foretkoll använder ortens nysnö som sidan (sedan 13 dec 2026). Modellen underskattar ofta snön i Hokkaido
(Niseko 13 dec 2026: modellen 2,8 cm, orten 10 cm, ”Powder snow”).

  python3 scripts/rapportkoll.py              Niseko och Furano
  python3 scripts/rapportkoll.py niseko
  python3 scripts/rapportkoll.py contamines   rapporter/contamines.json (användarrapporter med datum och en grov
                                              kategori) mot föret på historiskt väder, rapporter/wx-contamines.json
                                              (vaderhistorik.py); träff per höjd och en tabell rapport → föret

Kräver full git-historik (inte en grund klon). Tar ca 1 min för 250 versioner av data.json.
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORTER = ("niseko", "furano")


def reports(orts):
    """{(ort, datum): {'q': kvalitet, 'new24': cm}} ur git-historiken, senaste versionen för varje rapportdag."""
    log = subprocess.run(["git", "-C", ROOT, "log", "--reverse", "--format=%H", "--", "data.json"],
                         capture_output=True, text=True, check=True).stdout.split()
    out = {}
    for h in log:
        try:
            d = json.loads(subprocess.run(["git", "-C", ROOT, "show", f"{h}:data.json"],
                                          capture_output=True, text=True).stdout)
        except ValueError:
            continue
        for o in orts:
            s = (d.get(o) or {}).get("snow") or {}
            if s.get("quality") and s.get("updated"):
                out[(o, s["updated"][:10])] = {"q": s["quality"], "new24": s.get("new24")}
    return out


def model(wx, ort, level, day):
    """Snö (cm), regn (mm) och temperaturspann de 24 timmarna före kl. 09 (ortens tid) på rapportdagen."""
    k = wx["keys"]
    hrs = wx["orts"][ort][level]["hours"]
    b = dt.datetime.fromisoformat(day + "T09:00")
    a = b - dt.timedelta(hours=24)
    rows = [v for t, v in hrs.items() if a <= dt.datetime.fromisoformat(t) < b]
    if not rows:
        return "ingen väderdata"
    s = sum(v[k.index("s")] or 0 for v in rows)
    r = sum(v[k.index("r")] or 0 for v in rows)
    ts = [v[k.index("t")] for v in rows if v[k.index("t")] is not None]
    return f"snö {s:.1f} cm, regn {r:.1f} mm, {min(ts):.0f}..{max(ts):.0f}°"


def foret(ort, a, b, wx=None):
    """{(nivå, datum): text} från foretkoll.py (med --wxlog för historiskt väder)."""
    cmd = [sys.executable, os.path.join(ROOT, "scripts", "foretkoll.py"), ort, a, b] + (["--wxlog", wx] if wx else [])
    res = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT).stdout
    out, level = {}, None
    for line in res.splitlines():
        w = line.split()
        if line.startswith(ort + " "):  # ”niseko topp (1150 m)”
            level = w[1]
        elif level and len(w) > 2 and re.fullmatch(r"\d\d/\d\d", w[1]):  # ”  Wed 09/12  Vanligt vinterföre …”
            dd, mm = w[1].split("/")
            yr = int(a[:4]) + (1 if int(mm) < int(a[5:7]) else 0)  # perioden kan gå över nyår
            out[(level, f"{yr}-{mm}-{dd}")] = re.sub(r"\s+\[ortens nysnö.*", "", " ".join(w[2:]))
    return out


KLASS = (("nysno", r"^Nysnö"), ("blott", r"Blött|blöt"), ("mjukt", r"mjukare|Mjukt"),
         ("hart", r"Hårt och isigt|skare"), ("bra", r"Vanligt vinterföre|Kallt och torrt"))


def klass(text):
    """Förets text i samma grova kategorier som rapporterna."""
    return next((k for k, rx in KLASS if re.search(rx, text)), "?")


def fran_fil(ort):
    """Rapporter med datum ur rapporter/<ort>.json mot föret på historiskt väder (rapporter/wx-<ort>.json)."""
    doc = json.load(open(os.path.join(ROOT, "rapporter", f"{ort}.json"), encoding="utf-8"))
    wx = f"rapporter/wx-{ort}.json"
    reps = sorted(doc["rapporter"])
    # en körning per säsong (perioder utan rapporter på över 60 dagar delas)
    spans, cur = [], [reps[0][0], reps[0][0]]
    for d, _, _ in reps[1:]:
        if (dt.date.fromisoformat(d) - dt.date.fromisoformat(cur[1])).days > 60:
            spans.append(cur)
            cur = [d, d]
        cur[1] = d
    spans.append(cur)
    fo = {}
    for a, b in spans:
        fo.update(foret(ort, a, b, wx))
    levels = ("topp", "mitt", "dal")
    hits = {lv: 0 for lv in levels}
    conf = {}
    print(f"{ort}: {len(reps)} rapporter ({doc['kalla'].split(',')[0]}); föret per höjd, * = samma kategori")
    for d, k, words in reps:
        print(f"  {d}  {k:5}  {words}")
        for lv in levels:
            t = fo.get((lv, d), "–")
            c = klass(t)
            hits[lv] += c == k
            if lv == "mitt":
                conf[(k, c)] = conf.get((k, c), 0) + 1
            print(f"      {lv:4} {'*' if c == k else ' '} {t}")
    print("\nTräff per höjd:", ", ".join(f"{lv} {hits[lv]} av {len(reps)}" for lv in levels))
    print("Mitt, rapport → föret:")
    for k in [x for x, _ in KLASS]:
        row = {c: n for (r, c), n in conf.items() if r == k}
        if row:
            print(f"  {k:5} → " + ", ".join(f"{c} {n}" for c, n in sorted(row.items(), key=lambda x: -x[1])))


def main():
    if os.path.exists(os.path.join(ROOT, "rapporter", f"{(sys.argv[1:] or [''])[0]}.json")):
        return fran_fil(sys.argv[1])
    orts = [a for a in sys.argv[1:] if a in ORTER] or list(ORTER)
    wx = json.load(open(os.path.join(ROOT, "wxlog.json"), encoding="utf-8"))
    rep = reports(orts)
    for o in orts:
        days = sorted(d for (x, d) in rep if x == o)
        if not days:
            print(f"{o}: inga rapporter med kvalitet")
            continue
        fo = foret(o, days[0], days[-1])
        print(f"\n{o}: {len(days)} rapportdagar")
        for d in days:
            r = rep[(o, d)]
            print(f"  {d}  {r['q']!r}, ortens nysnö {r['new24']} cm")
            for lv in ("topp", "dal"):
                print(f"      {lv:4}  {model(wx, o, lv, d)}  →  {fo.get((lv, d), '–')}")


if __name__ == "__main__":
    main()
