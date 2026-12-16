"""Check saved item 6 against the locked item 5 assembly using native solids.

Run under FreeCAD Python in the repository root
    python -B check_retained.py CANDIDATE.FCStd FRESH.json [JOBS]

Independent profile and tip-clearance checks define the new outer limits.
This check protects all existing material, openings, shoulders and hardware.
"""

import itertools
import json
import multiprocessing
import sys
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path

import FreeCAD as App
import Part

SOURCE = Path("sources/SquareCheeks/Curves_Assembly.FCStd")
LOCK = "5fd59039647bd435d3f07a5d34e55961eabe568fdfb7046be385094a5f4c793d"
WEB = {
    "C1A": (6, 7, 8),
    "C1B": (3, 9),
    "C2A": (8, 9, 10),
    "C2B": (3, 4, 7),
    "S1": (2, 3),
}
RIM = {"C1A": 15, "C1B": 6, "C2A": 11, "C2B": 10, "S1": 5}
V = App.Vector
EPS = 1e-5


def need(ok, why):
    if not ok:
        raise ValueError(why)


def names():
    for site, numbers in WEB.items():
        prefix = ("Frame_" if site == "S1" else "Module_") + site
        for layer in ("Upper", "Lower"):
            yield prefix + layer + "Former", site
        for n in numbers:
            yield prefix + f"Web{n:02d}" + ("" if site == "S1" else "_1"), site


def protected(s, site, z):
    # Make an unperforated shield behind the original western edge. Close the
    # ends at the old straight lands and S1 bevels, including the seam stops.
    top = max(
        (
            f
            for f in s.Faces
            if abs(f.BoundBox.ZMin - z) < EPS and abs(f.BoundBox.ZMax - z) < EPS
        ),
        key=lambda f: f.Area,
    )
    rim = [
        e
        for e in top.OuterWire.Edges
        if e.Length > 3.3 and isinstance(e.Curve, (Part.Circle, Part.BezierCurve))
    ]
    chains = Part.sortEdges(rim)
    need(len(rim) == RIM[site] and len(chains) == 1, site + " item 5 perimeter")
    verts = Part.Wire(chains[0]).OrderedVertexes
    north, south = sorted((verts[0].Point, verts[-1].Point), key=lambda p: -p.y)
    if site == "C1B":
        path = [(1500, north.y), (1500, 3500), (-1, 3500), (-1, south.y)]
    elif site == "C2B":
        path = [(-1, north.y), (-1, -1), (1500, -1), (1500, south.y)]
    else:
        # Coordinates of the two item 5 seam-panel tips on the bevels.
        upper = (503.12807310928457, 2005)
        lower = (503.1280447166087, 1335)
        north_end, south_end = {
            "C1A": ((north.x, north.y + 12), upper),
            "S1": (upper, lower),
            "C2A": (lower, (south.x, south.y - 12)),
        }[site]
        path = [north_end, (-1, north_end[1]), (-1, south_end[1]), south_end]
    pts = [north] + [V(x, y, z) for x, y in path] + [south]
    chain = Part.sortEdges(
        rim + [Part.makeLine(a, b) for a, b in itertools.pairwise(pts)]
    )
    need(len(chain) == 1, site + " shield closure")
    guard = Part.Face(Part.Wire(chain[0])).extrude(V(0, 0, -12))
    need(guard.isValid() and len(guard.Solids) == 1, site + " invalid shield")
    return guard


def added(a, b, name):
    # Take solid members, since generalFuse on compounds can drop provenance.
    union, (old, new) = a.Solids[0].generalFuse([b.Solids[0]])
    need(
        len(old) == 1
        and len(new) == 2
        and len(union.Solids) == 2
        and sum(s.isSame(old[0]) for s in new) == 1,
        name + " lost or disconnected stock",
    )
    extra = next(s for s in new if not s.isSame(old[0]))
    need(extra.isValid() and extra.Volume > EPS, name + " no valid addition")
    return extra


def check_shield(name, extra, guard, z):
    need(
        all(z - 12 - EPS <= v.Point.z <= z + EPS for v in extra.Vertexes),
        name + " layer",
    )
    intrusion = guard.common(extra)
    need(
        not intrusion.Solids, name + " filled protected stock " + str(intrusion.Volume)
    )


def former(name, site, a, b):
    z = 1450 if "Upper" in name else 1362
    guard = protected(a, site, z)
    extra = added(a, b, name)
    check_shield(name, extra, guard, z)
    # Volume integrals on separate curved solids can differ slightly.
    # Record the residual. Acceptance uses the actual split and common
    # solids above, so stock loss cannot cancel an unrelated addition.
    return {
        "added_mm3": extra.Volume,
        "old_only_solids": 0,
        "inside_shield_solids": 0,
        "volume_residual_mm3": b.Volume - a.Volume - extra.Volume,
    }


def web(name, a, b):
    u, v = a.BoundBox, b.BoundBox
    if name == "Module_C1BWeb03_1":
        length = u.YMin - v.YMin
        dims = (12, length, 76, V(u.XMin, v.YMin, 1362))
    elif name in ("Module_C2BWeb03_1", "Module_C2BWeb04_1"):
        length = v.YMax - u.YMax
        dims = (12, length, 76, V(u.XMin, u.YMax, 1362))
    else:
        length = v.XMax - u.XMax
        dims = (length, 12, 76, V(u.XMax, u.YMin, 1362))
    need(length > EPS, name + " missing extension")
    extra = added(a, b, name)
    box = Part.makeBox(*dims)
    need(
        abs(extra.Volume - box.Volume) < EPS
        and not extra.cut(box).Solids
        and not box.cut(extra).Solids,
        name + " tip differs from 12 x 76 mm",
    )
    return {"added_mm3": extra.Volume, "old_only_solids": 0, "extension_mm": length}


def openings(s):
    # Complement the solid difference with an independent inventory of
    # inner boundaries on planar faces. Count both mouths of through holes.
    result = Counter()
    for f in s.Faces:
        if not isinstance(f.Surface, Part.Plane) or len(f.Wires) < 2:
            continue
        outer = f.OuterWire
        for w in f.Wires:
            if not w.isSame(outer):
                b = w.BoundBox
                coords = (
                    w.Length,
                    *w.CenterOfMass,
                    b.XMin,
                    b.YMin,
                    b.ZMin,
                    b.XMax,
                    b.YMax,
                    b.ZMax,
                )
                result[(len(w.Edges), *(round(v, 5) for v in coords))] += 1
    return result


def compare_openings(name, a, b):
    expected = openings(a)
    need(expected and expected == openings(b), name + " changed openings")
    return sum(expected.values())


def reject(fn, message):
    try:
        fn()
    except ValueError as e:
        if message in str(e):
            return str(e)
        raise
    raise AssertionError("Undetected damage " + message)


def controls(older, newer):
    name = "Module_C1AWeb08_1"
    a, b = older.getObject(name).Shape, newer.getObject(name).Shape
    p = a.BoundBox
    removed = b.cut(Part.makeBox(2, 2, 2, V(p.XMax - 2, p.YMin + 5, 1390)))
    bump = b.fuse(Part.makeBox(2, 2, 1, V(p.XMax + 1, p.YMin + 5, 1438)))
    # Enlarge the first 30 mm wiring bore to 32 mm on the scratch web.
    oversize = b.cut(Part.makeCylinder(16, 12, V(170, p.YMin, 1400), V(0, 1, 0)))
    need(
        all(x.isValid() and len(x.Solids) == 1 for x in (removed, bump, oversize)),
        "Malformed scratch solids",
    )
    s = older.getObject("Frame_S1UpperFormer").Shape
    g = protected(s, "S1", 1450)
    # Place material in one of the parent openings.
    face = max(s.Faces, key=lambda f: f.Area)
    holes = [w for w in face.Wires if not w.isSame(face.OuterWire)]
    center = Part.Face(max(holes, key=lambda w: w.Length)).CenterOfMass
    plug = Part.makeCylinder(0.5, 12, V(center.x, center.y, 1438))
    need(not plug.common(s).Solids, "Control must be in an opening")
    return [
        reject(lambda: web(name, a, a), "missing extension"),
        reject(lambda: compare_openings(name, a, oversize), "changed openings"),
        reject(lambda: web(name, a, removed), "lost or disconnected"),
        reject(lambda: web(name, a, bump), "tip differs"),
        reject(
            lambda: check_shield("S1 filled socket", plug, g, 1450), "filled protected"
        ),
    ]


def worker(task):
    name, site, before, after = task
    a, b = Part.Shape(), Part.Shape()
    a.importBrepFromString(before)
    b.importBrepFromString(after)
    need(len(a.Solids) == len(b.Solids) == 1, name + " changed solid count")
    count = compare_openings(name, a, b)
    result = former(name, site, a, b) if name.endswith("Former") else web(name, a, b)
    result["retained_planar_inner_wires"] = count
    return result


def digest(s):
    return sha256(s.exportBrepToString().encode()).digest()


def open_native(data, p):
    p.write_bytes(data)
    doc = App.openDocument(str(p))
    before = {
        o.Name: digest(o.Shape) for o in doc.Objects if o.TypeId == "Part::Feature"
    }
    doc.recompute()
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from carry.register import frame_counts

    object_count, shape_count = frame_counts(doc)
    need(
        len(doc.Objects) == object_count and all("Invalid" not in o.State for o in doc.Objects),
        "Solve",
    )
    need(
        len(before) == shape_count
        and all(digest(doc.getObject(n).Shape) == v for n, v in before.items()),
        "Changed on recompute",
    )
    return doc, before


def check(prev, doc, keys):
    need({o.Name for o in prev.Objects} == {o.Name for o in doc.Objects}, "Inventory")
    for o in doc.Objects:
        p = prev.getObject(o.Name)
        need(
            (o.TypeId, o.Label, getattr(o, "Role", None))
            == (p.TypeId, p.Label, getattr(p, "Role", None)),
            o.Name + " identity",
        )
        if hasattr(o, "Group"):
            need(
                [c.Name for c in o.Group] == [c.Name for c in p.Group],
                o.Name + " members",
            )
        if o.Name in keys:
            need(
                o.Visibility
                and o.getGlobalPlacement().isSame(p.getGlobalPlacement(), 1e-7),
                o.Name + " placement or visibility",
            )
            need(not o.Shape.isNull() and o.Shape.isValid(), o.Name + " geometry")


def main(target, output, jobs=3):
    path = Path(output)
    need(not path.exists(), "Use a fresh report")
    old = SOURCE.read_bytes()
    candidate = Path(target).read_bytes()
    need(sha256(old).hexdigest() == LOCK, "Wrong item 5 source")
    need(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1",
        "Toolchain",
    )
    data = {
        "source_sha256": LOCK,
        "candidate_sha256": sha256(candidate).hexdigest(),
        "freecad": App.Version()[:3],
        "occ": Part.OCC_VERSION,
        "checker_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    with tempfile.TemporaryDirectory() as tmp:
        prev, before = open_native(old, Path(tmp) / "item5.FCStd")
        doc, after = open_native(candidate, Path(tmp) / "item6.FCStd")
        changes = dict(names())
        need(
            before.keys() == after.keys()
            and {k for k in before if before[k] != after[k]} == changes.keys(),
            "Expected only the 10 former and 13 web changes",
        )
        tasks = [
            (
                name,
                site,
                prev.getObject(name).Shape.exportBrepToString(),
                doc.getObject(name).Shape.exportBrepToString(),
            )
            for name, site in changes.items()
        ]
        tasks.sort(key=lambda t: -len(t[2]))
        with ProcessPoolExecutor(
            max_workers=int(jobs), mp_context=multiprocessing.get_context("spawn")
        ) as pool:
            results = {t[0]: pool.submit(worker, t) for t in tasks}
            data["defects_rejected"] = controls(prev, doc)
            check(prev, doc, before)
            data.update(
                objects=len(doc.Objects),
                valid_recomputed_features=len(after),
                unchanged_features=len(before) - len(changes),
            )
            data["parts"] = {k: v.result() for k, v in results.items()}
            data["retained_planar_inner_wires"] = sum(
                v["retained_planar_inner_wires"] for v in data["parts"].values()
            )
        App.closeDocument(doc.Name)
        App.closeDocument(prev.Name)
    with path.open("x") as handle:
        json.dump(dict(data, status="PASS"), handle, indent=2, sort_keys=True)
        handle.write("\n")
    print("PASS", len(data["parts"]), "retained bodies", data["candidate_sha256"])


if __name__ == "__main__":
    main(*sys.argv[1:])
