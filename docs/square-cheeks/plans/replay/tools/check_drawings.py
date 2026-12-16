"""Check each saved SVG against the native survey and GUI plan profiles in millimetres."""

from xml.etree import ElementTree as ET
from pathlib import Path
from collections import Counter
import hashlib
import json
import math
import re
import sys
import unittest

work = Path(sys.argv[1])
D = work / "ready/Drawings"
survey = work / "corners/sections.json"
source = work / "outline/plans.json"
if (
    hashlib.sha256(survey.read_bytes()).hexdigest()
    != "a6a41e99c84211a18b0cb2e998b78bf0bf646f59f3dead7387b596fc724af075"
):
    raise ValueError("Unrecognised native survey")
if (
    hashlib.sha256(source.read_bytes()).hexdigest()
    != "f4d726f5973d9d929ca0b759b33799fd27e3d7d84982aae16788750e2fa73556"
):
    raise ValueError("Unrecognised outline replay")
ends = json.loads(survey.read_text())["ends"]
plans = json.loads(source.read_text())["plans"]
bounds = {"C1": (0, 3340, 1335), "C2": (0, 1335, 1335), "C3": (1750, 1000, 1000)}
normal = {"C1": (1, 0), "C2": (1, 0), "C3": (0.01596695514965057, 0.9998725200460552)}


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def check_path(e, polygons, fit):
    d = e.get("d")
    need(not re.search("[^MLZ. 0-9-]", d), "unsupported geometry")
    rings = d.split("M")[1:]
    need(len(rings) == len(polygons), "subpath inventory")
    for ring, poly in zip(rings, polygons):
        points = ring.rstrip("Z").split("L")
        need(len(poly) == len(points), "vertex inventory")
        for p, ref in zip(points, poly):
            xy = list(map(float, p.split()))
            need(math.dist(xy, fit(*ref)) < 0.001, "displaced profile")


def check(doc, pair, layer):
    group = pair == "All"
    need(
        not any(
            "transform" in e.attrib
            or e.get("opacity") == "0"
            or e.get("display") == "none"
            for e in doc.iter()
        ),
        "hidden or moved",
    )
    text = " ".join(doc.itertext())
    for index, c in enumerate(bounds):
        if not group and pair != c:
            continue
        P = [plans[c + s + layer] for s in "AB"]
        x0, y0, width = bounds[c]
        if group:
            scale = 514 / 1335
            x = 56 + index * 616 + 31 + (514 - width * scale) / 2
            y = 224 + (514 - width * scale) / 2
        else:
            x, y, scale = 80, 227, 786 / width

        def plan(u, v):
            return (x + (u - x0) * scale, y + (y0 - v) * scale)

        def verify_shapes(g, mode, fit, main=False):
            need(g is not None, "missing view")
            items = {
                p["name"]: p for v in P for p in v["parts"] if main or "proposed" in p
            }
            wanted = {
                (p["name"], k)
                for p in items.values()
                for k in ["current", "context"]
                if p[k] and (k == "current" or (main and "proposed" not in p))
            }
            paths = g.findall(".//*[@data-source]")
            found = [(e.get("data-source"), e.get("data-plane")) for e in paths]
            need(Counter(found) == Counter(wanted), "missing component")
            for e, (name, plane) in zip(paths, found):
                p = items[name]
                check_path(
                    e,
                    p["proposed"]
                    if mode == "proposed" and "proposed" in p
                    else p[plane],
                    fit,
                )

        verify_shapes(doc.find(f'.//*[@id="plan-{c}-{layer}"]'), "proposed", plan, True)
        for k in "AB":
            end = ends[c + k + layer]
            need(end["part"] in text and str(end["setback"]) + " mm" in text, "label")
        for j, mode in enumerate(["current", "proposed"]):
            g = doc.find(f'.//*[@id="{c}-{layer}-{mode}"]')
            if group:
                mid = (56 + 616 * index + 138.5 + 297 * j, 941.5)
                s = 6.2
            elif c == "C3":
                mid = (1201 + 452 * j, 612.5)
                s = 9.8
            else:
                mid = (1427, 397 + 431 * j)
                s = 9.8
            a, b = P[0]["new"][0]
            dx, dy = normal[c]

            def magnify(u, v):
                return (mid[0] + (u - a - 7 * dx) * s, mid[1] - (v - b - 7 * dy) * s)

            verify_shapes(g, mode, magnify)
            for key, tag in [
                ("old", 'data-edge="existing"'),
                ("new", 'data-edge="square"'),
                ("fill", 'data-change="extension"'),
            ]:
                paths = g.findall(".//*[@" + tag + "]")
                need(len(paths) == (2 if j or key == "old" else 0), "missing edge")
                for e, v in zip(paths, P):
                    check_path(e, [v[key]], magnify)
                    if key == "new":
                        need(e.get("stroke") == "#007862", "square colour")
                    if key == "fill":
                        need(e.get("fill") == "url(#gain)", "hatch")


class Plans(unittest.TestCase):
    def test_present(self):
        paths = list(D.glob("*.svg"))
        self.assertEqual(
            {p.stem for p in paths},
            {
                c + "-" + h
                for c in ["All", "C1", "C2", "C3"]
                for h in ["Upper", "Lower"]
            },
        )
        for p in paths:
            check(ET.parse(p).getroot(), *p.stem.split("-"))

    def test_missing(self):
        d = ET.parse(D / "C1-Upper.svg").getroot()
        d.find(".//*[@data-source]").attrib.pop("data-source")
        with self.assertRaisesRegex(ValueError, "missing component"):
            check(d, "C1", "Upper")

    def test_corrupt(self):
        d = ET.parse(D / "All-Lower.svg").getroot()
        q = d.find('.//*[@id="C3-Lower-proposed"]//*[@data-edge="square"]')
        q.set(
            "d",
            re.sub(
                r"^M([0-9.]+)", lambda m: "M" + str(float(m.group(1)) + 2.0), q.get("d")
            ),
        )
        with self.assertRaisesRegex(ValueError, "displaced profile"):
            check(d, "All", "Lower")


if __name__ == "__main__":
    unittest.main(argv=sys.argv[:1], verbosity=2)
