"""Verify the selected delivery, keeping failed stock separate from current files."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from carry import register as r
from carry.wiring_native import GAP_20
from eight_sheet.gate import snapshot
from eight_sheet.plan import load
from run_assembly_regression import IMAGE_SHA256, WHEEL_SHA256, verified_runtime
from square_ends.gate import digest

DIR = Path(__file__).resolve().parent
HELD = {f"{i:02}{side}" for i in range(1, 9) for side in "AB"} | {"01C", "02C"}
REVIEW = {
    "Frame.FCStd",
    "Panel.FCStd",
    "Diamonds.svg",
    "Sites.csv",
    "selection.json",
    "manual.csv",
    "Review.md",
}


def inputs(owner):
    return {r.ROOT / owner[k] for k in ("frame", "panel", "drawing")} | {
        r.HERE / "Sites.csv",
        r.HERE / "selection.json",
        r.ROOT / "sources/EightSheet/manual.csv",
        r.ROOT / "docs/diamonds29/Review.md",
    }


def manifest(folder, selected):
    paths = list(folder.iterdir())
    r.require(
        {p.name for p in paths} == REVIEW
        and all(p.is_file() and not p.is_symlink() for p in paths),
        "Incomplete or additional delivery files",
    )
    hashes = {p.name: digest(p) for p in paths}
    r.require(hashes == {p.name: digest(p) for p in selected}, "Changed delivery")
    for role, name in [("assembly", "Frame.FCStd"), ("panel", "Panel.FCStd")]:
        r.verify_sites(r.inspect_sites(folder / name, role), role)
    r.verify_svg(folder / "Diamonds.svg")
    r.review_only(load(folder / "selection.json"))
    return hashes


def verify_native(report):
    ref = r.sites()
    frame, wires, panel = report["frame"], report["wiring"], report["panel"]
    r.require(
        report["FreeCAD"] == ["1", "1", "4"]
        and report["OCCT"] == "7.8.1"
        and set(report["rejected"])
        == {"orphan pilot 02A-03", "orphan pilot 08D-02", "missing 20"},
        "Runtime or defect checks",
    )
    r.require(
        frame["sites"] == 29
        and frame["additional_cuts"] == 52
        and frame["changed_webs"] == 36
        and frame["fixings"] == 116
        and frame["retained_access"] == 408
        and set(frame["rows"]) == set(ref),
        "Frame inventory",
    )
    for pair, row in frame["rows"].items():
        r.require(
            row["station"] == f"{ref[pair]['number']:02}"
            and row["name"] == ref[pair]["name"]
            and set(row["axes"]) == set("NSEW"),
            "Wrong station or axes " + pair,
        )
    r.require(
        wires["webs"] == 39
        and wires["lands"] == 116
        and wires["bores"] == 83
        and wires["excluded_16"] == ["02A-03", "08D-02"]
        and abs(wires["clearance_20_mm"] - GAP_20) < 1e-6
        and set(wires["wiring"]) == {w for p in ref for w in p.split("/")}
        and sum(map(len, wires["wiring"].values())) == 83,
        "Wire or registration drift",
    )
    r.require(
        panel["plates"] == 29
        and panel["clearance_holes"] == panel["countersinks"] == 116
        and panel["pairs"] == 406
        and panel["edge_mm"] >= 20
        and panel["minimum_pair_envelope_gap_mm"] >= 12,
        "Panel inventory or spacing",
    )


def inspect_history(old, commit):
    """Prove the old delivery still fails the new limits. Never publish its jobs."""
    r.require(
        not old.is_symlink() and all(not p.is_symlink() for p in old.rglob("*")),
        "Linked historical evidence",
    )
    prior = load(old / "summary.json")
    r.require(
        prior["commit"] == commit
        and prior["run"] == os.environ.get("GITHUB_RUN_ID")
        and prior["attempt"] == os.environ.get("GITHUB_RUN_ATTEMPT")
        and prior["status"] == "PASS",
        "Stale historical evidence",
    )
    hashes = prior["generated_sha256"]
    r.require(
        set(hashes)
        == {
            str(p.relative_to(old))
            for p in old.rglob("*")
            if p.is_file() and p != old / "summary.json"
        }
        and all(
            not (old / n).is_symlink() and digest(old / n) == h
            for n, h in hashes.items()
        ),
        "Changed historical job",
    )
    record = r.inspect_jobs(old / "jobs")
    r.require(
        record["jobs"] == 28
        and record["status"] == "FAIL"
        and set(record["oversize"]) == HELD,
        "Previous stock defect disappeared",
    )
    try:
        r.accept_primary(record)
    except ValueError:
        return record
    raise ValueError("Oversized 12 mm stock accepted")


def run(runtime, history, out):
    r.require(
        not out.resolve().is_relative_to(r.ROOT), "Use an external evidence directory"
    )
    out.mkdir()
    out = out.resolve()
    commit, sources = snapshot()
    owner = r.active()
    r.review_only(owner)
    selected = inputs(owner)
    pins = {
        str(p.relative_to(r.ROOT)): digest(p)
        for p in sorted(selected | {r.SEATS, r.BASE} | set(DIR.glob("*.py")))
    }
    held = inspect_history(history, commit)
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        usr = verified_runtime(runtime.resolve(), work).parent / "usr"
        delivery = work / "review"
        delivery.mkdir()
        for p in selected:
            shutil.copyfile(p, delivery / p.name)
        before = manifest(delivery, selected)
        env = {
            "HOME": str(work),
            "PATH": os.environ["PATH"],
            "PYTHONNOUSERSITE": "1",
            "R15_OUT": str(work),
            "QT_QPA_PLATFORM": "offscreen",
            "LD_LIBRARY_PATH": str(usr / "lib"),
            "PYTHONPATH": os.pathsep.join(
                map(str, [r.ROOT / "scripts", usr / "lib", work / "wheel"])
            ),
        }
        evidence = work / "measurements.json"
        subprocess.run(
            [
                usr / "bin/python",
                "-B",
                DIR / "native.py",
                delivery / "Frame.FCStd",
                delivery / "Panel.FCStd",
                evidence,
            ],
            cwd=r.ROOT,
            env=env,
            check=True,
        )
        verify_native(load(evidence))
        r.require(
            manifest(delivery, selected) == before and snapshot() == (commit, sources),
            "Source or delivery changed",
        )
        shutil.copytree(delivery, out / "review")
        shutil.copyfile(evidence, out / evidence.name)
        r.require(
            manifest(out / "review", selected) == before
            and digest(out / evidence.name) == digest(evidence),
            "Publication error",
        )
    summary = {
        "commit": commit,
        "run": os.environ.get("GITHUB_RUN_ID"),
        "attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
        "inputs": pins,
        "delivery": before,
        "runtime": {"freecad.AppImage": IMAGE_SHA256, "shapely.whl": WHEEL_SHA256},
        "native_sha256": digest(out / "measurements.json"),
        "historical_summary_sha256": digest(history / "summary.json"),
        "diamond_review": "PASS",
        "primary_stock": "BLOCKED",
        "historical_stock": held,
        "toolpaths": "NOT RUN",
        "manufacturing": "BLOCKED",
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(
        f"PASS {commit} · 29 crossings, 116 axes. Rejected 18 oversized historical blanks. 12 mm CAM and manufacturing BLOCKED."
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
