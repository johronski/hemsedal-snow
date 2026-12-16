#!/usr/bin/env python3
"""Ortens uppmätta nysnö mot modellens snöfall och ortens eget snödjup, mätdag för mätdag (16 dec 2026).

Svarar på två frågor: stämmer Open-Meteos fasta faktor (0,7 cm snö per mm nederbörd), och går ortens nysnösiffra att
lita på? Kör i slutet av januari och efter säsongen, och innan faktorn eller gränsen FORET.snow ändras.

  python3 scripts/snokoll.py [ort …] [--alla]      (--alla: också dagar utan snö i både mätningen och modellen)

Uppmätt = dagens högsta värde i git-historiken för data.json (SkiStars 24-timmarsvärde nollas vid midnatt, så dagens
sista värde är ofta 0). Modell = snöfallet på toppen i wxlog.json de 24 timmarna före mätningen. Djup = hur ortens
snödjup ändrats sedan förra mätdagen. ”gammalt?” = minst 5 cm, samma siffra som mätdagen före och djupet har inte ökat.
Kräver historik i klonen: git fetch --depth=1000 origin main.
"""
import datetime as dt
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import update_data as u  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def depth(d, ort):
    """Snödjupet där nysnön mäts (naturlig terräng om orten anger den)."""
    if ort == "hemsedal":
        return (d.get("skistar") or {}).get("terrain")
    sn = (d.get(ort) or {}).get("snow") or {}
    sa = (u.CFG[ort].get("sida") or {}).get("sa")
    if sa:
        return (sn.get(sa["main"]) or {}).get("depth")
    if ort == "contamines":
        return ((sn.get("sites") or {}).get("Signal") or {}).get("depth")
    return sn.get("terrain") if sn.get("terrain") is not None else sn.get("slope")


def measured():
    """{ort: {datum: [cm, mättid, djup]}} med dagens högsta nysnö och dagens sista djup."""
    git = lambda *a: subprocess.run(["git", "-C", ROOT, *a], capture_output=True, text=True).stdout
    out = {o: {} for o in u.CFG}
    for h in git("log", "--reverse", "--format=%H", "--", "data.json").split():
        try:
            d = json.loads(git("show", f"{h}:data.json"))
        except ValueError:
            continue
        for o in u.CFG:
            n, t = u.snow_of(d, o)
            if not isinstance(n, (int, float)) or not t or len(t) < 16:
                continue
            r = out[o].setdefault(t[:10], [n, t[:16].replace(" ", "T"), None])
            if n > r[0]:
                r[0], r[1] = n, t[:16].replace(" ", "T")
            r[2] = depth(d, o)
    return out


def main():
    orts = [a for a in sys.argv[1:] if not a.startswith("--")] or list(u.CFG)
    with open(os.path.join(ROOT, "wxlog.json"), encoding="utf-8") as f:
        log = json.load(f)
    i = log["keys"].index("s")
    obs, total = measured(), []
    for o in orts:
        hours, prev, rows = log["orts"][o]["topp"]["hours"], None, []
        for day, (n, t, dj) in sorted(obs[o].items()):
            end = dt.datetime.fromisoformat(t).replace(minute=0)
            q = [hours.get((end - dt.timedelta(hours=k)).strftime("%Y-%m-%dT%H:%M")) for k in range(24)]
            diff = dj - prev[1] if prev and None not in (dj, prev[1]) else None
            old = bool(prev and n >= 5 and n == prev[0] and diff is not None and diff <= 0)
            prev = (n, dj)
            if None in q:
                continue
            s = sum(x[i] or 0 for x in q)
            rows.append((n, s, old))
            if n or s >= 1 or "--alla" in sys.argv:
                print(f"{o:10} {t.replace('T', ' ')}  uppmätt {n:3} cm  modell {s:4.1f} cm  djup "
                      f"{'  ?' if diff is None else f'{diff:+3}'} cm{'  gammalt?' if old else ''}")
        ok = [r for r in rows if not r[2]]
        a, b = sum(r[0] for r in ok), sum(r[1] for r in ok)
        total.append(f"{o:10} {len(ok):3} dagar: uppmätt {a:3} cm, modell {b:5.1f} cm, "
                     f"kvot {a / b if b else 0:.1f} ({len(rows) - len(ok)} dagar med gammalt värde borttagna)")
    print("\n" + "\n".join(total))


if __name__ == "__main__":
    main()
