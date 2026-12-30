#!/usr/bin/env python3
"""Bygger terrain.json: lutning, väderstreck och horisontprofil för punkter längs varje nedfart,
samt horisontprofil och färdriktning uppåt för liftarna (alla typer).

Körs sällan (terrängen ändras inte), manuellt via workflowen build-terrain.yml.
Källor:
  - Nedfarternas och liftarnas lägen: OpenStreetMap via Overpass (piste:type=downhill, aerialway), © OpenStreetMap-bidragsgivare, ODbL.
  - Höjder: Copernicus GLO-90 (öppen data på AWS), läses med rasterio.
Kräver numpy och rasterio (installeras i workflowen). Det timvisa skriptet använder fortfarande bara standardbiblioteket.
"""
import json, math, os, re, sys, time, unicodedata, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data.json")
UA = {"User-Agent": "hemsedal-snow/1.0 (+github.com/johronski/hemsedal-snow)"}
DEM_BASE = "https://copernicus-dem-90m.s3.amazonaws.com/Copernicus_DSM_COG_30_{t}_DEM/Copernicus_DSM_COG_30_{t}_DEM.tif"
# Inställningar per ort: terrang i orter/<id>.jsonc (via orter_cfg). Välj ort med argumentet (standard hemsedal).
#   names: "data" = nedfarternas namn från data.json (SkiStar); "map" = Tänndalens pistkarta (nedfarter i ortfilen);
#          "list" = data.json[ort]["slopes"] med nummer först (”17 Turistsenteret”, ”1 Skidskolebacken”), se match_list()
#          "plain" = data.json[ort]["slopes"] utan nummer (Les Contamines), se match_plain()
#   tiles: höjdmodellens rutor (fler än en när horisonten når över en rutkant); fil: terrängfilen ("out" här)
#   log_ends: logga varje OSM-väg med ändar, höjd och belysning (för att placera nedfarter som saknar namn i OSM)
#   osm_ids, along_lift, same_as, line_between: bedömda lägen (CLAUDE.md avsnitt 4, Terrängdata), lit_add/lit_remove
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import orter_cfg  # noqa: E402
_CFG = {c["id"]: c for c in orter_cfg.all_orter()}
ORTS = {o: orter_cfg.terrain_cfg(c) for o, c in _CFG.items()}
# Tänndalens 57 nedfarter enligt pistkartan 2026/27 (nummer, namn, färg g/b/r/k), i orter/tanndalen.jsonc. Tio saknar
# namn på kartan och heter "Nr N" (sidan bygger SLOPES_T av samma lista).
MAP_T = [tuple(x) for x in _CFG["tanndalen"]["nedfarter"]]
map_name = lambda nr, n: f"{nr} {n}" if n else f"Nr {nr}"
# --lit: bara vilka nedfarter som är upplysta (OSM:s lit), skrivs in i den befintliga terrängfilen (12 dec 2026)
ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
LIT_ONLY = "--lit" in sys.argv
ORT = ARGS[0] if ARGS else "hemsedal"
CFG = ORTS[ORT]
OUT = os.path.join(ROOT, CFG["out"])
CENTER = CFG["center"]            # ungefär mitt i skidområdet
SEARCH_M = CFG["search"]          # sökradie för nedfarter
MARGIN_M = CFG.get("margin", 10000)  # höjdmodell runt nedfarterna för horisonten
DEM_URLS = [DEM_BASE.format(t=t) for t in CFG["tiles"]]
SAMPLES = 6                       # punkter per nedfart
AZ_STEP = 10                      # grader mellan horisontriktningar
R_EARTH = 6371000.0

# OSM-namn som skiljer sig från SkiStars. Fyll på utifrån loggen.
ALIAS = {"Fyriløypa": "Fýriløypa", "Hjemveien": "Hjemvegen", "Sentrumsvingen": "Sentrumssvingen",
         "TP Express": "Tännporten Express",
         # Tänndalen: kartans namn → OSM:s stavning
         "Skrållan": "Srållan", "Svanlöpan": "Svanslöparen", "Santa Cruz": "Santa Crus",
         # Niseko (Grand Hirafu): statussidans namn → OSM:s (Dai 2 no Kabe = andra väggen, ”Ni-kabe”)
         "King/Ace Access Pass": "King Area Access Pass", "Dai 2 no Kabe Course": "Ni-kabe",
         # Åre (12 dec 2026): OSM:s stavning. Samma nummer (ref) som SkiStars bekräftar de tre första
         # (Vildmarsstigen 13, Bergsvängen 19, Tusenmetern 80); Vargbacken ligger vid Vargenliften i Björnen.
         "Vildmarksstigen": "Vildmarsstigen", "Bergesvängen": "Bergsvängen", "Tusenmetersbacken": "Tusenmetern",
         "Vargenbacken": "Vargbacken",
         # Kiroro (30 dec 2026): pistkartan och OSM skriver ”Expert A”, statussidan ”Asari Expert A”
         "Asari Expert A": "Expert A", "Asari Expert B": "Expert B"}
DIFF = {"novice": "g", "easy": "g", "intermediate": "b", "advanced": "r", "expert": "k", "freeride": "k", "extreme": "k"}
# Liftarna (alla typer, 5 dec 2026; förut bara stolliftar). Typen i data.json måste stämma med OSM:s
# aerialway, annars kan t.ex. en stollift och en gondol med samma namn förväxlas.
DRAG = {"drag_lift", "t-bar", "j-bar", "platter", "rope_tow"}
OSM_TYPES = {"Stollift": {"chair_lift", "mixed_lift"}, "Gondol": {"gondola", "mixed_lift", "cable_car"},
             "Ankarlift": DRAG, "Knapplift": DRAG, "Släplift": DRAG, "Replift": DRAG, "Rullband": {"magic_carpet"},
             # Åre: Kabinbanan är en linbana (cable_car); Bergbanan går på räls i tunnel och matchas inte
             "Kabinbana": {"cable_car"}, "Bergbana": set()}
ALL_OSM = set().union(*OSM_TYPES.values())
LIFT_CODE = r"^[A-ZÅÄÖ]{1,2}\d+\.?\s+"  # liftens nummer först: ”T7 ”, ”L2. ”, ”Å22 ” (Åre), ”ÅR1 ”
# Ungefärlig ögonhöjd över marken: i stol eller kabin ca 8 m, stående i släplift eller på rullband ca 1,7 m
LIFT_EYE = {"chair_lift": 8.0, "mixed_lift": 8.0, "gondola": 8.0, "cable_car": 8.0}
LIFT_EYE_GROUND = 1.7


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


def osm_name(t):
    """Nedfartens eller liftens namn i OSM-taggarna t (piste:name går före name), annars ''.
    Niseko (en): det engelska namnet först, eftersom name ofta är japanskt."""
    if CFG.get("en"):
        return t.get("piste:name:en") or t.get("name:en") or t.get("piste:name") or t.get("name") or ""
    return t.get("piste:name") or t.get("name") or ""


def nkey(s):
    """Nyckel för namnjämförelse i match_list: norm(), och för Niseko utan ”Course” på slutet."""
    if CFG.get("en"):
        s = re.sub(r"\s*course$", "", (s or "").strip(), flags=re.I)
    return norm(s)


def prefix_match(want, key):
    """Värdet i want vars nyckel börjar som key eller tvärtom, minst 5 tecken (”trolloypa” mot ”trolloypanedre”)."""
    return next((v for k, v in want.items() if key and (key.startswith(k) or k.startswith(key)) and min(len(k), len(key)) >= 5), None)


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
        import rasterio  # kräver numpy
        with rasterio.open(url) as ds:
            self.a = ds.read(1).astype("float64")
            self.inv = ~ds.transform
        self.ny, self.nx = self.a.shape
        print(f"Höjdmodell {self.nx}×{self.ny} pixlar, {self.a.min():.0f}–{self.a.max():.0f} m")

    def at(self, lat, lon, edge=False):
        c, r = self.inv * (lon, lat)
        c -= 0.5; r -= 0.5
        if edge and -1.01 <= c <= self.nx + 0.01 and -1.01 <= r <= self.ny + 0.01:  # i skarven: närmaste kantvärde
            c, r = min(max(c, 0), self.nx - 1.001), min(max(r, 0), self.ny - 1.001)
        if not (0 <= c < self.nx - 1 and 0 <= r < self.ny - 1):
            return None
        i, j = int(c), int(r); tx, ty = c - i, r - j
        a = self.a
        return float((a[j, i] * (1 - tx) + a[j, i + 1] * tx) * (1 - ty) + (a[j + 1, i] * (1 - tx) + a[j + 1, i + 1] * tx) * ty)


class Dems:
    """Flera rutor: första som täcker punkten svarar."""
    def __init__(self, urls):
        self.d = [Dem(u) for u in urls]

    def __call__(self, lat, lon):
        for d in self.d:
            v = d.at(lat, lon)
            if v is not None:
                return v
        # Skarven mellan två rutor är en pixel bred och täcks av ingen av dem (30 dec 2026, Kiroro på 141° E: punkter
        # föll bort och horisonten slutade vid skarven)
        for d in self.d:
            v = d.at(lat, lon, edge=True)
            if v is not None:
                return v
        return None


def overpass():
    lat, lon = CENTER
    q = f"""[out:json][timeout:90];
(way["piste:type"="downhill"](around:{SEARCH_M},{lat},{lon});
 relation["piste:type"="downhill"](around:{SEARCH_M},{lat},{lon});
 way["aerialway"](around:{SEARCH_M},{lat},{lon}););
out tags geom;"""
    mirrors = ("https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter",
               "https://maps.mail.ru/osm/tools/overpass/api/interpreter", "https://overpass.kumi.systems/api/interpreter")
    # Speglarna kan ligga efter eller svara olika (5 dec 2026: 397 resp. 525 element för Trysil, nedfart 24
    # fanns bara i det större). Fråga alla och använd svaret med flest element.
    got = []
    for url in mirrors:
        try:
            got.append(json.loads(http(url, data=urllib.parse.urlencode({"data": q}).encode(), tries=2))["elements"])
            print(f"Overpass {url}: {len(got[-1])} element")
        except Exception as e:  # noqa: BLE001
            print("Overpass misslyckades:", url, e, file=sys.stderr)
    if not got:
        raise RuntimeError("Overpass svarar inte")
    return max(got, key=len)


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


def horizon(h, x, y, z0):
    """Horisontprofil: för varje riktning den största höjdvinkeln till terrängen ut till MARGIN_M,
    sett från höjden z0. Täta steg nära (60 m), sedan 4 % längre per steg. Tiondels grader."""
    hor = []
    for a in range(0, 360, AZ_STEP):
        sa, ca = math.sin(math.radians(a)), math.cos(math.radians(a))
        best, r = -90.0, 120.0
        while r < MARGIN_M:
            hz = h(x + sa * r, y + ca * r)
            if hz is None:
                break
            dz = hz - z0 - r * r / (2 * R_EARTH) * 0.87  # jordkrökning med refraktion
            best = max(best, math.degrees(math.atan2(dz, r)))
            if r > 1000:
                r *= 1.04
            else:
                r += 60
        hor.append(round(best * 10))
    return hor


def osm_names_list(els, diff):
    """Alla namngivna nedfarter i OSM (namn eller ref), med svårighet, längd och läge i loggen."""
    info, unnamed = {}, 0
    for el in els:
        t = el.get("tags", {})
        nm = osm_name(t) or (f"Nr {t['piste:ref']}" if t.get("piste:ref") else "") or (f"Nr {t['ref']}" if t.get("ref") else "")
        if not nm:
            unnamed += 1
            continue
        length = 0.0; lat = lon = 0.0; k = 0
        for poly in lines(el):
            xy = [to_xy(*p) for p in poly]
            length += sum(math.dist(a, b) for a, b in zip(xy, xy[1:]))
            for p in poly:
                lat += p[0]; lon += p[1]; k += 1
        r = info.setdefault(nm, {"len": 0.0, "lat": 0.0, "lon": 0.0, "k": 0, "d": set(), "ref": set(), "area": set()})
        r["len"] += length; r["lat"] += lat; r["lon"] += lon; r["k"] += k
        if t.get("piste:difficulty"):
            r["d"].add(t["piste:difficulty"])
        for key in ("ref", "piste:ref"):
            if t.get(key):
                r["ref"].add(t[key])
        if el["type"] == "way" and el.get("geometry") and el["geometry"][0]["lat"] == el["geometry"][-1]["lat"] and el["geometry"][0]["lon"] == el["geometry"][-1]["lon"]:
            r["area"].add("yta")
    print("OSM-nedfarter (namn | ref | svårighet | längd | läge):")
    for nm in sorted(info):
        r = info[nm]
        d = sorted(r["d"])
        diff[nm] = DIFF.get(d[0], "") if len(d) == 1 else ""
        print(f"  {nm} | {','.join(sorted(r['ref'])) or '-'} | {','.join(d) or '-'} | {r['len']:.0f} m | "
              f"{r['lat'] / max(r['k'], 1):.4f},{r['lon'] / max(r['k'], 1):.4f}{' | ' + ','.join(r['area']) if r['area'] else ''}")
    cnt = {}
    for v in diff.values():
        cnt[v or "?"] = cnt.get(v or "?", 0) + 1
    print("Svårighet i OSM (g/b/r/k/?):", cnt)
    return sorted(info), unnamed


def centroid(el):
    pts = [p for poly in lines(el) for p in poly]
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)) if pts else None


def in_hirafu(c):
    """Grovt område för Grand Hirafus nedfarter (Niseko). Samma namn finns i Annupuri och Niseko Village
    (Family, Shirakaba, Dynamic): de ligger väster om 140.662 eller söder om 42.865 väster om 140.685.
    Hanazono ligger norr om 42.878."""
    lat, lon = c
    return 42.857 <= lat <= 42.878 and lon >= 140.662 and not (lat < 42.865 and lon < 140.685)


INSIDE = {"hirafu": in_hirafu}


REF_OK = {("trysil", "Fun Ride"), ("trysil", "Self timer")}  # Self timer (ref 60): kartans 60 vid tidtagningen
AREA_OF = {}  # nedfart → område enligt SkiStar (Trysil, Åre), fylls i main()
AREA_LIFT = {}  # Åre: norm(liftens namn utan nummer) → område enligt SkiStar, fylls i main()
LIT = set()  # nedfarter där någon matchad OSM-väg är upplyst (lit=yes m.fl.)
APPROX = set()  # nedfarter vars läge är bedömt (osm_ids, along_lift, same_as, line_between), skrivs som "approx"


def is_lit(t):
    """Upplyst enligt OSM-taggarna: lit (yes, 24/7, limited, automatic, interval, sunset-sunrise) eller piste:lit."""
    return t.get("lit") in ("yes", "24/7", "limited", "automatic", "interval", "sunset-sunrise") or t.get("piste:lit") == "yes"


def osm_lift_name(t):
    """Liftens namn i OSM utan nummer först: ”F2 Toppekspressen” → ”Toppekspressen”."""
    return re.sub(r"^[A-ZÅÄÖ]{1,2}\d*\s+", "", osm_name(t) if CFG.get("en") else t.get("name") or "")


def match_list(els, lift_els, names, osm_names):
    """Matchar listan ”nummer namn” mot OSM. Två sätt, inga gissningar:
    1. namnet (utan nummer) mot OSM:s name/piste:name, exakt efter normalisering;
    2. numret mot OSM:s piste:ref/ref (eller ett namn som bara är ett nummer). Numren är unika över
       Trysils fyra områden, så de matchas över hela orten. OSM-lägets närmaste område loggas som kontroll:
       pistkartan 2026/27 visar att SkiStars områden inte är geografiska (14 och 78 ligger vid Skihytta resp.
       mitt i backen men räknas till Turistsenteret). Namnträffar måste däremot ligga i rätt område. Allt loggas."""
    areas = CFG.get("areas")
    acen = {}
    # Liftens nummer står i ref eller först i namnet (”H1 Høgekspressen”)
    code = lambda e: (e["tags"].get("ref") or (e["tags"].get("name") or "").split(" ")[0]).strip()
    if areas:
        for area, letter in areas.items():
            if CFG.get("area_by_lift"):  # Åre: OSM-liftar med samma namn som SkiStars liftar i området
                pts = [centroid(e) for e in lift_els if (AREA_LIFT.get(norm(osm_lift_name(e["tags"])))
                                                         or prefix_match(AREA_LIFT, norm(osm_lift_name(e["tags"])))) == area]
            else:
                pts = [centroid(e) for e in lift_els if re.fullmatch(letter + r"R?\d+", code(e))]
            pts = [p for p in pts if p]
            if pts:
                acen[area] = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
            print(f"Område {area}: {len(pts)} OSM-liftar med bokstaven {letter}, mitt {acen.get(area)}")

    # Åre: området avgörs av närmaste liftpunkt (inte närmaste områdesmitt), eftersom Åre bys östra del
    # (Tottliften) ligger närmare Björnens mitt än Åre bys
    lpts = []
    if CFG.get("area_by_lift"):
        for e in lift_els:
            a = AREA_LIFT.get(norm(osm_lift_name(e["tags"]))) or prefix_match(AREA_LIFT, norm(osm_lift_name(e["tags"])))
            if a:
                lpts += [(to_xy(p["lat"], p["lon"]), a) for p in e.get("geometry", [])]

    def area_of(el):
        c = centroid(el)
        if c and lpts:
            d, a = min((math.dist(to_xy(*c), xy), a) for xy, a in lpts)
            return a, d
        if not c or not acen:
            return None, None
        d = sorted((math.dist(to_xy(*c), to_xy(*v)), a) for a, v in acen.items())
        return d[0][1], d[0][0]
    by_name, by_ref = {}, {}
    inside = INSIDE.get(CFG.get("inside"))
    for el in els:
        t = el.get("tags", {})
        nm = osm_name(t)
        if inside and not (centroid(el) and inside(centroid(el))):
            continue  # Niseko: bara Grand Hirafus nedfarter
        osm_names.add(nm)
        if nm:  # Åre: ”12 Gunnilbacken” → ”Gunnilbacken”
            by_name.setdefault(nkey(re.sub(r"^\d+\s+", "", nm) if CFG.get("strip_nr") else nm), []).append(el)
        ref = (t.get("piste:ref") or t.get("ref") or "").strip()
        num_name = re.fullmatch(r"(?:Nr\s*)?(\d+)", nm.strip())
        if num_name and not ref:
            ref = num_name.group(1)  # OSM-nedfart som heter ”47” utan ref
        # En namngiven OSM-nedfart matchas bara på namn, utom kända fall som pistkartan bekräftar
        # (REF_OK). Trysil: OSM:s ”Fun Ride” (ref 81) ligger där pistkartan 2026/27 har 81, vid Fun Ride-skylten.
        if nm and not re.fullmatch(r"(Nr\s*)?[\d,\s]+", nm) and (ORT, nm) not in REF_OK:
            ref = ""
        # Niseko: bara namn. Numren är Grand Hirafus, och andra områden kan ha samma nummer i OSM.
        if ref and not CFG.get("en"):
            by_ref.setdefault(ref, []).append((el, area_of(el)[0] if areas else None))
    found, used, how = {}, set(), {}
    for n in names:
        m = re.match(r"(\w+)\s+(.*)", n)
        nr, rest = (m.group(1), m.group(2)) if m else ("", n)
        hit = by_name.get(nkey(ALIAS.get(rest, rest))) if rest not in (areas or {}) else None
        if CFG.get("osm_map") is not None:  # Furano: bara kopplingarna i osm_map, med svårighet och läge
            hit = []
            for nm_, d_, lon_ in CFG["osm_map"].get(n, []):
                for e in by_name.get(nkey(nm_), []):
                    c = centroid(e)
                    if d_ and e.get("tags", {}).get("piste:difficulty") != d_:
                        continue
                    if lon_ and not (c and lon_[0] <= c[1] < lon_[1]):
                        continue
                    hit.append(e)
            hit = hit or None
        if hit and areas:  # namnträff måste ligga i samma område som SkiStar anger
            own = AREA_OF.get(n)
            grp = lambda a: CFG.get("area_group", {}).get(a, a)  # Åre: Högzon och Åre by räknas som ett område här
            bad = [area_of(e)[0] for e in hit if centroid(e) and grp(area_of(e)[0]) != grp(own)
                   and n not in CFG.get("area_ok", [])]  # utan geometri: hoppa över
            if bad and CFG.get("area_by_lift"):
                # Åre: samma namn finns i flera områden (Fjällbacken 18 och 81, Dalbacken): behåll vägarna i rätt område
                keep = [e for e in hit if not (centroid(e) and grp(area_of(e)[0]) != grp(own))]
                print(f"  {n}: {len(hit) - len(keep)} OSM-vägar med namnet ligger närmast {', '.join(sorted(set(b or '?' for b in bad)))}, "
                      f"inte {own}: {'tas bort' if keep else 'matchas inte'}")
                hit, bad = keep or None, []
            if bad:
                print(f"  {n}: OSM-namnet finns men närmast {', '.join(sorted(set(b or '?' for b in bad)))}, inte {own}: matchas inte")
                hit = None
        if hit:
            how[n] = "namn"
        else:
            if areas and rest not in areas:  # namngiven nedfart utan namnträff matchas inte på nummer
                continue
            cand = by_ref.get(nr, [])
            if cand:
                hit = [e for e, _ in cand]
                near = sorted({a or "?" for _, a in cand})
                how[n] = "nummer" + (f" (OSM-läget närmast {', '.join(near)})" if areas else "")
        if hit:
            for e in hit:
                found.setdefault(n, []).extend(lines(e))
                t = e.get("tags", {})
                if is_lit(t):
                    LIT.add(n)
                used.add(osm_name(t) or f"ref {t.get('piste:ref') or t.get('ref')}")
    print("Matchning per nedfart:")
    for n in names:
        print(f"  {n}: {how.get(n, 'SAKNAS')}")
    return found, used


# Les Contamines: OSM-taggarnas svårighet i Frankrike (novice = grön, easy = blå, intermediate = röd, advanced = svart)
DIFF_FR = {"novice": "g", "easy": "b", "intermediate": "r", "advanced": "k", "expert": "k"}


def in_contamines(c):
    """Grovt område för Les Contamines–Hauteluce. Utesluter Saint-Gervais och Megève på andra sidan Mont Joly
    (väster om 6.655 norr om 45.795) och Les Saisies väster om 6.625, där samma namn finns (Chamois, Plan, Les Prés)."""
    lat, lon = c
    return lon >= 6.625 and (lon > 6.70 or lat < 45.795 or (lon >= 6.655 and lat < 45.812))


def norm_fr(s):
    """Normalisering utan inledande artikel: ”Les Coins Bas” → ”coinsbas”, ”La Bûche” → ”buche”."""
    s = re.sub(r"^(?:(?:les|la|le)\s+|l')", "", (s or "").strip().lower())  # ”les” före ”le”
    return norm(s)


def match_plain(els, slopes, osm_names):
    """Namn utan nummer (Les Contamines). Bara exakt namnträff efter norm_fr (och alias), inom in_contamines().
    Har OSM-vägen en svårighet måste den stämma med källans färg; annars matchas den inte (loggas).
    Inga gissningar: delade namn i källan (Les Coins Bas/Haut) och namn som saknas lämnas utan sol."""
    alias = CFG.get("alias", {})
    by_name = {}
    for el in els:
        nm = osm_name(el.get("tags", {}))
        c = centroid(el)
        if not nm or not c or not in_contamines(c):
            continue
        osm_names.add(nm)
        by_name.setdefault(norm_fr(nm), []).append(el)
    found, used = {}, set()
    print("Matchning per nedfart:")
    for s_ in slopes:
        n, d = s_["n"], s_["d"]
        hit = by_name.get(norm_fr(alias.get(n, n)), [])
        ok = [e for e in hit if d == "o" or DIFF_FR.get(e["tags"].get("piste:difficulty"), d) == d]
        if hit and not ok:
            print(f"  {n}: OSM-namnet finns men färgen stämmer inte "
                  f"({', '.join(sorted({e['tags'].get('piste:difficulty', '-') for e in hit}))} mot {d}): matchas inte")
            continue
        if not ok:
            print(f"  {n}: SAKNAS")
            continue
        for e in ok:
            found.setdefault(n, []).extend(lines(e))
            used.add(osm_name(e["tags"]))
            if is_lit(e["tags"]):
                LIT.add(n)
        print(f"  {n}: namn ({len(ok)} OSM-vägar)")
    return found, used


def main():
    data = json.load(open(DATA, encoding="utf-8"))
    src = data if ORT == "hemsedal" else data[ORT]
    if "slopes" not in src and CFG["names"] in ("list", "plain"):
        raise SystemExit(f"data.json saknar {ORT}: kör update_data.py först")
    lift_type = {l["n"]: l.get("t") for l in src["lifts"]}
    lift_names = list(lift_type)
    # Tänndalen: "L2 TP Express" -> "TP Express" -> alias "Tännporten Express"
    bare = lambda n: re.sub(LIFT_CODE, "", n) if ORT != "hemsedal" else n
    if CFG.get("lift_prefix"):  # Furano: ”A Furano Ropeway” → ”Furano Ropeway”
        bare = lambda n: re.sub(CFG["lift_prefix"], "", n)
    if CFG["names"] == "plain":  # ”TSD de Nant Rouge” → ”Nant Rouge”, ”TSD du Col” → alias ”Col du Joly”
        bare = lambda n: re.sub(r"^(TC|TSD|TS|TK|TLC)\s+((de la|de l'|des|du|de|d')\s*)?", "", n)
    lalias = {**ALIAS, **CFG.get("lift_alias", {})}
    # Namn utan typ kan krocka (Les Contamines: TC du Signal och TK du Signal), så varje nyckel har en lista
    want_lift = {}
    for n in lift_names:
        want_lift.setdefault(norm(lalias.get(bare(n), bare(n))), []).append(n)

    try:
        els = overpass()
    except RuntimeError:
        if not LIT_ONLY:
            raise
        # --lit utan Overpass (12 dec 2026, alla speglar nere): behåll terrängfilens lista och lägg till lit_add
        doc = json.load(open(OUT, encoding="utf-8"))
        names = set(doc.get("slopes", {})) | set(doc.get("missing", []))
        doc["lit"] = sorted(n for n in (set(doc.get("lit", [])) | set(CFG.get("lit_add", []))) - set(CFG.get("lit_remove", [])) if n in names)
        with open(OUT, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
            f.write("\n")
        print(f"Overpass svarar inte: behöll terrängfilens upplysta och lade till lit_add ({len(doc['lit'])} nedfarter)")
        return
    print(f"Overpass: {len(els)} element")
    lift_els = [e for e in els if e.get("tags", {}).get("aerialway") in ALL_OSM]  # inte stationer, master m.m.
    if CFG["names"] == "plain":  # bara liftar inom området (Megève har t.ex. ”Col”)
        lift_els = [e for e in lift_els if centroid(e) and in_contamines(centroid(e))]
    els = [e for e in els if not e.get("tags", {}).get("aerialway")]
    diff = {}
    if CFG["names"] == "data":
        names = [s["n"] for s in data["slopes"]]
        want = {norm(ALIAS.get(n, n)): n for n in names}
    elif CFG["names"] == "plain":
        osm_names_list([e for e in els if centroid(e) and in_contamines(centroid(e))], diff)  # bara loggen
        names = [s_["n"] for s_ in data[ORT]["slopes"]]
        want = {}
    elif CFG["names"] == "list":
        osm_names_list(els, diff)  # bara loggen
        names = [s_["n"] for s_ in data[ORT]["slopes"]]
        AREA_OF.update({s_["n"]: s_["a"] for s_ in data[ORT]["slopes"] if s_.get("a")})
        AREA_LIFT.update({norm(lalias.get(bare(l["n"]), bare(l["n"]))): l["a"] for l in src["lifts"] if l.get("a")})
        want = {}
    else:
        osm_names_list(els, diff)  # bara loggen
        names = [map_name(nr, n) for nr, n, _ in MAP_T]
        # Bara namngivna nedfarter matchas, och bara exakt (kartans namnlösa och gissningar lämnas utan sol)
        want = {norm(ALIAS.get(n, n)): map_name(nr, n) for nr, n, _ in MAP_T if n}
    found, osm_names, used = {}, set(), set()
    if CFG["names"] == "list":
        found, used = match_list(els, lift_els, names, osm_names)
    elif CFG["names"] == "plain":
        found, used = match_plain(els, data[ORT]["slopes"], osm_names)
    for el in (els if CFG["names"] not in ("list", "plain") else []):
        nm = osm_name(el.get("tags", {}))
        osm_names.add(nm)
        key = norm(nm)
        target = want.get(key)
        if not target and CFG["names"] == "data":  # tillåt "Trolløypa" mot "Trolløypa (nedre)" osv.
            target = prefix_match(want, key)
        if target:
            found.setdefault(target, []).extend(lines(el)); used.add(nm)
            if is_lit(el.get("tags", {})):
                LIT.add(target)
    # Åre (12 dec 2026): nedfarter utan namn i OSM, bedömda med pistkartan 2026/27. osm_ids: namnlösa (eller
    # annorlunda namngivna) OSM-vägar som ligger där kartan har nedfarten. along_lift: nedfarten går längs liften
    # (barnbackar bredvid sin lift); liftens OSM-linje används som nedfart. Bara när OSM saknar nedfarten.
    by_id = {e["id"]: e for e in els}
    for n, ids in CFG.get("osm_ids", {}).items():
        if n in names and not any(len(q) > 1 for q in found.get(n, [])):  # saknas, eller namnträff utan linje (relation)
            found.pop(n, None)
            hit = [by_id[i] for i in ids if i in by_id]
            for e in hit:
                found.setdefault(n, []).extend(lines(e))
                if is_lit(e.get("tags", {})):
                    LIT.add(n)
            if hit:
                APPROX.add(n)
            print(f"  {n}: OSM-väg enligt pistkartan ({', '.join(str(e['id']) for e in hit) or 'saknas i svaret'})")
    for n, ln in CFG.get("along_lift", {}).items():
        if n in names and not any(len(q) > 1 for q in found.get(n, [])):
            key = norm(lalias.get(bare(ln), bare(ln)))
            # Typen måste stämma, som vid liftmatchningen (Trysil har både knappliften och ett rullband ”Eventyr”)
            ok_t = OSM_TYPES.get(lift_type.get(ln), ALL_OSM) | CFG.get("lift_osm_type", {}).get(ln, set())
            hit = [e for e in lift_els if norm(osm_lift_name(e["tags"])) == key and e["tags"].get("aerialway") in ok_t]
            if hit:
                found[n] = lines(hit[0])
                APPROX.add(n)
            print(f"  {n}: längs {ln} ({'OSM-liften ' + str(hit[0]['id']) if hit else 'liften saknas i OSM'})")
    for n, other in CFG.get("same_as", {}).items():
        if n in names and other in found and not any(len(q) > 1 for q in found.get(n, [])):
            found[n] = found[other]
            APPROX.add(n)
            print(f"  {n}: samma linje som {other}")
    print(f"Matchade {len(found)} av {len(names)} nedfarter")
    print("Saknas i OSM:", ", ".join(n for n in names if n not in found) or "inga")
    print("OSM-namn utan match:", ", ".join(sorted(n for n in osm_names if n and n not in used)) or "inga")
    if CFG["names"] == "list":
        refs = sorted({f"{e['tags'].get('piste:ref') or e['tags'].get('ref')}" for e in els if (e['tags'].get('piste:ref') or e['tags'].get('ref'))}, key=lambda r: (len(r), r))
        print("OSM-ref (alla):", ", ".join(refs) or "inga")

    lit = sorted(n for n in (LIT | set(CFG.get("lit_add", []))) - set(CFG.get("lit_remove", [])) if n in names)
    print("Upplysta enligt OSM:", ", ".join(sorted(LIT)) or "inga", "| tillagda:", ", ".join(CFG.get("lit_add", [])) or "inga",
          "| borttagna:", ", ".join(CFG.get("lit_remove", [])) or "inga")
    print("Upplysta OSM-vägar utan match:", ", ".join(f"{osm_name(e.get('tags', {})) or '(utan namn)'} {e['id']} {centroid(e)}"
                                                   for e in els if is_lit(e.get("tags", {})) and osm_name(e.get("tags", {})) not in used) or "inga")
    if LIT_ONLY:  # skriv bara in listan i den befintliga terrängfilen, rör inget annat
        doc = json.load(open(OUT, encoding="utf-8"))
        doc["lit"] = lit
        with open(OUT, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
            f.write("\n")
        print(f"Skrev upplysta i {CFG['out']}: {len(lit)} nedfarter")
        return

    # punkter längs nedfarterna
    pts = {n: sample(p, SAMPLES) for n, p in found.items()}
    pts = {n: p for n, p in pts.items() if p}
    between = {}  # line_between: (namn, liftlinje 1, liftlinje 2), dalstationerna avgörs när höjdmodellen finns
    for n, (l1, l2) in CFG.get("line_between", {}).items():
        if n not in names or n in pts:
            continue
        ends = []
        for ln in (l1, l2):
            key = norm(lalias.get(bare(ln), bare(ln)))
            hit = [e for e in lift_els if norm(osm_lift_name(e["tags"])) == key and len(e.get("geometry", [])) > 1]
            if hit:
                g = hit[0]["geometry"]
                ends.append([(g[0]["lat"], g[0]["lon"]), (g[-1]["lat"], g[-1]["lon"])])
        if len(ends) == 2:
            between[n] = ends
        print(f"  {n}: rak linje mellan {l1} och {l2} ({'båda liftarna finns' if len(ends) == 2 else 'lift saknas i OSM'})")
    allxy = [q for p in pts.values() for q in p]
    if not allxy and not lift_els:  # Furano (10 dec 2026): inga nedfarter matchade, men liftarna räcker
        raise SystemExit("Inga punkter, avbryter")

    dem = Dems(DEM_URLS)
    h = lambda x, y: dem(*to_ll(x, y))
    for n, ends in between.items():  # den lägre änden av varje lift = dalstationen
        lo = [min(e, key=lambda p: h(*to_xy(*p)) if h(*to_xy(*p)) is not None else 1e9) for e in ends]
        p_ = sample([lo], SAMPLES)
        if p_:
            pts[n] = p_
            found[n] = [lo]
            APPROX.add(n)
    if CFG.get("log_ends"):
        # Furano (10 dec 2026): OSM har nedfarterna under äldre namn. Logga varje OSM-väg med start och mål
        # (höjd och läge), längd och svårighet, för att kunna jämföra med Prince Hotels start- och målhöjder per kod.
        print("OSM-vägar (namn | svårighet | längd | topp z lat,lon | botten z lat,lon):")
        for el in els:
            t = el.get("tags", {})
            for poly in lines(el):
                if len(poly) < 2:
                    continue
                xy = [to_xy(*q) for q in poly]
                zs = [h(*q) for q in (xy[0], xy[-1])]
                if None in zs:
                    continue
                ln = sum(math.dist(a_, b_) for a_, b_ in zip(xy, xy[1:]))
                top, bot = (0, -1) if zs[0] >= zs[1] else (-1, 0)
                print(f"  {osm_name(t) or '(utan namn)'} {el['id']}{' (upplyst)' if is_lit(t) else ''} | {t.get('piste:difficulty', '-')} | {ln:.0f} m | "
                      f"{max(zs):.0f} {poly[top][0]:.4f},{poly[top][1]:.4f} | {min(zs):.0f} {poly[bot][0]:.4f},{poly[bot][1]:.4f}")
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
            hor = horizon(h, x, y, z0 + 1.7)  # från ögonhöjd
            lat, lon = to_ll(x, y)
            rows.append({"lat": round(lat, 5), "lon": round(lon, 5), "z": round(z0), "s": round(slope, 1), "a": round(aspect), "h": hor})
        if not rows:
            continue
        out[n] = rows
        print(f"  {n}: {len(rows)} punkter, lutning {sum(r['s'] for r in rows) / len(rows):.0f}°, "
              f"riktning {', '.join(str(r['a']) for r in rows)}")

    # Liftar: punkter längs linjen, horisont från ögonhöjd (stol/kabin eller stående) och färdriktning uppåt
    # (från dalstationen mot toppstationen, 0 = norr). Lutning och väderstreck spelar ingen roll.
    lifts, lift_osm = {}, set()
    for el in lift_els:
        nm = osm_lift_name(el["tags"])  # ”F2 Toppekspressen” → ”Toppekspressen”
        lift_osm.add(f"{el['tags'].get('ref', '')} {nm} ({el['tags'].get('aerialway')})".strip())
        key = norm(nm)
        cands = want_lift.get(key) or prefix_match(want_lift, key) or []
        aw = el["tags"]["aerialway"]
        target = next((n for n in cands if n not in lifts and aw in OSM_TYPES.get(lift_type[n], ALL_OSM) | CFG.get("lift_osm_type", {}).get(n, set())), None)
        if not target:
            if cands:
                print(f"  OSM-liften {nm} ({aw}): typen stämmer inte med {', '.join(f'{n} ({lift_type[n]})' for n in cands)}, eller redan matchad")
            continue
        eye = LIFT_EYE.get(aw, LIFT_EYE_GROUND)
        line = [(p["lat"], p["lon"]) for p in el.get("geometry", [])]
        if len(line) < 2:
            continue
        a, b = to_xy(*line[0]), to_xy(*line[-1])
        za, zb = h(*a), h(*b)
        if za is None or zb is None:
            continue
        if za > zb:
            a, b = b, a
        up = (math.degrees(math.atan2(b[0] - a[0], b[1] - a[1])) + 360) % 360
        rows = []
        for (x, y) in sample([line], SAMPLES):
            z0 = h(x, y)
            if z0 is None:
                continue
            lat, lon = to_ll(x, y)
            rows.append({"lat": round(lat, 5), "lon": round(lon, 5), "z": round(z0), "h": horizon(h, x, y, z0 + eye)})
        if rows:
            lifts[target] = {"up": round(up), "pts": rows}
            print(f"  lift {target} ({aw}): {len(rows)} punkter, uppåt {round(up)}°, {min(za, zb):.0f}–{max(za, zb):.0f} m")
    print(f"Matchade {len(lifts)} av {len(lift_names)} liftar. Saknas:", ", ".join(n for n in lift_names if n not in lifts) or "inga")
    print("OSM-liftar:", ", ".join(sorted(lift_osm)) or "inga")

    doc = {"built": time.strftime("%Y-%m-%d"), "azStep": AZ_STEP, "hUnit": 0.1,
           "source": "Lägen: © OpenStreetMap-bidragsgivare (ODbL). Höjd: Copernicus GLO-90 (© DLR/Airbus, ESA).",
           "slopes": out, "missing": [n for n in names if n not in out], "lifts": lifts, "lit": lit,
           "approx": sorted(n for n in APPROX if n in out)}

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")
    print(f"Skrev {CFG['out']}: {len(out)} nedfarter, {len(lifts)} liftar")


if __name__ == "__main__":
    main()
