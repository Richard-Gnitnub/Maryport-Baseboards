"""Build and verify R13 native sheet copies with FreeCAD 1.0.0. No postprocessor."""
import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import sys
import subprocess
import tempfile
from zipfile import ZipFile

sys.dont_write_bytecode = True
if __package__:
    from .profile_checks import WITNESSES
    from .profile_stock import replay, saved_screen
else:
    from profile_checks import WITNESSES
    from profile_stock import replay, saved_screen

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "sources/R12/nine-sheet-holding-tabs/files"
WHEEL_SHA256 = "136ab87b17e733e22f0961504d05e77e7be8c9b5a8184f685b4a91a84efe3c26"
CONSOLE = """import os,runpy,sys,traceback
sys.dont_write_bytecode=True
exec("try:\\n    runpy.run_path(os.environ['NATIVE'],run_name='__main__')\\n    ok=True\\nexcept Exception:\\n    traceback.print_exc()\\n    ok=False")
raise SystemExit(0 if ok else 1)
"""


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(breps, wheel, output, workers=3):
    manifest = json.loads((ROOT / "baselines/R12/holding_tabs_manifest.json").read_bytes())
    files = {f["path"]: f["sha256"] for f in manifest["files"]}
    if len(files) != 324 or any(digest(SOURCE / name) != sha for name, sha in files.items()):
        raise ValueError("Changed R12 input")
    if digest(wheel) != WHEEL_SHA256:
        raise ValueError("Unexpected Shapely wheel")
    jobs = sorted(name for name in files if name.startswith("Sheet_") and name.endswith(".FCStd"))
    if len(jobs) != 32:
        raise ValueError("Incomplete R12 job list")
    breps = breps.resolve(strict=True)
    plan = json.loads((SOURCE / "Approved_Features/Feature_Source_Alignment.json").read_bytes())
    webs = {p["part_id"] for p in plan["parts"] if p["role"] == "Half-lapped grid"} - {"05B-04", "01D-07"}
    risers = {"03B-04", "03D-08", "07B-16", "05D-08", "09C-07"}
    expected = {f"{k}.brep" for k in webs | risers} | {f"pre_relief/{k}.brep" for k in webs}
    provided = {str(p.relative_to(breps)): digest(p) for p in breps.rglob("*.brep")}
    if set(provided) != expected or len(webs) != 46:
        raise ValueError("Incomplete R13 web, pre-relief or riser inventory")
    output = output.resolve()
    if SOURCE in output.parents or output == SOURCE:
        raise ValueError("R12 must stay intact")
    output.mkdir(parents=True)
    with tempfile.TemporaryDirectory() as scratch:
        work = Path(scratch)
        with ZipFile(wheel) as package:
            package.extractall(work / "wheel")

        def batch(i):
            home = work / str(i)
            home.mkdir()
            env = dict(os.environ, HOME=str(home), QT_QPA_PLATFORM="offscreen",
                       PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1", NATIVE=str(ROOT / "scripts/r13/profile_native.py"),
                       BREPS=str(breps), OUT=str(output), WHEEL=str(work / "wheel"),
                       JOBS=json.dumps(jobs[i::workers]))
            for key in ("PYTHONPATH", "PYTHONHOME", "LD_LIBRARY_PATH", "PYTHONOPTIMIZE"):
                env.pop(key, None)
            log = output / f"worker-{i}.log"
            with log.open("xb") as stream:
                proc = subprocess.run([env["FREECAD_CMD"], "-c"], cwd=home, env=env,
                                      input=CONSOLE.encode(), stdout=stream, stderr=subprocess.STDOUT)
            if proc.returncode:
                raise RuntimeError(f"Native profile check failed, see {log}")
            return json.loads((home / "results.json").read_bytes())

        with concurrent.futures.ThreadPoolExecutor(workers) as pool:
            results = sorted((row for group in pool.map(batch, range(workers)) for row in group),
                             key=lambda r: r["source"])
    if [r["source"] for r in results] != jobs:
        raise ValueError("Missing native sheet evidence")
    parts = {p["part"] for r in results for p in r["profiles"]}
    changed = {p["part"] for r in results for p in r["profiles"] if p["reprofiled"]}
    if len(parts) != 255 or changed != WITNESSES.keys() | risers | {"02D-03", "07D-05"}:
        raise ValueError("Incomplete part or correction inventory")
    saved_screen(output)
    stock = replay(output, workers)
    if {r["path"]: r["sha256"] for r in stock} != {r["path"]: r["sha256"] for r in results}:
        raise ValueError("Native and stock evidence diverged")
    if any(digest(breps / name) != sha for name, sha in provided.items()):
        raise ValueError("R13 inputs changed during generation")
    report = {"status": "PASS", "manufacturing": "BLOCKED", "wheel_sha256": WHEEL_SHA256,
              "breps": provided, "holds_sha256": digest(output / "profile-holds.json"),
              "stock_sha256": digest(output / "profile-stock.json"),
              "freecad": "1.0.0", "occt": "7.7.2",
              "witnesses": sum(map(len, WITNESSES.values())), "jobs": results}
    (output / "profile.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(f"PASS {len(results)} sheets, {len(parts)} parts, {len(changed)} new outlines. Manufacturing BLOCKED.")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("breps", "wheel", "output"):
        parser.add_argument("--" + arg, type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=3)
    run(**vars(parser.parse_args()))
