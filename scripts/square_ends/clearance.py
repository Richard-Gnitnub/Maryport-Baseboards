"""Check all physically affected solid pairs and the complete swept envelope."""

import itertools
import json
import shutil
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from subprocess import run

import FreeCAD as App
import Part
from western import check_parallel

OLD = Path("sources/Western/Curves_Assembly.FCStd")
EPS = 0.00001


def need(ok, label):
    if not ok:
        raise ValueError(label)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def inspect(target, job, total, out):
    with tempfile.TemporaryDirectory() as temp:
        docs = []
        for file, name in [(OLD, "Parent"), (target, "Candidate")]:
            path = Path(shutil.copyfile(file, Path(temp) / (name + ".FCStd")))
            need(digest(path) == digest(file), "Copy")
            doc = App.openDocument(str(path))
            doc.recompute()
            docs.append(doc)
        old, now = [
            {
                obj.Name: obj.Shape
                for obj in doc.Objects
                if obj.TypeId == "Part::Feature" and obj.Role != "Reference"
            }
            for doc in docs
        ]
        need(len(now) == 337 and old.keys() == now.keys(), "Physical inventory")
        changed = {
            "Frame_S1JoinC1_S1",
            "Frame_S1JoinS1_C2",
            "Frame_S1LowerFormer",
            "Frame_S1UpperFormer",
        } | {
            f"Module_C3{side}{role}"
            for side in "AB"
            for role in ("MatingCheek", "UpperFormer", "LowerFormer")
        }
        need(len(changed) == 10, "Scope")
        need(changed <= now.keys(), "Changed set")
        counts = {"affected": 0, "door": 0, "direct": 0, "new": 0}
        contacts = {}
        boxes = {k: o.BoundBox for k, o in now.items()}
        pairs = [
            (a, b)
            for a, b in itertools.combinations(sorted(now), 2)
            if a in changed or b in changed or "DoorSweep" in (a, b)
        ]
        direct = [(a, b) for a, b in pairs if boxes[a].intersect(boxes[b])]
        print("Partition", job, "direct", len(direct), flush=True)
        for a, b in pairs[job::total]:
            counts["affected"] += int(a in changed or b in changed)
            counts["door"] += int("DoorSweep" in (a, b))
        for n, (a, b) in enumerate(direct[job::total]):
            counts["direct"] += 1
            overlap = abs(now[a].common(now[b]).Volume)
            if overlap >= EPS:
                prior = abs(old[a].common(old[b]).Volume)
                need(
                    prior >= EPS and overlap <= prior + EPS,
                    f"New interference {a} {b} {prior} {overlap}",
                )
                contacts[a + " / " + b] = [prior, overlap]
        parallel = check_parallel.check(*docs) if job == 0 else {}
        for doc in docs:
            App.closeDocument(doc.Name)
        out.write_text(
            json.dumps(
                {
                    "counts": counts,
                    "contacts": contacts,
                    "sha256": digest(target),
                    "parallel": parallel,
                }
            )
        )


def main(target, out, cores):
    need(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1", "Runtime"
    )
    need(
        digest(OLD)
        == "30bf3f7f8c89d67b392eb8b13372cd0001c8c73030f50021f401eb22a9fa8575",
        "Parent",
    )
    need(cores > 0 and not out.exists(), "Fresh output")
    with tempfile.TemporaryDirectory() as tmp:

        def worker(i):
            result = Path(tmp) / f"{i}.json"
            run(
                [
                    sys.executable,
                    "-B",
                    __file__,
                    "--shard",
                    target,
                    str(i),
                    str(cores),
                    result,
                ],
                check=True,
            )
            return json.loads(result.read_text())

        with ThreadPoolExecutor(max_workers=cores) as exe:
            rows = list(exe.map(worker, range(cores)))
    need({r["sha256"] for r in rows} == {digest(target)}, "Mixed revisions")
    counts = {k: sum(row["counts"][k] for row in rows) for k in rows[0]["counts"]}
    need(
        counts["affected"] == 3315 and counts["door"] == 336 and counts["direct"] > 0,
        "Pair count",
    )
    contacts = {k: v for row in rows for k, v in row["contacts"].items()}
    out.write_text(
        json.dumps(
            {
                "counts": counts,
                "contacts": contacts,
                "sha256": digest(target),
                "parent": digest(OLD),
                "threshold_mm3": EPS,
                "parallel": rows[0]["parallel"],
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    if sys.argv[1] == "--shard":
        inspect(
            Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), Path(sys.argv[5])
        )
    else:
        main(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
