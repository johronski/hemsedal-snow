#!/usr/bin/env python3
"""Sidan med riktig service worker: utan nät, långsamt nät och fel från servern (13 dec 2026).

Kör när sw.js eller laddningen i index.html (avsnitt 11) ändras:
  PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers python3 tests/test_utan_nat.py   (ca 40 s)

Kontrollerar att
  - sidan ritas direkt med förra besökets data.json ur cachen, även när den nya dröjer,
  - raden överst (#fetchbar) säger ”Väntar på nätet”, ”Ingen anslutning” eller ”Kunde inte hämta ny data”
    i varningens färger (klassen off), och ”Senast hämtat …” igen när hämtningen lyckas,
  - inga skriptfel uppstår.
Service workern svarar ur cachen med rubriken X-Fran-Cache: 1. Sidan serveras lokalt med repots
data.json; Open-Meteo och GitHub besvaras med tomma svar (de går förbi service workern).
"""
import http.server
import os
import sys
import threading
import time

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 18767
MODE = {"data": "ok"}   # ok | slow | err


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=ROOT, **k)

    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path.startswith("/data.json"):
            if MODE["data"] == "err":
                self.send_error(500)
                return
            if MODE["data"] == "slow":
                time.sleep(12)
        super().do_GET()


def main():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    fails = []
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            ctx = b.new_context(viewport={"width": 390, "height": 900}, timezone_id="Europe/Stockholm",
                                locale="sv-SE", service_workers="allow")
            ctx.route("https://api.open-meteo.com/**", lambda r, q: r.fulfill(status=503))
            ctx.route("https://api.github.com/**", lambda r, q: r.fulfill(status=503))
            page = ctx.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            url = f"http://127.0.0.1:{PORT}/?ort=trysil"

            def bar():
                return page.evaluate("(f=>[f.textContent,f.classList.contains('off'),"
                                     "!!document.querySelector('#lifts li, #slopes li, .row .sl-open:not(:empty)')])(document.getElementById('fetchbar'))")

            def check(name, want, off):
                text, is_off, lists = bar()
                ok = want in text and is_off == off and lists
                print(("OK  " if ok else "FEL ") + f"{name}: {text!r} off={is_off} listor={lists}")
                if not ok:
                    fails.append(name)

            # 1. Med nät: service workern installeras och sparar data.json
            page.goto(url)
            page.evaluate("navigator.serviceWorker.ready")
            page.reload()
            page.wait_for_function("navigator.serviceWorker.controller!==null")
            page.wait_for_timeout(1500)
            check("med nät", "Senast hämtat", False)

            # 2. Långsamt nät: förra datan direkt, sedan ”Väntar på nätet”, sedan som vanligt
            MODE["data"] = "slow"
            page.reload()
            page.wait_for_timeout(1500)
            check("långsamt nät, direkt", "Senast hämtat", False)
            page.wait_for_timeout(8000)
            check("långsamt nät, efter 8 s", "Väntar på nätet", True)
            page.wait_for_timeout(4500)
            check("långsamt nät, när datan kommit", "Senast hämtat", False)

            # 3. Servern svarar med fel
            MODE["data"] = "err"
            page.reload()
            page.wait_for_timeout(1500)
            check("fel från servern", "Kunde inte hämta ny data", True)

            # 4. Utan nät: sidan och datan ur cachen
            MODE["data"] = "ok"
            ctx.set_offline(True)
            page.reload()
            page.wait_for_timeout(1500)
            check("utan nät", "Ingen anslutning", True)

            # 5. Nätet tillbaka: vanlig rad igen
            ctx.set_offline(False)
            page.reload()
            page.wait_for_timeout(1500)
            check("nätet tillbaka", "Senast hämtat", False)

            for e in errors:
                print("FEL skriptfel:", e)
                fails.append(e)
            b.close()
    finally:
        srv.shutdown()
    print("Utan nät: allt stämmer." if not fails else f"{len(fails)} fel.")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
