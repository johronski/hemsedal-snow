#!/usr/bin/env python3
"""Test av scripts/samla_tomamu.py utan nät: python3 tests/test_samla_tomamu.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import samla_tomamu as s  # noqa: E402

CELL = '<div class="condition-item-name">{}</div><div class="flex">{}</div>'
VAL = '<div class="condition-item-detail en{}">{}<div class="condition-item-unit">cm</div></div>'
PAGE = ('<section><div class="condition-update">2027.1.2 9:07 update</div>'
        + CELL.format('Snow depth <br class="sp">(Summit / Base)', VAL.format("", 107) + "/" + VAL.format(" pl0", 76))
        + CELL.format('24-hour <br class="sp">snowfall', VAL.format("", "26㎝"))
        + '<div class="condition-item-name">Snow Quality</div><div class="quality-items flex"><div class="quality-item">Powder</div></div></section>')


class Tomamu(unittest.TestCase):
    def test_laser_och_sparar(self):
        a = s.parse(PAGE)
        self.assertEqual(a, {"new24": 26, "slope": 107, "slope2": 76, "quality": "Powder", "updated": "2027-01-02 09:07"})
        log = {"dagar": {}}
        self.assertTrue(s.add(log, a))
        self.assertFalse(s.add(log, {**a, "updated": "2027-01-02 10:07"}))  # bara klockslaget: ingen ny commit
        s.add(log, {**a, "new24": 3, "slope": 108})
        self.assertEqual((log["dagar"]["2027-01-02"]["new24"], log["dagar"]["2027-01-02"]["slope"]), (26, 108))

    def test_saknat_varde_sparas_inte(self):
        for bort in ("24-hour", "Snow depth", "2027.1.2"):
            with self.assertRaises(ValueError):
                s.parse(PAGE.replace(bort, ""))


if __name__ == "__main__":
    unittest.main()
