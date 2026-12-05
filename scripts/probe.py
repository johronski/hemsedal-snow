"""Tillfällig provkörning av skraparna för Trysil och Kläppen (utan commit). Tas bort efteråt."""
import json, os, sys
os.environ["DEBUG_LPV"] = "1"
sys.path.insert(0, "scripts")
import update_data as u
d = {}
print("Trysil:", u.update_trysil(d)); print("Kläppen:", u.update_klappen(d))
for o in ("trysil", "klappen"):
    x = d[o]
    print(f"\n#### {o}")
    for k, v in x.items():
        if k in ("forecast", "hourly"): continue
        print(k, ":", json.dumps(v, ensure_ascii=False)[:3000])
