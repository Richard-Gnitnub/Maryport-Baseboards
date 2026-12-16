"""Item 4. Independent acceptance examples and permanent fault injections."""

import math
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import run_square_collar as replay
from square_collar import criteria as spec


# The owner's exploded sheet at 3c43df9, resolved from the two independent
# assembly datums on the item 3a mating panels. Never read the candidate here.
def gauge(key):
    y = 2052 if key == "C1A" else 1288
    return {
        "centre": [468.128073 if key == "C1A" else 468.128045, y],
        "shift": [-2.9, 14.9 if key == "C1A" else -14.9, 0],
        "cheek_gap": 2,
        "web_gap": 70.25 - 2 - 66,
        "leg_to_sleeve": (40.4 - 40) / 2,
        "leg_to_B": (41.2 - 40) / 2,
        "sleeve_to_B_mm2": 48.4**2 - 41.2**2,
        # The supplied extrusion models its core as a 40-sided polygon.
        "leg_to_A_mm2": 40**2
        - 4 * (8 * 4 + 14 * 6)
        - 20 * 3.6**2 * math.sin(math.tau / 40),
        "flange_to_A_mm2": 66**2 - 40.4**2 - math.pi * 3.2**2,
        "holes": [[19, 7], [19, 63], [75, 7], [75, 63]],
        "bolts": [
            [22.8, 35, 1382],
            [22.8, 35, 1412],
            [47, 59.2, 1382],
            [47, 59.2, 1412],
        ],
        "pilot_depth": 9,
        "leg_height": 1438,
        "opening": 41.2,
        "mouth": 40.4,
        "glue_gap": 2.019151 if key == "C1A" else 2.019127,
    }


class Integration(unittest.TestCase):
    def test_present(self):
        replay.inputs()
        self.assertEqual(
            spec.REMOVED,
            {
                "Module_C1APerimeter04_1",
                "Module_C2APerimeter01_1",
                "Module_C1ACollar02Packing",
                "Module_C2ACollar04Packing",
            },
        )
        self.assertEqual(len(spec.PILOTS), 12)
        self.assertEqual(len(spec.FIXINGS), 4)
        self.assertEqual(
            set(spec.archive()),
            {
                f"Module_{m}{t}"
                for m, n, j in (("C1A", "02", "C1_S1"), ("C2A", "04", "S1_C2"))
                for t in (
                    "Leg" + n,
                    "Collar" + n,
                    "UpperFormer",
                    "LowerFormer",
                    "Join" + j + "_1",
                )
            },
        )
        for key in ("C1A", "C2A"):
            spec.dimensions(key, gauge(key))

    def test_missing(self):
        with self.assertRaisesRegex(ValueError, "Object inventory"):
            spec.archive(spec.SOURCE)
        for key in ("C1A", "C2A"):
            for field in gauge(key):
                row = gauge(key)
                del row[field]
                with (
                    self.subTest(key=key, missing=field),
                    self.assertRaisesRegex(ValueError, "Missing site measurement"),
                ):
                    spec.dimensions(key, row)
            for field in ("holes", "bolts"):
                row = gauge(key)
                row[field].pop()
                with self.assertRaisesRegex(ValueError, "Wrong " + key + " " + field):
                    spec.dimensions(key, row)

    def test_corrupt(self):
        for key in ("C1A", "C2A"):
            for field, wrong in (
                ("shift", [-2.9, 13.9, 0]),
                ("leg_to_B", 0.0),
                ("opening", 41.0),
                ("cheek_gap", 1),
                ("web_gap", 3.25),
                ("mouth", 40),
                ("leg_to_A_mm2", math.nan),
                ("pilot_depth", 12),
                ("pilot_depth", True),
            ):
                with (
                    self.subTest(key=key, field=field),
                    self.assertRaisesRegex(ValueError, "Wrong " + key + " " + field),
                ):
                    spec.dimensions(key, {**gauge(key), field: wrong})
            row = gauge(key)
            row["holes"][1] = row["holes"][0]
            with self.assertRaisesRegex(ValueError, "Wrong " + key + " holes"):
                spec.dimensions(key, row)
        with (
            patch.object(spec, "read", return_value=b"replaced"),
            self.assertRaisesRegex(ValueError, "Changed input"),
        ):
            spec.locked()
        # Same inventory and byte count. Corrupt one unedited support collar.
        original = ZipFile.read

        def altered(archive, file, *args, **kwargs):
            data = original(archive, file, *args, **kwargs)
            if (
                str(archive.filename) == str(spec.MODEL)
                and file == "Module_C1ACollar03.Shape.brp"
            ):
                return data[:-1] + bytes([data[-1] ^ 1])
            return data

        with (
            patch.object(ZipFile, "read", altered),
            self.assertRaisesRegex(ValueError, "Unexpected BRep changes"),
        ):
            spec.archive()


TASKS = (
    "access",
    "corners",
    "rebuild",
    "clearance",
    "joints",
    "interfaces",
    "inventory",
    "spacing",
)
COMMIT = "1" * 40
RUN = "b" * 32


def records():
    return {
        k: {**replay.identity(k, COMMIT, RUN), "result": {"probe": True}} for k in TASKS
    }


class Evidence(unittest.TestCase):
    def test_present(self):
        self.assertEqual(set(replay.verify_records(records(), COMMIT, RUN)), set(TASKS))
        for filename in (
            "run_regression.sh",
            "verify_regression_evidence.py",
            "replay_stage.py",
        ):
            raw = (ROOT / "scripts" / filename).read_text()
            for marker in ("Web07", "ParallelWeb", "SquareCollar", "square_collar"):
                self.assertIn(marker, raw)

    def test_missing(self):
        for name in TASKS:
            data = records()
            del data[name]
            with self.assertRaisesRegex(ValueError, "Missing native evidence"):
                replay.verify_records(data, COMMIT, RUN)
            data = records()
            data[name]["result"] = {}
            with self.assertRaisesRegex(ValueError, "Stale or failed"):
                replay.verify_records(data, COMMIT, RUN)

    def test_corrupt(self):
        for field, bad in (
            ("commit", "e" * 40),
            ("approval", COMMIT),
            ("model", spec.PARENT),
            ("parent", spec.CANDIDATE),
            ("task", "access"),
            ("freecad", "1.0"),
            ("occt", "7.7"),
            ("run", "a" * 32),
            ("status", "FAIL"),
            ("recomputation", "NOT RUN"),
            ("manufacturing", "PASS"),
        ):
            r = records()
            r["corners"][field] = bad
            with self.assertRaisesRegex(ValueError, "Stale or failed corners"):
                replay.verify_records(r, COMMIT, RUN)
        for invalid in ('{"gap":1,"gap":2}', '{"gap":NaN}', '{"gap":Infinity}'):
            with self.assertRaises(ValueError):
                replay.parse(invalid)
