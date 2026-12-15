"""A single applicable sheet job and matched CAM axes for every corner."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from curves import handoff


class SheetTests(unittest.TestCase):
    def setUp(self):
        self.parent = {
            f"{i:02}{s}": f"source-{i}{s}"
            for i in range(1, 10)
            for s in "ABCD"
            if (i, s) not in {(4, "C"), (5, "C"), (6, "C"), (7, "C")}
        }
        self.files = {
            f"Curves/Formers/Maryport_Curves_{k}.FCStd"
            for k in "01A 01B 02A 02B 03A 04A 05A 06A 08A 09A".split()
        }
        self.files.update(
            f"Curves/Walls/Maryport_Curves_{k}_Tabs.FCStd"
            for k in "01D 02D 06D 07D 09C 09D".split()
        )

    def test_present(self):
        selected = handoff.select(self.parent, self.files)
        self.assertEqual(len(set(selected.values())), 32)
        self.assertTrue(self.files <= set(selected.values()))
        self.assertEqual(selected["06B"], "FlushFormers/Maryport_06B_S1_Flush.FCStd")
        self.assertEqual(
            selected["01C"], "S1Finishing/Sheets/Maryport_S1_01C_Tabs.FCStd"
        )
        self.assertEqual(
            selected["09B"], "S1Finishing/Sheets/Maryport_S1_09B_Tabs.FCStd"
        )
        self.assertEqual(selected["04D"], "source-4D")

    def test_missing(self):
        self.files.remove("Curves/Formers/Maryport_Curves_02B.FCStd")
        with self.assertRaises(ValueError):
            handoff.select(self.parent, self.files)

    def test_corrupt(self):
        self.files.remove("Curves/Walls/Maryport_Curves_06D_Tabs.FCStd")
        self.files.add("FlushCheeks/Maryport_S1_06D_Tabs.FCStd")
        with self.assertRaises(ValueError):
            handoff.select(self.parent, self.files)

    def test_reused_blank(self):
        self.parent["04D"] = self.parent["05D"]
        with self.assertRaises(ValueError):
            handoff.select(self.parent, self.files)


class JointTests(unittest.TestCase):
    def setUp(self):
        self.head = (667.5, 576.444398)
        self.geom = dict(
            front_mm=[667.5, 597.944398],
            seat_mm=[*self.head, 1450],
            pilot_xy_mm=self.head,
        )
        self.pilot = dict(X=32.5, Y=0, Z=-26)

    def check_axis(self):
        return handoff.reconcile("C2B03", "Upper", self.geom, self.head, self.pilot)

    def test_present(self):
        self.assertEqual(self.check_axis(), list(self.head))

    def test_missing(self):
        self.geom["pilot_xy_mm"] = []
        with self.assertRaises(ValueError):
            self.check_axis()

    def test_corrupt(self):
        self.pilot["X"] = 43.5
        with self.assertRaises(ValueError):
            self.check_axis()
        self.pilot["X"] = 32.5
        self.head = (667.51, 576.444398)
        with self.assertRaises(ValueError):
            self.check_axis()
