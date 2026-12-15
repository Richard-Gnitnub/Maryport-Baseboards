"""Independent S1 witnesses from the locked 06B schedule and the A–D station drawing."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from flush import former
from r13.profile_checks import read_segments
from run_s1_cam import JOBS, archive
from s1 import seat_axes, sockets
from verify_profile_controls import reference_archive, tab_schedules


def drills(xy):
    return "".join(f"G0 X{x} Y{y} Z10\nG1 Z-12\nG0 Z10\n" for x, y in xy)


class FormerTests(unittest.TestCase):
    def setUp(self):
        # R12 stations are rounded to 5 decimals. All four E axes have X < 27.
        self.xy = [(r["x_mm"], r["y_mm"]) for r in sockets.register()[1] if r["x_mm"] > 27]
        self.xy.extend(
            [
                (68.153838, 466.678613),
                (68.152849, 243.345279),
                (68.153838, 1142.700613),
                (68.152849, 919.367279),
            ]
        )
        with reference_archive() as package:
            schedule = tab_schedules(package)["Sheet_06/Maryport_R12_06B_Tabs.FCStd"]
        self.rows = {}
        for name, xx in (
            ("Tabs06B_01", (37.580168, 16.328027)),
            ("Tabs06B_02", (18.332889, 37.645177)),
        ):
            tabs = [list(p) for p in schedule[name]]
            for i, x in enumerate(xx, 2):
                tabs[i][0] = x
            self.rows[name] = {
                "tabs": tabs,
                "allowance_mm": 0.017,
                "depths_mm": [-1.5, -3, -4.5, -6, -7.5, -9, -10.5, -12],
                "minimum_clearance_mm": 0.002,
                "maximum_path_error_mm": 0.03,
                "stock_edge_mm": 14.1,
                "adjacent_clearance_mm": 2.8,
            }

    def test_present(self):
        self.assertEqual(len(self.xy), 24)
        self.assertEqual([tuple(round(v, 6) for v in p) for p in former.holes()], self.xy)
        former.clearance(drills(self.xy))
        for name, row in self.rows.items():
            former.verify_outer(row, name)

    def test_missing(self):
        with self.assertRaisesRegex(ValueError, "Missing through-bore"):
            former.clearance(drills(self.xy[:-1]))
        for name, row in self.rows.items():
            with self.assertRaisesRegex(ValueError, "profile or tab"):
                former.verify_outer(dict(row, tabs=row["tabs"][:-1]), name)
            with self.assertRaisesRegex(ValueError, "profile or tab"):
                former.verify_outer(dict(row, depths_mm=row["depths_mm"][1:]), name)

    def test_corrupt(self):
        prior = archive(JOBS / "Maryport_06B_S1_8.FCStd", True)
        with self.assertRaisesRegex(ValueError, "Unwanted E clearance"):
            former.clearance(prior["ApprovedBores001"])
        for name, row in self.rows.items():
            for key, value in (
                ("allowance_mm", 0),
                ("minimum_clearance_mm", 0.001),
                ("maximum_path_error_mm", 0.065),
                ("adjacent_clearance_mm", 0),
            ):
                with self.subTest(field=key), self.assertRaisesRegex(ValueError, "profile or tab"):
                    former.verify_outer({**row, key: value}, name)
            row["tabs"][2][0] += 0.2
            with self.assertRaisesRegex(ValueError, "profile or tab"):
                former.verify_outer(row, name)

    def test_invalid_unsplit_arc(self):
        # Native FreeCAD 1.0 dress-up at the upper central tag. The end radius
        # exceeds the start radius by 0.283 mm. Keep the 0.005 mm guard.
        raw = (
            "G0 X37.660551 Y1026.717871 Z10\nG1 Z-11.999999\n"
            "G3 I-5087.899520 J-6.794715 K0 X36.128275 Y1155.992676 Z-11.999999\n"
        )
        with self.assertRaisesRegex(ValueError, "invalid XY arc"):
            read_segments(raw)


# Local stations from the original 14-seat fixtures, excluding G01 and G02
# on S1Perimeter01. A changes order when the near E station goes away.
STATIONS = {
    "A": [
        (6, 67.229075),
        (6, 242.435978),
        (6, 430),
        (70, 494),
        (229.333333, 494),
        (452.666667, 494),
        (600, 494),
        (664, 430),
        (664, 242.435963),
        (664, 67.229325),
        (446.666667, 48.403472),
        (223.333333, 48.403404),
    ],
    "B": [
        (6, 70),
        (70, 6),
        (223.333333, 6),
        (446.666667, 6),
        (600, 6),
        (664, 70),
        (664, 251.564037),
        (664, 432.770675),
        (446.666667, 451.596528),
        (223.333333, 451.596596),
        (6, 432.770925),
        (6, 251.564022),
    ],
}


def cycles(xy):
    clear = ("G0", {"Z": 12, "F": 0})
    rows = [clear, ("G90", {}), ("G98", {})]
    for x, y in xy:
        rows.extend(
            [
                ("G0", {"X": x, "Y": y, "F": 0}),
                ("G81", {"X": x, "Y": y, "F": 0, "R": 12, "Z": -2.1}),
            ]
        )
    return rows + [("G80", {}), clear, ("G0", {"Z": 12})]


class SeatTests(unittest.TestCase):
    def test_present(self):
        for mark, xy in STATIONS.items():
            self.assertEqual(len(seat_axes.validate(mark, cycles(xy), flush=True)), 12)
            self.assertAlmostEqual(seat_axes.removed(flush=True), 151.154588935, places=8)
            removed = {row["joint"] for row in seat_axes.register(mark)} - {
                row["joint"] for row in former.register(mark)
            }
            end = "Upper" if mark == "A" else "Lower"
            self.assertEqual(removed, {f"S1Perimeter01-G0{i}-{end}" for i in (1, 2)})

    def test_missing(self):
        for mark, xy in STATIONS.items():
            for i in range(12):
                with (
                    self.subTest(mark=mark, index=i),
                    self.assertRaisesRegex(ValueError, "Incomplete"),
                ):
                    seat_axes.validate(mark, cycles(xy[:i] + xy[i + 1 :]), flush=True)

    def test_corrupt(self):
        for mark, xy in STATIONS.items():
            old = cycles(seat_axes.points(mark))
            with self.assertRaisesRegex(ValueError, "Incomplete"):
                seat_axes.validate(mark, old, flush=True)
            # Correct count, but one obsolete seat in place of a remaining seat.
            y = 6.925023 if mark == "A" else 493.074977
            with self.assertRaisesRegex(ValueError, "registration"):
                seat_axes.validate(mark, cycles([*xy[:-1], (69.838163, y)]), flush=True)
