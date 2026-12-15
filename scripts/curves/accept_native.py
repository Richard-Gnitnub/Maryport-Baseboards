"""Reopen the corner candidate and inspect the native solids independently of the generator."""

import json
import math
import os
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from zipfile import ZipFile

import FreeCAD as App
import Part
from curves import accept as limit
from curves.accept import (
    CHANGED,
    CHEEKS,
    INWARD,
    JOINS,
    LAYERS,
    PARENT,
    PITCH,
    RUNS,
    SEAMS,
    former,
    skin,
    web,
)
from curves.source import MODEL, SHA
from flush.accept import RETIRED
from flush.check import opened
from flush.source import MODELS, SOURCE
from r13 import interfaces
from r14.plan import ROOT, require, routes
from r15 import acceptance, design, native
from r15.placement_native import access, hits, index
from s1.verify_s1 import _new_access

V, EPS = App.Vector, native.EPS
OUT = Path(os.environ["S1_OUT"])


def inventory(ref, doc, before, now):
    require(before.keys() == now.keys() and len(now) == 341 and "DoorSweep" in now, "Layout solids")
    require({o.Name for o in ref.Objects} == {o.Name for o in doc.Objects}, "Layout inventory")
    roles = {
        skin(m): "Local collar support" if m in ("C1A", "C2A") else "Straight front wall"
        for m in RUNS
    }
    guides = groups = 0
    for obj in doc.Objects:
        old = ref.getObject(obj.Name)
        require(obj.TypeId == old.TypeId, "Changed type " + obj.Name)
        if hasattr(old, "Group"):
            groups += 1
            require(
                [o.Name for o in obj.Group] == [o.Name for o in old.Group],
                "Changed group " + obj.Name,
            )
        if old.TypeId == "Part::Feature":
            guides += int(obj.Role == "Reference")
            require(obj.Role == roles.get(obj.Name, old.Role), "Changed role " + obj.Name)
            if obj.Name not in CHANGED:
                native.compare(old.Shape, obj.Shape, "outside corner scope " + obj.Name)
    for name in sorted(CHANGED):
        require(
            now[name].isValid()
            and len(now[name].Solids) == 1
            and abs(before[name].Volume - now[name].Volume) > EPS,
            "Invalid or unchanged " + name,
        )
    return {
        "objects": len(doc.Objects),
        "guides": guides,
        "groups": groups,
        "physical": len(now) - 1,
        "unchanged_physical": len(now) - 1 - len(CHANGED),
        "changed": sorted(CHANGED),
    }


def retained_wall(module, old, new):
    _, axis, start, stop, _ = RUNS[module]
    b = new.BoundBox
    require(
        abs((b.XMin, b.YMin)[axis] - start) < 1e-5 and abs((b.XMax, b.YMax)[axis] - stop) < 1e-5,
        "Untrimmed facing " + module,
    )
    # Intersect the registered parent with the retained span. This includes the
    # original end notches, former seats, packer contact and all 18 wing pilots.
    dim = [3000, 3500, 120]
    dim[axis] = stop - start
    p = V(0, 0, 1340)
    p[axis] = start
    retained = old.common(Part.makeBox(*dim, p), 1e-6)
    native.compare(retained.removeSplitter(), new, "retained straight stock " + module)


def restored(name, old, new):
    y, x = JOINS[name]
    zone = Part.makeBox(50, 14, 102, V(469, y - 1, 1349))
    end = new.common(zone)
    require(
        len(end.Faces) == 6
        and len(end.Vertexes) == 8
        and abs(end.Volume - (x - 469) * 1200) < 0.001
        and all(abs(v.Point.x - 469) < 1e-6 or abs(v.Point.x - x) < 1e-6 for v in end.Vertexes),
        "Unrestored notch " + name,
    )
    native.compare(old.cut(zone), new.cut(zone), "rear of " + name)


def ends(before, now):
    for module in RUNS:
        key = skin(module)
        retained_wall(module, before[key], now[key])
    for name in JOINS:
        restored(name, before[name], now[name])
    for name in CHEEKS:
        # Only two triangular end remnants outside the 76 mm deep main body.
        x, y = SEAMS[name[7:9]]
        old, new = before[name], now[name]
        delta = old.cut(new, 1e-6)
        require(
            abs(new.cut(old, 1e-6).Volume) < EPS and len(delta.Solids) == 2, "Cheek scope " + name
        )
        for part, z in zip(
            sorted(delta.Solids, key=lambda s: s.BoundBox.ZMin), (1350, 1438), strict=True
        ):
            b = part.BoundBox
            require(
                abs(b.ZMin - z) < 1e-5
                and abs(b.ZLength - 12) < 1e-5
                and all(math.hypot(v.Point.x - x, v.Point.y - y) < 18 for v in part.Vertexes),
                "Cheek remnant " + name,
            )


def face(shape, z):
    return max(
        (f for f in shape.Faces if f.BoundBox.ZLength < 1e-6 and abs(f.BoundBox.ZMin - z) < 1e-6),
        key=lambda f: f.Area,
    )


def tip(shape, site, z):
    # Full 12 mm stock width, not the web centre or one convenient corner.
    b = shape.BoundBox
    i, j = INWARD[site]
    if i:
        x = b.XMin if i > 0 else b.XMax
        return Part.makeLine(V(x, b.YMin, z), V(x, b.YMax, z))
    y = b.YMin if j > 0 else b.YMax
    return Part.makeLine(V(b.XMin, y, z), V(b.XMax, y, z))


def arc_profile(wire, m, z):
    """Check the chain, tangencies, exposed seam and wall land on the saved model."""
    corners = {
        "C1A": [(503.128073, 2017), (506.056405, 2048), (509.867303, 2098)],
        "C2A": [(503.128045, 1323), (506.056469, 1292), (509.878200, 1242)],
        "C1B": [(769, 2890)],
        "C2B": [(1065, 450.00630)],
        "C3A": [(1905, 450)],
        "C3B": [(2299.99746, 844)],
    }
    # Register the shared tip on the actual cheek pair. On A the last 12 mm are straight.
    x, y = SEAMS[m[:2]]
    normal = {"C1": V(0, 1, 0), "C2": V(0, -1, 0), "C3": V(0.99987252, -0.0159669553, 0)}[m[:2]]
    terminal = V(x, y, z) - normal * (12 if m.endswith("A") else 0)
    exposed = [terminal, *[V(u, v, z) for u, v in corners[m]]]
    nodes = []
    samples = []
    for e in wire.Edges:
        if not isinstance(e.Curve, Part.Circle):
            continue
        a, b = e.ParameterRange
        samples.append([e.valueAt((a + b) / 2), e.Curve.Radius])
        for t in (a, b):
            nodes.append((e.valueAt(t), e.tangentAt(t)))
    for p in exposed:
        selected = [i for i, (q, _) in enumerate(nodes) if (q - p).Length < 0.001]
        require(len(selected) == 1, "Missing arc endpoint " + m + " " + str(p))
        _, d = nodes.pop(selected[0])
        if p is terminal:
            require(normal.cross(d).Length < 1e-6, "Non-tangent seam " + m)
    while nodes:
        p, d = nodes.pop()
        selected = [i for i, (q, _) in enumerate(nodes) if (q - p).Length < 1e-5]
        require(len(selected) == 1, "Gap in glue edge " + m)
        _, u = nodes.pop(selected[0])
        require(d.cross(u).Length < 1e-6, "Kink in glue edge " + m)
    return samples


def support(doc):
    # The two S1 risers are unchanged. Their existing reliefs remain in the
    # S1 advisory. Require full bearing for every corner foot and every leg.
    report = interfaces.bearing(doc)
    feet = report["feet"]
    require(len(feet) == 107 and len(report["legs"]) == 22, "Support inventory")
    for key, rows in feet.items():
        if key.startswith(("C1", "C2", "C3")):
            for area, contact, _ in rows:
                require(
                    area > 0 and abs(area - contact) <= 0.08,
                    f"Corner bearing loss {key} {area - contact} mm²",
                )
    return {
        "legs": len(report["legs"]),
        "corner_risers": sum(k.startswith(("C1", "C2", "C3")) for k in feet),
    }


def edge_check(before, now):
    rows = {}
    for m in RUNS:
        x, y = SEAMS[m[:2]]
        for layer, z in LAYERS.items():
            profile = face(now[former(m, layer)], z).OuterWire
            chain = arc_profile(profile, m, z)
            if layer == "Lower":
                bottom = chain
            else:
                require(
                    len(chain) == len(bottom)
                    and all(
                        any(
                            (p - q - V(0, 0, 100)).Length < 0.001 and abs(r - a) < 0.001
                            for q, a in bottom
                        )
                        for p, r in chain
                    ),
                    "Different upper and lower curve " + m,
                )
            point = min((v.Point for v in profile.Vertexes), key=lambda p: (p - V(x, y, z)).Length)
            if m.endswith("A"):
                tangent = {
                    "C1": V(0, -1, 0),
                    "C2": V(0, 1, 0),
                    "C3": V(-0.99987252, 0.0159669553, 0),
                }[m[:2]]
                for t in (0, 3, 6, 9, 12):
                    corner = Part.Vertex(V(x, y, z) + tangent * t)
                    require(profile.distToShape(corner)[0] <= 0.001, "Cheek flat " + m + layer)
            gaps = {}
            for number in RUNS[m][-1]:
                site = m + number
                key = web(site)
                end = tip(now[key], site, z)
                datum = tip(before[key], site, z)
                require(
                    end.CenterOfMass.distanceToPoint(datum.CenterOfMass) < 1e-5
                    and abs(end.Length - 12) < 1e-5,
                    "Moved web end " + site,
                )
                # Distance alone would also pass a web protruding 2 mm.
                require(
                    Part.Face(profile).isInside(end.CenterOfMass, 1e-6, False), "Proud web " + site
                )
                gaps[number] = profile.distToShape(end)[0]
            rows[m + layer] = {"seam_mm": [point.x, point.y], "inset_mm": gaps}
    limit.edges(rows)
    return rows


def holes(shape, z):
    top = face(shape, z)
    slots = []
    bores = []
    for w in top.Wires:
        if w.isSame(top.OuterWire):
            continue
        b = w.BoundBox
        if max(b.XLength, b.YLength) < 7:
            bores.append((b.Center.x, b.Center.y, b.XLength, b.YLength))
        elif max(b.XLength, b.YLength) < 20:
            slots.append(w)
    return slots, bores


def profile(wire):
    # Independent of loop start and orientation. Preserve every dogbone vertex.
    b = wire.BoundBox.Center
    return sorted((round(v.Point.x - b.x, 4), round(v.Point.y - b.y, 4)) for v in wire.Vertexes)


def match(wires, p, label):
    found = [w for w in wires if (w.BoundBox.Center - p).Length < 1e-4]
    require(len(found) == 1, "Missing socket " + label)
    return found[0]


def finger(shape, p, wire, layer):
    b = wire.BoundBox
    dx, dy = round(b.XLength - 1), round(b.YLength - 1)
    require((dx, dy) in {(10, 12), (12, 10), (12, 12)}, "Invalid tongue size")
    z = 1350 if layer == "Lower" else 1438
    # Register a gauge 0.01 mm inside the perimeter to avoid coincident OCC
    # edges at the five-decimal routed profiles. Check the actual exposed plane too.
    core = Part.makeBox(
        dx - 0.02, dy - 0.02, 11.99998, V(p.x - dx / 2 + 0.01, p.y - dy / 2 + 0.01, z + 0.00001)
    )
    require(
        abs(core.cut(shape).Volume) < EPS
        and any(
            abs(f.BoundBox.ZMin - p.z) < 1e-6
            and f.BoundBox.ZLength < 1e-6
            and f.BoundBox.isInside(p)
            and abs(f.Area - dx * dy) < 0.001
            for f in shape.Faces
        ),
        "Missing flush finger " + str(p),
    )


def sockets(before, now):
    rows = {}
    points = {}
    for m in RUNS:
        for layer, z in LAYERS.items():
            key = former(m, layer)
            row = m + layer
            old, old_bores = holes(before[key], z)
            slots, bores = holes(now[key], z)
            opposite, _ = holes(now[key], z + (12 if z == 1350 else -12))
            expected = []
            for w in old:
                p = w.BoundBox.Center
                mid = V(p.x, p.y, z + (6 if z == 1350 else -6))
                hits = [
                    n
                    for n, s in before.items()
                    if n.startswith("Module_" + m + "Web")
                    and s.BoundBox.isInside(mid)
                    and s.isInside(mid, 1e-6, True)
                ]
                require(len(hits) == 1, "Missing source tongue " + str(p))
                expected.append((p, w, hits[0]))
            extra = {}
            for site in PITCH:
                if not site.startswith(m):
                    continue
                pitch = limit.pitch(site, layer)
                name = web(site)
                end = tip(before[name], site, z)
                p, w, _ = min(
                    (entry for entry in expected if entry[2] == name),
                    key=lambda entry: (entry[0] - end.CenterOfMass).Length,
                )
                dx, dy = INWARD[site]
                q = p + V(dx * pitch, dy * pitch, 0)
                expected.append((q, w, name))
                new = match(slots, q, site + layer).BoundBox.Center
                extra[site] = [new.x - p.x, new.y - p.y]
                points[site + layer] = (p, (p + new) * 0.5)
            require(len(slots) == len(opposite) == len(expected), "Socket count " + row)
            for p, w, name in expected:
                candidate = match(slots, p, row)
                far = match(opposite, p + V(0, 0, 12 if z == 1350 else -12), row)
                require(profile(w) == profile(candidate) == profile(far), "Socket relief " + str(p))
                finger(now[name], p, w, layer)
            # No other small opening may disappear or be added.
            for hole in old_bores:
                require(
                    sum(math.dist(hole, h) < 1e-5 for h in bores) == 1, "Lost prior bore " + key
                )
            require(len(bores) == len(old_bores) + len(extra), "Unexpected bore " + key)
            rows[row] = {"retained": len(old), "matched_fingers": len(expected), "added": extra}
    limit.sockets(rows)
    return rows, points


def cone(shape, p, start, end, r, angle):
    return any(
        isinstance(f.Surface, Part.Cone)
        and abs(abs(math.degrees(f.Surface.SemiAngle)) - angle) < 0.00001
        and abs(f.BoundBox.ZMin - min(start, end)) < 1e-6
        and abs(f.BoundBox.ZMax - max(start, end)) < 1e-6
        and math.hypot(f.CenterOfMass.x - p.x, f.CenterOfMass.y - p.y) < 1e-6
        and abs(f.BoundBox.XLength - 2 * r) < 1e-5
        and f.ParameterRange[1] - f.ParameterRange[0] > 6.28
        for f in shape.Faces
    )


def fixing(rail, member, point):
    """Measure the actual cylindrical walls, countersink and pilot cone at each axis."""
    z = round(point.z)
    require(z in (1350, 1450) and abs(z - point.z) < 1e-6, "Seat level")
    direction = 1 if z == 1350 else -1
    bores = [
        V(x, y, z)
        for x, y, w, h in holes(rail, z)[1]
        if abs(w - 6.2) < 1e-5 and abs(h - 6.2) < 1e-5 and (V(x, y, z) - point).Length < 1e-4
    ]
    require(len(bores) == 1, "Missing seat " + str(point))
    p = bores[0]
    back = z + 12 * direction
    sink = z + 1.35 * direction
    tip = z + 26 * direction
    shoulder = tip - direction / math.tan(math.radians(59))
    require(
        native.cylinders(rail, p, 1.75, *sorted([sink, back])) and cone(rail, p, z, sink, 3.1, 45),
        "Bad seat or through bore " + str(p),
    )
    require(
        native.cylinders(member, p, 1.0, *sorted([back, shoulder]))
        and cone(member, p, shoulder, tip, 1.0, 59),
        "Bad pilot " + str(p),
    )
    return p


def fittings(before, now, points):
    drivers, screws = access()
    for name in [*RETIRED, "C1-corner-02", "C2-corner-03"]:
        del drivers[name], screws[name]
    _new_access(now, drivers, screws)
    require(drivers.keys() == screws.keys() and len(drivers) == 394, "Retained fixing register")
    # Preserve inherited assembly order. A previously obstructed tool envelope
    # in the joined layout still has to clear its own frame before joining.
    edits = index({n: now[n] for n in CHANGED})
    for key, driver in drivers.items():
        for body in hits(driver, edits):
            require(
                native.volume(driver, now[body]) <= native.volume(driver, before[body]) + EPS,
                "New driver obstruction " + key + " / " + body,
            )
    # Preserve every existing screw's engagement with the stock as well as
    # its entry route. This detects a missing receiver or a new obstruction.
    for key, screw in screws.items():
        for name in CHANGED:
            require(
                abs(native.volume(screw, before[name]) - native.volume(screw, now[name])) < EPS,
                "Changed screw engagement " + key + " / " + name,
            )
    rows = {}
    for key, (front, point) in points.items():
        site = key[:5]
        name = web(site)
        rail = former(site[:3], key[5:])
        p = fixing(now[rail], now[name], point)
        direction = V(0, 0, 1 if p.z == 1350 else -1)
        driver = Part.makeCylinder(4, 45, p, -direction)
        screw = Part.makeCylinder(1.75, 26, p, direction)
        native.clear(driver, now, key + " driver")
        native.clear(driver, screws, key + " driver vs screws")
        native.clear(screw, drivers, key + " screw vs drivers")
        native.clear(screw, screws, key + " screw vs screws")
        native.clear(screw, {k: s for k, s in now.items() if k not in (name, rail)}, key + " screw")
        drivers[key] = driver
        screws[key] = screw
        rows[key] = {
            "front_mm": [front.x, front.y],
            "seat_mm": list(p),
            "pilot_xy_mm": [p.x, p.y],
            "access": "PASS",
        }
    limit.axes(rows)
    plates = {}
    for site, (x, y, a, b) in design.SITES.items():
        key = "Gusset" + site
        plate = now[key]
        centre = V(x, y, 1350)
        sweep = face(plate, 1356).extrude(V(0, 0, -51))
        native.clear(sweep, {n: sh for n, sh in now.items() if n != key}, key + " insertion")
        native.clear(
            sweep,
            {
                n: sh
                for n, sh in screws.items()
                if n not in {site + "-" + arm for arm in acceptance.ARMS}
            },
            key + " insertion past screws",
        )
        for arm, (u, v) in acceptance.ARMS.items():
            member = now[design.webs()[b if u else a]]
            p = centre + V(44 * u, 44 * v, 0)
            require(
                native.opening(plate, member, p) and native.tongue(member, plate, centre, u, v),
                key + " tongue " + arm,
            )
            native.clear(drivers[site + "-" + arm], now, key + " driver " + arm)
        plates[site] = {code: native.bearing(now[design.webs()[code]], plate) for code in (a, b)}
        require(
            all(abs(area - acceptance.seat_area()) < 0.01 for area in plates[site].values()),
            "Changed bearing " + key,
        )
    return rows, plates


def mouths(doc):
    archive = ROOT / "sources/R12/assembly-review/Maryport_R12_Closed_Perimeters_Review_Pack.zip"
    with ZipFile(archive) as z:
        data = z.read("Verification/Maryport_R12_Closed_Perimeters_Fixing_Manifest.json")
    require(
        sha256(data).hexdigest()
        == "4713c3872ac8f669edc9c033320f4295d76dc9c1b8d368486ac4179375cf027f",
        "Wrong collar schedule",
    )
    pilots = interfaces.entries(doc, json.loads(data)["joints"])
    interfaces.accept_pilots(pilots.values())
    return len(pilots)


def rear_contact(before, now, pair):
    """OCC's whole-part common cancels tiny opposed slivers on the old C3 seam.

    Use exactly the same rear clipping box on both revisions. Verify each piece
    has an empty symmetric difference and the revised common has zero volume
    outside the rear joint. Keep the normal solid interference limit.
    """
    zone = Part.makeBox(10, 65, 120, V(2190, 0, 1340))
    parent = [before[k].common(zone) for k in pair]
    current = [now[k].common(zone) for k in pair]
    differences = {}
    for key, old, new in zip(pair, parent, current, strict=True):
        change = abs(old.cut(new).Volume) + abs(new.cut(old).Volume)
        require(len(old.Solids) == len(new.Solids) == 1 and change < EPS, "Rear seam " + key)
        differences[key] = change
    old, new = native.volume(*parent), native.volume(*current)
    a, b = pair
    outside = abs(now[a].common(now[b]).cut(zone).Volume)
    require(abs(old - new) < EPS and outside < EPS, "C3 lower seam interference")
    return {
        "window_xy_mm": [2190, 0, 2200, 65],
        "prior_mm3": old,
        "current_mm3": new,
        "difference_mm3": differences,
        "outside_mm3": outside,
    }


def clearance(before, now):
    boxes = {k: s.BoundBox for k, s in now.items()}
    count = direct = 0
    inherited = []
    joint = ("Module_C3ALowerFormer", "Module_C3BLowerFormer")
    rear = rear_contact(before, now, joint)
    for a, b in combinations(sorted(now), 2):
        if a not in CHANGED and b not in CHANGED:
            continue
        count += 1
        if not boxes[a].intersect(boxes[b]):
            continue
        direct += 1
        volume = native.volume(now[a], now[b])
        if volume < EPS:
            continue
        if (a, b) == joint:
            prior = rear["prior_mm3"]
        else:
            prior = native.volume(before[a], before[b])
        require(
            prior >= EPS and volume <= prior + EPS,
            f"New interference {a} {b} from {prior} to {volume} mm³",
        )
        inherited.append([a, b, prior, volume])
    door = {}
    for name, body in now.items():
        if name == "DoorSweep" or not boxes[name].intersect(boxes["DoorSweep"]):
            continue
        overlap = body.common(now["DoorSweep"])
        amount = abs(overlap.Volume)
        if amount < EPS:
            continue
        old = native.volume(before[name], before["DoorSweep"])
        require(
            len(overlap.Solids) == 1 and abs(old - amount) < EPS, "Changed door contact " + name
        )
        door[name] = {
            "prior_mm3": old,
            "current_mm3": amount,
            "centre_mm": list(overlap.Solids[0].CenterOfMass),
        }
    require(set(door) == {"LipWell", "LipWall"}, "Door envelope")
    return {
        "total": count,
        "compared": direct,
        "inherited": inherited,
        "rear_contact": rear,
        "new": 0,
        "retained_door_overlaps": door,
    }


def controls(before, now, points):
    rejected = {}

    def reject(case, diagnostic, fn, *args):
        try:
            fn(*args)
        except ValueError as exc:
            require(str(exc).startswith(diagnostic), "Wrong failure " + str(exc))
            rejected[case] = "REJECTED"
        else:
            raise ValueError("Damage accepted " + case)

    name = skin("C1A")
    reject("old_facing", "Untrimmed facing", retained_wall, "C1A", before[name], before[name])
    name = next(iter(JOINS))
    reject("orphan_notch", "Unrestored notch", restored, name, before[name], before[name])
    case = next(iter(PITCH))
    rail = former(case[:3], "Upper")
    name = web(case)
    front, mid = points[case + "Upper"]
    reject(
        "missing_socket",
        "Missing socket",
        match,
        holes(before[rail], 1450)[0],
        mid * 2 - front,
        case,
    )
    reject("lost_pilot", "Bad pilot", fixing, now[rail], before[name], mid)
    altered = now[name].copy()
    dx, dy = INWARD[case]
    altered.translate(V(-dx * 0.5, -dy * 0.5, 0))
    reject("shifted_web", "Moved web end", edge_check, before, {**now, name: altered})
    return rejected


def main():
    require(App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1", "Wrong FreeCAD")
    ref = opened(SOURCE / PARENT, MODELS[PARENT], 651)
    doc = opened(MODEL, SHA, 651)
    before, now = native.solids(ref), native.solids(doc)
    report = {
        "commit": os.environ["S1_COMMIT"],
        "runtime_sha256": os.environ["S1_RUNTIME"],
        "source": MODELS[PARENT],
        "model": SHA,
        "freecad": App.Version()[:3],
        "occt": Part.OCC_VERSION,
        "manufacturing": "BLOCKED",
    }
    ends(before, now)
    report["edges"] = edge_check(before, now)
    print("Edges", report["edges"], flush=True)
    report["sockets"], points = sockets(before, now)
    report["controls"] = controls(before, now, points)
    print("Sockets and negative controls checked", flush=True)
    report["axes"], report["plates"] = fittings(before, now, points)
    report["collar_pilots"] = mouths(doc)
    report["support"] = support(doc)
    report["openings"] = native.wiring(before, now)
    report["routes"] = len(routes())
    print("Access, collars and wiring checked", flush=True)
    report["pairs"] = clearance(before, now)
    print("Assembly pairs checked", report["pairs"], flush=True)
    report["inventory"] = inventory(ref, doc, before, now)
    from curves import model

    model.assemble(ref)
    built = native.solids(ref)
    require(len(ref.Objects) == 651 and built.keys() == now.keys(), "Rebuild inventory")
    for name, shape in built.items():
        # Unchanged objects already matched the independently reopened parent.
        target = now if name in CHANGED else before
        native.compare(shape, target[name], "regenerated " + name)
    for d in (ref, doc):
        App.closeDocument(d.Name)
    report.update(status="PASS", regeneration="PASS", recomputation="PASS")
    with (OUT / "Assembly.json").open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)


if __name__ == "__main__":
    main()
