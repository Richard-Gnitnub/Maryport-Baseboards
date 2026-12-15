"""Independent stock and schedule verification against locked R12 fixture data."""
import hashlib
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "sources/R12/nine-sheet-holding-tabs/files"
sys.path.insert(0, str(ROOT / "scripts"))
from verify_profile_controls import (check_tabs, compare_fields, operations, reference_archive,
                                     require, tab_schedules)


def replay(output, workers):
    # Import R12 code only after profile.py has verified all source hashes.
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(SOURCE / "Regression"))
    from stock_regression import group_openings, run_one

    fixtures = json.loads((SOURCE / "FixturePlan.json").read_text())["jobs"]
    openings, _ = group_openings(SOURCE / "Approved_Openings.json")
    units = []
    with reference_archive() as package:
        schedules = tab_schedules(package)
        for fixture in fixtures:
            name = fixture["path"]
            if not name.startswith("Sheet_"):
                continue
            path = output / name.replace("R12_", "R13_")
            schedule = schedules[name]
            with ZipFile(path) as candidate, ZipFile(SOURCE / name) as source:
                original, expected = operations(source)
                objects, order = operations(candidate)
                require(order == expected and set(order) == set(schedule), f"{name} tab inventory")
                for key in order:
                    check_tabs(candidate, objects[key], schedule[key])
                    compare_fields(original[key], objects[key], "Base", "PartID", "ToolController",
                                   "Radius", "SegmentationFactor")
            units.append((name, path.read_bytes(), fixture, openings.get(name, [])))
    require(len(units) == 32, "Incomplete sheet fixture inventory")
    with ProcessPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(run_one, units))
    for row, unit in zip(results, units, strict=True):
        require(row["passed"], f"{row['path']} {row.get('failure')}")
        require(row["sha256"] == hashlib.sha256(unit[1]).hexdigest(), "Stock input changed")
        require(row["perimeters"] and row["fixture_stage"]["screws"], "Missing perimeter or fixture checks")
        require(len(row["approved_openings"]) == len(unit[3]), "Missing opening")
        row["path"] = row["path"].replace("R12_", "R13_")
    report = {"jobs": results, "status": "PASS", "manufacturing": "BLOCKED"}
    with (output / "profile-stock.json").open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
    return results


def saved_screen(output):
    """Read the actual stored active path, separately from FreeCAD's live path."""
    if __package__:
        from .profile_checks import RESIDUALS, WITNESSES, check_material, point_clearance, read_segments
    else:
        from profile_checks import RESIDUALS, WITNESSES, check_material, point_clearance, read_segments
    from verify_profile_controls import prop

    holds = {}
    hashes = {}
    for key in sorted(WITNESSES.keys() | RESIDUALS.keys()):
        file = output / f"Sheet_{key[:2]}/Maryport_R13_{key[:3]}_Tabs.FCStd"
        hashes[str(file.relative_to(output))] = hashlib.sha256(file.read_bytes()).hexdigest()
        with ZipFile(file) as archive:
            objects, active = operations(archive)
            name = "Tabs" + key.replace("-", "_")
            require(name in active, f"{key} missing saved profile")
            op = objects[name]
            controller = objects[prop(op, "ToolController").get("value")]
            tool = objects[prop(controller, "Tool").get("value")]
            require(float(prop(tool, "Diameter").get("value")) == 3.175, f"{key} wrong cutter")
            segments = read_segments(archive.read(prop(op, "Path").get("file")).decode())
        if key in WITNESSES:
            check_material(key, segments)
        if key in RESIDUALS:
            point = (*RESIDUALS[key], -6)
            clearance = point_clearance(segments, *point)
            require(clearance > 0, f"{key} changed residual, review required")
            holds[key] = {"xyz_mm": point, "outside_pass_clearance_mm": round(clearance, 6),
                          "disposition": "see separate web relief replay" if key == "02D-03"
                          else "BLOCKED pending finishing method"}
    result = {"status": "PASS", "manufacturing": "BLOCKED", "sha256": hashes,
              "saved_material_points": sum(map(len, WITNESSES.values())), "exterior_residuals": holds}
    with (output / "profile-holds.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
    return result


if __name__ == "__main__":
    saved_screen(Path(sys.argv[1]))
