"""R13 finishing holds must preserve the independent R12 geometry and datum cases."""
import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "r13"))
import finishing


class FinishingTests(unittest.TestCase):
    def test_intact_schedule(self):
        rows = finishing.schedule()
        finishing.check_schedule(rows)
        self.assertEqual(len(rows["pilots"]), 6)
        self.assertEqual(len(rows["steps"]), 7)
        self.assertEqual({r["part_id"] for r in rows["pilots"]}, {"06D-02", "08C-13"})
        self.assertTrue(all(r["blank_entry_xyz_mm"][2] == -0.04 for r in rows["pilots"]))
        self.assertEqual(rows["opening"]["part_id"], "05B-01")
        self.assertEqual(rows["status"], "BLOCKED")

    def test_missing_hold(self):
        for key in ("pilots", "steps", "opening", "status"):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                rows = finishing.schedule()
                del rows[key]
                finishing.check_schedule(rows)
        for key in ("pilots", "steps"):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                rows = finishing.schedule()
                rows[key].pop()
                finishing.check_schedule(rows)

    def test_shifted_pilot(self):
        rows = finishing.schedule()
        for point in range(3):
            with self.subTest(coordinate=point), self.assertRaisesRegex(ValueError, "pilots"):
                changed = copy.deepcopy(rows)
                changed["pilots"][3]["blank_entry_xyz_mm"][point] += 0.04
                finishing.check_schedule(changed)

    def test_corrupt_template(self):
        for key, value in (("area_mm2", 304.5), ("edges", 64), ("status", "PASS")):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "opening"):
                rows = finishing.schedule()
                rows["opening"][key] = value
                finishing.check_schedule(rows)
