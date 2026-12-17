#!/usr/bin/env python3
"""Hur var föret? (17 dec 2026): rutan på sidan och mottagaren docs/foretsvar/Kod.gs.

Sidan: när raden visas, svar med påhittad mottagare (lyckat, nej, utan nät), meddelandet till WhatsApp och att svaret
finns kvar efter omladdning. Mottagaren: körs i Node med ett påhittat kalkylark (granskning, formler, dubbletter, taket).
Det som INTE prövas här är Googles riktiga svar till en mobil webbläsare: prova det på telefon (docs/foretsvar/README.md).
Kör när rutan (#sv), renderDay() eller Kod.gs ändras (ca 20 s).

  PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers python3 tests/test_foretsvar.py [mapp för skärmdumpar]
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_sidan as T  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

URL = "https://script.google.com/macros/s/prov/exec"
NODE = r"""
const fs=require('fs');let rader=[];
const ark={getLastRow:()=>rader.length,getMaxRows:()=>1000,insertRowsAfter(){},setFrozenRows(){},
  getRange:(r,k,n=1,b=1)=>({getValues:()=>rader.slice(r-1,r-1+n).map(x=>x.slice(k-1,k-1+b)),setNumberFormat(){return this},setFontWeight(){return this},
    setValues(v){v.forEach((x,i)=>{rader[r-1+i]=x});return this}})};
let finns=false;
global.SpreadsheetApp={getActiveSpreadsheet:()=>({getSheetByName:()=>finns?ark:null,insertSheet:()=>{finns=true;return ark}})};
global.LockService={getScriptLock:()=>({waitLock(){},releaseLock(){}})};
global.ContentService={MimeType:{JSON:1},createTextOutput:t=>({setMimeType:()=>JSON.parse(t)})};global.Logger={log(){}};
(0,eval)(fs.readFileSync(process.argv[1],'utf8'));
const nu=new Date(),dag=n=>new Date(nu-n*864e5).toISOString().slice(0,10);
const bas={id:'abcdef123456',ort:'trysil',dag:dag(0),fore:['hart','isigt'],var:['uppe'],text:'',uppe:'Hårt',nere:'',version:'v'};
const post=o=>doPost({postData:{contents:typeof o==='string'?o:JSON.stringify({...bas,...o})}});
const ut={ok:post({}),antal1:rader.length,andrat:post({fore:['bra']}),antal2:rader.length,fore:rader[1][4],
  formel:post({id:'formel-0001',text:'=HYPERLINK("x")'}),cell:rader[2][6],
  nej:[post({ort:'oslo'}),post({fore:[]}),post({fore:['x']}),post({var:['x']}),post({id:'x'}),post({dag:dag(9)}),post({dag:'2026'}),post('skräp'),post('null')].map(x=>x.ok),
  antal3:rader.length,get:doGet()};
for(let i=0;i<120;i++)ut.sist=post({id:'mycket-'+String(i).padStart(4,'0')});
ut.antal4=rader.length;ut.andraFullt=post({}).ok;console.log(JSON.stringify(ut));
"""


def main():
    fel, bilder = [], sys.argv[1] if len(sys.argv) > 1 else None

    def ok(villkor, text):
        if not villkor:
            fel.append(text)
            print("FEL", text)

    r = subprocess.run(["node", "-e", NODE, os.path.join(T.ROOT, "docs", "foretsvar", "Kod.gs")], capture_output=True, text=True)
    ok(r.returncode == 0, "Kod.gs: " + r.stderr[-400:])
    if r.returncode == 0:
        u = json.loads(r.stdout)
        ok(u["ok"]["ok"] and u["antal1"] == 2, "Kod.gs: första svaret sparades inte")
        ok(u["andrat"]["ok"] and u["antal2"] == 2 and u["fore"] == "bra", "Kod.gs: ett ändrat svar ska skriva över raden")
        ok(u["cell"].startswith("'="), "Kod.gs: en formel stoppades inte")
        ok(not any(u["nej"]) and u["antal3"] == 3, f"Kod.gs: skräp togs emot {u['nej']}")
        ok(u["sist"] == {"ok": False, "fel": "fullt"} and u["antal4"] == 101 and u["andraFullt"], "Kod.gs: taket per dygn")

    with open(T.FIXTURE, encoding="utf-8") as f:
        fixture = f.read()
    with open(os.path.join(T.ROOT, "index.html"), encoding="utf-8") as f:
        sida, n = re.subn(r"const SVAR_URL='[^']*'", f"const SVAR_URL='{URL}'", f.read())
    ok(n == 1, "SVAR_URL hittades inte i index.html")
    srv, läge, fått = T.serve(), {"svar": "ok"}, []

    def mottagare(route, request):
        fått.append((request.headers, json.loads(request.post_data)))
        if läge["svar"] == "nät":
            route.abort()
        else:
            route.fulfill(status=200, content_type="application/json", headers={"Access-Control-Allow-Origin": "*"},
                          body=json.dumps({"ok": True} if läge["svar"] == "ok" else {"ok": False, "fel": läge["svar"]}))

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
                g.route(URL, mottagare)
                g.route("**/data.json*", lambda route, request: route.fulfill(status=200, content_type="application/json", body=fixture))
                g.route("**/index.html*", lambda route, request: route.fulfill(status=200, content_type="text/html", body=sida))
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
            g.click("#sv-send")
            ok("Välj minst ett" in g.inner_text("#sv-st") and not fått, "tomt svar skickades")
            g.click("#sv-fore [data-v=annat]")
            g.click("#sv-send")
            ok("Skriv några ord" in g.inner_text("#sv-st") and not fått, "Annat utan text skickades")
            g.fill("#sv-txt", "kornigt & <b>halt</b>")
            g.click("#sv-fore [data-v=hart]")
            g.click("#sv-var [data-v=uppe]")
            if bilder:
                g.locator("#foret").scroll_into_view_if_needed()
                g.evaluate("scrollTo(0,document.querySelector('#foret').getBoundingClientRect().top+scrollY-10)")
                g.screenshot(path=os.path.join(bilder, "svar-1.png"))
            läge["svar"] = "nät"
            g.click("#sv-send")
            g.wait_for_timeout(200)
            ok("gick inte att skicka" in g.inner_text("#sv-st") and g.is_visible("#sv-form"), "utan nät: inget besked")
            g.reload()
            g.wait_for_timeout(600)
            g.click("#sv-tog")
            ok(g.input_value("#sv-txt") == "kornigt & <b>halt</b>" and g.get_attribute("#sv-fore [data-v=hart]", "aria-pressed") == "true",
               "utan nät: svaret fanns inte kvar efter omladdning")
            läge["svar"] = "fullt"
            g.click("#sv-send")
            g.wait_for_timeout(200)
            ok("ovanligt många" in g.inner_text("#sv-st"), "fullt: fel besked")
            läge["svar"] = "ok"
            g.click("#sv-send")
            g.wait_for_timeout(300)
            ok(g.is_visible("#sv-tack") and not g.is_visible("#sv-form"), "Tack visades inte")
            h, d = fått[-1]
            ok(h.get("content-type", "").startswith("text/plain") and "cookie" not in h, "fel huvuden: webbläsaren frågar då om lov först")
            ok({x[1]["id"] for x in fått} == {d["id"]} and re.fullmatch(r"[0-9a-f]{24}", d["id"]), "samma svar ska ha samma id i varje försök")
            ok((d["ort"], d["dag"], d["fore"], d["var"], d["text"]) == ("trysil", "2026-12-14", ["annat", "hart"], ["uppe"], "kornigt & <b>halt</b>"), f"fel svar: {d}")
            ok(d["uppe"] and "i går" not in d["uppe"], f"gissningen saknas eller har relativ dag: {d['uppe']!r}")
            url = urllib.parse.urlsplit(g.get_attribute("#sv-wa", "href"))
            msg = urllib.parse.parse_qs(url.query)["text"][0]
            print(msg)
            ok(url.netloc == "wa.me" and msg.startswith("⛷️ Trysil mån 14 dec, uppe: hårt, kornigt & <b>halt</b>\nSidans gissning: ")
               and msg.endswith("?ort=trysil"), "fel meddelande")
            if bilder:
                g.evaluate("scrollTo(0,document.querySelector('#foret').getBoundingClientRect().top+scrollY-10)")
                g.screenshot(path=os.path.join(bilder, "svar-2.png"))
            g.reload()
            g.wait_for_timeout(600)
            ok("Tack" in rad(g), "svaret glömdes efter omladdning")
            g.click("#sv-tog")
            g.click("#sv-edit")
            ok(g.is_visible("#sv-form"), "Ändra svaret öppnade inte frågan")
            g.click("#dgr button:nth-child(3)")
            g.wait_for_timeout(150)
            ok("i går" in rad(g) and not g.is_visible("#sv-box"), "en annan dag ska börja tom")
            g.click("#ort [data-o=are]")
            g.wait_for_timeout(400)
            ok("Åkte du här" in (rad(g) or ""), "ortbyte: svaret följde med till Åre")
            g.context.close()
            for w, mörkt in ((360, False), (390, True), (1280, False)):
                g = öppna("hemsedal", tid(14, 14), w, mörkt)
                g.click("#sv-tog")
                g.click("#sv-fore [data-v=annat]")
                ok(g.evaluate("document.documentElement.scrollWidth") <= w, f"för bred vid {w}")
                if bilder:
                    g.evaluate("scrollTo(0,document.querySelector('#foret').getBoundingClientRect().top+scrollY-10)")
                    g.screenshot(path=os.path.join(bilder, f"svar-{w}.png"))
                g.context.close()
            b.close()
    finally:
        srv.shutdown()
    print("Företsvar: allt stämmer." if not fel else f"{len(fel)} fel.")
    return 1 if fel else 0


if __name__ == "__main__":
    sys.exit(main())
