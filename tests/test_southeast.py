"""C3 archive checks against the owner's 9d3b80f plan and retained square ends."""

import json
import unittest
from collections import Counter
from hashlib import sha256
from math import cos, dist, radians, sin

from test_square_cheek_assembly import archive, objects
from test_square_ends import BASE_SHA, PANELS, ROOT, file, gate, inspect
from test_western import LAYERS, evaluate, records, reliefs
from test_western_webs import clearance
from test_western_webs import vertices as placed

SOURCE = ROOT / "sources/ApprovedEnds/Curves_Assembly.FCStd"
MODEL = ROOT / "sources/Southeast/Curves_Assembly.FCStd"
SOURCE_SHA = "4d59a0944dfc6fe31a089710643c54b7dd0bff0afe844d1311431f026f29e58b"
DOCS = ROOT / "docs/southeast"
APPROVED = {
    "C3-southeast.svg": "c292f9954e389739105d309d69f41cce859facb7ac5e21e42bc3d56be374912c",
    "c3_curve.json": "e513a3874ca9e42df625f24aad3de4b813f80d01238809e95e143ae2cf0a046f",
}
FORMERS = {
    file("Module_C3" + side + layer + "Former"): (end, levels)
    for side, end in (("A", "south"), ("B", "east"))
    for layer, levels in LAYERS.items()
}
# Extension axis and retained web centreline in world XY.
WEBS = {"C3A01": (1, 2000), "C3A05": (0, 500), "C3B02": (1, 2285), "C3B06": (0, 750)}


def web_key(site):
    return file("Module_" + site[:3] + "Web" + site[3:] + "_1")


def review(files):
    for name, digest in APPROVED.items():
        if sha256(files[name]).hexdigest() != digest:
            raise ValueError("Changed C3 review " + name)
    plan = json.loads(files["c3_curve.json"])
    if plan["source_sha256"] != SOURCE_SHA or plan["webs"].keys() != WEBS.keys():
        raise ValueError("Review scope")
    return plan


def arc(plan, degrees):
    x, y = plan["center"]
    r = plan["radius"]
    return x + r * sin(radians(degrees)), y - r * cos(radians(degrees))


def shifted(blob, line, column, delta):
    fields = line.split()
    fields[column] = str(float(fields[column]) + delta).encode()
    return blob.replace(line, b" ".join(fields), 1)


class SoutheastPerimeter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = {key: (DOCS / key).read_bytes() for key in APPROVED}
        cls.plan = review(cls.files)
        cls.base = archive(SOURCE, SOURCE_SHA)
        cls.current = archive(MODEL)

    def check_former(self, key, data):
        end, levels = FORMERS[key]
        target = self.plan[end]
        curves, circles = [], []
        for line in records(data, b"Curves"):
            if line.startswith(b"6 0 5 "):
                p = list(map(float, line.split()[3:]))
                self.assertEqual(len(p), 18)
                self.assertEqual(len(set(p[2::3])), 1)
                curves.append(p[2])
                poles = list(zip(p[::3], p[1::3]))
                if dist(poles[0], target[-1]) < dist(poles[0], target[0]):
                    poles.reverse()
                for pt, expected in zip(poles, target, strict=True):
                    self.assertLess(dist(pt, expected), 1e-6, "Bezier control " + key)
            if line.startswith(b"2 ") and float(line.split()[-1]) > 20:
                x, y, z, dx, dy, dz, *_, r = map(float, line.split()[1:])
                self.assertLess(dist((x, y), self.plan["center"]), 1e-6, "Arc centre")
                self.assertAlmostEqual(
                    r, self.plan["radius"], delta=1e-6, msg="Arc radius"
                )
                self.assertLess(dist((dx, dy, abs(dz)), (0, 0, 1)), 1e-8)
                circles.append(z)
        self.assertEqual(sorted(curves), list(levels), "Return inventory " + key)
        self.assertEqual(sorted(circles), list(levels), "Arc inventory " + key)
        pts = placed(data)
        endpoints = {
            (round(x, 6), round(y, 6), z)
            for x, y in (target[0], target[-1], self.plan["split"], self.plan["joint"])
            for z in levels
        }
        self.assertTrue(endpoints <= pts, "Rim endpoints " + key)
        old = self.base[key]
        self.assertTrue(
            reliefs(old) and reliefs(old) == reliefs(data), "Former bores " + key
        )
        # Retain all aperture, seat and shoulder vertices. The only removable
        # vertices land on the six previous circular blends or the cheek flat.
        original = [
            (tuple(map(float, line.split()[1:3])), float(line.split()[-1]))
            for line in records(old, b"Curves")
            if line.startswith(b"2 ") and float(line.split()[-1]) > 20
        ]
        self.assertEqual(len(original), 12)
        previous = placed(old)
        rim = {
            pt
            for pt in previous
            if pt[2] in levels
            and any(abs(dist(pt[:2], c) - r) < 1e-5 for c, r in original)
        }
        self.assertEqual(len(rim), 14, "Six original spans on each skin")
        self.assertTrue(
            pts == (previous - rim) | endpoints, "Retained former detail " + key
        )

    def verify(self, data):
        self.assertEqual(data.keys(), self.base.keys(), "Assembly inventory")
        self.assertEqual(sum(n.endswith(".brp") for n in data), 372)
        self.assertEqual(len(objects(data)), 647)
        self.assertTrue(
            objects(data) == objects(self.base), "Objects, placements or visibility"
        )
        self.assertEqual(len(PANELS), 22)
        for name in PANELS:
            inspect(name, data[file(name)])
        self.assertEqual(
            {n for n, b in data.items() if n != "Document.xml" and b != self.base[n]},
            set(FORMERS) | {web_key(site) for site in WEBS},
            "Change scope",
        )
        for key in FORMERS:
            self.check_former(key, data[key])

    def test_present(self):
        self.assertIn(MODEL, gate.candidates(ROOT))
        self.assertEqual(self.plan["track_radius"] - self.plan["radius"], 180)
        for angle, pt in zip(
            self.plan["angle_deg"],
            (self.plan["south"][-1], self.plan["split"], self.plan["east"][0]),
            strict=True,
        ):
            self.assertLess(dist(arc(self.plan, angle), pt), 1e-6)
        self.verify(self.current)

    def test_missing(self):
        for key in FORMERS:
            with self.assertRaisesRegex(AssertionError, "Arc centre"):
                self.check_former(key, self.base[key])
        for key in (*FORMERS, "GuiDocument.xml"):
            with (
                self.subTest(key=key),
                self.assertRaisesRegex(AssertionError, "Assembly inventory"),
            ):
                self.verify({k: v for k, v in self.current.items() if k != key})

    def test_corrupt(self):
        for name in APPROVED:
            with self.assertRaisesRegex(ValueError, "Changed C3 review"):
                review({**self.files, name: self.files[name] + b" "})
        new = file("Module_C3BWeb07_1")
        with self.assertRaisesRegex(AssertionError, "Assembly inventory"):
            self.verify({**self.current, new: self.base[web_key("C3B02")]})
        old = archive(ROOT / gate.BASE, BASE_SHA)
        key = file("Module_C3BMatingCheek")
        with self.assertRaisesRegex(ValueError, "Sloped crosscut"):
            self.verify({**self.current, key: old[key]})
        key = file("Module_C3BUpperFormer")
        data = self.current[key]
        lines = records(data, b"Curves")
        for line, column, msg in (
            (next(c for c in lines if c.startswith(b"6 0 5 ")), 9, "Bezier control"),
            (
                next(
                    c
                    for c in lines
                    if c.startswith(b"2 ") and float(c.split()[-1]) > 20
                ),
                -1,
                "Arc radius",
            ),
            (
                next(c for c in reliefs(data) if float(c.split()[-1]) == 1.75),
                -1,
                "Former bores",
            ),
        ):
            with self.assertRaisesRegex(AssertionError, msg):
                self.check_former(key, shifted(data, line, column, 0.1))
        key = file("Module_C2BLowerFormer")
        with self.assertRaisesRegex(AssertionError, "Change scope"):
            self.verify({**self.current, key: self.base[file("Module_C2AUpperFormer")]})


def web_bores(data):
    """Count cylindrical and conical faces, including pilots and lap reliefs.

    OCC can combine repeated support surfaces on extrusion. Resolve each
    actual face to its surface instead of counting unused table entries.
    """
    table = []
    rows = iter(records(data, b"Surfaces"))
    for line in rows:
        if line.startswith(b"3 "):
            line += b" " + next(rows)  # Cone semi-angle
        elif not line.startswith((b"1 ", b"2 ")):
            raise ValueError("Unexpected web surface")
        table.append(line)
    if len(table) != int(data.split(b"\nSurfaces ")[1].splitlines()[0]):
        raise ValueError("Surface table")
    faces = Counter()
    for face in data.split(b"\nFa\n")[1:]:
        index = int(face.splitlines()[0].split()[2])
        if not 0 < index <= len(table):
            raise ValueError("Unknown face surface")
        row = table[index - 1]
        if not row.startswith(b"1 "):
            faces[row] += 1
    return faces


class SoutheastWebs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = review({key: (DOCS / key).read_bytes() for key in APPROVED})
        cls.base = archive(SOURCE, SOURCE_SHA)
        cls.model = archive(MODEL)
        cls.path = [evaluate(cls.plan["south"], i / 8192) for i in range(8192)]
        cls.path.extend(arc(cls.plan, 35 + i / 512) for i in range(5120))
        cls.path.extend(evaluate(cls.plan["east"], i / 8192) for i in range(8193))

    def geometry(self, site, points):
        axis, centre = WEBS[site]
        spec = self.plan["webs"][site]
        old = placed(self.base[web_key(site)])

        def end(value):
            return {
                ((v, round(value, 6), z) if axis else (round(value, 6), v, z))
                for v in (centre - 6, centre + 6)
                for z in (1362, 1438)
            }

        before, after = end(spec["old"]), end(spec["new"])
        self.assertTrue(before <= old and after <= points, "Full 12 by 76 end " + site)
        self.assertTrue(points - after == old, "Web fingers and reliefs " + site)
        for z in (1350, 1450):
            fingers = {p for p in old if p[2] == z}
            self.assertTrue(
                fingers and fingers == {p for p in points if p[2] == z}, "Layer fingers"
            )
        gap = min(clearance(pt, self.path) for pt in {p[:2] for p in after})
        self.assertAlmostEqual(gap, 2, delta=1e-5, msg="Signed rim setback")

    def check(self, model):
        for site in WEBS:
            key = web_key(site)
            self.assertIn(key, model, "Missing C3 web")
            old = web_bores(self.base[key])
            self.assertTrue(old and web_bores(model[key]) == old, "Web bores " + site)
            self.geometry(site, placed(model[key]))

    def test_present(self):
        self.check(self.model)

    def test_missing(self):
        model = self.model.copy()
        del model[web_key("C3A01")]
        with self.assertRaisesRegex(AssertionError, "Missing C3 web"):
            self.check(model)
        for site in WEBS:
            with self.assertRaisesRegex(AssertionError, "Full 12 by 76 end"):
                self.geometry(site, placed(self.base[web_key(site)]))

    def test_corrupt(self):
        key = web_key("C3B02")
        data = self.model[key]
        pts = placed(data)
        tip = max(y for x, y, z in pts)
        short = {(x, y - 0.5 if y == tip else y, z) for x, y, z in pts}
        with self.assertRaisesRegex(AssertionError, "Full 12 by 76 end"):
            self.geometry("C3B02", short)
        for z, y in ((1350, 622.960978), (1450, 632.960978)):
            p = (2279, y, z)
            self.assertIn(p, pts)
            with self.assertRaisesRegex(AssertionError, "Web fingers"):
                self.geometry("C3B02", pts - {p} | {(2279, y + 0.5, z)})
        pilots = [
            c
            for c in reliefs(data)
            if float(c.split()[1]) == 2285 and float(c.split()[-1]) == 1
        ]
        self.assertEqual(len(pilots), 2)
        for pilot in pilots:
            with self.assertRaisesRegex(AssertionError, "Web bores"):
                self.check({**self.model, key: shifted(data, pilot, 1, 0.25)})
