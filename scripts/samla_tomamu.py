#!/usr/bin/env python3
"""Sparar Tomamus snödjup och nysnö per dag i rapporter/tomamu-logg.json, utan att orten syns på sidan (2 jan 2027).

Användaren: ”Vänta, men börja spara data för tomamu, om det går att göra separat”. Körs av update-data.yml varje timme,
i ett eget steg som aldrig stoppar resten. Rör varken data.json eller index.html. Filen läses av log_new_snow() på grenen
där Tomamu är byggd. Ta bort skriptet, steget och testet när Tomamu publiceras: då sparar skrapan datan själv.

  {"dagar": {"2027-01-02": {"new24": 26, "slope": 107, "slope2": 76, "quality": "Powder", "updated": "2027-01-02 16:35"}}}

Dagen är ortens mätdag (japansk tid). new24 = dagens högsta värde, som newSnow i data.json; övrigt är det senaste.
"""
import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from update_data import get  # noqa: E402

URL = "https://www.snowtomamu.jp/winter/en/ski/ski-slope/condition/"
LOG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rapporter", "tomamu-logg.json")


def parse(page):
    """Snön ur ortens sida: {new24, slope, slope2, quality, updated}. ValueError om något mått saknas."""
    page = re.sub(r"<!--.*?-->", "", page, flags=re.S)

    def cells(label):
        m = re.search(r'<div class="condition-item-name">\s*' + label + r'(.*?)(?=<div class="condition-item-name">|</section>)', page, re.S)
        return re.findall(r'<div class="(?:condition-item-detail|quality-item)(?: en[^"]*)?">(.*?)<', m.group(1), re.S) if m else []
    # ”2026.12.31” men ”2027.1.2”: nollan är inte säker
    t = re.search(r'<div class="condition-update[^"]*">\s*(\d{4})\.(\d\d?)\.(\d\d?)\s+(\d{1,2}:\d\d)', page)
    cm = [re.match(r"\s*(\d+)", x) for x in (cells("24-hour") + [""])[:1] + (cells("Snow depth") + ["", ""])[:2]]
    if not t or not all(cm):
        raise ValueError("nysnö, snödjup eller tid saknas på sidan")
    q = cells("Snow Quality")
    y, mo, d, kl = t.groups()
    new24, slope, slope2 = (int(m.group(1)) for m in cm)
    return {"new24": new24, "slope": slope, "slope2": slope2, "quality": html.unescape(q[0]).strip() if q else None,
            "updated": f"{y}-{mo.zfill(2)}-{d.zfill(2)} {kl.zfill(5)}"}


def add(log, snow):
    """Lägger in mätningen. True om något annat än klockslaget ändrats (annars blir det en commit i timmen)."""
    day = snow["updated"][:10]
    old = log["dagar"].get(day)
    new = {**snow, "new24": max(snow["new24"], old["new24"] if old else 0)}
    if old and {**old, "updated": 0} == {**new, "updated": 0}:
        return False
    log["dagar"][day] = new
    return True


def main():
    try:
        with open(LOG, encoding="utf-8") as f:
            log = json.load(f)
    except FileNotFoundError:
        log = {"om": "Tomamus snö per dag ur ortens sida (snowtomamu.jp), sparad av scripts/samla_tomamu.py", "dagar": {}}
    snow = parse(get(URL))
    changed = add(log, snow)
    print("Tomamu:", snow, "sparad" if changed else "oförändrad")
    if changed:
        with open(LOG, "w", encoding="utf-8") as f:
            json.dump(log, f, ensure_ascii=False, indent=1)
            f.write("\n")


if __name__ == "__main__":
    main()
