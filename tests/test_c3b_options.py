"""C3B review. Independent stations from the original sheet and native end probes."""

import json
import re
import subprocess
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "docs/c3b-options"
SVG = HERE / "C3B-02-options.svg"
CAD = "a028fa95f42481efd988907dd3a778cc9986231a0b1b46e9ff85c13d371b6287"
SECTIONS = ROOT / "docs/web07/sections.json"
NS = "{http://www.w3.org/2000/svg}"
# Old end datum. Neither alternative translates the joint with the tip.
STATIONS = {"A": [12, 30, 48], "B": [12, 35, 58]}
WITNESS = {
    "keep": (0, 2.0, 2242.32797745, 620.86827653),
    "trim": (2, 3.083717, 2241.39458244, 619.42043077),
}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def find(group, key):
    result = group.findall(f".//*[@id='{key}']")
    need(len(result) == 1, "Missing or duplicate " + key)
    return result[0]


def points(group, key):
    shape = find(group, key).get("d", "")
    need(
        re.fullmatch(r"M-?[\d.]+,-?[\d.]+(?:L-?[\d.]+,-?[\d.]+)+Z?", shape),
        "Path " + key,
    )
    return [
        (float(x), float(y)) for x, y in re.findall(r"(-?[\d.]+),(-?[\d.]+)", shape)
    ]


def close(got, expected, why):
    # Only paper rounding to 0.1 px. No allowance on engineering dimensions.
    need(
        len(got) == len(expected)
        and all(
            abs(u - v) <= 0.05001 for p, q in zip(got, expected) for u, v in zip(p, q)
        ),
        why,
    )


def verify(doc, reg):
    need(reg.get("cad_sha256") == CAD and reg.get("web_axis_x_mm") == 2250, "Datum")
    need(
        reg.get("parts") == {"A": "02A-01", "B": "01A-01", "W": "02A-02"},
        "Part identities",
    )
    need(
        reg.get("decision") == "OPEN" and reg.get("release") == "BLOCKED",
        "Review scope",
    )
    need(
        reg.get("details") == list(WITNESS)
        and set(reg.get("options", {})) == set(WITNESS),
        "Options",
    )
    need("1.95–2.05 mm" in "".join(doc.itertext()), "Setback limits")
    for i, (key, (trim, minimum, mx, my)) in enumerate(WITNESS.items()):
        panel = find(doc, key)
        need(
            all("transform" not in node.attrib for node in panel.iter()),
            "Shifted reference",
        )
        row = reg["options"][key]
        need(
            row.get("trim_mm") == trim
            and row.get("tip_y_mm") == 619.770852 - trim
            and row.get("minimum_gap_mm") == minimum
            and row.get("nearest_xy_mm") == [mx, my],
            "Measured setback",
        )
        labels = [t.text for t in panel.iter(NS + "text")]
        need(
            labels.count(f"{minimum:.3f} mm") == 2
            and ("Outside current range" if i else "Within current range") in labels
            and f"{6 - trim} mm" in labels
            and f"First finger centre {12 - trim} mm from tip" in labels,
            "Setback labels",
        )
        origin = 735 + i * 980
        tip = origin - trim * 19
        close(
            points(panel, "gap-" + key),
            [(tip, 614), (origin + 19 * (my - 619.770852), 500 + 19 * (2250 - mx))],
            "Gap endpoints",
        )
        close(
            points(panel, "plan-" + key),
            [(origin - 722, 386), (tip, 386), (tip, 614), (origin - 722, 614)],
            "Plan tip",
        )
        close(
            points(panel, "finger-" + key),
            [
                (origin - 342, 386),
                (origin - 114, 386),
                (origin - 114, 614),
                (origin - 342, 614),
            ],
            "Front finger",
        )
        need(
            find(panel, "nose-" + key).get("d") == f"M{origin - 114} 361H{tip}",
            "Axial dimension",
        )
        # Project the paired profile from the Web 07 proposal at f401d39.
        section = [
            (trim, 88),
            (6, 88),
            (6, 100),
            (18, 100),
            (18, 88),
            (42, 88),
            (42, 100),
            (54, 100),
            (54, 88),
            (64.15, 88),
            (64.15, 100),
            (93, 100),
            (93, 12),
            (64, 12),
            (64, 0),
            (52, 0),
            (52, 12),
            (18, 12),
            (18, 0),
            (6, 0),
            (6, 12),
            (trim, 12),
        ]
        x0 = 618 + i * 980
        close(
            points(panel, "web-" + key),
            [(x0 - 6 * d, 1094 - 2.62 * z) for d, z in section],
            "Paired section",
        )
        for layer, stations in STATIONS.items():
            need(row.get(layer) == [d - trim for d in stations], "Moved station")
            start, axis, last = stations
            pilot = points(panel, f"pilot-{layer}-{key}")
            z, sign = (832, 1) if layer == "A" else (1094, -1)
            close(
                pilot,
                [
                    (x0 - 6 * (axis + u), z + sign * 2.62 * v)
                    for u, v in [
                        (-3.1, 0),
                        (-1.75, 1.35),
                        (-1.75, 12),
                        (-1, 12),
                        (-1, 25.4),
                        (0, 26),
                        (1, 25.4),
                        (1, 12),
                        (1.75, 12),
                        (1.75, 1.35),
                        (3.1, 0),
                    ]
                ],
                "Fixing profile",
            )
            for j, (a, b) in enumerate(
                [
                    (-13.235403, start - 6.1),
                    (start + 6.1, last - 6.1),
                    (last + 6.1, 64 if layer == "A" else 93),
                ]
            ):
                close(
                    points(panel, f"{key}-{layer}-{j}"),
                    [
                        (x0 - 6 * d, z + sign * 2.62 * h)
                        for d, h in [(a, 0), (b, 0), (b, 12), (a, 12)]
                    ],
                    "Former profile",
                )


class TipOptions(unittest.TestCase):
    def setUp(self):
        self.raw = SVG.read_bytes()
        self.reg = json.loads(SVG.with_suffix(".json").read_bytes())

    def test_present(self):
        verify(ET.fromstring(self.raw), self.reg)
        section = SECTIONS.read_bytes()
        self.assertEqual(
            sha256(section).hexdigest(),
            "60b9453a47a17e6ce7192bdb7c6e728a3f2e2a1e61308775e24eff17848c0b9a",
        )
        for name in ("C3B02Upper", "C3B02Lower"):
            record = json.loads(section)["probes"][name]
            self.assertEqual(
                [record["setback_at_0"], record["setback_at_2"]], [2, 3.083717]
            )
        # The approved Web 07 sections and the captured browser proof are independent of redraws.
        # Pin the visually inspected browser capture independently of the editable register.
        self.assertEqual(
            self.reg["png_sha256"],
            "8f08bf055e950613e726094d4530ceeee0c60767953552eb0ccaa0cad34e6b44",
        )
        self.assertEqual(sha256(self.raw).hexdigest(), self.reg["svg_sha256"])
        self.assertEqual(
            sha256(SVG.with_suffix(".png").read_bytes()).hexdigest(),
            self.reg["png_sha256"],
        )
        with tempfile.TemporaryDirectory() as td:
            new = Path(td) / "sheet"
            subprocess.run(
                ["node", str(HERE / "draw.cjs"), str(new)], check=True, timeout=30
            )
            self.assertEqual((new / SVG.name).read_bytes(), self.raw)
            self.assertEqual(
                json.loads((new / SVG.with_suffix(".json").name).read_bytes()),
                {
                    k: v
                    for k, v in self.reg.items()
                    if k not in ("svg_sha256", "png_sha256")
                },
            )

    def test_missing(self):
        for key in ("keep", "trim", "gap-keep", "web-trim", "pilot-B-trim", "keep-A-1"):
            doc = ET.fromstring(self.raw)
            find(doc, key).attrib.pop("id")
            with (
                self.subTest(key=key),
                self.assertRaisesRegex(ValueError, "Missing or duplicate " + key),
            ):
                verify(doc, self.reg)

    def test_corrupt(self):
        for key, reason in [
            ("web-trim", "Paired section"),
            ("pilot-A-keep", "Fixing profile"),
            ("gap-trim", "Gap endpoints"),
            ("trim-B-1", "Former profile"),
        ]:
            doc = ET.fromstring(self.raw)
            element = find(doc, key)
            element.set(
                "d",
                re.sub(
                    r"[\d.]+(?=,)",
                    lambda m: str(float(m.group()) + 6),
                    element.get("d"),
                ),
            )
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, reason):
                verify(doc, self.reg)
        with self.assertRaisesRegex(ValueError, "Setback labels"):
            verify(
                ET.fromstring(
                    self.raw.replace(b"Outside current range", b"Within current range")
                ),
                self.reg,
            )
        self.reg["options"]["trim"]["B"][1] = 35
        with self.assertRaisesRegex(ValueError, "Moved station"):
            verify(ET.fromstring(self.raw), self.reg)
