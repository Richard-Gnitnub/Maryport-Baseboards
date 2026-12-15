"""Witnesses from the S1 station and fixing drawings in the parent revision."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from flush import handoff
from s1 import seat_axes


class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.joints = []
        self.axes = {}
        self.jobs = {}
        for f, face, z in (("A", "Upper", 1450), ("B", "Lower", 1350)):
            self.jobs[f, "Seats"] = [
                {"X": x, "Y": y, "Z": -2.1, "R": 12}
                for x, y in seat_axes.points(f, True)
            ]
            for part, web, mark, x, y in (
                ("09B-03", "Frame_S1Web02", "C", 451.59659550805765, 1558 + 1 / 3),
                ("01C-02", "Frame_S1Web03", "D", 451.5965283922572, 1781 + 2 / 3),
            ):
                former = "Frame_S1" + face + "Former"
                self.joints.append(
                    {
                        "former": former,
                        "part": part,
                        "fixing_x_mm": x,
                        "web_centre_y_mm": y,
                        "entry_z_mm": z,
                    }
                )
                self.axes[web + "_" + former] = [x, y, z]
                self.jobs[mark, face] = [{"X": round(x, 6), "Y": 0, "Z": -26}]
        self.files = dict.fromkeys(handoff.ACTIVE, "a" * 64)

    def check(self):
        return handoff.reconcile(self.joints, self.axes, self.jobs)

    def test_present(self):
        self.assertEqual(
            {"A-C": 12, "A-D": 11, "B-C": 10, "B-D": 9},
            {p["joint"]: p["seat_cycle"] for p in self.check()},
        )
        self.assertEqual(len(handoff.select(self.files)), 16)
        self.assertEqual(len(handoff.SHEETS), 6)
        self.assertFalse(
            any("S1Finishing/S1_A" in n or "S1Finishing/S1_B" in n for n in self.files)
        )

    def test_missing(self):
        self.files.pop("FlushCheeks/Maryport_S1_02D_Tabs.FCStd")
        with self.assertRaises(ValueError):
            handoff.select(self.files)
        del self.jobs["D", "Lower"]
        with self.assertRaises(ValueError):
            self.check()

    def test_corrupt(self):
        self.jobs["C", "Upper"][0]["X"] += 0.5
        with self.assertRaises(ValueError):
            self.check()
        self.jobs["C", "Upper"][0]["X"] -= 0.5
        self.axes["Frame_S1Web03_Frame_S1LowerFormer"][0] += 1.0
        with self.assertRaises(ValueError):
            self.check()
        self.files["FlushFormers/Maryport_06B_S1_8.FCStd"] = "b" * 64
        with self.assertRaises(ValueError):
            handoff.select(self.files)
