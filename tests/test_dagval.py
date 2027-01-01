#!/usr/bin/env python3
"""Dagväljaren (15 dec 2026): knapparna, föret, vädret och timtabellen ska alltid visa samma dag.

Trycker på alla sju dagar, rullar timtabellen i sidled och sveper i föret och väderrutan (ett svep = en dag), med samma fasta klocka, fixtur och påhittade väder som
test_sidan.py (ca 15 s). Kontrollerar skriptfel, sidans bredd, att knapparna ligger still när en dag väljs, att
tabellen ligger still när den rullas till en annan dag, att valet följer med vid ortbyte, och att ortens uppmätta
nysnö (newSnow i data.json) räknas i föret bakåt, och att föret är detsamma hela dagen. Kör vid ändring av dagväljaren, timtabellen eller renderDay().

  PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers python3 tests/test_dagval.py
"""
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_sidan as T  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

CASES = [("hemsedal", "dag", 390), ("hemsedal", "dag", 360), ("hemsedal", "kvall", 1280), ("are", "kvall", 390),
         ("tanndalen", "natt", 390), ("niseko", "kvall", 390), ("furano", "natt", 1280)]
# Vald dag (ms), föret, vädret, dagen för den första kolumnen till höger om radnamnen, och läget på sidan
LAGE = """()=>{const $=s=>document.querySelector(s),sw=$('.hrsw'),l=$('#hrs th[scope=row]').offsetWidth;
  const c=[...document.querySelectorAll('#hrs th[data-d]')].find(e=>e.offsetLeft+e.offsetWidth/2>sw.scrollLeft+l);
  return {dag:$('#dgr [aria-pressed=true]').dataset.d,namn:$('#dgr [aria-pressed=true]').ariaLabel,foret:$('#foret').hidden?null:$('#foret-t').textContent,
    vader:$('#today-t').textContent,kol:c&&c.dataset.d,natt:c&&c.classList.contains('ntt'),slut:sw.scrollLeft+sw.clientWidth>=sw.scrollWidth-2,
    knapp:$('#dgr').getBoundingClientRect().top+scrollY,tabell:$('#hrsbox').getBoundingClientRect().top,
    bredd:document.documentElement.scrollWidth,not:$('#foret-n').textContent}}"""


def main():
    with open(T.FIXTURE, encoding="utf-8") as f:
        fixture = json.load(f)
    # Gårdagens uppmätta nysnö i Hemsedal (sön 13 dec), mer än modellens
    fixture["newSnow"] = {"2026-12-13": 25}
    body, fel = json.dumps(fixture), []

    def ok(villkor, text):
        if not villkor:
            fel.append(text)
            print("FEL", text)

    srv = T.serve()
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            for ort, when, width in CASES:
                now, namn = T.TIMES[when], f"{ort} {when} {width}"
                ctx = b.new_context(viewport={"width": width, "height": 800}, timezone_id="Europe/Stockholm",
                                    locale="sv-SE", service_workers="block", has_touch=width < 500)
                ctx.add_init_script("localStorage.setItem('hs-hrs','1');localStorage.setItem('hs-foret','1')")
                g = ctx.new_page()
                g.on("pageerror", lambda e, n=namn: ok(False, f"{n}: skriptfel {e}"))

                def om(route, request, now=now, torrt=(ort, when) == ("hemsedal", "dag")):
                    m = T.meteo(request.url, now)
                    if torrt:  # inget faller i modellen, så att bara ortens uppmätta nysnö kan ge ”Nysnö …”
                        for k in ("snowfall", "rain"):
                            if k in m["hourly"]:
                                m["hourly"][k] = [0] * len(m["hourly"][k])
                    route.fulfill(status=200, content_type="application/json", body=json.dumps(m))
                g.route("https://api.open-meteo.com/**", lambda route, request, om=om: om(route, request))
                g.route("https://api.github.com/**", lambda route, request: route.abort())
                g.route(f"http://127.0.0.1:{T.PORT}/data.json*", lambda route, request: route.fulfill(
                    status=200, content_type="application/json", body=body))
                g.clock.set_fixed_time(now)
                g.goto(f"http://127.0.0.1:{T.PORT}/index.html?ort={ort}")
                g.wait_for_load_state("networkidle")
                g.wait_for_timeout(300)
                start = g.evaluate(LAGE)
                ok(start["kol"] == start["dag"], f"{namn}: tabellen börjar inte på standarddagen")
                for n in range(1, 8):
                    g.click(f"#dgr button:nth-child({n})")
                    g.wait_for_timeout(250)
                    s = g.evaluate(LAGE)
                    ok(s["dag"] == g.get_attribute(f"#dgr button:nth-child({n})", "data-d"), f"{namn}: dag {n} valdes inte")
                    ok(s["kol"] == s["dag"] or s["slut"], f"{namn}: tabellen står på en annan dag än {s['namn']}")
                    ok(not s["natt"], f"{namn}: tabellen börjar på natten vid {s['namn']}")
                    ok(abs(s["knapp"] - start["knapp"]) < 1, f"{namn}: knapparna flyttade sig vid {s['namn']}")
                    ok(s["bredd"] <= width, f"{namn}: sidan är för bred vid {s['namn']}")
                    d = dt.datetime.fromtimestamp(int(s["dag"]) / 1000, dt.timezone.utc)
                    if s["dag"] != start["dag"]:  # rubrikerna: ”i går”/”i dag”/”i morgon” eller datumet
                        ord_ = s["namn"].split(",")[0]
                        ok(ord_ in s["vader"] and (s["foret"] is None or ord_ in s["foret"]),
                           f"{namn}: rubrikerna säger inte {ord_}: {s['vader']} / {s['foret']}")
                    if (ort, when, d.day) == ("hemsedal", "dag", 13):
                        ok("Nysnö" in g.inner_text("#foret-s") and "ortens nysnö" in s["not"], f"{namn}: uppmätt nysnö räknades inte i går")
                # Klockslaget som pågår är markerat, en gång, och natten har rubriken ”I natt”
                nu = g.evaluate("""()=>{const e=[...document.querySelectorAll('#hrs .nu')];if(e.length!==1)return e.length;
                  const t=e[0].closest('th'),r=document.querySelector('#hrs thead tr'),x=t.offsetLeft+t.offsetWidth/2;
                  const o=[...r.children].slice(1).find(c=>c.offsetLeft<=x&&c.offsetLeft+c.offsetWidth>x);
                  return [e[0].lastChild.textContent,t.classList.contains('ntt'),o.textContent]}""")
                tim = now.astimezone(T.ZoneInfo("Asia/Tokyo" if ort in ("niseko", "furano") else "Europe/Oslo")).hour
                if isinstance(nu, int):
                    ok(False, f"{namn}: {nu} markerade klockslag i stället för ett")
                elif nu[1]:
                    a, z = (int(x) for x in nu[0].split("–"))
                    # Natten som pågår har rubriken ”I natt” (18 dec 2026; förut ingen rubrik)
                    ok((tim >= a or tim < z) and nu[2] == "I natt", f"{namn}: fel natt markerad: {nu}, klockan är {tim}")
                else:
                    ok(int(nu[0]) == tim and nu[2] != "", f"{namn}: fel timme markerad: {nu}, klockan är {tim}")
                # Rulla tabellen: dagen följer med och tabellen ligger still
                g.evaluate("document.querySelector('#hrsbox').scrollIntoView({block:'center'})")
                g.wait_for_timeout(250)
                box = g.locator(".hrsw").bounding_box()
                g.mouse.move(box["x"] + box["width"] / 2, box["y"] + 60)
                fore = g.evaluate(LAGE)
                for dx in (-480, -480, 480):
                    g.mouse.wheel(dx, 0)
                    g.wait_for_timeout(500)
                    s = g.evaluate(LAGE)
                    ok(s["dag"] != fore["dag"], f"{namn}: dagen följde inte med när tabellen rullades {dx}")
                    ok(abs(s["tabell"] - fore["tabell"]) < 2, f"{namn}: tabellen hoppade {s['tabell'] - fore['tabell']:.0f} px")
                    fore = s
                # I dag är markerad, utom när ortens och telefonens dag skiljer sig (Japan på svensk kväll)
                markt = g.evaluate("[...document.querySelectorAll('#dgr .idag')].map(e=>e.innerText.split('\\n')[0])")
                ok(markt == ([] if (ort, when) == ("niseko", "kvall") else ["I dag"]), f"{namn}: fel markering av i dag: {markt}")
                if width < 500:
                    cdp = ctx.new_cdp_session(g)

                    def svep(ruta, x0, dx, dy):
                        """Svep i rutan; ger hur många dagar valet flyttades och hur mycket rutan flyttades i höjdled."""
                        g.evaluate(f"document.querySelector('{ruta}').scrollIntoView({{block:'center'}})")
                        g.wait_for_timeout(250)
                        r = "document.querySelector('%s').getBoundingClientRect().top" % ruta
                        y, a = g.evaluate(r), g.evaluate(LAGE)
                        yy = y + 30
                        cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x0, "y": yy}]})
                        for i in range(1, 6):
                            cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x0 + dx * i / 5, "y": yy + dy * i / 5}]})
                        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
                        g.wait_for_timeout(400)
                        s = g.evaluate(LAGE)
                        ok(s["kol"] == s["dag"] or s["slut"], f"{namn}: tabellen följde inte med svepet i {ruta}")
                        ok(dx in (-60, 150, -30) or not s["natt"], f"{namn}: tabellen börjar på natten efter svep i {ruta}")
                        return (int(s["dag"]) - int(a["dag"])) / 864e5, abs(g.evaluate(r) - y)
                    for ruta in ("#foret", "#today"):
                        g.click("#dgr button:nth-child(4)")
                        g.wait_for_timeout(250)
                        if not g.is_visible(ruta):
                            continue
                        for vad, args, vantat in (("vänster", (250, -120, 8), 1), ("höger", (100, 120, 8), -1),
                                                  ("kort", (200, -30, 0), 0), ("från kanten", (8, 150, 0), 0)):
                            d, hopp = svep(ruta, *args)
                            ok(d == vantat, f"{namn}: svep {vad} i {ruta} flyttade {d} dagar, inte {vantat}")
                            ok(hopp < 2, f"{namn}: {ruta} hoppade {hopp:.0f} px vid svep {vad}")
                        d, _ = svep(ruta, 200, -60, 120)
                        ok(d == 0, f"{namn}: ett svep mest i höjdled i {ruta} bytte dag")
                    g.click("#dgr button:nth-child(7)")
                    d, _ = svep("#today", 250, -120, 0)
                    ok(d == 0, f"{namn}: svep förbi sista dagen")
                if ort == "hemsedal":  # ortbyte med samma dygn: dagen behålls och tabellen rullas dit
                    g.click("#dgr button:nth-child(2)")
                    g.click("#ort [data-o=trysil]")
                    g.wait_for_timeout(500)
                    s = g.evaluate(LAGE)
                    ok(s["dag"] == g.get_attribute("#dgr button:nth-child(2)", "data-d") == s["kol"], f"{namn}: valet följde inte med till Trysil")
                ctx.close()
            # Föret är detsamma hela dagen (24 dec 2026): töväder på dagen och frost på natten, läst vid olika klockslag
            for ort in ("contamines", "trysil"):
                texter = set()
                for kl in ((6, 30), (10, 10), (12, 30), (14, 40)):
                    now = dt.datetime(2026, 12, 14, *kl, tzinfo=T.SE)
                    ctx = b.new_context(viewport={"width": 390, "height": 800}, timezone_id="Europe/Stockholm",
                                        locale="sv-SE", service_workers="block")
                    ctx.add_init_script("localStorage.setItem('hs-foret','1')")
                    g = ctx.new_page()

                    def om2(route, request, now=now):
                        m = T.meteo(request.url, now)
                        h = m["hourly"]
                        for k in ("snowfall", "rain"):
                            if k in h:
                                h[k] = [0] * len(h[k])
                        if "temperature_2m" in h:
                            h["temperature_2m"] = [3 if 10 <= int(t[11:13]) < 17 else -4 for t in h["time"]]
                        route.fulfill(status=200, content_type="application/json", body=json.dumps(m))
                    g.route("https://api.open-meteo.com/**", lambda route, request, om2=om2: om2(route, request))
                    g.route("https://api.github.com/**", lambda route, request: route.abort())
                    g.clock.set_fixed_time(now)
                    g.goto(f"http://127.0.0.1:{T.PORT}/index.html?ort={ort}")
                    g.wait_for_selector("#foret:not([hidden])")
                    texter.add(g.inner_text("#foret"))
                    ctx.close()
                ok(len(texter) == 1 and "Hårt på morgonen" in "".join(texter), f"{ort}: föret ändras under dagen: {texter}")
            # Furano rapporterar dalen själv (26 dec 2026): skiljer bara snömängden blir det en rad med spannet, annars två.
            # Dagen efter finns ingen siffra än, men noten säger ändå att ortens nysnö räknas.
            for dal, vantat in ((45, ["Toppen och dalen", "45–50\u00a0cm enligt orten."]), (0, ["Dalen (250", "50\u00a0cm enligt orten."])):
                fix = json.loads(json.dumps(fixture))
                fix["furano"].update(newSnow={"2026-12-15": 50}, newSnowB={"2026-12-15": dal})
                ctx = b.new_context(viewport={"width": 390, "height": 800}, timezone_id="Europe/Stockholm", locale="sv-SE", service_workers="block")
                g = ctx.new_page()

                def om3(route, request):
                    m = T.meteo(request.url, T.TIMES["natt"])
                    for k, v in (("snowfall", 0), ("rain", 0), ("temperature_2m", -5)):
                        if k in m["hourly"]:
                            m["hourly"][k] = [v] * len(m["hourly"][k])
                    route.fulfill(status=200, content_type="application/json", body=json.dumps(m))
                g.route("https://api.open-meteo.com/**", om3)
                g.route("https://api.github.com/**", lambda route, request: route.abort())
                svar = json.dumps(fix)
                g.route(f"http://127.0.0.1:{T.PORT}/data.json*", lambda route, request: route.fulfill(
                    status=200, content_type="application/json", body=svar))
                g.clock.set_fixed_time(T.TIMES["natt"])
                g.goto(f"http://127.0.0.1:{T.PORT}/index.html?ort=furano")
                g.wait_for_selector("#foret:not([hidden])")
                # Föret är hopfällt på mobilen från början, öppnas med knappen och valet sparas (1 jan 2027)
                ok(not g.is_visible("#foret-s") and g.is_visible("#foret-tog"), "föret är inte hopfällt från början på mobilen")
                g.click("#foret-tog")
                ok(g.is_visible("#foret-s") and g.get_attribute("#foret-tog", "aria-expanded") == "true", "föret öppnades inte")
                g.reload()
                g.wait_for_selector("#foret:not([hidden])")
                ok(g.is_visible("#foret-s"), "föret öppet sparades inte")
                g.set_viewport_size({"width": 1280, "height": 800})
                ok(g.is_visible("#foret-s") and not g.is_visible("#foret-tog"), "föret har knapp på dator")
                g.set_viewport_size({"width": 390, "height": 800})
                x = g.inner_text("#foret")
                ok(all(v in x for v in vantat), f"furano: fel rad med {dal} cm i dalen: {x}")
                g.click("#dgr button:nth-child(5)")
                ok("ortens nysnö" in g.inner_text("#foret-n"), "furano: noten nämner inte ortens nysnö för i morgon")
                # Dagen efter nämns gårdagens stora snöfall, också där en rad med spannet när bara mängden skiljer
                y = g.inner_text("#foret")
                ok(("45–50" if dal else "50") + "\u00a0cm nysnö dagen före enligt orten." in y, f"furano: gårdagens snö saknas med {dal} cm i dalen: {y}")
                ctx.close()
            b.close()
    finally:
        srv.shutdown()
    print("Dagväljaren: allt stämmer." if not fel else f"{len(fel)} fel.")
    return 1 if fel else 0


if __name__ == "__main__":
    sys.exit(main())
