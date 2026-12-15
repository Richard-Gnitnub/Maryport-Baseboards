"""Independent plate registration, motion and handoff witnesses. Native stock replay runs in CI."""
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from r15 import plate, plate_stock

STATIONS = [(x+dx, 120+dy) for x in (110, 300, 490) for dx, dy in
            [(44, 0), (-44, 0), (0, 44), (0, -44)]]
FIXINGS = [(x, y) for x in (12, 300, 588) for y in (12, 228)]


def drills(points, depth):
    moves = [("G0", {"Z": 10}), ("G90", {}), ("G98", {})]
    for x, y in points:
        moves.extend([("G0", {"X": x, "Y": y}), ("G81", {"X": x, "Y": y, "R": 10, "Z": depth})])
    return moves + [("G80", {}), ("G0", {"Z": 10}), ("G0", {"Z": 10})]


def preview():
    park = [("G0", {"Z": 10}), ("G0", {"X": 130, "Y": 5}), ("M5", {})]
    return {"Fixture": drills(FIXINGS, -7.06), "SecureBlank": park+[("M0", {})],
            "Through": drills(STATIONS, -7.06), "ChangeToSeat": park+[("M0", {})],
            "Seats": drills(STATIONS, -2.1), "ChangeToMill": park+[("M0", {})],
            "Slots": list(plate.parse_commands(plate.custom("Slots"))),
            "Profiles": list(plate.parse_commands(plate.custom("Profiles"))), "FinishPark": park}


class PlateTests(unittest.TestCase):
    def test_present(self):
        paths = preview()
        plate.check_paths(paths)
        self.assertEqual([3, 3, 3, 3, 4, 4, 1, 1, 1], list(plate.STAGES.values()))
        cuts = plate_stock.cycles(paths)
        self.assertEqual(6, len(cuts["fixture"]))
        self.assertEqual(12, len(cuts["clearances"]))
        for row in cuts["clearances"]:
            self.assertAlmostEqual(6.2, row["mouth_mm"])
            self.assertAlmostEqual(1.35, row["seat_depth_mm"])
            self.assertAlmostEqual(12.596215745, row["extra_cut_mm3"])
            self.assertAlmostEqual(.008493917, row["breakthrough_mm"])
        matrix = {(r["site"], r["arm"]): r for r in plate.register()}
        self.assertEqual(set(STATIONS), {tuple(r["bore"]) for r in matrix.values()})
        self.assertEqual([300, 76], matrix["C2A", "N"]["bore"])
        self.assertEqual([222.5, 934, 1350], matrix["C2A", "N"]["assembly"])
        self.assertEqual([2456, 500, 1350], matrix["C3B", "W"]["assembly"])
        self.assertEqual([142.15, 120], matrix["S1", "E"]["cross_end"])
        self.assertEqual([165.85, 120], matrix["S1", "E"]["notch_start"])

    def test_missing(self):
        for name in ("Fixture", "Through", "Seats", "Slots", "Profiles"):
            paths = preview()
            del paths[name][3:5]
            with self.subTest(stage=name), self.assertRaisesRegex(ValueError, name):
                plate.check_paths(paths)

    def test_corrupt(self):
        for name, axis, value in (("Through", "Z", -6), ("Seats", "Z", -1.35),
                                  ("Seats", "X", 143), ("Fixture", "R", 0)):
            paths = preview()
            paths[name][4][1][axis] = value
            with self.subTest(stage=name), self.assertRaisesRegex(ValueError, name):
                plate.check_paths(paths)
        paths = preview()
        paths["Seats"][4][1]["Z"] = -2.06
        with self.assertRaisesRegex(ValueError, "seat diameter"):
            plate_stock.cycles(paths)

    def test_handoffs(self):
        for stage in ("SecureBlank", "ChangeToSeat", "ChangeToMill"):
            for index in range(4):
                paths = preview()
                del paths[stage][index]
                with self.subTest(stage=stage, missing=index), self.assertRaisesRegex(ValueError, stage):
                    plate.check_paths(paths)
        paths = preview()
        paths["Slots"] = paths.pop("Slots")
        with self.assertRaisesRegex(ValueError, "stage order"):
            plate.check_paths(paths)

    def test_tool_change(self):
        for number in (3, 4, 1):
            good = [("M6", {"T": number})]
            plate.tool_change(number, good)
            for bad in ([], [("M6", {"T": 2})], [("M0", {"T": number})], good * 2):
                with self.assertRaisesRegex(ValueError, "Incorrect plate tool change"):
                    plate.tool_change(number, bad)

    def test_blended_slots(self):
        paths = preview()
        layers = plate_stock.tracks(paths["Slots"], False)
        self.assertEqual([-1.5, -3, -4.5, -6], list(layers))
        for group in layers.values():
            self.assertEqual(18, len(group))
            self.assertTrue({(79.4375, 113.85), (140.5625, 126.15)} <= set(group[0]))
            self.assertTrue({(103.85, 89.4375), (116.15, 150.5625)} <= set(group[1]))
            self.assertTrue({(167.4375, 113.85), (167.4375, 126.15)} <= set(group[2]))
            self.assertEqual(195, max(x for x, _ in group[2]))
        for row in paths["Slots"]:
            if row[1].get("X") == 195:
                row[1]["X"] = 189
        with self.assertRaisesRegex(ValueError, "Slots motion"):
            plate.check_paths(paths)

    def test_bridges(self):
        paths = preview()
        layers = plate_stock.tracks(paths["Profiles"], True)
        self.assertEqual([3, 3, 3, 15], list(map(len, layers.values())))
        for i in range(0, 15, 5):
            chunks = layers[-6][i:i+5]
            self.assertEqual(chunks[0][0], chunks[-1][-1])
            for a, b in zip(chunks, chunks[1:]):
                self.assertAlmostEqual(6, math.dist(a[-1], b[0])-3.175, places=5)
        paths["Profiles"][-3][1]["Z"] = -4.5
        with self.assertRaisesRegex(ValueError, "Profiles motion"):
            plate.check_paths(paths)
