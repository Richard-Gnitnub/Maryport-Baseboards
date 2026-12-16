"""Require the C3 curve on this and later frame assemblies discovered by the end audit."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from square_ends import gate as ends
from square_ends.gate import digest, need

MODEL = Path("sources/Southeast/Curves_Assembly.FCStd")
PARENT = Path("sources/ApprovedEnds/Curves_Assembly.FCStd")
CHECK = Path("scripts/southeast/check_rim.py")
REVIEW = Path("docs/southeast/c3_curve.json")
CURVE_SHA = "e513a3874ca9e42df625f24aad3de4b813f80d01238809e95e143ae2cf0a046f"
BEFORE = {
    ends.MODEL: "0beef08e914c533811a55bb93bf207b45e5da527510a2b34a302aaff64990915",
    PARENT: "4d59a0944dfc6fe31a089710643c54b7dd0bff0afe844d1311431f026f29e58b",
}
EPS = 1e-5
DEFECTS = {
    "missing Module_C3AUpperFormer",
    "missing Module_C3BWeb02_1",
    "unknown web",
    "new grid under alias",
    "missing rim arc",
    "changed curvature",
    "overlong web",
    "false track centre",
}


def candidates(root):
    paths = ends.candidates(root)
    for file, expected in BEFORE.items():
        need(
            root / file in paths and digest(root / file) == expected,
            "Old assembly changed",
        )
    need(root / MODEL in paths, "Missing southeast assembly")
    need(digest(root / REVIEW) == CURVE_SHA, "Approval changed")
    return [p for p in paths if p.relative_to(root) not in BEFORE]


def identity(data, path):
    need(
        data["assembly"] == digest(path)
        and data["parent"] == BEFORE[PARENT]
        and data["checker"] == digest(CHECK)
        and data["review"] == CURVE_SHA,
        "Evidence mismatch",
    )
    need(
        data["FreeCAD"] == ["1", "1", "4"]
        and data["OCCT"] == "7.8.1"
        and data["Shapely"] == "2.1.2"
        and data["limit_mm"] == EPS,
        "Runtime or tolerance",
    )


def coverage(data):
    need(data["status"] == "PASS" and not data.get("fault"), "Rim failure")
    need(DEFECTS <= set(data["rejected_controls"]), "Missing negative controls")
    need(set(data["surfaces"]) == {"1350", "1362", "1438", "1450"}, "Missing surface")
    for s in data["surfaces"].values():
        need(
            s["edge_counts"] == {"C3A": 2, "C3B": 2}
            and 0 <= s["max_pole_error_mm"] <= EPS
            and 0 <= s["max_join_gap_mm"] <= EPS
            and 0 <= s["max_tangent_delta"] < 1e-8
            and 0 <= s["max_curvature_delta_per_mm"] < 1e-9,
            "Rim profile",
        )
    for key in ("web_inset_mm", "cheek_gaps_mm"):
        need(set(data[key]) == {"Lower", "Upper"}, "Missing layer")
    for layer, gaps in data["web_inset_mm"].items():
        need(
            set(gaps) == {"C3A01", "C3A05", "C3B02", "C3B06"}
            and all(abs(x - 2) <= EPS for x in gaps.values()),
            "Tip coverage " + layer,
        )
        ends_mm = data["cheek_gaps_mm"][layer]
        need(
            set(ends_mm) == {"C3A", "C3B"} and all(v > EPS for v in ends_mm.values()),
            "Cheek gaps",
        )
    track = data["track"]
    need(
        track["vertices"] == 603
        and track["max_radial_error_mm"] <= EPS
        and abs(track["offset_mm"] - 180) <= EPS,
        "Track datum",
    )


def run(runtime, out):
    from run_assembly_regression import verified_runtime

    out.mkdir()
    root = Path(".")
    targets = candidates(root)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    summary = {}
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        usr = verified_runtime(runtime.resolve(), home).parent / "usr"
        env = {
            "HOME": tmp,
            "PATH": os.environ["PATH"],
            "PYTHONNOUSERSITE": "1",
            "LD_LIBRARY_PATH": str(usr / "lib"),
            "PYTHONPATH": os.pathsep.join(map(str, [usr / "lib", home / "wheel"])),
        }
        for i, file in enumerate([PARENT, *targets]):
            report = out / f"curve-{i}.json"
            original = digest(file)
            result = subprocess.run(
                [usr / "bin/python", "-B", CHECK, file, report],
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )
            need(report.is_file(), "No native report " + result.stderr[-500:])
            data = json.loads(report.read_bytes())
            identity(data, file)
            need(digest(file) == original, "Assembly drift")
            if file == PARENT:
                need(
                    result.returncode != 0
                    and data["status"] == "FAIL"
                    and data["fault"] == "Missing rim C3A Z1350",
                    "Superseded perimeter escaped detection",
                )
                status = "REJECTED AS EXPECTED"
            else:
                need(result.returncode == 0, "Curve inspection " + result.stderr[-500:])
                coverage(data)
                status = "PASS"
            summary[str(file)] = {
                "result": status,
                "assembly": original,
                "report": report.name,
                "sha256": digest(report),
            }
            print(status, file, flush=True)
        # These stock differences are specific to the approved C3 revision.
        # Later assemblies still receive the absolute rim, tip and end checks.
        checker = CHECK.with_name("verify.py")
        stock = out / "stock.json"
        env["PYTHONPATH"] = (
            str(Path("scripts").resolve()) + os.pathsep + env["PYTHONPATH"]
        )
        subprocess.run(
            [usr / "bin/python", "-B", checker, MODEL, stock], env=env, check=True
        )
        audit = json.loads(stock.read_bytes())
        need(
            audit["status"] == "PASS"
            and audit["candidate_sha256"]
            == digest(MODEL)
            == summary[str(MODEL)]["assembly"]
            and audit["source_sha256"] == BEFORE[PARENT]
            and audit["checker_sha256"] == digest(checker)
            and audit["valid_recomputed_features"] == 372
            and audit["unchanged_features"] == 364
            and len(audit["defects_rejected"]) == 4
            and len(audit["parts"]) == 8,
            "Incomplete C3 stock inspection",
        )
        summary[str(MODEL)]["stock_sha256"] = digest(stock)
    need(targets == candidates(root), "Assembly inventory changed")
    (out / "summary.json").write_text(
        json.dumps({"commit": commit, "files": summary}, indent=2) + "\n"
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
