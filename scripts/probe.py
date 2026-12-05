"""Tillfällig undersökning av källor för Trysil och Kläppen. Tas bort efteråt."""
import re, sys, html, urllib.request
sys.path.insert(0, "scripts")
from update_data import Text, STATUSES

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
print("TRYSIL winter-hrefs:", sorted(set(h for h in re.findall(r'href="([^"]+)"', t) if "winter-in-trysil" in h)))
print("TRYSIL cm-rader:", [l for l in lines(t) if re.search(r"\bcm\b|snow", l, re.I)][:20])
for area in ["trysil", "hemsedalskisenter"]:
    for kind in ["PistMap", "SnowGraph", "Forecast"]:
        u = f"https://www.skistar.com/Lpv/{kind}?lang=en&area={area}"
        s, _, b = get(u)
        L = lines(b) if s == 200 else []
        print(f"\n######## {kind} {area}: {s} {len(b)} tecken, {len(L)} rader, statusrader {sum(1 for l in L if l.lower() in STATUSES)}")
        lim = 400 if (kind == "PistMap" and area == "trysil") else 60
        for i, l in enumerate(L[:lim]): print(f"{i:4} {l[:160]}")
        if kind == "PistMap":
            print("KLASSER:", sorted(set(re.findall(r'class="([^"]*(?:status|difficulty|level|green|blue|red|black|grade|type)[^"]*)"', b, re.I)))[:50])
            j = b.find("c-lpv-list__item")
            print("UTDRAG:", repr(re.sub(r"\s+", " ", b[j:j+2500])) if j > 0 else "inget c-lpv-list__item")
            print("data-attr:", sorted(set(re.findall(r'data-[a-z-]+=', b)))[:40])
