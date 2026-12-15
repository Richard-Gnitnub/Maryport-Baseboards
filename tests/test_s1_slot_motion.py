"""Independent depth and wall witnesses from the registered 06B drawing, in mm."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from r13.profile_checks import point_clearance, read_segments
from s1 import slot_motion

# Original drawing stations plus the S1 pitch projected onto each sheet axis.
OUTER = {
    "06B-01 09B-03": (48.153838, 466.678707),
    "06B-01 01C-02": (48.152849, 243.345374),
    "06B-02 09B-03": (48.153838, 1142.700707),
    "06B-02 01C-02": (48.152849, 919.367374),
}


class MotionTests(unittest.TestCase):
    def check_slot(self, x, y, commands):
        cuts = read_segments("\n".join(commands))
        self.assertEqual({b[2] for a, b in cuts}, {-1.5 * n for n in range(1, 9)})
        for n in range(1, 9):
            z = -1.5 * n
            stage = [(a, b) for a, b in cuts if b[2] == z]
            # Check each pass on its own. A deeper pass cannot mask a missed corner.
            for sign in (-1, 1):
                for dx, dy in ((0, sign * 6.1), (sign * 6.1, 0)):
                    gap = point_clearance(stage, x + dx, y + dy, z)
                    self.assertAlmostEqual(gap, 0, delta=0.00001, msg="wall displaced")
                for other in (-1, 1):
                    gap = point_clearance(stage, x + sign * 6.15, y + other * 6.15, z)
                    self.assertAlmostEqual(gap, 0, delta=0.00001, msg="missing relief")
            for a in (-3, 0, 3):
                for b in (-3, 0, 3):
                    self.assertLess(
                        point_clearance(stage, x + a, y + b, z), 0, "island at centre"
                    )

    def test_present(self):
        expected = {k + " outer": p for k, p in OUTER.items()}
        for trial in (False, True):
            if trial:
                for k, (x, y) in OUTER.items():
                    expected[k + " inner"] = (x + 40.0, y - 0.000189)
            actual = slot_motion.centres(trial)
            self.assertEqual(expected.keys(), actual.keys())
            for key, (x, y) in expected.items():
                with self.subTest(trial=trial, key=key):
                    self.assertAlmostEqual(x, actual[key][0], delta=0.000001)
                    self.assertAlmostEqual(y, actual[key][1], delta=0.000001)
                    self.check_slot(x, y, slot_motion.commands(*actual[key]))

    def test_missing(self):
        x, y = OUTER["06B-02 09B-03"]
        commands = slot_motion.commands(x, y)
        # Omit only the last relief plunge. The walls and all eight levels remain.
        del commands[-3:]
        with self.assertRaisesRegex(AssertionError, "missing relief"):
            self.check_slot(x, y, commands)

    def test_corrupt(self):
        x, y = OUTER["06B-01 01C-02"]
        with self.assertRaisesRegex(AssertionError, "wall displaced"):
            self.check_slot(x, y, slot_motion.commands(x + 0.25, y))
