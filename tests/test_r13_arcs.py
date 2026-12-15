"""Regression for two independently observed solves of the same shallow arc."""
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from r13.profile_checks import arc_motion_bound


class ArcTests(unittest.TestCase):
    def test_09c_arc_roundtrip(self):
        # Two independent solves of Tabs09C_05 have different fitted centres.
        start = "G1 F5 X532.971011 Y763.551576 Z-1.5"
        end = "K0 X527.043238 Y750.894131 Z-1.5"
        saved = "G3 F5 I685.448880 J-328.728280 " + end
        solved = "G3 F5 I685.448416 J-328.728065 " + end
        self.assertLess(arc_motion_bound(start, start, saved, solved), 0.000000061)
        # Translate the centre 1 mm along the perpendicular bisector. The
        # radii at the two endpoints still agree, but the intermediate cut moves.
        dx, dy = 527.043238 - 532.971011, 750.894131 - 763.551576
        length = math.hypot(dx, dy)
        shifted = f"G3 F5 I{685.448880-dy/length} J{-328.728280+dx/length} " + end
        self.assertTrue(math.isfinite(arc_motion_bound(start, start, saved, shifted)))
        for wrong in (shifted, saved.replace("G3", "G2"), solved.replace("F5", "F4"),
                      solved.replace("I685", "I686"), saved.replace("527.", "528.")):
            with self.subTest(wrong=wrong):
                self.assertGreater(arc_motion_bound(start, start, saved, wrong), 0.00001)

    def test_duplicate_coordinate_rejected(self):
        start = "G1 F5 X1 Y0 Z-1.5"
        end = "G3 F5 I-1 J0 X0.8 Y0.6 Z-1.5"
        for bad in (end + " I-1", end.replace("I-1", "I-1 J0"), end.replace("I-1", "Inan")):
            with self.assertRaises(ValueError):
                arc_motion_bound(start, start, end, bad)
