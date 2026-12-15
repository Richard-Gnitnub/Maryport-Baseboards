"""Probe actual saved FreeCAD paths against the drawing and the stage boundary."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from run_s1_cam import JOBS, archive
from s1 import sheet


class SheetTests(unittest.TestCase):
    def setUp(self):
        self.path = JOBS / "Maryport_06B_S1_8.FCStd"
        self.saved = archive(self.path, True)
        self.key = "Socket_06B_02_09B_03_outer"

    def test_present(self):
        for trial, file, count in [
            (False, "Maryport_06B_Original_4.FCStd", 4),
            (True, "Maryport_06B_S1_8.FCStd", 8),
        ]:
            paths = archive(JOBS / file, trial)
            self.assertEqual(sum(k.startswith("Socket_") for k in paths), count)
            self.assertEqual(
                list(paths)[:4],
                ["FixtureClearanceBores", "FixtureHeadSeats", "FixturePark", "ApprovedBores001"],
            )
            self.assertEqual(
                list(paths)[-4:], ["InnerTabs06B_01", "InnerTabs06B_02", "Tabs06B_01", "Tabs06B_02"]
            )
            sheet.check_sequence(paths, trial)

    def test_missing(self):
        del self.saved[self.key]
        with self.assertRaisesRegex(ValueError, "06B setup or socket sequence"):
            sheet.check_sequence(self.saved, True)

    def test_corrupt(self):
        # Correct operation count and a complete cut, but at the other web.
        self.saved[self.key] = self.saved["Socket_06B_02_01C_02_outer"]
        with self.assertRaisesRegex(ValueError, "06B uncleared centre"):
            sheet.check_sequence(self.saved, True)

    def test_cut_after_profile(self):
        self.saved[self.key] = self.saved.pop(self.key)
        with self.assertRaisesRegex(ValueError, "06B setup or socket sequence"):
            sheet.check_sequence(self.saved, True)

    def test_shift_after_recompute(self):
        other = self.saved.copy()
        other[self.key] = other[self.key].replace("G0 Z10.000000", "G0 Z9.000000", 1)
        with self.assertRaisesRegex(ValueError, "06B motion changed"):
            sheet.compare(self.saved, other)
