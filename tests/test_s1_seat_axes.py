"""Check outward S1 seat cycles against independent R12 stations and CAD midpoints."""

import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from s1 import seat_axes

# Local XY witnesses in the two released-part fixtures. Use the original
# 12 seat centres per side and the C / D fixing stations from the S1 trial.
STATIONS = {
    "A": [
        (6, 67.229075),
        (69.838163, 6.925023),
        (223.333333, 48.403404),
        (446.666667, 48.403472),
        (600.161824, 6.926996),
        (664, 67.229325),
        (664, 242.435963),
        (664, 430),
        (600, 494),
        (452.666667, 494),
        (229.333333, 494),
        (70, 494),
        (6, 430),
        (6, 242.435978),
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
        (600.161824, 493.073004),
        (446.666667, 451.596528),
        (223.333333, 451.596596),
        (69.838163, 493.074977),
        (6, 432.770925),
        (6, 251.564022),
    ],
}


def motions(xy):
    rows = [("G0", {"Z": 12, "F": 0}), ("G90", {}), ("G98", {})]
    for x, y in xy:
        rows.extend(
            [
                ("G0", {"X": x, "Y": y, "F": 0}),
                ("G81", {"X": x, "Y": y, "F": 0, "R": 12, "Z": -2.1}),
            ]
        )
    return rows + [("G80", {}), ("G0", {"Z": 12, "F": 0}), ("G0", {"Z": 12})]


class SeatTests(unittest.TestCase):
    def test_present(self):
        for mark in ("A", "B"):
            path = motions(STATIONS[mark])
            self.assertEqual(14, len(seat_axes.validate(mark, path)))
            self.assertAlmostEqual(4.65805e-5, seat_axes.displacement_bound(mark, path), places=10)
            self.assertAlmostEqual(176.347020424, seat_axes.removed(), places=8)
            rows = seat_axes.register(mark)
            self.assertEqual(len({r["joint"] for r in rows}), 14)
            self.assertEqual({1450 if mark == "A" else 1350}, {r["assembly_xyz"][2] for r in rows})
            self.assertEqual({0 if mark == "A" else -12}, {r["sheet_xyz"][2] for r in rows})
            for row in rows:
                x, y, _ = row["assembly_xyz"]
                u, v = row["local_xy"]
                self.assertAlmostEqual(u + 1335, y)
                self.assertAlmostEqual(500 - v if mark == "A" else v, x)
            for web, station in (
                ("C", (451.59659551, 1558 + 1 / 3)),
                ("D", (451.59652839, 1781 + 2 / 3)),
            ):
                (axis,) = [r for r in rows if r["joint"] == mark + "-" + web]
                self.assertLess(math.dist(axis["assembly_xyz"][:2], station), 1e-8)

    def test_missing(self):
        for mark, points in STATIONS.items():
            for i in range(14):
                with (
                    self.subTest(mark=mark, omitted=i),
                    self.assertRaisesRegex(ValueError, "Incomplete"),
                ):
                    seat_axes.validate(mark, motions(points[:i] + points[i + 1 :]))

    def test_corrupt(self):
        for mark, points in STATIONS.items():
            for key, value in (("Z", -1.35), ("R", 0), ("Z", -3.1), ("F", 1)):
                path = motions(points)
                path[4][1][key] = value
                with self.subTest(mark=mark, word=key), self.assertRaisesRegex(ValueError, "cycle"):
                    seat_axes.validate(mark, path)
            path = motions(points)
            path[3][1]["X"] += 0.2
            path[4][1]["X"] += 0.2
            with self.assertRaisesRegex(ValueError, "registration"):
                seat_axes.validate(mark, path)

    def test_reverse_face(self):
        for mark, points in STATIONS.items():
            with self.assertRaisesRegex(ValueError, "registration"):
                seat_axes.validate(mark, motions([(x, 500 - y) for x, y in points]))
        with self.assertRaisesRegex(ValueError, "registration"):
            seat_axes.validate("B", motions(STATIONS["A"]))

    def test_cumulative_error(self):
        # All axes individually fit the serialization check. Together they
        # consume more than the permitted symmetric volume difference.
        path = motions([(x + 0.0000008, y) for x, y in seat_axes.points("A")])
        with self.assertRaisesRegex(ValueError, "sweep displacement"):
            seat_axes.displacement_bound("A", path)
