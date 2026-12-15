"""Replay the three S1 substitutions against verified R14 blanks."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

from engineering_integrity import ROOT, git
from flush import cheeks
from flush.source import MODELS, SOURCE
from r13.profile import CONSOLE, WHEEL_SHA256
from r14 import cam
from r14.plan import digest, require
from run_r14 import validate as validate_r14
from s1 import rough
from verify_profile_controls import reference_archive, tab_schedules


def read(path):
    require(
        path.is_file() and not path.is_symlink(), "Missing S1 evidence " + path.name
    )
    return json.loads(path.read_bytes())


def replay(folder):
    """Review unchanged fixtures, approved bores, openings and retention on all sheets."""
    manifest = ROOT / "baselines/R12/holding_tabs_manifest.json"
    require(
        digest(manifest)
        == "72df1093cff1158f1715f35773154cf3bb3a17bcbfa8ad5c8e0811b47d2f189a",
        "Wrong R12 CAM baseline",
    )
    files = read(manifest)["files"]
    require(
        len(files) == 324
        and all(digest(cam.SOURCE / f["path"]) == f["sha256"] for f in files),
        "Changed R12 input",
    )
    fixtures = {
        row["blank_id"]: row for row in read(cam.SOURCE / "FixturePlan.json")["jobs"]
    }
    plans = cam.plan()
    sys.path.insert(0, str(cam.SOURCE / "Regression"))
    try:
        from stock_regression import group_openings

        openings, _ = group_openings(cam.SOURCE / "Approved_Openings.json")
        records = read(folder / "cheeks.json")
        for part, name in cheeks.FILES.items():
            fixture = fixtures[part[:3]]
            if part == cheeks.E:
                # Remove only E from the approved after-fixturing order.
                fixture["fixture_stage"]["after"].remove(rough.tab(part))
            job = dict(plans[part[:3]], path=name)
            records[part].update(
                cam._sheet((folder, job, fixture, openings.get(fixture["path"], [])))
            )
    finally:
        sys.path.pop(0)
    (folder / "cheeks.json").write_text(
        json.dumps(records, indent=2, allow_nan=False) + "\n"
    )


def stock_check(part, path, record, original, job):
    old, new = original["stock"], record["stock"]
    bores = record["bores"]
    name = rough.tab(part)
    retained = [row for row in old["perimeters"] if row["operation"] != name]
    order = old["active_operation_names"].copy()
    if part == cheeks.E:
        order.remove(name)
    else:
        (prior,) = [row for row in old["perimeters"] if row["operation"] == name]
        (after,) = [row for row in new["perimeters"] if row["operation"] == name]
        require(
            prior["tabs"] == after["tabs"]
            and after["combined_tab_clearance_min_mm"] > 0.03
            and after["part_fraction_connected_below_tabs"] > 0.995,
            "Cheek tab retention",
        )
    require(
        new["passed"]
        and bores["passed"]
        and new["path"] == bores["path"] == path.name
        and new["sha256"] == bores["sha256"] == digest(path)
        and bores["operations"] == original["bores"]["operations"]
        and cam.stored_gauges(path.parent, job) == original["gauges"]
        and new["active_operation_names"] == order
        and len(new["perimeters"]) == cheeks.COUNTS[part]
        and [row for row in new["perimeters"] if row["operation"] != name] == retained
        and all(
            new[k] == old[k]
            for k in ("features", "approved_openings", "fixture_stage", "stock_mm")
        )
        and len(new["fixture_stage"]["screws"]) == 6
        and len(new["cut_layers"]) == 7
        and all(
            a["z_mm"] == b["z_mm"]
            and a["material_remaining_mm2"] > b["material_remaining_mm2"]
            for a, b in zip(new["cut_layers"], old["cut_layers"], strict=True)
        ),
        "Cheek stock, bores or companion cuts changed",
    )


def controls(part, before, saved):
    """Exercise the old job and a separate broken copy of the saved candidate."""
    damaged = saved.copy()
    if part == cheeks.E:
        del damaged["Tabs02D_05"]
        issue = "Changed S1 operations"
    else:
        name = rough.tab(part)
        # Restore the first recess pass in an otherwise correct saved job.
        old = before[name].splitlines()
        straight = cheeks.without_recess(part, before[name]).splitlines()
        first = next(i for i, line in enumerate(straight) if old[i] != line)
        moves = (len(old) - len(straight)) // 8
        lines = saved[name].splitlines()
        lines[first:first] = old[first : first + moves]
        damaged[name] = "\n".join(lines) + "\n"
        issue = "Profile cuts restored cheek"
    for candidate in (before, damaged):
        try:
            cheeks.retained(part, before, candidate)
        except ValueError as exc:
            require(str(exc) == issue, "Unexpected cheek control failure")
        else:
            raise ValueError("Escaped S1 negative control")


def check(folder, r14, commit):
    records = read(folder / "cheeks.json")
    require(
        set(records) == set(cheeks.FILES)
        and set(MODELS) == {"S1_Assembly.FCStd", "S1_Perimeter.FCStd"}
        and all(digest(SOURCE / k) == v for k, v in MODELS.items()),
        "Cheek sources or inventory",
    )
    require(
        {p.relative_to(folder).as_posix() for p in folder.rglob("*.FCStd")}
        == set(cheeks.FILES.values()),
        "Unexpected S1 sheet",
    )
    files = {"cheeks.json": digest(folder / "cheeks.json")}
    fixtures = {
        row["blank_id"]: row for row in read(cam.SOURCE / "FixturePlan.json")["jobs"]
    }
    plans = cam.plan()
    with reference_archive() as archive:
        schedules = tab_schedules(archive)
    for part, (source, _, sequence, original) in cheeks.inputs(r14).items():
        record = records[part]
        path = folder / cheeks.FILES[part]
        require(path.is_file() and not path.is_symlink(), "Missing S1 sheet")
        files[path.name] = digest(path)
        cheeks.tabs(part, path, source, schedules[fixtures[part[:3]]["path"]])
        before, saved = rough.motions(source), rough.motions(path)
        controls(part, before, saved)
        require(
            record["source_sha256"] == digest(source)
            and record["sheet_sha256"] == files[path.name]
            and record["models_and_clones"] == cheeks.COUNTS[part]
            and 0 <= record["max_difference_mm3"] < 0.0001
            and record["sequence"] == sequence
            and record["saved"]
            == record["recomputed"]
            == cheeks.retained(part, before, saved),
            "S1 cheek or allowance replay",
        )
        stock_check(part, path, record, original, dict(plans[part[:3]], path=path.name))
    return {
        "commit": commit,
        "status": "PASS",
        "manufacturing": "BLOCKED",
        "freecad": "1.0.0",
        "occt": "7.7.2",
        "models": MODELS,
        "r14": digest(r14 / "verified.json"),
        "wheel": WHEEL_SHA256,
        "files": files,
        "rejected": [
            "original allowance",
            "missing companion",
            "original recesses",
            "tip intrusion",
        ],
    }


def validate(folder, r14, commit):
    expected = check(folder, r14, commit)
    path = folder / "verified.json"
    require(read(path) == expected, "Stale S1 cheek evidence")
    return {**expected["files"], path.name: digest(path)}


def run(folder, r14, runtime):
    commit = git("rev-parse", "HEAD").decode().strip()
    wheel = runtime / "shapely.whl"
    require(
        r14.name == "R14"
        and read(r14 / "verified.json") == validate_r14(r14.parent)
        and digest(wheel) == WHEEL_SHA256
        and not folder.resolve().is_relative_to(ROOT),
        "Use verified R14 outputs, pinned wheel and separate results",
    )
    cheeks.inputs(r14)
    folder.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="maryport-cheeks-") as temp:
        work = Path(temp)
        with ZipFile(wheel) as z:
            z.extractall(work / "wheel")
        env = dict(
            os.environ,
            HOME=temp,
            PYTHONNOUSERSITE="1",
            QT_QPA_PLATFORM="offscreen",
            PYTHONDONTWRITEBYTECODE="1",
            NATIVE=str(ROOT / "scripts/flush/cheek_native.py"),
            S1_WHEEL=str(work / "wheel"),
            S1_ROUGH_OUT=str(folder.resolve()),
            S1_ROUGH_R14=str(r14.resolve()),
        )
        for key in ("PYTHONHOME", "PYTHONPATH", "LD_LIBRARY_PATH", "PYTHONOPTIMIZE"):
            env.pop(key, None)
        log = folder / "sheets.log"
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
        require(process.returncode == 0, f"S1 cheek replay failed, see {log}")
    replay(folder)
    require(
        commit == git("rev-parse", "HEAD").decode().strip(),
        "Commit changed during replay",
    )
    record = check(folder, r14, commit)
    (folder / "verified.json").write_text(
        json.dumps(record, indent=2, allow_nan=False) + "\n"
    )
    return validate(folder, r14, commit)
