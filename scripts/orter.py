#!/usr/bin/env python3
"""Orterna på ett ställe (orter.json): skriver de genererade delarna och kontrollerar resten.

Skriver (från orter.json):
  - väljaren överst i index.html (<nav id="ort">)
  - sidans beskrivning (description och og:description), som WhatsApp m.fl. visar
  - terrängfilerna i sw.js (PRE) och höjer CACHE när listan ändras
  - ortlistan i manifest.webmanifest (description) och i README.md (första stycket)

Kontrollerar att varje ort finns på de ställen i koden som inte genereras (ORTS, MAPS, DAL, AVAL/AVAL_NO
i index.html, ORTER, oks, names, WX_URLS och WX_TERRAIN i update_data.py, ORTS i build_terrain.py,
valen i build-terrain.yml, terrängfilen och docs/orter/<ort>.md) och skriver ut det som saknas.

  python3 scripts/orter.py          skriv och kontrollera
  python3 scripts/orter.py --check  skriv inget; exit 1 om något skulle ändras eller saknas (används av testerna)

Bara standardbiblioteket. Körs för hand, inte av workflowen.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DESC = "Öppna liftar och nedfarter, snödjup, sol i backarna och väder på toppen i "


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def load():
    return json.loads(read("orter.json"))["orter"]


def join_sv(names):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " och " + names[-1]


def block(text, start, end):
    """Texten mellan start och första end efter den ('' om start saknas)."""
    i = text.find(start)
    if i < 0:
        return ""
    j = text.find(end, i + len(start))
    return text[i + len(start):j if j >= 0 else len(text)]


# ----- Generering -----

def gen_index(page, orter):
    links = "".join(f'  <a href="?ort={o["id"]}" data-o="{o["id"]}"{" aria-current=\"page\"" if i == 0 else ""}>'
                    f'{o.get("kort", o["namn"])}</a>\n' for i, o in enumerate(orter))
    page = re.sub(r'(<nav class="ortbar" id="ort" aria-label="Välj ort"><div class="seg2">\n).*?(</div></nav>)',
                  lambda m: m.group(1) + links + m.group(2), page, count=1, flags=re.S)
    desc = DESC + join_sv([o["namn"] for o in orter]) + "."
    page = re.sub(r'(<meta (?:name="description"|property="og:description") content=")[^"]*(">)',
                  lambda m: m.group(1) + desc + m.group(2), page)
    return page


def gen_sw(sw, orter):
    # Bara filer som finns: en saknad fil i PRE får hela service workerns installation att misslyckas
    want = [o["terrang"] for o in orter if os.path.exists(os.path.join(ROOT, o["terrang"]))]
    have = re.findall(r"'(terrain[\w-]*\.json)'", sw)
    if set(have) == set(want):
        return sw  # samma filer: rör inget (ordningen spelar ingen roll)
    sw = re.sub(r"'terrain[\w-]*\.json',", "", sw)
    sw = sw.replace("'data.json',", "'data.json'," + "".join(f"'{t}'," for t in want), 1)
    return re.sub(r"(const CACHE='hemsedal-v)(\d+)'", lambda m: f"{m.group(1)}{int(m.group(2)) + 1}'", sw, count=1)


def gen_list(pattern):
    """Byter ortlistan i en mening (grupp 2) mot orterna i orter.json."""
    def fn(text, orter):
        new, n = re.subn(pattern, lambda m: m.group(1) + join_sv([o["namn"] for o in orter]) + m.group(3), text, count=1)
        if not n:
            NOT_FOUND.append(pattern)
        return new
    return fn


NOT_FOUND = []
GEN = (("index.html", gen_index), ("sw.js", gen_sw),
       ("manifest.webmanifest", gen_list(r'("description": "Vad som är öppet, snödjup, sol och prognos i )([^"]*)(\.")')),
       ("README.md", gen_list(r"(visar vad som är öppet just nu i )(.*?)(: liftar)")))


# ----- Kontroll -----

def check(orter):
    miss = []
    page = read("index.html")
    ud = read("scripts/update_data.py")
    bt = read("scripts/build_terrain.py")
    yml = read(".github/workflows/build-terrain.yml")

    orts = block(page, "const ORTS={", "\n// Noter från källan")
    parts = re.split(r"\n  (\w+):\{name:'([^']*)'", orts)  # [före, id, namn, resten, id, namn, resten, …]
    js = {parts[i]: (parts[i + 1], parts[i + 2]) for i in range(1, len(parts) - 2, 3)}
    keys = lambda b: set(re.findall(r"(?<![\w'/.:-])(\w+):[\['{]", b))
    maps = keys(block(page, "const MAPS={", "};"))
    dal = keys(block(page, "const DAL={", "};"))
    aval = keys(block(page, "const AVAL={", "\nconst AVAL_NO")) | keys(block(page, "const AVAL_NO={", "};"))

    orter_py = set(re.findall(r'"(\w+)"', block(ud, "ORTER = (", ")")))
    oks = set(re.findall(r'"(\w+)": \(update_', ud))
    names = dict(re.findall(r'"(\w+)": "([^"]+)"', block(ud, "    names = {", "}")))
    wx_urls = set(re.findall(r'"(\w+)":', block(ud, "WX_URLS = {", "}")))
    wx_ter = dict(re.findall(r'"(\w+)": "([^"]+)"', block(ud, "WX_TERRAIN = {", "}")))
    bt_out = dict(re.findall(r'\n    "(\w+)": \{"center".*?"out": "([^"]+)"', block(bt, "ORTS = {", "\n}\n"), flags=re.S))
    yml_opts = set(re.findall(r"\w+", block(yml, "options: [", "]")))

    for o in orter:
        i, n, t = o["id"], o["namn"], o["terrang"]
        m = []
        if i not in js:
            m.append("index.html: ORTS")
        else:
            if js[i][0] != n:
                m.append(f"index.html: ORTS.{i}.name är '{js[i][0]}', orter.json säger '{n}'")
            if f"terrain:'{t}'" not in js[i][1]:
                m.append(f"index.html: ORTS.{i}.terrain ska vara '{t}'")
        for nm, s in (("MAPS", maps), ("DAL", dal), ("AVAL eller AVAL_NO", aval)):
            if i not in s:
                m.append(f"index.html: {nm}")
        if i != "hemsedal":  # Hemsedal ligger på toppnivå i data.json och har egen kod i main()
            if i not in orter_py:
                m.append("update_data.py: ORTER")
            if i not in oks:
                m.append("update_data.py: oks i main()")
            if names.get(i) != n:
                m.append(f"update_data.py: names i main() ('{names.get(i)}', ska vara '{n}')")
        if i not in wx_urls:
            m.append("update_data.py: WX_URLS")
        if wx_ter.get(i) != t:
            m.append(f"update_data.py: WX_TERRAIN ('{wx_ter.get(i)}', ska vara '{t}')")
        if bt_out.get(i) != t:
            m.append(f"build_terrain.py: ORTS (out '{bt_out.get(i)}', ska vara '{t}')")
        if i not in yml_opts:
            m.append("build-terrain.yml: options")
        if not os.path.exists(os.path.join(ROOT, t)):
            m.append(f"terrängfilen {t} saknas (bygg med build-terrain.yml)")
        if not os.path.exists(os.path.join(ROOT, "docs", "orter", i + ".md")):
            m.append(f"docs/orter/{i}.md saknas")
        miss += [f"{n} ({i}): {x}" for x in m]
    extra = (set(js) | orter_py | set(bt_out)) - {o["id"] for o in orter}
    miss += [f"{x}: finns i koden men inte i orter.json" for x in sorted(extra)]
    return miss


def main():
    only_check = "--check" in sys.argv
    orter = load()
    changed = []
    for rel, fn in GEN:
        old = read(rel)
        new = fn(old, orter)
        if new != old:
            changed.append(rel)
            if not only_check:
                with open(os.path.join(ROOT, rel), "w", encoding="utf-8") as f:
                    f.write(new)
    if changed:
        print(("Skulle ändra: " if only_check else "Ändrat: ") + ", ".join(changed)
              + (". Sätt VERSION i index.html och kör python3 scripts/embed_fallback.py." if "index.html" in changed and not only_check else ""))
    miss = check(orter) + [f"hittade inte ortlistan att skriva ({p})" for p in NOT_FOUND]
    for m in miss:
        print("Saknas:", m)
    if not changed and not miss:
        print(f"Allt stämmer för {len(orter)} orter.")
    return 1 if miss or (only_check and changed) else 0


if __name__ == "__main__":
    sys.exit(main())
