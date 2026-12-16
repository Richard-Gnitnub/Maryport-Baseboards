import sys
import unittest
from copy import deepcopy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from parallel_web.criteria import accept


class Joint(unittest.TestCase):
    def setUp(self):
        # Read off the approved parallel-web sheet, not a subsequent CAD build.
        self.ok = {
            "tip": [601.027027, 702.623312],
            "cheek_gap": [50],
            "corner_web_tip": [667.5, 608.944398],
            "rear": [702.623312, 1426.75],
            "crossings": [222.5, 445.0],
            "tab_x": [240.6176, 397.0853],
            "wire_x": [170, 287.5, 333.128],
            "upper_x": [601.027027 - d for d in (10, 25, 40)],
            "lower_x": [601.027027 - d for d in (10, 33, 56)],
        }

    def test_present(self):
        accept(self.ok)

    def test_missing(self):
        for k in self.ok:
            row = deepcopy(self.ok)
            del row[k]
            with self.assertRaisesRegex(ValueError, "Incomplete parallel joint"):
                accept(row)

    def test_corrupt(self):
        for k in self.ok:
            for bad in [self.ok[k][0] + 0.1, float("nan")]:
                row = deepcopy(self.ok)
                row[k][0] = bad
                with self.assertRaisesRegex(ValueError, "Parallel joint " + k):
                    accept(row)
