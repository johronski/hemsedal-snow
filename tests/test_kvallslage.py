#!/usr/bin/env python3
"""Stängd backe på kvällen och filtren (1 jan 2027).

  PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers python3 tests/test_kvallslage.py   (ca 15 s)

Kontrollerar med påhittad status i fixturen: ”0 / 25” ersätts av liftar som väntas öppna (Les Contamines) eller dagens
högsta antal (Niseko), liftar stängda för vind och lavinrisk nämns, noterna är på svenska, den hopfällda föreraden
säger omdömet, och svårighetsfiltret och ”Bara öppna” fäller ut listorna utan att valet sparas.
Kör vid ändring av faktarutorna, noterna, föreraden eller filtren.
"""
import datetime as dt
import json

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
        p.click("#chips [data-f=b]")
        n = rader("#slopes")
        check("svårighetsfiltret fäller ut", n > 0 and rader("#lifts") == 0, n)
        check("utfällningen sparas inte", p.evaluate("localStorage.getItem('hs-grpopen')") in (None, "[]"))
        p.locator("#slopes .grpbtn[aria-expanded=true]").first.click()
        check("området går att fälla in igen", 0 <= rader("#slopes") < n, rader("#slopes"))
        p.click("#chips [data-f=all]")
        check("”Alla” fäller in", rader("#slopes") == 0, rader("#slopes"))
        check("länk till pistkartan", "skistar" in (p.get_attribute("#maplink", "href") or ""))
        p.click("#only")
        check("”Bara öppna” fäller ut", rader("#slopes") > 0 and rader("#lifts") > 0)
        # Sol per område: ingen sol alls sägs en gång under rubriken, annars säger varje område sitt
        rad = lambda: p.locator("#slopes .grpbtn").all_inner_texts()
        p = page_for(b, "are", dag, data, moln=100)
        check("mulet: ingen sol sägs en gång", t(p, "#sl-nosun") == "Ingen sol väntas resten av dagen." and p.is_visible("#li-nosun") and not any("sol" in x for x in rad()), rad())
        p = page_for(b, "are", dag, data, moln=0)
        check("klart: varje område säger sitt", not p.is_visible("#sl-nosun") and any("☀ sol i" in x for x in rad()) and all("sol" in x for x in rad()), rad())
        b.close()
    srv.shutdown()
    print("Allt stämmer." if not fails else f"{fails} fel")
    return bool(fails)


if __name__ == "__main__":
    raise SystemExit(main())
