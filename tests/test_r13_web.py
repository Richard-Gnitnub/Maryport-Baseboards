"""MP-GEO-002. Recover the R12 conflicts, then measure the corrected sweeps."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from r13 import web


class WebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reference = web.read_profiles(web.SOURCE)

    def setUp(self):
        self.plan = web.plan()
        self.profiles = self.reference.copy()
        self.cuts = {key: (row["xy"], -12, 3.175) for key, row in self.plan.items()}

    def test_missing(self):
        # Reproduce the original condition, with only the tangent profile passes.
        fit = web.measure(self.profiles, {})
        self.assertEqual((45, 180, 360), (fit["failed_crossings"], fit["uncut_roots"],
                                         fit["interference_samples"]))
        self.cuts.pop("01A-05/02A-04/0")
        with self.assertRaisesRegex(ValueError, "Half-lap obstruction"):
            web.check_fit(self.profiles, self.cuts)

    def test_present(self):
        # Independent inventory from the 45 historical solid intersections,
        # sorted by web, mate, root number and crossing XYZ to four decimals.
        keys = sorted((p["part"], p["mate"], p["side"], *(round(x, 4) for x in p["crossing"]))
                      for p in self.plan.values())
        self.assertEqual("e8ecb29e5a0963b33a920d10d95a6b2cc078505482f670924ef574fc0f8ff615",
                         sha256(json.dumps(keys).encode()).hexdigest())
        # Independent sheet projection from R12 paired sample coordinates.
        # Scale the offsets of 5.8 and 0.2 mm to 5 and 1 mm on the open side.
        coordinates = sorted((key, *(round(x, 4) for x in row["xy"]))
                             for key, row in self.plan.items())
        self.assertEqual("5f214159bae6f08da64b92a35f5211d4098013e2a36d6e725aff94c0489c5d84",
                         sha256(json.dumps(coordinates).encode()).hexdigest())
        self.assertEqual(46, len({p["part"] for p in self.plan.values()}))
        self.assertEqual(16, len({p["blank"] for p in self.plan.values()}))
        first = self.plan["01A-05/02A-04/0"]
        self.assertEqual((440, 667.5, 1399), first["centre"])
        self.assertAlmostEqual(first["xy"][0], 202.510019, places=6)
        self.assertAlmostEqual(first["xy"][1], 1082.183, places=6)
        self.assertEqual((445, 662.5, 1401), self.plan["02A-04/01A-05/0"]["centre"])
        fit = web.check_fit(self.profiles, self.cuts)
        self.assertEqual((45, 180, 360, 0),
                         (fit["crossings"], fit["roots"], fit["samples"], fit["interference_samples"]))
        self.assertAlmostEqual(fit["minimum_root_coverage_mm"], 0.173286, places=5)

    def test_corrupt(self):
        key = "01A-05/02A-04/0"
        (x, y), z, diameter = self.cuts[key]
        for damaged in [((x - 1, y), z, diameter), ((x, y), -11, diameter), ((x, y), z, 2.0)]:
            with self.subTest(damaged=damaged), self.assertRaisesRegex(ValueError, "Half-lap obstruction"):
                web.check_fit(self.profiles, {**self.cuts, key: damaged})
        # Both clear the obstruction while damaging the retained wall.
        for damaged in [((x, y), z, 4.0), ((x, y + 0.05), z, diameter)]:
            with self.subTest(damaged=damaged), self.assertRaisesRegex(ValueError, "outside nominal relief"):
                web.check_fit(self.profiles, {**self.cuts, key: damaged})
        self.profiles["01A-05"] = []
        with self.assertRaisesRegex(ValueError, "Missing full-depth profile tangent"):
            web.check_fit(self.profiles, self.cuts)
