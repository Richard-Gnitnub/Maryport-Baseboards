"""S1 lower fingers need stock the historical sheet profiles would discard."""

import sys
import unittest
from pathlib import Path
from typing import ClassVar

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from s1 import rough


class RoughTests(unittest.TestCase):
    # Independent tangent endpoints from the locked sheet paths. The original
    # lower contour runs into a rebate instead of joining the two long lands.
    bounds: ClassVar = {
        "09B-03": ("X399.720500 Y1340.806148", "X399.720500 Y1372.965798"),
        "01C-02": ("X146.690652 Y18.422500", "X114.531236 Y18.422500"),
    }

    def paths(self, part):
        source = rough.cam.SOURCE / f"Sheet_{part[:2]}/Maryport_R12_{part[:3]}_Tabs.FCStd"
        original = rough.motions(source)
        name = rough.tab(part)
        start, end = self.bounds[part]
        skipping = False
        count = 0
        new = []
        for line in original[name].splitlines():
            if start in line:
                skipping = True
            if not skipping:
                new.append(line)
            if end in line:
                self.assertTrue(skipping)
                skipping = False
                count += 1
        self.assertEqual(count, 8)
        self.assertFalse(skipping)
        return original, {**original, name: "\n".join(new) + "\n"}

    def test_present(self):
        for part in self.bounds:
            original, candidate = self.paths(part)
            report = rough.retained(part, original, candidate)
            self.assertEqual(report["levels_mm"], [-1.5, -3, -4.5, -6, -7.5, -9, -10.5, -12])
            self.assertLessEqual(report["max_error_mm"], 0.000002)
            self.assertEqual(len(candidate), len(original))

    def test_missing(self):
        for part in self.bounds:
            original, candidate = self.paths(part)
            del candidate[rough.tab(part)]
            with self.assertRaisesRegex(ValueError, "S1 rough operation order"):
                rough.retained(part, original, candidate)

    def test_corrupt(self):
        # One 0.2 mm dogleg in the first pass cuts the new lower finger.
        tests = [
            ("09B-03", "X399.720500 Y1384.965798", "X399.920500 Y1342.000000"),
            ("01C-02", "X102.531236 Y18.422500", "X145.000000 Y18.622500"),
        ]
        for part, old, new in tests:
            before, after = self.paths(part)
            name = rough.tab(part)
            self.assertIn(old, after[name])
            after[name] = after[name].replace(old, f"{new} Z-1.500000\nG1 F5.000000 {old}", 1)
            with self.assertRaisesRegex(ValueError, "cuts lower stock"):
                rough.retained(part, before, after)

    def test_short_historical_fingers(self):
        for part in self.bounds:
            original, _ = self.paths(part)
            with self.assertRaisesRegex(ValueError, "cuts lower stock"):
                rough.retained(part, original, original)

    def test_collateral_change(self):
        before, after = self.paths("01C-02")
        after["FixturePark"] = after["FixturePark"].replace("X304.500000", "X305.500000")
        with self.assertRaisesRegex(ValueError, "motion changed FixturePark"):
            rough.retained("01C-02", before, after)

    def test_absent_final_layer(self):
        before, after = self.paths("09B-03")
        after["Tabs09B_03"] = after["Tabs09B_03"].replace("Z-11.999999", "Z-10.500000")
        with self.assertRaisesRegex(ValueError, "Incomplete S1 lower profile"):
            rough.retained("09B-03", before, after)
