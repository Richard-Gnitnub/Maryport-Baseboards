"""Check 05D-05 and its mate in both plans against the independent end survey."""

import json
import re
import subprocess
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs/square-cheeks"
NAME = "C2A-square-cheeks"
MODEL = ROOT / "sources/SquareCollar/Curves_Assembly.FCStd"
# Measured inner and outer endpoints of the retained cheek profiles, relative
# to the 76 mm end plane. Preserving the positions does not approve a cut.
DATUMS = {
    "Upper-J": (28.496004, 37.316510),
    "Upper-K": (28.496004, 19.175738),
    "Lower-J": (58.234336, 66.518097),
    "Lower-K": (58.234336, 49.511894),
}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def mark(sheet, key):
    matches = sheet.findall(f".//*[@id='{key}']")
    need(len(matches) == 1, "Absent or duplicate " + key)
    return matches[0]


def verify(sheet, survey):
    def path(key):
        obj = mark(sheet, key)
        d = obj.get("d", "")
        need(
            not obj.get("transform")
            and re.fullmatch(r"M[\d.]+,[\d.]+(?:L[\d.]+,[\d.]+)+Z?", d),
            "Outline " + key,
        )
        return [(float(x), float(y)) for x, y in re.findall(r"([\d.]+),([\d.]+)", d)]

    need(
        survey["cad"]
        == "5882f45d967e2889ce3ff3b683deda6f9fcd203bfc6533fb115900689432c8d3"
        and survey["commit"] == "d74fcbd5d0f992c4bd0bf9e74d8423a0de44bc9b"
        and survey["manufacturing"] == "BLOCKED",
        "Survey identity",
    )
    rows = survey["ends"]
    expected = {
        corner + side + layer: distance
        for corner, upper, lower in (("C1", 40, 69), ("C2", 38, 67), ("C3", 45, 77))
        for side in "AB"
        for layer, distance in (("Upper", upper), ("Lower", lower))
    }
    need(rows.keys() == expected.keys(), "Twelve end interfaces")
    for name, stop in expected.items():
        r = rows[name]
        need(
            r["setback"] == stop
            and r["former_setback"] == stop - 0.012
            and r["end_gap_mm"] == 0.012
            and r["trim_mm3"] > 0
            and r["add_mm3"] > 0
            and all(s < stop for s, h in r["current"]),
            "Trial stop " + name,
        )

    for layer, y, distance in [("Upper", 485, 38), ("Lower", 906, 67)]:
        x = 1940 - 10 * distance
        for k, sign in [("J", -1), ("K", 1)]:
            key = layer + "-" + k
            edge = y + 120 * sign
            a, b = DATUMS[key]
            old = path("cheek-current-" + key)
            need(
                abs(old[1][0] - (960 - 10 * a)) < 0.051
                and abs(old[-2][0] - (960 - 10 * b)) < 0.051,
                "Old shoulder " + key,
            )
            need(
                path("cheek-proposed-" + key)
                == [(1040, y), (x, y), (x, edge), (1040, edge)],
                "Angled cheek " + key,
            )
            need(
                path("square-proposed-" + key) == [(x, edge), (x, y)],
                "Stop marker " + key,
            )
            # Nominal 0.012 mm gap rounds to 0.1 pixel in this plan.
            stop = x + 0.1
            need(
                path("former-proposed-" + key)
                == [(1940, y), (stop, y), (stop, edge), (1940, edge)],
                "Former position " + key,
            )
            original = path("former-current-" + key)[1:-1]
            gain = path("gain-proposed-" + key)
            need(
                gain
                == [(round(u + 980, 1), v) for u, v in original]
                + [(stop, edge), (stop, y)],
                "Added stock " + key,
            )


class SquareCheeks(unittest.TestCase):
    def setUp(self):
        self.sheet = ET.parse(DOC / (NAME + ".svg")).getroot()
        self.survey = json.loads((DOC / "sections.json").read_bytes())

    def test_present(self):
        verify(self.sheet, self.survey)
        spec = json.loads((DOC / (NAME + ".json")).read_bytes())
        self.assertEqual(sha256(MODEL.read_bytes()).hexdigest(), self.survey["cad"])
        self.assertEqual(spec["cad_sha256"], self.survey["cad"])
        self.assertEqual(spec["commit"], self.survey["commit"])
        self.assertEqual(spec["manufacturing"], "BLOCKED")
        self.assertEqual(
            spec["survey_sha256"],
            "a6a41e99c84211a18b0cb2e998b78bf0bf646f59f3dead7387b596fc724af075",
        )
        self.assertEqual(
            spec["survey_sha256"],
            sha256((DOC / "sections.json").read_bytes()).hexdigest(),
        )
        self.assertEqual(
            spec["trial_mm"], {k: v["setback"] for k, v in self.survey["ends"].items()}
        )
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "proof"
            subprocess.run(["node", DOC / "draw.cjs", out], check=True)
            for ext in (".svg", ".json"):
                self.assertEqual(
                    (out / (NAME + ext)).read_bytes(), (DOC / (NAME + ext)).read_bytes()
                )
        subprocess.run(
            [
                "python3",
                "-B",
                ROOT / "docs/drawing-standard/check.py",
                DOC / (NAME + ".svg"),
            ],
            check=True,
            stdout=subprocess.PIPE,
        )

    def test_missing(self):
        for prefix in ("former", "cheek", "gain", "square"):
            key = prefix + "-proposed-Lower-K"
            p = mark(self.sheet, key)
            p.attrib.pop("id")
            with self.assertRaisesRegex(ValueError, "Absent or duplicate " + key):
                verify(self.sheet, self.survey)
            p.set("id", key)
        del self.survey["ends"]["C3BUpper"]
        with self.assertRaisesRegex(ValueError, "Twelve end interfaces"):
            verify(self.sheet, self.survey)

    def test_corrupt(self):
        for key, value in (
            ("cad", "d846febc"),
            ("commit", "a" * 40),
            ("manufacturing", "PASS"),
        ):
            with self.assertRaisesRegex(ValueError, "Survey identity"):
                verify(self.sheet, {**self.survey, key: value})
        # Tilt a single corner of the stop or shift the former by one millimetre.
        for key, old, new, reason in (
            ("cheek-proposed-Upper-J", "1560,365", "1570,365", "Angled cheek"),
            ("former-proposed-Lower-K", "1270.1", "1280.1", "Former position"),
        ):
            p = mark(self.sheet, key)
            d = p.get("d")
            p.set("d", d.replace(old, new))
            with self.assertRaisesRegex(ValueError, reason):
                verify(self.sheet, self.survey)
            p.set("d", d)
        self.survey["ends"]["C1AUpper"]["setback"] = 39
        with self.assertRaisesRegex(ValueError, "Trial stop C1AUpper"):
            verify(self.sheet, self.survey)
