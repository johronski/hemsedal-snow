#!/usr/bin/env python3
"""Hämtar snödjup och status från SkiStar (Hemsedal, Trysil, Åre), tanndalen.com/SLAO (Tänndalen),
klappen.se (Kläppen), lescontamines.net (Les Contamines), Grand Hirafu (Niseko) och Prince Hotels/Furapuri (Furano), samt prognos
från Open-Meteo för alla åtta, till data.json.

Körs varje timme av workflowen update-data.yml. Bara standardbiblioteket.

- Om en källa fallerar behålls föregående värden, så att sidan aldrig blir tom.
- data.json skrivs bara när datan ändrats (tidsstämplarna räknas inte), så att det
  inte blir en commit varje timme.
- Avslutar med kod 2 om SkiStar (Hemsedal) inte gick att läsa, annars 0. Övriga orter påverkar inte koden.
"""
import datetime as dt
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from html.parser import HTMLParser
from zoneinfo import ZoneInfo

import orter_cfg  # orter/<id>.jsonc: prognospunkt, tidszon, namn och terrängfil per ort


def meteo_url(lat, lon, elev, tz="Europe/Oslo"):
    """Open-Meteo: femdagarsprognos per dag och molnighet per timme, i ortens tid (Oslo-tid utom Niseko).
    Sidan använder samma adress."""
    return (f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&elevation={elev}"
            "&daily=snowfall_sum,temperature_2m_max,temperature_2m_min,wind_speed_10m_max,wind_gusts_10m_max"
            f"&hourly=cloud_cover&wind_speed_unit=ms&timezone={tz.replace('/', '%2F')}&forecast_days=5")


SKISTAR_URL = "https://www.skistar.com/en/ski-destinations/hemsedal/winter-in-hemsedal/weather-and-slopes/"
CFG = {c["id"]: c for c in orter_cfg.all_orter()}


def meteo_for(oid):
    """Ortens prognosadress (prognos och tidszon i orter/<id>.jsonc, samma punkt som sidan)."""
    return meteo_url(*orter_cfg.meteo_args(CFG[oid]))


METEO_URL = meteo_for("hemsedal")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data.json")
TZ = ZoneInfo("Europe/Oslo")
# Förra säsongens snödjup i nedfarterna vid toppen (”Slopes top”) enligt Freeride.se/Fnugg. Statiskt:
# Freeride visar bara innevarande säsong. 22 dec–1 jan och 26 apr–3 maj kommer från en sökmotors kopia
# av freeride.com/snow-report/hemsedal/ (4 dec 2026), övriga från freeride.se tidigare.
LAST_SEASON = [
    ("2025-12-22", 84), ("2025-12-24", 84), ("2025-12-25", 84), ("2025-12-26", 84), ("2025-12-29", 84),
    ("2025-12-30", 84), ("2025-12-31", 84), ("2026-01-01", 84), ("2026-01-11", 86), ("2026-01-30", 68),
    ("2026-02-18", 92), ("2026-04-13", 80), ("2026-04-26", 70), ("2026-04-27", 70), ("2026-04-28", 65),
    ("2026-04-29", 65), ("2026-04-30", 65), ("2026-05-01", 65), ("2026-05-02", 65), ("2026-05-03", 58),
]
STATUSES = {"open", "closed", "on hold", "opening soon", "preparing", "partially open"}
# Svårighetsgrad: färgen hos källan → g/b/r/k som sidan använder (o = park och övrigt)
DIFF = {"green": "g", "blue": "b", "red": "r", "black": "k"}
# Orterna utöver Hemsedal, var och en i en egen del av data.json
ORTER = tuple(o for o in CFG if o != "hemsedal")  # orterna under egen nyckel i data.json


def get(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "hemsedal-snow/1.0 (+github.com/johronski/hemsedal-snow)",
                                               "Accept-Language": "en"})
    # Open-Meteo: TLS-handskakningen tar ibland stopp från GitHubs maskiner (sedan minst 8 dec 2026, någon av
    # 20–25 anrop per körning; annars 0,2 s). Tre försök à 10 s i stället för ett à 30 s, samma längsta tid.
    tries = 3 if "api.open-meteo.com" in url else 1
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=10 if tries > 1 else timeout) as r:
                return r.read().decode("utf-8", "replace")
        except (urllib.error.URLError, TimeoutError) as e:
            if i == tries - 1 or isinstance(e, urllib.error.HTTPError):
                raise
            print(f"Omförsök {i + 2}/{tries} ({url.split('?')[0]}):", getattr(e, "reason", e), file=sys.stderr)
            time.sleep(2)


class Text(HTMLParser):
    """Gör om HTML till textrader, hoppar över script/style."""
    def __init__(self):
        super().__init__()
        self.lines, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript", "svg"):
            self.skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "svg") and self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip:
            t = " ".join(data.split())
            if t:
                self.lines.append(t)


def text_lines(page):
    p = Text()
    p.feed(page)
    return p.lines


MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def parse_updated(text, now=None):
    """'Updated: 2026-11-30 15:24', 'Updated: Today 09:52', 'Updated: Yesterday 18:00' eller 'Updated: 2 Dec 10:00'."""
    now = now or dt.datetime.now(TZ)
    m = re.search(r"Updated:?\s*(\d{4}-\d{2}-\d{2})\s+(\d{1,2}):(\d{2})", text, re.I)
    if m:
        return f"{m.group(1)} {int(m.group(2)):02d}:{m.group(3)}"
    m = re.search(r"Updated:?\s*(Today|Yesterday)\s+(\d{1,2}):(\d{2})", text, re.I)
    if m:
        day = now.date() - dt.timedelta(days=1 if m.group(1).lower() == "yesterday" else 0)
        return f"{day.isoformat()} {int(m.group(2)):02d}:{m.group(3)}"
    m = re.search(r"Updated:?\s*(\d{1,2})\.?\s+([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2}):(\d{2})", text, re.I)
    if m and m.group(2).lower() in MONTHS:
        mon = MONTHS[m.group(2).lower()]
        year = now.year - (1 if mon > now.month + 1 else 0)
        return f"{year}-{mon:02d}-{int(m.group(1)):02d} {int(m.group(3)):02d}:{m.group(4)}"
    return None


def parse_skistar(page, known_names):
    """Läser SkiStars sida som textrader och letar upp värdena med reguljära uttryck.

    known_names är alla liftar och nedfarter i data.json. Status hittas som en känd rad
    följd av en statusrad. Saknade värden blir None.
    """
    lines = [html.unescape(x) for x in text_lines(page)]
    text = "\n".join(lines)

    def num(pattern):
        m = re.search(pattern, text, re.I | re.S)
        return int(m.group(1)) if m else None

    out = {
        "terrain": num(r"Terrain\s*\n?\s*(\d+)\s*cm"),
        "slope": num(r"Slopes?\s*\n?\s*(\d+)\s*cm"),
        "new24": num(r"24[ -]hour snowfall\s*\n?\s*(\d+)\s*cm"),
        "new72": num(r"72[ -]hour snowfall\s*\n?\s*(\d+)\s*cm"),
    }
    out["updated"] = parse_updated(text)
    m = re.search(r"(\d+)\s*/\s*(\d+)\s*\n?\s*Open lifts", text, re.I)
    out["liftsOpen"], out["liftsTotal"] = (int(m.group(1)), int(m.group(2))) if m else (None, None)
    m = re.search(r"(\d+)\s*/\s*(\d+)\s*\n?\s*Open slopes", text, re.I)
    out["slopesOpen"], out["slopesTotal"] = (int(m.group(1)), int(m.group(2))) if m else (None, None)

    # Status per lift/nedfart: en känd rad följd (inom 3 rader) av en statusrad.
    status = {}
    for i, line in enumerate(lines):
        if line in known_names and line not in status:
            for nxt in lines[i + 1:i + 4]:
                if nxt.lower() in STATUSES:
                    status[line] = nxt.capitalize() if nxt.lower() != "on hold" else "On hold"
                    break
    out["status"] = status
    if out["updated"] is None:  # felsökning: visa rader som liknar en tidsstämpel
        for i, line in enumerate(lines):
            if re.search(r"updat|uppdat|\d{4}-\d{2}-\d{2}|\d{1,2}:\d{2}", line, re.I):
                print("DEBUG", i, repr(line[:120]), file=sys.stderr)
    return out


# ===== Gemensamt: historik och prognos =====

def today(tz=None):
    """Dagens datum i Oslo-tid (eller i tidszonen tz), '2026-12-05'."""
    return dt.datetime.now(tz or TZ).strftime("%Y-%m-%d")


def add_history(d, day, row):
    """Ett värde per dag i d['history'] (ersätter dagens om det finns), sorterat, högst 200 dagar."""
    hist = [h for h in d.get("history", []) if h.get("date") != day]
    hist.append({"date": day, **row})
    d["history"] = sorted(hist, key=lambda h: h["date"])[-200:]


def snow_of(d, ort):
    """(nysnö senaste dygnet, mättid) för orten i data.json, på samma sätt som sidan (viewS/viewT/Hemsedal)."""
    if ort == "hemsedal":
        k = d.get("skistar") or {}
        return k.get("new24"), k.get("updated")
    t = d.get(ort) or {}
    sn = t.get("snow") or {}
    sa = (CFG[ort].get("sida") or {}).get("sa")
    if sa:  # Trysil, Åre: nysnö i huvudområdet, mättid för orten
        return (sn.get(sa["main"]) or {}).get("new24"), t.get("updated")
    if ort in ("tanndalen", "contamines", "niseko", "furano", "kiroro", "tomamu"):
        return sn.get("new24"), sn.get("updated")
    return sn.get("new24"), t.get("updated")  # Kläppen anger ingen mättid


def log_new_snow(data):
    """Ortens uppmätta nysnö per mätdag i newSnow {datum: cm}, de senaste NEW_SNOW_DAYS mätdagarna (15 dec 2026).

    Sidan behöver den för föret bakåt i dagväljaren: utan den blir gårdagens ”Nysnö …” ”Vanligt vinterföre” i efterhand
    när modellen såg mindre snö än orten mätte. Dagens högsta värde gäller: SkiStar nollar sitt vid midnatt medan
    mättiden står kvar på gårdagen (16 dec 2026). Dalens egen siffra (Furano, Kiroro; new24b) sparas
    likadant i newSnowB (26 dec 2026, sju dagar). Orter utan mättid (Kläppen) hoppas över, som på sidan."""
    try:
        with open(NEW_SNOW_HIST, encoding="utf-8") as f:
            hist = json.load(f)["orter"]
    except (OSError, ValueError, KeyError):
        hist = {}
    try:  # Tomamu, sparad på main innan orten publicerades 2 jan 2027
        with open(TOMAMU_LOG, encoding="utf-8") as f:
            hist["tomamu"] = {**hist.get("tomamu", {}), **{d: v["new24"] for d, v in json.load(f)["dagar"].items()}}
    except (OSError, ValueError, KeyError):
        pass
    for o in CFG:
        n, upd = snow_of(data, o)
        d = data if o == "hemsedal" else data.get(o)
        if d is None:
            continue
        if hist.get(o):  # dagar före första hämtningen, eller äldre än de sju som sparades förut
            log = {**hist[o], **d.get("newSnow", {})}
            if o == "tanndalen":  # tidigare sparade dagar var dubbelräknade (2 jan 2027, se nedan)
                log.update(hist[o])
            d["newSnow"] = {k: log[k] for k in sorted(log)[-NEW_SNOW_DAYS:]}
        if not isinstance(n, (int, float)) or not upd:
            continue
        # Tänndalen: morgonens nya siffra har gårdagens datum tills SLAO stämplar om kl. 13. Spara den först då, annars
        # räknas samma snö både i går och i dag (2 jan 2027).
        if o == "tanndalen" and upd[:10] != today():
            continue
        for falt, cm in (("newSnow", n), ("newSnowB", (d.get("snow") or {}).get("new24b"))):
            if isinstance(cm, (int, float)):
                log = dict(d.get(falt, {}))
                log[upd[:10]] = max(cm, log.get(upd[:10], 0))
                d[falt] = {k: log[k] for k in sorted(log)[-(NEW_SNOW_DAYS if falt == "newSnow" else 7):]}


NEW_SNOW_DAYS = 14  # sidan visar summan för 7 och 14 dagar (2 jan 2027); föret räknar de sju senaste
NEW_SNOW_HIST = os.path.join(ROOT, "rapporter", "nysno-historik.json")  # källorna står i filen
TOMAMU_LOG = os.path.join(ROOT, "rapporter", "tomamu-logg.json")


def log_day_open(d, day):
    """Dagens högsta antal öppna liftar och nedfarter i dayOpen {date, lifts, slopes} (1 jan 2027).

    Les Contamines, Niseko och Kiroro visar allt som stängt när liftarna stannat för dagen. Sidan visar då dagens högsta
    antal i stället för ”0 / 25”. Inget skrivs när inga liftar går, så gårdagens värde står kvar till första liften öppnat."""
    is_open = ("Open", "Partially open")
    lifts = sum(1 for x in d.get("lifts", []) if x.get("s") in is_open)
    if not lifts:
        return
    # Nisekos förbindelseväg räknas inte som nedfart (NI_SKIP på sidan)
    slopes = sum(1 for n, s in d.get("status", {}).items() if s in is_open and not n.endswith("Access Pass"))
    old = d.get("dayOpen") or {}
    if old.get("date") != day:
        old = {}
    d["dayOpen"] = {"date": day, "lifts": max(lifts, old.get("lifts", 0)), "slopes": max(slopes, old.get("slopes", 0))}


def meteo_into(d, url, ok, label):
    """Prognos och molnighet till d. Lägger till "open-meteo" i ok och svarar True om det gick."""
    try:
        raw = get(url)
        d["forecast"] = parse_meteo(raw)
        hourly = parse_meteo_hourly(raw)
        if hourly:
            d["hourly"] = hourly
        d["forecastFetched"] = dt.datetime.now(TZ).isoformat(timespec="minutes")
        ok.append("open-meteo")
        return True
    except Exception as e:  # noqa: BLE001
        print(f"Prognosen för {label} misslyckades:", e, file=sys.stderr)
        return False


def parse_meteo(raw):
    """Femdagarsprognos per dag: snöfall (cm), max/min-temperatur, högsta medelvind och byar (m/s)."""
    d = json.loads(raw)["daily"]

    def opt(key, i):
        """Värde som får saknas (vinden): 0 om kolumnen eller värdet saknas."""
        col = d.get(key) or []
        return (col[i] if i < len(col) else None) or 0

    rows = []
    for i, day in enumerate(d["time"]):
        rows.append({"date": day,
                     "snow": round(d["snowfall_sum"][i] or 0, 1),
                     "tmax": round(d["temperature_2m_max"][i]),
                     "tmin": round(d["temperature_2m_min"][i]),
                     "wind": round(opt("wind_speed_10m_max", i)),
                     "gust": round(opt("wind_gusts_10m_max", i))})
    return rows


def parse_meteo_hourly(raw):
    """Molnighet per timme (lokal tid), används för solberäkningen per nedfart."""
    h = json.loads(raw).get("hourly") or {}
    t, c = h.get("time") or [], h.get("cloud_cover") or []
    return {"time": t, "cloud": [None if v is None else round(v) for v in c]} if t and c else None


# ===== Tänndalen (5 dec 2026) =====
# Liftlistan finns på ”Tänndalen today” (robots.txt tillåter sidan).
# Snödjupet kommer från SLAO-flödet som tanndalen.com själv läser in på samma sida.
TD_LIFTS_URL = "https://www.tanndalen.com/en/on-site/tdidag"
TD_SLAO_URL = "https://velitftp.swedencentral.cloudapp.azure.com/ftp/shared/TanndalenSlaoFtp.json"
TD_METEO_URL = meteo_for("tanndalen")
# Liftsymbolernas namn på sidan → samma typnamn som för Hemsedal
TD_TYPES = {"Fyrstol": "Stollift", "Sexstol": "Stollift"}
# Statusikonerna (Font Awesome) → SkiStars statusord, som sidan redan översätter
TD_ICONS = {"fa-check": "Open", "fa-times": "Closed", "fa-xmark": "Closed", "fa-pause": "On hold"}


def parse_tanndalen_lifts(page):
    """Liftar med typ och status från tanndalen.com, plus ”Liftar uppdaterad: dd/mm/yyyy hh:mm:ss”
    och sidans räknare (openLifts, numberOfLifts) som stormliftarna inte ingår i."""
    lifts = []
    for m in re.finditer(r'<img[^>]*liftsymbols/[^>]*alt="([^"]*)"[^>]*>\s*([^<]+?):?\s*</span>\s*<i class=[\'"]([^\'"]+)[\'"]', page):
        typ, name, icon = html.unescape(m.group(1)).strip(), " ".join(html.unescape(m.group(2)).split()), m.group(3)
        name = re.sub(r"^([A-Z]\d+)\.\s*", r"\1 ", name)  # 'L1. Lången' → 'L1 Lången'
        status = next((v for k, v in TD_ICONS.items() if k in icon.split()), None)
        if status is None:
            print("Tänndalen: okänd statusikon", repr(icon), "för", name, file=sys.stderr)
        lifts.append({"n": name, "t": TD_TYPES.get(typ, typ), "s": status})
    m = re.search(r"Liftar uppdaterad:\s*(\d{1,2})/(\d{1,2})/(\d{4})\s+(\d{1,2}):(\d{2})", page)
    updated = f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d} {int(m.group(4)):02d}:{m.group(5)}" if m else None
    o = re.search(r"var openLifts\s*=\s*'(\d+)'", page)
    t = re.search(r"var numberOfLifts\s*=\s*'/?(\d+)'", page)
    s = re.search(r"var numberOfSlopes\s*=\s*'/?(\d+)'", page)
    return {"lifts": lifts, "liftsUpdated": updated,
            "liftsOpen": int(o.group(1)) if o else None, "liftsTotal": int(t.group(1)) if t else None,
            "slopesTotal": int(s.group(1)) if s else None}


def parse_slao(raw):
    """SLAO-flödet: snödjup i nedfarterna och terrängen, nysnö 24 h, öppna nedfarter och mättid."""
    r = json.loads(raw)[0]
    rep = r["Reports"][0]
    upd = dt.datetime.fromisoformat(r["DateUpdated"].replace("Z", "+00:00")).astimezone(TZ)
    return {"slope": rep.get("SnowDepthSlopes"), "terrain": rep.get("SnowDepthTerrain"),
            "new24": rep.get("SnowDepthNatural24"), "slopesOpen": rep.get("SlopesOpen"),
            "updated": upd.strftime("%Y-%m-%d %H:%M")}


def update_tanndalen(data):
    """Fyller data['tanndalen']. Varje källa för sig: fallerar en behålls dess gamla värden.
    Returnerar listan över källor som gick att läsa."""
    td = data.setdefault("tanndalen", {})
    ok = []
    try:
        li = parse_tanndalen_lifts(get(TD_LIFTS_URL))
        if len(li["lifts"]) < 5 or not li["liftsUpdated"]:
            raise ValueError(f"liftlistan saknas ({len(li['lifts'])} liftar, uppdaterad {li['liftsUpdated']})")
        for k, v in li.items():
            if v is not None:
                td[k] = v
        ok.append("tanndalen")
    except Exception as e:  # noqa: BLE001
        print("Tänndalens liftar misslyckades:", e, file=sys.stderr)
    try:
        sn = parse_slao(get(TD_SLAO_URL))
        if sn["slope"] is None or not sn["updated"]:
            raise ValueError("SLAO saknar snödjup")
        td.setdefault("snow", {}).update({k: v for k, v in sn.items() if v is not None})
        add_history(td, sn["updated"][:10], {"slope": sn["slope"], "terrain": sn["terrain"]})
        ok.append("slao")
    except Exception as e:  # noqa: BLE001
        print("Tänndalens snödjup (SLAO) misslyckades:", e, file=sys.stderr)
    meteo_into(td, TD_METEO_URL, ok, "Tänndalen")
    # Ändras bara när liftlistan börjar eller slutar fungera, så att det inte blir en commit i timmen.
    # Sidan räknar GitHubs senaste lyckade körning som en kontroll av Tänndalen bara när failing är falskt.
    td["failing"] = "tanndalen" not in ok
    return ok


# ===== Trysil (SkiStar) =====
# Väder-sidan visar bara antal. Listorna med status kommer från SkiStars pistkartmodul, en per område.
# Nedfarterna har oftast bara nummer, och samma nummer finns i flera områden, därför områdesvisa listor.
# Hela listan (area=trysil) har dessutom 16 namngivna nedfarter och dubbletter av liftar som inte står
# i något område; de tas inte med (gissa inte område).
TR_PAGE = "https://www.skistar.com/en/ski-destinations/trysil/winter-in-trysil/weather-and-slopes/"
TR_LPV = "https://www.skistar.com/Lpv/{kind}?lang=en&area={area}"
TR_AREAS = [("turistsenteret", "Turistsenteret"), ("hoyfjellssenteret", "Fageråsen"),
            ("skihytta", "Skihytta"), ("hogegga", "Høgegga")]
TR_METEO_URL = meteo_for("trysil")
LPV_TYPES = {"Gondolas": "Gondol", "Chairlifts": "Stollift", "T-bars": "Ankarlift",
             "Button lifts": "Knapplift", "Conveyor belts": "Rullband",
             # Åre (12 dec 2026): Kabinbanan (Å29) och Bergbanan (Å33, rälsbana i tunnel)
             "Cable cars": "Kabinbana", "Funiculars": "Bergbana"}


def parse_lpv(page, area):
    """Liftar och nedfarter ur SkiStars pistkartmodul för ett område. Gruppen ”Deviations” (avvikelser)
    upprepar rader ur de andra grupperna och hoppas över. Status läses ur klassen (is-open/is-closed)
    och texten: ”Partially open” → Partially open, annan text sparas som not (t.ex. ”Lower part open”)."""
    lifts, slopes = [], []
    for g in re.split(r'<div class="c-collapse c-collapse--plain c-lpv-list__group', page)[1:]:
        if "--deviation" in g[:600]:
            continue
        head = re.search(r'c-lpv-list__group-toggle-text">\s*([^(<]+?)\s*\(', g)
        head = head.group(1).strip() if head else ""
        for li in re.findall(r'<li class="c-lpv-list__item[^"]*"(.*?)</li>', g, re.S):
            icon = re.search(r'c-lpv-list__item-icon ([^"]*)"', li)
            code = re.search(r'icon-text[^"]*">\s*([^<]*?)\s*<', li)
            name = re.search(r'c-lpv-list__item-name">\s*([^<]*?)\s*<', li)
            st = re.search(r'c-lpv-list__item-status--(is-open|is-closed|is-[a-z]+)">(.*?)</div>', li, re.S)
            if not (icon and code and name and st):
                continue
            code, name = html.unescape(code.group(1)).strip(), " ".join(html.unescape(name.group(1)).split())
            parts = [" ".join(html.unescape(x).split()) for x in re.findall(r"<span>([^<]*)</span>", st.group(2))]
            parts = [x for x in parts if x] or [" ".join(html.unescape(re.sub("<[^>]+>", " ", st.group(2))).split())]
            text = parts[0]
            if st.group(1) == "is-open":
                status = "Partially open" if text.lower().startswith("partially") else "Open"
            elif st.group(1) == "is-closed":
                status = "Closed"
            else:
                print(f"{area}: okänd status", st.group(1), repr(text), "för", code, name, file=sys.stderr)
                status = None
            note = None
            info = re.search(r'c-lpv-list__item-status--is-info">(.*?)</div>', li, re.S)
            if status == "Partially open" and info:
                note = " ".join(html.unescape(re.sub("<[^>]+>", " ", info.group(1))).split()) or None  # t.ex. ”Lower part open”
            elif status == "Closed" and text.lower() != "closed":
                note = text  # t.ex. ”Closed due to competition/training”
            if "lift-icon" in icon.group(1):
                lifts.append({"n": f"{code} {name}", "t": LPV_TYPES.get(head, head), "a": area, "s": status, "note": note})
            else:
                col = re.search(r'slope-icon--([a-z]+)(-park)?\b', icon.group(1))
                d = "o" if (col and col.group(2)) else DIFF.get(col.group(1) if col else "", "o")
                # Nedfarter utan namn heter bara numret: skriv ”17 Turistsenteret” så att de går att skilja åt
                n = f"{code} {area}" if name == code else f"{code} {name}"
                slopes.append({"n": n, "d": d, "a": area, "s": status, "note": note})
    return lifts, slopes


TR_SNOW = {"Turistsenteret": "Turistsenteret", "Høyfjellssenteret": "Fageråsen", "Skihytta": "Skihytta", "Høgegga": "Høgegga"}


def parse_trysil_snow(page, names=TR_SNOW):
    """Snödjup per område ur SnowGraph: {"Turistsenteret": {"depth", "new24", "new72"}, …}.
    names: SnowGraphs namn → vårt (Trysil, Åre)."""
    L = [html.unescape(x) for x in text_lines(page)]
    out = {}
    for i, l in enumerate(L):
        if l in names and names[l] not in out and i + 8 < len(L) and L[i + 2] == "cm" and L[i + 1].isdigit():
            n24 = re.match(r"(\d+)\s*cm", L[i + 6]); n72 = re.match(r"(\d+)\s*cm", L[i + 8])
            out[names[l]] = {"depth": int(L[i + 1]), "new24": int(n24.group(1)) if n24 else None,
                             "new72": int(n72.group(1)) if n72 else None}
    return out


def update_trysil(data):
    """Fyller data['trysil']. Varje källa för sig; påverkar inte exit-koden."""
    tr = data.setdefault("trysil", {})
    ok = []
    try:
        lifts, slopes = [], []
        for slug, area in TR_AREAS:
            li, sl = parse_lpv(get(TR_LPV.format(kind="PistMap", area=slug)), area)
            if not li and not sl:
                raise ValueError(f"tom lista för {area}")
            seen = {x["n"] for x in lifts}
            lifts += [x for x in li if x["n"] not in seen]
            seen = {x["n"] for x in slopes}
            slopes += [x for x in sl if x["n"] not in seen]
        if len(lifts) < 20 or len(slopes) < 40:
            raise ValueError(f"för få rader ({len(lifts)} liftar, {len(slopes)} nedfarter)")
        tr["lifts"] = [{"n": x["n"], "t": x["t"], "s": x["s"], "a": x["a"]} for x in lifts]  # a: område (9 dec 2026)
        tr["slopes"] = [{"n": x["n"], "d": x["d"], "a": x["a"]} for x in slopes]
        tr["status"] = {x["n"]: x["s"] for x in slopes if x["s"]}
        tr["notes"] = {x["n"]: x["note"] for x in lifts + slopes if x["note"]}
        tr["liftsOpen"] = sum(1 for x in lifts if x["s"] in ("Open", "Partially open"))
        tr["liftsTotal"] = len(lifts)
        tr["slopesOpen"] = sum(1 for x in slopes if x["s"] in ("Open", "Partially open"))
        tr["slopesTotal"] = len(slopes)
        ok.append("skistar-lists")
    except Exception as e:  # noqa: BLE001
        print("Trysils listor misslyckades:", e, file=sys.stderr)
    try:
        upd = parse_updated("\n".join(html.unescape(x) for x in text_lines(get(TR_PAGE))))
        if not upd:
            raise ValueError("ingen ”Updated:”")
        tr["updated"] = upd
        ok.append("skistar-page")
    except Exception as e:  # noqa: BLE001
        print("Trysils sida misslyckades:", e, file=sys.stderr)
    try:
        sn = parse_trysil_snow(get(TR_LPV.format(kind="SnowGraph", area="trysil")))
        if "Turistsenteret" not in sn:
            raise ValueError(f"snödjup saknas ({sorted(sn)})")
        tr["snow"] = sn
        add_history(tr, (tr.get("updated") or today())[:10], {k: v["depth"] for k, v in sn.items()})
        ok.append("skistar-snow")
    except Exception as e:  # noqa: BLE001
        print("Trysils snödjup misslyckades:", e, file=sys.stderr)
    meteo_into(tr, TR_METEO_URL, ok, "Trysil")
    tr["failing"] = "skistar-lists" not in ok
    return ok


# ===== Åre (SkiStar, 12 dec 2026) =====
# Samma pistkartmodul som Trysil, en lista per område. Sonden 12 dec 2026: areby 16, hogzon 7, bjornen 13 och
# duved 12 liftar = 48, samma antal som väder-sidan. Tegefjäll har ingen egen lista (area=tegefjall ger HTTP 500)
# utan ingår i Duveds (Tegeliften D9, Mini Tege D8, DR2 Rullband - Tegefjäll). Hela listan (area=are, 54 liftar)
# tas inte med, som i Trysil. SnowGraph har fyra mätpunkter: Åre By, Högzon, Duved och Björnen.
ARE_PAGE = "https://www.skistar.com/en/ski-destinations/are/winter-in-are/weather-and-slopes/"
ARE_AREAS = [("areby", "Åre by"), ("hogzon", "Högzon"), ("bjornen", "Björnen"), ("duved", "Duved")]
# Tegefjäll som eget område (användarens beslut 12 dec 2026) enligt SkiStars pistkarta 2026/27 över Duved:
# liftarna D7 Gunnilliften, D8 Mini Tege, D9 Tegeliften, D10 Fjällvallsliften, DR2 och nedfarterna 12–20.
ARE_TEGE_LIFTS = {"D7", "D8", "D9", "D10", "DR2"}
ARE_TEGE_SLOPES = range(12, 21)
ARE_SNOW = {"Åre By": "Åre by", "Högzon": "Högzon", "Björnen": "Björnen", "Duved": "Duved"}
# Kabinbanans toppstation (högsta punkten i terrängfilen 1 319 m); Åreskutans topp 1 420 m nås till fots
ARE_METEO_URL = meteo_for("are")


def update_are(data):
    """Fyller data['are'] som Trysil. Varje källa för sig; påverkar inte exit-koden."""
    ar = data.setdefault("are", {})
    ok = []
    try:
        lifts, slopes = [], []
        for slug, area in ARE_AREAS:
            li, sl = parse_lpv(get(TR_LPV.format(kind="PistMap", area=slug)), area)
            if not li and not sl:
                raise ValueError(f"tom lista för {area}")
            for x in li + sl:  # rader utan nummer (”Garden (belyst parkområde)”, ”DR1 Rullband - Duved”) börjar med mellanslag
                x["n"] = x["n"].strip()
            for x in li if area == "Duved" else []:
                if x["n"].split(" ")[0] in ARE_TEGE_LIFTS:
                    x["a"] = "Tegefjäll"
            for x in sl if area == "Duved" else []:
                nr = x["n"].split(" ")[0]
                if nr.isdigit() and int(nr) in ARE_TEGE_SLOPES:
                    x["a"] = "Tegefjäll"
            seen = {x["n"] for x in lifts}
            lifts += [x for x in li if x["n"] not in seen]
            seen = {x["n"] for x in slopes}
            slopes += [x for x in sl if x["n"] not in seen]
        if len(lifts) < 30 or len(slopes) < 60:
            raise ValueError(f"för få rader ({len(lifts)} liftar, {len(slopes)} nedfarter)")
        ar["lifts"] = [{"n": x["n"], "t": x["t"], "s": x["s"], "a": x["a"]} for x in lifts]
        ar["slopes"] = [{"n": x["n"], "d": x["d"], "a": x["a"]} for x in slopes]
        ar["status"] = {x["n"]: x["s"] for x in slopes if x["s"]}
        ar["notes"] = {x["n"]: x["note"] for x in lifts + slopes if x["note"]}
        ar["liftsOpen"] = sum(1 for x in lifts if x["s"] in ("Open", "Partially open"))
        ar["liftsTotal"] = len(lifts)
        ar["slopesOpen"] = sum(1 for x in slopes if x["s"] in ("Open", "Partially open"))
        ar["slopesTotal"] = len(slopes)
        ok.append("skistar-lists")
    except Exception as e:  # noqa: BLE001
        print("Åres listor misslyckades:", e, file=sys.stderr)
    try:
        upd = parse_updated("\n".join(html.unescape(x) for x in text_lines(get(ARE_PAGE))))
        if not upd:
            raise ValueError("ingen ”Updated:”")
        ar["updated"] = upd
        ok.append("skistar-page")
    except Exception as e:  # noqa: BLE001
        print("Åres sida misslyckades:", e, file=sys.stderr)
    try:
        sn = parse_trysil_snow(get(TR_LPV.format(kind="SnowGraph", area="are")), ARE_SNOW)
        if "Åre by" not in sn:
            raise ValueError(f"snödjup saknas ({sorted(sn)})")
        ar["snow"] = sn
        add_history(ar, (ar.get("updated") or today())[:10], {k: v["depth"] for k, v in sn.items()})
        ok.append("skistar-snow")
    except Exception as e:  # noqa: BLE001
        print("Åres snödjup misslyckades:", e, file=sys.stderr)
    meteo_into(ar, ARE_METEO_URL, ok, "Åre")
    ar["failing"] = "skistar-lists" not in ok
    return ok


# ===== Kläppen =====
# klappen.se/en/klappen-today/ har status per nedfart och lift i ren HTML (robots.txt stänger bara /umbraco/):
# en rad per nedfart med ikon (check-green = öppen, cross-red = stängd), pistmarkering (färg + nummer/bokstav)
# och namn. Snödjup (pist, terräng, nysnö) och antal öppna står på samma sida. Sidan anger ingen tid för statusen.
KL_URL = "https://www.klappen.se/en/klappen-today/"
KL_METEO_URL = meteo_for("klappen")
KL_ICONS = {"check-green": "Open", "cross-red": "Closed"}
# Kläppens lifttyper (sidan anger inte typ) enligt OSM:s aerialway 5 dec 2026: gondola, chair_lift, t-bar,
# platter, rope_tow, magic_carpet. Beckasin och Falken heter 1/2 resp. gamla/nya i OSM, båda är t-bar.
KL_TYPES = {"Gondol Sälen": "Gondol", "Gladan": "Stollift", "Beckasin Norr": "Ankarlift", "Beckasin Syd": "Ankarlift",
            "Falken Norr": "Ankarlift", "Falken Syd": "Ankarlift", "Örnen": "Ankarlift", "Uven": "Ankarlift",
            "Ärlan": "Ankarlift", "Lommen": "Knapplift", "Ripan Norr": "Knapplift", "Ripan Syd": "Knapplift",
            "Sparven": "Knapplift", "Duvan": "Knapplift", "Ugglan": "Knapplift", "Höken": "Knapplift",
            "Orren": "Knapplift", "Tjädern": "Knapplift", "Domherren Norr": "Replift", "Domherren Syd": "Replift",
            "Rödhaken": "Rullband", "Blåmesen": "Rullband"}


def parse_klappen(page):
    slopes, lifts, seen = [], [], set()
    # 7 dec 2026 bytte sidan div mot span i pistmarkeringen och lade namnet i <div class="facility-text">;
    # båda formerna godtas. Typen kan ha versaler (skiTransportRoute = skidväg, tas inte med).
    for m in re.finditer(r'<img[^>]*src="/images/icons/([a-z-]+)\.svg"[^>]*>\s*<(?:div|span) class="piste-marking-container">\s*'
                         r'<(?:div|span) class="piste-marking ([A-Za-z]+)\s*">\s*<span class="marking-text">([^<]*)</span>\s*'
                         r'</(?:div|span)>\s*</(?:div|span)>\s*(?:<div class="facility-text">\s*)?'
                         r'<p[^>]*>([^<]+)</p>', page):
        icon, kind, mark, name = m.group(1), m.group(2), html.unescape(m.group(3)).strip(), " ".join(html.unescape(m.group(4)).split())
        status = KL_ICONS.get(icon)
        if status is None:
            print("Kläppen: okänd ikon", icon, "för", name, file=sys.stderr)
        if (kind, name) in seen:
            continue
        seen.add((kind, name))
        if kind == "lift":
            lifts.append({"n": name, "s": status})
        elif kind in DIFF:
            slopes.append({"n": f"{mark} {name}", "d": DIFF[kind], "s": status})
    L = [html.unescape(x) for x in text_lines(page)]
    text = "\n".join(L)

    def num(pat):
        m = re.search(pat, text)
        return int(m.group(1)) if m else None
    lo = re.search(r"Open lifts\n(\d+)/(\d+)", text); so = re.search(r"Open pistes\n(\d+)/(\d+)", text)
    return {"slopes": slopes, "lifts": lifts,
            "snow": {"slope": num(r"Snow depth\nPiste\n(\d+) cm"), "terrain": num(r"Terrain\n(\d+) cm"),
                     "new24": num(r"Fresh snow\n(\d+) cm")},
            "liftsOpen": int(lo.group(1)) if lo else None, "liftsTotal": int(lo.group(2)) if lo else None,
            "slopesOpen": int(so.group(1)) if so else None, "slopesTotal": int(so.group(2)) if so else None}


def update_klappen(data):
    kl = data.setdefault("klappen", {})
    ok = []
    try:
        r = parse_klappen(get(KL_URL))
        if len(r["slopes"]) < 20 or len(r["lifts"]) < 10:
            raise ValueError(f"för få rader ({len(r['lifts'])} liftar, {len(r['slopes'])} nedfarter)")
        kl["lifts"] = [{"n": l["n"], "t": KL_TYPES.get(l["n"], ""), "s": l["s"]} for l in r["lifts"]]
        kl["slopes"] = [{"n": s["n"], "d": s["d"]} for s in r["slopes"]]
        kl["status"] = {s["n"]: s["s"] for s in r["slopes"] if s["s"]}
        for k in ("liftsOpen", "liftsTotal", "slopesOpen", "slopesTotal"):
            if r[k] is not None:
                kl[k] = r[k]
        if r["snow"]["slope"] is not None:
            kl["snow"] = r["snow"]
            add_history(kl, today(), {"slope": r["snow"]["slope"], "terrain": r["snow"]["terrain"]})
        ok.append("klappen")
    except Exception as e:  # noqa: BLE001
        print("Kläppen misslyckades:", e, file=sys.stderr)
    meteo_into(kl, KL_METEO_URL, ok, "Kläppen")
    kl["failing"] = "klappen" not in ok
    return ok


# ===== Les Contamines (5 dec 2026) =====
# lescontamines.net/ouverture.html (skidområdets egen sida, ren HTML; robots.txt stänger bara /json/, /xml/ m.fl.):
# en lista per sektor med en rad per lift och nedfart. Statusikon icons/<X>.png: O = öppen, F = stängd,
# P = prognos (”prévision d'ouverture”: liften väntas öppna nästa åkdag, sätts på kvällen), H = utanför säsongen.
# P räknas som stängd med not. Lifttyp ur ikonen (TC/TSD/TS/TK/TLC), färg ur svårighetsikonens alt (V/B/R/N, S = park).
# Nedfarterna har inga nummer. Sidan anger ingen tid för statusen.
# Snödjup: lescontamines.net/meteo.html, ”Bulletin neige” per mätställe (Aiguille 2450 m, Signal, Ruelle, Étape,
# Village) och automatisk mätning med tid och nysnö 24 h vid Signal.
CO_URL = "https://www.lescontamines.net/ouverture.html"
CO_SNOW_URL = "https://www.lescontamines.net/meteo.html"
CO_METEO_URL = meteo_for("contamines")
CO_ICONS = {"O": "Open", "F": "Closed", "P": "Closed", "H": "Closed"}
CO_TYPES = {"TC": "Gondol", "TSD": "Stollift", "TS": "Stollift", "TK": "Släplift", "TLC": "Replift"}
CO_DIFF = {"V": "g", "B": "b", "R": "r", "N": "k", "S": "o"}
# Källan skriver med versaler utan accenter. Accenterna enligt pistkartan och OSM.
CO_ACCENT = {"Fredze": "Frédzé", "Buche": "Bûche", "Croisee": "Croisée", "Foyeres": "Foyères",
             "Ecureuils": "Écureuils", "Pres": "Prés", "Veleray": "Véleray", "Telebaby": "Télébaby",
             "Etape": "Étape"}
CO_SMALL = {"de", "la", "le", "les", "des", "du", "d", "l", "et"}


def co_name(s):
    """”TC DE LA GORGE” → ”TC de la Gorge”, ”LA GREVETTAZ” → ”La Grevettaz”."""
    out = []
    for i, w in enumerate(s.split()):
        if w in CO_TYPES:
            out.append(w)
        elif i > 0 and w.lower() in CO_SMALL:
            out.append(w.lower())
        else:
            w = w.capitalize()
            out.append(CO_ACCENT.get(w, w))
    return " ".join(out)


def parse_contamines(page):
    lst = page[page.find("class='listSecteurs'"):]
    lifts, slopes, unknown = [], [], set()
    for sec in re.finditer(r"id='([A-Z]+)'>\1</h1>(.*?)(?=<div class='secteur'>|$)", lst, re.S):
        area = co_name(sec.group(1))
        for li in re.finditer(r"<li class='ouverture'>(.*?)</li>", sec.group(2), re.S):
            x = li.group(1)
            st = re.search(r"icons/([A-Z])\.png'[^>]*\bid=\"list\w+\"[^>]*class='icon(RM|Piste)", x)
            if not st:
                continue
            code, kind = st.group(1), st.group(2)
            status = CO_ICONS.get(code)
            if status is None:
                unknown.add(code)
            name = html.unescape(re.sub(r"<[^>]+>", "", x.split("<sup")[0])).replace("\xa0", " ")
            name = " ".join(name.split())
            msg = re.search(r"class='messageLumiplan'[^>]*>(.*?)</div>", x, re.S)
            msg = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", msg.group(1))).split()) if msg else ""
            note = msg or ("Prévision d'ouverture" if code == "P" else "")
            if kind == "RM":
                typ = re.search(r"icons/(TC|TSD|TS|TK|TLC)\.png", x)
                lifts.append({"n": co_name(name), "t": CO_TYPES.get(typ.group(1), "") if typ else "", "s": status,
                              "a": area, "note": note, "exp": code == "P"})
            else:
                d = re.search(r"icons/A\.png'[^>]*alt='([A-Z])'", x)
                d = CO_DIFF.get(d.group(1), "o") if d else "o"
                name = re.sub(r"^(Verte|Bleue|Rouge|Noire)\s+", "", name, flags=re.I)
                slopes.append({"n": co_name(name), "d": d, "s": status, "a": area, "note": note})
    if unknown:
        print("Les Contamines: okända statusikoner", sorted(unknown), file=sys.stderr)
    return lifts, slopes


def parse_contamines_snow(page):
    """Snödjup per mätställe ur ”Bulletin neige”, och automatisk mätning vid Signal (tid, nysnö 24 h)."""
    t = " ".join(html.unescape(x) for x in text_lines(page))
    out = {}
    # Mätställen i versaler med höjd och snödjup: ”AIGUILLE 2450m ❄ 78 cm”. Den automatiska mätningen
    # (”Mesure auto. Signal 1870m Le 05/12 à 17h09 55 cm”) har inte det mönstret och räknas inte här.
    for m in re.finditer(r"(?<![\w°])([A-ZÉ][A-ZÉ']*(?: [A-ZÉ']+)*) (\d{3,4}) ?m ❄\ufe0f? ?(\d+) ?cm", t):
        out.setdefault(co_name(m.group(1).strip()), {"alt": int(m.group(2)), "depth": int(m.group(3))})
    if not out:
        i = t.find("AIGUILLE")
        print("Les Contamines: inget snödjup per mätställe, text:", t[max(0, i - 100):i + 400], file=sys.stderr)
    a = re.search(r"Hauteur de neige au Signal Mesure automatique à \d+ ?m (\d{4}-\d\d-\d\d \d\d:\d\d) ❄ Neige totale (\d+) ?cm"
                  r" ❄ Neige fra[iî]che \(dernières 24h00\) \+?(-?\d+) ?cm", t)
    return out, ({"updated": a.group(1), "depth": int(a.group(2)), "new24": int(a.group(3))} if a else None)


def update_contamines(data):
    co = data.setdefault("contamines", {})
    ok = []
    try:
        lifts, slopes = parse_contamines(get(CO_URL))
        if len(lifts) < 15 or len(slopes) < 30:
            raise ValueError(f"för få rader ({len(lifts)} liftar, {len(slopes)} nedfarter)")
        co["lifts"] = [{"n": x["n"], "t": x["t"], "s": x["s"]} for x in lifts]
        co["slopes"] = [{"n": x["n"], "d": x["d"], "a": x["a"]} for x in slopes]
        co["status"] = {x["n"]: x["s"] for x in slopes if x["s"]}
        co["notes"] = {x["n"]: x["note"] for x in lifts + slopes if x["note"]}
        # Liftar som väntas öppna nästa åkdag (ikonen P), också när de har en egen text i stället för ”Prévision d'ouverture”
        co["expected"] = [x["n"] for x in lifts if x["exp"]]
        co["liftsOpen"] = sum(1 for x in lifts if x["s"] == "Open")
        co["liftsTotal"] = len(lifts)
        co["slopesOpen"] = sum(1 for x in slopes if x["s"] == "Open")
        co["slopesTotal"] = len(slopes)
        ok.append("contamines")
    except Exception as e:  # noqa: BLE001
        print("Les Contamines (status) misslyckades:", e, file=sys.stderr)
    try:
        sites, auto = parse_contamines_snow(get(CO_SNOW_URL))
        if "Signal" not in sites:
            raise ValueError(f"snödjup vid Signal saknas ({sorted(sites)}, auto {auto})")
        snow = {"sites": sites, "new24": auto["new24"] if auto else None, "updated": auto["updated"] if auto else None}
        co["snow"] = snow
        add_history(co, (snow["updated"] or today())[:10], {k: v["depth"] for k, v in sites.items()})
        ok.append("contamines-snow")
    except Exception as e:  # noqa: BLE001
        print("Les Contamines (snödjup) misslyckades:", e, file=sys.stderr)
    meteo_into(co, CO_METEO_URL, ok, "Les Contamines")
    co["failing"] = "contamines" not in ok
    return ok


# ===== Niseko (Hokkaido, Japan; 8 dec 2026) =====
# Grand Hirafus statussida (engelsk version, ren HTML; robots.txt finns inte, 404) listar alla 27 liftar i
# Niseko Uniteds fyra områden (Grand Hirafu, Hanazono, Niseko Village, Annupuri) med status och öppettid,
# och Hirafus 22 numrerade nedfarter med status och svårighetsgrad. Snödjup topp/dal och nysnö 24 h på samma
# sida (mäts kl. 08 japansk tid). Övriga områden redovisar inte status per nedfart. Tider i japansk tid.
NI_TZ = ZoneInfo(CFG["niseko"]["tidszon"])
NI_URL = "https://en.grand-hirafu.jp/snow/status/"
NI_METEO_URL = meteo_for("niseko")
# Områdenas rubriker på sidan → namnet vi visar
NI_AREAS = {"grand hirafu": "Grand Hirafu", "hanazono": "Hanazono", "niseko village": "Niseko Village", "annupuri": "Annupuri"}
# Statusord på sidan → SkiStars statusord (som sidan översätter) och eventuell not. Första träffen gäller:
# ”Operation slowed”, ”Operation temporarily suspended”, ”Standby”, ”Suspended/Closed”, ”In operation”.
NI_STATUS = [("slowed", "Open", "Operation slowed"), ("temporarily", "On hold", "Temporarily suspended"),
             ("standby", "On hold", None), ("suspended", "Closed", None), ("closed", "Closed", None),
             ("operat", "Open", None)]
NI_ICONS = {"circle": "Open", "close": "Closed"}
# Svårighetsgrad: japansk standard (grön, röd, svart)
NI_DIFF = {"beginner": "g", "intermediate": "r", "advanced": "k", "expert": "k"}
# Svårighetsgrad enligt Niseko Uniteds pistkarta 2026/27 där statussidan säger annat (namn utan nummer).
# Konayuki: statussidan Beginner, men kartan visar svart och opistad (prickad) och OSM har advanced
# (användarens beslut 9 dec 2026). Loggas när statussidan ändrar sig, så att listan kan rensas.
NI_DIFF_FIX = {"Konayuki Course": "k"}
NI_LIFT = re.compile(r"(gondola|lift|chair|express|monkey)", re.I)
NI_NOTE = re.compile(r"(schedul|tbd|southbound|night|wind|weather|operat|open|clos|suspend|only|until|start|begin|\d{1,2}:\d{2})", re.I)


class Tokens(HTMLParser):
    """HTML → lista av ("t", text) och ("i", bildens filnamn utan ändelse), hoppar över script/style."""
    def __init__(self):
        super().__init__()
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript", "svg"):
            self.skip += 1
        elif tag == "img" and not self.skip:
            src = dict(attrs).get("src") or ""
            if "/icons/" in src:  # statusikonerna i listan; kartans bilder (lift_img/…) hoppas över
                self.out.append(("i", os.path.splitext(src.rsplit("/", 1)[-1])[0].lower()))

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "svg") and self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip:
            t = " ".join(html.unescape(data).split())
            if t:
                self.out.append(("t", t))


def ni_status(text):
    """(status, not) för en kort statustext, annars None."""
    low = text.lower()
    return next(((st, note) for k, st, note in NI_STATUS if k in low), None) if len(low) <= 40 else None


def ni_hours(text):
    """'8:30 AM – 4:30 PM' eller '8:30 ～ 15:30' → '08:30–16:30', annars None."""
    tm = re.findall(r"(\d{1,2}):(\d{2})\s*([AP]M)?", text, re.I)
    if len(tm) != 2:
        return None
    out = []
    for h, m, ap in tm:
        h = int(h)
        if ap and ap.upper() == "PM" and h < 12:
            h += 12
        if ap and ap.upper() == "AM" and h == 12:
            h = 0
        out.append(f"{h:02d}:{m}")
    return "–".join(out)


def ni_type(name):
    return "Gondol" if "gondola" in name.lower() else "Stollift"


def parse_niseko(page):
    """Liftar (alla fyra områdena) och Hirafus nedfarter, plus snödjup. Se kommentaren ovan."""
    p = Tokens()
    p.feed(page)
    toks = p.out
    lifts, slopes, sec, area, cur = [], [], None, None, None
    for kind, v in toks:
        low = v.lower()
        if kind == "t" and re.search(r"(gondola|lift)\s*/\s*(gondola|lift)\s+status", low):
            sec, cur = "lift", None
        elif kind == "t" and re.fullmatch(r"(trail|course)\s+(status|information)", low):
            sec, cur = "trail", None
        elif sec == "lift":
            # Liftrad: namn, statusikon, statustext, öppettid (ibland två gånger) och ibland en not
            hrs = ni_hours(v) if kind == "t" else None
            if kind == "t" and low in NI_AREAS:
                area, cur = NI_AREAS[low], None
            elif kind == "i":
                if cur and cur["s"] is None:
                    cur["s"] = NI_ICONS.get(v)
                    if not cur["s"]:
                        print("Niseko: okänd statusikon", repr(v), "för", cur["n"], file=sys.stderr)
            elif cur and not cur["txt"] and ni_status(v):
                cur["s"], note = ni_status(v)
                cur["txt"] = True  # texten går före ikonen; senare statusord är noter
                if note:
                    cur["notes"].append(note)
            elif cur and hrs and cur["h"] in (None, hrs):
                cur["h"] = hrs
            elif area and NI_LIFT.search(v) and len(v) < 50 and not hrs:
                cur = {"n": re.sub(r"\s*\(\d+-seater\)", "", v, flags=re.I).strip(), "a": area,
                       "s": None, "txt": False, "h": None, "notes": []}
                lifts.append(cur)
            # En not handlar om drift eller tider (”Opening date TBD”, ”8:30-14:45, southbound 15:45”). Text efter
            # listan (”Live Cameras”, ”Things to Love about Hirafu”, adressen) är inga noter.
            elif cur and len(v) < 120 and len(cur["notes"]) < 2 and NI_NOTE.search(v):
                v = re.sub(r"^\d{1,2}:\d{2}\s*[-–～~]\s*\d{1,2}:\d{2},?\s*", "", v)  # tiden står redan i hours
                if v:
                    cur["notes"].append(v)
        elif sec == "trail" and kind == "t":
            # Nedfartsrad: ”1. Family Course”, ”open”/”Closed”, svårighetsgrad och ibland en not.
            # Ett namn utan nummer direkt efter en färdig rad får nästa nummer (listan är numrerad 1–22;
            # 8 dec 2026 saknade ”Dai 2 no Kabe Course” numret).
            m = re.fullmatch(r"(\d{1,2})\.\s*(.+)", v)
            nr = (int(m.group(1)), m.group(2).strip()) if m else None
            if (not nr and cur and cur["s"] and cur["d"] and len(v) < 50
                    and re.search(r"\b(course|pass|access)$", v, re.I)):
                nr = (int(cur["n"].split()[0]) + 1, v)
                print("Niseko: nedfart utan nummer, får", nr[0], v, file=sys.stderr)
            if nr:
                cur = {"n": f"{nr[0]} {nr[1]}", "s": None, "d": None, "notes": []}
                slopes.append(cur)
            elif not cur:
                continue  # tabellens rubriker
            elif low in ("open", "closed"):
                cur["s"] = low.capitalize()
            elif low in NI_DIFF:
                cur["d"] = NI_DIFF[low]
            elif cur["notes"] or len(v) > 120:
                # Högst en not per nedfart. En andra rad betyder att listan är slut (sidans text efter
                # tabellen), och då är även den första troligen inte en not.
                cur["notes"] = []
                sec, cur = None, None
            else:
                cur["notes"].append(v)
    text = "\n".join(v for k, v in toks if k == "t")
    snow = {}
    m = re.search(r"(\d{4})\.(\d{1,2})\.(\d{1,2})\s*(\d{1,2}):(\d{2})\s*([AP]M)?", text, re.I)
    if m:
        h = int(m.group(4)) + (12 if m.group(6) and m.group(6).upper() == "PM" and int(m.group(4)) < 12 else 0)
        snow["updated"] = f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d} {h:02d}:{m.group(5)}"
    for key, pat in (("new24", r"24\s*H(?:ours?)?\s*Snowfall\s*(\d+)\s*cm"), ("slope", r"Summit\s*(\d+)\s*cm"),
                     ("slope2", r"\bBase\s*(\d+)\s*cm")):
        m = re.search(pat, text, re.I)
        snow[key] = int(m.group(1)) if m else None
    m = re.search(r"Snow quality\s*\n?\s*([A-Za-z][A-Za-z ]{2,30})", text)
    snow["quality"] = m.group(1).strip() if m else None
    return lifts, slopes, snow


def update_niseko(data):
    ni = data.setdefault("niseko", {})
    ok = []
    try:
        page = get(NI_URL)
        lifts, slopes, snow = parse_niseko(page)
        if len(lifts) < 15 or len(slopes) < 15:
            raise ValueError(f"för få rader ({len(lifts)} liftar, {len(slopes)} nedfarter)")
        # En rad utan status är troligen inte en lift (t.ex. en rubrik som innehåller ”Lift”): tas inte med
        bad = [x["n"] for x in lifts + slopes if x["s"] is None]
        if bad:
            print("Niseko: status saknas, tas inte med:", ", ".join(bad), file=sys.stderr)
        lifts = [x for x in lifts if x["s"]]
        slopes = [x for x in slopes if x["s"]]
        # Kontroll i loggen (sidan är maskinöversatt och kan ändras)
        for x in lifts:
            print(f"  Niseko lift: {x['a']} | {x['n']} | {x['s']} | {x['h']} | {' / '.join(x['notes'])}")
        for x in slopes:
            print(f"  Niseko nedfart: {x['n']} | {x['s']} | {x['d']} | {' / '.join(x['notes'])}")
        ni["lifts"] = [{"n": x["n"], "t": ni_type(x["n"]), "s": x["s"], "a": x["a"]} for x in lifts]
        for x in slopes:
            fix = NI_DIFF_FIX.get(x["n"].split(" ", 1)[-1])
            if fix:
                if x["d"] == fix:
                    print(f"Niseko: {x['n']} har nu samma svårighetsgrad som kartan ({fix}), NI_DIFF_FIX behövs inte",
                          file=sys.stderr)
                x["d"] = fix
        ni["slopes"] = [{"n": x["n"], "d": x["d"] or "o"} for x in slopes]
        ni["status"] = {x["n"]: x["s"] for x in slopes if x["s"]}
        # Källans noter (engelska, sidan översätter kända) och liftarnas öppettid i dag (japansk tid)
        ni["notes"] = {x["n"]: x["notes"] for x in lifts + slopes if x["notes"]}
        ni["hours"] = {x["n"]: x["h"] for x in lifts if x["h"]}
        ni["liftsOpen"] = sum(1 for x in lifts if x["s"] == "Open")
        ni["liftsTotal"] = len(lifts)
        ni["slopesOpen"] = sum(1 for x in slopes if x["s"] in ("Open", "Partially open"))
        ni["slopesTotal"] = len(slopes)
        ok.append("niseko")
        if snow.get("slope") is None or not snow.get("updated"):
            raise ValueError(f"snödjupet saknas, liftar och nedfarter är uppdaterade ({snow})")
        ni["snow"] = snow  # statussidan anger ingen tid för liftstatusen, bara för snömätningen
        add_history(ni, snow["updated"][:10], {"slope": snow["slope"], "slope2": snow["slope2"]})
        ok.append("niseko-snow")
    except Exception as e:  # noqa: BLE001
        print("Niseko misslyckades:", e, file=sys.stderr)
    meteo_into(ni, NI_METEO_URL, ok, "Niseko")
    ni["failing"] = "niseko" not in ok
    return ok


# ===== Kiroro (Hokkaido, Japan; 30 dec 2026) =====
# Ortens egen sida (engelska som standard, ren HTML; robots.txt stänger bara /wp-admin/) har allt: 24 nedfarter i tre
# grupper (Beginner, Intermediate, Advanced) med nummer, preparering och status, 9 liftar med status och dagens tid,
# snödjup och nysnö 24 h på toppen och vid basen (kl. ca 07 japansk tid) och en egen tid för statusen.
KR_URL = "https://www.kiroro.co.jp/dashboard/"
KR_METEO_URL = meteo_for("kiroro")
KR_STATUS = [("suspen", "On hold"), ("hold", "On hold"), ("standby", "On hold"), ("wait", "On hold"), ("prepar", "Preparing"),
             ("partial", "Partially open"), ("clos", "Closed"), ("operat", "Open"), ("open", "Open")]


def kr_status(text, n):
    s = next((v for k, v in KR_STATUS if k in text.lower()), None)
    if not s:  # okänt ord: hellre stängd än öppen
        print(f"Kiroro: okänd status {text!r} för {n}, räknas som stängd", file=sys.stderr)
    return s or "Closed"


def parse_kiroro(page):
    """(liftar, nedfarter, snö, statusens tid) från Kiroros sida."""
    clean = lambda s: " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split())
    lifts, slopes, diff = [], [], None
    page = re.sub(r"<!--.*?-->", "", page, flags=re.S)
    for m in re.finditer(r'<span class="ttl-status">([^<]+)</span>|<div class="operation-status-item([^"]*)"[^>]*>(.*?)</div>'
                         r'|<div class="panel-tab">', page, re.S):
        if m.group(0).endswith('"panel-tab">'):  # ny ruta: skogsåkningen (Tree Run Area) har samma rader men är inga nedfarter
            diff = None
        elif m.group(1):
            diff = NI_DIFF.get(m.group(1).strip().lower())
        if m.group(3) is None:
            continue
        lift, body = "ico-lift" in m.group(2), m.group(3)
        st = re.search(r'<span class="status[^"]*">(.*?)</span>', body, re.S)
        if not st:
            continue
        head, txt, tail = body[:st.start()], clean(st.group(1)), clean(body[st.end():])
        if lift:
            n = clean(head)
            lifts.append({"n": n, "s": kr_status(txt, n), "h": ni_hours(txt), "notes": [tail] if tail else []})
            continue
        nr = re.search(r'<span class="num">\s*(\d+)\s*</span>', head)
        if not nr or not diff:
            continue
        name = clean(head[nr.end():])
        notes = ["Ungroomed"] if re.search(r"[（(]\s*Ungroomed", name) else []
        name = re.sub(r"\s*[（(].*$", "", name)
        name = re.sub(r"Course\s*(\d)", r"Course \1", name)  # ”Course1-A” → ”Course 1-A”, som på pistkartan
        n = f"{nr.group(1)} {name}"
        slopes.append({"n": n, "d": diff, "s": kr_status(txt, n), "notes": notes + ([tail] if tail else [])})
    rows = {}
    for r in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.S):
        c = [clean(x) for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)]
        if len(c) == 3:
            rows.setdefault(c[0].lower(), c[1:])
    cm = lambda key: [int(m.group(1)) if (m := re.match(r"(\d+)\s*cm", x)) else None for x in rows.get(key, ["", ""])]
    tm = lambda label: next((f"{y}-{mo}-{d} {t}" for y, mo, d, t in re.findall(
        re.escape(label) + r"\s*(?:<[^>]+>\s*)+(\d{4})/(\d\d)/(\d\d)\s+(\d\d:\d\d)", page)), None)
    (top, base), (n1, n2) = cm("snow depth"), cm("snowfall in last 24 hours")
    snow = {"slope": top, "slope2": base, "new24": n1, "new24b": n2, "quality": (rows.get("snow quality") or [None])[0] or None,
            "updated": tm("Snowfall(cm)")}
    return lifts, slopes, snow, tm("Lift and Trail Status")


def update_kiroro(data):
    kr = data.setdefault("kiroro", {})
    ok = []
    try:
        lifts, slopes, snow, upd = parse_kiroro(get(KR_URL))
        for x in lifts + slopes:
            print(f"  Kiroro: {x['n']} | {x['s']} | {x.get('d') or x.get('h')} | {' / '.join(x['notes'])}")
        if len(lifts) < 6 or len(slopes) < 15:
            raise ValueError(f"för få rader ({len(lifts)} liftar, {len(slopes)} nedfarter)")
        kr["lifts"] = [{"n": x["n"], "t": "Gondol" if x["n"] in ("Kiroro Gondola", "Gateway Express") else "Stollift", "s": x["s"]}
                       for x in lifts]
        slopes.sort(key=lambda x: int(x["n"].split()[0]))
        kr["slopes"] = [{"n": x["n"], "d": x["d"]} for x in slopes]
        kr["status"] = {x["n"]: x["s"] for x in slopes}
        kr["notes"] = {x["n"]: x["notes"] for x in lifts + slopes if x["notes"]}
        kr["hours"] = {x["n"]: x["h"] for x in lifts if x["h"]}
        kr["liftsOpen"] = sum(1 for x in lifts if x["s"] == "Open")
        kr["liftsTotal"] = len(lifts)
        kr["slopesOpen"] = sum(1 for x in slopes if x["s"] in ("Open", "Partially open"))
        kr["slopesTotal"] = len(slopes)
        if upd:
            kr["updated"] = upd
        ok.append("kiroro")
        print("  Kiroro snö:", snow, "status", upd)
        if snow["slope"] is None or not snow["updated"]:
            raise ValueError(f"snödjupet saknas, liftar och nedfarter är uppdaterade ({snow})")
        kr["snow"] = snow
        add_history(kr, snow["updated"][:10], {"slope": snow["slope"], "slope2": snow["slope2"]})
        ok.append("kiroro-snow")
    except Exception as e:  # noqa: BLE001
        print("Kiroro misslyckades:", e, file=sys.stderr)
    meteo_into(kr, KR_METEO_URL, ok, "Kiroro")
    kr["failing"] = "kiroro" not in ok
    return ok


# ===== Tomamu (Hokkaido, Japan; 30 dec 2026) =====
# Ortens egen sida (engelska, ren HTML; robots.txt stänger bara /wp-admin/) har allt: 29 nedfarter med nummer,
# svårighetsgrad, preparering och öppen/stängd, 6 liftar, snödjup på toppen och vid basen och nysnö 24 h (en siffra).
# Liftarnas status står bara som klass (”lift-name tower is-stopped”); klasserna finns i sidans condition.css.
TO_URL = "https://www.snowtomamu.jp/winter/en/ski/ski-slope/condition/"
TO_METEO_URL = meteo_for("tomamu")
TO_STATUS = {"is-running": "Open", "is-schedule": "Opening soon", "is-survey": "On hold", "is-tempstop": "On hold",
             "is-stopped": "Closed"}
TO_NAMES = {"hotaru street": "Hotalu Street", "hotalu street": "Hotalu Street"}  # pistkartans stavning
TO_DIFF = {"00": "g", "01": "g", "02": "r", "03": "k"}  # First Timer, Beginner, Intermediate, Advanced


def to_status(cls, n):
    s = next((TO_STATUS[c] for c in cls.split() if c in TO_STATUS), None)
    if not s:  # okänd klass: hellre stängd än öppen
        print(f"Tomamu: okänd status {cls!r} för {n}, räknas som stängd", file=sys.stderr)
    return s or "Closed"


def parse_tomamu(page):
    """(liftar, nedfarter, snö, statusens tid) från Tomamus sida."""
    clean = lambda s: " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split())
    page = re.sub(r"<!--.*?-->", "", page, flags=re.S)
    lifts = [{"n": clean(n), "s": to_status(cls, clean(n))}
             for cls, n in re.findall(r'<div class="lift-name ([^"]*)"[^>]*>(.*?)</div>', page, re.S)]
    lv = {int(n): TO_DIFF.get(d) for n, d in re.findall(r'<div class="course-no c(\d+) lv(\d+)', page)}
    slopes = []
    for cls, nr, name, st in re.findall(
            r'<div class="course-condition-item ([^"]*)"[^>]*>\s*<div class="course-condition-item-no[^"]*">\s*(\d+)\s*</div>'
            r'\s*<div class="course-condition-item-name">(.*?)</div>\s*<div class="course-condition-item-status">(.*?)</div>',
            page, re.S):
        name = clean(name)
        n = f"{int(nr)} {TO_NAMES.get(name.lower(), name)}"
        slopes.append({"n": n, "d": lv.get(int(nr)) or "o", "s": to_status(cls, n),
                       "notes": ["Ungroomed"] if re.search(r"ungroomed|partly", st, re.I) else []})
    # ”2026.12.31” men ”2027.1.2” (2 jan 2027): nollan är inte säker
    times = [f"{y}-{mo.zfill(2)}-{d.zfill(2)} {t.zfill(5)}" for y, mo, d, t in re.findall(
        r'<div class="condition-update[^"]*">\s*(\d{4})\.(\d\d?)\.(\d\d?)\s+(\d{1,2}:\d\d)', page)]

    def cells(label):  # värdena i rutan med rubriken, i sidans ordning
        m = re.search(r'<div class="condition-item-name">\s*' + label + r"(.*?)(?=<div class=\"condition-item-name\">|</section>)", page, re.S)
        return re.findall(r'<div class="(?:condition-item-detail|quality-item)(?: en[^"]*)?">(.*?)<', m.group(1), re.S) if m else []
    cm = lambda v: int(m.group(1)) if (m := re.match(r"\s*(\d+)", v or "")) else None
    depth, q = cells("Snow depth"), [clean(x) for x in cells("Snow Quality")]
    snow = {"slope": cm(depth[0]) if depth else None, "slope2": cm(depth[1]) if len(depth) > 1 else None,
            "new24": cm(next(iter(cells("24-hour")), None)), "quality": q[0] if q else None,
            "updated": times[0] if times else None}
    return lifts, slopes, snow, times[1] if len(times) > 1 else None


def update_tomamu(data):
    to = data.setdefault("tomamu", {})
    ok = []
    try:
        lifts, slopes, snow, upd = parse_tomamu(get(TO_URL))
        for x in lifts + slopes:
            print(f"  Tomamu: {x['n']} | {x['s']} | {x.get('d', '')} | {' / '.join(x.get('notes', []))}")
        if len(lifts) < 4 or len(slopes) < 20:
            raise ValueError(f"för få rader ({len(lifts)} liftar, {len(slopes)} nedfarter)")
        to["lifts"] = [{"n": x["n"], "t": "Gondol" if "gondola" in x["n"].lower() else "Stollift", "s": x["s"]} for x in lifts]
        to["slopes"] = [{"n": x["n"], "d": x["d"]} for x in slopes]
        to["status"] = {x["n"]: x["s"] for x in slopes}
        to["notes"] = {x["n"]: x["notes"] for x in slopes if x["notes"]}
        to["liftsOpen"] = sum(1 for x in lifts if x["s"] == "Open")
        to["liftsTotal"] = len(lifts)
        to["slopesOpen"] = sum(1 for x in slopes if x["s"] == "Open")
        to["slopesTotal"] = len(slopes)
        if upd:
            to["updated"] = upd
        ok.append("tomamu")
        print("  Tomamu snö:", snow, "status", upd)
        if snow["slope"] is None or not snow["updated"]:
            raise ValueError(f"snödjupet saknas, liftar och nedfarter är uppdaterade ({snow})")
        to["snow"] = snow
        add_history(to, snow["updated"][:10], {"slope": snow["slope"], "slope2": snow["slope2"]})
        ok.append("tomamu-snow")
    except Exception as e:  # noqa: BLE001
        print("Tomamu misslyckades:", e, file=sys.stderr)
    meteo_into(to, TO_METEO_URL, ok, "Tomamu")
    to["failing"] = "tomamu" not in ok
    return ok


# ===== Furano (Hokkaido, Japan; 10 dec 2026) =====
# Två källor, båda Prince Hotels:
# 1. Furapuri (furapuri.com/ski/data.json): JSON som Prince Hotels ”Snow Report” läser var 15:e sekund. Liftarna
#    med id (kartans bokstav), japanskt och engelskt namn, zon, status (0 = i drift, annars stoppad) och dagens
#    tider; snödjup, nysnö och väder på toppen och i dalen; nedfarterna bara som kartdelar (”A1-1”) med status
#    0 = öppen, 1 = opistad, 2 = kvällsåkning, 3 = stängd (sidans teckenförklaring och skript). robots.txt saknas (404).
# 2. Prince Hotels sida om backar och liftar (japanska, ren HTML): 28 nedfarter med namn (”D1コース”), zon,
#    svårighetsgrad (初級/中級/上級) och status (bild ski_status_open/part/close), liftarna med status. Sidan
#    säger själv att den visar planen kl. 07:30 och hänvisar till Furapuri för läget under dagen.
#    robots.txt stänger bara en golf-PDF. Robotskyddet (Imperva) släppte igenom GitHub tre gånger 10 dec 2026
#    och stoppade sedan (kontrollsida), så sidan är valfri: namnen ligger i FU_COURSES.
# Statusen per nedfart tas från Furapuri när kartdelarna finns där, annars från Prince Hotels sida.
FU_TZ = ZoneInfo(CFG["furano"]["tidszon"])
FU_JSON = "https://furapuri.com/ski/data.json"
FU_PAGE = "https://www.princehotels.co.jp/ski/furano/winter/coursemap/?tab=lift"
# Prognospunkten: toppen av Downhill Romance Lift No.3 (E), högsta liftpunkten i terrain-furano.json (1053 m;
# Prince Hotels anger 1 074 m för toppen)
FU_METEO_URL = meteo_for("furano")
FU_ZONES = {"富良野": "Furano Zone", "北の峰": "Kitanomine Zone"}
# Liftarna: kartans bokstav (id hos båda källorna) → engelskt namn (Prince Hotels engelska sida) och typ.
# Furapuris name_en kallar B ”Furano Downhill Romance No.1”, men den är en fyrstols kurlift (第1高速リフト).
FU_LIFTS = {"A": ("Furano Ropeway", "Gondol"), "B": ("Furano Downhill Swift Lift No.1", "Stollift"),
            "C": ("Prince Romance Lift", "Stollift"), "D": ("Downhill Romance Lift No.2", "Stollift"),
            "E": ("Downhill Romance Lift No.3", "Stollift"), "1": ("Snow Escalator Furano Zone", "Rullband"),
            "K": ("Kitanomine Gondola", "Gondol"), "F": ("Kitanomine Swift Lift No.1", "Stollift"),
            "G": ("Kitanomine Romance Lift No.2", "Stollift"), "H": ("Link Lift", "Stollift"),
            "2": ("Snow Escalator Kitanomine Zone", "Rullband")}
FU_DIFF = {"初級": "g", "中級": "r", "上級": "k"}  # japansk standard, som Niseko
FU_PIMG = {"open": "Open", "part": "Partially open", "close": "Closed"}
FU_NAMES = {"プレミアムゾーン": "Premium Zone"}
FU_SEG_NOTE = {1: "Ungroomed", 2: "Night course"}
# Nedfarterna enligt Prince Hotels sida 10 dec 2026: kartans kod (som Furapuris kartdelar, ”A1-2” → A1;
# ”PZ” = Premium Zone), svårighetsgrad (初級 g, 中級 r, 上級 k) och zon (F = Furano Zone, K = Kitanomine Zone),
# i sidans ordning. Furapuri har dessutom F3 (inte hos Prince Hotels) men inte K4 (status bara från sidan).
FU_COURSES = [("D1", "g", "F"), ("D2", "g", "F"), ("B1", "g", "F"), ("B2", "g", "F"), ("C1", "g", "F"), ("E2", "r", "F"),
              ("D3", "r", "F"), ("A2", "r", "F"), ("A1", "r", "F"), ("C2", "r", "F"), ("H1", "r", "F"), ("E1", "k", "F"),
              ("A4", "k", "F"), ("A3", "k", "F"),
              ("G1", "g", "K"), ("F1", "g", "K"), ("F4", "g", "K"), ("F5", "g", "K"), ("F6", "g", "K"), ("F7", "g", "K"),
              ("G2", "r", "K"), ("F2", "r", "K"), ("K1", "r", "K"), ("G3", "r", "K"), ("K2", "k", "K"), ("K4", "k", "K"),
              ("K3", "k", "K"), ("Premium Zone", "k", "K")]
FU_ZONE_OF = {"F": "Furano Zone", "K": "Kitanomine Zone"}
FU_QUALITY = {"圧雪": "packed snow", "パウダー": "powder snow", "新雪": "powder snow", "粉雪": "powder snow",
              "湿雪": "wet snow", "ザラメ": "granular snow", "アイスバーン": "ice burn", "春雪": "spring snow"}


def fu_lift_name(i):
    n, _ = FU_LIFTS.get(i, (None, None))
    return (f"{i} {n}" if i.isalpha() else n) if n else None


def fu_hours(s):
    """'8:30-15:00' eller '9:00-12:00<br />\n13:00-15:30' → '08:30–15:00' resp. '09:00–12:00, 13:00–15:30'."""
    out = [f"{int(h1):02d}:{m1}–{int(h2):02d}:{m2}"
           for h1, m1, h2, m2 in re.findall(r"(\d{1,2}):(\d{2})\s*[-–～~]\s*(\d{1,2}):(\d{2})", s or "")]
    return ", ".join(out) or None


class FuPage(HTMLParser):
    """Prince Hotels sida: rader i fliken nedfarter (tab-body01) och liftar (tab-body02). Varje rad är en länk
    (class open-popup) med nummer (span.num), namn (p.name), svårighetsgrad (p.diff span) och statusbild."""
    def __init__(self):
        super().__init__()
        self.rows, self.sec, self.zone, self.cur, self.where, self.h3 = [], None, None, None, None, False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cl = (a.get("class") or "").split()
        if (a.get("id") or "").startswith("tab-body0"):
            self.sec = a["id"]
        if tag == "h3" and self.sec:
            self.h3, self.zone = True, ""
        if tag == "a" and "open-popup" in cl and self.sec in ("tab-body01", "tab-body02"):
            self.cur, self.where = {"sec": self.sec, "zone": self.zone, "num": "", "name": "", "diff": "", "img": None}, None
        if self.cur is None:
            return
        if tag == "span" and "num" in cl:
            self.where = "num"
        elif tag == "p" and "name" in cl:
            self.where = "name"
        elif tag == "p" and "diff" in cl:
            self.where = "diff"
        elif tag == "img" and "ski_status_" in (a.get("src") or ""):
            self.cur["img"] = re.sub(r"(_\d+)?\.png$", "", a["src"].rsplit("ski_status_", 1)[-1])

    def handle_endtag(self, tag):
        if tag == "h3":
            self.h3 = False
        elif tag == "span" and self.where == "num":
            self.where = "name"
        elif tag == "p":
            self.where = None
        elif tag == "a" and self.cur is not None:
            self.rows.append(self.cur)
            self.cur = None

    def handle_data(self, data):
        if self.h3:
            self.zone += data.strip()
        if self.cur is not None and self.where:
            self.cur[self.where] += data.strip()


def parse_furano_page(page):
    """(nedfarter, liftar, snö) ur Prince Hotels sida. Nedfarter [{n, d, s, a}], liftar {id: status}."""
    import unicodedata
    p = FuPage()
    p.feed(page)
    slopes, lifts = [], {}
    for r in p.rows:
        st = FU_PIMG.get(r["img"])
        zone = next((v for k, v in FU_ZONES.items() if (r["zone"] or "").startswith(k)), None)
        if r["sec"] == "tab-body01":
            raw = unicodedata.normalize("NFKC", r["name"])
            n = FU_NAMES.get(raw) or re.sub(r"\s*コース$", "", raw).strip()
            slopes.append({"n": n, "d": FU_DIFF.get(r["diff"].strip(), "o"), "s": st, "a": zone})
        else:
            lifts[unicodedata.normalize("NFKC", r["num"]).strip()] = st
    text = "\n".join(x.strip() for x in re.sub(r"<[^>]+>", "\n", re.sub(r"<script.*?</script>", " ", page, flags=re.S)).splitlines() if x.strip())
    m = re.search(r"雪質\s*\n\s*([^\n]{1,15})", text)
    return slopes, lifts, {"quality": m.group(1).strip() if m else None}


def fu_seg_code(i):
    """Kartdelens id → nedfartens namn: 'A1-2' → 'A1', 'PZ-1' → 'Premium Zone'."""
    c = i.split("-")[0]
    return "Premium Zone" if c == "PZ" else c


def update_furano(data):
    fu = data.setdefault("furano", {})
    ok = []
    live, info = {}, None
    # 1. Furapuri: liftar, snö och nedfarternas kartdelar (läget just nu)
    try:
        j = json.loads(get(FU_JSON))
        lifts, hours = [], {}
        for x in j["lgrs"]:
            n = fu_lift_name(str(x["id"]))
            if not n:
                print("Furano: okänd lift", x, file=sys.stderr)
                continue
            st = str(x.get("status")).strip()  # tal i JSON, men tål text
            if st not in ("0", "1"):
                print("Furano: okänd liftstatus", x.get("status"), "för", n, file=sys.stderr)
            s = "Open" if st == "0" else "Closed"
            lifts.append({"n": n, "t": FU_LIFTS[str(x["id"])][1], "s": s, "a": FU_ZONES.get(x.get("zone"))})
            if fu_hours(x.get("operating_hours")):
                hours[n] = fu_hours(x.get("operating_hours"))
        if len(lifts) < 8:
            raise ValueError(f"för få liftar ({len(lifts)})")
        for x in lifts:
            print(f"  Furano lift: {x['a']} | {x['n']} | {x['s']} | {hours.get(x['n'])}")
        fu["lifts"] = lifts
        fu["hours"] = hours
        fu["liftsOpen"] = sum(1 for x in lifts if x["s"] == "Open")
        fu["liftsTotal"] = len(lifts)
        for c in j.get("courses") or []:
            v = c.get("status")
            live.setdefault(fu_seg_code(str(c["id"])), []).append(int(v) if str(v).strip().lstrip("-").isdigit() else v)
        w = {x.get("name_en"): x for x in j.get("weathers") or []}
        top, bot = w.get("Top") or {}, w.get("Bottom") or {}
        info = (j.get("info") or {}).get("data") or ""
        m = re.search(r"(\d{4})年(\d{1,2})月(\d{1,2})日", info)
        day = f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}" if m else today(FU_TZ)
        intn = lambda v: int(v) if str(v).strip().lstrip("-").isdigit() else None
        snow = {"slope": intn(top.get("snowbase")), "slope2": intn(bot.get("snowbase")),
                "new24": intn(top.get("last_snowfall")), "new24b": intn(bot.get("last_snowfall")),
                "quality": (fu.get("snow") or {}).get("quality"),
                # Prince Hotels: uppgifterna gäller kl. 07:30 (Furapuri anger bara datum)
                "updated": f"{day} 07:30"}
        ok.append("furano")
        if snow["slope"] is None:
            raise ValueError(f"snödjupet saknas ({top})")
        fu["snow"] = snow
        add_history(fu, day, {"slope": snow["slope"], "slope2": snow["slope2"]})
        ok.append("furano-snow")
    except Exception as e:  # noqa: BLE001
        print("Furano (Furapuri) misslyckades:", e, file=sys.stderr)
    # 2. Prince Hotels sida: status kl. 07:30, reserv för nedfarter som Furapuri saknar (K4) och kontroll.
    #    Robotskyddet (Imperva) släpper ibland inte igenom GitHub (sett 10 dec 2026 efter några anrop),
    #    så nedfarternas namn, zon och svårighetsgrad ligger i FU_COURSES och sidan behövs inte.
    pstat, plifts = {}, {}
    try:
        page = get(FU_PAGE)
        pslopes, plifts, extra = parse_furano_page(page)
        if len(pslopes) < 20:
            raise ValueError(f"för få nedfarter ({len(pslopes)}); sidan {len(page)} tecken, open-popup {page.count('open-popup')}, "
                             f"incapsula {page.lower().count('incapsula')}")
        pstat = {x["n"]: x["s"] for x in pslopes if x["s"]}
        mine = {n: (d, FU_ZONE_OF[z]) for n, d, z in FU_COURSES}
        for x in pslopes:
            if mine.get(x["n"]) != (x["d"], x["a"]):
                print(f"Furano: {x['n']} hos Prince Hotels ({x['d']}, {x['a']}) skiljer sig från FU_COURSES ({mine.get(x['n'])})",
                      file=sys.stderr)
        if extra.get("quality") and fu.get("snow"):
            fu["snow"]["quality"] = FU_QUALITY.get(extra["quality"], extra["quality"])
        ok.append("furano-page")
    except Exception as e:  # noqa: BLE001
        print("Furano (Prince Hotels sida, valfri) gick inte att läsa:", e, file=sys.stderr)
    # 3. Nedfarterna: status från Furapuris kartdelar, annars Prince Hotels sida, annars förra värdet
    if live or pstat:
        old = fu.get("status") or {}
        status, notes = {}, {}
        for n, d, z in FU_COURSES:
            seg = live.get(n)
            if seg:
                odd = [v for v in seg if v not in (0, 1, 2, 3)]
                if odd:  # okänt värde: räknas inte som öppet
                    print(f"Furano: okänd status {odd} för {n} hos Furapuri", file=sys.stderr)
                    seg = [3 if v not in (0, 1, 2, 3) else v for v in seg]
                closed = sum(1 for v in seg if v == 3)
                st = "Closed" if closed == len(seg) else "Open" if closed == 0 else "Partially open"
                ex = sorted({FU_SEG_NOTE[v] for v in seg if v in FU_SEG_NOTE})
                if ex and st != "Closed":
                    notes[n] = ex
            else:
                st = pstat.get(n) or old.get(n)
            if seg and pstat.get(n) and st != pstat[n]:
                print(f"Furano: {n} är {st} enligt Furapuri men {pstat[n]} enligt Prince Hotels (07:30)", file=sys.stderr)
            if st:
                status[n] = st
            print(f"  Furano nedfart: {FU_ZONE_OF[z]} | {n} | {d} | {st} | Furapuri {seg} | Prince {pstat.get(n)}")
        miss = sorted(set(live) - {n for n, _, _ in FU_COURSES})
        if miss:
            print("Furano: kartdelar hos Furapuri utan nedfart i FU_COURSES:", ", ".join(miss), file=sys.stderr)
        if "furano" in ok:
            for i, st in plifts.items():
                n = fu_lift_name(i)
                mine = next((x["s"] for x in fu.get("lifts", []) if x["n"] == n), None)
                if n and mine and st and mine != st:
                    print(f"Furano: liften {n} är {mine} enligt Furapuri men {st} enligt Prince Hotels (07:30)", file=sys.stderr)
        elif plifts:  # Furapuri gick inte att läsa: liftarnas status från Prince Hotels
            by_name = {fu_lift_name(i): st for i, st in plifts.items()}
            for x in fu.get("lifts", []):
                if by_name.get(x["n"]):
                    x["s"] = by_name[x["n"]]
            fu["liftsOpen"] = sum(1 for x in fu.get("lifts", []) if x["s"] == "Open")
        fu["slopes"] = [{"n": n, "d": d, "a": FU_ZONE_OF[z]} for n, d, z in FU_COURSES]
        fu["status"] = status
        fu["notes"] = notes
        fu["slopesOpen"] = sum(1 for v in status.values() if v in ("Open", "Partially open"))
        fu["slopesTotal"] = len(FU_COURSES)
        ok.append("furano-slopes")
    meteo_into(fu, FU_METEO_URL, ok, "Furano")
    fu["failing"] = "furano" not in ok
    return ok


HE_LPV = "https://www.skistar.com/Lpv/PistMap?lang=en&area=hemsedal"


def update_hemsedal_numbers(data):
    """data['slopeNr'] = {namn: nummer} för Hemsedals nedfarter, ur SkiStars pistkartmodul. Bara namn som
    finns i data['slopes'] tas med; övriga och saknade loggas. Svarar True om listan gick att läsa."""
    try:
        _, slopes = parse_lpv(get(HE_LPV), "Hemsedal")
        if len(slopes) < 30:
            raise ValueError(f"för få nedfarter ({len(slopes)})")
        known = [x["n"] for x in data.get("slopes", [])]
        nr = {}
        for x in slopes:
            code, name = x["n"].split(" ", 1)
            if name in known and name not in nr:
                nr[name] = code
        other = sorted({x["n"].split(" ", 1)[1] for x in slopes} - set(known))
        print("Hemsedal, nummer:", len(nr), "av", len(known), "| saknar nummer:", ", ".join(n for n in known if n not in nr) or "inga",
              "| bara i pistkartmodulen:", ", ".join(other) or "inga", file=sys.stderr)
        data["slopeNr"] = nr
        return True
    except Exception as e:  # noqa: BLE001
        print("Hemsedals nummer misslyckades:", e, file=sys.stderr)
        return False


# ===== Väderlogg (6 dec 2026) =====
# Open-Meteos timvärden på toppen sparas i wxlog.json, så att föret (och vädret) kan räknas om i
# efterhand och jämföras med hur det var. Samma värden som sidans timanrop (dayUrl i index.html).
# Sidan läser inte filen. Påverkar inte exit-koden eller data.json.
WXLOG = os.path.join(ROOT, "wxlog.json")
WX_VARS = ("temperature_2m", "apparent_temperature", "wind_speed_10m", "wind_gusts_10m",
           "wind_direction_10m", "cloud_cover", "snowfall", "rain")
WX_KEYS = ("t", "f", "w", "g", "d", "c", "s", "r")  # samma korta namn som sidan (HRS)
WX_URLS = {o: meteo_for(o) for o in CFG}  # toppen = sidans prognospunkt
WX_TERRAIN = {o: c["terrang"]["fil"] for o, c in CFG.items()}
WX_TZ = {o: ZoneInfo(c["tidszon"]) for o, c in CFG.items() if c["tidszon"] != "Europe/Oslo"}  # ortens tid för morgonprognosen (07–10)
WX_BACKFILL = 30  # dygn bakåt första gången en höjd loggas (Open-Meteo tillåter upp till 92)


def wx_levels(ort, url):
    """Höjderna som loggas per ort (användarens önskemål 6 dec 2026): "topp" = sidans prognospunkt,
    "dal" = lägsta punkten på nedfarter och liftar i terrängfilen, "mitt" = punkten närmast mitt emellan.
    Egna koordinater per höjd, så att Open-Meteo väljer en modellruta på rätt höjd (inte bara räknar om
    temperaturen med en fast temperaturgradient från samma ruta)."""
    q = dict(re.findall(r"(latitude|longitude|elevation)=([^&]+)", url))
    top = float(q["elevation"])
    levels = {"topp": (q["latitude"], q["longitude"], q["elevation"])}
    try:
        with open(os.path.join(ROOT, WX_TERRAIN[ort]), encoding="utf-8") as f:
            ter = json.load(f)
        pts = [p for s in ter["slopes"].values() for p in s] + [p for li in ter.get("lifts", {}).values() for p in li["pts"]]
        lo = min(pts, key=lambda p: p["z"])
        mid = min(pts, key=lambda p: abs(p["z"] - (lo["z"] + top) / 2))
        for name, p in (("mitt", mid), ("dal", lo)):
            levels[name] = (f"{p['lat']:.4f}", f"{p['lon']:.4f}", str(round(p["z"])))
    except Exception as e:  # noqa: BLE001 - utan terrängfil loggas bara toppen
        print(f"Väderloggen för {ort}: inga lägre höjder:", e, file=sys.stderr)
    return levels


def wx_url(url, past_days, lat=None, lon=None, elev=None):
    """Ortens prognosadress utan dygnsvärden, med timvärdena och dygn bakåt (som dayUrl i sidan),
    eventuellt för en annan punkt och höjd."""
    u = re.sub(r"&daily=[^&]*", "", url)
    u = re.sub(r"&hourly=[^&]*", "&hourly=" + ",".join(WX_VARS), u)
    if lat:
        u = re.sub(r"latitude=[^&]*", f"latitude={lat}", u)
        u = re.sub(r"longitude=[^&]*", f"longitude={lon}", u)
        u = re.sub(r"elevation=[^&]*", f"elevation={elev}", u)
    return re.sub(r"&forecast_days=\d+", f"&past_days={past_days}&forecast_days=1", u)


def wx_rows(raw):
    """{tid: [t, f, w, g, d, c, s, r]} ur Open-Meteos svar, en decimal (riktning och moln hela tal)."""
    h = json.loads(raw)["hourly"]
    out = {}
    for i, t in enumerate(h["time"]):
        row = []
        for v, k in zip(WX_VARS, WX_KEYS):
            x = (h.get(v) or [None] * (i + 1))[i]
            row.append(None if x is None else (round(x) if k in "dc" else round(x, 1)))
        if any(x is not None for x in row):
            out[t] = row
    return out


def update_wxlog():
    """Lägger till de senaste timmarna per ort och höjd i wxlog.json. Timmar som redan finns skrivs
    över med nyare värden (prognos blir efterhandsvärde). Morgonens prognos för dagen sparas en gång
    per dag (första körningen kl. 07–10) under "morning", för att kunna jämföra prognos och utfall."""
    try:
        with open(WXLOG, encoding="utf-8") as f:
            log = json.load(f)
    except (OSError, ValueError):
        log = {}
    log["keys"] = list(WX_KEYS)
    orts = log.setdefault("orts", {})
    for ort, url in WX_URLS.items():
        now = dt.datetime.now(WX_TZ.get(ort, TZ))
        today = now.strftime("%Y-%m-%d")
        o = orts.setdefault(ort, {})
        if "hours" in o:  # första versionen (6 dec 2026) hade bara toppen direkt under orten
            o = orts[ort] = {"topp": o}
        for lvl, (lat, lon, elev) in wx_levels(ort, url).items():
            L = o.setdefault(lvl, {})
            L.update({"lat": lat, "lon": lon, "elev": int(float(elev))})
            L.setdefault("hours", {})
            L.setdefault("morning", {})
            try:
                rows = wx_rows(get(wx_url(url, 3 if L["hours"] else WX_BACKFILL, lat, lon, elev)))
            except Exception as e:  # noqa: BLE001
                print(f"Väderloggen för {ort} ({lvl}) misslyckades:", e, file=sys.stderr)
                continue
            L["hours"].update(rows)
            L["hours"] = dict(sorted(L["hours"].items())[-24 * 400:])
            if 7 <= now.hour < 10 and today not in L["morning"]:
                L["morning"][today] = {"fetched": now.isoformat(timespec="minutes"),
                                       "hours": {t: r for t, r in rows.items() if t.startswith(today)}}
    # En timme per rad, så att ändringarna syns tydligt i git
    out = ['{"keys": ' + json.dumps(log["keys"]) + ', "orts": {']
    for j, (ort, o) in enumerate(orts.items()):
        out.append(f' "{ort}": {{')
        for k, (lvl, L) in enumerate(o.items()):
            out.append(f'  "{lvl}": {{"lat": "{L["lat"]}", "lon": "{L["lon"]}", "elev": {L["elev"]}, "hours": {{')
            hs = list(L["hours"].items())
            out += [f'   "{t}": {json.dumps(r)}' + ("," if i < len(hs) - 1 else "") for i, (t, r) in enumerate(hs)]
            out.append('  }, "morning": {')
            ms = list(L["morning"].items())
            out += [f'   "{d}": {json.dumps(m, ensure_ascii=False)}' + ("," if i < len(ms) - 1 else "") for i, (d, m) in enumerate(ms)]
            out.append("  }}" + ("," if k < len(o) - 1 else ""))
        out.append(" }" + ("," if j < len(orts) - 1 else ""))
    out.append("}}")
    with open(WXLOG, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")


# Riksgränsens snörapport (13 dec 2026, användarens önskemål): ortens dagliga text med datum sparas i
# rapporter/riksgransen-logg.json, för att i efterhand pröva föret mot en svensk ort (avsnitt 4, Föret).
# Sidan visar den inte, och Riksgränsen är ingen ort i väljaren. robots.txt stänger bara /wp/wp-admin/.
# Rapporten publiceras bara under säsongen (ca feb–jun); utanför den står förra rapporten kvar och sparas en gång.
# Sidan flyttade (404 på /skidakning/snorapport 13 dec 2026). Den nya har ”Senast uppdaterad:”, ”Meddelande från
# skidpatrullen” och ”Tidigare dagar”, tomma utanför säsongen; den engelska är reserv.
RIKS_URLS = ("https://riksgransen.se/fjallstatus-snorapport/", "https://riksgransen.se/en/skidakning/snowreport-and-piste-map")
RIKS_START = re.compile(r"^(Fjällstatus och Snörapport|Senast uppdaterad)", re.I)
RIKS_LOG = os.path.join(ROOT, "rapporter", "riksgransen-logg.json")
RIKS_HEAD = re.compile(r"^(SNÖRAPPORT|SNOW REPORT)\s+(.{1,30})$", re.I)
RIKS_MAX = 150  # rader efter rubriken; texten är några stycken, ”Tidigare dagar” fler


def parse_riksgransen(page):
    """Rubriken (”SNÖRAPPORT 16 MARS”) och styckena efter den, till nästa rubrik i versaler eller RIKS_MAX rader."""
    lines = text_lines(page)
    for i, ln in enumerate(lines):
        m = RIKS_HEAD.match(ln)
        if m:
            body = []
            for x in lines[i + 1:i + 1 + RIKS_MAX]:
                if body and len(x) > 3 and x.isupper():
                    break
                body.append(x)
            return {"rubrik": ln, "text": "\n".join(body)}
    # Fjällstatus-sidan: allt från sidrubriken, med ”Senast uppdaterad: …” som rubrik. Formen under säsongen
    # är okänd (sidan var tom 13 dec 2026); läs loggen när den första rapporten kommer och skärp tolken.
    for i, ln in enumerate(lines):
        if RIKS_START.match(ln):
            body = lines[i:i + RIKS_MAX]
            if "Bo & resa" in body:  # sidfoten
                body = body[:body.index("Bo & resa")]
            upd = next((x for x in body if x.lower().startswith("senast uppdaterad")), ln)
            nxt = body[body.index(upd) + 1] if upd in body and body.index(upd) + 1 < len(body) else ""
            if upd.rstrip(": ").lower() == "senast uppdaterad" and re.search(r"\d", nxt):
                upd += " " + nxt
            return {"rubrik": upd, "text": "\n".join(body)}
    return None


def update_riksgransen_log():
    """Sparar en ny rapport när rubriken eller texten ändrats. Påverkar varken data.json eller exit-koden."""
    rep, src = None, None
    for url in RIKS_URLS:
        try:
            rep = parse_riksgransen(get(url))
        except Exception as e:  # noqa: BLE001
            print("Riksgränsen:", url, e, file=sys.stderr)
        if rep:
            src = url
            break
    if not rep:
        print("Riksgränsen: ingen rapport hittad", file=sys.stderr)
        return
    try:
        with open(RIKS_LOG, encoding="utf-8") as f:
            log = json.load(f)
    except (OSError, ValueError):
        log = {"om": "Riksgränsens snörapport (riksgransen.se), sparad av scripts/update_data.py", "rapporter": []}
    if any(r["rubrik"] == rep["rubrik"] and r["text"] == rep["text"] for r in log["rapporter"]):
        print("Riksgränsen: samma rapport som förut:", rep["rubrik"])
        return
    log["rapporter"].append({"hamtad": dt.datetime.now(TZ).isoformat(timespec="minutes"), "kalla": src, **rep})
    os.makedirs(os.path.dirname(RIKS_LOG), exist_ok=True)
    with open(RIKS_LOG, "w", encoding="utf-8") as f:
        json.dump(log, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("Riksgränsen: ny rapport sparad:", rep["rubrik"], f"({len(rep['text'])} tecken)")


def main():
    try:
        update_wxlog()
    except Exception as e:  # noqa: BLE001 - loggen får aldrig stoppa resten
        print("Väderloggen misslyckades:", e, file=sys.stderr)
    try:
        update_riksgransen_log()
    except Exception as e:  # noqa: BLE001
        print("Riksgränsens rapport misslyckades:", e, file=sys.stderr)
    try:
        with open(DATA, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {}
    before = json.loads(json.dumps(data))  # kopia, för att se om något ändrats
    data["lastSeason"] = [{"date": d, "slope": v} for d, v in LAST_SEASON]
    known = set(data.get("names", []))
    ok = []
    skistar_failed = False

    # 1. SkiStar: snödjup, nysnö, antal öppna och status per namn
    try:
        sk = parse_skistar(get(SKISTAR_URL), known)
        required = ("slope", "updated", "liftsOpen", "slopesOpen")
        if any(sk[k] is None for k in required):
            raise ValueError("SkiStar-sidan saknar väntade fält: " + ", ".join(k for k in required if sk[k] is None))
        # Slå ihop med de gamla värdena: saknade värden och namn behålls
        old = data.get("skistar", {})
        for k, v in sk.items():
            if k == "status":
                old.setdefault("status", {}).update(v)
            elif v is not None:
                old[k] = v
        data["skistar"] = old
        ok.append("skistar")
        # Ett värde per dag i historiken (SkiStars mätdatum)
        add_history(data, sk["updated"][:10], {"slope": sk["slope"], "terrain": sk["terrain"]})
    except Exception as e:  # noqa: BLE001 - logga och behåll gamla värden
        print("SkiStar misslyckades:", e, file=sys.stderr)
        skistar_failed = True

    # 2. Nedfarternas nummer enligt SkiStars pistkartmodul (samma som för Trysil). Påverkar inte exit-koden.
    if update_hemsedal_numbers(data):
        ok.append("skistar-numbers")

    # 3. Open-Meteo: prognos per dag och molnighet per timme
    if meteo_into(data, METEO_URL, ok, "Hemsedal"):
        data["forecastSource"] = "Open-Meteo"

    # 4. Övriga orter, var och en i en egen del. Påverkar inte exit-koden.
    #    oks[ort] = (källor som gick att läsa, källan som avgör om orten räknas som kontrollerad)
    oks = {"tanndalen": (update_tanndalen(data), "tanndalen"), "trysil": (update_trysil(data), "skistar-lists"),
           "klappen": (update_klappen(data), "klappen"), "contamines": (update_contamines(data), "contamines"),
           "niseko": (update_niseko(data), "niseko"), "furano": (update_furano(data), "furano"),
           "are": (update_are(data), "skistar-lists"), "kiroro": (update_kiroro(data), "kiroro"),
           "tomamu": (update_tomamu(data), "tomamu")}

    log_new_snow(data)
    for o in ("contamines", "niseko", "kiroro"):  # källorna som nollar när liftarna stannat
        if oks[o][1] in oks[o][0]:
            log_day_open(data[o], today(ZoneInfo(CFG[o]["tidszon"])))

    # 5. Larm (12 dec 2026): failSince = när ortens huvudkälla började fallera (tas bort när den fungerar igen).
    #    scripts/check_sources.py öppnar ett issue när den varit nere länge. Ändras bara vid växling, så det
    #    ger en commit då men inte varje timme.
    now_txt = dt.datetime.now(TZ).isoformat(timespec="minutes")
    for d, failing in [(data, skistar_failed)] + [(data[o], main_src not in o_ok) for o, (o_ok, main_src) in oks.items()]:
        if failing:
            d.setdefault("failSince", now_txt)
        else:
            d.pop("failSince", None)

    # 6. Skriv bara om något annat än tidsstämplarna ändrats. Sidan frågar därför också
    #    GitHub när workflowen senast lyckades, för att veta när SkiStar senast kontrollerades.
    stamp = ("fetched", "forecastFetched", "sourcesOk")

    def strip(d):
        out = {k: v for k, v in d.items() if k not in stamp}
        for o in ORTER:
            if isinstance(out.get(o), dict):
                out[o] = {k: v for k, v in out[o].items() if k not in stamp}
        return out
    same = strip(data) == strip(before)
    if same:
        print("Inga nya värden, filen lämnas orörd.")
        return 2 if skistar_failed else 0
    data["fetched"] = dt.datetime.now(TZ).isoformat(timespec="minutes")
    data["sourcesOk"] = ok
    for o, (o_ok, main_src) in oks.items():
        data[o]["sourcesOk"] = o_ok
        if main_src in o_ok:
            data[o]["fetched"] = data["fetched"]
    with open(DATA, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")
    names = {o: c["namn"] for o, c in CFG.items()}
    print("Uppdaterat:", ", ".join(ok) or "inget (gamla värden behålls)",
          *(f"| {names[o]}: {', '.join(o_ok) or 'inget'}" for o, (o_ok, _) in oks.items()))
    return 2 if skistar_failed else 0


if __name__ == "__main__":
    # Exit 2 = SkiStar gick inte att läsa. Workflowen committar ändå (t.ex. ny prognos)
    # men markerar körningen som misslyckad, så att sidan inte räknar den som en färsk kontroll.
    sys.exit(main())
