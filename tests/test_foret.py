#!/usr/bin/env python3
"""Förets logik på påhittat väder (24 dec 2026): python3 tests/test_foret.py (kräver node, under en sekund).

Kontrollerar resonemanget, inte gränserna: hårt före kräver att snön tinat och sedan frusit om, snö ovanpå
räknas, regn anges med regnets dag, och ortens nysnö gäller inte där det regnat. Kör vid varje ändring av
foret() i index.html, tillsammans med scripts/foretkoll.py och scripts/rapportkoll.py.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import foretkoll  # noqa: E402

H = 3600000
DAG0 = 1798070400000  # 24 dec 2026 kl. 00 i ortens tid
SRC = foretkoll.foret_src()


def foret(temp, snow=(), rain=(), nw=0, kl=9):
    """temp(t) = temperaturen t timmar från 24 dec kl. 00; snow och rain = {timme: mängd}."""
    snow, rain = dict(snow), dict(rain)
    m = {DAG0 + t * H: {"t": temp(t), "s": snow.get(t, 0), "r": rain.get(t, 0), "c": 80, "w": 2}
         for t in range(-24 * 24, 24)}
    w0 = DAG0 + kl * H
    hrs = [[t, m[t]] for t in range(w0, DAG0 + 16 * H, H)]
    return foretkoll.run(SRC, (m, [{"w0": w0, "hrs": hrs, "lat": 45.8, "nw": nw}]))[0]


def varm_dag(t):
    return 2 if 10 <= t < 17 else -4


class Foret(unittest.TestCase):
    def test_varm_dag_efter_kyla_ar_inte_hart(self):
        x = foret(varm_dag)
        self.assertTrue(x.startswith("Vanligt vinterföre, mjukare senare. Inga plusgrader på tre dygn."), x)
        self.assertIn("Upp till +2°", x)
        self.assertNotIn("Isigt", x)

    def test_plusgrader_samma_morgon_gor_inte_snon_hard(self):
        x = foret(lambda t: 2 if 7 <= t < 17 else -4)
        self.assertIn("plusgrader först i dag", x)

    def test_tining_och_frost_ar_hart(self):
        x = foret(lambda t: 3 if -14 <= t < -8 else varm_dag(t))
        self.assertTrue(x.startswith("Hårt på morgonen, mjukare senare. Plusgrader i går, därefter frost."), x)

    def test_skalet_ar_den_varma_dagen_inte_en_enstaka_timme(self):
        x = foret(lambda t: 3 if -14 <= t < -8 else 0.5 if t == 6 else varm_dag(t))
        self.assertIn("Plusgrader i går, därefter frost.", x)

    def test_mitt_pa_dagen_ar_morgonen_forbi(self):
        tinat = lambda t: 4 if -14 <= t < -8 or 10 <= t < 17 else 1 if 6 <= t < 10 else -4
        self.assertTrue(foret(tinat, kl=12).startswith("Mjukare nu efter en hård morgon. Plusgrader i går"), foret(tinat, kl=12))
        x = foret(lambda t: 4 if t >= 7 else -4, kl=14)  # frosten kl. 3–6 är fler än sex timmar bort
        self.assertNotIn("Ingen nattfrost", x)
        self.assertTrue(x.startswith("Vanligt vinterföre, mjukare nu."), x)

    def test_ingen_nattfrost_ar_mjukt(self):
        self.assertIn("Ingen nattfrost", foret(lambda t: 3 if t >= -14 else -4))

    def test_sno_ovanpa_tacker_den_harda_ytan(self):
        tinat = lambda t: 3 if -62 <= t < -56 else -4  # 21 dec på dagen
        self.assertTrue(foret(tinat).startswith("Hårt och isigt. Plusgrader för tre dagar sedan"))
        x = foret(tinat, snow={-40 + i: 2 for i in range(6)})
        self.assertTrue(x.startswith("Vanligt vinterföre. Ca 12\u00a0cm snö efter plusgraderna"), x)

    def test_regn_anges_med_regnets_dag(self):
        varmt = lambda t: 3 if -62 <= t < -56 or -14 <= t < -8 else -4
        x = foret(varmt, rain={-60: 3})
        self.assertTrue(x.startswith("Hårt och isigt. Plusgrader i går"), x)
        self.assertTrue(foret(varmt, rain={-12: 3}).startswith("Hårt och isigt. Regn i går"))

    def test_ortens_nysno_galler_inte_dar_det_regnat(self):
        self.assertIn("10\u00a0cm enligt orten", foret(lambda t: -4, nw=10))
        x = foret(lambda t: 3 if -14 <= t < 0 else -4, rain={-12: 2}, nw=10)
        self.assertNotIn("Nysnö", x)


if __name__ == "__main__":
    unittest.main()
