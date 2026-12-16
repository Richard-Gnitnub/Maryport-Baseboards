"""Independent native inventory and clearance witnesses from the eight-sheet review."""

import hashlib
import json
import sys
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from eight_sheet import fit, geometry


def fingerprint(data):
    raw = json.dumps(data, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


class NativeInventory(unittest.TestCase):
    def setUp(self):
        self.cuts, self.plan, self.changed, self.hosts, self.risers = geometry.sources()
        with ZipFile(geometry.RETAINED) as f:
            self.retained = {
                k.removesuffix(".brep"): hashlib.sha256(f.read(k)).hexdigest()
                for k in f.namelist()
            }

    def test_present(self):
        # Directly from the Part* objects in the reviewed R12–Curves jobs, keyed by ID.
        self.assertEqual(
            fingerprint(self.retained),
            "7b95daa4337783acb3919219ad201d4489dcec1952a25ae4ad37b857e48ddaa4",
        )
        self.assertEqual(
            fingerprint(json.loads(geometry.BOUNDS.read_bytes())),
            "d59aeecdf071834d3677448da8b54e4c6df77138ee7e79e5bdbb0a55012c5878",
        )
        self.assertEqual(
            (len(self.changed), len(self.hosts), len(self.risers)), (47, 24, 107)
        )
        self.assertTrue({"01A-05", "02A-02", "05D-05"} <= self.changed)
        self.assertEqual(self.changed | self.retained.keys(), self.plan.keys())
        self.assertTrue(self.plan.keys().isdisjoint(self.risers))

    def test_missing(self):
        with self.assertRaisesRegex(ValueError, "Historical part inventory"):
            geometry.inventory(self.cuts, self.plan, list(self.retained)[1:])
        self.plan.pop("02A-02")
        with self.assertRaisesRegex(ValueError, "CAM inventory"):
            geometry.inventory(self.cuts, self.plan, self.retained)

    def test_corrupt(self):
        ids = list(self.retained)
        with self.assertRaisesRegex(ValueError, "Historical part inventory"):
            geometry.inventory(self.cuts, self.plan, ids[1:] + [ids[-1]])
        # Preserve counts while displacing a CAM part with a manual riser.
        k = next(iter(self.risers))
        wrong = dict(self.plan)
        wrong[k] = wrong.pop("01A-05")
        with self.assertRaisesRegex(ValueError, "CAM inventory"):
            geometry.inventory(self.cuts, wrong, self.retained)
        rib = next(k for k in self.plan if self.cuts[k]["role"] == "Lift rib")
        renamed = dict(self.cuts)
        renamed[rib] = {**self.cuts[rib], "role": "Unclassified support"}
        with self.assertRaisesRegex(ValueError, "Retained support roles"):
            geometry.inventory(renamed, self.plan, self.retained)
        for row in self.plan.values():
            if row["host"] == "01A-01":
                row["host"] = "01B-01"
        with self.assertRaisesRegex(ValueError, "Former inventory"):
            geometry.inventory(self.cuts, self.plan, self.retained)


class NativeFit(unittest.TestCase):
    def setUp(self):
        # Reviewed 04A-01 needs both native seat checks despite clearing the stock edges.
        self.fixture = {
            "bounds": [20.25, 20.25, 659.7214034122511, 924.7897703096352, -12, 0],
            "seats": [
                [10, 10, 9.995689014324224],
                [10, 695, 5.75, 39.75606239581076, 35.25606239581076],
                [10, 1380, 450.82561504351446],
                [670, 10, 10.015923939373724],
                [670, 695, 5.778596587748893, 44.2065465904932, 39.70654659049322],
                [670, 1380, 450.82625968921275],
            ],
        }
        # 01A-05 inside its principal opening.
        self.part = {
            "host": "01A-01",
            "wall_gap": 12.969053121821474,
            "overlap_mm3": 0.0,
        }
        self.plan = json.loads(geometry.PLAN.read_bytes())
        self.measured = {
            k: {"bounds": b}
            for k, b in json.loads(geometry.BOUNDS.read_bytes()).items()
        }
        self.close = {
            "03A-01/03A-02": 13.118036856505354,
            "04A-01/04A-02": 16.445685659168607,
        }

    def test_present(self):
        self.assertEqual(fit.check_seats(self.fixture, (680, 1390)), [35.256, 39.707])
        fit.check_opening(self.part)
        fit.check_pairs(self.plan, self.measured, self.close)
        # Exact limits are acceptable.
        self.measured["09D-03"]["bounds"][1] = 696.01  # 6 mm above 09D-01
        self.measured["01A-07"]["bounds"][0] = 385.0  # 12 mm right of 01A-06
        fit.check_pairs(self.plan, self.measured, self.close)
        self.fixture["seats"][1][3:] = [10.5, 6.0]
        fit.check_seats(self.fixture, (680, 1390))
        fit.check_opening(dict(self.part, wall_gap=12.0))
        self.assertEqual(len(fit.depth_flags(self.measured)), 7)

    def test_missing(self):
        self.fixture["seats"][1] = [10, 695, 5.75]
        with self.assertRaisesRegex(ValueError, "Missing native fixture"):
            fit.check_seats(self.fixture, (680, 1390))
        with self.assertRaisesRegex(ValueError, "Opening interference"):
            fit.check_opening({"host": "01A-01", "wall_gap": 12.9})
        with self.assertRaisesRegex(ValueError, "contour checks"):
            fit.check_pairs(self.plan, self.measured, {})

    def test_corrupt(self):
        self.fixture["seats"][1][3:] = [10.49, 5.99]
        with self.assertRaisesRegex(ValueError, "Fixture clearance"):
            fit.check_seats(self.fixture, (680, 1390))
        with self.assertRaisesRegex(ValueError, "Opening gap"):
            fit.check_opening(dict(self.part, wall_gap=11.99))
        with self.assertRaisesRegex(ValueError, "Opening interference"):
            fit.check_opening(dict(self.part, overlap_mm3=0.01))
        for k, axis, value in (("09D-03", 1, 696.00), ("01A-07", 0, 384.99)):
            bounds = self.measured[k]["bounds"].copy()
            bounds[axis] = value
            wrong = {**self.measured, k: {"bounds": bounds}}
            with self.assertRaisesRegex(ValueError, "Contour gap"):
                fit.check_pairs(self.plan, wrong, self.close)
        self.close["03A-01/03A-02"] = 5.99
        with self.assertRaisesRegex(ValueError, "Contour gap"):
            fit.check_pairs(self.plan, self.measured, self.close)
        bounds = self.measured["01A-05"]["bounds"]
        with self.assertRaisesRegex(ValueError, "Bounds drift"):
            geometry.check_bounds("01A-05", [bounds[0] + 0.01, *bounds[1:]], bounds)
