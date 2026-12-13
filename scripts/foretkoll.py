#!/usr/bin/env python3
"""Räkna om föret dag för dag ur väderloggen, med sidans egen foret() (13 dec 2026).

Används för att pröva ändringar i förets tumregel mot verkligt väder innan de går ut, och för att jämföra
med vad som faktiskt kändes i backen (användarens rapporter).

  python3 scripts/foretkoll.py hemsedal                    senaste 10 dagarna, toppen och dalen
  python3 scripts/foretkoll.py hemsedal 2026-12-01 2026-12-13
  python3 scripts/foretkoll.py hemsedal --ref origin/main  jämför med foret() i en annan version
  python3 scripts/foretkoll.py --alla --ref origin/main    alla orter, bara dagar där texten skiljer sig

Hur: foret() plockas ur index.html (eller `git show <ref>:index.html`) och körs i Node med samma timvärden
som sidan (wxlog.json: t, s, r, c per timme i ortens tid). Åkfönstret är dagens ordinarie pass ur ortfilens
öppettider (base), annars 09–16. Ortens uppmätta nysnö (new24) finns inte i loggen och räknas som 0, så
”Nysnö” bygger bara på modellens snöfall. Texten avser åkdagen sedd från morgonen samma dag.
Kräver node.
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import orter_cfg  # noqa: E402

JS = r"""
const DAY=864e5,H=36e5,MON=['jan','feb','mar','apr','maj','jun','jul','aug','sep','okt','nov','dec'];
const dayOf=w=>w-((w%DAY)+DAY)%DAY,dm=w=>{const x=new Date(w);return x.getUTCDate()+' '+MON[x.getUTCMonth()]};
const xday=()=>false,dname=dm;let NOW=0;const wall=()=>NOW;
__FORET__
const inp=JSON.parse(require('fs').readFileSync(0,'utf8'));const out=[];
for(const c of inp.cases){NOW=c.w0-1;out.push(foret(c.m,c.w0,c.hrs,0,dayOf(c.w0)))}
console.log(JSON.stringify(out));
"""


def foret_src(ref=None):
    page = (subprocess.run(["git", "-C", ROOT, "show", f"{ref}:index.html"], capture_output=True, text=True,
                           check=True).stdout if ref else open(os.path.join(ROOT, "index.html"), encoding="utf-8").read())
    m = re.search(r"\nconst foret=\(.*?\n(?=const renderDay=)", page, re.S)
    if not m:
        sys.exit("Hittar inte foret() i index.html")
    src = m.group(0)
    # Hjälpkonstanter som foret() kan använda och som ligger utanför funktionen i sidan
    extra = "".join(re.findall(r"\nconst FORET_[A-Z_]+=.*?;", page))
    return extra + src


def window(cfg, day):
    """Dagens ordinarie pass (första base-regeln som gäller), som (från, till) i timmar; annars 09–16."""
    wd = (day.weekday() + 1) % 7  # sidan: 0 = söndag
    for b in cfg.get("oppettider", {}).get("base", []):
        if day.isoformat() <= b["to"] and ("days" not in b or wd in b["days"]):
            if "a" not in b:  # stängd period ("none"): räkna ändå, med 09–16
                break
            a, z = (int(x[:2]) + int(x[3:]) / 60 for x in (b["a"], b["b"]))
            return a, z
    return 9, 16


def cases(ort, level, days, log, keys):
    hours = log["orts"][ort][level]["hours"]
    ms = lambda k: int(dt.datetime.fromisoformat(k).replace(tzinfo=dt.timezone.utc).timestamp() * 1000)
    m = {ms(k): {"t": v[keys.index("t")], "s": v[keys.index("s")], "r": v[keys.index("r")], "c": v[keys.index("c")]}
         for k, v in hours.items()}
    cfg = orter_cfg.load(ort)
    out = []
    for d in days:
        a, z = window(cfg, d)
        base = ms(d.isoformat() + "T00:00")
        w0 = base + int(a * 3600e3)
        hrs = [[t, m[t]] for t in range(w0 - w0 % 3600000, base + int(z * 3600e3), 3600000) if t in m and m[t]["t"] is not None]
        out.append({"m": m, "w0": w0, "hrs": hrs} if hrs else None)
    return out


def run(src, cs):
    ok = [c for c in cs if c]
    if not ok:
        return [""] * len(cs)
    # m är samma för alla dagar: skicka den en gång per anrop
    res = subprocess.run(["node", "-e", JS.replace("__FORET__", src)], input=json.dumps({"cases": ok}),
                         capture_output=True, text=True)
    if res.returncode:
        sys.exit("Node: " + res.stderr[-800:])
    it = iter(json.loads(res.stdout))
    return [next(it) if c else "(saknar timvärden)" for c in cs]


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    ref = sys.argv[sys.argv.index("--ref") + 1] if "--ref" in sys.argv else None
    if ref in args:
        args.remove(ref)
    alla = "--alla" in sys.argv
    orts = orter_cfg.order() if alla else [args.pop(0)] if args else ["hemsedal"]
    today = dt.date.today()
    d1 = dt.date.fromisoformat(args[0]) if args else today - dt.timedelta(days=9)
    d2 = dt.date.fromisoformat(args[1]) if len(args) > 1 else today
    days = [d1 + dt.timedelta(days=i) for i in range((d2 - d1).days + 1)]
    log = json.load(open(os.path.join(ROOT, "wxlog.json"), encoding="utf-8"))
    keys = log["keys"]
    new, old = foret_src(), foret_src(ref) if ref else None
    for ort in orts:
        for level in ("topp", "dal"):
            if level not in log["orts"].get(ort, {}):
                continue
            cs = cases(ort, level, days, log, keys)
            a = run(new, cs)
            b = run(old, cs) if old else None
            rows = [(d, x, b[i] if b else None) for i, (d, x) in enumerate(zip(days, a))]
            if alla and old:
                rows = [r for r in rows if r[1] != r[2]]
            if not rows:
                continue
            print(f"\n{ort} {level} ({log['orts'][ort][level]['elev']} m)")
            for d, x, y in rows:
                print(f"  {d:%a %d/%m}  {x}")
                if y is not None and y != x:
                    print(f"  {'':9}  förut: {y}")


if __name__ == "__main__":
    main()
