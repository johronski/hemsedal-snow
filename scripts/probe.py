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

def show(title, url, maxl=900):
    st, final, page = get(url)
    print(f"\n######## {title}: {st} {final} ({len(page)} tecken)")
    if st == 200:
        for i, l in enumerate(lines(page)[:maxl]): print(f"{i:4} {l[:160]}")
    return page if st == 200 else ""

SK = "https://www.skistar.com/en/ski-destinations/trysil/winter-in-trysil/"
p = show("TRYSIL weather-and-slopes", SK + "weather-and-slopes/")
if p:
    i = p.find("Trysilekspressen")
    print("HTML-UTDRAG kring första nedfart/lift:")
    for name in ["Trysilekspressen", "Bjørnebakken", "Open"]:
        j = p.find(name)
        print("--", name, j, repr(p[max(0, j-1500):j+300]) if j > 0 else "")
    print("KLASSER:", sorted(set(re.findall(r'class="([^"]*(?:difficulty|slope|grade|color|green|blue|red|black)[^"]*)"', p, re.I)))[:60])
show("TRYSIL opening-hours", SK + "weather-and-slopes/opening-hours/", 400)
for u in ["piste-maps/", "weather-and-slopes/webcams-trysil/", "weather-and-slopes/webcams/"]:
    st, final, _ = get(SK + u); print("STATUS", st, final)
hp = get("https://www.skistar.com/en/ski-destinations/hemsedal/winter-in-hemsedal/weather-and-slopes/")[2]
j = hp.find("Hollvin Express"); print("HEMSEDAL-UTDRAG:", repr(hp[max(0, j-1500):j+300]))

st, _, robots = get("https://www.klappen.se/robots.txt"); print("\n######## KLÄPPEN robots", st, robots[:1500])
st, _, home = get("https://www.klappen.se/")
print("KLÄPPEN-LÄNKAR:", sorted(set(h for h in re.findall(r'href="([^"]+)"', home) if re.search(r"idag|today|oppet|öppet|ppettid|pist|karta|webb|vader|väder", h, re.I))))
for u in ["https://www.klappen.se/sv/klappen-idag/", "https://www.klappen.se/en/klappen-today/"]:
    p = show("KLÄPPEN " + u, u, 600)
    if p:
        print("SKRIPT:", re.findall(r'<script[^>]*src="([^"]+)"', p))
        print("JSON/API:", sorted(set(re.findall(r'["\'](https?://[^"\']*(?:json|api|slao|velit|ftp|umbraco)[^"\']*|/[^"\']*(?:json|api|umbraco/surface|umbraco/api)[^"\']*)["\']', p, re.I)))[:40])
        for name in ["Skidskolebacken", "Gondol"]:
            j = p.find(name); print("--", name, repr(p[max(0, j-700):j+500]) if j > 0 else "saknas")
        print("IKONER:", sorted(set(re.findall(r'<i class=["\']([^"\']+)["\']', p)))[:40])
        print("UPPDAT:", re.findall(r"[Uu]ppdaterad[^<]{0,60}|Updated[^<]{0,60}", p)[:10])
for u in ["https://velitftp.swedencentral.cloudapp.azure.com/ftp/shared/KlappenSlaoFtp.json",
          "https://velitftp.swedencentral.cloudapp.azure.com/ftp/shared/KläppenSlaoFtp.json"]:
    st, _, b = get(u); print("SLAO", st, u, b[:600])
for u in ["https://www.klappen.se/sv/om-klappen/oppettider/liftarnas-oppettider/", "https://www.klappen.se/sv/om-klappen/oppettider/",
          "https://www.klappen.se/en/about-klappen/opening-hours/lift-opening-hours/", "https://www.klappen.se/sv/skidakning/pister-och-liftar/pistkarta/",
          "https://www.klappen.se/en/skiing/slopes-and-lifts/slope-map/"]:
    p = show("KLÄPPEN " + u, u, 250)
    if p and "kart" in u or "map" in u:
        print("BILDER/PDF:", sorted(set(re.findall(r'(?:src|href)="([^"]+\.(?:pdf|jpg|png|webp)[^"]*)"', p)))[:20])
