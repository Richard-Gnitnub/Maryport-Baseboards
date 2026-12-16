"""MP-GEO-002. Parallel stock clearance and the C2A-only change."""

import json
import math
import sys
import unittest
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from parallel_web import spacing

A = "Module_C2AWeb08_1"
B = "Module_C2BWeb03_1"
A_PAIR = A + " / Module_C2AMatingCheek"
B_PAIR = B + " / Module_C2BMatingCheek"
RETAINED = "Module_C1BWeb09_1 / Module_C1BMatingCheek"


def profiles():
    # Use the independently recorded centres and the measured width of the stock.
    raw = (ROOT / "docs/c2-parallel/C2A-Web08-parallel.json").read_bytes()
    if (
        sha256(raw).hexdigest()
        != "b67321e78042c99f51ce10ffbc7b944ab52f5004990e4b89751fd04a3b6723ba"
    ):
        raise ValueError("Changed drawing register")
    moved, fixed = json.loads(raw)["webs"]
    x, y = moved["proposed"]
    u, v = fixed["current"]
    return {
        **spacing.REFERENCE,
        A: ((0, 1), 0, y - 6, x, y + 6),
        B: ((1, 0), u - 6, 0, u + 6, v),
    }


def evidence():
    result = spacing.survey(profiles())
    result["controls"] = [
        "missing web",
        "skewed solid",
        "reverted Web 08",
        "poisoned report",
    ]
    return json.loads(json.dumps(result, allow_nan=False))


class ParallelSpacing(unittest.TestCase):
    def test_present(self):
        raw = (ROOT / "sources/Web07/Curves_Assembly.FCStd").read_bytes()
        self.assertEqual(sha256(raw).hexdigest(), spacing.SOURCE)
        report = evidence()
        spacing.validate(report)
        self.assertEqual(
            (report["webs"], report["cheeks"], report["seam_panels"]), (48, 6, 16)
        )
        self.assertEqual(report["combinations"], 1056)
        self.assertEqual(len(report["gaps_mm"]), 204)
        self.assertEqual(len(report["same_frame_mm"]), 47)
        self.assertEqual(report["same_frame_mm"][A_PAIR], 50)
        self.assertEqual(report["gaps_mm"][A + " / Module_C2BMatingCheek"], 62)
        self.assertEqual(report["below_target_mm"], {RETAINED: 43.731477})
        self.assertNotIn(B_PAIR, report["gaps_mm"])
        self.assertNotIn("Module_C3BWeb02_1 / Module_C3BMatingCheek", report["gaps_mm"])
        self.assertAlmostEqual(
            report["same_frame_mm"]["Frame_S3Web01 / Frame_S3JoinC2_S3"], 189.5
        )

        # A corner, a shared endpoint and a skew face cannot create a parallel clearance.
        rail = ((0, 1), 0, 0, 100, 12)
        self.assertIsNone(spacing.gap(((0, 1), 100, 30, 120, 42), rail))
        self.assertIsNone(spacing.gap(((1, 0), 50, 12, 62, 75), rail))
        self.assertIsNone(spacing.gap(((0.01, 0.99995), 0, 24, 90, 36), rail))
        for gap in (40, 49.999999):
            self.assertEqual(spacing.grade(gap), "below target")
        for gap in (50, 50.000001):
            self.assertEqual(spacing.grade(gap), "at or above target")

    def test_missing(self):
        rows = profiles()
        for name in rows:
            with (
                self.subTest(name=name),
                self.assertRaisesRegex(ValueError, "Web or cheek inventory"),
            ):
                spacing.survey({n: row for n, row in rows.items() if n != name})
        for key in ("gaps_mm", "same_frame_mm", "below_target_mm"):
            report = evidence()
            del report[key][RETAINED]
            with self.assertRaisesRegex(ValueError, "Missing pairs " + key):
                spacing.validate(report)
        report = evidence()
        report["controls"].pop()
        with self.assertRaisesRegex(ValueError, "Spacing evidence controls"):
            spacing.validate(report)

    def test_corrupt(self):
        for value in (39.999999, 0, -1):
            with self.assertRaisesRegex(ValueError, "Below 40 mm"):
                spacing.grade(value)
        rows = profiles()
        # The old position fails outright. A 1 mm move still clears the hard
        # minimum but breaks the agreed station. Web 03 must remain fixed.
        for key, part, reason in [
            (A, ((0, 1), 0, 661.5, 622.500038, 673.5), "Below 40 mm"),
            (A, ((0, 1), 0, 695.623312, 601.027027, 707.623312), "Datum"),
            (B, ((1, 0), 683.698683, 0, 695.698683, 586.386837), "Datum"),
            (B, ((0.99995, 0.01), 661.5, 0, 673.5, 608.944398), "Datum"),
        ]:
            with self.assertRaisesRegex(ValueError, reason + " " + key):
                spacing.survey({**rows, key: part})
        # A remote seam is included even though its gap is not in the 47 local rows.
        for value, reason in [
            (50, "Gap evidence"),
            (math.nan, "Invalid gap"),
            (True, "Invalid gap"),
        ]:
            report = evidence()
            report["gaps_mm"][A + " / Module_C2BMatingCheek"] = value
            with self.assertRaisesRegex(ValueError, reason):
                spacing.validate(report)
