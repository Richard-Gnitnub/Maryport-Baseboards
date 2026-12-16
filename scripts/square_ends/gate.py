"""Mandatory native check of the present review and successive frame assemblies.

Run from the repository root with absolute paths for the verified FreeCAD
runtime download directory and a new evidence directory. The old model is a
permanent failing example, never the source of expected square angles.
"""

import json
import os
import subprocess
import sys
import tempfile
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

MODEL = Path("sources/SquareEnds/Curves_Assembly.FCStd")
BASE = Path("sources/Western/Curves_Assembly.FCStd")
HISTORY = Path("docs/square-ends/history.json")
HISTORY_SHA = "8065ea119663be224d650daff16a53677b0ec357cd706b3d150dd9e427503b24"
CHECK = Path("scripts/square_ends/check_ends.py")
EPS = 1e-5
DEFECTS = {
    "Frame_S1JoinC1_S1",
    "Frame_S1JoinS1_C2",
    "Module_C3AMatingCheek",
    "Module_C3BMatingCheek",
}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def applies(path):
    with ZipFile(path) as z:
        need(
            z.namelist().count("Document.xml") == 1, "Invalid CAD archive " + str(path)
        )
        xml = z.read("Document.xml").lower()
    hints = (
        b"module mating cheek",
        b"seam panel",
        b"matingcheek",
        b"frame_s1join",
        b"mating end panel",
    )
    return "assembly" in path.stem.lower() or any(h in xml for h in hints)


def candidates(root):
    """Exempt historical evidence by path AND original bytes only."""
    need(digest(root / HISTORY) == HISTORY_SHA, "Historical register changed")
    old = json.loads((root / HISTORY).read_bytes())
    for key, h in old.items():
        path = root / key
        need(
            path.is_file() and not path.is_symlink() and digest(path) == h,
            "Historical reference " + key,
        )
    targets = []
    for folder in ("sources", "docs"):
        for p in (root / folder).rglob("*"):
            if p.suffix.lower() != ".fcstd" or p.relative_to(root).as_posix() in old:
                continue
            need(p.is_file() and not p.is_symlink(), "Linked assembly")
            if applies(p):
                targets.append(p)
    need(root / MODEL in targets, "Missing square end assembly")
    return sorted(targets)


def verify(data, path):
    need(
        data["assembly"] == digest(path)
        and data["parent"] == digest(BASE)
        and data["checker"] == digest(CHECK),
        "Evidence identity",
    )
    need(
        data["FreeCAD"] == ["1", "1", "4"]
        and data["OCCT"] == "7.8.1"
        and data["limit_mm"] == EPS,
        "Toolchain or tolerance",
    )
    need(data["status"] == "PASS" and not data["faults"], "End failure")
    need(len(set(data["rejected_controls"])) >= 6, "Missing controls")
    parts = data["parts"]
    need(
        len(parts) >= 22
        and data["panel_count"] == len(parts)
        and data["external_sections"] == len(parts) * 6,
        "Coverage",
    )
    count = 0
    for name, part in parts.items():
        need(
            not part["faults"] and set(part["layers"]) == {"lower", "body", "upper"},
            "Incomplete panel " + name,
        )
        for layer, stations in part["layers"].items():
            need(len(stations) >= 2 and len(stations) % 2 == 0, "End pair")
            count += len(stations) - 2
            for row in stations:
                a, b = row["stations_mm"]
                need(
                    abs(b - a) <= EPS and abs(b - a - row["delta_mm"]) < 1e-10,
                    "Non-square " + name + " " + layer,
                )
    need(count == data["shoulders"] and count >= 224, "Shoulder inventory")


def run(runtime, out):
    sys.path.insert(0, str(Path("scripts").resolve()))
    from run_assembly_regression import verified_runtime

    out.mkdir()
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    targets = candidates(Path("."))
    summary = {}
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        usr = verified_runtime(runtime.resolve(), home).parent / "usr"
        env = {
            "PATH": os.environ["PATH"],
            "HOME": tmp,
            "PYTHONNOUSERSITE": "1",
            "LD_LIBRARY_PATH": str(usr / "lib"),
            "PYTHONPATH": os.pathsep.join(map(str, [usr / "lib", home / "wheel"])),
        }
        for i, path in enumerate([BASE, *targets]):
            report = out / f"ends-{i}.json"
            original = digest(path)
            result = subprocess.run(
                [usr / "bin/python", "-B", CHECK, path, report],
                env=env,
                capture_output=True,
                check=False,
                text=True,
            )
            need(report.is_file(), "Missing end inspection " + result.stderr[-500:])
            data = json.loads(report.read_bytes())
            need(
                digest(path) == original == data["assembly"]
                and data["checker"] == digest(CHECK),
                "Assembly drift",
            )
            if path == BASE:
                need(
                    result.returncode != 0
                    and data["status"] == "FAIL"
                    and set(data["faults"]) == DEFECTS,
                    "Old S1 / C3 bevels escaped detection",
                )
                state = "REJECTED AS EXPECTED"
            else:
                need(
                    result.returncode == 0,
                    "End check failed " + str(path) + " " + result.stderr[-650:],
                )
                verify(data, path)
                state = "PASS"
            summary[str(path)] = {
                "result": state,
                "assembly": original,
                "report": report.name,
                "sha256": digest(report),
                "panels": data["panel_count"],
                "end_sections": data["external_sections"],
                "shoulders": data["shoulders"],
            }
            print(
                state,
                path,
                data["external_sections"],
                "end sections,",
                data["shoulders"],
                "shoulders",
                flush=True,
            )
    need(candidates(Path(".")) == targets, "Assembly set changed")
    (out / "summary.json").write_text(
        json.dumps({"commit": commit, "files": summary}, indent=2) + "\n"
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
