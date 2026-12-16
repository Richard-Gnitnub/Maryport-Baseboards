"""Reopen paired native plans and compare world XY to the independent frame survey.

Run with the FreeCAD Python interpreter and two arguments, plans.json and
the directory holding C1-Upper.FCStd through C3-Lower.FCStd.
"""

import copy
import itertools
import json
import math
import shutil
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from functools import reduce
from hashlib import sha256
from pathlib import Path
from subprocess import run

DATA_SHA = "f4d726f5973d9d929ca0b759b33799fd27e3d7d84982aae16788750e2fa73556"
SOURCE_SHA = "5882f45d967e2889ce3ff3b683deda6f9fcd203bfc6533fb115900689432c8d3"
SURVEY_SHA = "a6a41e99c84211a18b0cb2e998b78bf0bf646f59f3dead7387b596fc724af075"
# Surveyed centre end datum, in-plane outward unit vector, upper and lower stops.
DATUM = {
    "C1": ((602.269664, 2833.268523), (1, 0), 40, 69),
    "C2": ((649.247009, 634.623312), (1, 0), 38, 67),
    "C3": (
        (2203.85917652756, 566.7737234257359),
        (0.01596695514965057, 0.9998725200460552),
        45,
        77,
    ),
}
Z = {"Upper": 1444, "Lower": 1356}


def need(test, label):
    if not test:
        raise ValueError(label)


def probe(path, target):
    import FreeCAD as App
    import Part

    need(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1", "Runtime"
    )
    pair, layer = path.stem.split("-")
    data = {}
    with tempfile.TemporaryDirectory() as tmp:
        local = shutil.copyfile(path, Path(tmp) / "Review.FCStd")
        digest = sha256(local.read_bytes()).hexdigest()
        doc = App.openDocument(str(local))
        try:
            doc.recompute()
            for obj in doc.Objects:
                if getattr(obj, "Role", None) not in ("Former", "Cheek"):
                    continue
                need(
                    obj.Name == obj.Source and obj.TypeId == "Part::Feature",
                    "Part source " + obj.Name,
                )
                shape = obj.Shape
                need(not shape.isNull() and shape.isValid(), "Invalid " + obj.Name)
                rings = []
                for wire in shape.slice(App.Vector(0, 0, 1), Z[layer]):
                    need(wire.isClosed(), "Open profile " + obj.Name)
                    points = wire.discretize(Deflection=0.01)
                    need(
                        (points[0] - points[-1]).Length < 1e-5,
                        "Wire closure " + obj.Name,
                    )
                    rings.append([[p.x, p.y] for p in points[:-1]])
                need(rings, "No section " + obj.Name)
                data[obj.Name] = {"role": obj.Role, "rings": rings}
        finally:
            App.closeDocument(doc.Name)
    target.write_text(
        json.dumps(
            {"name": pair + "-" + layer, "sha256": digest, "parts": data},
            allow_nan=False,
        )
    )


if __name__ == "__main__" and sys.argv[1:2] == ["--probe"]:
    probe(Path(sys.argv[2]), Path(sys.argv[3]))
    sys.exit()


def measure(sheet, plans):
    from shapely import LineString, Polygon

    pair, layer = sheet["name"].split("-")

    def material(rings):
        polys = list(map(Polygon, rings))
        need(polys and all(q.is_valid and q.area > 0 for q in polys), "Invalid rings")
        return reduce(lambda a, b: a.symmetric_difference(b), polys)

    origin, axis, upper, lower = DATUM[pair]
    stop = upper if layer == "Upper" else lower
    expected = {
        f"Module_{pair}{side}{suffix}": role
        for side in "AB"
        for role, suffix in [("Cheek", "MatingCheek"), ("Former", layer + "Former")]
    }
    actual = sheet["parts"]
    need(
        {k: v["role"] for k, v in actual.items()} == expected,
        "Missing or unexpected member",
    )
    errors = []
    margins = []
    tilts = []
    for side in "AB":
        module = pair + side
        spec = plans[module + layer]
        profiles = {p["name"]: p["proposed"] for p in spec["parts"] if "proposed" in p}
        sign = -1 if (side == "B") != (pair == "C1") else 1
        normal = (-sign * axis[1], sign * axis[0])

        def local(p, normal=normal):
            dx, dy = p[0] - origin[0], p[1] - origin[1]
            return -(dx * axis[0] + dy * axis[1]), dx * normal[0] + dy * normal[1]

        ends = {}
        shapes = {}
        for name, rings in profiles.items():
            role = expected[name]
            supplied = actual[name]["rings"]
            # Find the physical stop independently, including on the skew C3 seam.
            goal = stop - (0.012 if role == "Former" else 0)
            width = 12 + (0.012 if role == "Former" else 0)
            edges = []
            for ring in supplied:
                for p, q in zip(ring, ring[1:] + ring[:1], strict=True):
                    a, b = sorted((local(p), local(q)), key=lambda v: v[1])
                    if (
                        abs(a[0] - goal) < 1
                        and abs(b[0] - goal) < 1
                        and a[1] > -0.001
                        and b[1] < width + 0.001
                        and b[1] - a[1] > 0.000001
                    ):
                        edges.append((a, b))
            # C3A has a topological split on the upper stop. Require all
            # segments to span the full width together and remain square.
            need(edges, "Stop edge " + name)
            edges.sort(key=lambda e: e[0][1])
            for left, right in itertools.pairwise(edges):
                need(math.dist(left[1], right[0]) < 1e-5, "Broken stop " + name)
            a, b = edges[0][0], edges[-1][1]
            tilt = max(
                abs(math.degrees(math.atan2(p[0] - q[0], q[1] - p[1])))
                for p, q in edges
            )
            need(tilt < 1e-5, "Angled stop " + name)
            need(max(abs(p[0] - goal) for p in (a, b)) < 1e-5, "Setback " + name)
            need(abs(a[1]) < 1e-5 and abs(b[1] - width) < 1e-5, "Width " + name)
            ends[role] = LineString([a, b])
            tilts.append(tilt)
            need(len(rings) == len(supplied), "Ring count " + name)
            ref, got = material(rings), material(supplied)
            shapes[role] = got
            error = ref.boundary.hausdorff_distance(got.boundary)
            need(
                error < 1e-5 and ref.symmetric_difference(got).area < 0.001,
                "Outline " + name,
            )
            errors.append(error)
        gap = ends["Former"].distance(ends["Cheek"])
        minimum = shapes["Former"].distance(shapes["Cheek"])
        need(abs(gap - 0.012) < 1e-5 and abs(minimum - 0.012) < 1e-5, "Gap " + module)
        margins.append(gap)
    need(len(errors) == 4 and len(margins) == 2, "Profile inventory")
    return {
        "name": sheet["name"],
        "sha256": sheet["sha256"],
        "profiles": len(errors),
        "max_xy_mm": max(errors),
        "max_deviation_deg": max(tilts),
        "end_gaps_mm": margins,
    }


def read_plans(path):
    data = path.read_bytes()
    need(sha256(data).hexdigest() == DATA_SHA, "Survey data")
    ref = json.loads(data)
    need(
        ref["cad"] == SOURCE_SHA and ref["survey"] == SURVEY_SHA and ref["z"] == Z,
        "Datum",
    )
    return ref["plans"]


def read_sheet(path):
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "sections.json"
        run([sys.executable, "-B", __file__, "--probe", path, target], check=True)
        return json.loads(target.read_bytes())


class PlanProfiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plans = read_plans(Path(sys.argv[1]))
        paths = [Path(sys.argv[2]) / f"{k}-{h}.FCStd" for k in DATUM for h in Z]
        with ThreadPoolExecutor(max_workers=6) as workers:
            cls.records = {
                item["name"]: item for item in workers.map(read_sheet, paths)
            }

    def test_present(self):
        reports = [measure(sheet, self.plans) for sheet in self.records.values()]
        self.assertEqual(len(reports), 6)
        self.assertEqual(sum(r["profiles"] for r in reports), 24)
        print(json.dumps(reports, indent=2))

    def test_missing(self):
        for item in self.records.values():
            for name in item["parts"]:
                with self.subTest(sheet=item["name"], part=name):
                    changed = copy.deepcopy(item)
                    del changed["parts"][name]
                    with self.assertRaisesRegex(ValueError, "Missing or unexpected"):
                        measure(changed, self.plans)

    def test_corrupt(self):
        # Damage copies of the reopened native sections. Tilt one tip, move
        # the opposite former inwards, then clip a remote corner of that cheek.
        for name, mode, reason in (
            ("Module_C2BMatingCheek", "tilt", "Angled stop"),
            ("Module_C2BUpperFormer", "shift", "Setback"),
            ("Module_C2AMatingCheek", "clip", "Outline"),
        ):
            with self.subTest(mode=mode):
                damaged = copy.deepcopy(self.records["C2-Upper"])
                rings = damaged["parts"][name]["rings"]
                points = [p for ring in rings for p in ring]
                if mode == "tilt":
                    max(points)[0] -= 0.5
                if mode == "clip":
                    min(points)[0] += 0.5
                if mode == "shift":
                    for p in points:
                        p[0] -= 0.1
                with self.assertRaisesRegex(ValueError, reason):
                    measure(damaged, self.plans)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
