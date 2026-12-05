#!/usr/bin/env python3
"""Hämtar snödjup och status från SkiStar (Hemsedal) och tanndalen.com/SLAO (Tänndalen),
samt prognos från Open-Meteo för båda, till data.json.

Körs varje timme av workflowen update-data.yml. Bara standardbiblioteket.

- Om en källa fallerar behålls föregående värden, så att sidan aldrig blir tom.
- data.json skrivs bara när datan ändrats (tidsstämplarna räknas inte), så att det
  inte blir en commit varje timme.
- Avslutar med kod 2 om SkiStar inte gick att läsa, annars 0. Tänndalen påverkar inte koden.
"""
import datetime as dt
import html
import json
import os
import re
import sys
import urllib.request
from html.parser import HTMLParser
from zoneinfo import ZoneInfo

SKISTAR_URL = "https://www.skistar.com/en/ski-destinations/hemsedal/winter-in-hemsedal/weather-and-slopes/"
METEO_URL = ("https://api.open-meteo.com/v1/forecast?latitude=60.85&longitude=8.50&elevation=1450"
             "&daily=snowfall_sum,temperature_2m_max,temperature_2m_min,wind_speed_10m_max,wind_gusts_10m_max"
             "&hourly=cloud_cover&wind_speed_unit=ms&timezone=Europe%2FOslo&forecast_days=5")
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

# Tänndalen (5 dec 2026). Liftlistan finns på ”Tänndalen today” (robots.txt tillåter sidan).
# Snödjupet kommer från SLAO-flödet som tanndalen.com själv läser in på samma sida.
TD_LIFTS_URL = "https://www.tanndalen.com/en/on-site/tdidag"
TD_SLAO_URL = "https://velitftp.swedencentral.cloudapp.azure.com/ftp/shared/TanndalenSlaoFtp.json"
TD_METEO_URL = METEO_URL.replace("latitude=60.85&longitude=8.50&elevation=1450",
                                 "latitude=62.54&longitude=12.30&elevation=1000")
# Liftsymbolernas namn på sidan → samma typnamn som för Hemsedal
TD_TYPES = {"Fyrstol": "Stollift", "Sexstol": "Stollift"}
# Statusikonerna (Font Awesome) → SkiStars statusord, som sidan redan översätter
TD_ICONS = {"fa-check": "Open", "fa-times": "Closed", "fa-xmark": "Closed", "fa-pause": "On hold"}


def get(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "hemsedal-snow/1.0 (+github.com/johronski/hemsedal-snow)",
                                               "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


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
    p = Text()
    p.feed(page)
    lines = [html.unescape(x) for x in p.lines]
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
        day = sn["updated"][:10]
        hist = [h for h in td.get("history", []) if h.get("date") != day]
        hist.append({"date": day, "slope": sn["slope"], "terrain": sn["terrain"]})
        td["history"] = sorted(hist, key=lambda h: h["date"])[-200:]
        ok.append("slao")
    except Exception as e:  # noqa: BLE001
        print("Tänndalens snödjup (SLAO) misslyckades:", e, file=sys.stderr)
    try:
        raw = get(TD_METEO_URL)
        td["forecast"] = parse_meteo(raw)
        hourly = parse_meteo_hourly(raw)
        if hourly:
            td["hourly"] = hourly
        td["forecastFetched"] = dt.datetime.now(TZ).isoformat(timespec="minutes")
        ok.append("open-meteo")
    except Exception as e:  # noqa: BLE001
        print("Tänndalens prognos misslyckades:", e, file=sys.stderr)
    # Ändras bara när liftlistan börjar eller slutar fungera, så att det inte blir en commit i timmen.
    # Sidan räknar GitHubs senaste lyckade körning som en kontroll av Tänndalen bara när failing är falskt.
    td["failing"] = "tanndalen" not in ok
    return ok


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


def main():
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
        # Ett värde per dag i historiken (SkiStars mätdatum), högst 200 dagar
        day = sk["updated"][:10]
        hist = [h for h in data.get("history", []) if h.get("date") != day]
        hist.append({"date": day, "slope": sk["slope"], "terrain": sk["terrain"]})
        data["history"] = sorted(hist, key=lambda h: h["date"])[-200:]
    except Exception as e:  # noqa: BLE001 - logga och behåll gamla värden
        print("SkiStar misslyckades:", e, file=sys.stderr)
        skistar_failed = True

    # 2. Open-Meteo: prognos per dag och molnighet per timme
    try:
        raw = get(METEO_URL)
        data["forecast"] = parse_meteo(raw)
        hourly = parse_meteo_hourly(raw)
        if hourly:
            data["hourly"] = hourly
        data["forecastSource"] = "Open-Meteo"
        data["forecastFetched"] = dt.datetime.now(TZ).isoformat(timespec="minutes")
        ok.append("open-meteo")
    except Exception as e:  # noqa: BLE001
        print("Open-Meteo misslyckades:", e, file=sys.stderr)

    # 3. Tänndalen: liftar, snödjup och prognos i en egen del. Påverkar inte exit-koden.
    td_ok = update_tanndalen(data)

    # 4. Skriv bara om något annat än tidsstämplarna ändrats. Sidan frågar därför också
    #    GitHub när workflowen senast lyckades, för att veta när SkiStar senast kontrollerades.
    stamp = ("fetched", "forecastFetched", "sourcesOk")

    def strip(d):
        out = {k: v for k, v in d.items() if k not in stamp}
        if isinstance(out.get("tanndalen"), dict):
            out["tanndalen"] = {k: v for k, v in out["tanndalen"].items() if k not in stamp}
        return out
    same = strip(data) == strip(before)
    if same:
        print("Inga nya värden, filen lämnas orörd.")
        return 2 if skistar_failed else 0
    data["fetched"] = dt.datetime.now(TZ).isoformat(timespec="minutes")
    data["sourcesOk"] = ok
    data["tanndalen"]["sourcesOk"] = td_ok
    if "tanndalen" in td_ok:
        data["tanndalen"]["fetched"] = data["fetched"]
    with open(DATA, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("Uppdaterat:", ", ".join(ok) or "inget (gamla värden behålls)", "| Tänndalen:", ", ".join(td_ok) or "inget")
    return 2 if skistar_failed else 0


if __name__ == "__main__":
    # Exit 2 = SkiStar gick inte att läsa. Workflowen committar ändå (t.ex. ny prognos)
    # men markerar körningen som misslyckad, så att sidan inte räknar den som en färsk kontroll.
    sys.exit(main())
