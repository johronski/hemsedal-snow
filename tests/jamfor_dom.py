#!/usr/bin/env python3
"""DOM-jämförelse mellan två versioner av sidan (12 dec 2026), för större omskrivningar utan avsedd ändring.

Checkar ut jämförelseversionen (standard origin/main) i en tillfällig git worktree, kör båda i Chromium med samma
fasta klocka, fixtur och påhittade Open-Meteo/GitHub som test_sidan.py, och jämför hela DOM:en (body.innerHTML utan
script-taggar, utan versionsraden och tomrader) och titeln: alla orter × tre tider × 390 och 1280 px, plus två
ortbyten utan omladdning. Skriptfel räknas som skillnad.

  python3 tests/jamfor_dom.py               den här arbetskatalogen mot origin/main
  python3 tests/jamfor_dom.py <ref>         mot en annan commit eller gren
  PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers i Claude-sessionerna

Exit 1 vid skillnad, med de första tecknen där versionerna skiljer sig. Kräver Playwright med Chromium.
"""
import functools
import http.server
import json
import os
import re
import subprocess
import sys
import tempfile
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_sidan as T  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

SWITCHES = [("hemsedal", "dag", 390, ["are", "niseko", "tanndalen", "hemsedal"]),
            ("furano", "natt", 1280, ["contamines", "klappen", "trysil"])]


def serve(root, port):
    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    s = http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Q, directory=root))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def dom(browser, port, ort, when, width, fixture, switch=None):
    now = T.TIMES[when]
    ctx = browser.new_context(viewport={"width": width, "height": 900}, timezone_id="Europe/Stockholm",
                              locale="sv-SE", service_workers="block")
    page, errs = ctx.new_page(), []
    page.on("pageerror", lambda e: errs.append(str(e)))

    def om(route, request):
        route.fulfill(status=200, content_type="application/json", body=json.dumps(T.meteo(request.url, now)))
    page.route("https://api.open-meteo.com/**", om)
    page.route("https://api.github.com/**", lambda route, request: route.fulfill(
        status=200, content_type="application/json", body='{"workflow_runs":[{"updated_at":"2026-12-12T14:41:00Z"}]}'))
    page.route(f"http://127.0.0.1:{port}/data.json*", lambda route, request: route.fulfill(
        status=200, content_type="application/json", body=fixture))
    page.clock.set_fixed_time(now)
    page.goto(f"http://127.0.0.1:{port}/index.html?ort={ort}")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)
    for o in switch or []:
        page.click(f'#ort [data-o="{o}"]')
        page.wait_for_timeout(250)
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)
    h = page.evaluate("(()=>{const b=document.body.cloneNode(true);b.querySelectorAll('script').forEach(s=>s.remove());"
                      "return b.innerHTML+'|'+document.title})()")
    ctx.close()
    return re.sub(r"\n\s*\n", "\n", re.sub(r"Sidans version:[^<]*", "", h)), errs


def main():
    ref = next((a for a in sys.argv[1:] if not a.startswith("-")), "origin/main")
    other = tempfile.mkdtemp(prefix="jamfor-")
    subprocess.run(["git", "-C", T.ROOT, "worktree", "add", "-q", "--detach", other, ref], check=True)
    with open(T.FIXTURE, encoding="utf-8") as f:
        fixture = f.read()
    sa, sb = serve(other, 18781), serve(T.ROOT, 18782)
    cases = [(o, w, wd, None) for o in T.orter() for w in T.TIMES for wd in (390, 1280)] + SWITCHES
    diff = 0
    try:
        with sync_playwright() as p:
            br = p.chromium.launch()
            for o, w, wd, sw in cases:
                a, ea = dom(br, 18781, o, w, wd, fixture, sw)
                b, eb = dom(br, 18782, o, w, wd, fixture, sw)
                if a != b or ea or eb:
                    diff += 1
                    print(f"SKILLNAD {o} {w} {wd}{' ortbyten ' + '→'.join(sw) if sw else ''}", ea or "", eb or "")
                    i = next((k for k in range(min(len(a), len(b))) if a[k] != b[k]), min(len(a), len(b)))
                    print(f"  {ref}: …{a[max(0, i - 80):i + 120]}…\n  här: …{b[max(0, i - 80):i + 120]}…")
            br.close()
    finally:
        sa.shutdown()
        sb.shutdown()
        subprocess.run(["git", "-C", T.ROOT, "worktree", "remove", "--force", other], check=False)
    print(f"{len(cases)} fall jämförda mot {ref}, {diff} med skillnad.")
    return 1 if diff else 0


if __name__ == "__main__":
    sys.exit(main())
