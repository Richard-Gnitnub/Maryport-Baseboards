"""C2 drawing only. Check the drawn material and dimensions against independent datums."""

import json
import math
import re
import subprocess
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs/c2-clearance"
NAME = "C2-web-clearance"
CAD = "9e528e5b72dbdc5eb739c6a401fdc1db372072971d0d60ce934835b10246dbe6"
# Independent solution from the full-width tips and the outer curves in 1d5e5c1.
POSITIONS = {
    "08": ((622.500038, 667.5), (601.027027, 702.623312)),
    "03": ((667.5, 608.944398), (689.698683, 586.386837)),
}
CHEEK = (649.247009, 622.623312)
LIMIT = 40


def need(ok, why):
    if not ok:
        raise ValueError(why)


def get(node, key):
    hits = node.findall(f".//*[@id='{key}']")
    need(len(hits) == 1, "Missing or duplicate " + key)
    return hits[0]


def coords(node):
    d = node.get("d", "")
    need(re.fullmatch(r"M[\d.]+,[\d.]+(?:L[\d.]+,[\d.]+)+Z?", d), "Unexpected segment")
    return [(float(x), float(y)) for x, y in re.findall(r"([\d.]+),([\d.]+)", d)]


def verify(sheet):
    # Use the anchors in the drawing, not the claimed numbers on the dimension labels.
    for i, k in enumerate(("current", "proposed")):

        def pixel(x, y, i=i):
            return (60 + i * 980 + 3.6 * (x - 495), 270 + 3.6 * (735 - y))

        def compare(key, points):
            got = coords(get(sheet, key))
            need(
                len(got) == len(points)
                and all(math.dist(p, pixel(*q)) < 0.073 for p, q in zip(got, points)),
                "Position " + key,
            )

        x, y = POSITIONS["08"][i]
        u, v = POSITIONS["03"][i]
        compare("web-08-" + k, [(495, y + 6), (x, y + 6), (x, y - 6), (495, y - 6)])
        compare("web-03-" + k, [(u - 6, v), (u + 6, v), (u + 6, 510), (u - 6, 510)])
        for mark, lo in [("A", 634.623312), ("B", 622.623312)]:
            compare(
                "cheek-" + mark + "-" + k,
                [(495, lo + 12), (CHEEK[0], lo + 12), (CHEEK[0], lo), (495, lo)],
            )
        near = (u - 6, v)
        for web, start, end in [
            ("08", (575, 646.623312), (575, y - 6)),
            ("03", CHEEK, near),
        ]:
            g = get(sheet, "gap-" + web + "-" + k)
            p, q = coords(g.find("{*}path"))
            need(
                math.dist(p, pixel(*start)) < 0.073
                and math.dist(q, pixel(*end)) < 0.073,
                "Dimension " + web,
            )
            gap = math.dist(start, end)
            need(
                (abs(gap - 50) < 1e-5 and gap >= LIMIT) if i else gap < LIMIT,
                "Margin " + web,
            )
        need("A144,144" in get(sheet, "limit-" + k).get("d", ""), "40 mm radius")
        if i:
            for n in POSITIONS:
                need(
                    coords(get(sheet, "old-" + n))
                    == [
                        (round(x + 980, 1), y)
                        for x, y in coords(get(sheet, "web-" + n + "-current"))
                    ],
                    "Ghost " + n,
                )
    # The SVG stores each projected endpoint to 0.1 px. Project and round
    # each endpoint separately so the test checks both absolute positions.
    for key in ("08", "03"):
        p, q = coords(get(sheet, "move-" + key).find("{*}path"))
        axis = int(key == "08")
        expected = [
            round(270 + (735 - y) * 3.6 if axis else 1040 + (x - 495) * 3.6, 1)
            for x, y in POSITIONS[key]
        ]
        need(
            [p[axis], q[axis]] == expected and p[1 - axis] == q[1 - axis],
            "Motion " + key,
        )
    text = [t.text for t in sheet.findall(".//{*}text")]
    for label in [
        "14.88 mm",
        "18.36 mm",
        "35.12 mm up",
        "22.20 mm right",
        "40 mm minimum   /   50 mm target",
    ]:
        need(text.count(label) == 1, "Caption " + label)
    need(text.count("50.00 mm") == 2, "Target labels")


class C2Positions(unittest.TestCase):
    def setUp(self):
        self.root = ET.parse(DOC / (NAME + ".svg")).getroot()

    def test_present(self):
        verify(self.root)
        self.assertEqual(
            sha256(
                (ROOT / "sources/Web07/Curves_Assembly.FCStd").read_bytes()
            ).hexdigest(),
            CAD,
        )
        raw = (DOC / "positions.json").read_bytes()
        self.assertEqual(
            sha256(raw).hexdigest(),
            "1678915a2206fe9ca587eb3a876f2c1856e5cdfea0d9fbbbb2dc16b8a43406d6",
        )
        result = json.loads(raw)
        self.assertEqual(
            (result["minimum"], result["target"], result["cad"]), (40, 50, CAD)
        )
        for k, n in [("C2A", "08"), ("C2B", "03")]:
            part = result["parts"][k]
            for layer in ["Upper", "Lower"]:
                layer_data = part["layers"][layer]
                self.assertEqual(tuple(layer_data["tip"]), POSITIONS[n][1])
                self.assertEqual(layer_data["setbacks"], [2, 2])
                self.assertGreater(layer_data["outside_stock_mm2"], 0)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "review"
            subprocess.run(["node", DOC / "draw.cjs", out], check=True)
            for ext in [".svg", ".json"]:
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
        for key in [
            "web-08-current",
            "web-03-proposed",
            "limit-current",
            "gap-08-proposed",
            "move-03",
            "old-08",
        ]:
            obj = get(self.root, key)
            obj.set("id", "absent")
            with self.assertRaisesRegex(ValueError, "Missing or duplicate " + key):
                verify(self.root)
            obj.set("id", key)

    def test_corrupt(self):
        for key in ["web-08-proposed", "web-03-proposed", "cheek-B-current"]:
            obj = get(self.root, key)
            original = obj.get("d")
            # A 1 mm shift preserves area and every printed dimension.
            obj.set(
                "d",
                re.sub(
                    r"([ML])([\d.]+),",
                    lambda m: m[1] + str(float(m[2]) + 3.6) + ",",
                    original,
                ),
            )
            with self.assertRaisesRegex(ValueError, "Position " + key):
                verify(self.root)
            obj.set("d", original)
        limit = get(self.root, "limit-proposed")
        limit.set("d", limit.get("d").replace("A144,144", "A140,140"))
        with self.assertRaisesRegex(ValueError, "40 mm radius"):
            verify(self.root)
