"""MP-GEO-003. Item 4 review plans and retained curved joints."""

import re
import sys
import unittest
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from square_collar.viewer.build import native_record, render, reviewed, verify

KIT = ROOT / "sources/SquareCollar"
SITES = {
    "C1A": ("C1-02", 468.128073, 2052, "09D-02"),
    "C2A": ("C2-04", 468.128045, 1288, "02D-02"),
}


class SquareViewer(unittest.TestCase):
    def setUp(self):
        self.page = (KIT / "Curves.html").read_bytes()
        self.digest = sha256((KIT / "Curves_Assembly.FCStd").read_bytes()).hexdigest()
        self.record = native_record(self.page)

    def test_present(self):
        self.assertTrue(render(self.record, self.digest) == self.page, "Viewer replay")
        self.assertEqual(self.page.count(b'href="Curves_Assembly.FCStd"'), 1)
        self.assertNotIn(b"<script src=", self.page)
        runs = self.record["runs"]
        self.assertEqual(sum(len(r["ends"]) for r in runs.values()), 15)
        self.assertEqual({m for m, row in runs.items() if "collar" in row}, set(SITES))
        for module, (label, x, y, retired) in SITES.items():
            row = runs[module]
            item = row["collar"]
            self.assertEqual(item["id"], label)
            self.assertNotIn(retired, {p["id"] for p in row["parts"]})
            for role, top, bottom, half in (
                ("sleeve", 1438, 1362, 33),
                ("leg", 1438, 0, 20),
            ):
                for got, expected in zip(
                    item[role]["box"],
                    [x - half, y - half, bottom, x + half, y + half, top],
                    strict=True,
                ):
                    self.assertAlmostEqual(got, expected, places=5)
            for cut, count in (
                ("Sleeve", 2),
                ("Bolts", 2),
                ("Flange", 6),
                ("Opening", 0),
            ):
                self.assertEqual(item["sleeve"][cut].count("M"), count)
                self.assertEqual(item["leg"][cut].count("M"), 2)

    def test_missing(self):
        for module in SITES:
            for key in ("Sleeve", "Flange", "Bolts", "Opening"):
                with (
                    self.subTest(module=module, cut=key),
                    self.assertRaisesRegex(ValueError, "Collar inventory"),
                ):
                    bad = deepcopy(self.record)
                    del bad["runs"][module]["collar"]["sleeve"][key]
                    verify(bad, self.digest)
            with self.assertRaisesRegex(ValueError, "Missing collar"):
                bad = deepcopy(self.record)
                del bad["runs"][module]["collar"]
                verify(bad, self.digest)
            with self.assertRaisesRegex(ValueError, "Flange outline"):
                bad = deepcopy(self.record)
                item = bad["runs"][module]["collar"]["sleeve"]
                rings = re.findall("M[^Z]+Z", item["Flange"])
                rings.remove(next(r for r in rings if r.count(",") > 8))
                item["Flange"] = "".join(rings)
                verify(bad, self.digest)
        with self.assertRaisesRegex(ValueError, "Retained web joint"):
            bad = deepcopy(self.record)
            del bad["runs"]["C2A"]["ends"]["08"]
            verify(bad, self.digest)

    def test_corrupt(self):
        for module, (_, _, _, retired) in SITES.items():
            for part, field, reason in (
                ("leg", "Sleeve", "Leg bore"),
                ("sleeve", "Sleeve", "Sleeve outline"),
                ("sleeve", "Bolts", "Leg bolt paths"),
                ("sleeve", "Flange", "Flange outline"),
            ):
                with (
                    self.subTest(module=module, part=part, field=field),
                    self.assertRaisesRegex(ValueError, reason),
                ):
                    bad = deepcopy(self.record)
                    obj = bad["runs"][module]["collar"][part]
                    obj[field] = re.sub(
                        r"[0-9.]+(?=,)", lambda m: str(float(m[0]) + 1), obj[field]
                    )
                    verify(bad, self.digest)
            previous = reviewed()["runs"][module]["parts"]
            with self.assertRaisesRegex(ValueError, "Part inventory"):
                bad = deepcopy(self.record)
                bad["runs"][module]["parts"].append(
                    next(p for p in previous if p["id"] == retired)
                )
                verify(bad, self.digest)
            for layer, error in (("Lower", "Lower opening"), ("Upper", "Former pilot")):
                with (
                    self.subTest(module=module, layer=layer),
                    self.assertRaisesRegex(ValueError, error),
                ):
                    bad = deepcopy(self.record)
                    old = next(p for p in previous if p["name"] == layer + "Former")
                    target = next(
                        p
                        for p in bad["runs"][module]["parts"]
                        if p["name"] == layer + "Former"
                    )
                    target[layer] = old[layer]
                    verify(bad, self.digest)
        with self.assertRaisesRegex(ValueError, "Assembly identity"):
            verify(self.record, "0" * 64)


if __name__ == "__main__":
    unittest.main()
