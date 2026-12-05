"""Tillfällig undersökning av källor för Trysil. Tas bort efteråt."""
import re, sys, html, urllib.request
sys.path.insert(0, "scripts")
from update_data import Text

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "hemsedal-snow/1.0 (+github.com/johronski/hemsedal-snow)", "Accept-Language": "en"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.geturl(), r.read().decode("utf-8", "replace")
    except Exception as e:
        return getattr(e, "code", "ERR"), url, str(e)

def lines(page):
    p = Text(); p.feed(page); return [html.unescape(x) for x in p.lines]

st, _, t = get("https://www.skistar.com/en/ski-destinations/trysil/winter-in-trysil/weather-and-slopes/")
print("TRYSIL data-url/src:", sorted(set(html.unescape(x) for x in re.findall(r'data-(?:url|src)="([^"]+)"', t))))
print("TRYSIL template-data:", sorted(set(html.unescape(x) for x in re.findall(r"data-fn-modal-template-data='([^']+)'", t)))[:20])
st, _, p = get("https://www.skistar.com/Lpv/PistMap?lang=en&area=trysil")
print("PISTMAP data-url/src:", sorted(set(html.unescape(x) for x in re.findall(r'data-(?:url|src)="([^"]+)"', p))))
L = lines(p)
for i, l in enumerate(L[390:], 390): print(f"{i:4} {l[:160]}")
# Varje li i nedfartslistan: ikonklass, nummer, namn, status
items = re.findall(r'<li class="c-lpv-list__item[^"]*"(.*?)</li>', p, re.S)
print("ANTAL li:", len(items))
for it in items[:3] + items[60:63]:
    print("LI:", re.sub(r"\s+", " ", it)[:900])
print("ID:", len(re.findall(r'data-item-id', p)), "coords:", len(re.findall(r'data-coords-x', p)))
for area in ["turistsenteret", "trysilturistsenter", "hoyfjellssenteret", "skihytta", "hogegga", "trysilfjellet"]:
    s, _, b = get(f"https://www.skistar.com/Lpv/PistMap?lang=en&area={area}"); print("AREA", area, s, len(b))
