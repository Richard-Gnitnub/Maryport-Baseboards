"""Replay all Web 07 design checks on an exact checkout using the qualified runtime."""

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
from xml.etree import ElementTree
from zipfile import ZipFile

from engineering_integrity import git, read
from run_assembly_regression import IMAGE_SHA256, WHEEL_SHA256, verified_runtime
from web07 import c3b
from web07.limits import (
    AFFECTED,
    CANDIDATE,
    LAYERS,
    MODEL,
    PARENT,
    ROOT,
    check_stations,
    need,
)

TASKS = ("clearance", "access", "inventory", "joints", "rebuild", "interfaces")
INPUTS = {
    "sources/Curves/Curves_Assembly.FCStd": PARENT,
    str(MODEL.relative_to(ROOT)): CANDIDATE,
    "sources/Web07/Curves.html": "e2f0f2979c30fb2b4be3ee0f009c3b99d8559c1b9d63f55f8d418d770a70b953",
    "docs/crossings/rule.json": "ddeb71a3002399b6810b6e390060920e4a576011287fdc6404632de6f86a6d87",
    "docs/web07/scope.json": "b19d0a30920406dd3bbfca1cc3b2d4906787644d2a0a99402d5ef706a2471df6",
    "docs/web07/01-C1A-07-exploded.json": "ff31c19a672d6471468c1b63581f93590f1ee3ed1d4d3dc8e993e78321590338",
    "docs/c1b-return/02-C1B-03-09-R2-exploded.json": "e7baf683fc79491156f95833921b7148ace13346f026fa6c49d50690ee968770",
    "docs/c3b-single/C3B-02-single.json": "a1fd81234220758167edd715351f36aca107388987776a7da569e1c02d5dd52e",
}


def inputs(root=ROOT):
    for name, digest in INPUTS.items():
        need(sha256(read(root, name)).hexdigest() == digest, "Changed input " + name)
    members = []
    for name in list(INPUTS)[:2]:
        with ZipFile(root / name) as z:
            names = z.namelist()
            need(len(set(names)) == len(names) and z.testzip() is None, "Damaged ZIP")
            items = ElementTree.fromstring(z.read("Document.xml")).find("ObjectData")
            objects = [obj.get("name") for obj in items]
            shapes = {
                obj.get("name"): shape.get("file")
                for obj in items
                if (shape := obj.find("Properties/Property[@name='Shape']/Part"))
                is not None
            }
            need(
                len(set(objects)) == len(objects) == 651
                and len(shapes) == len(set(shapes.values())) == 376
                and set(shapes.values()) == {k for k in names if k.endswith(".brp")},
                "Part inventory",
            )
            members.append((set(objects), shapes))
    need(
        members[0] == members[1] and AFFECTED <= members[0][1].keys(),
        "Changed assembly inventory",
    )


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
    need(records.keys() == set(TASKS), "Missing native check")
    data = {}
    for task, report in records.items():
        meta = identity(task, commit, nonce)
        need(
            report.keys() == meta.keys() | {"result"}
            and all(report[k] == v for k, v in meta.items()),
            "Stale or failed " + task,
        )
        data[task] = report["result"]
    return data


def check_results(data):
    need(
        data["inventory"]
        == {
            "objects": 651,
            "physical": 340,
            "guides": 35,
            "groups": 63,
            "unchanged_physical": 316,
            "changed": sorted(AFFECTED),
        },
        "Assembly scope",
    )
    need(
        data["rebuild"] == {"objects": 651, "shapes": 376, "regeneration": "PASS"},
        "Rebuild",
    )
    need(
        data["interfaces"]
        == {
            "support": {"legs": 22, "corner_risers": 70},
            "collar_pilots": 126,
            "openings": 149,
            "routes": 23,
        },
        "Interfaces",
    )
    pairs = data["clearance"]
    need(
        pairs["total"] == 7884
        and pairs["compared"] > 0
        and pairs["new"] == 0
        and set(pairs["retained_door_overlaps"]) == {"LipWall", "LipWell"},
        "Interference coverage",
    )
    need(
        all(b <= a + 1e-5 for _, _, a, b in pairs["inherited"])
        and pairs["rear_contact"]["outside_mm3"] < 1e-5,
        "Interference",
    )
    access = data["access"]
    need(
        access["status"] == "PASS"
        and access["retained"] == 394
        and access["curved"] == 30
        and access["total"] == 424
        and set(access["plates"]) == {"C3B", "C2A", "S1"}
        and access["moved"]
        == {
            "C3-Web02-min": {
                "old_entry_mm": [2250, 0, 1426.75],
                "entry_mm": [2285, 0, 1426.75],
            }
        },
        "Access",
    )
    joints = data["joints"]
    rows = joints["rows"]
    need(rows.keys() == access["axes"].keys(), "Unpaired fixing")
    for key, row in rows.items():
        axis = access["axes"][key]
        need(
            axis["seat_mm"] == row["seat_mm"]
            and axis["pilot_xy_mm"] == row["seat_mm"][:2]
            and abs(axis["screw"] - row["screw"]) < 1e-5,
            "Displaced axis " + key,
        )
        gap = joints["edges"][key[:3] + key[5:]]["inset_mm"][key[3:5]]
        need(row["setback"] == gap, "Inconsistent setback")
    check_stations(
        {k: {**row, "access": access["axes"][k]["access"]} for k, row in rows.items()}
    )
    need(sum(len(row["fingers"]) for row in rows.values()) == 58, "End contacts")
    # Retained slots measured on the parent, plus 15 additional sockets.
    counts = {
        "C1A": ((8, 9, 1), (8, 9, 1)),
        "C1B": ((4, 6, 2), (4, 6, 2)),
        "C2A": ((7, 9, 2), (9, 11, 2)),
        "C2B": ((7, 9, 2), (7, 9, 2)),
        "C3A": ((5, 5, 1), (4, 5, 1)),
        "C3B": ((5, 5, 1), (6, 6, 1)),
    }
    expected = {
        m + l: v
        for m, pair in counts.items()
        for l, v in zip(LAYERS, pair, strict=True)
    }
    need(
        set(joints["edges"]) == set(expected)
        and expected
        == {
            k: (s["source_slots"], s["through_slots"], s["new_seats"])
            for k, s in joints["plates"].items()
        },
        "Through sockets",
    )
    need(
        set(joints["crossings"])
        == {k + l for k in ("C1B03", "C1B09", "C2B04", "C2B07") for l in LAYERS},
        "Missing crossing",
    )
    for key, row in joints["crossings"].items():
        need(
            math.dist(row["seat_mm"], rows[key]["seat_mm"]) < 1e-4,
            "Crossing seat " + key,
        )
    c3b.validate(joints["single"])
    need(
        joints["single"]["controls"] == ["full 12 mm finger", "unwanted nose socket"]
        and joints["controls"]
        == [
            "lost socket",
            "lost pilot",
            "lost finger",
            "shifted finger",
            "crossing notch",
        ],
        "Missing defect controls",
    )


def manifest(folder, commit, nonce):
    records = {}
    digests = {}
    for task in TASKS:
        name = task + ".json"
        raw = read(folder, name)
        records[task] = json.loads(raw)
        digests[name] = sha256(raw).hexdigest()
    check_results(verify_records(records, commit, nonce))
    from web07.viewer.build import REGISTER
    from web07.viewer.build import validate as check_view

    raw = read(folder, "view.json")
    checked = check_view(json.loads(raw), json.loads(REGISTER.read_bytes()), CANDIDATE)
    payload = json.dumps(checked, separators=(",", ":"), allow_nan=False).replace(
        "<", "\\u003c"
    )
    html = REGISTER.with_name("review.html").read_text().replace("__DATA__", payload)
    need(
        html.encode() == read(ROOT, "sources/Web07/Curves.html"),
        "Viewer differs from assembly",
    )
    digests["view.json"] = sha256(raw).hexdigest()
    return {
        "commit": commit,
        "run": nonce,
        "inputs": INPUTS,
        "appimage": IMAGE_SHA256,
        "wheel": WHEEL_SHA256,
        "reports": digests,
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
        "Stale Web 07 evidence",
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
    with TemporaryDirectory(prefix="maryport-web07-") as tmp:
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
                        ROOT / "scripts/web07/verify.py",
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
            max_workers=min(6, len(os.sched_getaffinity(0)))
        ) as pool:
            list(pool.map(worker, TASKS))
    need(checkout() == commit, "Checkout changed during replay")
    with (output / "Verified.json").open("x") as stream:
        json.dump(manifest(output, commit, nonce), stream, indent=2, allow_nan=False)
    validate(output, commit)
    print("PASS Web 07 design", commit, "Manufacturing BLOCKED")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--runtime", required=True, type=Path)
    args = parser.parse_args()
    run(args.output.resolve(), args.runtime.resolve())
