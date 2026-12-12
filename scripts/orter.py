#!/usr/bin/env python3
"""Orterna på ett ställe: orter.json (ordningen) och orter/<id>.jsonc (inställningarna per ort, se orter_cfg.py).
Skriver de genererade delarna och kontrollerar resten.

Skriver:
  - inställningarna inbäddade i index.html (<script type="application/json" id="orter">, utan kommentarer och
    utan terrängbyggets inställningar); sidan bygger ORTS, MAPS, DAL, AVAL och SLOPES_T av dem
  - väljaren överst i index.html (<nav id="ort">)
  - sidans beskrivning (description och og:description), som WhatsApp m.fl. visar
  - terrängfilerna i sw.js (PRE) och höjer CACHE när listan ändras
  - ortlistan i manifest.webmanifest (description) och i README.md (första stycket)

Kontrollerar att varje ortfil har de delar som behövs och att orten finns där koden fortfarande är per ort
(skrapans update_<id>() och oks i update_data.py, valen i build-terrain.yml), att terrängfilen och
docs/orter/<id>.md finns, och skriver ut det som saknas.

  python3 scripts/orter.py          skriv och kontrollera
  python3 scripts/orter.py --check  skriv inget; exit 1 om något skulle ändras eller saknas (används av testerna)

Bara standardbiblioteket. Körs för hand, inte av workflowen. Efter ändring i index.html: sätt VERSION.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import orter_cfg  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DESC = "Öppna liftar och nedfarter, snödjup, sol i backarna och väder på toppen i "


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def load():
    return orter_cfg.all_orter()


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
    cfg = {"ordning": [o["id"] for o in orter], "orter": {o["id"]: orter_cfg.page_cfg(o) for o in orter}}
    blob = json.dumps(cfg, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    tag = '<script type="application/json" id="orter">' + blob + '</script>'
    if '<script type="application/json" id="orter">' in page:
        page = re.sub(r'<script type="application/json" id="orter">.*?</script>', lambda m: tag, page, count=1, flags=re.S)
    else:
        page = page.replace('<script type="application/json" id="fallback">', tag + '\n<script type="application/json" id="fallback">', 1)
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
    want = [o["terrang"]["fil"] for o in orter if os.path.exists(os.path.join(ROOT, o["terrang"]["fil"]))]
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

NEED = {"id": str, "namn": str, "tidszon": str, "prognos": dict, "dal": dict, "sol": dict, "sida": dict, "karta": dict,
        "lavin": dict, "oppettider": dict, "terrang": dict}


def check(orter):
    miss = []
    ud = read("scripts/update_data.py")
    yml = read(".github/workflows/build-terrain.yml")
    oks = set(re.findall(r'"(\w+)": \(update_(\w+)\(data\)', ud))
    yml_opts = set(re.findall(r"\w+", block(yml, "options: [", "]")))
    ids = {o["id"] for o in orter}
    for o in orter:
        i, n = o["id"], o.get("namn", "?")
        m = []
        for k, t in NEED.items():
            if not isinstance(o.get(k), t):
                m.append(f"orter/{i}.jsonc: {k} saknas eller har fel typ")
        for k, sub in (("prognos", ("lat", "lon", "hojd")), ("dal", ("lat", "lon", "hojd")), ("sol", ("lat", "lon")),
                       ("oppettider", ("base", "rules", "red")), ("terrang", ("fil", "center", "search", "tiles", "names")),
                       ("karta", ("url",))):
            m += [f"orter/{i}.jsonc: {k}.{x} saknas" for x in sub if x not in (o.get(k) or {})]
        if not o.get("lavin", {}).get("saknas") and not {"namn", "url"} <= set(o.get("lavin", {})):
            m.append(f"orter/{i}.jsonc: lavin ska ha namn och url, eller saknas")
        if i != "hemsedal":  # Hemsedal ligger på toppnivå i data.json och har egen kod i main()
            if (i, i) not in oks:
                m.append(f"update_data.py: update_{i}() i oks i main()")
            if not re.search(rf"\ndef update_{i}\(", ud):
                m.append(f"update_data.py: def update_{i}(data)")
            if not o.get("sida", {}).get("season"):
                m.append(f"orter/{i}.jsonc: sida.season saknas")
        if i not in yml_opts:
            m.append("build-terrain.yml: options")
        fil = o.get("terrang", {}).get("fil", "")
        if not os.path.exists(os.path.join(ROOT, fil)):
            m.append(f"terrängfilen {fil} saknas (bygg med build-terrain.yml)")
        if not os.path.exists(os.path.join(ROOT, "docs", "orter", i + ".md")):
            m.append(f"docs/orter/{i}.md saknas")
        miss += [f"{n} ({i}): {x}" for x in m]
    files = {f[:-6] for f in os.listdir(orter_cfg.DIR) if f.endswith(".jsonc")}
    miss += [f"orter/{x}.jsonc finns men står inte i orter.json" for x in sorted(files - ids)]
    miss += [f"{x}: finns i oks i update_data.py men inte i orter.json" for x, _ in sorted(oks) if x not in ids]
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
