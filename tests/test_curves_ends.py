"""Replay the web stock schedule independently of the generated FreeCAD files."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from curves import ends, plan
from verify_collar_cam import parse_commands

# Last stock location removed on each edge, then the two drill stations.
REGISTER = {
    "05D-09": (62.15, 72.15, 28, 33),
    "03D-06": (72.15, 72.15, 33, 33),
    "03D-07": (52.15, 72.15, 23, 33),
    "02A-03": (70.15, 92.15, 32.5, 43.5),
    "02C-10": (72.15, 72.15, 33, 33),
    "02C-09": (72.15, 72.15, 33, 33),
}
CHEEKS = {"06D-03", "05D-05", "02D-10"}


def parsed(part):
    return list(parse_commands(ends.commands(part)))


class EndCuts(unittest.TestCase):
    def test_present(self):
        self.assertEqual(set(ends.ENDS), REGISTER.keys() | CHEEKS)
        for part, (upper, lower, _, _) in REGISTER.items():
            with self.subTest(part=part):
                a, b, c, d = ends.face(part, parsed(part))
                self.assertEqual([p[2] for p in (a, b, c, d)], [12, 12, 88, 88])
                self.assertEqual([p[1] + 1.5875 for p in (b, d)], [lower, upper])
                for left, right in ((a, b), (c, d)):
                    self.assertAlmostEqual(right[0] - left[1] - 3.175, 12)
        for part in CHEEKS:
            self.assertEqual(
                ends.face(part, parsed(part)), [(-2, 15, 12), (-2, 15, 88)]
            )

    def test_missing(self):
        for part in ends.ENDS:
            with self.assertRaises(ValueError):
                ends.face(part, parsed(part)[:-1])

    def test_corrupt(self):
        for part in ends.ENDS:
            rows = parsed(part)
            rows[-2][1]["X"] += 0.3
            with self.assertRaises(ValueError):
                ends.face(part, rows)

    def test_mirrored_shoulder_loses_riser_bearing(self):
        for name, clearance in (
            ("05D-09", 64.84),
            ("03D-07", 53.21),
            ("02A-03", 73.51),
        ):
            a, b, c, d = ends.face(name, parsed(name))
            self.assertLess(d[1] + 1.5875, clearance)
            self.assertGreater(b[1] + 1.5875, clearance)


def cycle(x):
    clear = ("G0", dict(F=0, Z=12))
    return [
        clear,
        ("G90", {}),
        ("G98", {}),
        ("G0", dict(X=x, Y=0, F=0)),
        ("G81", dict(X=x, Y=0, F=0, R=12, Z=-26)),
        ("G80", {}),
        clear,
        ("G0", dict(Z=12)),
    ]


class EndPilots(unittest.TestCase):
    def test_present(self):
        for part, (_, _, upper, lower) in REGISTER.items():
            for stage, x in (("Upper", upper), ("Lower", lower)):
                self.assertEqual(ends.pilot(part, stage, cycle(x), ends.PARK)["X"], x)
                key = ends.ENDS[part][0]
                joint = plan.pairs(stage == "Upper")[key]
                self.assertEqual(joint["part"], part)
                for a, b, c in zip(joint["front"], joint["seat"], joint["finger"]):
                    self.assertAlmostEqual((a + c) / 2, b, 7)

    def test_missing(self):
        with self.assertRaises(ValueError):
            ends.pilot("05D-09", "Upper", cycle(28), ends.PARK[:-1])
        with self.assertRaises(ValueError):
            ends.pilot("05D-09", "Upper", cycle(28)[:4], ends.PARK)

    def test_corrupt(self):
        for x in (23.25, 33):
            with self.assertRaises(ValueError):
                ends.pilot("03D-07", "Upper", cycle(x), ends.PARK)
        with self.assertRaises(ValueError):
            ends.pilot(
                "03D-07", "Upper", cycle(23), [("G0", dict(Z=10)), *ends.PARK[1:]]
            )
