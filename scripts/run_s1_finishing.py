"""Replay S1 replacement sheets, web ends, edge drilling and former countersinks."""

import argparse
import json
import os
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZipFile

from engineering_integrity import ROOT, git
from r13.profile import CONSOLE, WHEEL_SHA256
from r14.plan import digest, require
from r15 import design, web
from run_r14 import validate as validate_r14
from run_s1 import MODELS
from run_s1 import validate as validate_frame
from run_s1_cam import FILES, inputs
from run_s1_cam import validate as validate_sheet
from s1 import end_face, rough, seat_axes
from s1 import finishing as spec


def read(path):
    require(path.is_file() and not path.is_symlink(), "Missing S1 evidence " + path.name)
    return json.loads(path.read_bytes())


def diamond(folder, record):
    files = {}
    require(set(record) == set(web.STAGES), "C diamond stages")
    for stage, row in record.items():
        part = "09B-03"
        path = folder / "Diamond" / f"{part}-{stage}.FCStd"
        files["Diamond/" + path.name] = web.digest(path)
        require(
            row["sha256"] == files["Diamond/" + path.name]
            and row["setup"] == web.datum(part, stage)
            and row["inputs"]
            == {"sheet": digest(folder / "Sheets" / rough.FILES[part]), "assembly": design.R15_SHA}
            and row["rejected"] == web.CONTROLS,
            "C diamond handoff",
        )
        web.archived(path, part, stage)
        for mode in ("saved", "recomputed"):
            result = row[mode]
            require(
                result["commands"] == (449 if stage == "Face" else 10)
                and result["stop"] == ["G0", "G0", "M5", "M0"]
                and 0 <= result["missing_land_mm3"] < 1e-4
                and 0 <= result["max_difference_mm3"] < 1e-4
                and abs(result["removed_mm3"] - web.removed(stage)) < 1e-4,
                "C diamond shape or path",
            )
    return files


def verify_motion(mark, stage, result, signature, flush=False):
    require(
        result["signature"] == signature and 0 <= result["max_difference_mm3"] < 1e-4,
        "S1 path signature or stock residual",
    )
    if stage == "Face":
        profile = result["profile"]
        require(
            result["commands"] == 737
            and 0 <= profile["nominal_residual_mm3"] < 1e-4
            and abs(result["removed_mm3"] - end_face.removed(mark)) < 1e-4
            and abs(profile["removed_mm3"] - end_face.removed(mark)) < 1e-4
            and profile["bound_mm3"] == end_face.rounding_bound(profile["quantisation_mm"])
            and abs(profile["replay_delta_mm3"]) <= profile["bound_mm3"] + 1e-7,
            "S1 face replay",
        )
        return
    # Recreate the complete drilling cycle from the measured cuts to bind the
    # report to the actual archived motions. Retain exact solved XY in evidence.
    clear = ("G0", {"Z": 12, "F": 0})
    commands = [clear, ("G90", {}), ("G98", {})]
    for words in result["cuts"]:
        commands.extend([("G0", {"X": words["X"], "Y": words["Y"], "F": 0}), ("G81", words)])
    commands.extend([("G80", {}), clear, ("G0", {"Z": 12})])
    spec.cycles(mark, stage, commands, flush)
    require(
        result["commands"] == len(commands) and spec.signature(commands) == signature,
        "S1 cycle mismatch",
    )
    if stage == "Seats":
        seat = result["seats"]
        require(
            abs(result["removed_mm3"] - seat_axes.removed(flush)) < 1e-4
            and abs(seat["signed_delta_mm3"]) < 1e-4
            and seat["boolean_tolerance_mm"] == 1e-6
            and seat["boolean_residual_mm3"] >= 0
            and seat["displacement_bound_mm3"] == seat_axes.displacement_bound(mark, commands, flush)
            and seat["boolean_residual_mm3"] + seat["displacement_bound_mm3"]
            == seat["max_difference_mm3"]
            <= result["max_difference_mm3"],
            "S1 T4 replay",
        )
    else:
        require(
            abs(result["removed_mm3"] - spec.pilot_volume()) < 1e-4
            and 0 <= result["pilot_bound_mm3"] <= result["max_difference_mm3"],
            "S1 T2 replay",
        )


def check(folder, r14, commit):
    files = {"Sheets/" + name: h for name, h in rough.validate(folder / "Sheets", r14).items()}
    modes = {"saved": {}, "recomputed": {}}
    for mark, part in spec.PARTS.items():
        name = mark + ".json"
        record = read(folder / name)
        files[name] = digest(folder / name)
        jobs = {k: stage for k, (m, stage) in spec.JOBS.items() if m == mark}
        require(
            record["part"] == part and set(record["jobs"]) == set(jobs), "Missing secondary job"
        )
        if mark == "C":
            files.update(diamond(folder, record["diamond"]))
        if mark in "AB":
            require(record["register"] == seat_axes.register(mark), "Former registration")
        else:
            require(
                record["register"] == [spec.pilot(mark, k) for k in ("Upper", "Lower")]
                and 598 < record["absent_from_old_mm3"] < 600,
                "Wrong web blank or pilot pair",
            )
        for filename, stage in jobs.items():
            path = folder / filename
            files[filename] = web.digest(path)
            row = record["jobs"][filename]
            require(
                row["sha256"] == files[filename]
                and row["tool"] == spec.STAGES[stage]
                and row["rejected"] == spec.CONTROLS + ([] if stage == "Face" else ["shallow cut"]),
                "Incomplete S1 replay or negative controls",
            )
            signature = spec.archived(path, mark, stage)
            for mode, drilling in modes.items():
                verify_motion(mark, stage, row[mode], signature)
                if stage != "Face":
                    drilling[mark, stage] = row[mode]["cuts"]
    require(
        {p.relative_to(folder).as_posix() for p in folder.rglob("*.FCStd")}
        == {k for k in files if k.endswith(".FCStd")},
        "Unexpected S1 job inventory",
    )
    joints = folder.parent / "S1/Joints.json"
    sheet = folder.parent / "Sheet06B/verified.json"
    require(
        read(joints)["commit"] == read(sheet)["commit"] == commit
        and read(joints)["saved"] == MODELS
        and read(sheet)["jobs"] == FILES,
        "Wrong S1 evidence commit or source",
    )
    pairs = {mode: spec.reconcile(read(joints)["joints"], cuts) for mode, cuts in modes.items()}
    return {
        "commit": commit,
        "manufacturing": "BLOCKED",
        "status": "PASS",
        "freecad": "1.0.0",
        "occt": "7.7.2",
        "sources": {
            "models": MODELS,
            "r15": design.R15_SHA,
            "r14": digest(r14 / "verified.json"),
            "joints": digest(joints),
            "sheet": digest(sheet),
            "wheel": WHEEL_SHA256,
        },
        "pairs": pairs,
        "files": files,
    }


def validate(folder, r14, commit):
    record = check(folder, r14, commit)
    path = folder / "verified.json"
    require(read(path) == record, "Stale S1 finishing evidence")
    return {**record["files"], path.name: digest(path)}


def launch(stage, work, folder, r14):
    scratch = work / stage
    scratch.mkdir()
    name = "rough_native.py" if stage == "Sheets" else "finish_native.py"
    env = dict(
        os.environ,
        HOME=str(scratch),
        PYTHONNOUSERSITE="1",
        QT_QPA_PLATFORM="offscreen",
        PYTHONDONTWRITEBYTECODE="1",
        NATIVE=str(ROOT / "scripts/s1" / name),
        S1_MARK=stage,
        S1_FINISH=str(folder),
        S1_ROUGH_OUT=str(folder / "Sheets"),
        S1_ROUGH_R14=str(r14),
        S1_WHEEL=str(work / "wheel"),
    )
    for key in ("PYTHONHOME", "PYTHONPATH", "LD_LIBRARY_PATH", "PYTHONOPTIMIZE"):
        env.pop(key, None)
    log = folder / (stage + ".log")
    with log.open("xb") as stream:
        proc = subprocess.run(
            [env["FREECAD_CMD"], "-c"],
            cwd=scratch,
            env=env,
            input=CONSOLE.encode(),
            stdout=stream,
            stderr=subprocess.STDOUT,
            timeout=1200,
            check=False,
        )
    require(proc.returncode == 0, f"S1 {stage} failed, see {log}")


def run(results, r14, runtime):
    inputs()
    commit = git("rev-parse", "HEAD").decode().strip()
    require(
        not git("status", "--porcelain") and not results.is_relative_to(ROOT),
        "Use clean checkout and separate results",
    )
    validate_frame(results / "S1", commit)
    validate_sheet(results / "Sheet06B", commit)
    require(
        r14.name == "R14" and read(r14 / "verified.json") == validate_r14(r14.parent),
        "Incomplete R14 inputs",
    )
    rough.inputs(r14)
    wheel = runtime / "shapely.whl"
    require(
        digest(wheel) == WHEEL_SHA256 and digest(design.CANDIDATE) == design.R15_SHA,
        "Changed S1 reference",
    )
    folder = results / "S1Finishing"
    (folder / "Sheets").mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="maryport-finishing-") as temp:
        work = Path(temp)
        with ZipFile(wheel) as z:
            z.extractall(work / "wheel")
        with ThreadPoolExecutor(max_workers=3) as workers:

            def start(stage):
                return workers.submit(launch, stage, work, folder, r14)

            sheets, a, b = [start(k) for k in ("Sheets", "A", "B")]
            sheets.result()
            rough.replay(folder / "Sheets", r14)
            rough.validate(folder / "Sheets", r14)
            for worker in (start("C"), start("D"), a, b):
                worker.result()
    require(
        git("rev-parse", "HEAD").decode().strip() == commit and not git("status", "--porcelain"),
        "Checkout changed during finishing replay",
    )
    record = check(folder, r14, commit)
    (folder / "verified.json").write_text(json.dumps(record, indent=2, allow_nan=False) + "\n")
    validate(folder, r14, commit)
    print(
        "PASS: S1 two replacement sheets, C diamond, two web ends, 28 head seats and four matched pilots"
    )
    print("BLOCKED: manufacturing release")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    parser.add_argument("--runtime", required=True, type=Path)
    parser.add_argument(
        "--r14", type=Path, help="Existing verified R14 inputs for an isolated local replay"
    )
    args = parser.parse_args()
    run(
        args.results.resolve(), (args.r14 or args.results / "R14").resolve(), args.runtime.resolve()
    )
