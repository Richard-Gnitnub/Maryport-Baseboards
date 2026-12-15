"""Independent cutter witnesses for the front S1 joint and the retired facing."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from flush import cheeks

# Leading tangents in reviewed R14 sheet space, 3.175 mm tool plus 0.035 mm stock.
EDGES = {"06D-11": (18.3695931, 873.317), "07D-01": (18.36962138, 20.01)}


def passes(part):
    x, y = EDGES[part]
    return [
        f"G0 X{x} Y{y} Z10\nG1 Z{z}\nG1 X{x} Y{y + 100}\nG0 Z10\n"
        for z in (-1.5, -3, -4.5, -6, -7.5, -9, -10.5, -12)
    ]


class CheekTests(unittest.TestCase):
    def test_present(self):
        for part, (x, _) in EDGES.items():
            with self.subTest(part=part):
                result = cheeks.coverage(part, "".join(passes(part)))
                self.assertEqual(
                    result["levels_mm"], [-1.5, -3, -4.5, -6, -7.5, -9, -10.5, -12]
                )
                self.assertAlmostEqual(result["tangent_x_mm"], x, places=6)

    def test_missing(self):
        for part in EDGES:
            for index in range(8):
                with self.subTest(part=part, level=index):
                    path = passes(part)
                    del path[index]
                    with self.assertRaisesRegex(
                        ValueError, "Missing cheek profile pass"
                    ):
                        cheeks.coverage(part, "".join(path))

    def test_corrupt(self):
        for part, (x, y) in EDGES.items():
            # A single pass retaining the old central notch ruins the glue edge.
            path = passes(part)
            path[4] = (
                f"G0 X{x} Y{y} Z10\nG1 Z-7.5\nG1 Y{y + 39.1225}\nG1 X30.39086\n"
                f"G1 Y{y + 60.8775}\nG1 X{x}\nG1 Y{y + 100}\nG0 Z10\n"
            )
            with self.assertRaisesRegex(ValueError, "Profile cuts restored cheek"):
                cheeks.coverage(part, "".join(path))

    def test_lost_finishing_allowance(self):
        for part, (x, _) in EDGES.items():
            raw = "".join(passes(part)).replace(f"X{x}", f"X{x + 0.035}")
            with self.assertRaisesRegex(ValueError, "Profile cuts restored cheek"):
                cheeks.coverage(part, raw)


class FacingTests(unittest.TestCase):
    def setUp(self):
        self.before = {
            "FixturePark": "G0 X303.5 Y5 Z10\n",
            "ApprovedBores002": "G1 Z-12\n",
            "Tabs02D_03": "G1 X295\n",
            "Tabs02D_04": "G1 X353.307\n",
            "Tabs02D_05": "G1 X460\n",
        }
        self.after = self.before.copy()
        del self.after["Tabs02D_04"]

    def test_present(self):
        self.assertEqual(
            cheeks.retained("02D-04", self.before, self.after),
            {"removed": "Tabs02D_04"},
        )

    def test_missing(self):
        with self.assertRaisesRegex(ValueError, "Changed S1 operations"):
            cheeks.retained("02D-04", self.before, self.before)

    def test_corrupt(self):
        for name in self.after:
            with self.subTest(name=name):
                damaged = self.after.copy()
                del damaged[name]
                with self.assertRaisesRegex(ValueError, "Changed S1 operations"):
                    cheeks.retained("02D-04", self.before, damaged)

    def test_moved_park(self):
        with self.assertRaisesRegex(ValueError, "motion changed"):
            cheeks.retained(
                "02D-04",
                self.before,
                dict(self.after, FixturePark="G0 X304.5 Y5 Z10\n"),
            )
