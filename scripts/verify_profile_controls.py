"""Check saved R12 profiles against the retained package and independent tab schedules.

This is a preservation check. The native and layered cutting simulations run separately.
"""

import argparse
import csv
import hashlib
import io
import json
import struct
import sys
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from verify_cam_import import local_path


PACKAGE = Path(__file__).resolve().parents[1] / "sources/R12/nine-sheet-holding-tabs"
ARCHIVE = PACKAGE / "Maryport_R12_Nine_Sheets_Holding_Tabs.zip"
ARCHIVE_SHA256 = "7a3505907e8a5c03b74cade0254a4a3137cdc0a19414d75e9ed341bb44cf68a4"
TAB_TYPES = ("Tabs", "InnerTabs")
CONTROLLED = (*TAB_TYPES, "Kerfs")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def reference_archive():
    data = ARCHIVE.read_bytes()
    require(hashlib.sha256(data).hexdigest() == ARCHIVE_SHA256, "R12 reference ZIP has changed")
    return ZipFile(io.BytesIO(data))


def tab_schedules(archive):
    """Index the original schedules by project and native operation ID."""
    schedules = defaultdict(dict)
    csv_data = archive.read("Maryport_R12_Tab_Coordinates.csv").decode("utf-8-sig")
    for row in csv.DictReader(io.StringIO(csv_data)):
        project = row["FreeCAD project"]
        # Trial part IDs include a stock prefix, e.g. "08D-03 CouponA".
        part = row["Part ID"].split()[-1]
        name = "Tabs" + part.replace("-", "_")
        points = schedules[project].setdefault(name, [])
        require(int(row["Holding tab"]) == len(points) + 1, f"{name}: invalid tab order")
        points.append((float(row["Tool centre X (mm)"]), float(row["Tool centre Y (mm)"]), -12.0))
        dimensions = (row["Width setting (mm)"], row["Height (mm)"], row["Ramp (degrees)"])
        require(dimensions == ("8", "2", "45"), f"{name}: unexpected R12 tab specification")
    for job in json.loads(archive.read("Approved_Openings.json"))["projects"]:
        for entry in job["openings"]:
            schedules[job["path"]][entry["operation"]] = list(map(tuple, entry["native_tabs_xyz"]))
    return schedules


def prop(obj, key):
    nodes = obj.findall(f"./Properties/Property[@name='{key}']")
    require(len(nodes) == 1 and len(nodes[0]) > 0, f"{obj.get('name')}: missing or duplicate {key}")
    return nodes[0][0]


def operations(archive):
    require(len(set(archive.namelist())) == len(archive.namelist()), "Duplicate FCStd member")
    items = ET.fromstring(archive.read("Document.xml")).findall("./ObjectData/Object")
    objects = {obj.attrib["name"]: obj for obj in items}
    require(len(objects) == len(items), "Duplicate FreeCAD object")
    group = objects[prop(objects["Job"], "Operations").attrib["value"]]
    order = [link.attrib["value"] for link in prop(group, "Group")]
    return objects, [name for name in order if name.startswith(CONTROLLED)]


def check_tabs(archive, obj, points):
    name = obj.attrib["name"]
    for field, expected in (("Width", 8), ("Height", 2), ("Angle", 45)):
        require(float(prop(obj, field).attrib["value"]) == expected, f"{name}: changed tab {field}")
    disabled = prop(obj, "Disabled")
    require(disabled.get("count") == "0" and len(disabled) == 0, f"{name}: disabled tab")
    active = obj.find("./Properties/Property[@name='Active']/*")
    require(active is None or active.get("value") == "true", f"{name}: inactive tab operation")
    raw = archive.read(prop(obj, "Positions").attrib["file"])
    require(len(raw) == 4 + 24 * len(points) and struct.unpack_from("<I", raw)[0] == len(points),
            f"{name}: changed tab count")
    for index, (actual, expected) in enumerate(zip(struct.iter_unpack("<ddd", raw[4:]), points, strict=True), 1):
        # Outside coordinates are published to six decimals. Inner coordinates retain full precision.
        if name.startswith("Tabs"):
            actual = (round(actual[0], 6), round(actual[1], 6), actual[2])
        require(actual == expected, f"{name}: tab {index} differs from scheduled position")


def compare_fields(ref, obj, *fields):
    """Compare values and linked geometry, independent of XML indentation."""
    for field in fields:
        expected = [(node.tag, node.attrib) for node in prop(ref, field).iter()]
        actual = [(node.tag, node.attrib) for node in prop(obj, field).iter()]
        require(actual == expected, f"{ref.get('name')}: changed {field}")


def compare_path(source, candidate, ref, obj):
    name = ref.attrib["name"]
    compare_fields(ref, obj, "Placement", "Base", "ToolController")
    if name.startswith(TAB_TYPES):
        compare_fields(ref, obj, "PartID", "Radius", "SegmentationFactor")
    else:
        compare_fields(ref, obj, "Active", "FinalDepth", "StepDown", "OpToolDiameter")
    saved = candidate.read(prop(obj, "Path").attrib["file"])
    original = source.read(prop(ref, "Path").attrib["file"])
    require(saved == original, f"{name}: saved cutter path differs from R12")


def check_job(source, candidate, schedule):
    original, expected = operations(source)
    objects, order = operations(candidate)
    require(order == expected, "Changed tab or kerf operation inventory or order")
    require({n for n in order if n.startswith(TAB_TYPES)} == set(schedule),
            "Tab operations do not match the R12 schedule")
    for name in order:
        ref, obj = original[name], objects[name]
        if name.startswith(TAB_TYPES):
            check_tabs(candidate, obj, schedule[name])
            base = prop(ref, "Base").attrib["value"]
            compare_path(source, candidate, original[base], objects[base])
        else:
            # KerfsA, B and C use independent sets of editable slot centres.
            for target in {edge.attrib["obj"] for edge in prop(ref, "Base")}:
                compare_fields(original[target], objects[target], "Placement")
                original_shape = source.read(prop(original[target], "Shape").attrib["file"])
                actual_shape = candidate.read(prop(objects[target], "Shape").attrib["file"])
                require(original_shape == actual_shape, f"{name}: changed slot centre geometry")
        compare_path(source, candidate, ref, obj)
    return {
        "outer_tabs": sum(len(points) for name, points in schedule.items() if name.startswith("Tabs")),
        "inner_tabs": sum(len(points) for name, points in schedule.items() if name.startswith("InnerTabs")),
        "kerf_operations": sum(name.startswith("Kerfs") for name in order),
    }


def verify(candidate_root):
    jobs = []
    with reference_archive() as archive:
        schedules = tab_schedules(archive)
        actual = {p.relative_to(candidate_root).as_posix() for p in candidate_root.rglob("*.FCStd")}
        require(actual == set(schedules), "Expected the R12 sheet and trial document inventory")
        for path, schedule in sorted(schedules.items()):
            data = local_path(candidate_root, path).read_bytes()
            try:
                with ZipFile(io.BytesIO(archive.read(path))) as source, ZipFile(io.BytesIO(data)) as candidate:
                    counts = check_job(source, candidate, schedule)
            except (KeyError, ValueError, BadZipFile, ET.ParseError) as exc:
                raise ValueError(f"{path}: {exc}") from exc
            jobs.append({"path": path, "sha256": hashlib.sha256(data).hexdigest(), **counts})
    totals = {k: sum(job[k] for job in jobs) for k in ("outer_tabs", "inner_tabs", "kerf_operations")}
    require(len(jobs) == 35 and totals == {"outer_tabs": 1274, "inner_tabs": 164, "kerf_operations": 6},
            "Incomplete R12 profile coverage")
    return {"status": "PASS", "archive_sha256": ARCHIVE_SHA256, "jobs": jobs, "totals": totals}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, default=PACKAGE / "files")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    try:
        result = verify(args.candidate)
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            with args.report.open("x", encoding="utf-8") as stream:
                json.dump(result, stream, indent=2)
                stream.write("\n")
    except (OSError, ValueError, BadZipFile) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    print("PASS: R12 profiles, 1,274 outside and trial tabs, 164 inner tabs and six kerf operations")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
