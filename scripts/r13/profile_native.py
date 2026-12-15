"""FreeCAD worker. profile.py verifies the pinned R12 inputs before invocation."""
import csv
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys

sys.dont_write_bytecode = True

import FreeCAD as App
import Part
import Path as CAM
from PathScripts import PathUtils

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "sources/R12/nine-sheet-holding-tabs/files"
BREPS = Path(os.environ["BREPS"])
OUT = Path(os.environ["OUT"])
sys.path[:0] = [os.environ["WHEEL"], str(ROOT / "scripts/r13"), str(SOURCE / "Regression")]
import shapely as sh
from approved_features import (feature_inventory, native_source_fingerprints, require,
                               verify_complete_features)
from profile_checks import RADIUS, WITNESSES, read_segments, check_material, same_brep, arc_motion_bound


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def projected(shape):
    """Fill the union of face projections. Openings have independent operations."""
    faces = []
    for face in shape.Faces:
        if type(face.Surface).__name__ == "Plane" and abs(face.normalAt(0, 0).z) < 1e-6:
            continue
        outline = face.OuterWire.discretize(Deflection=0.001)
        faces.append(sh.Polygon([p[:2] for p in outline]).buffer(0))
    # Join floating point seams between incident faces (coordinates in mm).
    poly = sh.union_all(faces).buffer(0.000005, join_style=2).buffer(-0.000005, join_style=2)
    require(poly.geom_type == "Polygon" and not poly.is_empty, "disconnected projection")
    return sh.Polygon(poly.exterior).simplify(0.001)


def reprofile(doc, key, shape):
    suffix = key.replace("-", "_")
    outline = projected(shape)
    face = Part.Face(Part.makePolygon([App.Vector(x, y, 0) for x, y in outline.exterior.coords]))
    require(face.isValid(), f"{key} invalid rough outline")
    ref = doc.addObject("Part::Feature", "R13Outline" + suffix)
    ref.Label = f"{key} · R13 full-depth rough outline"
    ref.Shape = face
    ref.Visibility = False
    op = doc.getObject("Profile" + suffix)
    op.Base = [(ref, ["Face1"])]
    # Keep the precise, square slot tangents for supplemental web relief.
    op.OffsetExtra = 0.035 if key in WITNESSES and key not in {"01A-05", "02A-02"} else 0
    op.touch()
    doc.getObject("Tabs" + suffix).touch()


def path_map(doc):
    return {op.Name: PathUtils.getPathWithPlacement(op).toGCode()
            for job in (doc.JobFixture, doc.Job) for op in job.Operations.Group}


def compare_paths(before, after, allowed):
    require(list(before) == list(after), "job order changed")
    bounds = {}
    for name, raw in before.items():
        if name in allowed or raw == after[name]:
            continue
        first, second = raw.splitlines(), after[name].splitlines()
        for index, (one, two) in enumerate(zip(first, second, strict=True)):
            if one == two:
                continue
            fields, actual = one.split(), two.split()
            if (fields[0] == actual[0] and len(fields) == len(actual)
                    and all(a[0] == b[0] and abs(float(a[1:]) - float(b[1:])) <= 0.00001
                            for a, b in zip(fields[1:], actual[1:]))):
                continue
            require(index > 0 and len(fields) == len(actual), f"{name} command structure changed")
            bound = arc_motion_bound(first[index-1], second[index-1], one, two)
            require(bound <= 0.00001, f"{name} saved motion changed {one} to {two}")
            bounds.setdefault(name, []).append({"command": index, "max_error_mm": bound,
                                               "saved": one, "recomputed": two})
    return bounds


def reference_boxes():
    """Use original solid bounds and rectangular stock allowances, independent of the new paths."""
    plan = json.loads((SOURCE / "Approved_Features/Feature_Source_Alignment.json").read_bytes())
    boxes = {p["part_id"]: sh.box(*p["xy_bounds_mm"]) for p in plan["parts"]}
    with (SOURCE / "Maryport_R12_Tabbed_Cut_Index.csv").open(encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            if row["Part ID"] not in boxes:
                x, y, w, h = (float(row[f"Envelope {k} (mm)"]) for k in ("X0", "Y0", "width", "length"))
                boxes[row["Part ID"]] = sh.box(x, y, x + w, y + h)
    require(len(boxes) == 267, "Incomplete stock envelope inventory")
    return boxes


def profile_audit(doc, record, reprofiled, boxes):
    key = record.part_id
    tag = doc.getObject("Tabs" + key.replace("-", "_"))
    require(tag in doc.Job.Operations.Group and tag.PartID == key and not tag.Disabled
            and tag.Base.Active and tag.ToolController.Tool.Diameter.Value == 2 * RADIUS,
            f"{key} inactive operation, disabled tab or wrong cutter")
    segments = read_segments(PathUtils.getPathWithPlacement(tag).toGCode())
    check_material(key, segments, WITNESSES.get(key, ()))
    require(abs(min(min(a[2], b[2]) for a, b in segments) + 12) < 0.000002, f"{key} depth")
    shape = record.load_solid()
    lines = sh.MultiLineString(list({(a[:2], b[:2]) for a, b in segments if a[:2] != b[:2]}))
    neighbor = None
    if reprofiled:
        distances = [lines.distance(box) - RADIUS for part, box in boxes.items()
                     if part[:3] == key[:3] and part != key]
        if distances:
            neighbor = round(min(distances), 7)
            require(neighbor > 0.001, f"{key} cutter enters a neighboring envelope")
    # Separate screen against true OCCT sections and every BRep vertex.
    clearance = min(sh.distance(lines, sh.points([p.Point[:2] for p in shape.Vertexes]))) - RADIUS
    for z in (-0.05, -11.95):
        loops = shape.slice(App.Vector(0, 0, 1), z)
        require(loops and all(w.isClosed() for w in loops), f"{key} invalid section at {z}")
        for wire in loops:
            outline = sh.Polygon([p[:2] for p in wire.discretize(Deflection=0.00015)])
            clearance = min(clearance, lines.distance(outline) - RADIUS)
    require(clearance >= -0.025, f"{key} outside intrusion {clearance:.7f} mm")
    return {"part": key, "sha256": record.reference_sha256, "reprofiled": reprofiled,
            "neighbor_clearance_mm": neighbor,
            "minimum_screen_clearance_mm": round(clearance, 7), "tabs": len(tag.Positions)}


def run_job(name, records, fingerprints, boxes):
    print("Start", name, flush=True)
    dest = OUT / name.replace("R12_", "R13_")
    dest.parent.mkdir(exist_ok=True)
    scratch = Path.cwd() / Path(name).name
    shutil.copyfile(SOURCE / name, scratch)
    doc = App.openDocument(str(scratch))
    changed = set()
    try:
        original = path_map(doc)
        for rec in records:
            key = rec.part_id
            before_relief = BREPS / "pre_relief" / (key + ".brep")
            revised = rec.reference.parent == BREPS
            if revised:
                doc.getObject(rec.model).Shape = rec.load_solid()
            if key in WITNESSES or (revised and (not before_relief.exists() or key in {"02D-03", "07D-05"})):
                shape = Part.read(str(before_relief)) if before_relief.exists() else rec.load_solid()
                reprofile(doc, key, shape)
                changed.add(key)
        if name.endswith("04A_Tabs.FCStd"):
            doc.Profile04A_02.touch()
            doc.Tabs04A_02.touch()
        doc.Label = dest.stem + " · review only"
        doc.recompute()
        doc.saveAs(str(dest))
    finally:
        App.closeDocument(doc.Name)
    doc = App.openDocument(str(dest))
    try:
        saved = path_map(doc)
        compare_paths(original, saved, {"Tabs" + k.replace("-", "_") for k in changed} | {"Tabs04A_02"})
        verify_complete_features(doc, doc.Job, records, fingerprints)
        models = [doc.getObject(r.model) for r in records] + list(doc.Job.Model.Group)

        def material():
            solids = []
            for obj in models:
                shape = obj.Shape
                require(len(shape.Solids) == 1 and shape.isValid(), f"{obj.Name} invalid CAM solid")
                solid, = shape.Solids
                require(len(solid.Faces) == len(shape.Faces), f"{obj.Name} extra faces")
                solids.append(solid.cleaned().exportBrepToString())
            return solids

        saved_models = material()
        for obj in doc.Objects:
            if ("Path" in obj.PropertiesList and obj.Path.Commands) or "Objects" in obj.PropertiesList:
                obj.touch()
        doc.recompute()
        require(all(list(obj.State) == ["Up-to-date"] for obj in doc.Objects), f"{name} stale objects")
        solved = path_map(doc)
        arc_bounds = compare_paths(saved, solved, set())
        numeric_match = all(same_brep(a, b) for a, b in zip(saved_models, material(), strict=True))
        if not numeric_match:
            verify_complete_features(doc, doc.Job, records, fingerprints)
        rows = [profile_audit(doc, rec, rec.part_id in changed, boxes) for rec in records]
        print("Verified", name, flush=True)
        return {"source": name, "path": str(dest.relative_to(OUT)), "sha256": digest(dest),
                "profiles": rows, "operations": list(solved), "brep_field_match": numeric_match,
                "arc_motion_bounds": arc_bounds}
    finally:
        App.closeDocument(doc.Name)


def main():
    require(App.Version()[:3] == ["1", "0", "0"] and Part.OCC_VERSION == "7.7.2",
            "Use pinned CAM FreeCAD and OCCT")
    inventory, _ = feature_inventory(SOURCE / "Approved_Features/Feature_Source_Alignment.json", 255)
    jobs = json.loads(os.environ["JOBS"])
    for name in jobs:
        for index, rec in enumerate(inventory.get(name, [])):
            path = BREPS / (rec.part_id + ".brep")
            if path.exists():
                inventory[name][index] = replace(rec, reference=path, reference_sha256=digest(path))
    hashes = native_source_fingerprints([r for name in jobs for r in inventory.get(name, [])])
    boxes = reference_boxes()
    results = []
    for name in jobs:
        try:
            results.append(run_job(name, inventory.get(name, []), hashes, boxes))
        except Exception:
            import traceback
            traceback.print_exc()
    require(len(results) == len(jobs), "one or more sheets failed")
    Path("results.json").write_text(json.dumps(results))


if __name__ == "__main__":
    main()
