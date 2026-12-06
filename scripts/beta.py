#!/usr/bin/env python3
"""Testversionen i /beta/ (6 dec 2026).

    python3 scripts/beta.py make      # index.html -> beta/index.html (ny beta från skarpa sidan)
    python3 scripts/beta.py promote   # beta/index.html -> index.html (publicera betan för alla)

Betan är samma sida med några få skillnader, listade i PAIRS (skarp text, betatext, antal):
den hämtar data och terräng från roten (../), har ingen service worker och inget manifest,
ska inte indexeras och visar en betaremsa. Varje par måste finnas exakt så många gånger som
anges, annars stoppar skriptet utan att skriva något. Efter promote: kör embed_fallback.py.
Workflowen uppdaterar bara rotens reservdata; betan hämtar data.json själv.
"""
import os
import sys

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIVE = os.path.join(root, "index.html")
BETA = os.path.join(root, "beta", "index.html")

BAR = ('<p style="margin:0;padding:8px 16px;background:#7A5A12;color:#fff;font:600 14px system-ui,sans-serif;text-align:center">'
       'BETA: testversion, inte för spridning. <a href="../" style="color:#fff">Till vanliga sidan</a></p>\n')

PAIRS = [
    ('<meta charset="utf-8">\n',
     '<meta charset="utf-8">\n<meta name="robots" content="noindex">\n', 1),
    ('<link rel="manifest" href="manifest.webmanifest">\n', '', 1),
    ('href="icons/', 'href="../icons/', 2),
    ("fetch('data.json',", "fetch('../data.json',", 1),
    ("terrain:'terrain", "terrain:'../terrain", 5),
    ("if('serviceWorker' in navigator)navigator.serviceWorker.register('sw.js').catch(()=>{});",
     "// Betan registrerar ingen service worker, och sw.js i roten går förbi /beta/.", 1),
    ('<p class="fetchbar" id="fetchbar" hidden></p>',
     BAR + '<p class="fetchbar" id="fetchbar" hidden></p>', 1),
]


def convert(text, to_beta):
    for live, beta, n in PAIRS:
        a, b = (live, beta) if to_beta else (beta, live)
        if not a:
            continue
        found = text.count(a)
        if found != n:
            sys.exit(f"Stoppat: {a[:60]!r} finns {found} gånger, väntade {n}.")
        text = text.replace(a, b)
    if not to_beta:
        # Det borttagna manifestet läggs tillbaka efter apple-touch-ikonens rad
        anchor = '<link rel="icon" href="icons/favicon-32.png"'
        if text.count(anchor) != 1:
            sys.exit("Stoppat: hittar inte ikonraden för manifestet.")
        text = text.replace(anchor, '<link rel="manifest" href="manifest.webmanifest">\n' + anchor)
    return text


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "make":
        src, dst, to_beta = LIVE, BETA, True
    elif cmd == "promote":
        src, dst, to_beta = BETA, LIVE, False
    else:
        sys.exit(__doc__)
    with open(src, encoding="utf-8") as f:
        text = convert(f.read(), to_beta)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"Skrev {os.path.relpath(dst, root)}")


if __name__ == "__main__":
    main()
