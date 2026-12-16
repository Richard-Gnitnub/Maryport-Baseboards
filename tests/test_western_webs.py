"""Read placed item 6 web vertices and measure against the signed-off plan."""

import json
import re
import unittest
from hashlib import sha256
from itertools import pairwise
from math import hypot
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT / "sources/SquareCheeks/Curves_Assembly.FCStd"
MODEL = ROOT / "sources/Western/Curves_Assembly.FCStd"
CURVE = ROOT / "docs/western/curve.json"
# The thirteen physical web ends in the approved item 5 assembly.
RUN = {
    "Module_C1AWeb06_1": (0, 1),
    "Module_C1AWeb07_1": (0, 1),
    "Module_C1AWeb08_1": (0, 1),
    "Module_C1BWeb03_1": (1, -1),
    "Module_C1BWeb09_1": (0, 1),
    "Module_C2AWeb08_1": (0, 1),
    "Module_C2AWeb09_1": (0, 1),
    "Module_C2AWeb10_1": (0, 1),
    "Module_C2BWeb03_1": (1, 1),
    "Module_C2BWeb04_1": (1, 1),
    "Module_C2BWeb07_1": (0, 1),
    "Frame_S1Web02": (0, 1),
    "Frame_S1Web03": (0, 1),
}


def webs(path):
    with ZipFile(path) as z:
        if len(z.namelist()) != len(set(z.namelist())):
            raise ValueError("Duplicate member")
        return {name: z.read(name + ".Shape.brp") for name in RUN}


def vertices(blob):
    """Follow OCCT V1 child placements. Extruded ends reuse old vertex records."""
    if b"CASCADE Topology V1" not in blob:
        raise ValueError("Unknown BRep format")
    text = blob.decode("ascii")
    lines = iter(text.split("\nLocations ")[1].splitlines())
    # Web BReps use only translations and half-turns around Z.
    locations = [((1, 0), (1, 0), (1, 0))]
    for _ in range(int(next(lines))):
        kind, *refs = map(int, next(lines).split())
        if kind == 1:
            rows = [tuple(map(float, next(lines).split())) for _ in range(3)]
            if any(
                abs(r[i]) != 1 or sum(map(abs, r[:3])) != 1 for i, r in enumerate(rows)
            ):
                raise ValueError("Unexpected web rotation")
            transform = tuple((r[i], r[3]) for i, r in enumerate(rows))
        elif kind == 2 and refs[-1] == 0:
            transform = locations[0]
            for index, power in zip(refs[::2], refs[1::2]):
                if abs(power) != 1:
                    raise ValueError("Unexpected placement power")
                transform = tuple(
                    (a * b, x + a * (y if power == 1 else -b * y))
                    for (a, x), (b, y) in zip(transform, locations[index])
                )
        else:
            raise ValueError("Unknown placement")
        locations.append(transform)

    count, data = text.split("\nTShapes ")[1].split("\n", 1)
    *nodes, root = data.split("*")
    if len(nodes) != int(count):
        raise ValueError("Truncated topology")

    def walk(children):
        for index, location in re.findall(r"[+\-iIeE](\d+)\s+(\d+)", children):
            node = nodes[-int(index)].strip()
            if node.startswith("Ve\n"):
                points = [tuple(map(float, node.splitlines()[2].split()))]
            else:
                points = walk(re.split(r"\n[01]{7}\n", node)[-1])
            for point in points:
                yield tuple(
                    a * v + x for (a, x), v in zip(locations[int(location)], point)
                )

    return {tuple(round(v, 6) for v in p) for p in walk(root)}


def clearance(point, path):
    """Project onto the reviewed polyline. Stock must remain on its inner side."""
    x, y = point
    best = float("inf")
    for (a, b), (c, d) in pairwise(path):
        u, v = c - a, d - b
        if not (u or v):
            continue
        t = max(0, min(1, ((x - a) * u + (y - b) * v) / (u * u + v * v)))
        gap = hypot(x - a - t * u, y - b - t * v)
        if gap < abs(best):
            best = gap if u * (y - b) < v * (x - a) else -gap
    return best


class WesternWebs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for path, digest in (
            (
                PARENT,
                "5fd59039647bd435d3f07a5d34e55961eabe568fdfb7046be385094a5f4c793d",
            ),
            (CURVE, "08dc8c6be39cebf55c7eb03144ff43896795ea1e050f91ef3132aa45799d2071"),
        ):
            if sha256(path.read_bytes()).hexdigest() != digest:
                raise ValueError("Changed reference " + path.name)
        cls.plan = json.loads(CURVE.read_text())["proposal"]
        cls.before = {name: vertices(blob) for name, blob in webs(PARENT).items()}
        cls.model = webs(MODEL)

    def verify(self, model):
        self.assertEqual(set(model), set(RUN), "Web inventory")
        self.assertEqual(len(RUN), 13)
        for name, (axis, sign) in RUN.items():
            old = self.before[name]
            new = vertices(model[name])
            self.assertTrue(old <= new, "Lost web details " + name)
            extra = new - old
            self.assertEqual(len(extra), 4, "Required extension " + name)
            end = sign * max(sign * p[axis] for p in old)
            tip = sign * max(sign * p[axis] for p in new)
            self.assertGreater((tip - end) * sign, 0, name)
            corners = {(p[1 - axis], p[2]) for p in old if p[axis] == end}
            low = min(v for v, z in corners)
            self.assertEqual(
                corners, {(v, z) for v in (low, low + 12) for z in (1362, 1438)}, name
            )
            self.assertEqual(
                {(p[1 - axis], p[2]) for p in extra if p[axis] == tip}, corners, name
            )
            gap = min(clearance(p, self.plan) for p in {v[:2] for v in extra})
            self.assertAlmostEqual(
                gap, 2, delta=0.05, msg="Perimeter clearance " + name
            )

    def test_present(self):
        self.verify(self.model)

    def test_missing(self):
        broken = self.model.copy()
        del broken["Frame_S1Web02"]
        with self.assertRaisesRegex(AssertionError, "Web inventory"):
            self.verify(broken)

    def test_corrupt(self):
        name = "Module_C2BWeb07_1"
        with self.assertRaisesRegex(AssertionError, "Required extension"):
            self.verify({**self.model, name: webs(PARENT)[name]})
        # Move the new C1A 08 tip out by 1 mm while retaining its section.
        name = "Module_C1AWeb08_1"
        loc, rest = self.model[name].split(b"\nCurve2ds", 1)
        moved, count = re.subn(rb" 52(\.\d+) +\n", rb" 53\1 \n", loc)
        self.assertEqual(count, 1)
        with self.assertRaisesRegex(AssertionError, "Perimeter clearance"):
            self.verify({**self.model, name: moved + b"\nCurve2ds" + rest})
