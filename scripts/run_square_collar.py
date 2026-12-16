"""Fresh, commit-bound square collar replay. Geometry and digital evidence only."""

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

from curves.accept import edges
from engineering_integrity import git, read
from parallel_web import spacing
from run_assembly_regression import IMAGE_SHA256, WHEEL_SHA256, verified_runtime
from square_collar import criteria
from square_collar.criteria import CANDIDATE, MODEL, PARENT
from web07.limits import ROOT, check_stations, need

INPUTS = {
    **criteria.REFERENCES,
    str(MODEL.relative_to(ROOT)): CANDIDATE,
    "sources/SquareCollar/Curves.html": "9801ab5971d14834d6a8b7582c97f7175a4a355995367c33a425dadb646c6e69",
    "scripts/square_collar/viewer/native.py": "bb65282fb2ff3f704eb40bcb710ad76a410f42a36d4824d6ee91475fb22ff561",
}
TASKS = (
    "access",
    "corners",
    "rebuild",
    "clearance",
    "joints",
    "interfaces",
    "inventory",
    "spacing",
)


def inputs():
    criteria.locked(INPUTS)
    need(set(criteria.archive()) == criteria.PARTS, "Incomplete native edits")


def identity(task, commit, nonce):
    return {
        "task": task,
        "approval": criteria.APPROVAL,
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
            "objects": 647,
            "shapes": 372,
            "guides": 35,
            "groups": 63,
            "unchanged": 362,
            "changed": sorted(criteria.PARTS),
            "retired": sorted(criteria.REMOVED),
        },
        "Inventory",
    )
    need(
        data["rebuild"] == {"objects": 647, "shapes": 372, "regeneration": "PASS"},
        "Regeneration",
    )
    need(
        data["interfaces"]
        == {
            "bearing": {"legs": 22, "corner_risers": 70},
            "retained": 114,
            "retired": sorted(criteria.PILOTS),
            "openings": 149,
            "routes": 23,
        },
        "Interfaces",
    )
    corners = data["corners"]
    need(corners.keys() == criteria.SITES.keys(), "Corner inventory")
    for key, site in corners.items():
        criteria.dimensions(key, site["measurements"])
        need(site["rejected"] == criteria.CONTROLS, "Native controls")
    clear = data["clearance"]
    need(
        clear["pairs"] == 3315
        and clear["direct"] > 0
        and clear["new"] == 0
        and set(clear["door"]) == {"LipWell", "LipWall"}
        and all(0 < v < 500 for v in clear["door"].values()),
        "Clearance coverage",
    )
    permitted = {
        f"Module_{k}{cheek} / Module_{k}{layer}Former"
        for k, (_, cheek, *_) in criteria.SITES.items()
        for layer in ("Upper", "Lower")
    }
    permitted.update(
        f"Module_C1A{layer}Former / Module_C1AWeb02_1" for layer in ("Upper", "Lower")
    )
    need(
        clear["inherited"].keys() == permitted
        and all(
            0 < old < 0.001 and 0 < new <= old + 1e-5
            for old, new in clear["inherited"].values()
        ),
        "Prior seam contacts",
    )
    access = data["access"]
    axes = access["axes"]
    need(
        {k: v for k, v in access.items() if k != "axes"}
        == {
            "status": "PASS",
            "retained": 390,
            "curved": 30,
            "total": 420,
            "diamonds": 3,
            "arms": 12,
            "flange_drivers": 8,
            "blocked_after_B": 8,
            "leg_drivers": 8,
        },
        "Tool access",
    )
    joints = data["joints"]
    edges(joints["edges"])
    counts = {
        "C1A": (9, 9),
        "C1B": (6, 6),
        "C2A": (9, 11),
        "C2B": (9, 9),
        "C3A": (5, 5),
        "C3B": (5, 6),
    }
    need(
        joints["counts"]
        == {
            k + l: n
            for k, values in counts.items()
            for l, n in zip(("Upper", "Lower"), values, strict=True)
        },
        "Socket inventory",
    )
    rows = joints["stations"]
    need(rows.keys() == axes.keys(), "Missing web axes")
    for key, row in rows.items():
        axis = axes[key]
        need(
            axis["seat_mm"] == row["seat"]
            and axis["pilot_xy_mm"] == row["seat"][:2]
            and abs(axis["screw"] - row["screw"]) < 1e-5
            and row["setback"]
            == joints["edges"][key[:3] + key[5:]]["inset_mm"][key[3:5]],
            "Joint evidence " + key,
        )
    check_stations({k: {**r, "access": axes[k]["access"]} for k, r in rows.items()})
    need(sum(len(row["fingers"]) for row in rows.values()) == 58, "Finger inventory")
    for layer, x, z in (("Upper", 576.027027, 1450), ("Lower", 568.027027, 1350)):
        need(
            math.dist(rows["C2A08" + layer]["seat"], [x, 702.623312, z]) < 1e-5,
            "Web 08 seat",
        )


def parse(raw):
    def unique(items):
        need(len(dict(items)) == len(items), "Duplicate evidence key")
        return dict(items)

    def bad(value):
        raise ValueError("Nonfinite evidence " + value)

    return json.loads(raw, object_pairs_hook=unique, parse_constant=bad)


def manifest(folder, commit, nonce):
    from square_collar.viewer.build import render

    raw = {k + ".json": read(folder, k + ".json") for k in (*TASKS, "view")}
    data = verify_records({k: parse(raw[k + ".json"]) for k in TASKS}, commit, nonce)
    check_results(data)
    need(
        render(parse(raw["view.json"]), CANDIDATE)
        == read(ROOT, "sources/SquareCollar/Curves.html"),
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
    saved = parse(raw)
    need(
        not folder.is_symlink()
        and len(saved["run"]) == 32
        and saved == manifest(folder, commit, saved["run"]),
        "Stale square collar results",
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
    with TemporaryDirectory(prefix="maryport-square-collar-") as tmp:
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
                        ROOT / "scripts/square_collar/verify.py",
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
            if task == "spacing":
                with log.open("a") as out:
                    subprocess.run(
                        [
                            usr / "bin/python",
                            "-B",
                            ROOT / "scripts/square_collar/viewer/native.py",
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
            max_workers=min(8, len(os.sched_getaffinity(0)))
        ) as pool:
            list(pool.map(worker, TASKS))
    need(checkout() == commit, "Checkout changed during replay")
    with (output / "Verified.json").open("x") as stream:
        json.dump(manifest(output, commit, nonce), stream, indent=2, allow_nan=False)
    validate(output, commit)
    print("PASS square collar design", commit, "Manufacturing BLOCKED")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--runtime", required=True, type=Path)
    args = parser.parse_args()
    run(args.output.resolve(), args.runtime.resolve())
