"""Independent MP-GEO-002 checks of the two crossed pairs, before native replay."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from web07.cross import _chain, axes


def verify(rows):
    # Independent signed assembly frames. C1B stations come from approved R2.
    drawings = ROOT / "docs/c1b-return/02-C1B-03-09-R2-exploded.json"
    stations = json.loads(drawings.read_bytes())["stations_mm"]
    stations["C2B04"] = {"A": [30, 43, 56], "B": [30, 53, 76]}
    stations["C2B07"] = {"A": [19.5, 37.5, 55.5], "B": [19.5, 50.5, 81.5]}
    frames = {
        "C1B03": (667.5, 2881.559656, 0, 1),
        "C1B09": (692.065922, 2895, -1, 0),
        "C2B04": (890, 459.290367, 0, -1),
        "C2B07": (925.995896, 445, -1, 0),
    }
    if set(rows) != {k + l for k in frames for l in ("Upper", "Lower")}:
        raise ValueError("Crossing inventory")
    for site, (x, y, dx, dy) in frames.items():
        for layer, tag, z in [("Upper", "A", 1450), ("Lower", "B", 1350)]:
            row = rows[site + layer]
            if (
                row["web"] != "Module_" + site[:3] + "Web" + site[3:] + "_1"
                or row["former"] != "Module_" + site[:3] + layer + "Former"
            ):
                raise ValueError("Wrong part")
            for name, d in zip(
                ("front_mm", "seat_mm", "finger_mm"), stations[site][tag], strict=True
            ):
                u, v, w = row[name]
                if abs(u - x - dx * d) > 1e-6 or abs(v - y - dy * d) > 1e-6 or w != z:
                    raise ValueError("Wrong station " + site + tag + name)
    if rows["C2B04Upper"]["return_mm"] >= 459.290367 - 391.849731:
        raise ValueError("Riser 22 bearing")
    if rows["C1B03Upper"]["return_mm"] >= 2956.09256 - 2881.559656:
        raise ValueError("Riser 10 bearing")
    if rows["C1B09Lower"]["return_mm"] < 108.15:
        raise ValueError("Lower R4 return")


def check_return(chain):
    # C1B R2 continues straight to the old edge at d94. The first drawing
    # returned via d75.1, cutting a notch into the available land.
    side = [(692.065922 - x, y - 2895) for x, y in chain]
    if len(side) < 3 or abs(side[-2][1] + 25.730477) > 1e-5:
        raise ValueError("Missing return")
    if not all(abs(d - 94) < 1e-5 for d, _ in side[-3:-1]) or side[-3][1] < 11.99:
        raise ValueError("Recess beside A")


class CrossJoints(unittest.TestCase):
    def test_present(self):
        verify(axes())
        check_return(_chain("C1B", True, 2869.269523))

    def test_missing(self):
        with self.assertRaisesRegex(ValueError, "Missing return"):
            check_return(_chain("C1B", True, 2869.269523)[:-2])
        for key in axes():
            rows = axes()
            del rows[key]
            with self.assertRaisesRegex(ValueError, "Crossing inventory"):
                verify(rows)

    def test_corrupt(self):
        previous = _chain("C1B", True, 2869.269523)
        previous[-2:-2] = [(598.065922, 2883), (616.965922, 2876.04)]
        with self.assertRaisesRegex(ValueError, "Recess beside A"):
            check_return(previous)
        for key, field, value, reason in [
            ("C2B04Upper", "return_mm", 72.15, "Riser 22 bearing"),
            ("C1B03Upper", "return_mm", 81.65, "Riser 10 bearing"),
            ("C1B09Lower", "return_mm", 104.15, "Lower R4 return"),
            ("C2B07Lower", "seat_mm", [888.495896, 445, 1350], "Wrong station"),
            ("C1B03Upper", "seat_mm", [667.5, 2925.059656, 1450], "Wrong station"),
            ("C2B07Lower", "web", "Module_C2BWeb04_1", "Wrong part"),
        ]:
            rows = axes()
            rows[key][field] = value
            with self.assertRaisesRegex(ValueError, reason):
                verify(rows)
