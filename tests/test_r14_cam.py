"""R14 assembly-to-sheet registration, supersession and cutter sweep controls."""
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from r14 import cam


def pocket(last=13.412, passes=8):
    """Small analytic motion fixture, independent of FreeCAD pocket generation."""
    lines = []
    for step in range(1, passes + 1):
        for r in (1.4, 4.4, 7.4, 10.4, last):
            lines.extend((f"G1 X{r} Y0 Z{-1.5*step}", f"G3 X{-r} Y0 I{-r} J0",
                          f"G3 X{r} Y0 I{r} J0", "G0 Z10"))
    return "\n".join(lines)


class CamTests(unittest.TestCase):
    spec = {"bores": [dict(part_id="sample", x_mm=0, y_mm=0, diameter_mm=30)]}

    def test_present(self):
        jobs = cam.plan()
        mapping = cam.verify_schedule(jobs)
        self.assertEqual(17, len(jobs))
        self.assertEqual(53, len(mapping))
        bores = [b for job in jobs.values() for op in job["approved_bore_operations"] for b in op["bores"]]
        self.assertEqual(525, len(bores))
        self.assertEqual(145, sum(b["diameter_mm"] == 30 for b in bores))
        self.assertEqual(4, sum(b["diameter_mm"] == 30.4 for b in bores))
        # Independent C3 registration from the two original cheek mid-planes.
        c3 = {r["part_id"]: r for r in mapping if r["route"] == "C3 outer"}
        for pid, x, y in (("02D-10", 416.92989653, 848.014833),
                          ("02D-11", 416.738267, 954.034833)):
            self.assertAlmostEqual(x, c3[pid]["x_mm"], places=5)
            self.assertAlmostEqual(y, c3[pid]["y_mm"], places=5)
        self.assertAlmostEqual(29.999, cam.gauge(pocket(), self.spec)[0]["min_cut_mm"])

    def test_missing(self):
        jobs = cam.plan()
        jobs["05B"]["approved_bore_operations"][-1]["bores"].pop()
        with self.assertRaisesRegex(ValueError, "missing through pocket"):
            cam.verify_schedule(jobs)

    def test_corrupt(self):
        jobs = cam.plan()
        row = next(b for b in jobs["02D"]["approved_bore_operations"][-1]["bores"]
                   if b.get("route") == "C3 inner")
        row["x_mm"] += 3.
        with self.assertRaisesRegex(ValueError, "stock target disagrees"):
            cam.verify_schedule(jobs)

    def test_normal_c3_port_too_small(self):
        jobs = cam.plan()
        row = next(b for b in jobs["02D"]["approved_bore_operations"][-1]["bores"]
                   if b.get("route") == "C3 outer")
        row["diameter_mm"] = 30.
        with self.assertRaisesRegex(ValueError, "stock target disagrees"):
            cam.verify_schedule(jobs)

    def test_gauge_rejects_single_edge_rounding_and_overcut(self):
        for radius in (13.411488, 13.4126):
            with self.subTest(radius=radius), self.assertRaisesRegex(ValueError, "wiring gauge fails"):
                cam.gauge(pocket(radius), self.spec)

    def test_shallow_pocket(self):
        with self.assertRaisesRegex(ValueError, "missing wiring pass"):
            cam.gauge(pocket(passes=7), self.spec)

    def test_west_and_east_witnesses(self):
        mapping = cam.verify_schedule(cam.plan())
        for x, count in ((287.5, 18), (2640., 9)):
            self.assertEqual(count, sum(math.isclose(row["assembly_xyz_mm"][0], x)
                                        for row in mapping))
