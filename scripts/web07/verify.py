"""Check the complete saved assembly independently of the Web 07 builder."""

import json
import math
import sys
from itertools import combinations
from pathlib import Path

import FreeCAD as App
import Part
from curves import accept_native as ac
from curves.accept import INWARD, PITCH, RUNS, former, web
from curves.source import MODEL as SOURCE
from flush.check import opened
from r14.plan import require
from r15 import native
from web07 import c3b, check_cross
from web07.limits import AFFECTED, LAYERS, PARENT, TARGETS, need

V, EPS = App.Vector, native.EPS


# Same rear clipping test, inherited overlaps and whole door envelope as Curves.
# Only the set of affected pairs differs for this revision.
def clearance(before, now):
    boxes = {k: s.BoundBox for k, s in now.items()}
    count = direct = 0
    inherited = []
    joint = ("Module_C3ALowerFormer", "Module_C3BLowerFormer")
    rear = ac.rear_contact(before, now, joint)
    for a, b in combinations(sorted(now), 2):
        if a not in AFFECTED and b not in AFFECTED:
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
            len(overlap.Solids) == 1 and abs(old - amount) < EPS,
            "Changed door contact " + name,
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


def _tongue(member, socket, layer, at):
    # A routed loop's bounding box can straddle the exterior plane by 1e-12.
    # Locate the actual flush planar face and measure both seating and centring.
    flat = [
        f
        for f in member.Faces
        if f.BoundBox.ZLength < 1e-6
        and (f.CenterOfMass - at).Length < 1e-4
        and abs(f.CenterOfMass.z - at.z) < 1e-6
    ]
    need(len(flat) == 1, "Missing or displaced finger " + str(at))
    p = flat[0].CenterOfMass
    ac.finger(member, V(p.x, p.y, flat[0].BoundBox.Center.z), socket, layer)
    return p


def plate(before, now, module, layer):
    z, thickness = (1450, -12) if layer == "Upper" else (1350, 12)
    name = former(module, layer)
    old, prior_bores = ac.holes(before[name], z)
    new, bores = ac.holes(now[name], z)
    back = ac.holes(now[name], z + thickness)[0]
    expected = []
    for wire in old:
        c = wire.BoundBox.Center
        mid = V(c.x, c.y, z + thickness / 2)
        owners = [
            k
            for k, s in before.items()
            if k.startswith("Module_" + module + "Web")
            and s.BoundBox.isInside(mid)
            and s.isInside(mid, 1e-6, True)
        ]
        need(len(owners) == 1, "Ambiguous original slot " + str(mid))
        p = V(c.x, c.y, z)
        if owners[0] == web("C3B02"):
            need(abs(c.x - 2250) < 1e-5, "Old Web 02 centre")
            if abs(c.y - 607.77085) < 1e-4:
                p = V(2285, 638.960978 if z == 1450 else 628.960978, z)
            else:
                need(z == 1350 and abs(c.y - 380.935068) < 1e-4, "Old Web 02 tab")
                p.x += 35
        expected.append((p, wire, owners[0]))
    added = 0
    for num in RUNS[module][-1]:
        site = module + num
        if site in PITCH:
            continue
        added += 1
        if site == "C3B02" or (site == "C3A05" and z == 1450):
            continue
        tip = ac.tip(before[web(site)], site, z).CenterOfMass
        a, _, d = TARGETS[site][LAYERS.index(layer)]
        v = V(*INWARD[site], 0)
        if site == "C2B07":
            # Retain the 10 mm front tongue and use the adjacent 12 mm relief at the rear.
            q = ac.tip(before[web("C2B04")], "C2B04", z).CenterOfMass + V(0, -30, 0)
        else:
            q = tip + v * a
        expected.append((tip + v * d, ac.match(old, q, site), web(site)))
    need(len(expected) == len(new) == len(back), "Slot count " + name)
    for p, wire, key in expected:
        slot = ac.match(new, p, key)
        reverse = ac.match(back, p + V(0, 0, thickness), key)
        need(
            ac.profile(wire) == ac.profile(slot) == ac.profile(reverse),
            "Dogbone " + key + str(p),
        )
        _tongue(now[key], slot, layer, p)
    for hole in prior_bores:
        need(sum(math.dist(hole, h) < 1e-5 for h in bores) == 1, "Lost bore " + name)
    need(len(bores) == len(prior_bores) + added, "Seat count " + name)
    return {
        "source_slots": len(old),
        "through_slots": len(expected),
        "source_bores": len(prior_bores),
        "new_seats": added,
    }


def shoulder(site, layer, rail, tip, v, seat, rear):
    # The near cheeks, risers and the other branch of a crossing sometimes
    # replace one return. Keep 4 mm vertical blends at the exposed returns.
    # Stations are relative to the rear finger. C2B04 stops 6 mm early.
    returns = {
        "C1A06": (2, 2),
        "C2A10": (2, 2),
        "C2A08": (1, 0),
        "C3A05": (2, 0),
        "C1B03": (2, 2),
        "C1B09": (1, 1),
        "C2B04": (2, 2),
        "C2B07": (1, 0),
        "C3B02": (1, 0),
    }
    if site not in returns:
        return
    t = V(v.y, v.x, 0)
    if site in ("C1A06", "C2A10", "C2A08", "C3A05", "C3B02"):
        # Two strips of retained stock flanking the socket and screw.
        for offset in (-10, 10):
            for d in (seat, rear, rear + 5):
                p = tip + v * d + t * offset + V(0, 0, -6 if layer == "Upper" else 6)
                need(rail.isInside(p, 1e-6, False), "Narrow shoulder " + site + layer)
    expected = returns[site][LAYERS.index(layer)]
    if not expected:
        return
    depth = rear + (6 if site == "C2B04" and layer == "Upper" else 12)
    count = 0
    for f in rail.Faces:
        s = f.Surface
        if (
            not isinstance(s, Part.Cylinder)
            or abs(s.Radius - 4) > 1e-6
            or abs(s.Axis.z) < 0.999999
        ):
            continue
        d = v.dot(s.Center - tip)
        width = t.dot(s.Center - tip)
        if site == "C3A05":
            count += int(12 < d < 40 and abs(width + 16) < 1e-4)
        else:
            count += int(abs(d - depth) < 1e-4 and abs(width) < 12)
    need(count == expected, "R4 returns " + site + layer)


def joints(ref, doc, before, now):
    # The single authorised change of tip datum. The old reference stays closed.
    key = web("C3B02")
    need(abs(before[key].BoundBox.Center.x - 2250) < 1e-5, "Old grid")
    guide = Part.makeBox(12, 684.960978, 100, V(2279, 0, 1350))
    edges = ac.edge_check({**before, key: guide}, now)
    rows, plates = {}, {}
    for module in RUNS:
        for layer in LAYERS:
            plates[module + layer] = plate(before, now, module, layer)
    print("Through sockets and retained holes checked", flush=True)
    for site, targets in TARGETS.items():
        sh = now[web(site)]
        v = V(*INWARD[site], 0)
        for layer, (a, s, b) in zip(LAYERS, targets, strict=True):
            z = 1450 if layer == "Upper" else 1350
            rail = now[former(site[:3], layer)]
            tip = ac.tip(sh, site, z).CenterOfMass
            shoulder(site, layer, rail, tip, v, s, b)
            seat = ac.fixing(rail, sh, tip + v * s)
            slots = ac.holes(rail, z)[0]
            row = {
                "tip_mm": list(tip),
                "seat_mm": list(seat),
                "screw": v.dot(seat - tip),
                "fingers": [],
                "sockets": [],
                "setback": edges[site[:3] + layer]["inset_mm"][site[3:]],
            }
            for d in (a, b):
                if d is None:
                    continue
                wire = ac.match(slots, tip + v * d, site + layer)
                p = _tongue(sh, wire, layer, tip + v * d)
                row["fingers"].append(v.dot(p - tip))
                row["sockets"].append(v.dot(wire.BoundBox.Center - tip))
            rows[site + layer] = row
    return {
        "edges": edges,
        "plates": plates,
        "rows": rows,
        "crossings": check_cross.check(ref, doc),
        "single": c3b.check(ref, doc),
        "controls": controls(before, now),
    }


def controls(before, now):
    rejected = []

    def reject(label, reason, fn, *args):
        try:
            fn(*args)
        except ValueError as err:
            need(str(err).startswith(reason), "Wrong failure " + str(err))
            rejected.append(label)
        else:
            raise ValueError("Accepted damage " + label)

    member, rail = web("C1A06"), former("C1A", "Upper")
    p = ac.tip(before[member], "C1A06", 1450).CenterOfMass
    rear = p - V(36, 0, 0)
    slot = ac.match(ac.holes(now[rail], 1450)[0], rear, member)
    reject(
        "lost socket",
        "Missing socket",
        ac.match,
        ac.holes(before[rail], 1450)[0],
        rear,
        member,
    )
    reject(
        "lost pilot", "Bad pilot", ac.fixing, now[rail], before[member], p - V(23, 0, 0)
    )
    absent = now[member].cut(Part.makeBox(13, 14, 13, rear - V(6.5, 7, 12)))
    reject(
        "lost finger",
        "Missing or displaced finger",
        _tongue,
        absent,
        slot,
        "Upper",
        rear,
    )
    moved = now[member].copy()
    moved.translate(V(0.5, 0, 0))
    reject(
        "shifted finger",
        "Missing or displaced finger",
        _tongue,
        moved,
        slot,
        "Upper",
        rear,
    )
    rail = former("C1B", "Upper")
    notch = now[rail].cut(Part.makeBox(10, 6, 14, V(599, 2869, 1437)))
    reject("crossing notch", "Recess beside A", check_cross._return, notch)
    return rejected


def compare(a, b, name):
    # A FreeCAD save can set the OCCT Checked bit without changing any
    # geometry. Revalidate both shapes, and fall back to full Boolean comparison
    # for any other change in the BRep stream, including a single coordinate.
    need(a.isValid() and b.isValid(), "Invalid " + name)

    def stream(s):
        return s.exportBrepToString().replace("\n0101000\n", "\n0111000\n")

    if stream(a) != stream(b):
        native.compare(a, b, name)


def inventory(ref, doc, before, now):
    need(
        before.keys() == now.keys() and len(now) == 341 and "DoorSweep" in now,
        "Assembly bodies",
    )
    need(
        {o.Name for o in doc.Objects} == {o.Name for o in ref.Objects}, "Part inventory"
    )
    guides = groups = parts = 0
    for obj in doc.Objects:
        k = obj.Name
        old = ref.getObject(k)
        need(obj.TypeId == old.TypeId and obj.Label == old.Label, "Object " + k)
        if hasattr(old, "Group"):
            groups += 1
            need(
                [o.Name for o in old.Group] == [o.Name for o in obj.Group], "Group " + k
            )
        if old.TypeId != "Part::Feature":
            continue
        parts += 1
        guides += int(obj.Role == "Reference")
        need(
            old.Role == obj.Role
            and old.getGlobalPlacement().isSame(obj.getGlobalPlacement(), 1e-7),
            "Role or location " + k,
        )
        if k in AFFECTED:
            # Transferring the rear joint removes and restores the same volume.
            # Require both changes independently. A net volume test would miss this.
            if k == "Module_C3BPerimeter03_1":
                restored = abs(now[k].cut(before[k]).Volume)
                removed = abs(before[k].cut(now[k]).Volume)
                need(
                    restored > 90 and removed > 90 and abs(restored - removed) < EPS,
                    "Rear joint transfer",
                )
            else:
                need(abs(before[k].Volume - now[k].Volume) > EPS, "Unchanged " + k)
            need(
                k in now and obj.Shape.isValid() and len(obj.Shape.Solids) == 1,
                "Invalid or unchanged " + k,
            )
        else:
            compare(old.Shape, obj.Shape, k)
    need(
        (parts, guides, groups, len(AFFECTED)) == (376, 35, 63, 24)
        and AFFECTED <= now.keys(),
        "Incomplete assembly",
    )
    return {
        "objects": len(doc.Objects),
        "physical": len(now) - 1,
        "guides": guides,
        "groups": groups,
        "unchanged_physical": len(now) - 1 - len(AFFECTED),
        "changed": sorted(AFFECTED),
    }


def regenerate(doc):
    from web07.build import build

    target = Path.cwd() / "Rebuilt.FCStd"
    build(target)
    # A fresh, closed document. The GUI file must contain the same physical
    # parts and reference geometry as the new build, including every locator.
    rebuilt = native.solve(target, 651)
    count = 0
    for o in doc.Objects:
        other = rebuilt.getObject(o.Name)
        need(
            other and o.TypeId == other.TypeId and o.Label == other.Label,
            "Rebuild inventory " + o.Name,
        )
        if o.TypeId == "Part::Feature":
            compare(other.Shape, o.Shape, "regenerated " + o.Name)
            count += 1
    need(count == 376, "Incomplete rebuild")
    App.closeDocument(rebuilt.Name)
    return {"shapes": count, "objects": 651, "regeneration": "PASS"}


def interfaces(doc, before, now):
    # Only the web carrying these two bores moved. Route centre lines stay
    # fixed. Translate the parent gauges, never the candidate under test.
    guide = before[web("C3B02")].copy()
    guide.translate(V(35, 0, 0))
    return {
        "support": ac.support(doc),
        "collar_pilots": ac.mouths(doc),
        "openings": native.wiring({**before, web("C3B02"): guide}, now),
        "routes": len(ac.routes()),
    }


def run(task, commit, nonce):
    from web07 import access
    from web07.limits import CANDIDATE, MODEL

    need(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1",
        "Wrong CAD runtime",
    )
    doc = opened(MODEL, CANDIDATE, 651)
    if task == "rebuild":
        result = regenerate(doc)
    else:
        ref = opened(SOURCE, PARENT, 651)
        before, now = native.solids(ref), native.solids(doc)
        workers = {
            "inventory": lambda: inventory(ref, doc, before, now),
            "access": lambda: access.check(before, now),
            "joints": lambda: joints(ref, doc, before, now),
            "interfaces": lambda: interfaces(doc, before, now),
            "clearance": lambda: clearance(before, now),
        }
        result = workers[task]()
        App.closeDocument(ref.Name)
    App.closeDocument(doc.Name)
    record = {
        "task": task,
        "commit": commit,
        "run": nonce,
        "model": CANDIDATE,
        "parent": PARENT,
        "freecad": ".".join(App.Version()[:3]),
        "occt": Part.OCC_VERSION,
        "recomputation": "PASS",
        "status": "PASS",
        "manufacturing": "BLOCKED",
        "result": result,
    }
    with Path(task + ".json").open("x") as stream:
        json.dump(record, stream, indent=2, allow_nan=False)
    print(task, "PASS", flush=True)


if __name__ == "__main__":
    run(*sys.argv[1:])
