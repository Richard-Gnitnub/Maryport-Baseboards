"""Independent archive measurements and scope guards for the approved perimeter rules."""

import json
import sys
import unittest
from hashlib import sha256
from itertools import product
from math import sqrt
from unittest.mock import patch

from test_square_cheek_assembly import archive, objects, vertices
from test_square_ends import PANELS, ROOT, file, inspect
from test_western import reliefs

sys.path.insert(0, str(ROOT / "scripts"))
from perimeter_coverage import gate

OLD = ROOT / "sources/Southeast/Curves_Assembly.FCStd"
SOURCE_SHA = "6f99c6f218020266f2842ce3211257f21da5f84b8d7e3e552bd4da79879e7b20"
MODEL = ROOT / "sources/Perimeters/Curves_Assembly.FCStd"
APPROVAL = ROOT / "docs/perimeter-coverage"
SITES = {
    file("Module_C1ACollar02"): (468.12807310928457, 2052),
    file("Module_C2ACollar04"): (468.1280447166087, 1288),
}
PINS = {
    "Collar-chamfer.svg": "380e5c515a5873e567baaeea099d96209b4bb5896a97c6c53e1d4cdb6c9fb1bf",
    "Collar-chamfer.json": "98176a7c3e3357f8a238ccb6c535d5be1c280fad4c1fe3a00cb9278d9e46f0d2",
    "probe.json": "3b953162b66604e1a1f2cf82ab35f8b8eef3d7fc476fdebd20c748a1119fb229",
}


class CollarShoulders(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prev = archive(OLD, SOURCE_SHA)
        cls.current = archive(MODEL)
        cls.review = {k: (APPROVAL / k).read_bytes() for k in PINS}

    def validate_review(self, files):
        self.assertEqual(
            {k: sha256(v).hexdigest() for k, v in files.items()}, PINS, "Approval drift"
        )
        approval = json.loads(files["Collar-chamfer.json"])
        self.assertEqual(approval["probes_sha256"], PINS["probe.json"])
        self.assertEqual(approval["svg_sha256"], PINS["Collar-chamfer.svg"])
        probe = json.loads(files["probe.json"])
        self.assertEqual(probe["section_legs_mm"], [2, 2])
        self.assertEqual(probe["relief_radius_mm"], 4.8)
        self.assertEqual(
            {file(s["collar"]): tuple(s["centre"]) for s in probe["sites"]}, SITES
        )

    def measure(self, name, data):
        x, y = SITES[name]
        old = self.prev[name]
        before, after = reliefs(old), reliefs(data)
        self.assertFalse(before - after, "Lost fixing")
        cylinders = list((after - before).elements())
        self.assertEqual(len(cylinders), 4, "Missing relief")
        axes = set()
        for line in cylinders:
            a, b, _, dx, dy, dz, *_, r = map(float, line.split()[1:])
            self.assertAlmostEqual(r, 4.8, delta=1e-7, msg="Relief radius")
            self.assertEqual((dx, dy, abs(dz)), (0, 0, 1))
            axes.add((round(a - x, 6), round(b - y, 6)))
        self.assertEqual(axes, set(product((-28, 28), repeat=2)))
        # At the shoulder corner the diagonal meets the R4.8 circle first.
        # The top intersection lies on the outer face of the 2 mm transition.
        diagonal = 28 - 4.8 / sqrt(2)
        top = 28 - sqrt(4.8**2 - (28 - 26.2) ** 2)

        def points(u, v, z):
            return {
                (round(x + i * u, 6), round(y + j * v, 6), round(z, 6))
                for i, j in product((-1, 1), repeat=2)
            }

        expected = (vertices(old) - points(24.2, 24.2, 1434)) | points(24.2, 24.2, 1432)
        expected |= points(diagonal, diagonal, 1432 + diagonal - 24.2)
        expected |= points(26.2, top, 1434) | points(top, 26.2, 1434)
        self.assertEqual(vertices(data), expected, "Shoulder vertices")

    def test_present(self):
        self.validate_review(self.review)
        for name in SITES:
            self.measure(name, self.current[name])

    def test_missing(self):
        for name in SITES:
            with self.assertRaisesRegex(AssertionError, "Missing relief"):
                self.measure(name, self.prev[name])

    def test_corrupt(self):
        for k in PINS:
            with self.assertRaisesRegex(AssertionError, "Approval drift"):
                self.validate_review({**self.review, k: self.review[k] + b" "})
        for name in SITES:
            data = self.current[name]
            line = next(iter(reliefs(data) - reliefs(self.prev[name])))
            damaged = line.rsplit(maxsplit=1)[0] + b" 4.4"
            with self.assertRaisesRegex(AssertionError, "Relief radius"):
                self.measure(name, data.replace(line, damaged, 1))


class PreservedAssembly(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parent = archive(OLD, SOURCE_SHA)
        cls.latest = archive(MODEL)

    def compare(self, data):
        self.assertEqual(set(data), set(self.parent), "Assembly inventory")
        self.assertEqual(sum(k.endswith(".brp") for k in data), 372)
        self.assertEqual(len(objects(data)), 647)
        # FreeCAD can add its default shape hasher to a recomputed Part.
        # Keep the entire file mapping and element map of both collars.
        current = objects(data)
        for name, props in current:
            if file(name) in SITES:
                for i, (key, value) in enumerate(props):
                    if key == "Shape":
                        props[i] = (
                            key,
                            value.replace(b'<Part HasherIndex="0" ', b"<Part ", 1),
                        )
        self.assertTrue(current == objects(self.parent), "Groups or placement")
        changed = {
            n for n in self.parent if n != "Document.xml" and data[n] != self.parent[n]
        }
        self.assertEqual(changed, set(SITES), "Unauthorized changes")
        for name in PANELS:
            inspect(name, data[file(name)])

    def test_present(self):
        self.compare(self.latest)

    def test_missing(self):
        for name in (
            *SITES,
            file("Module_C3BWeb02_1"),
            file("Frame_S1LowerFormer"),
            "GuiDocument.xml",
        ):
            with self.assertRaisesRegex(AssertionError, "Assembly inventory"):
                self.compare({k: v for k, v in self.latest.items() if k != name})

    def test_corrupt(self):
        xml = self.latest["Document.xml"]
        bad = xml.replace(
            b'file="Module_C1ACollar02.Shape.brp"',
            b'file="Module_C2ACollar04.Shape.brp"',
            1,
        )
        with self.assertRaisesRegex(AssertionError, "Groups or placement"):
            self.compare({**self.latest, "Document.xml": bad})
        for name, other in (
            ("Module_C1AWeb07_1", "Module_C1AWeb06_1"),
            ("Module_C2AMatingCheek", "Module_C2BMatingCheek"),
            ("Module_C3BLowerFormer", "Module_C3BUpperFormer"),
            ("Module_C1ACollar02", "Module_C1ACollar02"),
        ):
            with self.assertRaisesRegex(AssertionError, "Unauthorized changes"):
                self.compare({**self.latest, file(name): self.parent[file(other)]})


class RevisionCoverage(unittest.TestCase):
    def test_present(self):
        targets = gate.candidates(ROOT)
        self.assertIn(MODEL, targets)
        self.assertNotIn(OLD, targets)
        future = ROOT / "sources/Future/Frame.FCStd"
        with patch.object(
            gate.southeast, "candidates", return_value=[OLD, *targets, future]
        ):
            self.assertIn(future, gate.candidates(ROOT))
        tasks = set(gate.jobs([gate.MODEL, future]))
        for key in (gate.MODEL, future):
            self.assertEqual(
                {kind for path, kind in tasks if path == key} & set(gate.GENERAL),
                {"webs", "collars", "west", "seats"},
            )
        self.assertEqual(
            {mode for path, mode in tasks if path == gate.PREVIOUS}, {"collars"}
        )
        self.assertIn((gate.MODEL, "retained"), tasks)
        self.assertIn((gate.MODEL, "s1"), tasks)
        self.assertNotIn((future, "retained"), tasks)
        workflow = (
            (ROOT / ".github/workflows/regression.yml")
            .read_text()
            .split("  parents:", 1)[0]
        )
        for check in ("square_ends", "southeast", "perimeter_coverage"):
            self.assertIn(f"run: python3 -B scripts/{check}/gate.py ", workflow)

    def test_missing(self):
        for absent in (MODEL, OLD):
            with (
                patch.object(
                    gate.southeast,
                    "candidates",
                    return_value=[k for k in (OLD, MODEL) if k != absent],
                ),
                self.assertRaisesRegex(ValueError, "Missing integrated|C3 baseline"),
            ):
                gate.candidates(ROOT)
        with self.assertRaisesRegex(ValueError, "Western layers"):
            gate.coverage("west", {"surfaces": {"1350": {}, "1450": {}}})
        with self.assertRaisesRegex(ValueError, "Former seats"):
            gate.coverage("seats", {"cheeks": 6, "formers": 14, "corner_seats": 23})
        with self.assertRaisesRegex(ValueError, "Parallel web margins"):
            gate.coverage("webs", {"webs": 47})

    def test_corrupt(self):
        with (
            patch.object(gate, "digest", return_value=gate.digest(MODEL)),
            self.assertRaisesRegex(ValueError, "C3 baseline"),
        ):
            gate.candidates(ROOT)
        with self.assertRaisesRegex(ValueError, "Collar scope"):
            gate.coverage("retained", {"parent": gate.digest(MODEL)})
        with self.assertRaisesRegex(ValueError, "Collar inventory"):
            gate.coverage("collars", {"square": {"C1A": {}, "C2B": {}}})
        with self.assertRaisesRegex(ValueError, "Unknown audit"):
            gate.coverage("unclassified", {})
