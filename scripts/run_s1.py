"""Check the two retained S1 documents. --generate rebuilds a separate GUI trial instead."""

import argparse
import json
import os
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from math import dist
from pathlib import Path

from engineering_integrity import git
from r13.profile import CONSOLE
from r14.plan import digest, require
from r15 import acceptance, design
from run_assembly_regression import IMAGE_SHA256, verified_runtime

SCRIPTS = design.ROOT / "scripts"
SOURCE = design.ROOT / "sources/S1"
MODELS = {
    "S1_Perimeter.FCStd": "5613a463813dba9f1e1dc4a92c3df85abbabe52d250e2f0ac607c97c942f1ed0",
    "S1_Assembly.FCStd": "ac1caf59a11d074ef10d787b534b37ef30807ef699898092490442604e81ddce",
}
# R15 web ends and grid stations in assembly coordinates, before trimming.
WEBS = {
    "09B-03": ("Frame_S1Web02", 481.596595508, 1558 + 1 / 3, "rounded"),
    "01C-02": ("Frame_S1Web03", 481.596528392, 1781 + 2 / 3, "angled"),
}
FACES = {"Frame_S1UpperFormer": 1450, "Frame_S1LowerFormer": 1350}
CHANGED = sorted([*FACES, *(w[0] for w in WEBS.values())])


def validate_joints(rows):
    """Check each site once, including its fixing and negative controls."""
    expected = {(part, former) for part in WEBS for former in FACES}
    axes = {}
    for row in rows:
        part, former = row["part"], row["former"]
        require((part, former) in expected, "Duplicate or unexpected S1 station")
        expected.remove((part, former))
        web, end, y, style = WEBS[part]
        z = FACES[former]
        require(
            row["entry_z_mm"] == z and abs(row["web_centre_y_mm"] - y) < 1e-6, "S1 reference station"
        )
        require(dist(row["fingers_x_mm"], (end - 50, end - 10)) < 1e-6, "S1 finger spacing")
        require(abs(row["fixing_x_mm"] - (end - 30)) < 1e-6, "S1 fixing off axis")
        axes[web + "_" + former] = (end - 30, y, z)
        require(
            abs(row["original_width_mm"] - (24 if z == 1450 else 48)) < 0.01
            and abs(row["final_width_mm"] - 70.22) < 0.01,
            "S1 shoulder width",
        )
        profile = row["profile"]
        radii = profile["radii_mm"]
        curved = style == "rounded"
        require(
            profile["style"] == style
            and profile["tangent_ends"] == 8
            and profile["straight_diagonals"] == (0 if curved else 2)
            and len(radii) == 4
            and all(r > 4.01 if curved else abs(r - 4) < 1e-5 for r in radii),
            "S1 transition",
        )
        require(
            all(row[k] == "REJECTED" for k in ("missing_joint", "missing_pilot", "pilot_shift_1mm")),
            "S1 joint damage controls",
        )
    require(not expected, "Missing S1 station")
    return axes


def validate_assembly(report, axes):
    inventory = report["inventory"]
    require(
        inventory["objects"] == 652
        and inventory["physical"] == 341
        and inventory["unchanged_physical"] == 337
        and inventory["changed"] == CHANGED
        and sorted(report["changes"]) == CHANGED,
        "S1 part inventory",
    )
    pairs = report["pairs"]
    require(
        pairs["new"] == 0
        and pairs["total"] == 1358
        and pairs["compared"] > 0
        and pairs["compared"] + pairs["bounding_box_rejections"] == 1358,
        "S1 pair inventory",
    )
    inherited = pairs["inherited"]
    require(
        len(inherited) == 2
        and {tuple(item["pair"]) for item in inherited}
        == {tuple(sorted([former, "Frame_S1Perimeter01"])) for former in FACES}
        and all(abs(i["before_mm3"] - i["after_mm3"]) < 1e-5 for i in inherited),
        "S1 facing contacts",
    )
    require(report["openings"] == 149 and report["routes"] == 23, "S1 wiring inventory")
    for part, (web, _, y, _) in WEBS.items():
        info = report["ends"][web]
        require(
            info["part"] == part
            and info["restored_tip"] == "REJECTED"
            and abs(info["setback_mm"] - 2) < 1e-6
            and info["gap_mm"] > 1e-5,
            "S1 web setback",
        )
        bores = info["bores"]
        require(
            len(bores) == 3
            and all(
                abs(b["centre"][1] - y) < 1e-6 and b["final_mm"] >= b["prior_mm"] - 1e-6 for b in bores
            ),
            "S1 wiring gap",
        )
    access = report["new_access"]
    require(
        report["prior_drivers"] == report["prior_fixings"] == 398
        and access["axes"].keys() == axes.keys()
        and all(dist(access["axes"][k], p) < 1e-6 for k, p in axes.items())
        and (
            access["driver_diameter_mm"],
            access["approach_mm"],
            access["shank_diameter_mm"],
            access["length_envelope_mm"],
        )
        == (8, 45, 3.5, 26),
        "S1 fixing access",
    )
    plate = report["plate"]
    require(
        plate["insertion_mm"] == 45
        and plate["fixing_centres"].keys() == acceptance.ARMS.keys()
        and set(plate["contacts_mm2"]) == {"03D-04", "09B-03"}
        and all(abs(v - acceptance.seat_area()) < 0.01 for v in plate["contacts_mm2"].values()),
        "S1 plate retention",
    )


def file_hash(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size, "Missing " + path.name)
    return digest(path)


def validate(folder, commit, *, generated=False):
    files = {}

    def read(name):
        files[name] = file_hash(folder / name)
        return json.loads((folder / name).read_bytes())

    saved = read("Saved.json")
    require(
        file_hash(design.CANDIDATE) == design.R15_SHA
        and {name: file_hash(SOURCE / name) for name in MODELS} == MODELS,
        "Changed S1 inputs",
    )
    expected = {name: file_hash(folder / name) for name in MODELS}
    require(generated or expected == MODELS, "Changed S1 candidate")
    files.update(expected)
    require(saved == expected, "S1 document hashes")
    joints, assembly = read("Joints.json"), read("Assembly.json")
    for report in (joints, assembly):
        require(
            report["status"] == "PASS"
            and report["source"] == design.R15_SHA
            and report["commit"] == commit
            and report["saved"] == saved
            and report["freecad"] == ["1", "1", "4"]
            and report["occt"] == "7.8.1"
            and report["runtime_sha256"] == IMAGE_SHA256,
            "Stale S1 evidence",
        )
    require(
        assembly["manufacturing"] == "BLOCKED"
        and assembly["trial"] == saved["S1_Assembly.FCStd"]
        and joints["regeneration"] == "PASS"
        and joints["solids_checked"] == CHANGED,
        "Incomplete S1 replay",
    )
    dimensions = {
        "fingers": 8,
        "slot_width_mm": 12.2,
        "flush_height_mm": 12,
        "through_mm": 3.5,
        "countersink_mm": 6.2,
        "pilot_mm": 2,
        "pilot_including_tip_mm": 14,
    }
    require(all(joints[k] == v for k, v in dimensions.items()), "S1 joint dimensions")
    validate_assembly(assembly, validate_joints(joints["joints"]))
    return files


def worker(work, name, folder, commit):
    """Independent home and working directory for each FreeCAD process."""
    stage = work / name
    home = stage / "home"
    home.mkdir(parents=True)
    env = dict(
        os.environ,
        HOME=str(home),
        S1_STAGE=str(stage),
        S1_OUT=str(folder),
        S1_COMMIT=commit,
        S1_RUNTIME=IMAGE_SHA256,
        S1_SCRIPTS=str(SCRIPTS),
        R15_OUT=str(folder),
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONNOUSERSITE="1",
        QT_QPA_PLATFORM="offscreen",
    )
    for item in (
        "LD_LIBRARY_PATH",
        "PYTHONHOME",
        "PYTHONOPTIMIZE",
        "PYTHONPATH",
        "WAYLAND_DISPLAY",
        "VIRTUAL_ENV",
    ):
        env.pop(item, None)
    for key, rel in [("CONFIG", ".config"), ("DATA", ".local/share"), ("CACHE", ".cache")]:
        d = home / rel
        d.mkdir(parents=True)
        env["XDG_" + key + "_HOME"] = str(d)
    return stage, env


def regenerate(work, launcher, folder, commit):
    stage, env = worker(work, "gui", folder, commit)
    macro = stage / "Design.FCMacro"
    shutil.copyfile(SCRIPTS / "s1/gui.py", macro)
    env.update(QT_QPA_PLATFORM="xcb", LIBGL_ALWAYS_SOFTWARE="1", S1_PROCESS="isolated")
    with (folder / "Build.log").open("xb") as log:
        subprocess.run(
            [
                "xvfb-run",
                "--auto-servernum",
                "--server-args=-screen 0 1680x1180x24 -nolisten tcp +extension GLX",
                launcher,
                macro,
            ],
            cwd=stage,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=420,
        )
    for shot in ["Before", "Both", "Plan", "Underside", "Rounded", "Angled", "Open", "Module"]:
        require(
            (folder / (shot + ".png")).read_bytes().startswith(b"\x89PNG\r\n\x1a\n"), "Image " + shot
        )


def run(folder, runtime, generate=False):
    commit = git("rev-parse", "HEAD").decode().strip()
    require(not git("status", "--porcelain"), "Use a clean committed checkout")
    require(not folder.is_relative_to(design.ROOT), "Use a separate output directory")
    require(
        file_hash(design.CANDIDATE) == design.R15_SHA
        and {name: file_hash(SOURCE / name) for name in MODELS} == MODELS,
        "Changed S1 inputs",
    )
    folder.mkdir()
    with tempfile.TemporaryDirectory(prefix="maryport-s1-") as tmp:
        work = Path(tmp)
        launcher = verified_runtime(runtime, work)
        if generate:
            regenerate(work, launcher, folder, commit)
        else:
            for name in MODELS:
                shutil.copyfile(SOURCE / name, folder / name)
            (folder / "Saved.json").write_text(json.dumps(MODELS, indent=2) + "\n")
        saved = json.loads((folder / "Saved.json").read_bytes())
        require(saved == {name: file_hash(folder / name) for name in MODELS}, "S1 staged models")
        console = "import os,sys\nsys.path.insert(0,os.environ['S1_SCRIPTS'])\n" + CONSOLE

        def check(name):
            stage, env = worker(work, name, folder, commit)
            env["NATIVE"] = str(SCRIPTS / "s1" / (name + ".py"))
            log = folder / (name + ".log")
            with log.open("xb") as stream:
                process = subprocess.run(
                    [launcher, "freecadcmd", "-c"],
                    input=console.encode(),
                    cwd=stage,
                    env=env,
                    stdout=stream,
                    stderr=subprocess.STDOUT,
                    timeout=1200,
                    check=False,
                )
            require(process.returncode == 0, f"{name} failed {log.read_bytes()[-1800:]!r}")

        with ThreadPoolExecutor(2) as pool:
            list(pool.map(check, ("joints", "assembly_check")))
    require(
        git("rev-parse", "HEAD").decode().strip() == commit and not git("status", "--porcelain"),
        "Checkout changed during S1 replay",
    )
    validate(folder, commit, generated=generate)
    print("PASS: S1 perimeter, four joints, eight fingers and 1,358 affected assembly pairs")
    print("BLOCKED: manufacturing release")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument(
        "--generate", action="store_true", help="Generate two new files and eight views using xvfb-run"
    )
    args = parser.parse_args()
    run(args.output.resolve(), args.runtime.resolve(), args.generate)
