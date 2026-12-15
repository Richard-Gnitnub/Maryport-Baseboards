"""Native S1 checks against the independently retained S1 trial, in assembly mm."""

import json
import os
import shutil
from itertools import combinations, pairwise
from pathlib import Path

import FreeCAD as App
import Part
import run_s1 as parent
from flush import accept
from flush.accept import CHANGED, CORNERS, REMOVED, RETIRED, J, K
from flush.source import MODELS, SOURCE
from r14.plan import digest, require, routes
from r15 import native
from r15.placement_native import access
from s1.verify_s1 import _new_access, _plate

V, EPS = App.Vector, native.EPS
DEST = Path(os.environ["S1_OUT"])


def opened(path, expected, count):
    """Keep the original closed. Compare saved features before and after recomputation."""
    staged = Path.cwd() / (path.parent.name + "-" + path.name)
    shutil.copyfile(path, staged)
    require(digest(staged) == expected, "Unexpected input " + path.name)
    doc = App.openDocument(str(staged))
    require(len(doc.Objects) == count, "Document count " + path.name)
    saved = {}
    for obj in doc.Objects:
        if obj.TypeId == "Part::Feature":
            saved[obj.Name] = obj.Shape.exportBrepToString()
            obj.touch()
    doc.recompute()
    require(all("Invalid" not in o.State for o in doc.Objects), "Bad solve " + path.name)
    for name, shape in saved.items():
        solved = doc.getObject(name).Shape
        if shape != solved.exportBrepToString():
            # A shape may be re-serialised with a different triangulation.
            # Require the same faces, volume and an empty symmetric difference.
            original = Part.Shape()
            original.importBrepFromString(shape)
            native.compare(original, solved, "recomputed " + name)
    return doc


def removed(items):
    require(REMOVED not in items, "S1 facing still present")


def inventory(ref, doc, before, now, focus):
    removed(now)
    require(len(before) == 342 and set(now) == set(before) - {REMOVED}, "Assembly solids")
    require({o.Name for o in doc.Objects} == {o.Name for o in ref.Objects} - {REMOVED}, "Objects")
    guides = groups = 0
    for obj in doc.Objects:
        old = ref.getObject(obj.Name)
        require(obj.TypeId == old.TypeId, "Changed type " + obj.Name)
        if hasattr(old, "Group"):
            require(
                [o.Name for o in old.Group if o.Name != REMOVED] == [o.Name for o in obj.Group],
                "Changed group " + obj.Name,
            )
            groups += 1
        if old.TypeId == "Part::Feature":
            require(obj.Role == old.Role, "Changed role " + obj.Name)
            guides += int(obj.Role == "Reference")
            if obj.Name not in CHANGED:
                native.compare(old.Shape, obj.Shape, "retained " + obj.Name)
    frame = native.solids(focus)
    require(
        set(frame) == {n for n in now if n.startswith("Frame_S1") or n == "GussetS1"}, "S1 frame"
    )
    for name, shape in frame.items():
        native.compare(shape, now[name], "frame " + name)
    return {
        "objects": len(doc.Objects),
        "physical": len(now) - 1,
        "unchanged_physical": len(now) - 1 - len(CHANGED),
        "groups": groups,
        "guides": guides,
        "frame": len(frame),
        "changed": sorted(CHANGED),
        "removed": [REMOVED],
    }


def mask(name):
    # Both limits are beyond every retained through-cut, socket relief and fixing.
    return Part.makeBox(50, 700, 120, V(469 if name in CORNERS else 479.4, 1320, 1340))


def cheek(cap, name):
    """An intact cheek tip is one solid trapezoidal prism through all 100 mm."""
    (x, y), (u, v) = CORNERS[name]
    expected = 100 * abs(v - y) * ((x + u) / 2 - 469)
    require(
        len(cap.Solids) == 1
        and len(cap.Faces) == 6
        and len(cap.Vertexes) == 8
        and abs(cap.Volume - expected) < EPS
        and all(
            any((p.Point - V(a, b, z)).Length < 1e-6 for p in cap.Vertexes)
            for a, b in [(x, y), (u, v), (469, y), (469, v)]
            for z in [1350, 1450]
        ),
        "S1 cheek stock " + name,
    )


def tangent(edge, end):
    """Orient each circular arc towards increasing Y, regardless of BREP order."""
    a, b = edge.ParameterRange
    if edge.valueAt(a).y > edge.valueAt(b).y:
        a, b = b, a
    t = (a, b)[end]
    return edge.valueAt(t), edge.tangentAt(t) * (1 if b > a else -1)


def rim(cap, z, now):
    sides = [f for f in cap.Faces if isinstance(f.Surface, Part.Cylinder)]
    arcs = sorted(
        [
            e
            for e in cap.Edges
            if isinstance(e.Curve, Part.Circle) and abs(e.BoundBox.ZMin - z) < 1e-6
        ],
        key=lambda e: e.BoundBox.YMin,
    )
    # The outer strip has three straight boundaries, five arcs and two flat faces.
    # A residual E through-bore, countersink or slot breaks this test.
    require(
        len(cap.Solids) == 1
        and len(cap.Faces) == 10
        and len(sides) == len(arcs) == 5
        and all(len(f.Wires) == 1 and abs(f.BoundBox.ZLength - 12) < 1e-6 for f in sides)
        and abs(sum(f.Area for f in sides) - 12 * sum(e.Length for e in arcs)) < EPS,
        "S1 interrupted glue edge",
    )
    errors = []
    for first, second in pairwise(arcs):
        p, t = tangent(first, 1)
        q, u = tangent(second, 0)
        require((p - q).Length < 1e-6, "S1 arc gap")
        errors.append((t - u).Length)
    tips = {}
    for name, i, end in [(K, 0, 0), (J, -1, 1)]:
        p, t = tangent(arcs[i], end)
        tips[name] = [p.x, p.y]
        (x, y), (u, v) = CORNERS[name]
        errors.append((t - V((x - u) / (y - v), 1, 0).normalize()).Length)

        # Entire end of the new glue strip must contact its cheek, not just the corner.
        def at_y(shape, y):
            return [
                f
                for f in shape.Faces
                if f.BoundBox.YLength < 1e-6 and abs(f.BoundBox.YMin - y) < 1e-6
            ]

        contact = sum(a.common(b).Area for a in at_y(cap, y) for b in at_y(now[name], y))
        require(abs(contact - (x - 479.4) * 12) < EPS, "S1 cheek bearing " + name)
    glue = Part.makeCompound(sides)
    gaps = {}
    for part, (web, *_) in parent.WEBS.items():
        gaps[part] = glue.distToShape(now[web])[0]
        accept.inset(web, gaps[part])
    return {
        "arcs": len(arcs),
        "tangent_error": max(errors),
        "tips_mm": tips,
        "mid_x_mm": arcs[2].BoundBox.XMin,
        "setback_mm": gaps,
    }


def stock(before, now, drivers, screws):
    caps = {}
    for name in sorted(CHANGED):
        new = now[name]
        new.check(True)
        require(new.isValid() and len(new.Solids) == 1, "Bad part " + name)
        zone = mask(name)
        # Protect all other surfaces, including the rear notches, eight sockets,
        # all retained seats and the J/K mating holes on the reviewed S1 solids.
        native.compare(before[name].cut(zone, 1e-6), new.cut(zone, 1e-6), "protected stock " + name)
        caps[name] = cap = new.common(zone)
        native.clear(cap, drivers, "Driver against " + name)
        native.clear(cap, screws, "Screw against " + name)
        if name in CORNERS:
            cheek(cap, name)
    upper = caps["Frame_S1UpperFormer"].copy()
    upper.translate(V(0, 0, -88))
    native.compare(upper, caps["Frame_S1LowerFormer"], "A/B edge alignment")
    rows = {n: rim(caps[n], z, now) for n, z in parent.FACES.items()}
    accept.interfaces(rows)
    return rows, caps


def controls(before, now, caps):
    rejected = {}

    def reject(label, diagnostic, func, *args):
        try:
            func(*args)
        except ValueError as exc:
            require(str(exc).startswith(diagnostic), "Wrong rejection " + label)
            rejected[label] = "REJECTED"
        else:
            raise ValueError("Accepted " + label)

    reject("facing_present", "S1 facing", removed, before)
    reject("old_notch", "S1 cheek stock", cheek, before[J].common(mask(J)), J)
    drill = Part.makeCylinder(1, 24, V(510, 1341, 1400), V(-1, 0, 0))
    reject("orphan_pilot", "S1 cheek stock", cheek, caps[K].cut(drill), K)
    a = caps["Frame_S1UpperFormer"]
    notch = Part.makeBox(8, 10, 14, V(480, 1665, 1437))
    reject("interrupted_edge", "S1 interrupted", rim, a.cut(notch), 1450, now)
    moved = now["Frame_S1Web02"].copy()
    moved.translate(V(0.5, 0, 0))
    reject("web_too_close", "S1 web setback", rim, a, 1450, {**now, "Frame_S1Web02": moved})
    return rejected


def pairs(before, now):
    boxes = {n: s.BoundBox for n, s in now.items()}
    count = direct = 0
    for a, b in combinations(now, 2):
        if a not in CHANGED and b not in CHANGED:
            continue
        count += 1
        if not boxes[a].intersect(boxes[b]):
            continue
        direct += 1
        require(native.volume(now[a], now[b]) < EPS, "Overlap " + a + " / " + b)
    # Keep the existing door/lip intersections distinct from S1 frame clearance.
    door = {}
    for name, body in now.items():
        if name == "DoorSweep" or not boxes[name].intersect(boxes["DoorSweep"]):
            continue
        overlap = body.common(now["DoorSweep"])
        volume = abs(overlap.Volume)
        if volume < EPS:
            continue
        prior = native.volume(before[name], before["DoorSweep"])
        require(
            name in ("LipWell", "LipWall")
            and len(overlap.Solids) == 1
            and abs(prior - volume) < EPS,
            "Changed door contact " + name,
        )
        door[name] = {
            "prior_mm3": prior,
            "current_mm3": volume,
            "centre_mm": list(overlap.Solids[0].CenterOfMass),
        }
    return {
        "total": count,
        "compared": direct,
        "bounding_box_rejections": count - direct,
        "new": 0,
        "s1_door_contacts": 0,
        "retained_door_overlaps": door,
    }


def main():
    require(App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1", "Wrong toolchain")
    full, compact = "S1_Assembly.FCStd", "S1_Perimeter.FCStd"
    ref = opened(parent.SOURCE / full, parent.MODELS[full], 652)
    doc = opened(SOURCE / full, MODELS[full], 651)
    focus = opened(SOURCE / compact, MODELS[compact], 9)
    before, now = native.solids(ref), native.solids(doc)
    removed(now)
    report = {
        "commit": os.environ["S1_COMMIT"],
        "runtime_sha256": os.environ["S1_RUNTIME"],
        "parent": parent.MODELS,
        "saved": MODELS,
        "freecad": App.Version()[:3],
        "occt": Part.OCC_VERSION,
        "manufacturing": "BLOCKED",
    }
    print("S1 recomputed", flush=True)
    drivers, screws = access()
    require(len(drivers) == len(screws) == 398, "S1 fixing inventory")
    for name in RETIRED:
        del drivers[name], screws[name]
    report["removed_fixings"] = RETIRED
    report["access"] = _new_access(now, drivers, screws)
    require(drivers.keys() == screws.keys(), "S1 fixing envelope mismatch")
    report["fixings"] = len(screws)
    report["plate"] = _plate(now, drivers, screws)
    report["edges"], caps = stock(before, now, drivers, screws)
    report["controls"] = controls(before, now, caps)
    print("S1 interfaces and negative controls checked", flush=True)
    report["openings"] = native.wiring(before, now)
    report["routes"] = len(routes())
    report["pairs"] = pairs(before, now)
    print("S1 wiring and pairs checked", report["pairs"], flush=True)
    report["inventory"] = inventory(ref, doc, before, now, focus)
    accept.assembly(report)
    print("S1 assembly checked", flush=True)
    # Only after the independent tests, rebuild the same assembly from the retained source.
    from flush import model

    model.assemble(ref)
    rebuilt = native.solids(ref)
    require(rebuilt.keys() == now.keys() and len(ref.Objects) == 651, "S1 rebuild inventory")
    for name, shape in rebuilt.items():
        # Inventory already compares all retained bodies to the reviewed source.
        # Check regeneration against that source directly for those same bodies.
        target = now if name in CHANGED else before
        native.compare(shape, target[name], "regenerated " + name)
    for item in (focus, doc, ref):
        App.closeDocument(item.Name)
    from flush.drawing import extract

    extract(DEST / "surfaces.json")
    report["surfaces_sha256"] = digest(DEST / "surfaces.json")
    report.update(status="PASS", regeneration="PASS", recomputation="PASS")
    with (DEST / "Assembly.json").open("x") as out:
        json.dump(report, out, indent=2, allow_nan=False)


if __name__ == "__main__":
    main()
