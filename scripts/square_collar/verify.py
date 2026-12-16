"""Reopen the approved parent and item 4, including every saved shape and placement."""

import json
import math
import sys
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from zipfile import ZipFile

import FreeCAD as App
import Part
from curves import accept_native as ac
from curves.accept import INWARD, RUNS, former, web
from flush.check import opened
from parallel_web import spacing
from r13 import interfaces
from r15 import native
from square_collar import criteria as spec
from web07 import verify as previous
from web07.limits import LAYERS, ROOT, TARGETS, need

V, EPS = App.Vector, native.EPS


def structure(old, new):
    groups = guides = shapes = 0
    need(
        {o.Name for o in old.Objects} - spec.REMOVED == {o.Name for o in new.Objects},
        "Inventory",
    )
    for obj in new.Objects:
        name = obj.Name
        ref = old.getObject(name)
        need(obj.TypeId == ref.TypeId, "Changed type " + name)
        if hasattr(obj, "Group"):
            groups += 1
            need(
                [c.Name for c in obj.Group]
                == [c.Name for c in ref.Group if c.Name not in spec.REMOVED],
                "Group " + name,
            )
        if name in spec.PARTS and "Collar" in name:
            need(
                obj.Role == "Square collar"
                and obj.Label == "Square collar " + name[7:9] + "-" + name[-2:],
                "Role " + name,
            )
        else:
            need(
                obj.Label == ref.Label
                and getattr(obj, "Role", None) == getattr(ref, "Role", None),
                "Changed label " + name,
            )
        if obj.TypeId != "Part::Feature":
            continue
        guides += int(obj.Role == "Reference")
        shapes += 1
        need(
            getattr(ref, "SourcePart", None) == getattr(obj, "SourcePart", None)
            and obj.Visibility == ref.Visibility,
            "Part identity " + name,
        )
        allowed = ref.getGlobalPlacement()
        if name in spec.LEGS:
            delta = V(-2.9, 14.9 * spec.SITES[name[7:10]][-1], 0)
            allowed.Base = allowed.Base + delta
            moved = ref.Shape.copy()
            moved.translate(delta)
            previous.compare(moved, obj.Shape, name)
        need(obj.getGlobalPlacement().isSame(allowed, 1e-7), "Placement " + name)
        if name not in spec.PARTS:
            previous.compare(ref.Shape, obj.Shape, name)
        else:
            need(
                obj.Shape.isValid() and len(obj.Shape.Solids) == 1,
                "Invalid stock " + name,
            )
    return {
        "groups": groups,
        "guides": guides,
        "objects": len(new.Objects),
        "shapes": shapes,
        "unchanged": shapes - len(spec.PARTS),
        "changed": sorted(spec.PARTS),
        "retired": sorted(spec.REMOVED),
    }


def rebuild(doc):
    from square_collar.export import build

    target = Path.cwd() / "Rebuilt.FCStd"
    build(target)
    check = native.solve(target, 647)
    try:
        need(
            {o.Name for o in check.Objects} == {o.Name for o in doc.Objects},
            "Rebuild inventory",
        )
        count = 0
        for o in check.Objects:
            saved = doc.getObject(o.Name)
            need(
                saved.TypeId == o.TypeId and o.Label == saved.Label,
                "Rebuilt object " + o.Name,
            )
            if hasattr(o, "Group"):
                need(
                    [x.Name for x in o.Group] == [x.Name for x in saved.Group],
                    "Rebuilt group " + o.Name,
                )
            if o.TypeId == "Part::Feature":
                need(
                    saved.Role == o.Role
                    and o.getGlobalPlacement().isSame(saved.getGlobalPlacement(), 1e-7),
                    "Rebuilt identity " + o.Name,
                )
                previous.compare(o.Shape, saved.Shape, o.Name)
                count += 1
        return {"objects": len(check.Objects), "shapes": count, "regeneration": "PASS"}
    finally:
        App.closeDocument(check.Name)


def clearance(old, now):
    need(
        len(old) == 341 and len(now) == 337 and now.keys() == old.keys() - spec.REMOVED,
        "Physical inventory",
    )
    count = direct = 0
    contacts = {}
    door = {}
    boxes = {k: s.BoundBox for k, s in now.items()}
    for a, b in combinations(sorted(now), 2):
        changed = a in spec.PARTS or b in spec.PARTS
        sweep = "DoorSweep" in (a, b)
        if not (sweep or changed):
            continue
        count += int(changed)
        if not boxes[a].intersect(boxes[b]):
            continue
        direct += int(changed)
        common = now[a].common(now[b])
        v = abs(common.Volume)
        if v < EPS:
            continue
        prior = native.volume(old[a], old[b])
        need(prior >= EPS and v <= prior + EPS, f"Interference {a} {b} {prior} {v}")
        if sweep:
            need(len(common.Solids) == 1 and abs(prior - v) < EPS, "Door swing")
            door[b if a == "DoorSweep" else a] = v
        else:
            contacts[a + " / " + b] = [prior, v]
    return {
        "pairs": count,
        "direct": direct,
        "door": door,
        "inherited": contacts,
        "new": 0,
    }


def support(doc, before, now):
    archive = (
        ROOT
        / "sources/R12/assembly-review/Maryport_R12_Closed_Perimeters_Review_Pack.zip"
    )
    with ZipFile(archive) as src:
        raw = src.read(
            "Verification/Maryport_R12_Closed_Perimeters_Fixing_Manifest.json"
        )
    need(
        sha256(raw).hexdigest()
        == "4713c3872ac8f669edc9c033320f4295d76dc9c1b8d368486ac4179375cf027f",
        "Collar source",
    )
    pilots = interfaces.pilots(json.loads(raw)["joints"])
    keep = [p for p in pilots if p["joint_id"] not in spec.PILOTS]
    readings = interfaces.entries(doc, keep)
    need(
        len(pilots) == 126
        and len(keep) == len(readings) == 114
        and all(0 <= v <= 1e-7 for v in readings.values()),
        "Pilot inventory",
    )
    # R14 superseded the R13 single exit. Drive all 23 current routes below.
    return {
        "bearing": ac.support(doc),
        "retained": len(readings),
        "retired": sorted(spec.PILOTS),
        "openings": native.wiring(before, now),
        "routes": len(ac.routes()),
    }


def joints(before, now):
    # The parent already has all approved web changes. Match every stock
    # opening on both sides to its original profile and the actual tongue.
    edges = ac.edge_check(before, now)
    counts = {}
    for m in RUNS:
        for layer in LAYERS:
            key = former(m, layer)
            z, t = (1450, -12) if layer == "Upper" else (1350, 12)
            prior, old_seats = ac.holes(before[key], z)
            slots, seats = ac.holes(now[key], z)
            back = ac.holes(now[key], z + t)[0]
            need(
                len(prior) == len(slots) == len(back) and len(seats) == len(old_seats),
                "Slot count " + key,
            )
            for row in old_seats:
                need(
                    sum(math.dist(row, r) < EPS for r in seats) == 1,
                    "Moved seat " + key,
                )
            for ref in prior:
                p = ref.BoundBox.Center
                mid = p + V(0, 0, t / 2)
                owners = [
                    name
                    for name, s in now.items()
                    if name.startswith("Module_" + m + "Web")
                    and s.BoundBox.isInside(mid)
                    and s.isInside(mid, 1e-6, True)
                ]
                need(len(owners) == 1, "Owner " + key)
                slot = ac.match(slots, p, key)
                other = ac.match(back, p + V(0, 0, t), key)
                need(
                    ac.profile(ref) == ac.profile(slot) == ac.profile(other),
                    "Socket relief " + key,
                )
                previous._tongue(now[owners[0]], slot, layer, p)
            counts[m + layer] = len(slots)
    rows = {}
    for site, targets in TARGETS.items():
        w = now[web(site)]
        inward = V(*INWARD[site], 0)
        for layer, (a, s, b) in zip(LAYERS, targets, strict=True):
            z = 1450 if layer == "Upper" else 1350
            rail = now[former(site[:3], layer)]
            p = ac.tip(w, site, z).CenterOfMass
            seat = ac.fixing(rail, w, p + inward * s)
            row = {
                "seat": list(seat),
                "screw": inward.dot(seat - p),
                "setback": edges[site[:3] + layer]["inset_mm"][site[3:]],
                "sockets": [],
                "fingers": [],
            }
            for d in (a, b):
                if d is None:
                    continue
                at = p + inward * d
                slot = ac.match(ac.holes(rail, z)[0], at, site)
                finger = previous._tongue(w, slot, layer, at)
                row["fingers"].append(inward.dot(finger - p))
                row["sockets"].append(inward.dot(slot.BoundBox.Center - p))
            rows[site + layer] = row
    return {"counts": counts, "edges": edges, "stations": rows}


def process(task):
    from square_collar.criteria import CANDIDATE, MODEL, PARENT, SOURCE

    need(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1",
        "Native runtime",
    )
    doc = opened(MODEL, CANDIDATE, 647)
    if task == "rebuild":
        return rebuild(doc)
    if task == "spacing":
        return spacing.check(doc)
    parent = opened(SOURCE, PARENT, 651)
    if task == "inventory":
        return structure(parent, doc)
    before, now = native.solids(parent), native.solids(doc)
    if task == "access":
        from square_collar.access import check

        return check(before, now)
    if task == "corners":
        from square_collar.gauges import check

        return check(before, now)
    return {
        "joints": lambda: joints(before, now),
        "clearance": lambda: clearance(before, now),
        "interfaces": lambda: support(doc, before, now),
    }[task]()


def main(task, commit, nonce):
    result = process(task)
    for doc in list(App.listDocuments()):
        App.closeDocument(doc)
    from run_square_collar import identity

    with Path(task + ".json").open("x") as stream:
        json.dump(
            {**identity(task, commit, nonce), "result": result},
            stream,
            indent=2,
            allow_nan=False,
        )


if __name__ == "__main__":
    main(*sys.argv[1:])
