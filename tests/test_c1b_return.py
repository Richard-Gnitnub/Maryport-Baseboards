"""Guard the owner-selected standard and the one local C1B drawing change."""

import json
import re
import subprocess
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "docs/c1b-return"
NAME = "02-C1B-03-09-R2-exploded"
OLD = ROOT / "docs/web07/02-C1B-03-09-exploded.svg"
SHEET = HERE / (NAME + ".svg")
STD = "cefe9862273c003b4f2dc9723461e3e2433069852c9a017396284d235dee6711"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def standard(info):
    check(
        info.get("reference_sha256") == STD
        and info.get("reference_sheet") == "docs/web07/01-C1A-07-exploded.svg",
        "Approved drawing",
    )
    check(
        sha256((ROOT / info["reference_sheet"]).read_bytes()).hexdigest() == STD,
        "Source changed",
    )
    check(
        info.get("reference_mm")
        == {
            "finger": [12, 12],
            "socket": [12.2, 12.2],
            "shoulder_radius": 4,
            "upper_first_pilot_second": [10, 28, 46],
            "lower_first_pilot_second": [10, 33, 56],
        },
        "Approved Web 07 dimensions",
    )
    check(info.get("manufacturing") == "BLOCKED", "Release state")


def coordinates(svg):
    root = ET.fromstring(svg)
    el = root.find(".//*[@id='A-outline']")
    check(el is not None, "Missing upper former")
    check("transform" not in el.attrib, "Unexpected transform")
    # Invert the original sheet projection in the Web 09 reference frame.
    result = []
    for x, y in re.findall(r"([0-9.]+),([0-9.]+)", el.get("d")):
        u, v = float(x) - 838, float(y) - 320
        result.append(((-0.88 * u - 3.13 * v) / 5.7932, (0.76 * u - 3.88 * v) / 5.7932))
    return result


def shoulder(p):
    # The inside straight must meet the original return with a quarter-circle.
    # Paper coordinates are rounded to 0.1 px. Bounds below only allow for plotting.
    low = -25.73048

    def find(d, t):
        idx = [
            j for j, (x, y) in enumerate(p) if abs(x - d) < 0.07 and abs(y - t) < 0.07
        ]
        check(len(idx) == 1, "Missing tangent or retained end")
        return idx[0]

    i, j, k = find(94, low + 4), find(98, low), find(116, low)
    check(i > 0 and i + 8 <= j and j + 1 == k, "Interrupted return")
    check(abs(p[i - 1][0] - 94) < 0.07 and p[i - 1][1] > 6, "Recess at A")
    for x, y in p[i : j + 1]:
        check(
            93.93 <= x <= 98.07
            and low - 0.07 <= y <= low + 4.07
            and abs(((x - 98) ** 2 + (y - low - 4) ** 2) ** 0.5 - 4) < 0.07,
            "Damaged R4",
        )
    check(
        all(
            x <= u + 0.01 and y >= v - 0.01
            for (x, y), (u, v) in zip(p[i:j], p[i + 1 : j + 1], strict=True)
        ),
        "Arc reverses",
    )
    return i, k


class ApprovedStandard(unittest.TestCase):
    def test_present(self):
        data = (HERE / "decision.json").read_bytes()
        standard(json.loads(data))
        self.assertEqual(
            sha256(data).hexdigest(),
            "e5f24f3dbd7c5adb3b8fd22805c9d675076d768438f758b688778f6a928e7a4b",
        )

    def test_missing(self):
        info = json.loads((HERE / "decision.json").read_bytes())
        del info["reference_sheet"]
        with self.assertRaisesRegex(ValueError, "Approved drawing"):
            standard(info)

    def test_corrupt(self):
        info = json.loads((HERE / "decision.json").read_bytes())
        info["reference_mm"]["upper_first_pilot_second"] = [10, 33, 56]
        with self.assertRaisesRegex(ValueError, "Web 07 dimensions"):
            standard(info)


class UpperReturn(unittest.TestCase):
    def test_present(self):
        raw = SHEET.read_bytes()
        i, k = shoulder(coordinates(raw))
        old = coordinates(OLD.read_bytes())
        p = coordinates(raw)
        self.assertEqual(old[:i], p[:i])
        self.assertEqual(old[-3:], p[k:])
        prev, current = map(ET.fromstring, (OLD.read_bytes(), raw))
        for key in [
            "B",
            "W",
            "X",
            "guides",
            "edge-key",
            "section",
            "key-A",
            "key-B",
            "key-W",
            "key-X",
        ]:
            xpath = f".//*[@id='{key}']"
            self.assertEqual(
                ET.tostring(prev.find(xpath)), ET.tostring(current.find(xpath))
            )

        def cuts(root):
            return [
                e.attrib
                for e in root.iter()
                if e.get("id", "").startswith(
                    ("A-socket-", "B-socket-", "bore-", "seat-")
                )
            ]

        self.assertEqual(len(cuts(prev)), 14)
        self.assertEqual(cuts(prev), cuts(current))
        # A local proof cannot replace its own independent review record.
        reg = SHEET.with_suffix(".json").read_bytes()
        self.assertEqual(
            sha256(reg).hexdigest(),
            "e7baf683fc79491156f95833921b7148ace13346f026fa6c49d50690ee968770",
        )
        for ext in ("svg", "png"):
            self.assertEqual(
                sha256(SHEET.with_suffix("." + ext).read_bytes()).hexdigest(),
                json.loads(reg)[ext + "_sha256"],
            )
        self.assertEqual(
            sha256((HERE / "draw.cjs").read_bytes()).hexdigest(),
            "b69d02efbb836ea08853c60938b9f8aa64cebe8302c985039cc24f94b67e8091",
        )
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(["node", str(HERE / "draw.cjs"), d], check=True, timeout=30)
            self.assertEqual((Path(d) / SHEET.name).read_bytes(), raw)

    def test_missing(self):
        with self.assertRaisesRegex(ValueError, "Missing tangent"):
            shoulder(coordinates(OLD.read_bytes()))

    def test_corrupt(self):
        p = coordinates(SHEET.read_bytes())
        i, _ = shoulder(p)
        q = p.copy()
        q.insert(i, (91, -16))
        with self.assertRaisesRegex(ValueError, "Recess at A"):
            shoulder(q)
        q = p.copy()
        x, y = q[i + 5]
        q[i + 5] = (x + 0.5, y)
        with self.assertRaisesRegex(ValueError, "Damaged R4"):
            shoulder(q)
