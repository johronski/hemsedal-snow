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
# Inställningar per ort. Välj med argumentet (standard hemsedal).
#   names: "data" = nedfarternas namn från data.json (SkiStar); "map" = listan MAP_T nedan (Tänndalens pistkarta);
#          "list" = data.json[ort]["slopes"] med nummer först (”17 Turistsenteret”, ”1 Skidskolebacken”), se match_list()
#          "plain" = data.json[ort]["slopes"] utan nummer (Les Contamines), se match_plain()
#   tiles: höjdmodellens rutor (fler än en när horisonten når över en rutkant)
ORTS = {
    "hemsedal": {"center": (60.857, 8.475), "search": 7000, "tiles": ["N60_00_E008_00"],
                 "log_ends": True, "out": "terrain.json", "names": "data"},
    "tanndalen": {"center": (62.545, 12.305), "search": 6000, "tiles": ["N62_00_E012_00"],
                  "log_ends": True, "out": "terrain-tanndalen.json", "names": "map",
                  # Kvällsåkning i Hamra (tanndalen.com/en/skiing/night-skiing, 12 dec 2026): ”Renslingan, Hamrasnabben,
                  # Renen, Headstråket and parts of Santa Cruz” är upplysta. OSM har ingen belysning för Tänndalen.
                  "lit_add": ["43 Renslingan", "36 Hamrasnabben", "44 Renen", "48 Headstråket", "46 Santa Cruz"]},
    "trysil": {"center": (61.31, 12.22), "search": 7000, "tiles": ["N61_00_E012_00"],
               "log_ends": True, "out": "terrain-trysil.json", "names": "list",
               # Områdenas namn i listan → liftnummerns bokstav (T7, F2, S1, H1). Områdets läge räknas
               # fram ur OSM-liftarna med de bokstäverna, och numrerade nedfarter matchas mot närmaste område.
               "areas": {"Turistsenteret": "T", "Fageråsen": "F", "Skihytta": "S", "Høgegga": "H"}},
    # Åre (12 dec 2026): SkiStars fyra listor som i Trysil. Duved och Tegefjäll är en lista. OSM:s liftar har bara
    # numret (”22”), inte SkiStars bokstav, så områdets läge räknas fram ur OSM-liftar med samma namn som SkiStars
    # liftar i området (area_by_lift). Högzon ligger ovanför Åre by (Kabinbanan Å29 står i Högzons lista), så de två
    # räknas som samma område när en namnträff kontrolleras (area_group); Duved och Björnen ligger 6–10 km bort.
    # OSM har ofta numret först i nedfartens namn (”12 Gunnilbacken”): strip_nr. Området sträcker sig från Tegefjäll
    # (ca 12.96) till Björnen (ca 13.15): två höjdrutor.
    "are": {"center": (63.40, 13.02), "search": 10000, "tiles": ["N63_00_E013_00", "N63_00_E012_00"],
            "out": "terrain-are.json", "names": "list", "strip_nr": True, "area_by_lift": True,
            "areas": {"Åre by": "Å", "Högzon": "H", "Björnen": "B", "Duved": "D", "Tegefjäll": "D"},
            "area_group": {"Högzon": "Åre by", "Tegefjäll": "Duved"}, "log_ends": True,
            # Fjällblicken (ref 104 i OSM, som SkiStars nummer) går från Sadeln ner mot Björnen-sidan: ingen områdeskontroll
            "area_ok": ["104 Fjällblicken"],
            # Nedfarter som saknar namn i OSM, bedömda 12 dec 2026 med pistkartan 2026/27 och OSM-vägarnas ändar och
            # höjder (loggen ”OSM-vägar”, närmaste liftände):
            "osm_ids": {
                "39 Rödhaken": [1441693038],       # grön 625→613 m längs Å16 Rödhakeliften (613–626), barnområdet Rödkullen
                "37 Ripan": [209229750],           # grön 706→634 m från Ripanliften 2:s topp till Ripanliftens dal
                "38 Valles äventyrsbana": [1443001310],  # grön 704→646 m bredvid Ripan (kartan: 38 och 37 sida vid sida; inbördes oklart)
                "47 Worldcupleden": [48427124],    # 898→845 m från Rödkulleliftens topp till Gondolens dal (kartans gröna streckade 47)
                "50 Bräckeleden": [203626143, 203626150, 203626146, 203626139, 1443001301, 1443001302, 1443001303],
                                                   # OSM:s Bräckevägen från VM8:ans topp + namnlös fortsättning ner till Bräckeliftens dal (664→538 m)
                "83 Tväråvalvsbacken": [36166783],  # röd 1187→933 m längs H25 Nedre Tväråvalvsliftarna (935–1202)
                "116 Mårdbacken": [32647687],      # grön 538→532 m längs B43 Mårdenliften
                "6 Träningsbacken Puckeln": [327550733],  # OSM:s ”Träningsbacken” (advanced, svart) bredvid 4 Träningsbacken (röd)
                # 12 dec 2026 eftermiddag, med Åres och Björnens pistkartor (användarens begäran: även parkerna):
                "103 Bibbos brant": [209229742, 1353041842],  # två röda från Sadeln längs Å34 (821→569 och 826→729 m)
                "118 Järvbacken": [32647645],      # OSM:s ”Förbacken” (Förberget): blå 712→543 m, Järvenliftens topp → Nalleliftens dal
                "119 Järvsvängen": [32647697],     # OSM:s ”Försvängen”, bredvid, samma ändar, upplyst
                "121 Örnleden": [32647647],        # grön 697→654 m från Björnlandet till Copperhill-liftens dal
                "122 Örnbacken": [32647705],       # grön 702→654 m längs B46 Copperhill-liften
                "5 Skistar Snow Park": [1372727372]},  # Duved: medel 677→629 m nedanför Hamreliftens topp, där kartan har parken
            # Barnbackar och parker längs sin lift (Björnens pistkarta bekräftar barnbackarna; parkerna i Åre by ligger
            # på båda sidor om Bräckeliften, Garden vid dess dalstation)
            "along_lift": {"115 Lokattsbacken": "B41 Lokattliften", "117 Nallebacken": "B45 Nalleliften",
                           "123 Getvalsbacken": "B48 Getvalsliften",
                           "51 SkiStar Snow Park Svart linje": "Å21 Bräckeliften", "52 SkiStar Snow Park Röd linje": "Å21 Bräckeliften",
                           "53 SkiStar Snow Park Blå linje": "Å21 Bräckeliften", "54 SkiStar Snow Park Blå linje Pepsi": "Å21 Bräckeliften",
                           "Snow Park Grön linje": "Å21 Bräckeliften", "Garden (belyst parkområde)": "Å21 Bräckeliften"},
            # Samma linje som en annan nedfart: barnslingan längs 48, 46 och 34 vid Rödkullen
            "same_as": {"48,46,34 Valles Ski Adventure": "46 Rödkulleleden"},
            # Rak linje mellan två liftars dalstationer: 101 Tottbryggan (blå) från Fjällgårdsexpressen till Tottliften
            "line_between": {"101 Tottbryggan": ("Å34 Fjällgårdsexpressen", "Å35 Tottliften")},
            # Upplysta utöver OSM: Garden heter ”belyst parkområde”; parken i Duved har kvällsbelysning på pistkartan
            "lit_add": ["Garden (belyst parkområde)", "5 Skistar Snow Park"],
            "lift_alias": {"Lokattliften": "Lokattsliften"}},
    "klappen": {"center": (61.035, 13.335), "search": 5000, "tiles": ["N61_00_E013_00", "N60_00_E013_00"],
                "log_ends": True, "out": "terrain-klappen.json", "names": "list"},
    # Les Contamines (5 dec 2026): nedfarterna har inga nummer, se match_plain(). Mont Blanc ligger 11–12 km bort
    # mot öst-nordost, utanför MARGIN_M, men åt det hållet står solen aldrig under öppettid på vintern
    # (horisont 10 mot 30 km skilde bara mot 0–70°). En höjdruta räcker.
    "contamines": {"center": (45.795, 6.69), "search": 6500, "tiles": ["N45_00_E006_00"],
                   "log_ends": True, "out": "terrain-contamines.json", "names": "plain",
                   # Källans namn → OSM:s (pistkartan har ”route col-signal” vid Signal)
                   "alias": {"Col Signal": "Route Col-Signal", "Route Col Ruelle": "Route Col - Ruelle"},
                   "lift_alias": {"Col": "Col du Joly"}},
    # Niseko (8 dec 2026): Grand Hirafus 22 nedfarter (”1 Family Course”) och alla fyra områdenas liftar.
    # OSM:s name är ofta japanskt, så name:en prövas först (en) och ”Course” räknas inte i namnet.
    # Yotei (1898 m) ligger ca 15–20 km österut, så horisonten räknas till 25 km (margin). En höjdruta.
    "niseko": {"center": (42.862, 140.685), "search": 6000, "tiles": ["N42_00_E140_00"],
               "out": "terrain-niseko.json", "names": "list", "en": True, "margin": 25000, "inside": "hirafu",
               # Nattpisterna (gulkantade) på Niseko Uniteds pistkarta 2026/27 (12 dec 2026); OSM har ingen belysning i Hirafu
               "lit_add": ["1 Family Course", "2 Sennoki Course", "3 Alpen Course", "6 Super Course", "7 Beginners Access",
                           "8 Green Course", "9 Furiko Course", "13 Kogen Course", "14 Boyo Course", "16 Kokutai Course"],
               # Statussidans liftnamn → OSM:s (8 dec 2026). Ace Quad Lift #3 och King Sixpack Lift #3 är nya 2026/27
               # och går enligt pistkartan 2026/27 där OSM:s Ace Pair #3 och King Hooded Lift #3 går (9 dec 2026,
               # kontrollerat mot grannliftarnas stationer i loggen). Shinmori Gondola (”Shin Mori-no Gondola”, ny
               # 2026/27) ersätter Mori-no Chair på samma linje; första etappen går från dalen till en mellanstation
               # på 670 m (andra etappen till 970 m i dec 2027). OSM:s Mori-no Chair går 341–675 m (9 dec 2026).
               # OSM har den fortfarande som stollift, därav lift_osm_type.
               "lift_osm_type": {"Shinmori Gondola": {"chair_lift"}},
               "lift_alias": {"Shinmori Gondola": "Mori-no Chair", "Ace Quad Lift #3": "Ace Pair #3", "King Sixpack Lift #3": "King Hooded Lift #3",
                              "Ace Family Quad Lift": "Ace Family Quad #1", "Ace Pair Lift #4": "Ace Pair #4",
                              "King Single Lift #4": "King Lift #4", "King Holiday Pair Lift": "King Holiday Pair #1",
                              "Hanazono Quad Lift #2": "Hanazono Quad #2", "Hanazono Hooded Quad Lift #3": "Hanazono Quad #3",
                              "Annupuri Gondola": "Niseko Annupuri Gondola", "Jumbo Hooded Quad Lift #1": "Jumbo Quad Lift #1",
                              "Jumbo Pair Lift #3": "Jumbo Pair #3", "Jumbo Pair Lift #4": "Jumbo Pair #4"}},
    # Furano (10 dec 2026): Prince Hotels 28 nedfarter med kartans koder (”D1”, ”Premium Zone”) och 11 liftar med
    # kartans bokstav först (”A Furano Ropeway”, lift_prefix tar bort den). Ashibetsu-dake (1726 m) ligger ca 15 km
    # söderut, så horisonten räknas till 25 km. En höjdruta.
    "furano": {"center": (43.325, 142.345), "search": 6000, "tiles": ["N43_00_E142_00"],
               "out": "terrain-furano.json", "names": "list", "en": True, "margin": 25000, "lift_prefix": r"^[A-Z]\s+", "log_ends": True,
               # Prince Hotels koder → OSM:s äldre namn (10 dec 2026). Jämfört Prince Hotels start- och målhöjd, längd,
               # svårighet och beskrivning per kod med OSM-vägarnas (loggen ”OSM-vägar”, höjd från GLO-90). Ett namn kan
               # bestå av flera vägar som hör till olika koder; då väljs vägarna med svårighet (diff) eller läge (östlig
               # längd för vägens mittpunkt, lon). Osäkra (A1, B2, C2, K3, F7) är inte med: se CLAUDE.md.
               # (OSM-namn, svårighet i OSM eller None, (lon från, lon till) eller None)
               "osm_map": {
                   "E1": [("Panorama", None, None)],            # 1064→925 / 1062→930, 430/513 m
                   "E2": [("Technical", None, None)],           # 1064→883 / 1062→890, 620/606 m
                   "D1": [("Sailer", "easy", None)],            # 899→723 / 890→718, 795/751 m (övre delen)
                   "A2": [("Sailer", "intermediate", None)],    # 705→323 / 718→325, 1750/1780 m (nedre delen)
                   "D3": [("Romance", None, None)],             # 851→725 / 834→718, 530/570 m
                   "D2": [("Shirakaba", None, None)],           # 855→760 / 881→743, 510/700 m (medel)
                   "A3": [("Challenge", None, None)],           # 792→335 / 795→356, 1770/1694 m, puckel
                   "A4": [("Kumagera", None, None)],            # 812→665 / 822→664, 500/547 m
                   "B1": [("Spies", None, (142.332, 142.36))],  # 757→450 / 745→447, 1410/1272 m, övre delen medel (medel)
                   "C1": [("Prince", None, None)],              # 450→335 / 452→330, 700/780 m, vid C-liften (medel)
                   "H1": [("Link Run", None, None)],            # 830→525 / 840→530, 1500/1569 m, Furano → Kitanomine
                   "K1": [("Ladies Downhill", None, None)],     # 942→662 / 938→662, 1320/991 m
                   "Premium Zone": [("Premium Zone", None, None)],  # 930→605 / 938→616, 830/871 m
                   "K2": [("Furikozawa", None, None)],          # 745→612 / 755→609, 280/322 m, 34° (brantast)
                   "K4": [("Ura Kokabe", None, None)],          # 657→574 / 656→570, 360/320 m
                   "G1": [("Kokabe", None, None), ("Wide G", None, None)],  # 665→435 / 656→418, 1080/1122 m
                   "G2": [("Dynamic", None, None)],             # 569→435 / 570→434, 410/487 m
                   "G3": [("Giant", None, None)],               # 645→433 / 655→434, 660/702 m
                   "F1": [("Rinkan", None, None)],              # 660→318 / 662→322, 1900/1808 m, 林間 (skog)
                   "F2": [("Training B", None, None)],          # 555→350 / 577→336, 880/1080 m, träning
                   "F4": [("Azeria", None, None)],              # 370→252 / 378→251, 890/1031 m
                   "F5": [("Family G", None, None)],            # 435→250 / 425→249, 1020/1022 m
                   "F6": [("Junior G", None, None)]},           # 434→250 / 431→250, 1170/1192 m
               # Prince Hotels namn → OSM:s (10 dec 2026). Rullbanden saknar namn i OSM och matchas inte.
               "lift_alias": {"Furano Downhill Swift Lift No.1": "Furano Downhill Swift No. 1",
                              "Downhill Romance Lift No.2": "Downhill Romance No. 2", "Downhill Romance Lift No.3": "Downhill Romance No. 3",
                              "Kitanomine Swift Lift No.1": "Kitanomine Swift No. 1", "Kitanomine Romance Lift No.2": "Kitanomine Romance No. 2"}},
}
# Tänndalens 57 nedfarter enligt pistkartan 2026/27 (nummer, namn, färg g/b/r/k). Tio saknar namn
# på kartan och heter "Nr N". Samma lista finns som SLOPES_T i index.html: ändra båda.
MAP_T = [(1, "Hip-Hop", "b"), (2, "Fjället", "b"), (3, "Knix", "r"), (4, "Twist", "b"), (5, "Foxtrot", "r"),
         (6, "Svarte Svan", "k"), (7, "Myksvängen", "r"), (8, "Renlöpan", "r"), (9, "Fjällhanget", "r"),
         (10, "Skrållan", "r"), (11, "Svanlöpan", "b"), (12, "Pebe's Röda", "r"), (13, "Busklöpan", "b"),
         (14, "T-svängen", "b"), (15, "Pebe's", "k"), (16, "Maggans Fall", "k"), (17, "", "g"), (18, "Ravinen", "r"),
         (19, "", "b"), (20, "Park", "b"), (21, "Blåbärsbacken", "g"), (22, "", "g"), (23, "", "b"), (24, "", "g"),
         (25, "", "g"), (26, "", "g"), (27, "", "g"), (28, "Tännlöpan", "b"), (29, "Kläpphanget", "r"),
         (30, "Kläppbacken", "r"), (31, "Hamratraversen", "b"), (32, "Puckeln", "k"), (33, "Kläpptraversen", "r"),
         (34, "Vallhanget", "r"), (35, "Snowboardbacken", "r"), (36, "Hamrasnabben", "b"), (37, "Valltraversen", "r"),
         (38, "Vallbacken", "r"), (39, "Busktraversen", "b"), (40, "Röda Rappet", "r"), (41, "Röde Orm", "r"),
         (42, "Skogsstigen", "g"), (43, "Renslingan", "b"), (44, "Renen", "r"), (45, "Vargstupet", "k"),
         (46, "Santa Cruz", "r"), (47, "Komfort", "r"), (48, "Headstråket", "r"), (49, "4 Motion Hill", "r"),
         (50, "Lodgesvängen", "b"), (51, "Gröngölingen", "g"), (52, "Boardercross", "b"), (53, "Barnbacken", "g"),
         (54, "Fäbodsvängen", "g"), (55, "Evas Lilla Gröna", "g"), (56, "Lämmelstupet", "k"), (57, "Forbondelöpan", "g")]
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
         "Vargenbacken": "Vargbacken"}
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

    def at(self, lat, lon):
        c, r = self.inv * (lon, lat)
        c -= 0.5; r -= 0.5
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
            hit = [e for e in lift_els if norm(osm_lift_name(e["tags"])) == key]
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
