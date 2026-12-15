"""FreeCAD 1.0 worker. Replace the through-pocket geometry before profiling in each R14 nest."""
from dataclasses import replace
import json
import math
import os
from pathlib import Path
import shutil
import sys

import FreeCAD as App
import Part
from PathScripts import PathUtils

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from cam import FEATURES, SOURCE, check, digest, gauge, plan

sys.path[:0] = [str(SOURCE / "Regression"), str(HERE.parent / "r13")]
from approved_features import feature_inventory, native_source_fingerprints, verify_complete_features
from profile_checks import arc_motion_bound, same_brep

OUT = Path(os.environ["R14_CAM"])
BREPS = Path(os.environ["R14_BREPS"])
R13 = Path(os.environ["R13_INPUT"])


def paths(doc):
    return {o.Name: PathUtils.getPathWithPlacement(o).toGCode()
            for stage in (doc.JobFixture, doc.Job) for o in stage.Operations.Group}


def unchanged(before, after, skip=None):
    check(list(before) == list(after), "Operation order changed")
    for name, raw in before.items():
        if name == skip or raw == after[name]:
            continue
        saved, solved = raw.splitlines(), after[name].splitlines()
        for i, (line, update) in enumerate(zip(saved, solved, strict=True)):
            if line == update:
                continue
            words, got = line.split(), update.split()
            if (len(words) == len(got) and words[0] == got[0]
                    and all(a[0] == b[0] and abs(float(a[1:]) - float(b[1:])) <= .00001
                            for a, b in zip(words[1:], got[1:]))):
                continue
            check(i > 0 and arc_motion_bound(saved[i-1], solved[i-1], line, update) <= .00001,
                  f"{name} motion changed at {i}: {line} vs {update}")


def reference(op, rows):
    """Detach links before replacing the face compound. FreeCAD otherwise remaps old face IDs."""
    geom, = [o for o, _ in op.Base]
    op.Base = []
    faces = []
    for row in rows:
        # Split the *same exact circle* into equal analytic arcs to limit
        # PocketShape's polygon-offset error without enlarging the CAD bore.
        n = 32 if row["diameter_mm"] >= 30 else 1
        centre = App.Vector(row["x_mm"], row["y_mm"], -12)
        edges = [Part.makeCircle(row["diameter_mm"]/2, centre, App.Vector(0, 0, 1),
                                 i*360/n, (i+1)*360/n) for i in range(n)]
        faces.append(Part.Face(Part.Wire(edges)))
    geom.Shape = Part.makeCompound(faces)
    geom.Label = f"R14 through-pocket references · {len(rows)} bores"
    op.Base = [(geom, [f"Face{i+1}" for i in range(len(rows))])]
    op.Label = f"R14 review · {len(rows)} through bores · Z -12 mm"
    op.touch()


def through(job):
    return next(op for op in job["approved_bore_operations"] if op["depth_mm"] == -12)


def inspect(doc, job):
    name = through(job)["operation"]
    op = doc.getObject(name)
    job_ops = doc.Job.Operations.Group
    prefix = [item["operation"] for item in job["approved_bore_operations"]]
    check([o.Name for o in job_ops[:len(prefix)]] == prefix and
          all(j.Fixtures == ["G54"] and not j.PostProcessor and not j.PostProcessorOutputFile
              for j in (doc.JobFixture, doc.Job)), "Job datum or operation sequence changed")
    tool = op.ToolController
    check(op.Active and op.FinalDepth.Value == -12 and op.StartDepth.Value == 0 and
          op.StepDown.Value == 1.5 and tool.ToolNumber == 1 and
          tool.Tool.Diameter.Value == 3.175 and op.Path.Commands, "Pocket or tool changed")
    (geom, links), = op.Base
    rows = through(job)["bores"]
    check(list(links) == [f"Face{i+1}" for i in range(len(rows))]
          and len(geom.Shape.Faces) == len(rows), "Missing pocket target")
    for f, row in zip(geom.Shape.Faces, rows, strict=True):
        check(len(f.Edges) == (32 if row["diameter_mm"] >= 30 else 1) and
              abs(f.Area - math.pi*(row["diameter_mm"]/2)**2) <= .000002,
              "Incorrect pocket face")
        for edge in f.Edges:
            c = edge.Curve
            check(isinstance(c, Part.Circle) and
                  math.dist(list(c.Center), (row["x_mm"], row["y_mm"], -12)) <= .000002 and
                  abs(2*c.Radius-row["diameter_mm"]) <= .000002, "Incorrect pocket centre or diameter")
    for row in job["additions"]:
        part = row["part_id"]
        model = doc.getObject("Part" + part.replace("-", "_"))
        check(model.R14CandidateSHA256 == digest(BREPS / (part + ".brep")), f"{part} candidate hash")
        walls = []
        for f in model.Shape.Faces:
            c = f.Surface
            if not isinstance(c, Part.Cylinder) or abs(c.Radius*2-row["diameter_mm"]) > .000002:
                continue
            u, v, a, b = f.ParameterRange
            centre = c.Center + c.Axis * ((a + b)/2)
            if (math.dist(list(centre), (row["x_mm"], row["y_mm"], -6)) < .000002 and
                    abs(abs(c.Axis.z) - 1) < 1e-9 and abs(v-u-math.tau) < 1e-7
                    and abs(b-a-12) < .000002):
                walls.append(f)
        check(len(walls) == 1, f"{part} missing stock-space through wall")


def invalid_controls(doc, job):
    op = doc.getObject(through(job)["operation"])
    rows = through(job)["bores"]
    for target, reason in [(rows[:-1], "Missing pocket target"),
                           (rows[:-1] + [dict(rows[-1], x_mm=rows[-1]["x_mm"] + 3)],
                            "Incorrect pocket centre or diameter")]:
        reference(op, target)
        doc.recompute()
        check(op.Active and op.Path.Commands and "Invalid" not in op.State, "Unsolved negative control")
        try:
            inspect(doc, job)
        except ValueError as e:
            if str(e) != reason:
                raise
        else:
            raise ValueError("Damaged pocket escaped detection")


def job_run(job, records, hashes):
    key = job["blank_id"]
    source = R13 / "profiles" / job["path"].replace("R14_", "R13_")
    output = OUT / job["path"]
    output.parent.mkdir(exist_ok=True)
    scratch = Path.cwd() / source.name
    shutil.copyfile(source, scratch)
    print("Starting", key, flush=True)
    doc = App.openDocument(str(scratch))
    try:
        original = paths(doc)
        doc.Label = output.stem + " · R14 wiring preview"
        doc.Job.Description = (
            "R14 wiring review only. Replacement through bores, unchanged fixture and perimeter. "
            "Use the R14 sequence for collar and web relief stages. No manufacturing release."
        )
        for rec in records:
            if rec.reference.parent == BREPS:
                model = doc.getObject(rec.model)
                model.Shape = rec.load_solid()
                model.ApprovedSolidSHA256 = ""
                model.addProperty("App::PropertyString", "R14CandidateSHA256", "Review")
                model.R14CandidateSHA256 = rec.reference_sha256
                model.GeometryStatus = "R14 candidate projected from the wiring assembly. Review only."
        spec = through(job)
        reference(doc.getObject(spec["operation"]), spec["bores"])
        doc.recompute()
        inspect(doc, job)
        doc.saveAs(str(output))
    finally:
        App.closeDocument(doc.Name)
    doc = App.openDocument(str(output))
    try:
        saved = paths(doc)
        unchanged(original, saved, spec["operation"])
        inspect(doc, job)
        verify_complete_features(doc, doc.Job, records, hashes)
        models = [doc.getObject(r.model) for r in records] + list(doc.Job.Model.Group)

        def material():
            results = []
            for obj in models:
                only, = obj.Shape.Solids
                check(obj.Shape.isValid() and len(only.Faces) == len(obj.Shape.Faces), f"{obj.Name} invalid")
                results.append(only.cleaned().exportBrepToString())
            return results

        before = material()
        for obj in doc.Objects:
            if ("Path" in obj.PropertiesList and obj.Path.Commands) or "Objects" in obj.PropertiesList:
                obj.touch()
        doc.recompute()
        check(all(list(o.State) == ["Up-to-date"] for o in doc.Objects), f"Stale objects in {key}")
        inspect(doc, job)
        solved = paths(doc)
        unchanged(saved, solved)
        gauge(saved[spec["operation"]], spec)
        gauge(solved[spec["operation"]], spec)
        if not all(same_brep(x, y) for x, y in zip(before, material(), strict=True)):
            verify_complete_features(doc, doc.Job, records, hashes)
        if key == "05B":
            invalid_controls(doc, job)
        print("Verified", key, flush=True)
        return dict(path=job["path"], source_sha256=digest(source), sha256=digest(output),
                    parts=[r.part_id for r in records], operation=spec["operation"],
                    checked_commands=len(saved[spec["operation"]].splitlines()),
                    rejected=["absent", "shift_3mm"] if key == "05B" else [])
    finally:
        App.closeDocument(doc.Name)


def main():
    check(App.Version()[:3] == ["1", "0", "0"] and Part.OCC_VERSION == "7.7.2", "Expected CAM runtime")
    inventory, _ = feature_inventory(FEATURES / "Feature_Source_Alignment.json", 255)
    jobs = plan()
    result = []
    for blank in json.loads(os.environ["R14_BATCH"]):
        job = jobs[blank]
        records = inventory[job["path"].replace("R14_", "R12_")]
        for i, rec in enumerate(records):
            path = BREPS / (rec.part_id + ".brep")
            if not path.is_file():
                path = R13 / "breps" / path.name
            if path.is_file():
                records[i] = replace(rec, reference=path, reference_sha256=digest(path))
        result.append(job_run(job, records, native_source_fingerprints(records)))
    Path("verified.json").write_text(json.dumps(result))


if __name__ == "__main__":
    main()
