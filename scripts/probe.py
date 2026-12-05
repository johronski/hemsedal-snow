"""Tillfällig undersökning: Les Contamines, källans nedfarter mot OSM. Tas bort efteråt."""
import json, re, unicodedata, urllib.request, urllib.parse, html as H
UA = {"User-Agent": "Mozilla/5.0 (hemsedal-snow probe; github.com/johronski/hemsedal-snow)"}
def get(url, data=None, t=120):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=UA), timeout=t) as r:
            return r.status, r.read()
    except Exception as e:
        return None, str(e).encode()
st, b = get("https://www.lescontamines.net/ouverture.html")
h = b.decode("utf-8", "replace")
lst = h[h.find("class='listSecteurs'"):]
rows = []
for sec in re.finditer(r"id='([A-Z]+)'>\1</h1>(.*?)(?=<div class='secteur'>|$)", lst, re.S):
    for li in re.finditer(r"<li class='ouverture'>(.*?)</li>", sec.group(2), re.S):
        x = li.group(1)
        s = re.search(r"icons/([A-Z])\.png' title=\"([^\"]*)\"[^>]*id=\"list(\w+)\" class='(icon\w+)", x)
        kind = "lift" if "iconRM" in x[:400] else "piste"
        col = re.search(r"title='A (\w+)'", x)
        typ = re.search(r"title='(TC|TS|TSD|TK|TLC) '", x)
        name = H.unescape(re.sub(r"<[^>]+>", "", re.split(r"<sup", x)[0])).replace("\xa0", " ").strip()
        rows.append((sec.group(1), kind, s.group(1) if s else "?", (col.group(1) if col else (typ.group(1) if typ else "")), name))
print("Rader:", len(rows), " nedfarter:", sum(r[1] == "piste" for r in rows), " liftar:", sum(r[1] == "lift" for r in rows))
from collections import Counter
print("Färger:", Counter(r[3] for r in rows if r[1] == "piste"), " status:", Counter(r[2] for r in rows))
def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().upper()
    s = re.sub(r"^(VERTE|BLEUE|ROUGE|NOIRE)\s+", "", s)
    s = re.sub(r"^(LA|LE|LES|L'|DE LA|DU|DES)\s*", "", s)
    return re.sub(r"[^A-Z0-9]", "", s)
BB = "45.755,6.635,45.83,6.74"
Q = f'[out:json][timeout:90];(way["piste:type"="downhill"]({BB});relation["piste:type"="downhill"]({BB});way["aerialway"]({BB}););out center tags;'
best = None
for ep in ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter",
           "https://overpass.private.coffee/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]:
    st, body = get(ep, urllib.parse.urlencode({"data": Q}).encode())
    try:
        j = json.loads(body); n = len(j["elements"])
        if not best or n > len(best["elements"]): best = j
    except Exception:
        n = None
    print(st, n, ep)
osm = {}
for e in best["elements"]:
    t = e.get("tags", {}); nm = t.get("name") or t.get("piste:name")
    if nm: osm.setdefault(norm(nm), []).append((nm, t.get("aerialway") or t.get("piste:difficulty")))
print("OSM-namn i området:", len(osm))
hit = miss = 0
used = set()
for sec, kind, s, col, name in rows:
    k = norm(name)
    m = osm.get(k)
    if not m and kind == "lift":
        k2 = norm(re.sub(r"^(TC|TSD|TS|TK|TLC)\s+", "", name)); m = osm.get(k2); k = k2 if m else k
    used.add(k) if m else None
    hit += bool(m) and kind == "piste"; miss += (not m) and kind == "piste"
    print(f"{'OK ' if m else '-- '} {sec:9} {kind:5} {s} {col:6} {name:28} {m[0] if m else ''}")
print(f"Nedfarter matchade {hit}, saknas {miss}")
print("OSM-namn utan motsvarighet:", sorted(v[0][0] for k, v in osm.items() if k not in used))
