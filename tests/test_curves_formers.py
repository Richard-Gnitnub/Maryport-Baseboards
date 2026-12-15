"""Independent witnesses for corner nests, finger cuts, tabs, flip and T4 access."""

import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from curves import former_profile as profile
from curves import former_seats as seats
from curves import former_slots as slots
from s1 import finishing, sweep


class SocketTests(unittest.TestCase):
    def test_present(self):
        # Every existing socket appears on three independent R12 drawing planes.
        self.assertEqual(
            sum(len(layer) for data in slots.drawings().values() for layer in data.values()), 186
        )
        self.assertEqual(len(slots.SHEETS), 10)
        self.assertEqual(sum(len(slots.stations(p)) for p in slots.PRIOR), 74)
        for part, expected in (
            ("03A-01", (487.900054, 2450, 12, 12)),
            ("04A-01", (497.900054, 2450, 12, 12)),
            ("06A-01", (501.238876, 890, 12, 12)),
            ("09A-01", (667.5, 554.944398, 12, 12)),
        ):
            self.assertTrue(
                any(math.dist(p, expected) < 1e-6 for p in slots.stations(part).values())
            )
        for part in slots.PRIOR:
            for station in slots.stations(part).values():
                layers = sweep.tracks("\n".join(slots.commands(part, station)))
                self.assertEqual(list(layers), [-1.5, -3, -4.5, -6, -7.5, -9, -10.5, -12])
                for chains in layers.values():
                    _, corners, error = slots.registration(part, station, chains)
                    self.assertEqual(len(corners), 4)
                    self.assertLessEqual(error, 2.0e-6)

    def test_missing(self):
        # Simulate the pre-repair CAM. The profiling pass misses every C1B finger.
        path = "G0 X5 Y5 Z10\nG1 Z-12\nG1 X15\nG0 Z10"
        self.assertEqual(len(slots.prior_gaps("01B", {"Tabs01B_01": path})), 4)
        lines = slots.commands("01B-01", (222.5, 2869.34402109, 12, 10))
        with self.assertRaisesRegex(ValueError, "missing raster or corner"):
            sweep.tracks("\n".join(lines[:-3]))

    def test_corrupt(self):
        # C3A is rotated in the nest. Translation and an unrotated rectangular
        # socket both preserve the number of commands and the full-depth cut.
        station = (2162.62470836, 250, 10, 12)
        for fault in ((2162.82470836, 250, 10, 12), (*station[:2], 12, 10)):
            chains = sweep.tracks("\n".join(slots.commands("03A-02", fault)))[-12]
            with self.assertRaisesRegex(ValueError, "Displaced corner slot"):
                slots.registration("03A-02", station, chains)


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.layers = [
            f"G0 X10 Y10 Z10\nG1 Z{-1.5 * i}\nG1 X200\nG1 Y100\nG1 X10\nG1 Y10\nG0 Z10"
            for i in range(1, 9)
        ]
        self.tabs = [(20.0 * i, 10, -12) for i in range(1, 7)]

    def test_present(self):
        _, passes = profile.layers("\n".join(self.layers))
        self.assertEqual(list(passes), list(range(1, 9)))
        profile.check_tabs(self.tabs, [(20, 12, -12), *self.tabs[1:]])

    def test_missing(self):
        with self.assertRaisesRegex(ValueError, "Missing corner profile pass"):
            profile.layers("\n".join(self.layers[:-1]))
        with self.assertRaisesRegex(ValueError, "Corner tab inventory"):
            profile.check_tabs(self.tabs, self.tabs[:-1])

    def test_corrupt(self):
        for motion, reason in (
            ("G1 X200 Z-12.1", "Overcut"),
            ("G2 X200 I10 J0", "invalid XY arc"),
        ):
            with self.assertRaisesRegex(ValueError, reason):
                profile.layers("\n".join(self.layers).replace("G1 X200", motion, 1))
        with self.assertRaisesRegex(ValueError, "Open corner profile"):
            profile.layers("\n".join(self.layers).replace("G1 Y10\n", "G1 Y11\n", 1))
        with self.assertRaisesRegex(ValueError, "Corner tab inventory"):
            profile.check_tabs(self.tabs, [(30, 10, -12), *self.tabs[1:]])


class SeatTests(unittest.TestCase):
    def setUp(self):
        # R12 C1B seats after the X flip in the 1390 mm blank. Y = 1390 - sheet Y.
        points = [
            (245.00976, 40.99),
            (26.00976, 301.99),
            (26.00976, 568.99),
            (26.00976, 835.99),
            (26.00976, 1102.99),
            (287.00976, 1363.99),
            (464.00976, 318.324995),
            (520.741237, 1061.855168),
            (402.00976, 40.99),
            (88.00976, 40.99),
            (26.00976, 1301.99),
            (26.00976, 102.99),
            (88.00976, 1363.99),
            (464.00976, 102.99),
        ]
        clear = ("G0", {"Z": 12, "F": 0})
        self.raw = [clear, ("G90", {}), ("G98", {})]
        for x, y in points:
            self.raw.extend(
                [
                    ("G0", {"X": x, "Y": y, "F": 0}),
                    ("G81", {"X": x, "Y": y, "Z": -2.1, "R": 12, "F": 0}),
                ]
            )
        self.raw.extend([("G80", {}), clear, ("G0", {"Z": 12})])

    def test_present(self):
        self.assertEqual(sum(map(len, seats.schedule().values())), 130)
        self.assertEqual(sum(len(seats.axes(p)) for p in slots.PRIOR), 142)
        measured = seats.check("01B-01", self.raw, finishing.PARK)
        self.assertEqual(len(measured["cycles"]), 14)
        self.assertAlmostEqual(measured["removed_mm3"], 14 * math.pi * 1.35**2 * (1.75 + 1.35 / 3))
        for part, key, expected in (
            ("03A-01", "C1A07", (574.550181, 869.751710)),
            ("04A-01", "C1A07", (579.507738, 520.898386)),
            ("08A-01", "C2B03", (89.188757, 722.49)),
            ("09A-01", "C2B03", (78.188757, 687.51)),
        ):
            self.assertLess(math.dist(seats.axes(part)[key]["local"], expected), 1e-6)

    def test_missing(self):
        with self.assertRaisesRegex(ValueError, "Missing T4 cycle"):
            seats.check("01B-01", self.raw[:3] + self.raw[5:], finishing.PARK)
        with self.assertRaisesRegex(ValueError, "missing manual stop"):
            seats.check("01B-01", self.raw, finishing.PARK[:-1])

    def test_corrupt(self):
        self.raw[4][1]["Z"] = -1.35
        with self.assertRaisesRegex(ValueError, "Wrong T4 cycle"):
            seats.check("01B-01", self.raw, finishing.PARK)
        self.raw[4][1]["Z"] = -2.1
        for _, point in self.raw[3:5]:
            point["Y"] = 1390 - point["Y"]
        with self.assertRaisesRegex(ValueError, "Misplaced T4 seat"):
            seats.check("01B-01", self.raw, finishing.PARK)
