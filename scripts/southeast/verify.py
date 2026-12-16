"""Audit saved and recomputed C3 additions against owner-approved square ends.

Run with FreeCAD Python and scripts on PYTHONPATH
    python -B scripts/southeast/verify.py MODEL.FCStd FRESH.json
"""

import json
import multiprocessing
import sys
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

import FreeCAD as App
import Part
from western import check_retained as audit

# Reuse the reviewed area quadrature. Its sibling imports are relative to western/.
sys.path.insert(0, str(Path(audit.__file__).parent))
from western import check_integrals

SOURCE = Path("sources/ApprovedEnds/Curves_Assembly.FCStd")
LOCK = "4d59a0944dfc6fe31a089710643c54b7dd0bff0afe844d1311431f026f29e58b"
# Approved C3 drawing, in assembly coordinates. The station is at the end of
# the full 12 x 76 mm web body. No transverse displacement is permitted.
TIPS = {
    "Module_C3AWeb01_1": (1, 458.541213702852),
    "Module_C3AWeb05_1": (0, 2097.9028592017225),
    "Module_C3BWeb02_1": (1, 692.7723721399049),
    "Module_C3BWeb06_1": (0, 2296.866331402386),
}
FORMERS = {
    f"Module_C3{side}{layer}Former": z
    for side in "AB"
    for layer, z in (("Upper", 1438), ("Lower", 1350))
}
EPS = 1e-5
V = App.Vector
need = audit.need


def pilots(shape):
    """Include both blind and through pilot surfaces, even inside open slots."""
    result = Counter()
    for face in shape.Faces:
        s = face.Surface
        if isinstance(s, Part.Cylinder) and s.Radius <= 2:
            b = face.BoundBox
            result[
                tuple(
                    round(v, 5)
                    for v in (
                        s.Radius,
                        face.Area,
                        *face.CenterOfMass,
                        b.XMin,
                        b.YMin,
                        b.ZMin,
                        b.XMax,
                        b.YMax,
                        b.ZMax,
                    )
                )
            ] += 1
    return result


def web(name, a, b):
    axis, end = TIPS[name]
    p = a.BoundBox
    if axis:
        length = end - p.YMax
        expected = Part.makeBox(12, length, 76, V(p.XMin, p.YMax, 1362))
        actual = b.BoundBox.YMax
    else:
        length = p.XMin - end
        expected = Part.makeBox(length, 12, 76, V(end, p.YMin, 1362))
        actual = b.BoundBox.XMin
    need(length > EPS and abs(end - actual) < EPS, name + " missing or shifted tip")
    extra = audit.added(a, b, name)
    need(
        abs(extra.Volume - expected.Volume) < EPS
        and not extra.cut(expected).Solids
        and not expected.cut(extra).Solids,
        name + " tip differs from full-width extension",
    )
    return {"added_mm3": extra.Volume, "extension_mm": length, "end_mm": actual}


def edge_key(edge):
    """Orientation-independent signature of each end, midpoint and length."""
    a, b = edge.ParameterRange
    points = sorted(
        tuple(round(v, 5) for v in edge.valueAt(t)) for t in (a, (a + b) / 2, b)
    )
    return type(edge.Curve).__name__, round(edge.Length, 5), tuple(points)


def outline(s, z):
    face = max(
        (
            f
            for f in s.Faces
            if abs(f.BoundBox.ZMin - z) < EPS and abs(f.BoundBox.ZMax - z) < EPS
        ),
        key=lambda f: f.Area,
    )
    return Counter(edge_key(e) for e in face.OuterWire.Edges)


def band(name, a, b, extra):
    """Only the two rim paths and their common seam can bound the difference.

    A change to a rear seat or notch would introduce another cap edge.
    Verify each level independently and require straight 12 mm generators.
    """
    z = FORMERS[name]
    count = 10 if "C3A" in name else 9
    need(
        len(extra.Faces) == count + 2
        and len(extra.Edges) == 3 * count
        and all(len(f.Wires) == 1 for f in extra.Faces),
        name + " band topology",
    )
    vertical = [e for e in extra.Edges if e.BoundBox.ZLength > EPS]
    need(
        len(vertical) == count
        and all(
            isinstance(e.Curve, Part.Line)
            and abs(e.Length - 12) < EPS
            and abs(e.BoundBox.ZMin - z) < EPS
            and abs(e.BoundBox.ZMax - z - 12) < EPS
            for e in vertical
        ),
        name + " added thickness",
    )
    for level in (z, z + 12):
        parent, candidate = outline(a, level), outline(b, level)
        old, new = parent - candidate, candidate - parent
        need(
            sum(old.values()) == count - 3
            and sum(new.values()) == 3
            and outline(extra, level) == old + new,
            name + " retained perimeter",
        )
        need(
            Counter(k[0] for k in old.elements())
            == Counter({"Circle": 6, "Line": count - 9})
            and Counter(k[0] for k in new.elements())
            == Counter({"Circle": 1, "Line": 1, "BezierCurve": 1}),
            name + " rim limits",
        )
    need(extra.BoundBox.YMin > 440, name + " rear seat or opening changed")


def inspect(name, before, after):
    a, b = Part.Shape(), Part.Shape()
    a.importBrepFromString(before)
    b.importBrepFromString(after)
    need(len(a.Solids) == len(b.Solids) == 1, name + " solid inventory")
    wires = audit.compare_openings(name, a, b)
    expected = pilots(a)
    need(expected and expected == pilots(b), name + " changed pilot surfaces")
    if name in FORMERS:
        extra = audit.added(a, b, name)
        band(name, a, b, extra)
        # Integrate each outer wire independently of whole-solid volume rounding.
        errors = []
        for z in (FORMERS[name], FORMERS[name] + 12):
            area = check_integrals.area(b, z) - check_integrals.area(a, z)
            errors.append(area * 12 - extra.Volume)
        need(max(map(abs, errors)) < EPS, name + " profile volume")
        row = {
            "added_mm3": extra.Volume,
            "integrated_profile_residual_mm3": errors,
            "whole_solid_volume_residual_mm3": b.Volume - a.Volume - extra.Volume,
        }
    else:
        row = web(name, a, b)
    row.update(
        retained_planar_inner_wires=wires,
        retained_small_cylinders=sum(expected.values()),
        old_only_solids=0,
    )
    return row


def controls(old, new):
    name = "Module_C3AWeb01_1"
    a, b = [d.getObject(name).Shape for d in (old, new)]
    # Scratch faults in retained body, the added end and a blind pilot.
    loss = b.cut(Part.makeBox(2, 2, 2, V(1994, 441, 1399)))
    bump = b.fuse(Part.makeBox(2, 2, 1, V(1999, 452, 1438)))
    bore = b.cut(Part.makeCylinder(1.5, 8, V(2000, 414.86871238686, 1362)))
    need(
        all(x.isValid() and len(x.Solids) == 1 for x in (loss, bump, bore)),
        "Scratch defects must be valid solids",
    )
    return [
        audit.reject(lambda: web(name, a, a), "missing or shifted tip"),
        audit.reject(lambda: web(name, a, loss), "lost or disconnected"),
        audit.reject(lambda: web(name, a, bump), "tip differs"),
        audit.reject(lambda: audit.compare_openings(name, a, bore), "changed openings"),
    ]


def main(target, out):
    need(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1", "Runtime"
    )
    parent, candidate = SOURCE.read_bytes(), target.read_bytes()
    need(sha256(parent).hexdigest() == LOCK and not out.exists(), "Reference or report")
    scope = FORMERS.keys() | TIPS.keys()
    with ZipFile(SOURCE) as base, ZipFile(target) as trial:
        need(trial.namelist() == base.namelist() and trial.testzip() is None, "Archive")
        files = [f for f in base.namelist() if f.endswith(".brp")]
        need(
            len(files) == 372
            and sum(base.read(f) != trial.read(f) for f in files) == 8,
            "Unchanged BRep records",
        )
        need(
            base.read("GuiDocument.xml") == trial.read("GuiDocument.xml"), "Saved views"
        )
    data = {
        "source_sha256": LOCK,
        "candidate_sha256": sha256(candidate).hexdigest(),
        "checker_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "retained_checker_sha256": sha256(
            Path(audit.__file__).read_bytes()
        ).hexdigest(),
        "area_checker_sha256": sha256(
            Path(check_integrals.__file__).read_bytes()
        ).hexdigest(),
        "freecad": App.Version()[:3],
        "occ": Part.OCC_VERSION,
    }
    with tempfile.TemporaryDirectory() as tmp:
        old, before = audit.open_native(parent, Path(tmp) / "Approved.FCStd")
        new, after = audit.open_native(candidate, Path(tmp) / "Southeast.FCStd")
        try:
            need(
                before.keys() == after.keys()
                and {k for k in before if before[k] != after[k]} == scope,
                "Only four C3 formers and four web ends can change",
            )
            with ProcessPoolExecutor(
                max_workers=4, mp_context=multiprocessing.get_context("spawn")
            ) as pool:
                jobs = {
                    k: pool.submit(
                        inspect,
                        k,
                        *(
                            d.getObject(k).Shape.exportBrepToString()
                            for d in (old, new)
                        ),
                    )
                    for k in (*FORMERS, *TIPS)
                }
                audit.check(old, new, before)
                data["defects_rejected"] = controls(old, new)
                data["parts"] = {k: job.result() for k, job in jobs.items()}
            data.update(
                objects=len(new.Objects),
                valid_recomputed_features=len(after),
                unchanged_features=len(before) - len(scope),
                retained_planar_inner_wires=sum(
                    r["retained_planar_inner_wires"] for r in data["parts"].values()
                ),
            )
        finally:
            for doc in (new, old):
                App.closeDocument(doc.Name)
    need(
        SOURCE.read_bytes() == parent and target.read_bytes() == candidate,
        "Revision drift",
    )
    data["status"] = "PASS"
    with out.open("x") as f:
        json.dump(data, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")
    print("PASS", len(scope), "retained bodies", data["candidate_sha256"])


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
