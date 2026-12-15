"""Independent ideal records for the six curved runs. No CAD generator imports."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from curves.accept import axes, edges, sockets


def stations():
    runs = {
        "C1A": ((602.269664, 2833.268523), ("06", "07", "08")),
        "C1B": ((602.269664, 2833.268523), ("03", "09")),
        "C2A": ((649.247009, 634.623312), ("08", "09", "10")),
        "C2B": ((649.247009, 634.623312), ("03", "04", "07")),
        "C3A": ((2203.859177, 566.773723), ("01", "05")),
        "C3B": ((2203.859177, 566.773723), ("02", "06")),
    }
    return {
        m + layer: {"seam_mm": list(p), "inset_mm": dict.fromkeys(webs, 2.0)}
        for m, (p, webs) in runs.items()
        for layer in ("Upper", "Lower")
    }


def socket_rows():
    # Parent drawing inventory by layer, plus the released second-finger directions.
    runs = {
        "C1A": (6, 6, {"C1A07": [-46, 0], "C1A08": [-46, 0]}),
        "C1B": (4, 4, {}),
        "C2A": (8, 6, {"C2A09": [-46, 0]}),
        "C2B": (6, 6, {"C2B03": [0, -65]}),
        "C3A": (3, 4, {"C3A01": [0, -46]}),
        "C3B": (5, 4, {"C3B06": [46, 0]}),
    }
    rows = {
        m + layer: {"retained": n, "added": dict(extra), "matched_fingers": n + len(extra)}
        for m, (lower, upper, extra) in runs.items()
        for n, layer in [(lower, "Lower"), (upper, "Upper")]
    }
    rows["C1AUpper"]["added"]["C1A07"] = [-36, 0]
    rows["C2AUpper"]["added"]["C2A09"] = [-26, 0]
    rows["C2BUpper"]["added"]["C2B03"] = [0, -43]
    return rows


def fixings():
    # XY from original corner slot centres. The two 12 mm plates face away from the grid.
    pairs = {
        "C1A07": ([533.900054, 2450], [510.900054, 2450]),
        "C1A08": ([528.026175, 2672.5], [505.026175, 2672.5]),
        "C2A09": ([527.238876, 890], [504.238876, 890]),
        "C2B03": ([667.5, 597.944398], [667.5, 565.444398]),
        "C3A01": ([2000, 437.868712], [2000, 414.868712]),
        "C3B06": ([2312.130128, 750], [2335.130128, 750]),
    }
    rows = {
        s + layer: {"front_mm": p, "seat_mm": [*q, z], "pilot_xy_mm": list(q), "access": "PASS"}
        for s, (p, q) in pairs.items()
        for layer, z in [("Lower", 1350), ("Upper", 1450)]
    }
    for site, p in {
        "C1A07": [515.900054, 2450],
        "C2A09": [514.238876, 890],
        "C2B03": [667.5, 576.444398],
    }.items():
        rows[site + "Upper"].update(seat_mm=[*p, 1450], pilot_xy_mm=p)
    return rows


class CurvedInterfaces(unittest.TestCase):
    def test_present(self):
        rows = stations()
        edges(rows)
        self.assertEqual(sum(len(r["inset_mm"]) for r in rows.values()), 30)

    def test_missing(self):
        for key in stations():
            rows = stations()
            del rows[key]
            with (
                self.subTest(former=key),
                self.assertRaisesRegex(ValueError, "Missing curved former"),
            ):
                edges(rows)

    def test_corrupt(self):
        for key in stations():
            rows = stations()
            rows[key]["seam_mm"][0] += 0.002
            with (
                self.subTest(former=key),
                self.assertRaisesRegex(ValueError, "Step at mating cheek"),
            ):
                edges(rows)

    def test_steep_web_minimum(self):
        for value in (1.95, 2.05):
            rows = stations()
            rows["C2BLower"]["inset_mm"]["07"] = value
            edges(rows)
        for value in (1.9499, 2.0501, 0):
            rows = stations()
            rows["C1BUpper"]["inset_mm"]["03"] = value
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "Web setback"):
                edges(rows)


class CurveSockets(unittest.TestCase):
    def test_present(self):
        rows = socket_rows()
        sockets(rows)
        self.assertEqual(sum(row["retained"] for row in rows.values()), 62)
        self.assertEqual(sum(row["matched_fingers"] for row in rows.values()), 74)

    def test_missing(self):
        for key in socket_rows():
            rows = socket_rows()
            rows[key]["retained"] -= 1
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "Lost socket"):
                sockets(rows)

    def test_corrupt(self):
        rows = socket_rows()
        rows["C2BLower"]["added"]["C2B03"] = [0, -46]
        with self.assertRaisesRegex(ValueError, "Incorrect second finger"):
            sockets(rows)

    def test_lower_pitch_under_riser(self):
        for site in ("C1A07", "C2A09", "C2B03"):
            rows = socket_rows()
            rows[site[:3] + "Upper"]["added"][site] = rows[site[:3] + "Lower"]["added"][site]
            with (
                self.subTest(site=site),
                self.assertRaisesRegex(ValueError, "Incorrect second finger"),
            ):
                sockets(rows)

    def test_unapproved_pair_at_crossing(self):
        rows = socket_rows()
        rows["C1BLower"]["added"]["C1B09"] = [-46, 0]
        with self.assertRaisesRegex(ValueError, "Missing second finger"):
            sockets(rows)


class CurveAccess(unittest.TestCase):
    def test_present(self):
        axes(fixings())

    def test_missing(self):
        for key in fixings():
            rows = fixings()
            del rows[key]
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "Missing corner fixing"):
                axes(rows)

    def test_corrupt(self):
        rows = fixings()
        rows["C2A09Lower"]["pilot_xy_mm"][0] += 1
        with self.assertRaisesRegex(ValueError, "Off-axis corner fixing"):
            axes(rows)

    def test_occluded_driver(self):
        rows = fixings()
        rows["C3B06Upper"]["access"] = "BLOCKED"
        with self.assertRaisesRegex(ValueError, "Obstructed driver"):
            axes(rows)
