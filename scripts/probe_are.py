"""Sond för Åre (12 dec 2026): skriver ut SkiStars pistkartmodul per områdesnamn, SnowGraph och väder-sidans tid."""
import html, re, sys, urllib.error
sys.path.insert(0, "scripts")
from update_data import get, parse_lpv, text_lines, parse_updated

LPV = "https://www.skistar.com/Lpv/{kind}?lang=en&area={area}"
slugs = sys.argv[1:] or ["are", "areby", "hogzon", "arehogzon", "are-hogzon", "hogzonen", "bjornen", "arebjornen",
                         "duved", "tegefjall", "tegefjaell", "duvedtegefjall", "duved-tegefjall", "tegefjall-duved"]
for s in slugs:
    try:
        p = get(LPV.format(kind="PistMap", area=s))
    except urllib.error.HTTPError as e:
        print(f"== {s}: HTTP {e.code}"); continue
    except Exception as e:
        print(f"== {s}: {e}"); continue
    hd = re.search(r'(\d+ of \d+ lifts[^<]*)', p)
    heads = re.findall(r'c-lpv-list__group-toggle-text">\s*([^<]+?)\s*<', p)
    li, sl = parse_lpv(p, s)
    print(f"== {s}: {len(p)} tecken, {hd.group(1) if hd else '-'}; grupper {heads}; {len(li)} liftar, {len(sl)} nedfarter")
    for x in li:
        print("  L", x)
    for x in sl:
        print("  S", x)
    if s == "are":
        icons = sorted(set(re.findall(r'c-lpv-list__item-icon ([^"]*)"', p)))
        print("  ikonklasser:", icons)
        for st in sorted(set(re.findall(r'c-lpv-list__item-status--([a-z-]+)', p))):
            print("  statusklass:", st)
for s in ["are", "areby", "hogzon", "bjornen", "duved"]:
    try:
        L = [html.unescape(x) for x in text_lines(get(LPV.format(kind="SnowGraph", area=s)))]
        print(f"== SnowGraph {s}:", L[:80])
    except Exception as e:
        print(f"== SnowGraph {s}: {e}")
try:
    t = "\n".join(html.unescape(x) for x in text_lines(get("https://www.skistar.com/en/ski-destinations/are/winter-in-are/weather-and-slopes/")))
    print("== Väder-sidan Updated:", parse_updated(t))
    i = t.find("Updated"); print(t[max(0, i - 600):i + 1500])
except Exception as e:
    print("== Väder-sidan:", e)
