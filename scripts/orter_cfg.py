"""Orternas konfiguration: orter/<id>.jsonc (JSON med //-kommentarer), en fil per ort, och ordningen i orter.json.

Används av update_data.py, build_terrain.py, check_sources.py, orter.py och testerna. Sidan får samma data inbäddad
av orter.py (utan kommentarer och utan terrängbyggets inställningar). Bara standardbiblioteket.

Filens delar (se t.ex. orter/are.jsonc):
  id, namn, kort (väljaren, om annat än namn), tidszon
  prognos {lat, lon, hojd}  sidans och skrapans prognospunkt = väderloggens topp (text, så att adressen blir exakt)
  dal {lat, lon, hojd}      sidans dalpunkt = väderloggens dal (lägsta punkten i terrängfilen)
  sol {lat, lon}            mittpunkt för solens läge
  sida {…}                  sidans inställningar med sidans egna namn (src, srcs, snow, url, hoursUrl, season, st,
                            areas, sa, depthTxt, earlyTxt, nysnoEjForet, litSrc, litOnly, jp, tzTxt …), se index.html avsnitt 1
  karta {url, vem, kameror} pistkartan (vem/kameror ger kortet ”Pistkarta och webbkameror”; Hemsedal har eget)
  kallor {intro, lista, osm} källorna i sidfoten (lista: [adress, text, not])
  lavin {namn, url, not} eller {saknas: text}
  oppettider {base, rules, red}  se kommentaren i index.html avsnitt 5 (inRule, sessions)
  nedfarter [[nr, namn, färg]]   bara Tänndalen: pistkartans lista (källan ger ingen)
  terrang {fil, …}          terrängfilen och build_terrain.py:s inställningar för orten
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, "orter")


def strip_jsonc(text):
    """Tar bort //-kommentarer (utanför strängar). Annars vanlig JSON: inga avslutande kommatecken."""
    out, i, n, in_str = [], 0, len(text), False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\":
                out.append(text[i + 1])
                i += 1
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
            out.append(c)
        elif c == "/" and text[i + 1:i + 2] == "/":
            while i < n and text[i] != "\n":
                i += 1
            continue
        else:
            out.append(c)
        i += 1
    return "".join(out)


def order():
    with open(os.path.join(ROOT, "orter.json"), encoding="utf-8") as f:
        return json.load(f)["ordning"]


def load(oid):
    with open(os.path.join(DIR, oid + ".jsonc"), encoding="utf-8") as f:
        try:
            return json.loads(strip_jsonc(f.read()))
        except ValueError as e:
            raise ValueError(f"orter/{oid}.jsonc: {e}") from None


def all_orter():
    """Alla orter i väljarens ordning."""
    return [load(o) for o in order()]


def meteo_args(c):
    """(lat, lon, höjd, tidszon) för meteo_url() i update_data.py."""
    p = c["prognos"]
    return p["lat"], p["lon"], p["hojd"], c["tidszon"]


def terrain_cfg(c):
    """build_terrain.py:s inställningar för orten, i den form skriptet väntar sig (tupler och mängder)."""
    t = {k: v for k, v in c["terrang"].items() if k != "fil"}
    t["out"] = c["terrang"]["fil"]
    t["center"] = tuple(t["center"])
    if "lift_osm_type" in t:
        t["lift_osm_type"] = {k: set(v) for k, v in t["lift_osm_type"].items()}
    if "line_between" in t:
        t["line_between"] = {k: tuple(v) for k, v in t["line_between"].items()}
    if "osm_map" in t:
        t["osm_map"] = {k: [(a, b, tuple(lo) if lo else None) for a, b, lo in v] for k, v in t["osm_map"].items()}
    return t


def page_cfg(c):
    """Det sidan behöver: allt utom terrängbyggets inställningar (bara filnamnet)."""
    d = {k: v for k, v in c.items() if k != "terrang"}
    d["terrang"] = {"fil": c["terrang"]["fil"]}
    return d
