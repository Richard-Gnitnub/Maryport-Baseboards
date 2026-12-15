"""Exact native replay. The gauges use only the Web 07 parent and the approved plan."""

import json
import math
import sys
from itertools import combinations
from pathlib import Path

import FreeCAD as App
import Part
from curves import accept_native as ac
from curves.accept import INWARD, RUNS, former, web
from flush.accept import RETIRED
from flush.check import opened
from parallel_web import spacing
from parallel_web.criteria import PARTS
from r15 import native
from r15.placement_native import access, hits, index
from s1.verify_s1 import _new_access
from web07 import access as drivers07
from web07 import verify as previous
from web07.limits import CANDIDATE as SOURCE_SHA
from web07.limits import LAYERS, TARGETS, need
from web07.limits import MODEL as SOURCE

V, EPS = App.Vector, native.EPS
NAME = web("C2A08")
OFFSET = V(0, 35.123312, 0)


def datum(before):
    return {**before, NAME: Part.makeBox(601.027027, 12, 100, V(0, 696.623312, 1350))}


def clearances(before, now):
    # All other pairs have both bodies independently verified against their
    # retained identity in inventory(). Include the door again in full.
    need(set(before) == set(now) and len(now) == 341, "Clearance inventory")
    boxes = {k: s.BoundBox for k, s in now.items()}
    count = direct = 0
    inherited = []
    door = {}
    for a, b in combinations(sorted(now), 2):
        changed = a in PARTS or b in PARTS
        sweep = "DoorSweep" in (a, b)
        if not changed and not sweep:
            continue
        count += int(changed)
        if not boxes[a].intersect(boxes[b]):
            continue
        direct += int(changed)
        overlap = now[a].common(now[b])
        volume = abs(overlap.Volume)
        if volume < EPS:
            continue
        old = native.volume(before[a], before[b])
        need(
            old >= EPS and volume <= old + EPS, f"New interference {a} {b} {volume} mm³"
        )
        if sweep:
            need(len(overlap.Solids) == 1 and abs(volume - old) < EPS, "Door sweep")
            door[b if a == "DoorSweep" else a] = volume
        else:
            inherited.append([a, b, old, volume])
    need(set(door) == {"LipWell", "LipWall"}, "Door contacts")
    return {
        "total": count,
        "compared": direct,
        "new": 0,
        "inherited": inherited,
        "door": door,
    }


def inventory(ref, doc, before, now):
    need(
        set(before) == set(now) and len(now) == 341 and "DoorSweep" in now,
        "Assembly solids",
    )
    need({o.Name for o in doc.Objects} == {o.Name for o in ref.Objects}, "Lost object")
    groups = guides = shapes = 0
    for o in ref.Objects:
        name = o.Name
        obj = doc.getObject(name)
        need(o.TypeId == obj.TypeId and o.Label == obj.Label, "Changed object " + name)
        if hasattr(o, "Group"):
            groups += 1
            need(
                [c.Name for c in o.Group] == [c.Name for c in obj.Group],
                "Group " + name,
            )
        if o.TypeId != "Part::Feature":
            continue
        shapes += 1
        guides += int(o.Role == "Reference")
        need(
            obj.Role == o.Role
            and obj.getGlobalPlacement().isSame(o.getGlobalPlacement(), 1e-7),
            "Role or placement " + name,
        )
        if name not in PARTS:
            previous.compare(o.Shape, obj.Shape, name)
            continue
        old, new = before[name], now[name]
        need(new.isValid() and len(new.Solids) == 1, "Invalid " + name)
        if name.endswith("Perimeter03_1"):
            lost = abs(old.cut(new).Volume)
            added = abs(new.cut(old).Volume)
            need(lost > 5400 and abs(lost - added) < EPS, "Rear mortise transfer")
        else:
            need(abs(old.Volume - new.Volume) > EPS, "Unchanged " + name)
    need(shapes == 376 and PARTS <= now.keys(), "Shape inventory")
    return {
        "objects": len(doc.Objects),
        "physical": len(now) - 1,
        "unchanged_physical": len(now) - 1 - len(PARTS),
        "guides": guides,
        "groups": groups,
        "changed": sorted(PARTS),
    }


def regenerate(doc):
    from parallel_web.build import build

    target = Path.cwd() / "Rebuilt.FCStd"
    build(target)
    regenerated = native.solve(target, 651)
    count = 0
    for o in doc.Objects:
        obj = regenerated.getObject(o.Name)
        need(
            obj and obj.TypeId == o.TypeId and obj.Label == o.Label,
            "Rebuild object " + o.Name,
        )
        if o.TypeId == "Part::Feature":
            previous.compare(o.Shape, obj.Shape, "Rebuilt " + o.Name)
            count += 1
    App.closeDocument(regenerated.Name)
    return {"objects": 651, "shapes": count, "regeneration": "PASS"}


def interfaces(doc, before, now):
    wire = before[NAME].copy()
    wire.translate(OFFSET)
    return {
        "support": ac.support(doc),
        "collar_pilots": ac.mouths(doc),
        "openings": native.wiring({**before, NAME: wire}, now),
        "routes": len(ac.routes()),
    }


def access_check(before, now):
    # The driver library uses original Curves coordinates. Bring its already
    # checked C3B pair into the Web 07 frame before comparing C2A engagement.
    drivers, screws = access()
    for k in [*RETIRED, "C1-corner-02", "C2-corner-03"]:
        del drivers[k], screws[k]
    for group in (drivers, screws):
        group["C3-Web02-min"].translate(V(35, 0, 0))
    _new_access(now, drivers, screws)
    rear = "C2-Web08-min"
    driver, screw = drivers[rear], screws[rear]
    start = V(0, 667.5, 1426.75)
    for group, centre in (
        (drivers, start - V(22.5, 0, 0)),
        (screws, start + V(12.5, 0, 0)),
    ):
        g = group[rear].copy()
        need((g.CenterOfMass - centre).Length < EPS, "Rear gauge position")
        g.translate(OFFSET)
        group[rear] = g
    need(
        drivers.keys() == screws.keys() and len(drivers) == 394,
        "Retained fixing inventory",
    )
    native.clear(drivers[rear], now, "Web 08 driver")
    for group, probe in (
        (drivers, screws[rear]),
        (screws, drivers[rear]),
        (screws, screws[rear]),
    ):
        native.clear(
            probe, {k: v for k, v in group.items() if k != rear}, "Rear access"
        )
    other = {k: v for k, v in now.items() if k not in (NAME, "Module_C2APerimeter03_1")}
    native.clear(screws[rear], other, "Rear screw")
    need(native.volume(screws[rear], now[NAME]) > EPS, "Rear receiver")
    edits = index({k: now[k] for k in PARTS})
    for key, probe in drivers.items():
        original = driver if key == rear else probe
        for k in hits(probe, edits):
            need(
                native.volume(probe, now[k])
                <= native.volume(original, before[k]) + EPS,
                "Driver obstruction " + key + " " + k,
            )
    for key, probe in screws.items():
        original = screw if key == rear else probe
        for k in PARTS:
            need(
                abs(native.volume(probe, now[k]) - native.volume(original, before[k]))
                < EPS,
                "Screw engagement " + key + " " + k,
            )
    axes = drivers07._curved(datum(before), now, drivers, screws)
    need(drivers.keys() == screws.keys() and len(drivers) == 424, "Fixing inventory")
    return {
        "axes": axes,
        "total": len(drivers),
        "plates": drivers07._diamonds(now, drivers, screws),
        "rear": [list(start), list(start + OFFSET)],
        "status": "PASS",
    }


def plate(before, now, module, layer):
    # Transfer just the old web's two end sockets, its B tabs and its seat.
    z, t = (1450, -12) if layer == "Upper" else (1350, 12)
    rail = former(module, layer)
    old, old_seats = ac.holes(before[rail], z)
    slots, seats = ac.holes(now[rail], z)
    other = ac.holes(now[rail], z + t)[0]
    need(
        len(old) == len(slots) == len(other) and len(old_seats) == len(seats),
        "Slot count " + rail,
    )
    moved = changed = 0
    for wire in old:
        p = wire.BoundBox.Center
        mid = p + V(0, 0, t / 2)
        owners = [
            k
            for k, s in before.items()
            if k.startswith("Module_" + module + "Web")
            and s.BoundBox.isInside(mid)
            and s.isInside(mid, 1e-6, True)
        ]
        need(len(owners) == 1, "Original socket owner")
        owner = owners[0]
        if owner == NAME:
            need(abs(p.y - 667.5) < EPS, "Original Web 08 socket")
            p += OFFSET
            if p.x > 500:
                p.x -= 21.47301116691
            moved += 1
        slot = ac.match(slots, p, owner)
        back = ac.match(other, p + V(0, 0, t), owner)
        need(
            ac.profile(wire) == ac.profile(slot) == ac.profile(back),
            "Socket relief " + owner,
        )
        previous._tongue(now[owner], slot, layer, p)
    for x, y, w, h in old_seats:
        if module == "C2A" and abs(y - 667.5) < EPS:
            need(
                abs(x - (597.500038 if z == 1450 else 589.500038)) < EPS,
                "Original Web 08 fixing",
            )
            x, y = x - 21.47301116691, 702.623312
            changed += 1
        need(
            sum(math.dist((x, y, w, h), q) < EPS for q in seats) == 1,
            "Changed bore " + rail,
        )
    need(
        (moved, changed)
        == (((2 if z == 1450 else 4), 1) if module == "C2A" else (0, 0)),
        "Transfer count",
    )
    return len(slots)


def returns(rail, z):
    # Independent shoulder gauges include the thin side and the two bearing
    # returns. Both former openings are still open. Check junction R4 count.
    corners = [
        f.Surface.Center
        for f in rail.Faces
        if isinstance(f.Surface, Part.Cylinder)
        and abs(f.Surface.Axis.z) > 0.99999
        and abs(f.Surface.Radius - 4) < EPS
        and f.CenterOfMass.y < 750
    ]
    upper = z == 1450
    need(len(corners) == (5 if upper else 3), "C2A R4 returns")
    fixed = (
        [(271, 674.624312), (279, 676.5), (537.027027, 684.5), (545.027027, 714.623312)]
        if upper
        else [(201, 698.624312), (209, 712.623312)]
    )
    for x, y in fixed:
        need(sum(math.hypot(c.x - x, c.y - y) < EPS for c in corners) == 1, "R4 centre")
    for x in (
        [550, 561, 576, 590] if upper else [535, 545, 568, 590, 240.6176, 397.0853]
    ):
        for t in (-10, 10):
            need(
                rail.isInside(
                    V(x, 702.623312 + t, 1444 if upper else 1356), EPS, False
                ),
                "Narrow C2A land",
            )


def joints(before, now):
    from parallel_web import joint

    rows, counts = {}, {}
    edges = ac.edge_check(datum(before), now)
    for module in RUNS:
        for layer in LAYERS:
            counts[module + layer] = plate(before, now, module, layer)
    for site, targets in TARGETS.items():
        member = now[web(site)]
        v = V(*INWARD[site], 0)
        for layer, (a, s, b) in zip(LAYERS, targets, strict=True):
            z = 1450 if layer == "Upper" else 1350
            rail = now[former(site[:3], layer)]
            tip = ac.tip(member, site, z).CenterOfMass
            if site == "C2A08":
                returns(rail, z)
            else:
                previous.shoulder(site, layer, rail, tip, v, s, b)
            seat = ac.fixing(rail, member, tip + v * s)
            row = {
                "seat_mm": list(seat),
                "screw": v.dot(seat - tip),
                "fingers": [],
                "sockets": [],
                "setback": edges[site[:3] + layer]["inset_mm"][site[3:]],
            }
            for station in (a, b):
                if station is None:
                    continue
                at = tip + v * station
                slot = ac.match(ac.holes(rail, z)[0], at, site)
                finger = previous._tongue(member, slot, layer, at)
                row["fingers"].append(v.dot(finger - tip))
                row["sockets"].append(v.dot(slot.BoundBox.Center - tip))
            rows[site + layer] = row
    return {
        "rows": rows,
        "slots": counts,
        "edges": edges,
        "local": joint.check(before, now),
    }


def run(task, commit, nonce):
    from run_parallel_web import CANDIDATE, MODEL, identity

    need(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1",
        "CAD runtime",
    )
    doc = opened(MODEL, CANDIDATE, 651)
    if task == "rebuild":
        result = regenerate(doc)
    elif task == "spacing":
        result = spacing.check(doc)
    else:
        parent = opened(SOURCE, SOURCE_SHA, 651)
        before, now = native.solids(parent), native.solids(doc)
        result = {
            "inventory": lambda: inventory(parent, doc, before, now),
            "joints": lambda: joints(before, now),
            "interfaces": lambda: interfaces(doc, before, now),
            "access": lambda: access_check(before, now),
            "clearance": lambda: clearances(before, now),
        }[task]()
        App.closeDocument(parent.Name)
    App.closeDocument(doc.Name)
    data = {**identity(task, commit, nonce), "result": result}
    with Path(task + ".json").open("x") as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
    print("PASS", task, flush=True)


if __name__ == "__main__":
    run(*sys.argv[1:])
