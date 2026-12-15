"""Independent acceptance limits for the corner frame. Assembly coordinates in mm."""

import json
import subprocess
import tempfile
from math import dist, isfinite
from pathlib import Path

from engineering_integrity import git
from flush.source import MODELS, SOURCE
from r13.profile import CONSOLE
from r14.plan import ROOT, require
from run_assembly_regression import IMAGE_SHA256, verified_runtime
from run_s1 import file_hash, worker

PARENT = "S1_Assembly.FCStd"
# Measured on opposed 12 mm cheeks of the retained native S1 assembly. C3 is rotated.
SEAMS = {
    "C1": (602.269664, 2833.268523),
    "C2": (649.247009, 634.623312),
    "C3": (2203.859177, 566.773723),
}
# Tangent stations from the exposure survey, not the body names of the generator.
# Each entry records facing number, retained axis, range and contacting web ends.
RUNS = {
    "C1A": ("04", 1, 2048, 2098, ("06", "07", "08")),
    "C1B": ("04", 0, 769, 1335, ("03", "09")),
    "C2A": ("01", 1, 1242, 1292, ("08", "09", "10")),
    "C2B": ("01", 0, 1065, 1335, ("03", "04", "07")),
    "C3A": ("01", 0, 1750, 1905, ("01", "05")),
    "C3B": ("01", 1, 844, 1000, ("02", "06")),
}
# Direction from the retained tip into stock. W03 and W02 in B can share a
# panel with their orthogonal neighbours. Do not infer direction by mirroring.
INWARD = {
    "C1A06": (-1, 0),
    "C1A07": (-1, 0),
    "C1A08": (-1, 0),
    "C1B03": (0, 1),
    "C1B09": (-1, 0),
    "C2A08": (-1, 0),
    "C2A09": (-1, 0),
    "C2A10": (-1, 0),
    "C2B03": (0, -1),
    "C2B04": (0, -1),
    "C2B07": (-1, 0),
    "C3A01": (0, -1),
    "C3A05": (1, 0),
    "C3B02": (0, -1),
    "C3B06": (1, 0),
}
# Retained front finger centre from the source, then pitch to the second finger.
PITCH = {"C1A07": 46, "C1A08": 46, "C2A09": 46, "C2B03": 65, "C3A01": 46, "C3B06": 46}
# Upper shoulders stop ahead of three riser feet. The full lower pitch would
# expose the cutter relief or dogbone under the original footprint.
UPPER = {"C1A07": 36, "C2A09": 26, "C2B03": 43}


def pitch(site, layer):
    return UPPER.get(site, PITCH[site]) if layer == "Upper" else PITCH[site]


BASE_COUNT = {
    "C1A": (6, 6),
    "C1B": (4, 4),
    "C2A": (8, 6),
    "C2B": (6, 6),
    "C3A": (3, 4),
    "C3B": (5, 4),
}
LAYERS = {"Lower": 1350, "Upper": 1450}
JOINS = {"Module_C1AJoinC1_S1_1": (2005, 503.128073), "Module_C2AJoinS1_C2_1": (1323, 503.128045)}


def web(site):
    return "Module_" + site[:3] + "Web" + site[3:] + "_1"


def skin(module):
    return "Module_" + module + "Perimeter" + RUNS[module][0] + "_1"


def former(module, layer):
    return "Module_" + module + layer + "Former"


CHEEKS = {"Module_" + key + "AMatingCheek" for key in SEAMS}
CHANGED = {
    *CHEEKS,
    *JOINS,
    *(skin(m) for m in RUNS),
    *(web(s) for s in PITCH),
    *(former(m, l) for m in RUNS for l in LAYERS),
}


def edges(rows):
    require(set(rows) == {m + l for m in RUNS for l in LAYERS}, "Missing curved former")
    for key, row in rows.items():
        module = key[:3]
        require(dist(row["seam_mm"], SEAMS[module[:2]]) <= 0.001, "Step at mating cheek " + key)
        require(set(row["inset_mm"]) == set(RUNS[module][-1]), "Missing web setback " + key)
        require(all(1.95 <= v <= 2.05 for v in row["inset_mm"].values()), "Web setback " + key)


def sockets(rows):
    require(set(rows) == {m + l for m in RUNS for l in LAYERS}, "Missing socket layer")
    for m, counts in BASE_COUNT.items():
        expected = {p for p in PITCH if p.startswith(m)}
        for layer, n in zip(LAYERS, counts, strict=True):
            row = rows[m + layer]
            require(
                row["retained"] == n and row["matched_fingers"] == n + len(expected),
                "Lost socket or finger",
            )
            require(set(row["added"]) == expected, "Missing second finger")
            for p, xy in row["added"].items():
                require(
                    dist(xy, [x * pitch(p, layer) for x in INWARD[p]]) < 0.0001,
                    "Incorrect second finger pitch " + p,
                )


def axes(rows):
    require(set(rows) == {s + l for s in PITCH for l in LAYERS}, "Missing corner fixing")
    for key, row in rows.items():
        site = key[:5]
        x, y, z = row["seat_mm"]
        coord = [
            o + d * pitch(site, key[5:]) / 2
            for o, d in zip(row["front_mm"], INWARD[site], strict=True)
        ]
        require(
            z == LAYERS[key[5:]]
            and dist([x, y], coord) < 0.0001
            and dist([x, y], row["pilot_xy_mm"]) < 1e-5,
            "Off-axis corner fixing " + key,
        )
        require(row["access"] == "PASS", "Obstructed driver " + key)


def run(results, out, runtime):
    """The parent runner binds this component to the complete regression."""
    from curves.source import MODEL, SHA

    require(
        file_hash(SOURCE / PARENT) == MODELS[PARENT] and file_hash(MODEL) == SHA,
        "Unexpected assembly",
    )
    commit = git("rev-parse", "HEAD").decode().strip()
    out = out.resolve()
    require(not out.is_relative_to(ROOT), "Use separate results")
    out.mkdir()
    with tempfile.TemporaryDirectory(prefix="maryport-corners-") as tmp:
        work = Path(tmp)
        launcher = verified_runtime(runtime, work)
        stage, env = worker(work, "corners", out, commit)
        env["NATIVE"] = str(ROOT / "scripts/curves/accept_native.py")
        console = "import os,sys\nsys.path.insert(0,os.environ['S1_SCRIPTS'])\n" + CONSOLE
        log = out / "Assembly.log"
        with log.open("xb") as stream:
            proc = subprocess.run(
                [launcher, "freecadcmd", "-c"],
                input=console.encode(),
                env=env,
                cwd=stage,
                stdout=stream,
                stderr=subprocess.STDOUT,
                timeout=1500,
                check=False,
            )
        require(proc.returncode == 0, f"Corner assembly failed, see {log}")
    path = out / "Assembly.json"
    report = json.loads(path.read_bytes())
    require(
        report["commit"] == commit == git("rev-parse", "HEAD").decode().strip()
        and report["runtime_sha256"] == IMAGE_SHA256
        and report["source"] == MODELS[PARENT]
        and report["model"] == SHA == file_hash(MODEL)
        and report["freecad"] == ["1", "1", "4"]
        and report["occt"] == "7.8.1"
        and report["regeneration"] == report["recomputation"] == report["status"] == "PASS"
        and report["manufacturing"] == "BLOCKED",
        "Stale corner verification",
    )
    edges(report["edges"])
    sockets(report["sockets"])
    axes(report["axes"])
    rear = report["pairs"]["rear_contact"]
    require(
        set(rear["difference_mm3"]) == {"Module_C3ALowerFormer", "Module_C3BLowerFormer"}
        and all(0 <= v < 1e-5 for v in rear["difference_mm3"].values())
        and 0 <= rear["outside_mm3"] < 1e-5
        and abs(rear["current_mm3"] - rear["prior_mm3"]) < 1e-5,
        "Unverified rear contact",
    )
    require(
        report["inventory"]
        == {
            "objects": 651,
            "groups": 63,
            "guides": 35,
            "physical": 340,
            "unchanged_physical": 340 - len(CHANGED),
            "changed": sorted(CHANGED),
        }
        and report["openings"] == 149
        and report["routes"] == 23
        and report["collar_pilots"] == 126
        and report["pairs"]["new"] == 0
        and report["pairs"]["total"]
        == len(CHANGED) * (341 - len(CHANGED)) + len(CHANGED) * (len(CHANGED) - 1) // 2
        and report["controls"]
        == {
            k: "REJECTED"
            for k in ("old_facing", "missing_socket", "lost_pilot", "shifted_web", "orphan_notch")
        }
        and set(report["pairs"]["retained_door_overlaps"]) == {"LipWell", "LipWall"}
        and all(
            len(v["centre_mm"]) == 3
            and all(map(isfinite, v["centre_mm"]))
            and isfinite(v["prior_mm3"])
            and abs(v["prior_mm3"] - v["current_mm3"]) < 1e-5
            for v in report["pairs"]["retained_door_overlaps"].values()
        ),
        "Incomplete corner verification",
    )
    return {**report, "jobs": [], "sha256": file_hash(path)}
