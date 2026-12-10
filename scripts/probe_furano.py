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


if __name__ == "__main__":
    sys.exit(main())
