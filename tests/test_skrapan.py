#!/usr/bin/env python3
"""Test av skrapan och hjälpskripten utan nät: python3 tests/test_skrapan.py

- tolkarna med korta påhittade utdrag i källornas form (inte kopior av källsidorna: repot är publikt)
- main() när alla källor fallerar: gamla värden behålls, exit 2, failSince sätts och tas bort igen
- check_sources.py (larmet) och orter.py --check (alla ställen har alla orter)

Bara standardbiblioteket. Lägg till ett test när en tolk ändras eller en källa byter form.
"""
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import update_data as ud  # noqa: E402
import check_sources as cs  # noqa: E402

FIXTURE = os.path.join(ROOT, "tests", "fixtures", "data.json")


def rj(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def lpv_item(code, name, icon, status_cls, status_txt, info=None):
    inf = f'<div class="c-lpv-list__item-status--is-info"><span>{info}</span></div>' if info else ""
    return (f'<li class="c-lpv-list__item"><div class="c-lpv-list__item-icon {icon}"><span class="icon-text">{code}</span></div>'
            f'<span class="c-lpv-list__item-name">{name}</span>'
            f'<div class="c-lpv-list__item-status--{status_cls}"><span>{status_txt}</span></div>{inf}</li>')


def lpv_group(head, items, deviation=False):
    return (f'<div class="c-collapse c-collapse--plain c-lpv-list__group{" c-lpv-list__group--deviation" if deviation else ""}">'
            f'<span class="c-lpv-list__group-toggle-text">{head} ({len(items)})</span><ul>{"".join(items)}</ul></div>')


class Tolkar(unittest.TestCase):
    def test_parse_updated(self):
        now = dt.datetime(2026, 12, 12, 10, 0, tzinfo=ud.TZ)
        self.assertEqual(ud.parse_updated("Updated: 2026-11-30 15:24", now), "2026-11-30 15:24")
        self.assertEqual(ud.parse_updated("Updated: Today 9:52", now), "2026-12-12 09:52")
        self.assertEqual(ud.parse_updated("Updated: Yesterday 18:00", now), "2026-12-11 18:00")
        self.assertEqual(ud.parse_updated("Updated: 2 Dec 10:00", now), "2026-12-02 10:00")
        self.assertEqual(ud.parse_updated("Updated: 30 Dec 10:00", dt.datetime(2027, 1, 2, tzinfo=ud.TZ)), "2026-12-30 10:00")
        self.assertIsNone(ud.parse_updated("ingen tid"))

    def test_parse_lpv(self):
        page = (lpv_group("Chairlifts", [lpv_item("T7", "Trysilgondolen", "lift-icon", "is-open", "Open")])
                + lpv_group("Slopes", [lpv_item("17", "17", "slope-icon slope-icon--red", "is-open", "Partially open", "Lower part open"),
                                       lpv_item("84", "Vihammer&shy;skogen", "slope-icon slope-icon--green", "is-closed",
                                                "Closed due to competition"),
                                       lpv_item("79", "Snowpark", "slope-icon slope-icon--blue-park", "is-closed", "Closed")])
                + lpv_group("Deviations", [lpv_item("T7", "Trysilgondolen", "lift-icon", "is-closed", "Closed")], deviation=True))
        lifts, slopes = ud.parse_lpv(page, "Turistsenteret")
        self.assertEqual(lifts, [{"n": "T7 Trysilgondolen", "t": "Stollift", "a": "Turistsenteret", "s": "Open", "note": None}])
        self.assertEqual([(s["n"], s["d"], s["s"], s["note"]) for s in slopes],
                         [("17 Turistsenteret", "r", "Partially open", "Lower part open"),
                          ("84 Vihammer\xadskogen", "g", "Closed", "Closed due to competition"),
                          ("79 Snowpark", "o", "Closed", None)])

    def test_parse_snowgraph(self):
        lines = ["Åre By", "36", "cm", "x", "x", "x", "7 cm", "x", "12 cm", "Duved", "21", "cm", "x", "x", "x", "0 cm", "x", "3 cm"]
        page = "".join(f"<p>{x}</p>" for x in lines)
        self.assertEqual(ud.parse_trysil_snow(page, ud.ARE_SNOW),
                         {"Åre by": {"depth": 36, "new24": 7, "new72": 12}, "Duved": {"depth": 21, "new24": 0, "new72": 3}})

    def test_parse_klappen(self):
        row = ('<div class="facility-row"><img class="facility-status" src="/images/icons/{icon}.svg" alt="x" />'
               '<span class="piste-marking-container"><span class="piste-marking {kind}"><span class="marking-text">{mark}</span>'
               '</span></span><div class="facility-text"><p>{name}</p></div></div>')
        page = (row.format(icon="check-green", kind="green", mark="1", name="Skidskolebacken")
                + row.format(icon="cross-red", kind="lift", mark="L", name="Gladan")
                + row.format(icon="cross-red", kind="skiTransportRoute", mark="S01", name="Skidväg")
                + "<p>Open lifts</p><p>0/22</p><p>Open pistes</p><p>1/41</p><p>Snow depth</p><p>Piste</p><p>45 cm</p>"
                  "<p>Terrain</p><p>20 cm</p><p>Fresh snow</p><p>3 cm</p>")
        k = ud.parse_klappen(page)
        self.assertEqual(k["slopes"], [{"n": "1 Skidskolebacken", "d": "g", "s": "Open"}])
        self.assertEqual(k["lifts"], [{"n": "Gladan", "s": "Closed"}])
        self.assertEqual(k["snow"], {"slope": 45, "terrain": 20, "new24": 3})
        self.assertEqual((k["liftsOpen"], k["liftsTotal"], k["slopesOpen"], k["slopesTotal"]), (0, 22, 1, 41))

    def test_parse_kiroro(self):
        item = ('<div class="operation-status-item"><span class="num">{nr}</span>{n}<br>（{g}）'
                '<span class="status {c}">{s}</span>{note}</div>')
        lift = ('<div class="operation-status-item ico-lift ico-lift--ce" data-lift-id="797">{n}<span class="status active">{s}</span>'
                '<span class="lift-comment">{note}</span></div>')
        tab = '<div class="panel-tab">{}</div>'
        page = ("<p>Lift and Trail Status<br>2026/12/30 15:14</p><div>Snowfall(cm)<br>2026/12/30 07:03</div><table>"
                "<tr><th>Snow Depth</th><td>240cm</td><td>145cm</td></tr>"
                "<tr><th>Snowfall in last 24 hours</th><td>20cm</td><td>14cm</td></tr>"
                "<tr><th>Snow Quality</th><td>Powder Snow</td><td>Wet Snow</td></tr></table>"
                + tab.format("Course Status") + '<span class="ttl-status">Beginner</span>'
                + item.format(nr=8, n="Asari Course1-A", g="Groomed", c="open", s="Open", note="")
                + '<span class="ttl-status">Advanced</span><!-- ' + item.format(nr=99, n="Gammal", g="Groomed", c="open", s="Open", note="") + " -->"
                + item.format(nr=24, n="Powder Ride", g="Ungroomed", c="close", s="Closed", note="Due to lack of snow")
                + tab.format("Lift Status") + lift.format(n="Center Express", s="Operating 9:00-19:00", note="")
                + lift.format(n="Kiroro Gondola", s="Suspended 9:00-15:00", note="Strong wind")
                + tab.format("Tree Run Area") + item.format(nr=1, n="Powder Ridge", g="x", c="open", s="Open", note=""))
        lifts, slopes, snow, upd = ud.parse_kiroro(page)
        self.assertEqual(lifts, [{"n": "Center Express", "s": "Open", "h": "09:00–19:00", "notes": []},
                                 {"n": "Kiroro Gondola", "s": "On hold", "h": "09:00–15:00", "notes": ["Strong wind"]}])
        self.assertEqual(slopes, [{"n": "8 Asari Course 1-A", "d": "g", "s": "Open", "notes": []},
                                  {"n": "24 Powder Ride", "d": "k", "s": "Closed", "notes": ["Ungroomed", "Due to lack of snow"]}])
        self.assertEqual(snow, {"slope": 240, "slope2": 145, "new24": 20, "new24b": 14, "quality": "Powder Snow",
                                "updated": "2026-12-30 07:03"})
        self.assertEqual(upd, "2026-12-30 15:14")


    def test_parse_tomamu(self):
        cell = '<div class="condition-item-name">{}</div><div class="flex">{}</div>'
        val = '<div class="condition-item-detail en{}">{}<div class="condition-item-unit">cm</div></div>'
        no = '<div class="course-no c{:02d} lv{} en tomamu {}">{}</div>'
        row = ('<div class="course-condition-item flex {c}" data-course="course{nr:02d}"><div class="course-condition-item-no en">{nr}</div>'
               '<div class="course-condition-item-name">{n}</div><div class="course-condition-item-status">\n{g} </div></div>')
        lift = '<div class="lift-name {} {}">{}</div>'
        page = ('<section><div class="condition-update">2026.12.30 9:07 update</div>'
                + cell.format('Snow depth <br class="sp">(Summit / Base)', val.format("", 90) + "/" + val.format(" pl0", 55))
                + cell.format('24-hour <br class="sp">snowfall', val.format("", "2㎝"))
                + '<div class="condition-item-name">Snow Quality</div><div class="quality-items flex"><div class="quality-item">Powder</div>'
                + '<div class="quality-item -line"> / </div><div class="quality-item">Packed</div></div></section>'
                + '<section><div class="condition-update">2026.12.30 09:10 update</div>'
                + lift.format("unkai", "is-running", "UNKAI Gondola") + lift.format("tower", "is-schedule", "Tower Express")
                + lift.format("romance", "is-stopped", "Romance Chair") + lift.format("powder", "is-tempstop", "Powder Express")
                + lift.format("nipo", "is-nytt", "Nipo Chair") + "</section>"
                + no.format(2, "03", "is-running", 2) + no.format(24, "00", "is-running", 24) + no.format(27, "01", "is-stopped", 27)
                + row.format(c="is-running", nr=2, n="The Glory", g="Ungroomed [Daytime]")
                + row.format(c="is-running", nr=24, n="Hello Nipo", g="Groomed [Early Morning]")
                + row.format(c="is-stopped", nr=27, n="hotaru street", g="Partly Groomed [Night]"))
        with mock.patch("sys.stderr"):
            lifts, slopes, snow, upd = ud.parse_tomamu(page)
        self.assertEqual([(x["n"], x["s"]) for x in lifts],
                         [("UNKAI Gondola", "Open"), ("Tower Express", "Opening soon"), ("Romance Chair", "Closed"),
                          ("Powder Express", "On hold"), ("Nipo Chair", "Closed")])
        self.assertEqual(slopes, [{"n": "2 The Glory", "d": "k", "s": "Open", "notes": ["Ungroomed"]},
                                  {"n": "24 Hello Nipo", "d": "g", "s": "Open", "notes": []},
                                  {"n": "27 Hotalu Street", "d": "g", "s": "Closed", "notes": ["Ungroomed"]}])
        self.assertEqual(snow, {"slope": 90, "slope2": 55, "new24": 2, "quality": "Powder", "updated": "2026-12-30 09:07"})
        self.assertEqual(upd, "2026-12-30 09:10")
        # utan inledande nollor, som sidan skrev från 1 jan 2027
        self.assertEqual(ud.parse_tomamu(page.replace("2026.12.30", "2027.1.2"))[2]["updated"], "2027-01-02 09:07")


class Riksgransen(unittest.TestCase):
    def test_rapport(self):
        page = ("<nav>Meny</nav><h2>SNÖRAPPORT 16 MARS</h2><p>God morgon!</p><p>Hårt i pisterna på morgonen.</p>"
                "<h3>LIFTAR</h3><p>Alla öppna</p>")
        self.assertEqual(ud.parse_riksgransen(page), {"rubrik": "SNÖRAPPORT 16 MARS",
                                                      "text": "God morgon!\nHårt i pisterna på morgonen."})
        self.assertIsNone(ud.parse_riksgransen("<p>Ingen rapport</p>"))
        r = ud.parse_riksgransen("<h1>Fjällstatus och Snörapport.</h1><p>Senast uppdaterad:</p><p>12 mars 07:30</p>"
                                 "<h2>Meddelande från skidpatrullen</h2><p>Hårt och isigt på morgonen.</p>")
        self.assertEqual(r["rubrik"], "Senast uppdaterad: 12 mars 07:30")
        self.assertIn("Hårt och isigt", r["text"])

    def test_sparas_en_gang(self):
        tmp = tempfile.mkdtemp()
        f = os.path.join(tmp, "r", "logg.json")
        page = "<h2>SNOW REPORT MARCH 2</h2><p>Good morning</p>"
        with mock.patch.object(ud, "RIKS_LOG", f), mock.patch.object(ud, "get", return_value=page), mock.patch("sys.stdout"):
            ud.update_riksgransen_log()
            ud.update_riksgransen_log()
        self.assertEqual(len(rj(f)["rapporter"]), 1)
        shutil.rmtree(tmp)


class Huvudflodet(unittest.TestCase):
    """main() utan nät: alla anrop fallerar."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.data = os.path.join(self.tmp, "data.json")
        shutil.copy(FIXTURE, self.data)
        self.patches = [mock.patch.object(ud, "DATA", self.data), mock.patch.object(ud, "WXLOG", os.path.join(self.tmp, "wxlog.json")), mock.patch.object(ud, "RIKS_LOG", os.path.join(self.tmp, "riks.json")),
                        mock.patch.object(ud, "get", side_effect=OSError("inget nät i testet"))]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        shutil.rmtree(self.tmp)

    def run_main(self):
        with mock.patch("sys.stdout"), mock.patch("sys.stderr"):
            return ud.main()

    def test_allt_fallerar(self):
        before = rj(FIXTURE)
        self.assertEqual(self.run_main(), 2)  # SkiStar (Hemsedal) gick inte att läsa
        after = rj(self.data)
        for o in ud.ORTER:  # gamla listor och snödjup behålls (en ny ort kan saknas i fixturen)
            for k in ("lifts", "slopes", "snow", "history"):
                if k in before.get(o, {}):
                    self.assertEqual(after[o][k], before[o][k], f"{o}.{k}")
            self.assertIn("failSince", after[o], o)
            self.assertEqual(after[o].get("fetched"), before.get(o, {}).get("fetched"), o)  # ingen färsk kontroll
        self.assertIn("failSince", after)
        self.assertEqual(after["skistar"], before["skistar"])
        # failSince ändras inte nästa körning, och tas bort när källan fungerar igen
        first = after["failSince"]
        self.run_main()
        self.assertEqual(rj(self.data)["failSince"], first)
        ok = {"skistar": "Hemsedal"}
        with mock.patch.object(ud, "parse_skistar", return_value={**before["skistar"], "status": {}}), \
             mock.patch.object(ud, "get", side_effect=lambda url, *a, **k: "" if url == ud.SKISTAR_URL else (_ for _ in ()).throw(OSError())):
            self.assertEqual(self.run_main(), 0, ok)
        self.assertNotIn("failSince", rj(self.data))


class NysnoPerDag(unittest.TestCase):
    def setUp(self):  # utan historikfilen; den provas för sig nedan
        for n in ("NEW_SNOW_HIST", "TOMAMU_LOG"):
            p = mock.patch.object(ud, n, "/finns/inte.json")
            p.start()
            self.addCleanup(p.stop)

    def test_historiken_fyller_luckor(self):
        with tempfile.TemporaryDirectory() as tmp:
            fil = os.path.join(tmp, "h.json")
            with open(fil, "w", encoding="utf-8") as f:
                json.dump({"orter": {"kiroro": {"2026-12-28": 40, "2026-12-30": 99}, "trysil": {"2026-12-31": 11}}}, f)
            data = {"kiroro": {"newSnow": {"2026-12-30": 20}, "snow": {"new24": 40, "updated": "2027-01-02 07:00"}},
                    "trysil": {"snow": {}, "updated": None}}
            with mock.patch.object(ud, "NEW_SNOW_HIST", fil):
                ud.log_new_snow(data)
        self.assertEqual(data["kiroro"]["newSnow"], {"2026-12-28": 40, "2026-12-30": 20, "2027-01-02": 40})
        self.assertEqual(data["trysil"]["newSnow"], {"2026-12-31": 11})  # också när orten saknar rapport i dag

    def test_tomamus_logg_laggs_in(self):
        with tempfile.TemporaryDirectory() as tmp:
            fil = os.path.join(tmp, "t.json")
            with open(fil, "w", encoding="utf-8") as f:
                json.dump({"dagar": {"2027-01-03": {"new24": 9}, "2027-01-04": {"new24": 4}}}, f)
            data = {"tomamu": {"newSnow": {"2027-01-04": 5}, "snow": {}}}
            with mock.patch.object(ud, "TOMAMU_LOG", fil):
                ud.log_new_snow(data)
        self.assertEqual(data["tomamu"]["newSnow"], {"2027-01-03": 9, "2027-01-04": 5})

    def test_tanndalen_bara_stamplat_samma_dag(self):
        d = {"tanndalen": {"newSnow": {"2026-12-30": 5}, "snow": {"new24": 4, "updated": "2027-01-04 13:00"}}}
        with tempfile.TemporaryDirectory() as tmp:
            fil = os.path.join(tmp, "h.json")
            with open(fil, "w", encoding="utf-8") as f:
                json.dump({"orter": {"tanndalen": {"2026-12-30": 0}}}, f)
            with mock.patch.object(ud, "NEW_SNOW_HIST", fil):
                with mock.patch.object(ud, "today", return_value="2027-01-05"):
                    ud.log_new_snow(d)  # morgonens siffra med gårdagens datum sparas inte, dubbelräknad dag rättas
                self.assertEqual(d["tanndalen"]["newSnow"], {"2026-12-30": 0})
                with mock.patch.object(ud, "today", return_value="2027-01-04"):
                    ud.log_new_snow(d)
        self.assertEqual(d["tanndalen"]["newSnow"], {"2026-12-30": 0, "2027-01-04": 4})

    def test_sparas_per_matdag(self):
        data = {"skistar": {"new24": 2, "updated": "2026-12-14 09:59"}, "klappen": {"snow": {"new24": 5}},
                "niseko": {"snow": {"new24": 10, "updated": "2026-12-15T07:00"}}, "trysil": {"snow": {}, "updated": None}}
        ud.log_new_snow(data)
        self.assertEqual(data["newSnow"], {"2026-12-14": 2})
        self.assertEqual(data["niseko"]["newSnow"], {"2026-12-15": 10})
        self.assertNotIn("newSnow", data["klappen"])  # ingen mättid
        self.assertNotIn("newSnowB", data["niseko"])
        fu = {"furano": {"snow": {"new24": 50, "new24b": 45, "updated": "2026-12-26 07:30"}}}
        ud.log_new_snow(fu)  # dalens egen siffra
        self.assertEqual((fu["furano"]["newSnow"], fu["furano"]["newSnowB"]), ({"2026-12-26": 50}, {"2026-12-26": 45}))
        self.assertNotIn("newSnow", data["trysil"])
        for n in (4, 0):  # dagens högsta gäller: SkiStar nollar värdet vid midnatt med gårdagens mättid kvar
            data["skistar"]["new24"] = n
            ud.log_new_snow(data)
        self.assertEqual(data["newSnow"], {"2026-12-14": 4})
        for i in range(1, 17):
            data["skistar"]["updated"] = f"2027-01-{i:02d} 09:00"
            ud.log_new_snow(data)
        self.assertEqual(list(data["newSnow"]), [f"2027-01-{i:02d}" for i in range(3, 17)])


class OppnaUnderDagen(unittest.TestCase):
    def test_hogsta_varde_star_kvar_nar_liftarna_stannat(self):
        d = {"lifts": [{"n": "A", "s": "Open"}, {"n": "B", "s": "Open"}], "status": {"1": "Open", "Ace Access Pass": "Open"}}
        ud.log_day_open(d, "2027-01-01")
        d["lifts"][0]["s"] = "Closed"
        ud.log_day_open(d, "2027-01-01")
        self.assertEqual(d["dayOpen"], {"date": "2027-01-01", "lifts": 2, "slopes": 1})
        d["lifts"][1]["s"] = "Closed"
        ud.log_day_open(d, "2027-01-02")  # natten efter: gårdagens värde står kvar
        self.assertEqual(d["dayOpen"]["date"], "2027-01-01")
        d["lifts"][1]["s"] = "Open"
        ud.log_day_open(d, "2027-01-02")
        self.assertEqual(d["dayOpen"], {"date": "2027-01-02", "lifts": 1, "slopes": 1})

    def test_contamines_vantas_oppna_med_egen_text(self):
        rad = ("<li class='ouverture'><img src='icons/{k}.png' id=\"listA\" class='iconRM'><img src='icons/TK.png'>{n}<sup></sup>"
               "<div class='messageLumiplan'>{t}</div></li>")
        page = ("class='listSecteurs'<div class='secteur'><h1 id='MONTJOIE'>MONTJOIE</h1>"
                + rad.format(k="P", n="TK A", t="DECONSEILLE AUX DEBUTANTS") + rad.format(k="F", n="TK B", t=""))
        lifts, _ = ud.parse_contamines(page)
        self.assertEqual([x["exp"] for x in lifts], [True, False])


class Larm(unittest.TestCase):
    def test_down(self):
        orter = [{"id": "hemsedal", "namn": "Hemsedal"}, {"id": "klappen", "namn": "Kläppen"}, {"id": "trysil", "namn": "Trysil"}]
        data = {"failSince": "2026-12-12T08:00+01:00", "klappen": {"failSince": "2026-12-12T13:30+01:00"}, "trysil": {}}
        now = dt.datetime(2026, 12, 12, 14, 0, tzinfo=dt.timezone(dt.timedelta(hours=1)))
        d = cs.down(data, orter, now)
        self.assertEqual(sorted(d), ["hemsedal", "klappen"])
        self.assertAlmostEqual(d["hemsedal"][2], 6.0)
        self.assertAlmostEqual(d["klappen"][2], 0.5)


class Orter(unittest.TestCase):
    def test_jsonc(self):
        import orter_cfg
        t = '// rubrik\n{"url": "https://x.se/a//b", // kommentar\n "s": "citat \\" // inte kommentar", "n": 1}\n'
        self.assertEqual(json.loads(orter_cfg.strip_jsonc(t)), {"url": "https://x.se/a//b", "s": 'citat " // inte kommentar', "n": 1})
        for c in orter_cfg.all_orter():  # varje fil läses, och skrapan och sidan får samma prognospunkt
            self.assertEqual(ud.meteo_for(c["id"]), ud.meteo_url(c["prognos"]["lat"], c["prognos"]["lon"], c["prognos"]["hojd"], c["tidszon"]))

    def test_orter_check(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "orter.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=1)
