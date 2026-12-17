#!/usr/bin/env python3
"""Hur var föret? (17 dec 2026): rutan där vännerna svarar och delar i sin WhatsApp-grupp.

Prövar när raden visas, valen, meddelandet som öppnas i WhatsApp (wa.me, påhittat svar), kopiering, flera svar, ändring,
att svaren finns kvar efter omladdning, områden per ort och bredden. Att WhatsApp öppnas rätt i en riktig telefon (Safari,
Chrome och den installerade appen) prövas inte här. Kör när rutan (#sv) eller renderDay() ändras (ca 25 s).

  PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers python3 tests/test_foretsvar.py [mapp för skärmdumpar]
"""
import datetime as dt
import json
import os
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_sidan as T  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

def main():
    fel, bilder = [], sys.argv[1] if len(sys.argv) > 1 else None

    def ok(villkor, text):
        if not villkor:
            fel.append(text)
            print("FEL", text)

    with open(T.FIXTURE, encoding="utf-8") as f:
        fixture = f.read()
    srv, delat = T.serve(), []

    try:
        with sync_playwright() as p:
            b = p.chromium.launch()

            def öppna(ort, now, width=390, mörkt=False):
                ctx = b.new_context(viewport={"width": width, "height": 844}, timezone_id="Europe/Stockholm", locale="sv-SE",
                                    service_workers="block", has_touch=True, color_scheme="dark" if mörkt else "light")
                g = ctx.new_page()
                g.on("pageerror", lambda e: ok(False, f"{ort} {now:%d %H:%M}: skriptfel {e}"))
                g.route("https://api.open-meteo.com/**", lambda route, request: route.fulfill(
                    status=200, content_type="application/json", body=json.dumps(T.meteo(request.url, now))))
                g.route("https://api.github.com/**", lambda route, request: route.abort())
                ctx.route("https://wa.me/**", lambda route, request: (delat.append(urllib.parse.parse_qs(
                    urllib.parse.urlsplit(request.url).query)["text"][0]), route.fulfill(status=200, body="wa")))
                g.route("**/data.json*", lambda route, request: route.fulfill(status=200, content_type="application/json", body=fixture))
                g.clock.set_fixed_time(now)
                g.goto(f"http://127.0.0.1:{T.PORT}/index.html?ort={ort}")
                g.wait_for_load_state("networkidle")
                g.wait_for_timeout(300)
                return g

            def rad(g):
                return g.inner_text("#sv-tog") if g.is_visible("#sv") else None

            def tid(d, h, m=0):
                return dt.datetime(2026, 12, d, h, m, tzinfo=T.SE)

            # När raden visas: från kl. 11, även på kvällen när föret redan gäller i morgon, aldrig för kommande eller stängda dagar
            for ort, now, dag, vantat in (("trysil", tid(14, 10, 30), None, None), ("trysil", tid(14, 11), None, "i dag"),
                                          ("trysil", tid(14, 21), None, "i dag"), ("trysil", tid(14, 21), 3, "i går"),
                                          ("trysil", tid(14, 11), 6, None), ("trysil", tid(14, 10), 2, "lör 12 dec"),
                                          ("tanndalen", tid(15, 12), None, None)):
                g = öppna(ort, now)
                if dag:
                    g.click(f"#dgr button:nth-child({dag})")
                    g.wait_for_timeout(150)
                s = rad(g)
                ok((s is None) if vantat is None else (s is not None and vantat in s), f"{ort} {now:%d %H:%M} dag {dag}: raden är {s!r}, väntade {vantat!r}")
                g.context.close()

            g = öppna("trysil", tid(14, 14))
            g.click("#sv-tog")
            ok(not g.is_visible("#sv-mer") and not g.is_visible("#sv-avbryt"), "steg 2 ska visas först när ett före är valt")
            g.click("#sv-fore [data-v=annat]")
            g.click("#sv-send")
            ok("Skriv några ord" in g.inner_text("#sv-st") and not delat, "Annat utan text delades")
            g.fill("#sv-txt", "kornigt & <b>halt</b>")
            g.click("#sv-fore [data-v=hart]")
            g.click("#sv-omr [data-v=Skihytta]")
            g.click("#sv-omr [data-v=Høgegga]")
            g.click("#sv-hojd [data-v=toppen]")
            g.click("#sv-tid [data-v=fm]")
            ok(g.locator("#sv-omr [aria-pressed=true]").count() == 1, "högst ett område per svar")
            ok(g.locator("#sv-tid .chip").count() == 3, "Kväll ska bara finnas dagar med kvällsåkning")

            def bild(namn):
                if bilder:
                    g.evaluate("scrollTo(0,document.querySelector('#sv').getBoundingClientRect().top+scrollY-60)")
                    g.screenshot(path=os.path.join(bilder, f"svar-{namn}.png"))

            bild("1")
            g.click("#sv-send")
            g.wait_for_timeout(500)
            ok(len(delat) == 1 and g.is_visible("#sv-tack") and not g.is_visible("#sv-form"), f"WhatsApp öppnades {len(delat)} gånger")
            m = delat[-1]
            ok(m.startswith("⛷️ Trysil mån 14 dec\nHøgegga, toppen, förmiddag: hårt packat, kornigt & <b>halt</b>\nSidans gissning, toppen (1100 m): ")
               and "dalen (" not in m and "i går" not in m and m.endswith("?ort=trysil"), f"fel meddelande: {m}")
            # Ett ställe till: ett eget meddelande
            g.click("#sv-ny")
            ok(not g.is_visible("#sv-mer") and g.is_visible("#sv-avbryt"), "ett nytt svar ska börja tomt och gå att avbryta")
            g.click("#sv-fore [data-v=bra]")
            g.click("#sv-hojd [data-v=dalen]")
            g.click("#sv-send")
            g.wait_for_timeout(500)
            m = delat[-1]
            print(m)
            ok(len(delat) == 2 and "\nDalen: fint vinterföre\nSidans gissning, dalen (416 m): " in m and "Høgegga" not in m, "det andra svaret ska vara ett eget meddelande")
            bild("2")
            g.reload()
            g.wait_for_timeout(600)
            ok("Ditt svar" in rad(g), "svaret glömdes efter omladdning")
            g.click("#sv-tog")
            g.click("#sv-klar")
            ok(not g.is_visible("#sv-box") and "Ditt svar" in rad(g), "Klar ska dölja rutan men lämna raden")
            g.click("#sv-tog")
            # Ändra senaste svaret ersätter det i listan. Avbryt lämnar det orört. Kopiera i stället för WhatsApp
            g.click("#sv-edit")
            g.click("#sv-fore [data-v=nysno]")
            g.click("#sv-avbryt")
            ok("nysnö" not in g.inner_text("#sv-sum"), "Avbryt ändrade svaret")
            g.click("#sv-edit")
            g.click("#sv-fore [data-v=nysno]")
            g.evaluate("()=>{navigator.clipboard.writeText=async t=>{window.kop=t}}")
            g.click("#sv-kop")
            g.wait_for_timeout(200)
            ok("Dalen: nysnö, fint vinterföre" in g.evaluate("window.kop") and "kopierad" in g.inner_text("#sv-kt") and len(delat) == 2, "kopieringen")
            ok(g.inner_text("#sv-sum").count("\n") == 1, "ett ändrat svar ska ersätta det gamla")
            g.click("#sv-edit")
            g.evaluate("()=>{navigator.clipboard.writeText=async()=>{throw 1}}")
            g.click("#sv-kop")
            g.wait_for_timeout(200)
            ok("Sidans gissning" in g.inner_text("#sv-sum"), "går det inte att kopiera ska texten visas")
            g.click("#sv-klar")
            g.click("#dgr button:nth-child(3)")
            g.wait_for_timeout(150)
            ok("i går" in rad(g) and not g.is_visible("#sv-box"), "en annan dag ska börja tom")
            for ort, antal in (("are", 5), ("niseko", 4), ("furano", 2), ("hemsedal", 0)):
                g.click(f"#ort [data-o={ort}]")
                g.wait_for_timeout(400)
                g.click("#dgr button:nth-child(4)")
                g.wait_for_timeout(150)
                if not g.is_visible("#sv"):
                    g.click("#dgr button:nth-child(3)")
                    g.wait_for_timeout(150)
                if not g.is_visible("#sv"):
                    ok(False, f"{ort}: raden syns inte")
                    continue
                ok("Åkte du här" in rad(g), f"{ort}: svaret följde med vid ortbyte")
                g.click("#sv-tog")
                g.click("#sv-fore [data-v=bra]")
                ok(g.locator("#sv-omr .chip").count() == antal, f"{ort}: {g.locator('#sv-omr .chip').count()} områden, väntade {antal}")
                ok(g.evaluate("document.documentElement.scrollWidth") <= 390, f"{ort}: för bred")
            g.context.close()
            for w, mörkt in ((360, False), (390, True), (1280, False)):
                g = öppna("hemsedal", tid(14, 14), w, mörkt)
                g.click("#sv-tog")
                g.click("#sv-fore [data-v=annat]")
                ok(g.evaluate("document.documentElement.scrollWidth") <= w, f"för bred vid {w}")
                if bilder:
                    g.evaluate("scrollTo(0,document.querySelector('#foret').getBoundingClientRect().top+scrollY-10)")
                    g.screenshot(path=os.path.join(bilder, f"svar-{w}.png"))
                if w == 390:  # fre 11 dec: kvällsåkning i Hemsedal
                    g.click("#dgr button:nth-child(1)")
                    g.click("#sv-tog")
                    g.click("#sv-fore [data-v=bra]")
                    ok(g.is_visible("#sv-tid [data-v=kvall]"), "Kväll saknas en dag med kvällsåkning")
                g.context.close()
            b.close()
    finally:
        srv.shutdown()
    print("Företsvar: allt stämmer." if not fel else f"{len(fel)} fel.")
    return 1 if fel else 0


if __name__ == "__main__":
    sys.exit(main())
