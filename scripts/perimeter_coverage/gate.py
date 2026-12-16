"""Apply the carried perimeter rules to each saved assembly after the C3 approval."""

import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from southeast import gate as southeast
from square_ends.gate import digest, need

PREVIOUS = Path("sources/Southeast/Curves_Assembly.FCStd")
PRIOR_SHA = "6f99c6f218020266f2842ce3211257f21da5f84b8d7e3e552bd4da79879e7b20"
MODEL = Path("sources/Perimeters/Curves_Assembly.FCStd")
BASE = Path("scripts/perimeter_coverage")
INSPECT = BASE / "inspect_assembly.py"
WEST = Path("scripts/western/check_edges.py")
CURVE = Path("docs/western/curve.json")
S1 = Path("scripts/square_ends/check_stock.py")
GENERAL = ("west", "seats", "webs", "collars")
EPS = 1e-5
WEB_IDS = {
    "C1A06",
    "C1A07",
    "C1A08",
    "C1B03",
    "C1B09",
    "C2A08",
    "C2A09",
    "C2A10",
    "C2B03",
    "C2B04",
    "C2B07",
    "C3A01",
    "C3A05",
    "C3B02",
    "C3B06",
    "S102",
    "S103",
}
LAYERS = {"Lower", "Upper"}


def candidates(root):
    paths = southeast.candidates(root)
    need(
        root / PREVIOUS in paths and digest(root / PREVIOUS) == PRIOR_SHA, "C3 baseline"
    )
    need(root / MODEL in paths, "Missing integrated perimeters")
    return [p for p in paths if p != root / PREVIOUS]


def coverage(mode, row):
    """Require the measured inventory, not just a successful process exit."""
    if mode == "west":
        need(
            set(row["surfaces"]) == {"1350", "1362", "1438", "1450"}
            and set(row["web_inset_mm"]) == LAYERS,
            "Western layers",
        )
        for gaps in row["web_inset_mm"].values():
            need(
                set(gaps) == {k for k in WEB_IDS if not k.startswith("C3")}
                and all(1.95 <= v <= 2.05 for v in gaps.values()),
                "Western tips",
            )
        need(len(set(row["controls_rejected"])) >= 5, "Western controls")
    elif mode == "s1":
        need(
            set(row["parts"])
            == {
                "Frame_S1JoinC1_S1",
                "Frame_S1JoinS1_C2",
                "Frame_S1LowerFormer",
                "Frame_S1UpperFormer",
            }
            and len(set(row["defects_rejected"])) >= 7,
            "S1 panel and seat changes",
        )
    elif mode == "retained":
        need(
            row["parent"] == PRIOR_SHA
            and row["unchanged"] == 370
            and row["changed"] == ["Module_C1ACollar02", "Module_C2ACollar04"],
            "Collar scope",
        )
    elif mode == "collars":
        need(
            set(row["square"]) == {"C1A", "C2A"}
            and row["open"] == 20
            and row["bearing"] == {"legs": 22, "corner_risers": 70}
            and row["retained_pilots"] == 114
            and len(set(row["retired_supports"])) == 4,
            "Collar inventory",
        )
        for part in row["square"].values():
            need(
                abs(part["added_mm3"] - 388.084715566) <= EPS
                and abs(part["min_driver_clearance_mm"] - 0.8) <= EPS
                and abs(part["cheek_mm"] - 2) <= EPS
                and abs(part["web_mm"] - 2.25) <= EPS
                and part["flange_bores"]
                == part["leg_bolts"]
                == part["blocked_after_lower"]
                == 4,
                "Shoulder or access",
            )
        need(len(set(row["rejected_controls"])) >= 16, "Collar controls")
    elif mode == "seats":
        labels = {
            f"C{i}{half} {layer} {end}"
            for i in (1, 2, 3)
            for half in "AB"
            for layer in LAYERS
            for end in ("front", "rear")
        }
        need(
            row["cheeks"] == 6
            and row["formers"] == 14
            and row["corner_seats"] == 24
            and row["s1_seats"] == 12
            and set(row["gaps_mm"]) == labels
            and all(abs(v - 0.012) <= EPS for v in row["gaps_mm"].values()),
            "Former seats",
        )
        need(len(set(row["rejected_controls"])) >= 4, "Seat controls")
    elif mode == "webs":
        need(
            row["webs"] == 48
            and row["panels"] == 22
            and row["parallel_pairs"] == len(row["gaps_mm"]) == 204
            and min(row["gaps_mm"].values()) >= 40
            and abs(row["gaps_mm"]["Module_C2AWeb08_1 / Module_C2AMatingCheek"] - 50)
            <= EPS,
            "Parallel web margins",
        )
        need(
            set(row["rows"]) == {k + layer for k in WEB_IDS for layer in LAYERS}
            and row["curved_ends"] == 17
            and row["layers"] == 34
            and row["fingers"] == 66
            and row["crossing_layers"] == 8
            and row["single_layers"] == 2
            and row["corner_slots"] == 89,
            "Web joint inventory",
        )
        need(len(set(row["rejected_controls"])) >= 11, "Web controls")
    else:
        raise ValueError("Unknown audit")


def jobs(targets):
    # The former and collar deltas belong only to this revision. Absolute
    # design rules follow every successor, as do the two earlier native gates.
    return [(PREVIOUS, "collars"), (MODEL, "retained"), (MODEL, "s1")] + [
        (p, mode) for p in targets for mode in GENERAL
    ]


def run(runtime, out):
    from run_assembly_regression import verified_runtime

    out.mkdir()
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    targets = candidates(Path("."))
    inputs = {p: digest(p) for p in [PREVIOUS, *targets]}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        usr = verified_runtime(runtime.resolve(), root).parent / "usr"

        def execute(item):
            index, (file, mode) = item
            report = out / f"{index}-{mode}.json"
            home = root / str(index)
            home.mkdir()
            env = {
                "HOME": str(home),
                "PATH": os.environ["PATH"],
                "S1_OUT": str(home),
                "R15_OUT": str(home),
                "PYTHONNOUSERSITE": "1",
                "LD_LIBRARY_PATH": str(usr / "lib"),
                "PYTHONPATH": os.pathsep.join(
                    map(str, [Path("scripts").resolve(), usr / "lib", root / "wheel"])
                ),
            }
            args = {"west": [WEST, file, CURVE, report], "s1": [S1, file, report]}.get(
                mode, [INSPECT, file, report, mode]
            )
            subprocess.run([usr / "bin/python", "-B", *args], env=env, check=True)
            r = json.loads(report.read_bytes())
            need(
                r["assembly"] == inputs[file] == digest(file)
                and r["checker"] == digest(args[0])
                and r["FreeCAD"] == ["1", "1", "4"]
                and r["OCCT"] == "7.8.1",
                "Report identity",
            )
            if args[0] == INSPECT:
                need(r["mode"] == mode and r["Shapely"] == "2.1.2", "Wrong inspection")
                if mode != "retained":
                    need(
                        r["module"] == digest(BASE / (mode + ".py")), "Checker identity"
                    )
            if file == PREVIOUS:
                need(
                    r["status"] == "REJECTED AS EXPECTED"
                    and r["fault"] == "Missing shoulder",
                    "Original collar escaped",
                )
            else:
                need(r["status"] == "PASS", "Inspection failed")
                coverage(mode, r)
            print(r["status"], file, mode, flush=True)
            return {
                "path": str(file),
                "assembly": inputs[file],
                "mode": mode,
                "result": r["status"],
                "report": report.name,
                "sha256": digest(report),
            }

        with ThreadPoolExecutor(max_workers=3) as pool:
            rows = list(pool.map(execute, enumerate(jobs(targets))))
    need(
        candidates(Path(".")) == targets
        and all(digest(k) == v for k, v in inputs.items()),
        "Assembly drift",
    )
    (out / "summary.json").write_text(
        json.dumps({"commit": commit, "files": rows}, indent=2) + "\n"
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
