"""MP-GEO-002. Retain every other joint when C2A Web 08 moves parallel to its cheek."""

import re
import sys
import unittest
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from parallel_web.viewer.build import native_record, render, retained, verify

KIT = ROOT / "sources/ParallelWeb"
MODEL = KIT / "Curves_Assembly.FCStd"
PAGE = KIT / "Curves.html"


class ParallelViewer(unittest.TestCase):
    def setUp(self):
        self.page = PAGE.read_bytes()
        self.record = native_record(self.page)
        self.digest = sha256(MODEL.read_bytes()).hexdigest()

    def test_present(self):
        self.assertTrue(render(self.record, self.digest) == self.page, "Changed viewer")
        self.assertEqual(self.page.count(b'href="Curves_Assembly.FCStd"'), 1)
        self.assertNotIn(b"<script src=", self.page)
        a = self.record["runs"]["C2A"]["ends"]["08"]
        b = self.record["runs"]["C2B"]["ends"]["03"]
        marks = verify(self.record, self.digest)
        self.assertEqual(set(marks), {"C2A08", "C2B03"})
        self.assertEqual(
            marks["C2A08"],
            {
                "gap": 50,
                "cheek": "05D-05",
                "from": [575, 646.623312],
                "to": [575, 696.623312],
            },
        )
        self.assertEqual(
            marks["C2B03"],
            {
                "gap": 18.364326,
                "cheek": "06D-01",
                "from": [649.247009, 622.623312],
                "to": [661.5, 608.944398],
            },
        )
        self.assertEqual(a["tip"], [601.027027, 702.623312])
        self.assertEqual(b["tip"], [667.5, 608.944398])
        self.assertEqual(self.record["runs"]["C2B"], retained()["runs"]["C2B"])
        for layer, centres, screw in (("Upper", [10, 40], 25), ("Lower", [10, 56], 33)):
            self.assertEqual([round(p[0], 4) for p in a[layer]["fingers"]], centres)
            self.assertEqual([round(x, 4) for x in a[layer]["pilots"]], [screw])
            self.assertAlmostEqual(a[layer]["inset"], 2.0, places=4)
        self.assertEqual(
            sum(len(row["ends"]) for row in self.record["runs"].values()), 15
        )

    def test_missing(self):
        for module, number in (("C2A", "08"), ("C2B", "03"), ("C3B", "02")):
            with (
                self.subTest(module=module),
                self.assertRaisesRegex(ValueError, "End inventory"),
            ):
                bad = deepcopy(self.record)
                del bad["runs"][module]["ends"][number]
                verify(bad, self.digest)
        for field in ("Upper", "Lower", "context"):
            with (
                self.subTest(field=field),
                self.assertRaisesRegex(ValueError, "Part fields"),
            ):
                bad = deepcopy(self.record)
                del next(p for p in bad["runs"]["C2A"]["parts"] if p["id"] == "01A-05")[
                    field
                ]
                verify(bad, self.digest)
        with self.assertRaisesRegex(ValueError, "Invalid SVG"):
            bad = deepcopy(self.record)
            next(p for p in bad["runs"]["C2A"]["parts"] if p["name"] == "Web02_1")[
                "Lower"
            ] = ""
            verify(bad, self.digest)
        with self.assertRaisesRegex(ValueError, "Former slot"):
            bad = deepcopy(self.record)
            part = next(
                p for p in bad["runs"]["C2A"]["parts"] if p["name"] == "UpperFormer"
            )
            slots = re.findall(r"M[^Z]+Z", part["Upper"])

            def is_rear_slot(slot):
                points = re.findall(r"([0-9.]+),-([0-9.]+)", slot)
                return bool(points) and all(
                    abs(float(x) - 561.027027) < 7 and abs(float(y) - 702.623312) < 7
                    for x, y in points
                )

            (cut,) = [slot for slot in slots if is_rear_slot(slot)]
            part["Upper"] = part["Upper"].replace(cut, "")
            verify(bad, self.digest)

    def test_corrupt(self):
        for module, number, dimension in (
            ("C2A", "08", 1),
            ("C2A", "08", 0),
            ("C2B", "03", 0),
        ):
            with (
                self.subTest(tip=module + number, axis=dimension),
                self.assertRaisesRegex(ValueError, "Tip"),
            ):
                bad = deepcopy(self.record)
                bad["runs"][module]["ends"][number]["tip"][dimension] += 1
                verify(bad, self.digest)
        with self.assertRaisesRegex(ValueError, "Pilot"):
            bad = deepcopy(self.record)
            bad["runs"]["C2A"]["ends"]["08"]["Lower"]["pilots"][0] -= 8
            verify(bad, self.digest)
        with self.assertRaisesRegex(ValueError, "Finger section"):
            bad = deepcopy(self.record)
            part = next(p for p in bad["runs"]["C2A"]["parts"] if p["id"] == "01A-05")
            part["Upper"] = re.sub(
                r"(?<=,)-[0-9.]+", lambda m: f"{float(m[0]) - 1:.3f}", part["Upper"]
            )
            verify(bad, self.digest)
        with self.assertRaisesRegex(ValueError, "Stale section"):
            bad = deepcopy(self.record)
            name = "LowerFormer"
            previous = next(
                p for p in retained()["runs"]["C2A"]["parts"] if p["name"] == name
            )
            next(p for p in bad["runs"]["C2A"]["parts"] if p["name"] == name)[
                "Lower"
            ] = previous["Lower"]
            verify(bad, self.digest)
        for name in ("Perimeter03_1", "Web01_1", "Web02_1"):
            with (
                self.subTest(crossing=name),
                self.assertRaisesRegex(ValueError, "Moved crossing profile"),
            ):
                bad = deepcopy(self.record)
                previous = next(
                    p for p in retained()["runs"]["C2A"]["parts"] if p["name"] == name
                )
                next(p for p in bad["runs"]["C2A"]["parts"] if p["name"] == name)[
                    "context"
                ] = previous["context"]
                verify(bad, self.digest)
        with self.assertRaisesRegex(ValueError, "Obsolete Web 08 cut"):
            bad = deepcopy(self.record)
            prior = next(
                p
                for p in retained()["runs"]["C2A"]["parts"]
                if p["name"] == "UpperFormer"
            )
            old = [
                s
                for s in re.findall(r"M[^Z]+Z", prior["Upper"])
                if all(
                    abs(float(x) - 612.5) < 7 and abs(float(y) - 667.5) < 7
                    for x, y in re.findall(r"([0-9.]+),-([0-9.]+)", s)
                )
            ]
            self.assertEqual(len(old), 1)
            next(p for p in bad["runs"]["C2A"]["parts"] if p["name"] == "UpperFormer")[
                "Upper"
            ] += old[0]
            verify(bad, self.digest)
        with self.assertRaisesRegex(ValueError, "Retained section"):
            bad = deepcopy(self.record)
            next(p for p in bad["runs"]["C2B"]["parts"] if p["id"] == "02A-03")[
                "context"
            ] = ""
            verify(bad, self.digest)
        with self.assertRaisesRegex(ValueError, "Native identity"):
            bad = deepcopy(self.record)
            bad["sha"] = "0" * 64
            verify(bad, self.digest)


if __name__ == "__main__":
    unittest.main()
