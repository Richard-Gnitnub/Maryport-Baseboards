"""Build and reopen editable nesting setups. No tooling or cutting operations."""

import json
import sys
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

import FreeCAD as App
import Part
from eight_sheet import fit, job_checks, plan
from eight_sheet import geometry as geo
from eight_sheet.geometry import DATA, TOL, require
from Path.Main import Job, Stock
from r13.profile_checks import same_brep


def part_name(key):
    return "Part" + key.replace("-", "_")


def make(doc, blank, ids, stock, solids, register):
    models = []
    for key in ids:
        part = doc.addObject("Part::Feature", part_name(key))
        part.addProperty("App::PropertyString", "PartID", "Maryport")
        part.PartID = key
        part.Label = f"{key} · {register[key]['Name']}"
        part.Shape = solids[key]
        models.append(part)
    job = Job.Create("Job", models)
    job.Label = f"{blank} · Nesting only · Manufacturing blocked"
    job.Description = (
        "Blank origin at lower left, Z0 at top. Trial seats are reference circles only. "
        "Toolpaths, simulation and workholding are outstanding."
    )
    flags = [k for k in ids if register[k]["Check model depth"]]
    if flags:
        job.Description += " Check model depth for " + ", ".join(flags) + "."
    job.PostProcessor = [""]
    job.PostProcessor = job.PostProcessorOutputFile = ""
    # New jobs include a default tool and automatically sized stock.
    for controller in list(job.Tools.Group):
        controller.Proxy.onDelete(controller)
        job.Tools.removeObject(controller)
        doc.removeObject(controller.Name)
    old = job.Stock
    origin = App.Placement(App.Vector(0, 0, -12), App.Rotation())
    job.Stock = Stock.CreateBox(job, App.Vector(*stock), origin)
    doc.removeObject(old.Name)
    job.Stock.Label = f"{blank} · {stock[0]} × {stock[1]} × 12 mm"
    job.Stock.Visibility = job.Model.Visibility = False
    for clone in job.Model.Group:
        clone.Visibility = False
    for part in models:
        part.Visibility = True
    ref = doc.addObject("Part::Feature", "TrialSeats")
    ref.Label = "Trial seats · reference only"
    ref.Shape = Part.makeCompound(
        [
            Part.makeCircle(fit.RADIUS, App.Vector(x, y, 0))
            for x, y, _ in fit.seats([0] * 4, stock[:2])
        ]
    )
    doc.recompute()


def presentation(doc, path, stock):
    """Restore the desktop Job editor and top view omitted by headless FreeCAD."""
    root = ET.Element("Document", SchemaVersion="1", HasExpansion="1")
    ET.SubElement(root, "Expand")
    views = ET.SubElement(root, "ViewProviderData", Count=str(len(doc.Objects)))
    for obj in doc.Objects:
        job = obj == doc.Job
        wire = obj == doc.Job.Stock
        view = ET.SubElement(
            views, "ViewProvider", name=obj.Name, expanded="0", treeRank=str(obj.ID)
        )
        if job:
            view.set("Extensions", "True")
            ext = ET.SubElement(view, "Extensions", Count="1")
            ET.SubElement(
                ext,
                "Extension",
                type="Gui::ViewProviderGroupExtensionPython",
                name="ViewProviderGroupExtensionPython",
            )
        properties = ET.SubElement(view, "Properties", TransientCount="0")

        def prop(name, kind, parent=properties):
            return ET.SubElement(
                parent,
                "Property",
                name=name,
                type="App::Property" + kind,
                status="1",
            )

        ET.SubElement(
            prop("Visibility", "Bool"),
            "Bool",
            value=str(wire or obj.Visibility).lower(),
        )
        if job:
            ET.SubElement(
                prop("Proxy", "PythonObject"),
                "Python",
                value="bnVsbA==",
                encoded="yes",
                module="Path.Main.Gui.Job",
                **{"class": "ViewProvider"},
            )
        elif wire:
            ET.SubElement(prop("DisplayMode", "Enumeration"), "Integer", value="2")
        elif obj == doc.TrialSeats:
            ET.SubElement(
                prop("LineColor", "Color"), "PropertyColor", value=str(0xE46019FF)
            )
        properties.set("Count", str(len(properties)))
    w, h, _ = stock
    camera = (
        f"OrthographicCamera {{ position {w / 2} {h / 2} {h} orientation 0 0 1 0 "
        f"nearDistance 0 farDistance {2 * h} focalDistance {h} height {1.10 * h} }}"
    )
    ET.SubElement(root, "Camera", settings=camera)
    with ZipFile(path, "a", compression=ZIP_DEFLATED) as archive:
        archive.writestr(
            "GuiDocument.xml", ET.tostring(root, encoding="utf-8", xml_declaration=True)
        )


def geometry(shape):
    # FreeCAD may fold a chain of equivalent locations into one on save.
    # Compare the world placement and complete local BRep independently.
    (solid,) = shape.Solids
    require(len(shape.Faces) == len(solid.Faces), "Non-solid geometry")
    placement = solid.Placement
    solid.Placement = App.Placement()
    return placement, solid.cleaned().exportBrepToString()


def compare(key, shape, target):
    placement, brep = geometry(shape)
    require(
        placement.isSame(target[0], 1e-8) and same_brep(brep, target[1]),
        f"Geometry drift {key}",
    )


def inspect(doc, blank, ids, stock, targets):
    job = doc.Job
    require(
        len(doc.Objects) == 2 * len(ids) + 7
        and len(job.Model.Group) == len(ids)
        and all("Invalid" not in o.State for o in doc.Objects)
        and isinstance(job.Proxy, Job.ObjectJob)
        and job.Label == f"{blank} · Nesting only · Manufacturing blocked"
        and not job.PostProcessor
        and not job.PostProcessorOutputFile
        and job.Placement.isIdentity(),
        f"Invalid CAM job {blank}",
    )
    s = job.Stock
    size = [s.Length.Value, s.Width.Value, s.Height.Value]
    w, h, t = stock
    geo.check_bounds(blank, geo.dims(s.Shape), [0, 0, w, h, -t, 0])
    require(
        size == stock
        and abs(s.Shape.Volume - w * h * t) < TOL
        and isinstance(s.Proxy, Stock.StockCreateBox)
        and not s.Visibility,
        f"Stock {blank}",
    )
    ref = doc.TrialSeats
    centers = {(x, y, 0) for x in (10, w - 10) for y in (10, h / 2, h - 10)}
    edges = ref.Shape.Edges
    require(
        ref.Visibility
        and len(edges) == 6
        and all(
            e.isClosed()
            and isinstance(e.Curve, Part.Circle)
            and e.Curve.Radius == 4.5
            and e.Curve.Axis == App.Vector(0, 0, 1)
            for e in edges
        )
        and {tuple(e.Curve.Center) for e in edges} == centers,
        f"Trial references {blank}",
    )
    parts, clones = [], []
    for key in ids:
        part = doc.getObject(part_name(key))
        (clone,) = [c for c in job.Model.Group if c.Objects == [part]]
        require(
            part.PartID == key
            and part.Visibility
            and not clone.Visibility
            and clone.PathResource == "Model"
            and clone.Scale == App.Vector(1, 1, 1),
            f"Model link {key}",
        )
        compare(key, part.Shape, targets[key])
        compare(clone.Label, clone.Shape, targets[key])
        parts.append(part.PartID)
        clones.append(clone.Objects[0].PartID)
    row = {
        "parts": parts,
        "clones": clones,
        "stock": size,
        "trial_seats": len(edges),
        "tools": len(job.Tools.Group),
        "operations": len(job.Operations.Group),
        "commands": len(job.Path.Commands),
    }
    require(
        not row["tools"] and not row["operations"] and not row["commands"],
        f"Motion {blank}",
    )
    return row


def setup(path, ids, stock, solids, register):
    blank = path.stem
    targets = {k: geometry(solids[k]) for k in ids}
    doc = App.newDocument("Blank" + blank)
    try:
        make(doc, blank, ids, stock, solids, register)
        doc.saveAs(str(path))
        presentation(doc, path, stock)
    finally:
        App.closeDocument(doc.Name)
    job_checks.saved_job(path, ids)
    digest = geo.digest(path)
    doc = App.openDocument(str(path))
    try:
        saved = inspect(doc, blank, ids, stock, targets)
        for o in doc.Objects:
            o.touch()
        doc.recompute()
        solved = inspect(doc, blank, ids, stock, targets)
        require(saved == solved, f"Recompute drift {blank}")
    finally:
        App.closeDocument(doc.Name)
    require(geo.digest(path) == digest, f"Changed file {blank}")
    return dict(saved, sha256=digest, saved=True, recomputed=True)


def run(folder):
    folder.mkdir()
    pins = plan.selection(DATA)["inputs"]
    register = plan.register(DATA / "parts.csv", "Reference ID")
    head = fit.commit()
    solids = geo.placed()
    jobs = {}
    for blank, (stock, ids) in job_checks.rosters().items():
        jobs[blank] = setup(folder / f"{blank}.FCStd", ids, stock, solids, register)
    report = {
        "commit": head,
        "FreeCAD": App.Version()[:3],
        "OCCT": Part.OCC_VERSION,
        "stock_sha256": pins["stock.json"],
        "placements_sha256": pins["placements.json"],
        "status": "PASS",
        "manufacturing": "BLOCKED",
        "toolpaths": "NOT RUN",
        "simulation": "NOT RUN",
        "workholding": "NOT RUN",
        "jobs": jobs,
    }
    (folder / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    job_checks.validate(folder)


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
