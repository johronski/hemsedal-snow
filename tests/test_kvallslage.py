#!/usr/bin/env python3
"""Stängd backe på kvällen och filtren (1 jan 2027).

  PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers python3 tests/test_kvallslage.py   (ca 15 s)

Kontrollerar med påhittad status i fixturen: ”0 / 25” ersätts av liftar som väntas öppna (Les Contamines) eller dagens
högsta antal (Niseko), liftar stängda för vind och lavinrisk nämns, noterna är på svenska, den hopfällda föreraden
säger omdömet, dagens råd (2 jan 2027), öppettiderna på en rad, och svårighetsfiltret och ”Bara öppna” fäller ut listorna utan att valet sparas.
Kör vid ändring av faktarutorna, noterna, föreraden eller filtren.
"""
import datetime as dt
import json
import os
import re

from playwright.sync_api import sync_playwright

import test_sidan as ts

fails = 0


def check(name, ok, got=""):
    global fails
    fails += not ok
    print(("OK   " if ok else "FEL  ") + name + ("" if ok else f": {got!r}"))


def page_for(b, ort, now, data, width=390, moln=None):
    ctx = b.new_context(viewport={"width": width, "height": 900}, timezone_id="Europe/Stockholm", locale="sv-SE", service_workers="block")
    p = ctx.new_page()
    p.on("pageerror", lambda e: check("skriptfel", False, str(e)))
    js = lambda body: dict(status=200, content_type="application/json", body=json.dumps(body))

    def meteo(r, q):
        d = ts.meteo(q.url, now)
        if moln is not None and "cloud_cover" in d.get("hourly", {}):
            d["hourly"]["cloud_cover"] = [moln] * len(d["hourly"]["cloud_cover"])
        r.fulfill(**js(d))

    p.route("https://api.open-meteo.com/**", meteo)
    p.route("https://api.github.com/**", lambda r, q: r.fulfill(**js({"workflow_runs": []})))
    p.route(f"http://127.0.0.1:{ts.PORT}/data.json*", lambda r, q: r.fulfill(**js(data)))
    p.clock.set_fixed_time(now)
    p.goto(f"http://127.0.0.1:{ts.PORT}/index.html?ort={ort}")
    p.wait_for_load_state("networkidle")
    p.wait_for_timeout(200)
    return p


def main():
    data = json.load(open(ts.FIXTURE, encoding="utf-8"))
    kvall = dt.datetime(2026, 12, 14, 21, 0, tzinfo=ts.SE)   # mån kväll; natt i Japan
    dag = dt.datetime(2026, 12, 14, 11, 0, tzinfo=ts.SE)
    for o in ("contamines", "niseko"):
        for x in data[o]["lifts"]:
            x["s"] = "Closed"
    co, ni = data["contamines"], data["niseko"]
    namn = [x["n"] for x in co["lifts"]]
    co["expected"] = namn[2:18]
    co["dayOpen"] = {"date": "2026-12-14", "lifts": 18, "slopes": 36}
    co["notes"] = {namn[0]: "RISQUE D'AVALANCHE", namn[1]: "risque avalanche", namn[3]: "DECONSEILLE AUX DEBUTANTS ET -125CM", namn[4]: "VITESSE RÉDUITE VENT"}
    ni["status"] = {k: "Closed" for k in ni["status"]}
    ni["dayOpen"] = {"date": "2026-12-14", "lifts": 20, "slopes": 19}
    for x in data["are"]["lifts"]:
        if x["n"] == "H23 Gondolen":
            x["s"] = "Closed"
    data["are"]["notes"] = {"H23 Gondolen": "Closed due to wind"}
    srv = ts.serve()
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        t = lambda p, s: p.inner_text(s).strip()
        p = page_for(b, "contamines", kvall, data)
        check("liftar som väntas öppna", t(p, "#f-lifts").startswith("16 /") and t(p, "#l-lifts") == "Liftar väntas öppna i morgon", t(p, "#f-lifts") + t(p, "#l-lifts"))
        check("lavinrisk nämns", t(p, "#shuthint") == f"Stängt för lavinrisk enligt senaste rapporten: {namn[0]} och {namn[1]}.", t(p, "#shuthint"))
        check("föreraden säger omdömet", p.is_visible("#foret-sum") and len(t(p, "#foret-sum")) > 5, t(p, "#foret-t2"))
        p.click("#foret-tog")
        check("omdömet på raden döljs när rutan är öppen", not p.is_visible("#foret-sum"))
        p.click("#li-tog")
        p.click("#li-more")
        li = t(p, "#lifts")
        check("noter på svenska", "Avråds för nybörjare och barn under 125" in li and "Går långsamt på grund av vind" in li and "RISQ" not in li.upper(), li[:200])
        p = page_for(b, "contamines", dag, data)
        check("öppen backe visar läget", t(p, "#f-lifts").startswith("0 /") and t(p, "#l-lifts") == "Öppna liftar", t(p, "#l-lifts"))
        p = page_for(b, "niseko", kvall, data)
        check("dagens högsta antal", t(p, "#f-lifts").startswith("20 /") and "som mest mån 14 dec" in t(p, "#l-lifts"), t(p, "#l-lifts"))
        check("inte för bred", p.evaluate("document.documentElement.scrollWidth") <= 390)
        p = page_for(b, "are", dag, data)
        check("gondolen stängd för vind", t(p, "#shuthint") == "Stängt för vind: H23 Gondolen.", t(p, "#shuthint"))
        rader = lambda s: p.locator(f"{s} li:not(.grp):not(.sep):not(.empty)").count()
        check("infällt från början", rader("#slopes") == 0 and rader("#lifts") == 0)
        check("sök och filter syns först när listan öppnas", not p.is_visible("#chips") and not p.is_visible("#sl-q") and not p.is_visible("#sunnote"))
        p.click("#sl-tog")
        check("öppen lista visar områden och filter", p.is_visible("#chips") and p.locator("#slopes .grpbtn").count() == 5 and not p.is_visible("#li-q"))
        p.click("#chips [data-f=b]")
        n = rader("#slopes")
        check("svårighetsfiltret fäller ut", n > 0 and rader("#lifts") == 0, n)
        check("utfällningen sparas inte", p.evaluate("localStorage.getItem('hs-grpopen')") == '["are|sl|*"]')
        p.locator("#slopes .grpbtn[aria-expanded=true]").first.click()
        check("området går att fälla in igen", 0 <= rader("#slopes") < n, rader("#slopes"))
        p.click("#chips [data-f=all]")
        check("”Alla” fäller in", rader("#slopes") == 0, rader("#slopes"))
        check("länk till pistkartan", "skistar" in (p.get_attribute("#maplink", "href") or ""))
        p.click("#sl-only")
        check("”Bara öppna” fäller ut i sin lista", rader("#slopes") > 0 and rader("#lifts") == 0)
        p.fill("#sl-q", "VM")
        n = rader("#slopes")
        p.click("#li-tog")
        check("sökningen gäller bara sin lista", 0 < n < 20 and p.locator("#lifts .grpbtn").count() == 5, n)
        h = t(page_for(b, "are", dt.datetime(2027, 1, 2, 11, 0, tzinfo=ts.SE), data), "#hours")
        check("öppettiderna på en rad", h == "I dag 09:30–15:00. Vissa liftar 08:00–20:00", h)
        check("öppettider med uppehåll skrivs ut", "förlängt i vissa liftar" in t(p, "#hours"), t(p, "#hours"))
        # Raden under nedräkningen: vädret på toppen och solen
        rad0 = lambda o, n, m, mo=12, d=14: t(page_for(b, o, dt.datetime(2026 if mo == 12 else 2027, mo, d, n, 0, tzinfo=ts.SE), data, moln=m), "#cd-tip")
        x = rad0("are", 11, 0).replace("\u00a0", " ")
        check("raden: bara toppens temperatur och vind", re.fullmatch(r"[−+\d]+( till [−+\d]+)?° på toppen, [a-zåäö ]*vind(, regn( längre ner)?)?", x), x)
        x = rad0("klappen", 21, 0)
        check("raden: kvällen före gäller i morgon", x.startswith("I morgon: "), x)
        check("raden: även sista timmen", "på\u00a0toppen" in rad0("klappen", 15, 0))
        check("raden: inte när backen är stängd nästa dag", rad0("tanndalen", 16, 0) == "", rad0("tanndalen", 16, 0))
        src = open(os.path.join(ts.ROOT, "index.html"), encoding="utf-8").read()  # sidans skript är inkapslat: hämta funktionen ur filen
        js = "".join(re.search(rf"^const {f}=.*$", src, re.M).group(0) + "\n" for f in ("NB", "num", "deg", "windWord"))
        js += re.search(r"^const topTip=.*?join\(', '\)\};", src, re.M | re.S).group(0)
        tip = lambda a, b=[]: p.evaluate("([a,b])=>{" + js + "\nreturn topTip(a,b)}", [a, b]).replace("\u00a0", " ")
        h0 = lambda t, w=3, s=0, r=0, c=90: dict(t=t, f=t - 9, w=w, s=s, r=r, c=c)
        for got, want in [(tip([h0(-8), h0(-5.2)]), "−8 till −5° på toppen, svag vind"),
                          (tip([h0(-4, 5, 3), h0(-4, 9, 3)]), "−4° på toppen, frisk vind"),
                          (tip([h0(-0.3, 15, 0, 1), h0(2)], [h0(3, 3, 0, 1)]), "0 till +2° på toppen, hård vind, regn"),
                          (tip([h0(-2), h0(0)], [h0(3, 3, 0, 1)]), "−2 till 0° på toppen, svag vind, regn längre ner")]:
            check("raden: " + want, got == want, got)
        # Sol per område: ingen sol alls sägs en gång under rubriken, annars säger varje område sitt
        rad = lambda: p.locator("#slopes .grpbtn").all_inner_texts()
        p = page_for(b, "are", dag, data, moln=100)
        p.click("#li-tog")
        p.click("#sl-tog")
        check("mulet: ingen sol sägs en gång", t(p, "#sl-nosun") == "Ingen sol väntas resten av dagen." and p.is_visible("#li-nosun") and not any("sol" in x for x in rad()), rad())
        p = page_for(b, "are", dag, data, moln=0)
        p.click("#sl-tog")
        check("klart: varje område säger sitt", not p.is_visible("#sl-nosun") and any("☀ sol i" in x for x in rad()) and all("sol" in x for x in rad()), rad())
        # Nysnö på 7 och 14 dagar (2 jan 2027)
        def nysum(ort, cm, updated="2026-12-14 07:00"):
            d = json.loads(json.dumps(data))
            d[ort]["newSnow"] = cm
            if "snow" in d[ort] and "updated" in d[ort]["snow"]:
                d[ort]["snow"].update(updated=updated, new24=cm.get(updated[:10]))
            p = page_for(b, ort, dag, d)
            return " | ".join(x.replace("\u00a0", " ") for x in p.locator("#nysum span").all_inner_texts()) if p.is_visible("#nysum") else ""
        alla = {f"2026-12-{i:02d}": 2 for i in range(1, 15)}
        for namn2, got, want in [
                ("alla dagar", nysum("niseko", alla), "(7d: 14 cm, | 14d: 28 cm)"),
                ("en dag saknas", nysum("niseko", {k: v for k, v in alla.items() if k != "2026-12-03"}),
                 "(7d: 14 cm, | 14d: 26+ cm)"),
                ("bara åtta dagar, senast i går", nysum("niseko", {k: v for k, v in alla.items() if "2026-12-06" <= k <= "2026-12-13"}, "2026-12-13 07:00"),
                 "(7d: 14 cm, | 14d: 16+ cm)"),
                ("för få dagar", nysum("niseko", {"2026-12-14": 5}), "(7d, 14d: uppgift saknas)"),
                ("nollor visas", nysum("niseko", {k: 0 for k in alla}), "(7d: 0 cm, | 14d: 0 cm)"),
                ("Tänndalen", nysum("tanndalen", {k: i % 2 * 3 for i, k in enumerate(alla)}), "(7d: 12 cm, | 14d: 21 cm)"),
                ("Tänndalen, siffran står kvar", nysum("tanndalen", alla), "(7d, 14d: uppgift saknas)"),
                ("Kläppen, utan mättid", nysum("klappen", {}), "(7d, 14d: uppgift saknas)")]:
            check("nysnö, " + namn2, got == want, got)
        b.close()
    srv.shutdown()
    print("Allt stämmer." if not fails else f"{fails} fel")
    return bool(fails)


if __name__ == "__main__":
    raise SystemExit(main())
