"""Independently check the six inner holding tags per former."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from s1.bridges import check_tabs, verify


def positions():
    # Original 06B drawing schedule, with the three displaced centres projected
    # onto the X411.5 landing plus cutter radius and 0.015 mm waste allowance.
    return {
        "06B-01": [
            [117.435560, 100.000788, -12],
            [332.118982, 81.598198, -12],
            [458.161677, 201.012136, -12],
            [458.162703, 418.011332, -12],
            [416.909008, 616.607367, -12],
            [109.852933, 466.678707, -12],
        ],
        "06B-02": [
            [371.073885, 733.620013, -12],
            [482.161830, 909.440572, -12],
            [482.162919, 1139.773551, -12],
            [167.553147, 1328.445976, -12],
            [109.852964, 1149.158328, -12],
            [109.851874, 918.780987, -12],
        ],
    }


def synthetic_report():
    return {
        key: {
            "area_mm2": area,
            "tabs_xyz_mm": positions()[key],
            "edge_clearance_mm": 0.015,
            "centreline_error_mm": 0.015,
            "offset_extra_mm": 0.015,
        }
        for key, area in (("06B-01", 197000.0), ("06B-02", 225000.0))
    }


class InnerTests(unittest.TestCase):
    def test_present(self):
        verify(synthetic_report())

    def test_missing(self):
        for key, points in positions().items():
            for i in range(len(points)):
                with (
                    self.subTest(part=key, tab=i),
                    self.assertRaisesRegex(
                        ValueError, "Misplaced S1 inner tags " + key
                    ),
                ):
                    check_tabs(key, points[:i] + points[i + 1 :])

    def test_corrupt(self):
        # Restoring any of these three original centres would cut through
        # the revised shoulder rather than retaining the intended bridge.
        for key, idx, x, y in [
            ("06B-01", 5, 86.484861, 512.532188),
            ("06B-02", 4, 63.497065, 1149.158328),
            ("06B-02", 5, 63.615048, 918.780987),
        ]:
            points = positions()[key]
            points[idx] = [x, y, -12]
            with (
                self.subTest(part=key, tab=idx),
                self.assertRaisesRegex(ValueError, "Misplaced S1 inner tags " + key),
            ):
                check_tabs(key, points)

    def test_missing_profile(self):
        record = synthetic_report()
        del record["06B-02"]
        with self.assertRaisesRegex(
            ValueError, "Incomplete S1 centre profile evidence"
        ):
            verify(record)

    def test_gouge_or_incomplete_wall(self):
        for field, value in (
            ("edge_clearance_mm", -0.011),
            ("centreline_error_mm", 0.066),
        ):
            record = synthetic_report()
            record["06B-01"][field] = value
            with self.assertRaisesRegex(
                ValueError, "Invalid S1 centre profile measurements 06B-01"
            ):
                verify(record)
