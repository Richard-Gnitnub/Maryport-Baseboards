"""The arrow moves the C3B web axis right. A tip change alone must fail."""

import json
import math
import re
import subprocess
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parents[1] / "docs/c3b-lateral"
SVG = HERE / "C3B-02-lateral.svg"
NATIVE = "a028fa95f42481efd988907dd3a778cc9986231a0b1b46e9ff85c13d371b6287"
# Separate measurements against the two unchanged native curved edges.
X, Y = 2285, 684.960978
OX, OY = 2250, 619.770852
STATIONS = {"A": [10, 28, 46], "B": [10, 33, 56]}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def element(group, key):
    hits = group.findall(f".//*[@id='{key}']")
    need(len(hits) == 1, "Missing or duplicate " + key)
    return hits[0]


def vertices(group, key):
    d = element(group, key).get("d", "")
    need(re.fullmatch(r"M[\d.]+,[\d.]+(?:L[\d.]+,[\d.]+)+Z?", d), "Path type")
    return [(float(x), float(y)) for x, y in re.findall(r"([\d.]+),([\d.]+)", d)]


def check(doc, data, reg):
    need(
        reg.get("decision") == "OPEN" and reg.get("manufacturing") == "BLOCKED",
        "Unsupported approval",
    )
    need(reg.get("cad_sha256") == data.get("cad") == NATIVE, "Input assembly")
    need(
        reg.get("tip_xy_mm") == [[OX, OY], [X, Y]]
        and reg.get("trial_shift_mm") == 35
        and reg.get("extension_mm") == 65.190126,
        "Whole web move",
    )
    need(reg.get("stations_from_new_tip_mm") == STATIONS, "Web 07 stations")
    for layer, expected in STATIONS.items():
        q = data[layer]
        need(q["tip_y"] == Y and q["stations"] == expected, "Layer stations")
        need(
            q["gap_and_witness"]
            == [[2, 2242.327977, 620.868277], [2, 2277.161498, 685.748323]],
            "Edge witness",
        )
        need(
            len(q["plan_margins"]) == 3 and min(q["plan_margins"]) > 0, "Exposed socket"
        )
    left, right = element(doc, "current"), element(doc, "trial")
    for group in (left, right):
        need(all("transform" not in e.attrib for e in group.iter()), "Shifted group")
    need(element(right, "shift").get("d") == "M1418 898H1565", "Arrow span")
    arrow = vertices(right, "right-arrow")
    need(arrow[0] == (1565, 898) and all(p[0] < 1565 for p in arrow[1:]), "Right arrow")
    for panel, x0, key, x, y in [
        (left, 60, "current", OX, OY),
        (right, 1040, "trial", X, Y),
    ]:

        def project(u, v, x0=x0):
            return x0 + 4.2 * (u - 2160), 278 + 4.2 * (710 - v)

        def match(name, pts, panel=panel, project=project):
            got = vertices(panel, name)
            need(
                len(pts) == len(got)
                and all(math.dist(project(*a), b) < 0.071 for a, b in zip(pts, got)),
                name + " geometry",
            )

        def box(u, v, low):
            return [(u - 6, v), (u + 6, v), (u + 6, low), (u - 6, low)]

        match("body-" + key, box(x, y, 515))
        match("stock-" + key, box(x, y - (62.15 if panel is right else 41.12396), 515))
        match("glue-" + key, data["glue"])
        match("former-" + key, data["original" if panel is left else "shoulder"])
        for d in [12] if panel is left else [10, 46]:
            match(f"{key}-finger-{d}", box(x, y - d + 6, y - d - 6))
            match(
                f"{key}-socket-{d}",
                [(x + u - OX, y - d + v - (OY - 12)) for u, v in data["socket"]],
            )
        if panel is right:
            match("old-web", box(OX, OY, 515))
            match("minimum", [(2277.161498, 685.748323), (X - 6, Y)])
            for radius in ["13.02", "7.35"]:
                seat = right.findall(f".//*[@r='{radius}']")
                need(
                    len(seat) == 1
                    and math.dist(
                        project(X, Y - 28),
                        [float(seat[0].get(i)) for i in ("cx", "cy")],
                    )
                    < 0.001,
                    "Screw axis",
                )


class LateralMove(unittest.TestCase):
    def setUp(self):
        self.doc = ET.fromstring(SVG.read_bytes())
        self.data = json.loads((HERE / "profiles.json").read_bytes())
        self.reg = json.loads(SVG.with_suffix(".json").read_bytes())

    def test_present(self):
        check(self.doc, self.data, self.reg)
        self.assertEqual(
            self.reg["profiles_sha256"],
            sha256((HERE / "profiles.json").read_bytes()).hexdigest(),
        )
        self.assertEqual(
            self.reg["png_sha256"],
            "b669503fa0b09414dbbcede9d4ea77eb789a2572f64316c2040465384e741753",
        )
        for ext in ("png", "svg"):
            self.assertEqual(
                self.reg[ext + "_sha256"],
                sha256(SVG.with_suffix("." + ext).read_bytes()).hexdigest(),
            )
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "render"
            subprocess.run(
                ["node", str(HERE / "draw.cjs"), str(out)], check=True, timeout=30
            )
            self.assertEqual((out / SVG.name).read_bytes(), SVG.read_bytes())
            self.assertEqual(
                json.loads((out / SVG.with_suffix(".json").name).read_bytes()),
                {
                    k: v
                    for k, v in self.reg.items()
                    if k not in ("svg_sha256", "png_sha256")
                },
            )

    def test_missing(self):
        for key in [
            "current",
            "trial",
            "old-web",
            "trial-finger-46",
            "trial-socket-10",
            "right-arrow",
        ]:
            doc = ET.fromstring(SVG.read_bytes())
            element(doc, key).attrib.pop("id")
            with (
                self.subTest(key=key),
                self.assertRaisesRegex(ValueError, "Missing or duplicate " + key),
            ):
                check(doc, self.data, self.reg)

    def test_corrupt(self):
        for key, reason, delta in [
            ("body-trial", "body-trial geometry", -147),
            ("glue-trial", "glue-trial geometry", 1),
            ("trial-finger-46", "trial-finger-46 geometry", 4.2),
        ]:
            doc = ET.fromstring(SVG.read_bytes())
            part = element(doc, key)
            part.set(
                "d",
                re.sub(
                    r"[\d.]+(?=,)",
                    lambda m, delta=delta: str(float(m.group()) + delta),
                    part.get("d"),
                ),
            )
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, reason):
                check(doc, self.data, self.reg)
        reversed_arrow = ET.fromstring(SVG.read_bytes())
        element(reversed_arrow, "right-arrow").set("d", "M1418,898L1442,884L1442,912Z")
        with self.assertRaisesRegex(ValueError, "Right arrow"):
            check(reversed_arrow, self.data, self.reg)
        self.data["B"]["gap_and_witness"][1][0] = 3.083717
        with self.assertRaisesRegex(ValueError, "Edge witness"):
            check(self.doc, self.data, self.reg)
