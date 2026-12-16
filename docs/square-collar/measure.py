"""Temporary local section and clearance probes for the square sleeve proposal.

No candidate model is added to FreeCAD or saved. The stock patches are planar
witnesses for the drawing. They are not replacement CAD or machining profiles.
"""

import hashlib
import itertools
import json
import math
import shutil
import sys
import tempfile
from pathlib import Path

import FreeCAD as App
import Part

ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / "sources/ParallelWeb/Curves_Assembly.FCStd"
PROFILES = ROOT / "docs/collar-review/sections.json"
SHA = "d846febc4a678170df83048b88ce34d7991b760e0be22118bd397a59a5720d17"
BASE = "24f86166169e90814558cefb0cfa879839ed8d20"
PROFILE_SHA = "a111c620c5ec3ec9719cf4a752bb35414deb35a8b77069fc865509bf790d111f"
V = App.Vector


def need(ok, why):
    if not ok:
        raise ValueError(why)


def r(x):
    return round(x, 6) or 0


def point(*args):
    return [r(v) for v in args]


def box(s):
    q = s.optimalBoundingBox(False)
    return point(q.XMin, q.YMin, q.ZMin, q.XMax, q.YMax, q.ZMax)


def gap(a, b):
    return r(a.distToShape(b)[0])


def probe(doc, key, reference, leg_id, joint, block):
    def part(name):
        obj = doc.getObject("Module_" + key + name)
        need(
            obj is not None and len(obj.Shape.Solids) == 1 and obj.Shape.isValid(), name
        )
        return obj.Shape

    leg = part("Leg" + leg_id).copy()
    old = part("Collar" + leg_id)
    packing = part("Collar" + leg_id + "Packing")
    support = part("Perimeter" + block + "_1")
    cheek = part("Join" + joint + "_1")
    a, b, web = part("UpperFormer"), part("LowerFormer"), part("Web02_1")
    for name, shape in (
        ("leg", leg),
        ("collar", old),
        ("packing", packing),
        ("support", support),
    ):
        need(box(shape) == reference[name], "Reference " + name)
    sign = reference["y_sign"]
    need(sign == (1 if key == "C1A" else -1), "Site hand")
    c = old.optimalBoundingBox(False)
    x = c.XMin
    y = c.YMin if sign == 1 else c.YMax

    def at(u, v, z):
        return V(x + u, y + sign * v, z)

    def xy(v):
        return point(v.x - x, sign * (v.y - y))

    def rectangle(u, v, w, h, z):
        return Part.makePlane(w, h, at(u, v if sign == 1 else v + h, z))

    def square(side, z):
        return rectangle(47 - side / 2, 35 - side / 2, side, side, z)

    def prism(side, z, height):
        return square(side, z).extrude(V(0, 0, height))

    def section(name, shape, z):
        # Compare both cut sections to the independent Web 07 records including
        # the entire local stock boundary and the nearest relieved web socket.
        cut = Part.makePlane(108, 110, V(408, 1997 if sign == 1 else 1233, z))
        faces = shape.common(cut).Faces
        need(len(faces) == 1, "Crop")
        face = faces[0]
        vertices = [v.Point for v in face.OuterWire.OrderedVertexes]
        slot = [w for w in face.Wires if len(w.Edges) > 60]
        need(
            len(slot) == 1
            and [xy(v.Point) for v in slot[0].OrderedVertexes]
            == reference[name]["slot"],
            "Web 02 socket",
        )
        need([xy(p) for p in vertices] == reference[name]["outline"], "Boundary")
        if sign == -1:
            vertices.reverse()
        circles = sorted(
            [e for e in face.OuterWire.Edges if isinstance(e.Curve, Part.Circle)],
            key=lambda e: e.Curve.Radius,
        )
        need(
            [[*xy(e.Curve.Center), r(e.Curve.Radius)] for e in circles]
            == reference[name]["arcs"],
            "Rim arcs",
        )
        # The original 50 mm interruption is bounded by v=31 and v=81.
        # Join the two retained arcs with the cubic Hermite bridge in the sheet.
        knots = [p for p in vertices if 31 <= xy(p)[1] <= 81 and xy(p)[0] > 72]
        left, right = knots[0], knots[-1]
        need(xy(left)[1] == 31 and xy(right)[1] == 81, "Bridge limits")

        def tangent(p, edge):
            o = edge.Curve.Center
            return V(-(p.y - o.y) * sign / (p.x - o.x), sign, 0)

        poles = [
            left,
            left + tangent(left, circles[1]) * (50 / 3),
            right - tangent(right, circles[2]) * (50 / 3),
            right,
        ]
        curve = Part.BezierCurve()
        curve.setPoles(poles)
        bridge = curve.toShape()
        edges = [bridge] + [
            Part.makeLine(j, i) for i, j in reversed(list(itertools.pairwise(knots)))
        ]
        patch = Part.Face(Part.Wire(edges))
        if patch.normalAt(0, 0).dot(face.normalAt(0, 0)) < 0:
            patch.reverse()
        need(
            patch.isValid() and patch.Area > 300 and face.common(patch).Area < 1e-5,
            "Bridge patch",
        )
        restored = face.fuse(patch).removeSplitter()
        need(restored.isValid() and len(restored.Faces) == 1, "Restored section")
        need(abs(restored.Area - (face.Area + patch.Area)) < 1e-5, "Section continuity")
        stock = square(66, z) if name == "upper" else square(48.4, z)
        result = {
            "bridge_poles": [xy(p) for p in poles],
            "restored_mm2": r(patch.Area),
            "new_stock_under_envelope_mm2": r(stock.common(patch).Area),
        }
        if name == "upper":
            ring = stock.cut(square(40.4, z))
            need(abs(ring.common(restored).Area - ring.Area) < 1e-5, "Flange bearing")
            result["bearing_mm2"] = r(ring.Area)
            result["flange_to_glue_edge"] = min(
                gap(e, stock) for e in [*circles, bridge]
            )
            result["flange_to_web_socket"] = gap(slot[0], stock)
            need(result["flange_to_glue_edge"] >= 2, "Glue edge")
        else:
            # Restore the exact former open notch before checking a centred
            # 41.2 mm closed slot. Corner relief is a later CAM decision.
            corners = [
                p for p in vertices if 28 < xy(p)[0] < 71 and xy(p)[1] in (0, 41.2)
            ]
            need(len(corners) == 4, "Old leg notch")
            fill = Part.Face(Part.makePolygon([*corners, corners[0]]))
            if fill.normalAt(0, 0).dot(face.normalAt(0, 0)) < 0:
                fill.reverse()
            new = square(41.2, z)
            restored = restored.fuse(fill).cut(new).removeSplitter()
            need(
                restored.isValid()
                and abs(restored.Area - (face.Area + patch.Area + fill.Area - new.Area))
                < 1e-5
                and sum(f.common(new).Area for f in restored.Faces) < 1e-5,
                "Closed leg opening",
            )
            ring = stock.cut(square(40.4, z))
            # The two planar witnesses touch at old notch edges. OpenCASCADE
            # can return only one in a compound intersection. Check each.
            bearing = sum(ring.common(f).Area for f in restored.Faces)
            need(abs(bearing - (48.4**2 - 41.2**2)) < 1e-5, "Sleeve bearing")
            result.update(
                {
                    "old_notch": [xy(p) for p in corners],
                    "bearing_mm2": r(bearing),
                    "slot_to_cheek": gap(new, cheek),
                    "slot_to_web_socket": gap(new, slot[0]),
                    "slot_to_glue_edge": min(gap(e, new) for e in [*circles, bridge]),
                }
            )
        return result, restored

    upper, _ = section("upper", a, 1444)
    lower, section_b = section("lower", b, 1356)
    need(
        upper["bridge_poles"] == lower["bridge_poles"], "Concordant upper and lower rim"
    )
    leg.translate(V(-2.9, sign * 14.9, 0))
    sleeve = prism(48.4, 1362, 72).cut(prism(40.4, 1362, 72))
    flange = prism(66, 1434, 4).cut(prism(40.4, 1434, 4))
    old_slot_overlap = leg.common(b).Volume
    need(
        old_slot_overlap > 5000 and gap(leg, section_b) == 0.6, "Old or new leg opening"
    )
    need(gap(leg, sleeve) == gap(leg, flange) == 0.2, "Leg clearance")
    tip = leg.common(rectangle(20, 10, 54, 48, 1438))
    need(
        tip.Area > 1000 and abs(tip.common(a).Area - tip.Area) < 1e-5,
        "Uncovered leg bearing",
    )
    need(gap(sleeve, b) == gap(flange, a) == 0, "Vertical stack")
    need(gap(flange, web) == 2.25 and gap(flange, cheek) == 2, "Flange clearance")
    drivers = []
    mounts = []
    for u, v in itertools.product((19, 75), (7, 63)):
        station = at(u, v, 1438)
        pilot = Part.makeCylinder(1, 9, station)
        driver = Part.makeCylinder(4, 45, at(u, v, 1434), V(0, 0, -1))
        drivers.append(driver)
        need(
            abs(a.common(pilot).Volume - math.pi * 9) < 1e-6,
            "Blind pilot in existing A",
        )
        need(
            any(fc.isInside(at(u, v, 1356), 1e-7, True) for fc in section_b.Faces),
            "B must block access",
        )
        mounts.append(
            {
                "uv": [u, v],
                "xy": point(station.x, station.y),
                "driver_to_sleeve": gap(driver, sleeve),
                "driver_to_web": gap(driver, web),
                "driver_to_cheek": gap(driver, cheek),
                "B_blocks_axis": True,
                "pilot_inside_A": True,
            }
        )
    bolts = []
    for z in (1382, 1412):
        for u, v, direction in [(22.8, 35, V(-1, 0, 0)), (47, 59.2, V(0, sign, 0))]:
            driver = Part.makeCylinder(4, 45, at(u, v, z), direction)
            drivers.append(driver)
            bolts.append(
                {
                    "uvz": [u, v, z],
                    "driver_to_web": gap(driver, web),
                    "driver_to_cheek": gap(driver, cheek),
                }
            )
    need(
        min(m["driver_to_sleeve"] for m in mounts) > 1.37,
        "Screwdriver at sleeve corners",
    )
    need(min(m["driver_to_web"] for m in bolts) > 13, "Leg bolt driver at Web 02")

    # Retired or locally revised stock was checked separately as sections.
    # Screen every other physical Part::Feature including the wiring gauges.
    screened = []
    close = []
    gauges = Part.makeCompound([leg, sleeve, flange, *drivers])
    excluded = {
        "Module_" + key + n
        for n in [
            "Leg" + leg_id,
            "Collar" + leg_id,
            "Collar" + leg_id + "Packing",
            "Perimeter" + block + "_1",
            "UpperFormer",
            "LowerFormer",
        ]
    }
    for obj in doc.Objects:
        if obj.TypeId != "Part::Feature" or obj.Name in excluded or obj.Shape.isNull():
            continue
        screened.append(obj.Name)
        if not gauges.BoundBox.intersect(obj.Shape.BoundBox):
            continue
        close.append(obj.Name)
        for part_probe in [leg, sleeve, flange, *drivers]:
            if part_probe.BoundBox.intersect(obj.Shape.BoundBox):
                need(part_probe.common(obj.Shape).Volume <= 1e-5, "Clash " + obj.Name)
    need(len(screened) == 370 and len(close) >= 3, "Incomplete fixture inventory")
    return {
        "origin": point(x, y, 1362),
        "y_sign": sign,
        "leg_centre": point(x + 47, y + sign * 35),
        "shift": point(-2.9, sign * 14.9),
        "leg": box(leg),
        "sleeve": box(sleeve),
        "flange": box(flange),
        "upper": upper,
        "lower": lower,
        "pilot_stations": mounts,
        "leg_bolt_stations": bolts,
        "old_B_interference_mm3": r(old_slot_overlap),
        "leg_bearing_mm2": r(tip.Area),
        "leg_to_B": gap(leg, section_b),
        "leg_to_sleeve": gap(leg, sleeve),
        "flange_to_cheek": gap(flange, cheek),
        "flange_to_web": gap(flange, web),
        "screened": len(screened),
        "bounding_box_candidates": sorted(close),
    }


def main(out):
    need(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1", "Runtime"
    )
    raw = PROFILES.read_bytes()
    need(hashlib.sha256(raw).hexdigest() == PROFILE_SHA, "Changed source sections")
    profiles = json.loads(raw)
    need(
        hashlib.sha256(MODEL.read_bytes()).hexdigest() == SHA, "Changed native assembly"
    )
    with tempfile.TemporaryDirectory() as tmp:
        src = shutil.copyfile(MODEL, Path(tmp) / "Parallel.FCStd")
        need(hashlib.sha256(src.read_bytes()).hexdigest() == SHA, "Staged assembly")
        doc = App.openDocument(str(src))
        try:
            doc.recompute()
            report = {
                "cad": SHA,
                "commit": BASE,
                "sections": PROFILE_SHA,
                "units": "mm",
                "proposal": {
                    "centre": [47, 35],
                    "bore": 40.4,
                    "wall": 4,
                    "sleeve_width": 48.4,
                    "flange": [66, 66, 4],
                    "opening_B": 41.2,
                    "leg_bores": 6.2,
                },
                "driver": {"diameter": 8, "length": 45},
                "clearance": 3.2,
                "trial_pilot": [2, 9],
                "C1A": probe(doc, "C1A", profiles["C1A"], "02", "C1_S1", "04"),
                "C2A": probe(doc, "C2A", profiles["C2A"], "04", "S1_C2", "01"),
                "scope": "Drawing probes only. No revised CAD, hardware, machining or physical checks.",
                "manufacturing": "BLOCKED",
            }
        finally:
            App.closeDocument(doc.Name)
    with out.open("x") as f:
        json.dump(report, f, sort_keys=True, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
