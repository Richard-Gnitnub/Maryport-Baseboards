"""Isolated FreeCAD 1.0.0 worker for one corner-former sheet."""

import json
import math
import os
import shutil
import sys
from pathlib import Path

import FreeCAD as App
import Part
from Path.Op import Custom

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), os.environ["S1_WHEEL"]]
import shapely as sh
from curves import former_drill as drill
from curves import former_profile as profile
from curves import former_slots as slots
from curves.source import MODEL, SHA
from r13.profile_checks import RADIUS, same_brep
from r14.plan import digest, require
from s1 import rough_native as native
from s1 import sheet
from verify_profile_controls import reference_archive, tab_schedules

V = App.Vector
OUT = native.OUT


def assembly(blank):
    local = Path.cwd() / MODEL.name
    shutil.copyfile(MODEL, local)
    require(digest(local) == SHA, "Changed corner candidate")
    doc = App.openDocument(str(local))
    try:
        doc.recompute()
        models = {}
        for part in slots.parts(blank):
            data = slots.frames()[part]
            shape = doc.getObject(data["cad_object"]).Shape.copy()
            m = App.Matrix(*(v for row in data["rigid_transform"] for v in row))
            require(abs(m.determinant() - 1) < 1.0e-9, "Scaled nest")
            shape.transformShape(m)
            box = shape.optimalBoundingBox(False, False)
            require(
                shape.isValid()
                and len(shape.Solids) == 1
                and abs(box.ZMin + 12) < 1.0e-6
                and abs(box.ZMax) < 1.0e-6,
                "Invalid registered former",
            )
            models[part] = shape
        return models
    finally:
        App.closeDocument(doc.Name)


def polygons(part, shape):
    """The original and added slot sections must be present on both broad faces."""
    rows = slots.stations(part)
    orientations = {}
    for level in (0, -12):
        (face,) = [
            f for f in shape.Faces if f.Area > 10000 and abs(f.CenterOfMass.z - level) < 1.0e-6
        ]
        wires = [(w, Part.Face(w)) for w in face.Wires if not w.isSame(face.OuterWire)]
        candidates = [f for _, f in wires if 100 < f.Area < 175]
        require(len(candidates) == len(rows), "Wrong socket count " + part)
        for name, station in rows.items():
            centre = slots.project(part, station)
            (match,) = [f for f in candidates if math.dist(f.CenterOfMass[:2], centre) < 1.0e-5]
            require(
                abs(match.Area - (155.466 if station[2:] == (12, 12) else 131.066)) < 0.001,
                "Wrong CAD slot " + name,
            )
        (window,) = [w for w, f in wires if f.Area > 10000]
        if level == 0:
            for inner, wire in ((True, window), (False, face.OuterWire)):
                ref = Part.Face(wire)
                if ref.normalAt(0, 0).z < 0:
                    ref.reverse()
                pts = [p[:2] for p in wire.discretize(Deflection=0.0001)]
                require(math.dist(pts[0], pts[-1]) < 1.0e-7, "Open corner polygon")
                poly = sh.Polygon(pts[:-1])
                require(
                    poly.is_valid and abs(poly.area - ref.Area) < 0.1,
                    "Invalid corner profile " + part,
                )
                orientations[inner] = (ref, poly)
    return orientations


def references(doc, part, contours, prior):
    for inner, (face, poly) in contours.items():
        name = profile.name(part, inner)
        tag = doc.getObject(name)
        op = tag.Base
        # Normalise the planar references through OCCT's BRep writer first.
        # The split arcs must solve identically after FreeCAD restores them.
        canonical = Part.Shape()
        canonical.importBrepFromString(face.exportBrepToString())
        face = canonical.Faces[0]
        if inner:
            obj = doc.addObject("Part::Feature", "CornerOpening" + part.replace("-", "_"))
            obj.Label = part + " · corner opening"
            obj.Shape = face
            obj.Visibility = False
            op.Base = [(obj, ["Edge" + str(i + 1) for i in range(len(face.Edges))])]
        else:
            ((obj, links),) = op.Base
            require(
                links == ("Face1",) and obj.Name.startswith(("OutsideReference", "R13Outline")),
                "Unexpected corner reference",
            )
            obj.Shape = face
        op.SplitArcs = True
        op.OffsetExtra = profile.allowance(part, inner)
        op.touch()
        tag.Positions = [V(*p) for p in profile.tabs(part, inner, prior[name], poly)]
        tag.touch()


def build(source, path, models, contours, prior):
    local = Path.cwd() / source.name
    shutil.copyfile(source, local)
    doc = App.openDocument(str(local))
    try:
        job = doc.Job
        doc.Label = path.stem
        job.Description = (
            "Review only. Finish fixture, secure sheet and complete any preceding relief "
            "setup first. T1 through operations precede openings and outside profiles. "
            "Release and inspect before separate T4 setups. Manufacturing blocked."
        )
        expected = {}
        for clone in job.Model.Group:
            (panel,) = clone.Objects
            part = panel.Name.removeprefix("Part").replace("_", "-")
            if part in models:
                require(
                    panel.SourceCADObject == slots.frames()[part]["cad_object"], "Wrong former"
                )
                panel.Shape = models[part]
                panel.ApprovedSolidSHA256 = ""
                panel.addProperty("App::PropertyString", "CurvesSHA256", "Review")
                panel.CurvesSHA256 = SHA
                panel.GeometryStatus = "Corner fascia trial. Manufacturing blocked."
                references(doc, part, contours[part], prior)
            expected[panel.Name] = (clone.Name, panel.Shape.copy())
        ops = job.Operations.Group
        bore = doc.ApprovedBores001
        require(ops[0] == bore and len(expected) == len(job.Model.Group), "Former setup")
        extra = []
        additions = []
        for part in models:
            for name, station in slots.stations(part).items():
                op = Custom.Create(name, parentJob=job)
                op.Source = "Text"
                op.Gcode = slots.commands(part, station)
                op.ToolController = bore.ToolController
                op.Label = part + " · " + name.split("_")[-1] + " · through finger socket"
                job.Proxy.addOperation(op)
                extra.append(op)
            for pair in slots.pairs(part).values():
                x, y = slots.project(part, pair["seat"])
                additions.append(Part.Face(Part.Wire([Part.makeCircle(1.75, V(x, y, -12))])))
        if additions:
            ((ref, _),) = bore.Base
            bore.Base = []
            ref.Shape = Part.makeCompound([*ref.Shape.Faces, *additions])
            bore.Base = [(ref, ["Face" + str(i + 1) for i in range(len(ref.Shape.Faces))])]
            bore.Label = "Registered through bores · include corner pairs"
            bore.touch()
        job.Operations.Group = [ops[0], *extra, *ops[1:]]
        doc.recompute()
        require(not any("Invalid" in o.State for o in doc.Objects), "Failed former generation")
        doc.saveAs(str(path))
        return expected
    finally:
        App.closeDocument(doc.Name)


def inspect(doc, models, expected, contours, prior, cache):
    require(
        all(
            j.Fixtures == ["G54"] and not j.PostProcessor and not j.PostProcessorOutputFile
            for j in (doc.JobFixture, doc.Job)
        )
        and len(doc.Job.Model.Group) == len(expected),
        "Corner job registration",
    )
    for name, (clone, shape) in expected.items():
        master = doc.getObject(name)
        linked = doc.getObject(clone)
        require(
            linked in doc.Job.Model.Group and linked.Objects == [master], "Missing corner clone"
        )
        for obj in (master, linked):
            actual = obj.Shape
            (solid,) = actual.Solids
            require(len(actual.Faces) == len(solid.Faces), "Loose geometry in clone")
            proof = solid.cleaned().exportBrepToString()
            if not any(same_brep(s, proof) for s in cache.get(name, ())):
                native.compare(actual, shape)
                cache.setdefault(name, []).append(proof)
    paths = native.paths(doc)
    tc = doc.ApprovedBores001.ToolController
    require(
        tc.ToolNumber == 1
        and tc.Tool.Diameter.Value == 2 * RADIUS
        and tc.Tool.CuttingEdgeHeight.Value >= 12,
        "Wrong corner tool",
    )
    for op in doc.Job.Operations.Group:
        require(
            op.ToolController == tc
            and op.Path.Commands
            and (
                op.Base.Active and not op.Disabled
                if op.Name.startswith(("Tabs", "InnerTabs"))
                else op.Active
            ),
            "Inactive corner operation " + op.Name,
        )
    records = {}
    for part in models:
        panel = doc.getObject(slots.frames()[part]["native_model"])
        require(panel.CurvesSHA256 == SHA and not panel.ApprovedSolidSHA256, "Corner provenance")
        for name, station in slots.stations(part).items():
            op = doc.getObject(name)
            require(
                op.Source == "Text" and list(op.Gcode) == slots.commands(part, station),
                "Wrong slot source " + name,
            )
        neighbor = [
            sh.box(*val["xy_bounds_mm"])
            for key, val in slots.frames().items()
            if key[:3] == part[:3] and key not in models
        ]
        neighbor.extend(v[False][1] for key, v in contours.items() if key != part)
        for inner, (face, poly) in contours[part].items():
            name = profile.name(part, inner)
            tag = doc.getObject(name)
            op = tag.Base
            ((ref, refs),) = op.Base
            selected = (
                ["Edge" + str(i + 1) for i in range(len(face.Edges))] if inner else ["Face1"]
            )
            points = profile.tabs(part, inner, prior[name], poly)
            require(
                tag.PartID == part
                and (tag.Width.Value, tag.Height.Value, tag.Angle.Value) == (8, 2, 45)
                and all(
                    math.dist(p, q) < 1.0e-6 for p, q in zip(points, tag.Positions, strict=True)
                )
                and (op.StartDepth.Value, op.FinalDepth.Value, op.StepDown.Value) == (0, -12, 1.5)
                and op.SplitArcs
                and op.UseComp
                and op.Side == ("Inside" if inner else "Outside")
                and op.ToolController == tc
                and op.OffsetExtra.Value == profile.allowance(part, inner)
                and list(refs) == selected
                and abs(ref.Shape.Area - face.Area) < 1.0e-5,
                "Changed profile setup " + name,
            )
            row = profile.verify(part, inner, paths[name], poly, neighbor, points)
            if inner:
                row.update(native_boundary=list(poly.exterior.coords), area_mm2=face.Area)
            records[name] = row
    return {"profiles": records, "paths": paths}


def trial(source, path, models):
    with reference_archive() as z:
        prior = tab_schedules(z)[slots.frames()[next(iter(models))]["project"]]
    contours = {p: polygons(p, s) for p, s in models.items()}
    expected = build(source, path, models, contours, prior)
    report = {"sha256": digest(path)}
    doc = App.openDocument(str(path))
    try:
        cache = {}
        for mode in ("saved", "recomputed"):
            if mode == "recomputed":
                for obj in doc.Objects:
                    if (
                        "Path" in obj.PropertiesList and obj.Path.Commands
                    ) or "Objects" in obj.PropertiesList:
                        obj.touch()
                doc.recompute()
                require(all("Up-to-date" in o.State for o in doc.Objects), "Stale corner path")
            report[mode] = inspect(doc, models, expected, contours, prior, cache)
            print("PASS", path.name, mode, flush=True)
        sheet.compare(report["saved"]["paths"], report["recomputed"]["paths"])
    finally:
        App.closeDocument(doc.Name)
    require(digest(path) == report["sha256"], "Former file changed")
    return report


if __name__ == "__main__":
    require(
        App.Version()[:3] == ["1", "0", "0"] and Part.OCC_VERSION == "7.7.2",
        "Wrong corner runtime",
    )
    blank = os.environ["BLANK"]
    source = Path(os.environ["PRIOR_CAM"])
    require(digest(source) == os.environ["PRIOR_HASH"], "Wrong input sheet")
    models = assembly(blank)
    result = trial(source, OUT / os.environ["NEW_CAM"], models)
    result["seats"] = {key: drill.trial(OUT, key, shape) for key, shape in models.items()}
    (OUT / (blank + ".json")).write_text(json.dumps(result, allow_nan=False) + "\n")
