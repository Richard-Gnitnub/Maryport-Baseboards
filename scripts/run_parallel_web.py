"""Fresh, commit-bound parallel web replay. Geometry and digital evidence only."""

import argparse
import json
import math
import os
import secrets
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from engineering_integrity import git, read
from parallel_web import criteria, spacing
from parallel_web.preserve import inventory
from run_assembly_regression import IMAGE_SHA256, WHEEL_SHA256, verified_runtime
from web07.limits import CANDIDATE as PARENT
from web07.limits import MODEL as SOURCE
from web07.limits import ROOT, check_stations, need

MODEL = ROOT / "sources/ParallelWeb/Curves_Assembly.FCStd"
CANDIDATE = "d846febc4a678170df83048b88ce34d7991b760e0be22118bd397a59a5720d17"
INPUTS = {
    str(SOURCE.relative_to(ROOT)): PARENT,
    str(MODEL.relative_to(ROOT)): CANDIDATE,
    "docs/c2-parallel/C2A-Web08-parallel.svg": "a6297b48029454b79a3820efe58004a275414318d39eed3e7c8bbfeaf4ba73fe",
    "docs/c2-parallel/C2A-Web08-parallel.json": "b67321e78042c99f51ce10ffbc7b944ab52f5004990e4b89751fd04a3b6723ba",
    "scripts/web07/viewer/native.py": "af25355b4b7d0db88907b9a542911283310408f03529c264088f20d1fe64b837",
    "sources/ParallelWeb/Curves.html": "bbcc10b30adf2ab26b5fd10d4185442048c6df22bb459db94e9db9040a682146",
}
TASKS = (
    "access",
    "rebuild",
    "clearance",
    "joints",
    "interfaces",
    "inventory",
    "spacing",
)


def check_archives(parent, assembly):
    objects, shapes = inventory(parent)
    need(inventory(assembly) == (objects, shapes), "Reassigned assembly geometry")
    changed = {
        name
        for name, file in shapes.items()
        if assembly.read(file) != parent.read(file)
    }
    need(changed == criteria.PARTS, "Unexpected or missing native edit")
    return len(shapes) - len(changed)


def inputs():
    for name, digest in INPUTS.items():
        need(sha256(read(ROOT, name)).hexdigest() == digest, "Changed input " + name)
    with ZipFile(SOURCE) as parent, ZipFile(MODEL) as assembly:
        need(check_archives(parent, assembly) == 370, "Retained BReps")


def identity(task, commit, nonce):
    return {
        "task": task,
        "commit": commit,
        "run": nonce,
        "model": CANDIDATE,
        "parent": PARENT,
        "freecad": "1.1.4",
        "occt": "7.8.1",
        "recomputation": "PASS",
        "status": "PASS",
        "manufacturing": "BLOCKED",
    }


def verify_records(records, commit, nonce):
    need(set(records) == set(TASKS), "Missing native evidence")
    results = {}
    for task, data in records.items():
        meta = identity(task, commit, nonce)
        need(
            data.keys() == meta.keys() | {"result"}
            and all(data[k] == v for k, v in meta.items())
            and data["result"],
            "Stale or failed " + task,
        )
        results[task] = data["result"]
    return results


def check_results(data):
    spacing.validate(data["spacing"])
    need(
        data["inventory"]
        == {
            "objects": 651,
            "physical": 340,
            "guides": 35,
            "groups": 63,
            "unchanged_physical": 334,
            "changed": sorted(criteria.PARTS),
        },
        "Native inventory",
    )
    need(
        data["interfaces"]
        == {
            "support": {"legs": 22, "corner_risers": 70},
            "collar_pilots": 126,
            "openings": 149,
            "routes": 23,
        },
        "Interface inventory",
    )
    need(
        data["rebuild"] == {"objects": 651, "shapes": 376, "regeneration": "PASS"},
        "Incomplete rebuild",
    )
    pairs = data["clearance"]
    need(
        pairs["total"] == 2025
        and pairs["compared"] > 0
        and pairs["new"] == 0
        and set(pairs["door"]) == {"LipWall", "LipWell"},
        "Interference coverage",
    )
    need(
        len(pairs["inherited"]) == 2
        and {tuple(r[:2]) for r in pairs["inherited"]}
        == {
            ("Module_C2AJoinS1_C2_1", "Module_C2A" + side + "Former")
            for side in ("Upper", "Lower")
        }
        and all(
            0 < a < 0.001 and 0 < b <= a + 1e-5 for _, _, a, b in pairs["inherited"]
        ),
        "Interference evidence",
    )
    joint = data["joints"]
    criteria.accept(joint["local"]["row"])
    need(
        joint["local"]["controls"]
        == [
            "missing tab",
            "shifted rear pilot",
            "shallow half-lap",
            "blocked wiring",
            "lower rebate remnants",
        ],
        "Missing controls",
    )
    counts = {
        "C1A": (9, 9),
        "C1B": (6, 6),
        "C2A": (9, 11),
        "C2B": (9, 9),
        "C3A": (5, 5),
        "C3B": (5, 6),
    }
    expected = {
        m + l: k
        for m, values in counts.items()
        for l, k in zip(("Upper", "Lower"), values, strict=True)
    }
    need(
        joint["slots"] == expected and joint["edges"].keys() == expected.keys(),
        "Socket inventory",
    )
    fix = data["access"]
    need(
        fix["status"] == "PASS"
        and fix["total"] == 424
        and set(fix["plates"]) == {"S1", "C2A", "C3B"}
        and all(
            math.dist(a, b) < 1e-5
            for a, b in zip(
                fix["rear"],
                [[0, 667.5, 1426.75], [0, 702.623312, 1426.75]],
                strict=True,
            )
        ),
        "Access evidence",
    )
    rows = joint["rows"]
    need(rows.keys() == fix["axes"].keys(), "Missing fixing")
    for key, row in rows.items():
        axis = fix["axes"][key]
        need(
            row["seat_mm"] == axis["seat_mm"]
            and axis["pilot_xy_mm"] == row["seat_mm"][:2]
            and abs(row["screw"] - axis["screw"]) < 1e-5
            and row["setback"]
            == joint["edges"][key[:3] + key[5:]]["inset_mm"][key[3:5]],
            "Fixing mismatch " + key,
        )
    for layer, x, z in (("Upper", 576.027027, 1450), ("Lower", 568.027027, 1350)):
        need(
            math.dist(rows["C2A08" + layer]["seat_mm"], [x, 702.623312, z]) < 1e-5,
            "Web 08 seat",
        )
    check_stations(
        {k: {**row, "access": fix["axes"][k]["access"]} for k, row in rows.items()}
    )
    need(sum(len(row["fingers"]) for row in rows.values()) == 58, "End contacts")


def manifest(folder, commit, nonce):
    from parallel_web.viewer.build import render

    raw = {k + ".json": read(folder, k + ".json") for k in (*TASKS, "view")}
    data = verify_records(
        {k: json.loads(raw[k + ".json"]) for k in TASKS}, commit, nonce
    )
    check_results(data)
    need(
        render(json.loads(raw["view.json"]), CANDIDATE)
        == read(ROOT, "sources/ParallelWeb/Curves.html"),
        "Viewer differs from recomputation",
    )
    return {
        "commit": commit,
        "run": nonce,
        "inputs": INPUTS,
        "appimage": IMAGE_SHA256,
        "wheel": WHEEL_SHA256,
        "reports": {k: sha256(v).hexdigest() for k, v in raw.items()},
        "design": "PASS",
        "cam": "NOT RUN",
        "manufacturing": "BLOCKED",
    }


def validate(folder, commit):
    inputs()
    raw = read(folder, "Verified.json")
    saved = json.loads(raw)
    need(
        not folder.is_symlink()
        and len(saved["run"]) == 32
        and saved == manifest(folder, commit, saved["run"]),
        "Stale parallel web results",
    )
    return {**saved["reports"], "Verified.json": sha256(raw).hexdigest()}


def checkout():
    need(not git("status", "--porcelain"), "Need a clean checkout")
    inputs()
    return git("rev-parse", "HEAD").decode().strip()


def run(output, runtime):
    commit = checkout()
    nonce = secrets.token_hex(16)
    output.mkdir(parents=True, exist_ok=False)
    with TemporaryDirectory(prefix="maryport-parallel-web-") as tmp:
        work = Path(tmp)
        usr = verified_runtime(runtime, work).parent / "usr"

        def worker(task):
            cwd = work / task
            cwd.mkdir()
            env = {
                "HOME": str(cwd),
                "PATH": os.environ["PATH"],
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONNOUSERSITE": "1",
                "PYTHONPATH": os.pathsep.join(
                    map(str, (ROOT / "scripts", usr / "lib", work / "wheel"))
                ),
                "LD_LIBRARY_PATH": str(usr / "lib"),
                "S1_OUT": str(cwd),
                "R15_OUT": str(cwd),
                "LANG": "C.UTF-8",
            }
            log = output / (task + ".log")
            with log.open("x") as out:
                result = subprocess.run(
                    [
                        usr / "bin/python",
                        "-B",
                        ROOT / "scripts/parallel_web/verify.py",
                        task,
                        commit,
                        nonce,
                    ],
                    cwd=cwd,
                    env=env,
                    stdout=out,
                    stderr=subprocess.STDOUT,
                    check=False,
                )
            need(not result.returncode, task + " failed " + log.read_text()[-1200:])
            if task == "interfaces":
                with log.open("a") as out:
                    subprocess.run(
                        [
                            usr / "bin/python",
                            "-B",
                            ROOT / "scripts/web07/viewer/native.py",
                            MODEL,
                            CANDIDATE,
                            output / "view.json",
                        ],
                        check=True,
                        cwd=ROOT,
                        env=env,
                        stdout=out,
                        stderr=subprocess.STDOUT,
                    )
            shutil.copyfile(cwd / (task + ".json"), output / (task + ".json"))
            print("PASS", task, flush=True)

        with ThreadPoolExecutor(
            max_workers=min(7, len(os.sched_getaffinity(0)))
        ) as pool:
            list(pool.map(worker, TASKS))
    need(checkout() == commit, "Checkout changed during replay")
    with (output / "Verified.json").open("x") as stream:
        json.dump(manifest(output, commit, nonce), stream, indent=2, allow_nan=False)
    validate(output, commit)
    print("PASS parallel web design", commit, "Manufacturing BLOCKED")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--runtime", required=True, type=Path)
    args = parser.parse_args()
    run(args.output.resolve(), args.runtime.resolve())
