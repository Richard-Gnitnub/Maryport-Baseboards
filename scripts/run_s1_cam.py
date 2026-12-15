"""Build both 06B fixes, reopen the committed copies and replay saved and solved cuts."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

from engineering_integrity import ROOT, check_inputs, git, require
from r13.profile import CONSOLE, WHEEL_SHA256
from r14.plan import digest
from run_s1 import MODELS, SOURCE
from s1 import blank, sheet, slot_motion, sockets, sweep
from verify_profile_controls import operations, prop

FILES = {
    "Maryport_06B_Original_4.FCStd": "f1272c00026c30b2e11dc62a4fcc3e501f92d3ad0d5a3f7f24ee98de0e4fd035",
    "Maryport_06B_S1_8.FCStd": "638e3cd9452917fdfc1e5b4ae3514a195cf31d34838a3e7a03ecbbfa76907138",
}
JOBS = SOURCE / "CAM"


def inputs():
    check_inputs()
    inventory = json.loads((ROOT / "baselines/R12/holding_tabs_manifest.json").read_bytes())[
        "files"
    ]
    require(
        len(inventory) == 324
        and all(digest(sockets.BASE / f["path"]) == f["sha256"] for f in inventory),
        "Locked R12 input changed",
    )
    require({name: digest(SOURCE / name) for name in MODELS} == MODELS, "Changed S1 assembly")
    require(
        set(sheet.FILES.values()) == set(FILES)
        and all(digest(JOBS / name) == sha for name, sha in FILES.items()),
        "06B job identity",
    )


def archive(path, trial):
    """Resolve paths through the actual two active operation groups."""
    paths = {}
    with ZipFile(path) as z:
        objects, _ = operations(z)
        for job, expected in [("JobFixture", list(sockets.PLAN[:3])), ("Job", sheet.order(trial))]:
            group = objects[prop(objects[job], "Operations").attrib["value"]]
            order = [e.attrib["value"] for e in prop(group, "Group").iter("Link")]
            require(order == expected, "06B fixture, socket or profile order")
            for key in order:
                op = objects[key]
                active = op.find("Properties/Property[@name='Active']/*")
                require(active is None or active.attrib["value"] == "true", "Inactive 06B cut")
                paths[key] = z.read(prop(op, "Path").attrib["file"]).decode()
    return paths


def through(path, trial):
    """Use the retained independent area and floor-coverage gates for every bore."""
    sys.path.insert(0, str(sockets.BASE / "Regression"))
    try:
        from bore_regression import verify_project
    finally:
        sys.path.pop(0)
    job = sockets.register()[0]
    job["path"] = path.name
    if trial:
        for x, y in sheet.additions():
            job["approved_bore_operations"][0]["bores"].append(
                {"x_mm": x, "y_mm": y, "diameter_mm": 3.5, "bottom_z_mm": -12}
            )
    report = verify_project(path.parent, job)
    require(report["passed"], f"06B clearance bores {report.get('failure')}")
    return report["operations"]


def slot_report(paths, trial):
    return sweep.verify({k: paths[sheet.operation(k)] for k in slot_motion.centres(trial)}, trial)


def verify_copy(path, trial, native):
    saved = archive(path, trial)
    solved = native["solved"]
    sheet.check_sequence(saved, trial)
    sheet.check_sequence(solved, trial)
    sheet.compare(saved, solved)
    require(sorted(native["models"]) == list(sockets.PARTS), "Sheet model inventory")
    measurements = slot_report(saved, trial)
    require(measurements == slot_report(solved, trial), "06B recomputation changed stock removal")
    result = blank.replay(
        path, trial, sheet.order(trial), native["inner"], native.get("boundaries", {})
    )
    return {
        "sweep": measurements,
        "stock": result,
        "holes": through(path, trial),
        "inner": native["inner"],
        "saved": {k: sha256(raw.encode()).hexdigest() for k, raw in saved.items()},
        "recomputed": {k: sha256(raw.encode()).hexdigest() for k, raw in solved.items()},
    }


def validate_job(row, trial):
    name = sheet.FILES[trial]
    n = 8 if trial else 4
    require(
        row["stock"]["sha256"] == FILES[name]
        and row["stock"]["passed"]
        and row["stock"]["active_operation_names"] == sheet.order(trial)
        and len(row["stock"]["cut_layers"]) == 7
        and len(row["stock"]["fixture_stage"]["screws"]) == 6
        and len(row["stock"]["perimeters"]) == len(row["stock"]["approved_openings"]) == 2,
        "06B stock evidence",
    )
    require(
        len(row["holes"]) == 1
        and row["holes"][0]["bores_checked"] == 20 + n
        and row["holes"][0]["minimum_floor_coverage"] >= 0.983,
        "06B missing clearance bores",
    )
    if trial:
        blank.bridges.verify(row["inner"])
    paths = archive(JOBS / name, trial)
    require(
        row["saved"] == {k: sha256(raw.encode()).hexdigest() for k, raw in paths.items()}
        and row["recomputed"].keys() == paths.keys(),
        "06B stored motions",
    )
    for k in slot_motion.centres(trial):
        op = sheet.operation(k)
        require(row["recomputed"][op] == row["saved"][op], "06B solved slot motion")
    require(
        row["sweep"] == slot_report(paths, trial) and row["sweep"]["slot_count"] == n,
        "Incomplete 06B socket evidence",
    )


def validate(folder, commit):
    inputs()
    hashes = {}

    def read(name):
        path = folder / name
        require(path.is_file() and not path.is_symlink(), "Missing 06B evidence")
        hashes[name] = digest(path)
        return json.loads(path.read_bytes())

    info = read("verified.json")
    require(
        info["commit"] == commit
        and info["manufacturing"] == "BLOCKED"
        and info["jobs"] == FILES
        and info["source"] == sockets.R12
        and info["models"] == MODELS
        and info["wheel"] == WHEEL_SHA256
        and info["freecad"] == "1.0.0"
        and info["occt"] == "7.7.2",
        "06B stale evidence",
    )
    for trial, name in sheet.FILES.items():
        row = read(name + ".json")
        validate_job(row, trial)
        require(hashes[name + ".json"] == info["reports"][name], "06B evidence hash")
        require(row["rebuilt_sha256"] == digest(folder / name), "06B rebuilt job identity")
        hashes[name] = row["rebuilt_sha256"]
    return hashes


def run(output, runtime):
    inputs()
    commit = git("rev-parse", "HEAD").decode().strip()
    require(
        not git("status", "--porcelain") and not output.is_relative_to(ROOT),
        "Clean checkout and fresh external output required",
    )
    output.mkdir()
    wheel = runtime / "shapely.whl"
    require(digest(wheel) == WHEEL_SHA256, "Unknown assembly wheel")
    reports = {}
    with tempfile.TemporaryDirectory(prefix="maryport-06B-") as scratch:
        work = Path(scratch)
        with ZipFile(wheel) as z:
            z.extractall(work / "wheel")
        env = dict(
            os.environ,
            HOME=scratch,
            QT_QPA_PLATFORM="offscreen",
            PYTHONNOUSERSITE="1",
            PYTHONDONTWRITEBYTECODE="1",
            S1_OUT=str(work / "jobs"),
            S1_WHEEL=str(work / "wheel"),
            NATIVE=str(ROOT / "scripts/s1/cam_native.py"),
        )
        for k in ("PYTHONHOME", "PYTHONPATH", "PYTHONOPTIMIZE", "LD_LIBRARY_PATH"):
            env.pop(k, None)
        folder = work / "jobs"
        folder.mkdir()
        log = output / "FreeCAD.log"
        with log.open("xb") as stream:
            process = subprocess.run(
                [env["FREECAD_CMD"], "-c"],
                cwd=work,
                env=env,
                input=CONSOLE.encode(),
                stdout=stream,
                stderr=subprocess.STDOUT,
                timeout=1200,
                check=False,
            )
        require(process.returncode == 0, f"FreeCAD failed, see {log}")
        for trial, name in sheet.FILES.items():

            def results(mode, name=name):
                return json.loads((folder / (name + "." + mode + ".json")).read_bytes())

            built, stored = results("built"), results("retained")
            sheet.compare(archive(folder / name, trial), archive(JOBS / name, trial))
            sheet.compare(built["solved"], stored["solved"])
            require(
                built.get("boundaries") == stored.get("boundaries")
                and built["inner"] == stored["inner"],
                "Changed 06B registration",
            )
            row = verify_copy(JOBS / name, trial, stored)
            row["rebuilt_sha256"] = digest(folder / name)
            out = output / (name + ".json")
            out.write_text(json.dumps(row, indent=2, allow_nan=False) + "\n")
            reports[name] = digest(out)
            (output / name).write_bytes((folder / name).read_bytes())
    require(
        not git("status", "--porcelain") and git("rev-parse", "HEAD").decode().strip() == commit,
        "Checkout changed",
    )
    info = {
        "commit": commit,
        "source": sockets.R12,
        "models": MODELS,
        "jobs": FILES,
        "wheel": WHEEL_SHA256,
        "freecad": "1.0.0",
        "occt": "7.7.2",
        "reports": reports,
        "manufacturing": "BLOCKED",
    }
    (output / "verified.json").write_text(json.dumps(info, indent=2) + "\n")
    validate(output, commit)
    print("PASS: 06B original 4/4 and S1 trial 8/8 sockets, saved and recomputed at eight depths")
    print("BLOCKED: manufacturing release")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--runtime", type=Path, required=True)
    args = parser.parse_args()
    run(args.output.resolve(), args.runtime.resolve())
