"""R13 finishing holds. Preserve reference geometry and source coordinates only."""
import hashlib
import json
import math
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2] / "sources/R12/nine-sheet-holding-tabs/files"
FEATURES = ROOT / "Approved_Features"
ALIGNMENT = "180f3ac8824d1c2768c89a0600e14fb6fb290ed3bc841c9567fa71bfced1b3a7"
FIXINGS = "a91855d28af312ca159d4e13b2eb7fbe18c7a829997a479effe976134becb665"
CAM_05B = "66720f958ba2f2bb8bdb644d9481bd11b4798d31ef4bbbfdc634f852de73f31a"
TEMPLATE = "05B-01_reference_only.brp"
UPPER = {"06D-02", "07D-14", "08C-13"}
LOWER = {"01D-03", "05B-02", "07A-09", "08C-09"}
EPS = 0.00001


def _source(path, digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"R12 finishing input changed {path.name}")
    return data


def _alignment():
    rows = json.loads(_source(FEATURES / "Feature_Source_Alignment.json", ALIGNMENT))["parts"]
    return {p["part_id"]: p for p in rows}


def schedule():
    cuts = json.loads(_source(FEATURES / "FixingScheduleCoverage.json", FIXINGS))["fixing_cuts"]
    pilots = [{**r, "finishing": "BLOCKED"} for r in cuts if r["joint_id"].startswith("Collar ")
              and r.get("blank_entry_xyz_mm") and r["blank_entry_xyz_mm"][2] == -0.04]
    steps = [{"part_id": part, "thickness_mm": row["source_thickness_mm"], "status": "BLOCKED"}
             for part, row in _alignment().items() if row["source_thickness_mm"] != row["nominal_stock_mm"]]
    return {"status": "BLOCKED", "pilots": pilots, "steps": steps,
            "opening": {"part_id": "05B-01", "file": TEMPLATE, "status": "BLOCKED",
                        "area_mm2": 304.372549, "edges": 65}}


def check_schedule(holds):
    """Independently identify the unresolved R12 stock and cutting cases."""
    if holds.get("status") != "BLOCKED":
        raise ValueError("Finishing status changed")
    steps = holds.get("steps", [])
    if (len(steps) != 7 or {r["part_id"] for r in steps} != UPPER | LOWER
            or any(r["thickness_mm"] != 12.04 or r["status"] != "BLOCKED" for r in steps)):
        raise ValueError("Changed stock steps")
    expected = {}
    for j, station in enumerate((14, 32, 50)):
        expected[f"Collar Frame_C2Leg01 wing 1 at {station} mm"] = (
            "06D-02", [round(200.03 - j * 18, 2), 93.009844, -0.04])
        expected[f"Collar Frame_C3Leg01 wing 2 at {station} mm"] = (
            "08C-13", [93.01, 926.878 + j * 18, -0.04])
    pilots = holds.get("pilots", [])
    if len(pilots) != 6 or {r["joint_id"] for r in pilots} != set(expected):
        raise ValueError("Missing datum pilots")
    for r in pilots:
        if (expected[r["joint_id"]] != (r["part_id"], r["blank_entry_xyz_mm"])
                or r["blank_inward_axis"] != [0, 0, -1] or r["purpose"] != "pilot"
                or (r["diameter_mm"], r["depth_mm"], r["finishing"]) != (2, 9, "BLOCKED")):
            raise ValueError("Changed datum pilots")
    if holds.get("opening") != {"part_id": "05B-01", "file": "05B-01_reference_only.brp",
                                "area_mm2": 304.372549, "edges": 65, "status": "BLOCKED"}:
        raise ValueError("Changed 05B-01 opening hold")


def _shape(data):
    import Part

    shape = Part.Shape()
    shape.importBrepFromString(data.decode("ascii"))
    if shape.isNull() or not shape.isValid():
        raise ValueError("Invalid finishing BRep")
    return shape


def _cam_reference():
    """Read only the stored reference shape, with no CAM operation execution."""
    from io import BytesIO

    raw = _source(ROOT / "Sheet_05/Maryport_R12_05B_Tabs.FCStd", CAM_05B)
    with ZipFile(BytesIO(raw)) as archive:
        root = ET.fromstring(archive.read("Document.xml"))
        node = root.find("./ObjectData/Object[@name='CheckOpening05B_01']/Properties/Property[@name='Shape']")
        return _shape(archive.read(node[0].get("file"))).Wires[0]


def _at_zero(wire, z):
    import FreeCAD as App

    if max(abs(wire.BoundBox.ZMin - z), abs(wire.BoundBox.ZMax - z)) > EPS:
        raise ValueError("Unexpected opening reference plane")
    copy = wire.copy()
    copy.translate(App.Vector(0, 0, -z))
    return copy


def _match(wire, reference):
    import Part

    if (not wire.isClosed() or not wire.isValid() or len(wire.Edges) != 65
            or abs(Part.Face(wire).Area - 304.372549) > EPS
            or any(not isinstance(e.Curve, Part.Line) for e in wire.Edges)):
        raise ValueError("Invalid opening profile")
    # Match undirected segments, allowing reversed traversal and a different start.
    points = [(edge.Vertexes[0].Point, edge.Vertexes[-1].Point) for edge in wire.Edges]
    for edge in reference.Edges:
        a, b = edge.Vertexes[0].Point, edge.Vertexes[-1].Point
        for j, (p, q) in enumerate(points):
            if ((p.isEqual(a, EPS) and q.isEqual(b, EPS)) or (p.isEqual(b, EPS) and q.isEqual(a, EPS))):
                points.pop(j)
                break
        else:
            raise ValueError("Changed opening edge")
    if points:
        raise ValueError("Unexpected opening edges")


def _opening(shape, output):
    import FreeCAD as App
    import Part

    wires = []
    for z in (-0.6, -6, -11.4):
        loops = shape.slice(App.Vector(0, 0, 1), z)
        if len(loops) != 2 or not all(wire.isClosed() for wire in loops):
            raise ValueError("Lost 05B-01 through opening")
        wires.append(_at_zero(min(loops, key=lambda w: Part.Face(w).Area), z))
    wires[1].exportBrep(str(output))
    saved = _shape(output.read_bytes())
    for reference in [*wires, _at_zero(_cam_reference(), -12)]:
        _match(saved, reference)
    # Straight sides make horizontal span piecewise linear. Its maximum
    # occurs at a vertex height and bounds the diameter of every enclosed disc.
    sides = [(edge.Vertexes[0].Point, edge.Vertexes[-1].Point) for edge in saved.Edges]
    maximum = 0.
    for v in saved.Vertexes:
        y = v.Point.y
        xs = [p.x for p in (vertex.Point for vertex in saved.Vertexes) if p.y == y]
        xs.extend(a.x + (y - a.y) * (b.x - a.x) / (b.y - a.y)
                  for a, b in sides if min(a.y, b.y) < y < max(a.y, b.y))
        maximum = max(maximum, max(xs) - min(xs))
    if abs(maximum - 1.139885) > EPS or maximum >= 3.175:
        raise ValueError("Changed opening width")
    damaged = saved.copy()
    damaged.translate(App.Vector(0.1, 0, 0))
    try:
        _match(damaged, wires[0])
    except ValueError as exc:
        if str(exc) != "Changed opening edge":
            raise
    else:
        raise ValueError("Accepted shifted finishing template")
    box = saved.BoundBox
    return {"bounds_xy_mm": [box.XMin, box.YMin, box.XMax, box.YMax],
            "max_horizontal_span_mm": maximum, "length_mm": saved.Length,
            "measured_area_mm2": Part.Face(saved).Area, "z_mm": 0,
            "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
            "shifted_template_rejected": True}


def _planes(part, shape):
    """Classify the large stock faces and the isolated 0.04 mm projection."""
    from collections import defaultdict

    areas = defaultdict(float)
    for face in shape.Faces:
        box = face.BoundBox
        if box.ZLength <= EPS:
            areas[round(box.ZMin, 5)] += face.Area
    bottom, top, step = (-12.04, -0.04, 0.) if part in UPPER else (-12., 0., -12.04)
    if (abs(shape.BoundBox.ZMin + 12.04) > EPS or abs(shape.BoundBox.ZMax) > EPS
            or set(sorted(areas, key=areas.get, reverse=True)[:2]) != {bottom, top}
            or not 0 < areas[step] < min(areas[bottom], areas[top])):
        raise ValueError(f"{part} lost stock step")
    return {"main_faces_z_mm": [bottom, top], "step_z_mm": step,
            "step_face_area_mm2": round(areas[step], 6)}


def _pilot(row, part, shape):
    import Part

    x, y, z = row["blank_entry_xyz_mm"]
    target = (x, y, z)
    for i, axis in enumerate(part["rigid_transform"][:3]):
        coordinate = sum(a * b for a, b in zip(axis, (*row["source_entry_xyz_mm"], 1)))
        if abs(coordinate - target[i]) > EPS:
            raise ValueError(f"Pilot datum changed {row['joint_id']}")
    joint = z - 9 + 1 / math.tan(math.radians(59))
    for kind, bottom, top in ((Part.Cylinder, joint, z), (Part.Cone, z - 9, joint)):
        matches = []
        for face in shape.Faces:
            surface = face.Surface
            if not isinstance(surface, kind):
                continue
            box = face.BoundBox
            errors = (box.Center.x - x, box.Center.y - y, box.ZMin - bottom, box.ZMax - top,
                      box.XLength - 2, box.YLength - 2, abs(surface.Axis.z) - 1)
            if all(abs(e) < EPS for e in errors):
                matches.append(face)
        if len(matches) != 1:
            raise ValueError(f"Missing pilot wall or tip {row['joint_id']}")


def _compare_panel(doc, part, reference):
    import FreeCAD as App

    obj = doc.getObject(part["cad_object"])
    if not obj or not obj.Placement.isSame(obj.getGlobalPlacement(), EPS):
        raise ValueError(f"Unexpected placement for {part['part_id']}")
    panel = obj.Shape.copy()
    panel.transformShape(App.Matrix(*sum(part["rigid_transform"], [])))
    if (not panel.isValid() or len(panel.Solids) != 1
            or abs(panel.Volume - reference.Volume) > EPS
            or panel.cut(reference).Solids or reference.cut(panel).Solids):
        raise ValueError(f"Finishing reference differs from native {part['part_id']}")


def run(output_dir, doc=None):
    """Write a verified wire and a blocked review schedule in the caller's run folder."""
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    rows = schedule()
    check_schedule(rows)
    parts = _alignment()
    shapes = {key: _shape(_source(FEATURES / parts[key]["brep_file"], parts[key]["brep_sha256"]))
              for key in sorted(UPPER | LOWER | {"05B-01"})}
    if doc is not None:
        doc.recompute()
        for key, reference in shapes.items():
            _compare_panel(doc, parts[key], reference)
    dimensions = _opening(shapes["05B-01"], output / TEMPLATE)
    for step in rows["steps"]:
        key = step["part_id"]
        step.update(_planes(key, shapes[key]))
    for pilot in rows["pilots"]:
        key = pilot["part_id"]
        _pilot(pilot, parts[key], shapes[key])
        pilot["tip_z_mm"] = -9.04
    rows["dimensions"] = dimensions
    path = output / "finishing_holds.json"
    path.write_text(json.dumps(rows, indent=2, sort_keys=True) + "\n")
    saved = json.loads(path.read_bytes())
    check_schedule(saved)
    if saved != rows:
        raise ValueError("Finishing schedule round trip failed")
    return {"status": "PASS", "manufacturing": "BLOCKED", "template": TEMPLATE,
            "schedule": path.name, "schedule_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "candidate_panels_checked": len(shapes) if doc is not None else 0,
            "stock_steps": len(rows["steps"]), "datum_pilots": len(rows["pilots"]), "opening": dimensions}
