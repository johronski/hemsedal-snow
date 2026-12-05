"""Tillfällig undersökning. Tas bort efteråt."""
import re, sys, html, urllib.request
sys.path.insert(0, "scripts")
from update_data import Text

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "hemsedal-snow/1.0 (+github.com/johronski/hemsedal-snow)", "Accept-Language": "en"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except Exception as e:
        return getattr(e, "code", "ERR"), str(e)

def lines(page):
    p = Text(); p.feed(page); return [html.unescape(x) for x in p.lines]

def items(p):
    out = []
    for li in re.findall(r'<li class="c-lpv-list__item[^"]*"(.*?)</li>', p, re.S):
        icon = re.search(r'c-lpv-list__item-icon ([^"]*)"', li)
        code = re.search(r'icon-text[^"]*">\s*([^<]*?)\s*<', li)
        name = re.search(r'c-lpv-list__item-name">\s*([^<]*?)\s*<', li)
        st = re.search(r'c-lpv-list__item-status c-lpv-list__item-status--([a-z-]+)">(.*?)</div>', li, re.S)
        out.append((icon.group(1).replace("c-lpv-list__", "").replace("c-lpv__", "") if icon else "",
                    html.unescape(code.group(1)) if code else "", html.unescape(name.group(1)) if name else "",
                    st.group(1) if st else "", " ".join(html.unescape(re.sub("<[^>]+>", " ", st.group(2))).split()) if st else ""))
    return out

for area in ["turistsenteret", "hoyfjellssenteret", "skihytta", "hogegga", "trysil"]:
    s, p = get(f"https://www.skistar.com/Lpv/PistMap?lang=en&area={area}")
    its = items(p) if s == 200 else []
    groups = [l for l in lines(p) if re.search(r"\(\d+/\d+\)|of \d+ ", l)]
    print(f"\n######## {area}: {s}, {len(its)} rader; grupper: {groups}")
    for it in its: print("  ", " | ".join(it))
s, p = get("https://www.skistar.com/en/ski-destinations/trysil/winter-in-trysil/weather-and-slopes/opening-hours-lifts/")
print("\n######## ÖPPETTIDER", s)
L = lines(p)
i0 = next((i for i, l in enumerate(L) if "Lift opening times" in l), 0)
for l in L[i0:i0 + 120]: print("  ", l[:200])
for a in ["turistsentret", "hoyfjellssentretfagerasen"]:
    s, p = get(f"https://www.skistar.com/en/ski-destinations/trysil/winter-in-trysil/weather-and-slopes/{a}/SimpleView/")
    print(f"\n######## SimpleView {a}: {s}"); 
    for l in lines(p)[:60]: print("  ", l[:160])
s, k = get("https://www.klappen.se/klappen-idag/")
for w in ["check-green"]:
    for m in list(re.finditer(w, k))[:3]:
        print("KLÄPPEN check:", repr(re.sub(r"\s+", " ", k[m.start()-200:m.start()+700])))
print("KLÄPPEN lift-utdrag:", repr(re.sub(r"\s+", " ", k[k.find("Gondol Sälen")-900:k.find("Gondol Sälen")+300])))
