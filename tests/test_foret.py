#!/usr/bin/env python3
"""Förets logik på påhittat väder (24 dec 2026): python3 tests/test_foret.py (kräver node, ca 10 s).

Kontrollerar resonemanget, inte gränserna: hårt före kräver att snön tinat och sedan frusit om, snö ovanpå
räknas, regn anges med regnets dag, och ortens nysnö gäller inte där det regnat. Jämför också varje text
med vädret för alla dagar i väderloggen (25 dec 2026). Kör vid varje ändring av
foret() i index.html, tillsammans med scripts/foretkoll.py och scripts/rapportkoll.py.
"""
import datetime as dt
import json
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import foretkoll  # noqa: E402

H = 3600000
DAG0 = 1798070400000  # 24 dec 2026 kl. 00 i ortens tid
SRC = foretkoll.foret_src()


def foret(temp, snow=(), rain=(), nw=0, kl=9, moln=80, igar=0):
    """temp(t) = temperaturen t timmar från 24 dec kl. 00; snow och rain = {timme: mängd}."""
    snow, rain = dict(snow), dict(rain)
    m = {DAG0 + t * H: {"t": temp(t), "s": snow.get(t, 0), "r": rain.get(t, 0), "c": moln, "w": 2}
         for t in range(-24 * 24, 24)}
    w0 = DAG0 + kl * H
    hrs = [[t, m[t]] for t in range(w0, DAG0 + (20 if kl >= 15 else 16) * H, H)]
    return foretkoll.run(SRC, (m, [{"w0": w0, "hrs": hrs, "lat": 45.8, "nw": nw, "ns": {DAG0 - 24 * H: igar}}]))[0]


def varm_dag(t):
    return 2 if 10 <= t < 17 else -4


class Foret(unittest.TestCase):
    def test_varm_dag_efter_kyla_ar_inte_hart(self):
        x = foret(varm_dag)
        self.assertTrue(x.startswith("Vanligt vinterföre, mjukare på dagen. Inget töväder på tre dygn."), x)
        self.assertIn("Upp till +2° under dagen.", x)
        self.assertNotIn("Isigt", x)

    def test_plusgrader_samma_morgon_gor_inte_snon_hard(self):
        x = foret(lambda t: 2 if 4 <= t < 17 else -4)
        self.assertTrue(x.startswith("Vanligt vinterföre, mjukare på dagen. Kallt de senaste dygnen, plusgrader först i natt"), x)

    def test_tining_och_frost_ar_hart(self):
        x = foret(lambda t: 3 if -14 <= t < -8 else varm_dag(t))
        self.assertTrue(x.startswith("Hårt på morgonen, mjukare på dagen. Isigt längre i skuggan. Plusgrader i går, därefter frost."), x)

    def test_skalet_ar_den_varma_dagen_inte_en_enstaka_timme(self):
        x = foret(lambda t: 3 if -14 <= t < -8 else 0.5 if t == 6 else varm_dag(t))
        self.assertIn("Plusgrader i går, därefter frost.", x)

    def test_kvallsakningen_talar_inte_om_morgonen(self):
        x = foret(lambda t: 3 if t >= 9 else -4, kl=16)
        self.assertTrue(x.startswith("Mjukt eller fuktigt. Plusgrader tidigare i dag"), x)

    def test_ingen_nattfrost_ar_mjukt(self):
        self.assertIn("Ingen nattfrost", foret(lambda t: 3 if t >= -14 else -4))

    def test_sno_ovanpa_tacker_den_harda_ytan(self):
        tinat = lambda t: 3 if -62 <= t < -56 else -4  # 21 dec på dagen
        self.assertTrue(foret(tinat).startswith("Hårt och isigt. Plusgrader för tre dagar sedan"))
        x = foret(tinat, snow={-50 + i: 2 for i in range(6)})  # i förrgår: gårdagens snö nämns med mängd
        self.assertTrue(x.startswith("Vanligt vinterföre. Det har snöat efter plusgraderna"), x)

    def test_regn_anges_med_regnets_dag(self):
        varmt = lambda t: 3 if -62 <= t < -56 or -14 <= t < -8 else -4
        x = foret(varmt, rain={-60: 3})
        self.assertTrue(x.startswith("Hårt och isigt. Plusgrader i går"), x)
        self.assertTrue(foret(varmt, rain={-12: 3}).startswith("Hårt och isigt. Regn i går"))

    def test_ortens_nysno_galler_inte_dar_det_regnat(self):
        self.assertIn("10\u00a0cm enligt orten", foret(lambda t: -4, nw=10))
        x = foret(lambda t: 3 if -14 <= t < 0 else -4, rain={-12: 2}, nw=10)
        self.assertNotIn("Nysnö", x)

    def test_frost_under_dagen_efter_regn(self):  # Nisekos dal 24 dec 2026: ”ingen frost sedan dess” och −6° kl. 18
        x = foret(lambda t: -4 if t < -2 or t >= 13 else -0.2, rain={3: 1, 4: 1})
        self.assertTrue(x.startswith("Mjukt eller fuktigt på morgonen, hårdnar under dagen. Regn i natt, frost från eftermiddagen."), x)
        self.assertIn("Regn i natt, knappt någon frost sedan dess.", foret(lambda t: -4 if t < -2 else -0.2, rain={3: 1, 4: 1}))

    def test_klar_natt_i_plusgrader_kallas_inte_frost(self):  # Les Contamines dal 26 dec 2026: +8° på kvällen, +2° i gryningen
        x = foret(lambda t: 8 if t < 4 else 1.5 if t < 8 else 6, moln=0)
        self.assertTrue(x.startswith("Hårt på morgonen, mjukare på dagen. Isigt längre i skuggan. Plusgrader i natt, men klar himmel kan ha fryst ytan. Upp till +6° under dagen."), x)

    def test_under_1_mm_regn_raknas_inte(self):  # 25 dec 2026: 0,2 mm på en timme gav ”regn i går, därefter frost”
        x = foret(lambda t: 0 if -14 <= t < -10 else -4, rain={-12: 0.5})
        self.assertTrue(x.startswith("Vanligt vinterföre. Nästan inget töväder på tre dygn."), x)
        self.assertTrue(foret(lambda t: 0 if -14 <= t < -10 else -4, rain={-12: 0.6, -11: 0.6}).startswith("Hårt och isigt. Regn i går"))

    def test_ortens_nysno_tacker_isen(self):  # Nisekos dal 25 dec 2026: 18 cm enligt orten och ”isigt underlag möjligt”
        regn = lambda t: 1 if -30 <= t < -26 else -4
        self.assertIn("Isigt underlag möjligt", foret(regn, rain={-28: 2}, nw=6))
        self.assertNotIn("Isigt", foret(regn, rain={-28: 2}, nw=18))

    def test_gardagens_snofall_namns_dagen_efter(self):  # Furanos topp 27 dec 2026: 50 cm dagen före, bara ”Kallt och torrt”
        self.assertEqual(foret(lambda t: -14, igar=50), "Kallt och torrt, kan kännas trögt. 50\u00a0cm nysnö i går enligt orten. Högst −14° under dagen.")
        self.assertEqual(foret(lambda t: -4, igar=12), "Vanligt vinterföre. 12\u00a0cm nysnö i går enligt orten.")
        self.assertEqual(foret(lambda t: -4, snow={-30: 11}), "Vanligt vinterföre. Ca 11\u00a0cm nysnö i går enligt vädermodellen.")
        self.assertNotIn("nysnö", foret(lambda t: -4, igar=9))
        self.assertNotIn("nysnö", foret(lambda t: -4, snow={-60: 11}))  # bara en dag efteråt
        self.assertNotIn("nysnö", foret(lambda t: 3 if -14 <= t < -8 else -4, igar=30))  # tinat och fruset sedan dess
        self.assertTrue(foret(lambda t: -4, igar=30, nw=6).startswith("Nysnö, mjukt och fint. 6"))  # dagens nysnö går före


class Vaderloggen(unittest.TestCase):
    """Texterna får inte säga emot vädret, för alla orter, höjder och dagar i väderloggen (25 dec 2026).

    Räknas här ur timvärdena, inte med foret():s egna mellanled, så att ett fel där inte döljer sig självt.
    """

    def test_texterna_stammer_med_vadret(self):
        with open(os.path.join(foretkoll.ROOT, "wxlog.json"), encoding="utf-8") as fil:
            log = json.load(fil)
        d1 = dt.date(2026, 11, 20)
        slut = dt.date.fromisoformat(max(log["orts"]["hemsedal"]["topp"]["hours"])[:10])
        days = [d1 + dt.timedelta(days=i) for i in range((slut - d1).days + 1)]
        serier = [(o, lv) + foretkoll.cases(o, lv, days, log, log["keys"])
                  for o in log["orts"] for lv in ("topp", "dal")]
        texter = foretkoll.run_many(SRC, [(m, c) for _, _, m, c in serier])[0]
        fel, n = [], 0
        for (o, lv, m, cs), ts in zip(serier, texter):
            for d, c, x in zip(days, cs, ts):
                if not c or not x:
                    continue
                n += 1
                z = c["w0"] - c["w0"] % H
                bak = [m[z - i * H] for i in range(72, 0, -1) if z - i * H in m]
                dag = [v for _, v in c["hrs"]]
                kallast, varmast = min(v["t"] for v in dag), max(v["t"] for v in dag)
                natt = min(m[t]["t"] for t in range(z - 8 * H, z, H) if t in m)
                regn24 = sum(v["r"] or 0 for v in bak[-24:] if v["t"] >= -2 and (v["r"] or 0) >= 0.2)
                for villkor, vad in (
                    (re.search("ingen frost sedan", x) and kallast < 0, "ingen frost, men minusgrader under dagen"),
                    (re.search("knappt någon frost sedan", x) and kallast <= -1, "knappt någon frost, men minst −1° under dagen"),
                    ("Ingen nattfrost" in x and natt < 0, "ingen nattfrost, men minusgrader på natten"),
                    ("hårdnar" in x and kallast > 2, "hårdnar utan frost"),
                    ("därefter frost" in x and min(v["t"] for v in bak) > -1, "frost som inte fanns"),
                    ("nysnö i går" in x and max(v["t"] for v in bak[-24:]) >= 0.5, "gårdagens nysnö, men plusgrader sedan dess"),
                    ("Inget töväder" in x and max(v["t"] for v in bak) >= 0.5, "inget töväder, men plusgrader"),
                    ("mjukare på dagen" in x and varmast < 0.5, "mjukare utan plusgrader"),
                    (re.search("Isigt underlag|^Hårt", x) and c["nw"] >= 10 and regn24 < 1, "is trots minst 10 cm enligt orten"),
                ):
                    if villkor:
                        fel.append(f"{o} {lv} {d}: {vad}: {x}")
        self.assertGreater(n, 500)
        self.assertEqual(fel, [], "\n" + "\n".join(fel[:20]))


if __name__ == "__main__":
    unittest.main()
