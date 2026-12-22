#!/usr/bin/env python3
"""Besöksstatistiken (GoatCounter): vad som räknas och att sidan klarar sig utan den (22 dec 2026).

Kör när raknaBesok() eller setOrt() i index.html ändras:
  PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers python3 tests/test_besok.py   (ca 10 s)

Repots filer serveras under den publika adressen inne i webbläsaren, och navigator.sendBeacon byts ut,
så inget skickas till GoatCounter på riktigt.
"""
import mimetypes
import os
import sys
import urllib.parse

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = "https://johronski.github.io/hemsedal-snow/"
GREN = "https://raw.githack.com/johronski/hemsedal-snow/gren/"
SPY = """window.skickat=[];
navigator.sendBeacon=u=>{window.skickat.push(u);if(%s)throw new Error('blockerad');return true};
if(!%s)Object.defineProperty(navigator,'webdriver',{get:()=>false});
window.dold=false;Object.defineProperty(document,'hidden',{get:()=>window.dold});
window.uppkopplad=%s;Object.defineProperty(navigator,'onLine',{get:()=>window.uppkopplad});"""


def serve(route, request):
    """Filen i repot som adressen motsvarar (sista delen av sökvägen, plus icons/)."""
    path = urllib.parse.urlsplit(request.url).path
    name = path.split("/hemsedal-snow/", 1)[1].removeprefix("gren/") or "index.html"
    file = os.path.join(ROOT, name)
    if not os.path.isfile(file):
        return route.fulfill(status=404)
    route.fulfill(status=200, content_type=mimetypes.guess_type(file)[0] or "application/json",
                  body=open(file, "rb").read())


def main():
    fails = []
    with sync_playwright() as p:
        b = p.chromium.launch()

        def open_page(url, throws=False, robot=False, online=True):
            js = [str(x).lower() for x in (throws, robot, online)]
            ctx = b.new_context(viewport={"width": 390, "height": 900}, service_workers="block")
            ctx.add_init_script(SPY % tuple(js))
            ctx.route("**/*", lambda r, q: r.abort())
            ctx.route(PUB + "**", serve)
            ctx.route(GREN + "**", serve)
            page = ctx.new_page()
            page.on("pageerror", lambda e: fails.append(f"skriptfel: {e}"))
            page.clock.install()
            page.goto(url)
            page.wait_for_function("!document.documentElement.classList.contains('laddar')")
            return page

        def check(name, page, want):
            got = [urllib.parse.parse_qs(urllib.parse.urlsplit(u).query)["p"][0]
                   for u in page.evaluate("window.skickat")]
            print(("OK  " if got == want else "FEL ") + f"{name}: {got}")
            if got != want:
                fails.append(name)

        def switch(page, ort):
            page.click(f"#ort [data-o={ort}]")

        def reopen(page, hours):
            page.evaluate("window.dold=true;document.dispatchEvent(new Event('visibilitychange'))")
            page.clock.fast_forward(int(hours * 3600 * 1000))
            page.evaluate("window.dold=false;document.dispatchEvent(new Event('visibilitychange'))")

        page = open_page(PUB + "?ort=trysil")
        check("öppnar Trysil", page, ["/alla", "/trysil"])
        url = page.evaluate("window.skickat[1]")
        if url != "https://johronski.goatcounter.com/count?p=%2Ftrysil&t=Trysil":
            fails.append(f"fel adress: {url}")
        switch(page, "niseko")
        check("byter till Niseko", page, ["/alla", "/trysil", "/niseko"])
        switch(page, "trysil")
        page.locator(".grpbtn:visible").first.click()
        check("tillbaka och ett klick i listan", page, ["/alla", "/trysil", "/niseko"])
        reopen(page, 1)
        check("öppnar appen igen efter 1 h", page, ["/alla", "/trysil", "/niseko"])
        reopen(page, 9)
        check("öppnar appen igen efter 9 h", page, ["/alla", "/trysil", "/niseko", "/alla", "/trysil"])

        page = open_page(PUB + "?ort=are", throws=True)
        switch(page, "furano")
        check("blockerat: sidan byter ort ändå", page, ["/alla", "/are", "/furano"])
        if page.title() != "Snö- och solläget: Furano":
            fails.append("blockerat: ortbytet fungerade inte")

        page = open_page(PUB, online=False)
        check("utan nät", page, [])
        page.evaluate("window.uppkopplad=true")
        reopen(page, 0.1)
        check("nätet tillbaka när appen öppnas igen", page, ["/alla", "/hemsedal"])

        page = open_page(PUB + "?ort=are&rakna=nej")
        check("?rakna=nej", page, [])
        if page.url != PUB + "?ort=are":
            fails.append(f"valet ligger kvar i adressen: {page.url}")
        if "räknas inte" not in page.inner_text("#besokrad"):
            fails.append("sidfoten säger inte att räkningen är av")
        page.goto(PUB)
        check("avstängt även nästa gång", page, [])
        page.goto(PUB + "?rakna=ja")
        check("?rakna=ja slår på igen", page, ["/alla", "/are"])
        if "GoatCounter" not in page.inner_text("#besokrad"):
            fails.append("sidfoten säger inte att besök räknas igen")

        check("testlänken", open_page(GREN + "index.html?ort=are"), [])
        check("automatisk webbläsare", open_page(PUB, robot=True), [])
        b.close()
    for f in fails:
        print("FEL", f)
    print("Besöksstatistiken: allt stämmer." if not fails else f"{len(fails)} fel.")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
