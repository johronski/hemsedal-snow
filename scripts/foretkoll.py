#!/usr/bin/env python3
"""Räkna om föret dag för dag ur väderloggen, med sidans egen foret() (13 dec 2026).

Används för att pröva ändringar i förets tumregel mot verkligt väder innan de går ut, och för att jämföra
med vad som faktiskt kändes i backen (användarens rapporter).

  python3 scripts/foretkoll.py hemsedal                    senaste 10 dagarna, toppen och dalen
  python3 scripts/foretkoll.py hemsedal 2026-12-01 2026-12-13
  python3 scripts/foretkoll.py hemsedal --ref origin/main  jämför med foret() i en annan version
  python3 scripts/foretkoll.py --alla --ref origin/main    alla orter, bara dagar där texten skiljer sig
  python3 scripts/foretkoll.py contamines 2025-02-01 2025-02-28 --wxlog rapporter/wx-contamines.json
                                                           historiskt väder (vaderhistorik.py) i stället för wxlog.json

Hur: foret() plockas ur index.html (eller `git show <ref>:index.html`) och körs i Node med samma timvärden
som sidan (wxlog.json: t, s, r, c, w per timme i ortens tid, upp till 7 dygn bakåt). Åkfönstret är dagens ordinarie pass ur ortfilens
öppettider (base), annars 09–16. Ortens uppmätta nysnö (new24) tas ur git-historiken för data.json, som på
sidan: bara när ortens mättid (updated) är samma dag som åkdagen (13 dec 2026; förut räknades den som 0, och
Nisekos ”Powder snow” med 10 cm uppmätt blev ”vanligt vinterföre”). Kläppen anger ingen mättid och får 0, som
på sidan. --utan-nysno räknar som förut. Texten avser åkdagen sedd från morgonen samma dag.
Känslighet (13 dec 2026): en gräns som ändrar många dagar när den flyttas ett rimligt steg ligger mitt i det
vanliga vädret och är bräcklig; gör den grövre eller ta bort den. Stegen står i STEG.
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
from update_data import snow_of  # noqa: E402

JS = r"""
const DAY=864e5,H=36e5,MON=['jan','feb','mar','apr','maj','jun','jul','aug','sep','okt','nov','dec'];
const dayOf=w=>w-((w%DAY)+DAY)%DAY,dm=w=>{const x=new Date(w);return x.getUTCDate()+' '+MON[x.getUTCMonth()]};
const xday=()=>false,dname=dm;let NOW=0;const wall=()=>NOW;
const NB="\u00a0",num=Number,deg=v=>{const n=Math.round(v);return (n<0?"\u2212":"")+Math.abs(n)+"\u00b0"};
__FORET__
const BASE=typeof FORET!=="undefined"?{...FORET}:{};
const inp=JSON.parse(require('fs').readFileSync(0,'utf8'));
const run=()=>inp.cases.map(c=>{NOW=c.w0-1;return foret(inp.ms[c.mi],c.w0,c.hrs,c.nw||0,dayOf(c.w0),c.lat,false,d=>(c.ns||{})[d]||0)});
const res=[];for(const v of inp.variants){for(const k in v)FORET[k]=v[k];res.push(run());for(const k in v)FORET[k]=BASE[k]}
console.log(JSON.stringify(res));
"""


def foret_src(ref=None):
    page = (subprocess.run(["git", "-C", ROOT, "show", f"{ref}:index.html"], capture_output=True, text=True,
                           check=True).stdout if ref else open(os.path.join(ROOT, "index.html"), encoding="utf-8").read())
    m = re.search(r"\nconst foret=\(.*?\n(?=const renderDay=)", page, re.S)
    if not m:
        sys.exit("Hittar inte foret() i index.html")
    src = m.group(0)
    # Hjälpkonstanter som foret() kan använda och som ligger utanför funktionen i sidan
    extra = "".join(re.findall(r"\nconst FORET(?:_[A-Z_]+)?=\{.*?\};", page, re.S))  # kan gå över flera rader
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


NEW24 = None  # {(ort, datum): nysnö}, fylls av ort_new24()
NEW24B = {}  # samma för dalen, där orten rapporterar den (Furano; 26 dec 2026)


def ort_new24():
    """Ortens uppmätta nysnö per ort och dag ur git-historiken för data.json (dagens högsta värde, som newSnow)."""
    global NEW24
    if NEW24 is not None:
        return NEW24
    NEW24 = {}
    log = subprocess.run(["git", "-C", ROOT, "log", "--reverse", "--format=%H", "--", "data.json"],
                         capture_output=True, text=True).stdout.split()
    for h in log:
        try:
            d = json.loads(subprocess.run(["git", "-C", ROOT, "show", f"{h}:data.json"],
                                          capture_output=True, text=True).stdout)
        except ValueError:
            continue
        for o in orter_cfg.order():
            n, u = snow_of(d, o)
            if isinstance(n, (int, float)) and u:
                NEW24[(o, u[:10])] = max(n, NEW24.get((o, u[:10]), 0))
            b = (((d if o == "hemsedal" else d.get(o)) or {}).get("snow") or {}).get("new24b")
            if isinstance(b, (int, float)) and u:
                NEW24B[(o, u[:10])] = max(b, NEW24B.get((o, u[:10]), 0))
            # skrapans egen dagslista, som också sidan läser (täcker dagar som fattas i en grund klon, 25 dec 2026)
            for k, v in ((d if o == "hemsedal" else d.get(o) or {}).get("newSnow") or {}).items():
                NEW24[(o, k)] = max(v, NEW24.get((o, k), 0))
    return NEW24


def nysno_for(ort, level, dag):
    """Ortens nysnö den dagen som på sidan (ortSnow): dalens egen siffra i dalen om den finns, annars ortens."""
    alla, key = ort_new24(), (ort, dag.isoformat())
    return NEW24B[key] if level == "dal" and key in NEW24B else alla.get(key, 0)


def cases(ort, level, days, log, keys):
    hours = log["orts"][ort][level]["hours"]
    ms = lambda k: int(dt.datetime.fromisoformat(k).replace(tzinfo=dt.timezone.utc).timestamp() * 1000)
    m = {ms(k): {x: v[keys.index(x)] for x in ("t", "s", "r", "c", "w")}
         for k, v in hours.items()}
    try:
        cfg = orter_cfg.load(ort)
    except OSError:  # ingen ortfil (vaderhistorik.py --punkter): 09–16 och toppens breddgrad
        cfg = {"sol": {"lat": float(log["orts"][ort]["topp"]["lat"])}}
    out = []
    for d in days:
        a, z = window(cfg, d)
        base = ms(d.isoformat() + "T00:00")
        w0 = base + int(a * 3600e3)
        hrs = [[t, m[t]] for t in range(w0 - w0 % 3600000, base + int(z * 3600e3), 3600000) if t in m and m[t]["t"] is not None]
        utan = "--utan-nysno" in sys.argv or cfg.get("sida", {}).get("nysnoEjForet")
        nysno = lambda i: 0 if utan else nysno_for(ort, level, d - dt.timedelta(days=i))
        # ns: ortens nysnö de sju senaste dagarna, som newSnow i data.json (snön ovanpå en skorpa, 25 dec 2026)
        ns = {base - i * 86400000: nysno(i) for i in range(7) if nysno(i)}
        out.append({"w0": w0, "hrs": hrs, "lat": cfg["sol"]["lat"], "nw": nysno(0), "ns": ns} if hrs else None)
    return m, out


def run_many(src, series, variants=({},)):
    """series: [(m, fall)] från cases(). Ger per variant (ändrade gränser i FORET) en lista med texter per serie."""
    ms, cases, idx = [], [], []
    for i, (m, cs) in enumerate(series):
        ms.append(m)
        for c in cs:
            if c:
                cases.append({"mi": i, **c})
    res = subprocess.run(["node", "--max-old-space-size=4096", "-e", JS.replace("__FORET__", src)],
                         input=json.dumps({"ms": ms, "cases": cases, "variants": list(variants)}),
                         capture_output=True, text=True)
    if res.returncode:
        sys.exit("Node: " + res.stderr[-800:])
    out = []
    for texts in json.loads(res.stdout):
        it, per = iter(texts), []
        for _, cs in series:
            per.append([next(it) if c else "(saknar timvärden)" for c in cs])
        out.append(per)
    return out


def run(src, mc):
    """En serie (m, fall) med sidans gränser."""
    return run_many(src, [mc])[0][0]


# Steg för känslighetstestet: ett rimligt steg åt varje håll för varje gräns i FORET
STEG = {"plus": 0.5, "wetT": 1, "wetMm": 0.1, "frost": 1, "wind": 2, "iceMm": 0.5, "iceSnow": 5,
        "snow": 2, "mild": 1, "cold": 3, "dayRain": 0.3, "spring": 5,
        "crustDays": 7, "crustDH": 4, "crustSnow": 5, "clearCloud": 10, "clearT": 1,
        "briefDH": 1, "softDH": 2, "iceDays": 7}


def kanslighet(src, days, log, keys):
    base_vals = json.loads(subprocess.run(["node", "-e", src + "\nconsole.log(JSON.stringify(FORET))"],
                                          capture_output=True, text=True, check=True).stdout)
    series = [cases(o, lv, days, log, keys) for o in orter_cfg.order() for lv in ("topp", "dal")
              if lv in log["orts"].get(o, {})]
    variants = [{}] + [{k: round(base_vals[k] + sgn * st, 6)} for k, st in STEG.items() if k in base_vals for sgn in (-1, 1)]
    res = run_many(src, series, variants)
    base = [t for per in res[0] for t in per]
    n = len(base)
    print(f"{n} dagar (orter × höjder × dagar). Ändrade dagar när gränsen flyttas ett steg:")
    i = 1
    for k, st in STEG.items():
        if k not in base_vals:
            continue
        cnt = []
        for _ in (-1, 1):
            txt = [t for per in res[i] for t in per]
            cnt.append(sum(a != b for a, b in zip(base, txt)))
            i += 1
        worst = max(cnt) / n
        flag = "  ← bräcklig" if worst >= 0.05 else ""
        print(f"  {k:8} {base_vals[k]:>6} ±{st:<4}  −: {cnt[0]:3} ({cnt[0]/n:4.0%})  +: {cnt[1]:3} ({cnt[1]/n:4.0%}){flag}")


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
    wx = sys.argv[sys.argv.index("--wxlog") + 1] if "--wxlog" in sys.argv else "wxlog.json"  # t.ex. vaderhistorik.py
    if wx in args:
        args.remove(wx)
    log = json.load(open(os.path.join(ROOT, wx), encoding="utf-8"))
    keys = log["keys"]
    new, old = foret_src(), foret_src(ref) if ref else None
    if "--kanslighet" in sys.argv:
        if not args:
            d1 = dt.date(2026, 11, 20)
            days = [d1 + dt.timedelta(days=i) for i in range((d2 - d1).days + 1)]
        kanslighet(new, days, log, keys)
        return
    for ort in orts:
        for level in (("topp", "mitt", "dal") if "--wxlog" in sys.argv else ("topp", "dal")):
            if level not in log["orts"].get(ort, {}):
                continue
            mc = cases(ort, level, days, log, keys)
            a = run(new, mc)
            b = run(old, mc) if old else None
            rows = [(d, x, b[i] if b else None) for i, (d, x) in enumerate(zip(days, a))]
            if alla and old:
                rows = [r for r in rows if r[1] != r[2]]
            if not rows:
                continue
            print(f"\n{ort} {level} ({log['orts'][ort][level]['elev']} m)")
            for d, x, y in rows:
                nw = nysno_for(ort, level, d) if NEW24 else None
                print(f"  {d:%a %d/%m}  {x}" + (f"  [ortens nysnö {nw} cm]" if nw else ""))
                if y is not None and y != x:
                    print(f"  {'':9}  förut: {y}")


if __name__ == "__main__":
    main()
