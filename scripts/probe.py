"""Tillfällig undersökning av källor för Trysil och Kläppen. Tas bort efteråt."""
import re, sys, html, urllib.request
sys.path.insert(0, "scripts")
from update_data import Text

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "hemsedal-snow/1.0 (+github.com/johronski/hemsedal-snow)", "Accept-Language": "sv,en"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.geturl(), r.read().decode("utf-8", "replace")
    except Exception as e:
        return getattr(e, "code", "ERR"), url, str(e)

def lines(page):
    p = Text(); p.feed(page); return [html.unescape(x) for x in p.lines]

def show(title, url, a=0, b=900):
    st, final, page = get(url)
    print(f"\n######## {title}: {st} {final} ({len(page)} tecken)")
    if st == 200:
        for i, l in enumerate(lines(page)[a:b], a): print(f"{i:4} {l[:200]}")
    return page if st == 200 else ""

SK = "https://www.skistar.com/en/ski-destinations/trysil/winter-in-trysil/weather-and-slopes/"
st, _, t = get(SK)
print("TRYSIL data-fn/Lpv/url:")
for m in sorted(set(re.findall(r'(?:/Lpv/[^"\'&<> ]+|data-fn-[a-z-]*url[a-z-]*="[^"]+"|"url":\s*"[^"]+"|AsyncContentLoader[^>]{0,300})', t)))[:60]:
    print("  ", html.unescape(m)[:300])
for k in ["Could not load content", "c-lpv", "season opening"]:
    j = t.find(k); print("--", k, j, repr(t[max(0, j-2500):j+200]) if j > 0 else "")
st, _, h = get("https://www.skistar.com/en/ski-destinations/hemsedal/winter-in-hemsedal/weather-and-slopes/")
print("HEMSEDAL /Lpv:", sorted(set(re.findall(r'/Lpv/[^"\'&<> ]+', h)))[:20])
print("HEMSEDAL area:", sorted(set(re.findall(r'area=([a-z0-9]+)', h))))
print("TRYSIL hrefs opening/piste:", sorted(set(h2 for h2 in re.findall(r'href="([^"]+)"', t) if re.search(r"opening|piste|webcam|trysil", h2, re.I)))[:40])
for area in ["trysil", "trysilfjellet", "trysilskisenter"]:
    for u in [f"https://www.skistar.com/Lpv/PistMap?lang=en&area={area}", f"https://www.skistar.com/Lpv/LpvList?lang=en&area={area}"]:
        s2, _, b = get(u); print("LPV", s2, u, len(b), re.sub(r"\s+", " ", b[:300]))
for u in ["https://www.skistar.com/no/skidestinasjoner/trysil/vinter-i-trysil/vaer-og-bakker/",
          "https://www.skistar.com/sv/vara-skidorter/trysil/vinter-i-trysil/vader-och-backar/"]:
    s2, f2, b = get(u); print("ANNAT SPRÅK", s2, f2, len(b), "c-lpv" in b, b.count("c-lpv-list__item"))
print("HEMSEDAL antal c-lpv-list__item:", h.count("c-lpv-list__item"), "TRYSIL:", t.count("c-lpv-list__item"))

show("TRYSIL åpningstider", "https://www.skistar.com/en/ski-destinations/trysil/winter-in-trysil/opening-hours/", 400, 700)
k = show("KLÄPPEN liftarnas öppettider", "https://www.klappen.se/om-klappen/oppettider/liftarnas/", 100, 400)
k = show("KLÄPPEN pistkarta", "https://www.klappen.se/skidakning/backar-och-liftar/pistkarta/", 0, 0)
print("BILDER/PDF:", sorted(set(re.findall(r'(?:src|href|srcset)="([^"]+\.(?:pdf|jpg|jpeg|png|webp)[^"]*)"', k)))[:30])
st, _, k = get("https://www.klappen.se/klappen-idag/")
print("KLÄPPEN sv idag", st, len(k))
print("IKONBILDER:", sorted(set(re.findall(r'/images/icons/[a-z0-9-]+\.svg', k))))
print("MARKERINGAR:", sorted(set(re.findall(r'piste-marking [a-z-]+', k))))
for w in ["Snödjup", "Uppdaterad", "SLAO", "slao", "Öppna liftar", "lift-marking"]:
    j = k.find(w); print("--", w, j, repr(re.sub(r"\s+", " ", k[max(0, j-300):j+400])) if j > 0 else "")
