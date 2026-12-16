"""Test both native skins against the independent, approved item 6 definition."""

import json
import unittest
from collections import Counter
from hashlib import sha256
from math import comb, dist, sqrt

from test_square_cheek_assembly import archive, objects, vertices
from test_western_webs import CURVE, MODEL, PARENT, RUN

# Y of each square end and S1 joint comes from the retained frame.
SPLITS = {"north": 2833.268523, "south": 634.623312}
ARCS = {"C1A": (2440, 2005), "S1": (2005, 1335), "C2A": (1335, 900)}
LAYERS = {"Upper": (1438, 1450), "Lower": (1350, 1362)}
FORMERS = {
    ("Frame_" if k == "S1" else "Module_") + k + layer + "Former.Shape.brp": (k, levels)
    for k in ("C1B", "C1A", "S1", "C2A", "C2B")
    for layer, levels in LAYERS.items()
}


def evaluate(poles, t):
    return tuple(
        sum(comb(5, i) * (1 - t) ** (5 - i) * t**i * x for i, x in enumerate(coords))
        for coords in zip(*poles)
    )


def segments(plan):
    """Evaluate the original polynomial at six stations per subspan.

    Six distinct points determine a quintic. Avoid using the CAD builder
    or its segmentation algorithm to generate reference control points.
    """
    result = {}
    for side, seam in SPLITS.items():
        poles = plan[side]
        a, b = 0.0, 1.0
        for _ in range(55):
            m = (a + b) / 2
            if (evaluate(poles, m)[1] - seam) * (poles[0][1] - seam) > 0:
                a = m
            else:
                b = m
        for suffix, start, end in (("A", 0, m), ("B", m, 1)):
            site = ("C1" if side == "north" else "C2") + suffix
            result[site] = [
                evaluate(poles, start + i * (end - start) / 5) for i in range(6)
            ]
    return result


def records(data, kind):
    # Surface records can span multiple lines. Stop at the next section.
    stop = {b"Curves": b"Polygon3D", b"Surfaces": b"Triangulations"}[kind]
    group = data.split(b"\n" + kind + b" ", 1)[1].split(b"\n" + stop + b" ", 1)[0]
    return group.splitlines()[1:]


def reliefs(data):
    # The large outer blends may change. Keep every small cylinder, including
    # screw bores and cutter relief, with its location, axis and exact radius.
    return Counter(
        line
        for line in records(data, b"Surfaces")
        if line.startswith(b"2 ")
        and len(line.split()) == 14
        and float(line.split()[-1]) < 10
    )


class WesternPerimeter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if (
            sha256(CURVE.read_bytes()).hexdigest()
            != "08dc8c6be39cebf55c7eb03144ff43896795ea1e050f91ef3132aa45799d2071"
        ):
            raise ValueError("Review changed")
        cls.expected = segments(json.loads(CURVE.read_bytes()))
        cls.base = archive(
            PARENT, "5fd59039647bd435d3f07a5d34e55961eabe568fdfb7046be385094a5f4c793d"
        )
        cls.current = archive(MODEL)

    def check_former(self, key, data):
        site, levels = FORMERS[key]
        circles, quintics = [], []
        for line in records(data, b"Curves"):
            if line.startswith(b"6 0 5 "):
                p = list(map(float, line.split()[3:]))
                self.assertEqual(len(p), 18)
                poles = list(zip(p[::3], p[1::3]))
                self.assertEqual(len(set(p[2::3])), 1)
                quintics.append(p[2])
                target = self.expected[site]
                if dist(poles[0], target[-1]) < dist(poles[0], target[0]):
                    poles.reverse()
                for i, point in enumerate(target):
                    self.assertLess(
                        dist(evaluate(poles, i / 5), point),
                        1e-6,
                        "Return profile " + key,
                    )
            if line.startswith(b"2 ") and abs(float(line.split()[-1]) - 5280) < 1e-6:
                cx, cy, z = map(float, line.split()[1:4])
                self.assertLess(
                    dist((cx, cy), (5777.5, 1670.0)), 1e-6, "Arc centre " + key
                )
                circles.append(z)
        self.assertEqual(
            sorted(circles),
            list(levels) if site in ARCS else [],
            "Arc inventory " + key,
        )
        self.assertEqual(
            sorted(quintics),
            list(levels) if site in self.expected else [],
            "Return inventory " + key,
        )
        if site in ARCS:
            pts = vertices(data)
            for y in ARCS[site]:
                x = 5777.5 - sqrt(5280**2 - (y - 1670) ** 2)
                for z in levels:
                    self.assertIn((round(x, 6), y, z), pts, "Arc endpoint " + key)
        old = reliefs(self.base[key])
        self.assertTrue(old and reliefs(data) == old, "Lost bore or relief " + key)

    def verify(self, model):
        self.assertEqual(set(model), set(self.base), "Inventory")
        self.assertTrue(objects(model) == objects(self.base), "Placement or visibility")
        changed = set(FORMERS) | {name + ".Shape.brp" for name in RUN}
        self.assertEqual(len(changed), 23)
        self.assertEqual(
            {n for n in model if n != "Document.xml" and model[n] != self.base[n]},
            changed,
            "Scope",
        )
        for key in FORMERS:
            self.check_former(key, model[key])

    def test_present(self):
        self.verify(self.current)

    def test_missing(self):
        damaged = self.current.copy()
        del damaged["Frame_S1LowerFormer.Shape.brp"]
        with self.assertRaisesRegex(AssertionError, "Inventory"):
            self.verify(damaged)

    def test_corrupt(self):
        key = "Frame_S1LowerFormer.Shape.brp"
        with self.assertRaisesRegex(AssertionError, "Scope"):
            self.verify({**self.current, key: self.base[key]})
        key = "Module_C1BUpperFormer.Shape.brp"
        data = self.current[key]
        curve = next(c for c in records(data, b"Curves") if c.startswith(b"6 0 5 "))
        p = curve.split()
        p[9] = str(float(p[9]) + 0.25).encode()
        with self.assertRaisesRegex(AssertionError, "Return profile"):
            self.check_former(key, data.replace(curve, b" ".join(p), 1))
        bore = next(iter(reliefs(data)))
        fields = bore.split()
        fields[-1] = str(float(fields[-1]) + 0.1).encode()
        with self.assertRaisesRegex(AssertionError, "Lost bore"):
            start, group = data.split(b"\nSurfaces ", 1)
            self.check_former(
                key, start + b"\nSurfaces " + group.replace(bore, b" ".join(fields), 1)
            )
