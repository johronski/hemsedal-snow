#!/usr/bin/env python3
"""Bygger terrain.json: lutning, väderstreck och horisontprofil för punkter längs varje nedfart.

Körs sällan (terrängen ändras inte), manuellt via workflowen build-terrain.yml.
Källor:
  - Nedfarternas lägen: OpenStreetMap via Overpass (piste:type=downhill), © OpenStreetMap-bidragsgivare, ODbL.
  - Höjder: Copernicus GLO-90 (öppen data på AWS), läses med rasterio.
Kräver numpy och rasterio (installeras i workflowen). Det timvisa skriptet använder fortfarande bara standardbiblioteket.
"""
import json, math, os, re, sys, time, unicodedata, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data.json")
OUT = os.path.join(ROOT, "terrain.json")
UA = {"User-Agent": "hemsedal-snow/1.0 (+github.com/johronski/hemsedal-snow)"}
CENTER = (60.857, 8.475)          # ungefär mitt i skidområdet
SEARCH_M = 7000                   # sökradie för nedfarter
MARGIN_M = 10000                  # höjdmodell runt nedfarterna för horisonten
DEM_URL = ("https://copernicus-dem-90m.s3.amazonaws.com/Copernicus_DSM_COG_30_N60_00_E008_00_DEM/"
           "Copernicus_DSM_COG_30_N60_00_E008_00_DEM.tif")
SAMPLES = 6                       # punkter per nedfart
AZ_STEP = 10                      # grader mellan horisontriktningar
R_EARTH = 6371000.0

# OSM-namn som skiljer sig från SkiStars. Fyll på utifrån loggen.
ALIAS = {"Fyriløypa": "Fýriløypa", "Hjemveien": "Hjemvegen", "Sentrumsvingen": "Sentrumssvingen"}


def http(url, data=None, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers=UA)
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            print(f"  försök {i + 1} misslyckades: {e}", file=sys.stderr)
            time.sleep(5 * (i + 1))
    raise RuntimeError("gav upp: " + url[:120])


def norm(s):
    s = (s or "").lower().replace("ø", "o").replace("æ", "ae").replace("å", "a")
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", s)


# --- lokal metrisk projektion kring CENTER ---
LAT0, LON0 = CENTER
KX = math.cos(math.radians(LAT0)) * math.pi * R_EARTH / 180
KY = math.pi * R_EARTH / 180
to_xy = lambda lat, lon: ((lon - LON0) * KX, (lat - LAT0) * KY)
to_ll = lambda x, y: (LAT0 + y / KY, LON0 + x / KX)


class Dem:
    """Copernicus GLO-90-ruta som numpy-array, bilinjär interpolation i lat/lon."""
    def __init__(self, url):
        import numpy as np, rasterio
        with rasterio.open(url) as ds:
            self.a = ds.read(1).astype("float64")
            self.inv = ~ds.transform
        self.ny, self.nx = self.a.shape
        print(f"Höjdmodell {self.nx}×{self.ny} pixlar, {self.a.min():.0f}–{self.a.max():.0f} m")

    def __call__(self, lat, lon):
        c, r = self.inv * (lon, lat)
        c -= 0.5; r -= 0.5
        if not (0 <= c < self.nx - 1 and 0 <= r < self.ny - 1):
            return None
        i, j = int(c), int(r); tx, ty = c - i, r - j
        a = self.a
        return float((a[j, i] * (1 - tx) + a[j, i + 1] * tx) * (1 - ty) + (a[j + 1, i] * (1 - tx) + a[j + 1, i + 1] * tx) * ty)


def overpass():
    lat, lon = CENTER
    q = f"""[out:json][timeout:90];
(way["piste:type"="downhill"](around:{SEARCH_M},{lat},{lon});
 relation["piste:type"="downhill"](around:{SEARCH_M},{lat},{lon}););
out tags geom;"""
    mirrors = ("https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter",
               "https://maps.mail.ru/osm/tools/overpass/api/interpreter", "https://overpass.kumi.systems/api/interpreter")
    for url in mirrors * 2:
        try:
            return json.loads(http(url, data=urllib.parse.urlencode({"data": q}).encode(), tries=2))["elements"]
        except Exception as e:  # noqa: BLE001
            print("Overpass misslyckades:", url, e, file=sys.stderr)
    raise RuntimeError("Overpass svarar inte")


def lines(el):
    if el["type"] == "way":
        return [[(p["lat"], p["lon"]) for p in el.get("geometry", [])]]
    return [[(p["lat"], p["lon"]) for p in m.get("geometry", [])] for m in el.get("members", []) if m.get("type") == "way"]


def sample(polys, n):
    """n jämnt fördelade punkter längs alla linjer (i xy)."""
    segs, total = [], 0.0
    for poly in polys:
        xy = [to_xy(*p) for p in poly]
        for a, b in zip(xy, xy[1:]):
            d = math.dist(a, b)
            if d > 0:
                segs.append((a, b, d)); total += d
    if not segs:
        return []
    pts, step, acc, k = [], total / n, 0.0, 0
    for a, b, d in segs:
        while k < n and acc + d >= step * (k + 0.5):
            t = (step * (k + 0.5) - acc) / d
            pts.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)); k += 1
        acc += d
    return pts


def main():
    names = [s["n"] for s in json.load(open(DATA, encoding="utf-8"))["slopes"]]
    want = {norm(ALIAS.get(n, n)): n for n in names}

    els = overpass()
    print(f"Overpass: {len(els)} element")
    found, osm_names, used = {}, set(), set()
    for el in els:
        t = el.get("tags", {})
        nm = t.get("piste:name") or t.get("name") or ""
        osm_names.add(nm)
        key = norm(nm)
        target = want.get(key)
        if not target:  # tillåt "Trolløypa" mot "Trolløypa (nedre)" osv.
            target = next((v for k, v in want.items() if key and (key.startswith(k) or k.startswith(key)) and min(len(k), len(key)) >= 5), None)
        if target:
            found.setdefault(target, []).extend(lines(el)); used.add(nm)
    print(f"Matchade {len(found)} av {len(names)} nedfarter")
    print("Saknas i OSM:", ", ".join(n for n in names if n not in found) or "inga")
    print("OSM-namn utan match:", ", ".join(sorted(n for n in osm_names if n and n not in used)) or "inga")

    # punkter längs nedfarterna
    pts = {n: sample(p, SAMPLES) for n, p in found.items()}
    pts = {n: p for n, p in pts.items() if p}
    allxy = [q for p in pts.values() for q in p]
    if not allxy:
        raise SystemExit("Inga punkter, avbryter")

    dem = Dem(DEM_URL)
    h = lambda x, y: dem(*to_ll(x, y))
    D = 90.0  # halva baslinjen för lutning (en pixel)

    out = {}
    for n, p in pts.items():
        rows = []
        for (x, y) in p:
            z0, ze, zw, zn, zs_ = (h(x + dx, y + dy) for dx, dy in ((0, 0), (D, 0), (-D, 0), (0, D), (0, -D)))
            if None in (z0, ze, zw, zn, zs_):
                continue
            # Lutning och väderstreck från höjdskillnaden öst–väst och nord–syd
            gx, gy = (ze - zw) / (2 * D), (zn - zs_) / (2 * D)
            slope = math.degrees(math.atan(math.hypot(gx, gy)))
            aspect = (math.degrees(math.atan2(-gx, -gy)) + 360) % 360  # riktning nedför, 0 = norr
            # Horisontprofil: för varje riktning, den största höjdvinkeln till terrängen ut till
            # MARGIN_M, sett från ögonhöjd (1,7 m). Täta steg nära (60 m), sedan 4 % längre per steg.
            hor = []
            for a in range(0, 360, AZ_STEP):
                sa, ca = math.sin(math.radians(a)), math.cos(math.radians(a))
                best, r = -90.0, 120.0
                while r < MARGIN_M:
                    hz = h(x + sa * r, y + ca * r)
                    if hz is None:
                        break
                    dz = hz - (z0 + 1.7) - r * r / (2 * R_EARTH) * 0.87  # jordkrökning med refraktion
                    best = max(best, math.degrees(math.atan2(dz, r)))
                    if r > 1000:
                        r *= 1.04
                    else:
                        r += 60
                hor.append(round(best * 10))  # tiondels grader
            lat, lon = to_ll(x, y)
            rows.append({"lat": round(lat, 5), "lon": round(lon, 5), "z": round(z0), "s": round(slope, 1), "a": round(aspect), "h": hor})
        if not rows:
            continue
        out[n] = rows
        print(f"  {n}: {len(rows)} punkter, lutning {sum(r['s'] for r in rows) / len(rows):.0f}°, "
              f"riktning {', '.join(str(r['a']) for r in rows)}")

    doc = {"built": time.strftime("%Y-%m-%d"), "azStep": AZ_STEP, "hUnit": 0.1,
           "source": "Lägen: © OpenStreetMap-bidragsgivare (ODbL). Höjd: Copernicus GLO-90 (© DLR/Airbus, ESA).",
           "slopes": out, "missing": [n for n in names if n not in out]}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")
    print(f"Skrev terrain.json: {len(out)} nedfarter")


if __name__ == "__main__":
    main()
