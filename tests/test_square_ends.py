"""Independent end witnesses in local axes, plus drawing and future-coverage controls."""

import sys
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from test_square_cheek_assembly import archive, objects
from test_western_webs import vertices

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from parallel_web.spacing import CHEEKS, SEAMS
from square_ends import gate, verify_views

BASE_SHA = "30bf3f7f8c89d67b392eb8b13372cd0001c8c73030f50021f401eb22a9fa8575"
MODEL = ROOT / gate.MODEL
DOC = ROOT / "docs/square-ends"
PANELS = CHEEKS | SEAMS
NORTH = "Frame_S1JoinC1_S1"
SOUTH = "Frame_S1JoinS1_C2"
EPS = 1e-5


def file(name):
    return name + ".Shape.brp"


def measure(name, points, normal, expected):
    """Check complete station lists on both faces, including intermediate notches."""
    a, b = normal
    local = [(a * x + b * y, b * x - a * y, z) for x, y, z in points]
    offsets = [u for u, _, _ in local]
    faces = min(offsets), max(offsets)
    if abs(faces[1] - faces[0] - 12) > EPS:
        raise ValueError("Panel thickness " + name)
    for level in (1350, 1450, None):
        sides = []
        for f in faces:
            run = sorted(
                v
                for u, v, z in local
                if abs(f - u) < EPS and (level is None or z == level)
            )
            if not run or (level and len(run) != expected):
                raise ValueError("Missing end or shoulder " + name)
            sides.append(run if level else [run[0], run[-1]])
        if any(abs(p - q) > EPS for p, q in zip(*sides, strict=True)):
            raise ValueError("Sloped crosscut " + name)


def inspect(name, data):
    count = 8 if name in SEAMS else (6 if name.startswith("Module_C2") else 4)
    measure(name, vertices(data), PANELS[name][0], count)


class Crosscuts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.current = archive(MODEL)
        cls.old = archive(ROOT / gate.BASE, BASE_SHA)

    def check(self, data):
        nodes = ET.fromstring(data["Document.xml"]).find("ObjectData")
        roles = {
            o.get("name"): p.get("value")
            for o in nodes
            if (p := o.find('Properties/Property[@name="Role"]/String')) is not None
        }
        panels = {
            k for k, r in roles.items() if r in ("Seam panel", "Module mating cheek")
        }
        self.assertEqual(panels, set(PANELS), "Panel coverage")
        self.assertEqual(len(panels), 22)
        for name in sorted(panels):
            self.assertIn(file(name), data, "Panel missing")
            inspect(name, data[file(name)])

    def test_present(self):
        self.check(self.current)
        self.assertTrue(
            objects(self.current) == objects(self.old),
            "Objects, placement or visibility",
        )
        changed = {
            file(k)
            for k in (NORTH, SOUTH, "Frame_S1LowerFormer", "Frame_S1UpperFormer")
        }
        changed.update(
            file("Module_C3" + s + role)
            for s in "AB"
            for role in ("MatingCheek", "UpperFormer", "LowerFormer")
        )
        self.assertEqual(set(self.current), set(self.old))
        self.assertEqual(
            {
                k
                for k in self.old
                if k != "Document.xml" and self.old[k] != self.current[k]
            },
            changed,
        )

    def test_missing(self):
        missing = self.current.copy()
        del missing[file(NORTH)]
        with self.assertRaisesRegex(AssertionError, "Panel missing"):
            self.check(missing)

    def test_corrupt(self):
        # Preserve the actual missed bevels as permanent negative controls.
        for name in (NORTH, SOUTH, "Module_C3AMatingCheek", "Module_C3BMatingCheek"):
            with (
                self.subTest(name=name),
                self.assertRaisesRegex(ValueError, "Sloped crosscut"),
            ):
                inspect(name, self.old[file(name)])
        # A future panel with square tips but a single skewed internal notch.
        sample = {
            (x, y, z) for x in (0, 30, 56, 100) for y in (0, 12) for z in (1350, 1450)
        }
        measure("new", sample, (0, 1), 4)
        sample.remove((30, 12, 1350))
        sample.add((30.2, 12, 1350))
        with self.assertRaisesRegex(ValueError, "Sloped crosscut"):
            measure("new", sample, (0, 1), 4)


class Seats(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parent = archive(ROOT / gate.BASE, BASE_SHA)
        cls.data = archive(MODEL)

    def check(self, data):
        for layer, z in [("Lower", 1350), ("Upper", 1450)]:
            rail = vertices(data[file("Frame_S1" + layer + "Former")])
            for panel, mate, bounds, pilot in [
                (NORTH, "Module_C1AJoinC1_S1_1", (1993, 2005), 432.770675),
                (SOUTH, "Module_C2AJoinS1_C2_1", (1335, 1347), 432.770925),
            ]:
                tip = max(x for x, y, h in vertices(self.parent[file(mate)]))
                for points in (rail, vertices(data[file(panel)])):
                    for y in bounds:
                        xs = [x for x, v, h in points if abs(v - y) < EPS and h == z]
                        for expected in (tip, pilot - 13, pilot + 13):
                            self.assertTrue(
                                any(abs(x - expected) < EPS for x in xs),
                                "S1 contact or pilot centre",
                            )
            # C3 rear datum from the item 6 body face. Use the cheek axis,
            # never global Y. A 0.012 mm gap is required at both seats.
            ax, ay = 0.01596695514965222, 0.9998725200460552
            for side in "AB":
                for part, offset in [("MatingCheek", 0), (layer + "Former", 0.012)]:
                    pts = vertices(data[file("Module_C3" + side + part)])
                    station = (47 if z == 1350 else 23) - offset
                    ends = [
                        (x, y)
                        for x, y, h in pts
                        if h == z
                        and abs(
                            (x - 2195.0319339102994) * ax
                            + (y - 13.999745040091938) * ay
                            - station
                        )
                        < EPS
                    ]
                    self.assertEqual(len(ends), 2, "C3 seat")
                    width = abs(
                        (ends[0][0] - ends[1][0]) * ay - (ends[0][1] - ends[1][1]) * ax
                    )
                    self.assertAlmostEqual(width, 12 + offset, delta=EPS)

    def test_present(self):
        self.check(self.data)

    def test_missing(self):
        missing = self.data.copy()
        del missing[file("Frame_S1UpperFormer")]
        with self.assertRaisesRegex(KeyError, "Frame_S1UpperFormer"):
            self.check(missing)

    def test_corrupt(self):
        for key, msg in [
            ("Frame_S1LowerFormer", "S1 contact"),
            ("Module_C3BUpperFormer", "C3 seat"),
        ]:
            with self.subTest(name=key), self.assertRaisesRegex(AssertionError, msg):
                self.check({**self.data, file(key): self.parent[file(key)]})


class EndViews(unittest.TestCase):
    def check(self, doc, name):
        verify_views.test(doc, name, (BASE_SHA, sha256(MODEL.read_bytes()).hexdigest()))

    def test_present(self):
        for name in ("S1", "C3"):
            self.check(ET.parse(DOC / (name + ".svg")).getroot(), name)
        doc = ET.parse(DOC / "Western.svg").getroot()
        self.assertIn(sha256(MODEL.read_bytes()).hexdigest(), doc.find("{*}desc").text)
        self.assertEqual(len(doc.findall(".//*[@data-rim]")), 25)

    def test_missing(self):
        doc = ET.parse(DOC / "S1.svg").getroot()
        del doc.findall(".//*[@data-end]")[-1].attrib["data-end"]
        with self.assertRaisesRegex(ValueError, "Missing profile"):
            self.check(doc, "S1")

    def test_corrupt(self):
        doc = ET.parse(DOC / "C3.svg").getroot()
        node = doc.findall(".//*[@data-profile]")[-1]
        x, y = verify_views.points(node)[-1]
        node.set("d", node.get("d").rsplit("L", 1)[0] + f"L{x} {y + 1}")
        with self.assertRaisesRegex(ValueError, "End profile"):
            self.check(doc, "C3")


class FutureCoverage(unittest.TestCase):
    def test_present(self):
        self.assertIn(MODEL, gate.candidates(ROOT))
        workflow = (ROOT / ".github/workflows/regression.yml").read_text()
        self.assertIn(
            "python3 -B scripts/square_ends/gate.py", workflow.split("  parents:", 1)[0]
        )
        with TemporaryDirectory() as temp:
            # A new file without the customary assembly name remains in scope.
            path = Path(temp) / "next.FCStd"
            with ZipFile(path, "w") as z:
                z.writestr("Document.xml", b'<String value="Seam panel"/>')
            self.assertTrue(gate.applies(path))

    def test_missing(self):
        with TemporaryDirectory() as temp:
            p = Path(temp) / gate.HISTORY
            p.parent.mkdir(parents=True)
            p.write_bytes((ROOT / gate.HISTORY).read_bytes())
            with self.assertRaisesRegex(ValueError, "Historical reference"):
                gate.candidates(Path(temp))

    def test_corrupt(self):
        # A candidate cannot exempt itself by adding a newly generated hash.
        with TemporaryDirectory() as temp:
            p = Path(temp) / gate.HISTORY
            p.parent.mkdir(parents=True)
            p.write_text(
                '{"sources/SquareEnds/Curves_Assembly.FCStd":"'
                + gate.digest(MODEL)
                + '"}'
            )
            with self.assertRaisesRegex(ValueError, "Historical register"):
                gate.candidates(Path(temp))
