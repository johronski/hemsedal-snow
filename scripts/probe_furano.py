"""Tillfällig sond (gren probe-furano, 10 dec 2026): hur ser Furanos statuskällor ut från GitHubs maskiner?

Skriver bara ut. Committar ingenting. Grenen tas bort efteråt.
1. furapuri.com/ski/ (Prince Hotels Snow Report): status, rubriker, skript och adresser i sidan.
2. Skripten som sidan laddar från samma värd: adresser som ser ut som dataanrop.
3. Dataanropen som hittas: första delen av svaret.
4. Prince Hotels egna sidor: släpps vi förbi robotskyddet (Incapsula)?
"""
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

UA = "hemsedal-snow/1.0 (+github.com/johronski/hemsedal-snow)"


def fetch(url, n=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            body = r.read().decode("utf-8", "replace")
            print(f"\n=== {url}\nHTTP {r.status}, slutadress {r.geturl()}, {len(body)} tecken")
            for h in ("Content-Type", "Server", "X-Iinfo", "X-CDN", "Set-Cookie", "Access-Control-Allow-Origin"):
                if r.headers.get(h):
                    print(f"  {h}: {r.headers.get(h)[:200]}")
            return body
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        print(f"\n=== {url}\nHTTP-fel {e.code}, {len(body)} tecken")
        print("  " + body[:400].replace("\n", " "))
    except Exception as e:  # noqa: BLE001
        print(f"\n=== {url}\nFel: {e!r}")
    return None


DATA_RE = re.compile(r"""["'`]((?:https?:)?//[^"'`\s]+|/[^"'`\s]*(?:api|json|php|ajax|data|status|lift|snow)[^"'`\s]*)["'`]""", re.I)


def urls_in(text, base):
    out = []
    for m in DATA_RE.finditer(text):
        u = m.group(1)
        if any(u.endswith(x) for x in (".png", ".jpg", ".svg", ".gif", ".css", ".woff", ".woff2", ".ico")):
            continue
        out.append(urllib.parse.urljoin(base, u))
    return list(dict.fromkeys(out))


def main():
    base = "https://furapuri.com/ski/"
    html = fetch(base)
    data_urls = []
    if html:
        print("\n--- Början av sidan (2000 tecken)")
        print(html[:2000])
        scripts = re.findall(r"<script[^>]*src=[\"']([^\"']+)", html, re.I)
        print("\n--- Skript i sidan:", *scripts, sep="\n  ")
        inline = re.findall(r"<script(?![^>]*src)[^>]*>(.*?)</script>", html, re.I | re.S)
        for i, s in enumerate(inline):
            s = s.strip()
            if s:
                print(f"\n--- Inline-skript {i} ({len(s)} tecken), början:\n{s[:1500]}")
        print("\n--- Adresser i sidan:", *urls_in(html, base), sep="\n  ")
        data_urls += urls_in("\n".join(inline), base)
        for src in scripts:
            u = urllib.parse.urljoin(base, src)
            if urllib.parse.urlparse(u).netloc != "furapuri.com":
                continue
            js = fetch(u)
            if js:
                found = urls_in(js, base)
                print("  Adresser i skriptet:", *found, sep="\n    ")
                data_urls += found
                for m in re.finditer(r"(fetch|axios\.\w+|\$\.(?:ajax|get|getJSON)|\$http\.\w+|XMLHttpRequest)", js):
                    print("  Anrop:", js[max(0, m.start() - 150):m.start() + 250].replace("\n", " "))
    seen = set()
    for u in data_urls:
        p = urllib.parse.urlparse(u)
        if p.netloc != "furapuri.com" or u in seen or p.path.endswith((".js", ".html")) or p.path in ("", "/", "/ski/"):
            continue
        seen.add(u)
        if len(seen) > 12:
            break
        body = fetch(u)
        if body:
            print(body[:1500])

    for u in ("https://www.princehotels.co.jp/ski/furano/winter/coursemap/?tab=lift",
              "https://www.princehotels.com/en/ski/furano/"):
        body = fetch(u)
        if body:
            low = body.lower()
            print("  Incapsula/robotskydd:", "incapsula" in low or "_incapsula_resource" in low)
            print("  Innehåller 'リフト' / 'lift':", "リフト" in body, "lift" in low)
            print("  Början:", body[:600].replace("\n", " "))
    return 0


def round2():
    """Andra körningen: datafilen som Furapuri läser, resten av sidans skript och Prince Hotels liftdel."""
    html = fetch("https://furapuri.com/ski/") or ""
    inline = re.findall(r"<script(?![^>]*src)[^>]*>(.*?)</script>", html, re.I | re.S)
    if len(inline) > 1:
        print("\n--- Inline-skript 1, resten:\n" + inline[1][1500:4000])
    body = fetch("https://furapuri.com/ski/data.json")
    if body:
        print("\n--- data.json, hela (högst 20000 tecken):\n" + body[:20000])
    jp = fetch("https://www.princehotels.co.jp/ski/furano/winter/coursemap/?tab=lift")
    if jp:
        txt = re.sub(r"<script.*?</script>|<style.*?</style>", " ", jp, flags=re.S | re.I)
        txt = re.sub(r"<[^>]+>", "\n", txt)
        txt = "\n".join(l.strip() for l in txt.splitlines() if l.strip())
        i = txt.find("積雪")
        print("\n--- Prince Hotels som text, från första 積雪 (6000 tecken):\n" + txt[max(0, i - 300):i + 6000])
        for m in re.finditer(r"(?:src|href)=[\"']([^\"']*(?:json|api|ajax|status|lift)[^\"']*)", jp, re.I):
            print("  Adress i Prince-sidan:", m.group(1))


def round3():
    """Tredje körningen: robots.txt, Prince Hotels rader (råa HTML:en kring en nedfart och en lift) och alla namn."""
    for u in ("https://furapuri.com/robots.txt", "https://www.princehotels.co.jp/robots.txt"):
        b = fetch(u)
        if b:
            print(b[:1500])
    jp = fetch("https://www.princehotels.co.jp/ski/furano/winter/coursemap/?tab=lift") or ""
    for key in ("D1コース", "富良野ロープウェー", "コース\n5", "滑走可否"):
        i = jp.find(key.split("\n")[0])
        print(f"\n--- Rå HTML kring '{key}' ({i}):\n" + jp[max(0, i - 1500):i + 1500])
    txt = re.sub(r"<script.*?</script>|<style.*?</style>", " ", jp, flags=re.S | re.I)
    for m in re.finditer(r"<img[^>]+(?:alt|src)=[\"'][^\"']*[\"'][^>]*>", txt):
        s = m.group(0)
        if any(k in s for k in ("滑走", "運行", "status", "icon", "open", "close", "maru", "batsu")):
            print("  img:", s[:200])
    names = re.findall(r">\s*([A-Z]{1,2}\d?(?:-\d)?コース|[^<>]{2,30}(?:リフト|ゴンドラ|ロープウェー|エスカレーター))\s*<", jp)
    print("\n--- Namn:", *dict.fromkeys(names), sep="\n  ")


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "3":
    round3()
    sys.exit(0)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "2":
    round2()
    sys.exit(0)


if __name__ == "__main__":
    sys.exit(main())
