"""Check the crossing decision against the original stock and the accepted R2 sheet."""

import json
import unittest
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs/crossings"
STOCK = (
    ROOT
    / "sources/R12/nine-sheet-holding-tabs/files/Approved_Features/Feature_Source_Alignment.json"
)
SHEET = ROOT / "docs/c1b-return/02-C1B-03-09-R2-exploded.svg"
R2 = "a9344cd0d110cc26660f5bce64a7965b8ce457d0eb5d5893d8ebf49dd9bc7db2"
# Independent tip directions and first finger centres from the retained assembly.
DIRECTIONS = {
    "-X": "C1A06 C1A07 C1A08 C1B09 C2A08 C2A09 C2A10 C2B07",
    "+X": "C3A05 C3B06",
    "-Y": "C2B03 C2B04 C3A01 C3B02",
    "+Y": "C1B03",
}
FIRST = {
    "C1B03": 29.5,
    "C1B09": 42,
    "C2B03": 11,
    "C2B04": 30,
    "C2B07": 19.5,
    "C3A05": 12,
    "C3B02": 12,
}
CASES = {
    "C1A07": "standard",
    "C1B03": "R2",
    "C1B09": "R2",
    "C1A06": "W02",
    "C2A10": "W02",
    "C2B04": "paired",
    "C2B07": "paired",
    "C3A05": "cheek",
    "C3B02": "setback",
}


def require(condition, why):
    if not condition:
        raise ValueError(why)


def read():
    def unique(items):
        require(len(items) == len(dict(items)), "Duplicate field")
        return dict(items)

    return json.loads((DOC / "rule.json").read_bytes(), object_pairs_hook=unique)


def stock_axes():
    """Invert the original sheet transforms, independently of FreeCAD and the drawing."""
    raw = STOCK.read_bytes()
    require(
        sha256(raw).hexdigest()
        == "180f3ac8824d1c2768c89a0600e14fb6fb290ed3bc841c9567fa71bfced1b3a7",
        "R12 input",
    )
    axes = {}
    for p in json.loads(raw)["parts"]:
        name = p["cad_object"]
        if p["role"] != "Half-lapped grid" or not name.startswith("Module_C"):
            continue
        k = 1 - p["stock_normal"].index(1)
        # The sheet coordinate along this web is +/- one assembly axis plus a translation.
        j = next(j for j in (0, 1) if abs(p["rigid_transform"][j][k]) > 0.99)
        transform = p["rigid_transform"][j]
        lo, hi = sorted((v - transform[3]) / transform[k] for v in p["xy_bounds_mm"][j::2])
        axes[name[7:10] + name[13:15]] = (k, lo, hi, sum(p["register_planes_mm"]) / 2, p["part_id"])
    return axes


def check(data):
    require(data.get("layers") == ["A", "B"], "Both layers required")
    require(
        data.get("shoulder") == "retain stock to existing return"
        and data.get("additional_recesses") == [],
        "Unnecessary recess",
    )
    require(
        data.get("preserve")
        == [
            "web axes",
            "half-laps",
            "first fingers",
            "existing sockets",
            "existing fixings",
            "riser bearing",
            "wiring",
            "required openings",
        ],
        "Protected interfaces",
    )
    require(data.get("drawing_sha256") == R2 == sha256(SHEET.read_bytes()).hexdigest(), "R2 source")
    require(
        data.get("pitch") == "review locally"
        and data.get("fit") == "NOT RUN"
        and data.get("manufacturing") == "BLOCKED",
        "Unsupported approval",
    )
    require(
        set(data)
        == {
            "layers",
            "shoulder",
            "additional_recesses",
            "preserve",
            "drawing_sha256",
            "pitch",
            "fit",
            "manufacturing",
            "ends",
        },
        "Unexpected rule",
    )
    sites = {s: axis for axis, names in DIRECTIONS.items() for s in names.split()}
    rows = data.get("ends", [])
    require(
        len(rows) == 15 and {row["end"] for row in rows} == set(sites), "Missing or repeated end"
    )
    axes = stock_axes()
    for row in rows:
        end = row["end"]
        axis = sites[end]
        k, lo, hi, c, part = axes[end]
        require(axis[1] == "XY"[k] and row["axis"] == axis and row["part"] == part, "Web position")
        require(
            row["first_mm"] == FIRST.get(end, 10)
            and row["width_mm"] == (10 if end == "C2B07" else 12),
            "First finger changed",
        )
        require(row["case"] == CASES.get(end, "review"), "Review scope")
        laps = []
        for mate, (j, a, b, centre, _) in axes.items():
            if (
                mate[:3] == end[:3]
                and k != j
                and a + 6 <= c <= b - 6
                and lo + 6 <= centre <= hi - 6
            ):
                laps.append((centre - lo if axis[0] == "+" else hi - centre, mate))
        expected = None
        if laps:
            d, mate = min(laps)
            expected = [mate, "A" if k else "B", round(d - 6, 3), round(d + 6, 3)]
        require(row.get("nearest") == expected and "nearest" in row, "Crossing changed " + end)
        require(
            set(row) == {"end", "part", "axis", "first_mm", "width_mm", "nearest", "case"},
            "Local override",
        )


class CrossingRule(unittest.TestCase):
    def test_present(self):
        check(read())

    def test_missing(self):
        original = read()
        for key in ("layers", "preserve", "shoulder", "drawing_sha256", "ends"):
            data = deepcopy(original)
            del data[key]
            with self.subTest(key=key), self.assertRaises(ValueError):
                check(data)
        for i in range(15):
            data = deepcopy(original)
            del data["ends"][i]
            with (
                self.subTest(index=i),
                self.assertRaisesRegex(ValueError, "Missing or repeated end"),
            ):
                check(data)

    def test_corrupt(self):
        # Reintroduce the removed recess, drop a lap, move a datum, or approve an untested fit.
        original = read()
        for key, value, reason in [
            ("additional_recesses", [["C2B07", "A", 3]], "Unnecessary recess"),
            ("layers", ["A"], "Both layers"),
            (
                "drawing_sha256",
                sha256((ROOT / "docs/web07/02-C1B-03-09-exploded.svg").read_bytes()).hexdigest(),
                "R2 source",
            ),
            (
                "preserve",
                [v for v in original["preserve"] if v != "half-laps"],
                "Protected interfaces",
            ),
            ("fit", "PASS", "Unsupported approval"),
            ("pitch", "36/46 everywhere", "Unsupported approval"),
        ]:
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, reason):
                check({**original, key: value})
        for end, key, value, reason in [
            ("C2B07", "width_mm", 12, "First finger"),
            ("C1B03", "first_mm", 10, "First finger"),
            ("C1A06", "nearest", ["C1A02", "B", 59.324, 71.324], "Crossing changed"),
            ("C2A10", "nearest", None, "Crossing changed"),
            ("C2B04", "nearest", ["C2B07", "B", 8.290, 20.290], "Crossing changed"),
            ("C3A05", "nearest", ["C3A04", "B", 12, 24], "Crossing changed"),
            ("C3B02", "case", "R2", "Review scope"),
            ("C1B09", "cutout", "copy previous recess", "Local override"),
        ]:
            data = deepcopy(original)
            next(r for r in data["ends"] if r["end"] == end)[key] = value
            with self.subTest(end=end), self.assertRaisesRegex(ValueError, reason):
                check(data)
