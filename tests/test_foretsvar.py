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
const bas={id:'abcdef123456',ort:'trysil',dag:dag(0),tid:'fm',omrade:'Høgegga',hojd:'toppen',fore:['hart','isigt'],text:'',toppen:'Hårt',dalen:'',version:'v'};
const post=o=>doPost({postData:{contents:typeof o==='string'?o:JSON.stringify({...bas,...o})}});
const ut={ok:post({}),rad:rader[1].slice(2,8).join('|').replace(dag(0),'D'),antal1:rader.length,andrat:post({fore:['bra']}),antal2:rader.length,fore:rader[1][7],
  formel:post({id:'formel-0001',text:'=HYPERLINK("x")'}),cell:rader[2][8],epost:(post({id:'epost-00001',epost:'a@b.se'}),rader.pop()[9]),
  nej:[post({ort:'=A1'}),post({fore:[]}),post({fore:['=x']}),post({fore:'hart'}),post({tid:7}),post({hojd:'<b>'}),post({epost:'inte en adress'}),post({id:'x'}),post({dag:dag(9)}),post({dag:'2026'}),post('skräp'),post('null')].map(x=>x.ok),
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
        ok(u["rad"] == "trysil|D|fm|Høgegga|toppen|hart, isigt", f"Kod.gs: fel kolumner {u['rad']}")
        ok(u["andrat"]["ok"] and u["antal2"] == 2 and u["fore"] == "bra", "Kod.gs: ett ändrat svar ska skriva över raden")
        ok(u["cell"].startswith("'="), "Kod.gs: en formel stoppades inte")
        ok(u["epost"] == "a@b.se", "Kod.gs: e-posten hamnade fel")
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
            ok(not g.is_visible("#sv-mer") and not g.is_visible("#sv-avbryt"), "steg 2 ska visas först när ett före är valt")
            g.click("#sv-fore [data-v=annat]")
            g.click("#sv-send")
            ok("Skriv några ord" in g.inner_text("#sv-st") and not fått, "Annat utan text skickades")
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

            g.fill("#sv-epost", "vän@")
            g.click("#sv-send")
            ok("ser inte rätt ut" in g.inner_text("#sv-st") and not fått, "en felaktig e-post skickades")
            g.fill("#sv-epost", "van@exempel.se")
            bild("1")
            läge["svar"] = "nät"
            g.click("#sv-send")
            g.wait_for_timeout(200)
            ok("gick inte att skicka" in g.inner_text("#sv-st") and g.is_visible("#sv-form"), "utan nät: inget besked")
            g.reload()
            g.wait_for_timeout(600)
            g.click("#sv-tog")
            ok(g.input_value("#sv-txt") == "kornigt & <b>halt</b>" and g.get_attribute("#sv-omr [data-v=Høgegga]", "aria-pressed") == "true",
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
            ok([d[k] for k in ("ort", "dag", "tid", "omrade", "hojd", "fore", "text")]
               == ["trysil", "2026-12-14", "fm", "Høgegga", "toppen", ["annat", "hart"], "kornigt & <b>halt</b>"], f"fel svar: {d}")
            ok(d["toppen"] and d["dalen"] and "i går" not in d["toppen"], f"gissningen saknas eller har relativ dag: {d['toppen']!r}")

            def msg():
                u = urllib.parse.urlsplit(g.get_attribute("#sv-wa", "href"))
                ok(u.netloc == "wa.me", "fel adress till WhatsApp")
                return urllib.parse.parse_qs(u.query)["text"][0]

            m = msg()
            ok(d["epost"] == "van@exempel.se", "e-posten skickades inte")
            ok("@" not in m and "@" not in g.inner_text("#sv-sum"), "e-posten ska inte visas eller följa med till WhatsApp")
            ok(m.startswith("⛷️ Trysil mån 14 dec\nHøgegga, toppen, förmiddag: hårt packat, kornigt & <b>halt</b>\nSidans gissning, toppen (1100 m): ")
               and "dalen (" not in m and m.endswith("?ort=trysil"), f"fel meddelande: {m}")
            # Ett ställe till: ny rad i arket, båda i meddelandet
            g.click("#sv-ny")
            ok(not g.is_visible("#sv-mer") and g.is_visible("#sv-avbryt"), "ett nytt svar ska börja tomt och gå att avbryta")
            g.click("#sv-fore [data-v=bra]")
            g.click("#sv-hojd [data-v=dalen]")
            g.click("#sv-send")
            g.wait_for_timeout(300)
            ok(fått[-1][1]["id"] != d["id"] and fått[-1][1]["omrade"] == "", "det andra svaret ska vara ett eget")
            m = msg()
            print(m)
            ok("förmiddag: hårt packat" in m and "\nDalen: fint vinterföre\n" in m and "dalen (416 m): " in m, "båda svaren ska stå i meddelandet")
            bild("2")
            g.reload()
            g.wait_for_timeout(600)
            ok("Tack" in rad(g), "svaret glömdes efter omladdning")
            g.click("#sv-tog")
            g.click("#sv-klar")
            ok(not g.is_visible("#sv-box") and "Tack" in rad(g), "Klar ska dölja rutan men lämna raden")
            g.click("#sv-tog")
            # Ändra senaste svaret: samma id, ingen ny rad. Avbryt lämnar det orört
            senast = fått[-1][1]["id"]
            g.click("#sv-edit")
            g.click("#sv-fore [data-v=nysno]")
            g.click("#sv-avbryt")
            ok("nysnö" not in g.inner_text("#sv-sum"), "Avbryt ändrade svaret")
            g.click("#sv-edit")
            g.click("#sv-fore [data-v=nysno]")
            g.click("#sv-send")
            g.wait_for_timeout(300)
            ok(fått[-1][1]["id"] == senast and fått[-1][1]["fore"] == ["bra", "nysno"] and g.inner_text("#sv-sum").count("\n") == 2, "ett ändrat svar ska ersätta det gamla")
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
