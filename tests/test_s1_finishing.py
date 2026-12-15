"""Acceptance from the original S1 grid and independent joint section dimensions."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from run_s1_finishing import verify_motion
from s1 import finishing, seat_axes

STOP = [("G0", {"Z": 18}), ("G0", {"X": 0, "Y": -25}), ("M5", {}), ("M0", {})]


def path(x):
    return [
        ("G0", {"Z": 12, "F": 0}),
        ("G90", {}),
        ("G98", {}),
        ("G0", {"X": x, "Y": 0, "F": 0}),
        ("G81", {"X": x, "Y": 0, "Z": -26, "R": 12, "F": 0}),
        ("G80", {}),
        ("G0", {"Z": 12, "F": 0}),
        ("G0", {"Z": 12}),
    ]


class PilotTests(unittest.TestCase):
    def test_present(self):
        for mark, x in (("C", 451.596596), ("D", 451.596528)):
            for stage, entry, tip in (("Upper", 1438, 1424), ("Lower", 1362, 1376)):
                result = finishing.pilot(mark, stage)
                self.assertEqual((result["entry_xyz"][2], result["tip_xyz"][2]), (entry, tip))
                self.assertEqual(finishing.check_path(mark, stage, path(x), STOP), [path(x)[4][1]])
        self.assertAlmostEqual(finishing.pilot_volume(), 42.7238576126, places=7)

    def test_missing(self):
        with self.assertRaisesRegex(ValueError, "Incomplete pilot cycle"):
            finishing.cycles("C", "Upper", path(451.596596)[:4] + path(451.596596)[5:])

    def test_corrupt(self):
        # Mistaking depth below the finger for depth below the recessed web.
        for z in (-14, -25.4, -26.6):
            bad = path(451.596528)
            bad[4][1]["Z"] = z
            with self.assertRaisesRegex(ValueError, "Pilot depth"):
                finishing.cycles("D", "Lower", bad)

    def test_shift_or_repeat(self):
        for x in (451.396596, 451.596528):
            with self.assertRaisesRegex(ValueError, "Pilot registration"):
                finishing.cycles("C", "Upper", path(x))

    def test_park_and_stop(self):
        for stop in (STOP[:-1], [STOP[0], ("G0", {"X": 0, "Y": -24}), *STOP[2:]]):
            with self.assertRaisesRegex(ValueError, "Changed stop or park"):
                finishing.check_path("C", "Lower", path(451.596596), stop)


class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.joints = []
        self.jobs = {}
        for a, face, z in (("A", "Upper", 1450), ("B", "Lower", 1350)):
            self.jobs[a, "Seats"] = [{"X": x, "Y": y, "Z": -2.1} for x, y in seat_axes.points(a)]
            for mark, part, x, y in (
                ("C", "09B-03", 451.59659550805765, 1558 + 1 / 3),
                ("D", "01C-02", 451.5965283922572, 1781 + 2 / 3),
            ):
                self.joints.append(
                    {
                        "former": "Frame_S1" + face + "Former",
                        "part": part,
                        "fixing_x_mm": x,
                        "web_centre_y_mm": y,
                        "entry_z_mm": z,
                    }
                )
                self.jobs[mark, face] = [{"X": round(x, 6), "Y": 0, "Z": -26}]

    def test_present(self):
        rows = finishing.reconcile(self.joints, self.jobs)
        self.assertEqual(
            [(r["joint"], r["seat_cycle"], r["tip_z"]) for r in rows],
            [("A-C", 3, 1424), ("A-D", 4, 1424), ("B-C", 11, 1376), ("B-D", 10, 1376)],
        )
        self.assertLess(max(r["offset_mm"] for r in rows), 1e-6)

    def test_missing(self):
        with self.assertRaisesRegex(ValueError, "Missing joint evidence"):
            finishing.reconcile(self.joints[:-1], self.jobs)

    def test_corrupt(self):
        self.jobs["A", "Seats"][2]["Y"] += 0.2
        with self.assertRaisesRegex(ValueError, "Mismatched seat and pilot"):
            finishing.reconcile(self.joints, self.jobs)

    def test_stale_signature(self):
        words = path(451.596596)
        result = {
            "cuts": [words[4][1]],
            "commands": 8,
            "signature": "stale",
            "removed_mm3": 42.72385761,
            "max_difference_mm3": 0,
            "pilot_bound_mm3": 0,
        }
        with self.assertRaisesRegex(ValueError, "path signature"):
            verify_motion("C", "Lower", result, finishing.signature(words))
