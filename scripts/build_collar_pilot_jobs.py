"""Build the R12 collar pilot preview documents in FreeCAD 1.0.0.

From the FreeCAD Python console, load the script with runpy.run_path and call
build_all(Path('/absolute/path/to/empty/output')). The job files keep the
original XY datum and model the dedicated drill stage at the proven Z datum.
"""

from collections import defaultdict
import json
from hashlib import sha256
from pathlib import Path

import FreeCAD as App
from Path.Main import Job, Stock
from Path.Op import Custom, Drilling
from Path.Tool import Bit, Controller


PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT / "sources/R12/nine-sheet-holding-tabs/files"
FIXINGS = SOURCE / "Approved_Features/FixingScheduleCoverage.json"


def source_rows():
    """Read approved upper-face pilots at the reconciled nominal Z datum."""
    groups = defaultdict(list)
    for row in json.loads(FIXINGS.read_text(encoding="utf-8"))["fixing_cuts"]:
        if not (
            row["joint_id"].startswith("Collar ")
            and row["status"] == "Smaller drill on upper face"
        ):
            continue
        if (
            row["purpose"] != "pilot"
            or row["diameter_mm"] != 2
            or row["depth_mm"] != 9
            or row["blank_inward_axis"] != [0, 0, -1]
        ):
            raise ValueError(f"Changed collar pilot geometry: {row['joint_id']}")
        if row["blank_entry_xyz_mm"][2] == 0:
            groups[row["blank_id"]].append(row)
        elif (
            row["part_id"] not in {"06D-02", "08C-13"}
            or row["blank_entry_xyz_mm"][2] != -0.04
        ):
            raise ValueError(f"Unrecognised collar pilot datum: {row['joint_id']}")
    return groups


def register_string(obj, name, value):
    obj.addProperty("App::PropertyString", name, "Maryport R12")
    setattr(obj, name, value)
    obj.setEditorMode(name, 1)


def copy_source_models(fixture, rows):
    source_path = SOURCE / fixture["path"]
    digest = sha256(source_path.read_bytes()).hexdigest()
    if digest != fixture["file_sha256"]:
        raise ValueError(f"Source CAM file does not match fixture plan: {source_path}")
    source_doc = App.openDocument(str(source_path))
    try:
        fixture_job = source_doc.getObject("JobFixture")
        profile_job = source_doc.getObject("Job")
        stock_size = (*fixture["stock_xy_mm"], fixture["thickness_mm"])
        expected_bounds = (0, 0, -stock_size[2], stock_size[0], stock_size[1], 0)
        for job in (fixture_job, profile_job):
            bounds = job.Stock.Shape.BoundBox
            actual_bounds = (
                bounds.XMin, bounds.YMin, bounds.ZMin, bounds.XMax, bounds.YMax, bounds.ZMax
            )
            if actual_bounds != expected_bounds:
                raise ValueError(f"Source CAM stock mismatch: {fixture['blank_id']}")
        if fixture_job.Fixtures != profile_job.Fixtures:
            raise ValueError(f"Source CAM work offsets mismatch: {fixture['blank_id']}")
        coordinates = list(fixture_job.Fixtures)
        source_parts = {
            item.PartID: item
            for item in source_doc.Objects
            if item.TypeId == "Part::Feature" and hasattr(item, "ApprovedSolidSHA256")
        }
        shapes = {}
        for part_id in sorted({row["part_id"] for row in rows}):
            item = source_parts[part_id]
            shapes[part_id] = (item.Name, item.Label, item.Shape.copy(), item.ApprovedSolidSHA256)
    finally:
        App.closeDocument(source_doc.Name)
    return shapes, stock_size, coordinates, digest


def assign_drill(doc, job):
    template = "drill.fcstd"
    bit = Bit.Factory.Create("CollarPilotBit", template)
    bit.Label = "Ø2 mm drill · 118° · preview geometry"
    bit.Diameter = 2
    bit.TipAngle = 118
    bit.Proxy._updateBitShape(bit)
    # Keep the configured parametric body in the document. FreeCAD 1.0.0 can
    # reset its dimensions to the template defaults when loading it from disk.
    proxy = bit.Proxy
    bit.Proxy = None
    bit.BitShape = template
    bit.Proxy = proxy

    controller = Controller.Create("TC_CollarPilotDrill", tool=bit, toolNumber=2)
    controller.Label = "Collar pilot drill · feeds and spindle pending"
    job.Proxy.addToolController(controller)
    # Keep motion available for geometric replay. Rates require the actual tool and machine.
    for property_name in ("VertFeed", "HorizFeed", "VertRapid", "HorizRapid", "SpindleSpeed"):
        controller.setExpression(property_name, None)
        setattr(controller, property_name, 0)
    for default in list(job.Tools.Group):
        if default.Name != controller.Name:
            default_bit = default.Tool
            job.Tools.removeObject(default)
            doc.removeObject(default.Name)
            doc.removeObject(default_bit.Name)
    return controller


def assign_operations(doc, job, rows, park_xyz, controller):
    x_park, y_park, z_park = park_xyz
    operation = doc.addObject("Path::FeaturePython", "CollarPilotDrill")
    # Instantiate the native operation without auto-selecting every hole in the model.
    operation.Proxy = Drilling.ObjectDrilling(operation, operation.Name, job)
    operation.Label = "Drill leg collar pilots · Ø2 mm, tip to −9 mm"
    operation.Base = []
    operation.Locations = [App.Vector(*row["blank_entry_xyz_mm"]) for row in rows]
    operation.ToolController = controller
    for property_name, value in (
        ("StartDepth", 0),
        ("FinalDepth", -9),
        ("SafeHeight", z_park),
        ("ClearanceHeight", z_park),
        ("RetractHeight", z_park),
    ):
        operation.setExpression(property_name, None)
        setattr(operation, property_name, value)
    for property_name in (
        "PeckEnabled", "DwellEnabled", "KeepToolDown", "feedRetractEnabled", "AddTipLength"
    ):
        setattr(operation, property_name, False)
    operation.ExtraOffset = "None"
    job.Proxy.addOperation(operation)

    park = Custom.Create("CollarPilotPark", parentJob=job)
    park.Label = "Retract and park for change back to profile tool"
    park.Source = "Text"
    park.Gcode = [f"G0 Z{z_park}", f"G0 X{x_park} Y{y_park}"]
    park.ToolController = controller
    job.Proxy.addOperation(park)
    return operation


def build_job(output_file, fixture, rows):
    shapes, size, coordinates, digest = copy_source_models(fixture, rows)
    blank_id = fixture["blank_id"]
    doc = App.newDocument(f"CollarPilotPreview_{blank_id}")
    try:
        doc.Label = f"R12 {blank_id} · Stage 1B Collar Pilot Preview"
        parts = []
        for part_id, (name, label, shape, source_digest) in shapes.items():
            part = doc.addObject("Part::Feature", name)
            part.Label = label
            part.Shape = shape
            register_string(part, "PartID", part_id)
            register_string(part, "ApprovedSolidSHA256", source_digest)
            parts.append(part)

        job = Job.Create("JobCollarPilots", parts)
        job.Label = "Stage 1B · Collar pilots · separate drill job"
        job.Description = (
            "R12 preview. Starts after Stage 1 and its workholding handoff. "
            "Retain the stock and XY datum. Change to the drill and establish Z for its tip. "
            "Stage 1B ends at the existing park. Change back to the profile tool, "
            "establish Z and start Stage 2 as a separate job. Controller, tooling, "
            "feeds and real fixture acceptance are pending."
        )
        job.Fixtures = coordinates
        job.PostProcessor = [""]
        job.PostProcessor = ""
        job.PostProcessorArgs = ""
        job.PostProcessorOutputFile = ""
        register_string(job, "SourceCAMPath", fixture["path"])
        register_string(job, "SourceCAMSHA256", digest)
        register_string(job, "SourceFixingsSHA256", sha256(FIXINGS.read_bytes()).hexdigest())

        default_stock = job.Stock
        job.Stock = Stock.CreateBox(
            job, App.Vector(*size), App.Placement(App.Vector(0, 0, -size[2]), App.Rotation())
        )
        job.Stock.Label = f"Sawn stock · {blank_id} · original datum"
        doc.removeObject(default_stock.Name)

        controller = assign_drill(doc, job)
        operation = assign_operations(doc, job, rows, fixture["fixture_stage"]["park_xyz_mm"], controller)
        doc.recompute()
        if any("Invalid" in obj.State for obj in doc.Objects):
            raise ValueError(f"FreeCAD recompute failed: {blank_id}")
        if sum(cmd.Name == "G81" for cmd in operation.Path.Commands) != len(rows):
            raise ValueError(f"Native drilling missed a source pilot: {blank_id}")
        doc.saveAs(str(output_file))
    finally:
        App.closeDocument(doc.Name)


def build_all(output):
    """Write nine native preview jobs into a new or empty directory."""
    if tuple(App.Version()[:3]) != ("1", "0", "0"):
        raise ValueError("Use the qualified FreeCAD 1.0.0 runtime")
    output = Path(output).resolve()
    if output.is_relative_to(SOURCE.parent) or (output.exists() and any(output.iterdir())):
        raise ValueError("Use an empty output directory outside the imported R12 package")
    fixtures = json.loads((SOURCE / "FixturePlan.json").read_text(encoding="utf-8"))["jobs"]
    fixture_by_blank = {job["blank_id"]: job for job in fixtures}
    groups = source_rows()
    output.mkdir(parents=True, exist_ok=True)
    for blank_id, rows in sorted(groups.items()):
        file = output / f"Maryport_R12_{blank_id}_Collar_Pilots.FCStd"
        build_job(file, fixture_by_blank[blank_id], rows)
        print(f"{blank_id}: {len(rows)} collar pilots in {file.name}")
