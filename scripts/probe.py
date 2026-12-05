"""Tillfällig undersökning: Les Contamines-Montjoie som ort 5. Tas bort efteråt."""
import json, os, re, sys, urllib.request, urllib.parse, math

OUT = "probe-out"
os.makedirs(OUT, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (hemsedal-snow probe; github.com/johronski/hemsedal-snow)"}


def get(url, data=None, timeout=40):
    try:
        req = urllib.request.Request(url, data=data, headers=UA)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.headers.get("Content-Type", ""), r.read()
    except urllib.error.HTTPError as e:
        return e.code, "", e.read()[:2000]
    except Exception as e:
        return None, "", str(e).encode()


def save(name, body):
    with open(os.path.join(OUT, name), "wb") as f:
        f.write(body)


def text(html):
    t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html)
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", t)


URLS0 = {
    "net_robots.txt": "https://www.lescontamines.net/robots.txt",
    "net_home.html": "https://www.lescontamines.net/",
    "net_ouverture.html": "https://www.lescontamines.net/ouverture.html",
    "net_live.html": "https://www.lescontamines.net/live/",
    "net_meteo.html": "https://www.lescontamines.net/meteo.html",
    "net_domaine.html": "https://www.lescontamines.net/domaine.html",
    "com_robots.txt": "https://www.lescontamines.com/robots.txt",
    "com_meteo.html": "https://www.lescontamines.com/hiver/meteo",
    "com_alpin.html": "https://www.lescontamines.com/hiver/skier/domaine-alpin",
    "com_plan.html": "https://www.lescontamines.com/hiver/skier/domaine-alpin/presentation-et-plan-des-pistes",
    "com_horaires.html": "https://www.lescontamines.com/hiver/skier/domaine-alpin/horaires-des-remontees-mecaniques",
    "skiplan1.xml": "https://www.skiplan.com/php/genererOpenData.php?pays=france&region=alpes&station=lescontamines&lang=fr",
    "skiplan2.xml": "https://www.skiplan.com/php/genererOpenData.php?pays=france&region=alpes&station=contamines&lang=fr",
    "skiplan3.xml": "https://www.skiplan.com/php/genererOpenData.php?pays=france&region=alpes&station=lescontaminesmontjoie&lang=fr",
    "skipass_neige.html": "https://www.skipass.com/neige/les-contamines-montjoie.html",
    "skipass_robots.txt": "https://www.skipass.com/robots.txt",
}

URLS = {
    "ouvL_fr.html": "https://www.lescontamines.net/ouverture-L-fr.html",
    "horaires.html": "https://www.lescontas.ski/fr/horaires-hiver",
    "ski_robots.txt": "https://www.lescontas.ski/robots.txt",
    "zones.html": "https://www.lescontamines.net/ouverture_zones.html",
    "calendar.html": "https://www.lescontamines.net/ouverture_calendar.html",
}
print("=== Källor ===")
for name, url in URLS.items():
    st, ct, body = get(url)
    save(name, body)
    print(f"{st} {len(body):>8} {ct[:30]:30} {url}")
    if not st or st >= 400:
        continue
    h = body.decode("utf-8", "replace")
    if name.endswith(".txt"):
        print(h[:1500])
        continue
    refs = set(re.findall(r'(?:src|href|data-src|url)\s*[=:]\s*["\']([^"\']+)["\']', h))
    hits = sorted(r for r in refs if re.search(r"json|xml|api|ajax|php|lumiplan|skiplan|infosnow|neige|snow|ouvert|live|horaire|pdf|plan", r, re.I))
    for r in hits[:60]:
        print("   ref:", r)
    for kw in ["lumiplan", "skiplan", "infosnow", "fetch(", "XMLHttpRequest", "$.get", "$.ajax", "setInterval", "Mise à jour", "mise à jour", "Neige", "neige", "cm"]:
        for m in list(re.finditer(re.escape(kw), h))[:3]:
            print(f"   [{kw}] …{text(h[max(0, m.start()-150):m.end()+200])[:300]}…")

for nm in ["https://www.lescontamines.net/meteo.html","https://www.lescontamines.net/live/"]:
    st, ct, body = get(nm)
    t = text(body.decode("utf-8","replace"))
    print("\n=== snö i", nm, "===")
    for m in re.finditer(r"(Bulletin neige|Hauteur de neige|Neige total|Neige fra|Mesure automatique|cm)", t):
        print("  …", t[max(0,m.start()-120):m.end()+160])
    for m in re.finditer(r"meteoNeige\w+'>[^<]*", body.decode("utf-8","replace")):
        print("  id:", m.group(0))
for nm in ["https://www.lescontas.ski/fr/horaires-hiver","https://www.lescontamines.net/ouverture_calendar.html","https://www.lescontamines.net/ouverture_zones.html"]:
    st, ct, body = get(nm)
    print("\n=== text", st, nm, "===")
    print(text(body.decode("utf-8","replace"))[:5000])
# Rader i ouverture.html
st, ct, body = get(URLS["net_ouverture.html"])
if st == 200:
    h = body.decode("utf-8", "replace")
    print("\n=== ouverture.html: första 4000 tecken i body (rå) ===")
    for kw in ["Légende", "Legende", "legend", "Ouvert", "iconO", "icons/O", "icons/P", "Prévision", "prévision"]:
        for m in list(re.finditer(re.escape(kw), h))[:2]:
            print(f"[{kw}]", re.sub(r"\s+"," ",h[max(0,m.start()-300):m.end()+700]))
    j = h.find("domaineVILLAGE")
    k = [m.start() for m in re.finditer("VILLAGE", h)]
    print("VILLAGE-positioner:", k[:10], "längd", len(h))
    last = h.rfind("TELEBABY")
    print("Kring sista TELEBABY:", re.sub(r"\s+"," ",h[max(0,last-2500):last+2500]))
    print("Klasser:", sorted(set(re.findall(r"class='(icon[^']*)'", h))))
    print("Status-png:", sorted(set(re.findall(r"icons/([A-Za-z_]+)\.png", h))))
    print("\n=== img alt/src-mönster ===")
    from collections import Counter
    c = Counter(re.findall(r'<img[^>]*?(?:alt|title)="([^"]*)"', h))
    for k, v in c.most_common(40):
        print(f"{v:4} {k}")
    c2 = Counter(re.sub(r"\d+", "#", s) for s in re.findall(r'<img[^>]*?src="([^"]*)"', h))
    for k, v in c2.most_common(30):
        print(f"{v:4} {k}")

# OSM
print("\n=== OSM (Overpass) ===")
BB = "45.73,6.60,45.87,6.80"
Q = f"""[out:json][timeout:90];
(way["piste:type"="downhill"]({BB});relation["piste:type"="downhill"]({BB});way["aerialway"]({BB}););
out tags center;"""
best = None
for ep in ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter",
           "https://overpass.private.coffee/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]:
    st, ct, body = get(ep, data=urllib.parse.urlencode({"data": Q}).encode(), timeout=120)
    n = None
    if st == 200:
        try:
            j = json.loads(body); n = len(j["elements"])
            if not best or n > len(best["elements"]):
                best = j
        except Exception:
            pass
    print(st, n, ep, body[:200] if n is None else "")
if best:
    save("osm.json", json.dumps(best).encode())
    pistes, lifts = {}, {}
    for e in best["elements"]:
        t = e.get("tags", {})
        c = e.get("center", {})
        if "aerialway" in t:
            lifts.setdefault(t.get("name", "?"), (t["aerialway"], round(c.get("lat", 0), 4), round(c.get("lon", 0), 4)))
        else:
            key = (t.get("name") or t.get("piste:name") or "(utan namn)")
            pistes.setdefault(key, []).append((t.get("piste:difficulty"), t.get("piste:ref") or t.get("ref"), e["type"],
                                               round(c.get("lat", 0), 4), round(c.get("lon", 0), 4)))
    print(f"Nedfarter (namn): {len(pistes)}")
    for k in sorted(pistes):
        v = pistes[k]
        print(f"  {k!r:34} n={len(v)} {v[0]}")
    print(f"Liftar: {len(lifts)}")
    for k in sorted(lifts):
        print(f"  {k!r:34} {lifts[k]}")

# Höjdmodell
print("\n=== Copernicus GLO-90 ===")
BASE = "https://copernicus-dem-90m.s3.amazonaws.com/Copernicus_DSM_COG_30_{t}_DEM/Copernicus_DSM_COG_30_{t}_DEM.tif"
for t in ["N45_00_E006_00", "N45_00_E007_00", "N44_00_E006_00", "N46_00_E006_00"]:
    req = urllib.request.Request(BASE.format(t=t), method="HEAD", headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            print(r.status, r.headers.get("Content-Length"), t)
    except Exception as e:
        print("FEL", e, t)

try:
    import numpy as np, rasterio
    TILES = {}
    for lo0, t in [(6, "N45_00_E006_00"), (7, "N45_00_E007_00")]:
        with rasterio.open(BASE.format(t=t)) as ds:
            TILES[lo0] = (ds.read(1), ds.transform)
    def z(lat, lon):
        a, tr = TILES[int(lon)]
        col, row = ~tr * (lon, lat)
        return float(a[min(max(int(row),0),a.shape[0]-1), min(max(int(col),0),a.shape[1]-1)])
    print("Höjder:", {k: round(z(*p)) for k, p in {
        "Contamines by 45.821/6.727": (45.821, 6.727),
        "Mont Blanc 45.8326/6.8652": (45.8326, 6.8652),
        "Dômes de Miage 45.812/6.797": (45.812, 6.797),
        "Aig. Bionnassay 45.836/6.818": (45.836, 6.818),
        "Mont Joly 45.836/6.668": (45.836, 6.668),
        "Aig. Croche 45.79/6.677": (45.790, 6.677),
    }.items()})
    # Horisont från några punkter: max höjdvinkel per 10° inom 10 km resp. 30 km
    R = 6371000.0
    def horizon(lat, lon, h0, rmax):
        out = []
        for az in range(0, 360, 10):
            best = -90.0
            for d in range(90, rmax, 90):
                dlat = d * math.cos(math.radians(az)) / 111320
                dlon = d * math.sin(math.radians(az)) / (111320 * math.cos(math.radians(lat)))
                la, lo = lat + dlat, lon + dlon
                if not (45 <= la < 46 and 6 <= lo < 8):
                    break
                zz = z(la, lo) - d * d / (2 * R) * 0.87
                best = max(best, math.degrees(math.atan2(zz - h0, d)))
            out.append(round(best, 1))
        return out
    for nm, (la, lo) in {"Signal ~1850 m": (45.807, 6.700), "Tierces ~2200 m": (45.790, 6.690),
                         "Village/La Gorge ~1200 m": (45.808, 6.724), "Col du Joly ~2000 m": (45.775, 6.690), "Hauteluce/Val Joly ~1600 m": (45.770, 6.655)}.items():
        h0 = z(la, lo) + 2
        h10, h30 = horizon(la, lo, h0, 10000), horizon(la, lo, h0, 30000)
        diff = [(az*10, h10[az], h30[az]) for az in range(36) if h30[az] - h10[az] >= 0.3]
        print(f"{nm} (z={round(h0)}): horisont 10 km SO-SV (90–270°): {h10[9:28]}")
        print(f"   ökning 10→30 km (≥0,3°): {diff}")
except Exception as e:
    print("Höjdmodell kunde inte läsas:", e)
