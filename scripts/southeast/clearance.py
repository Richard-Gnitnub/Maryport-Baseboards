"""Compare C3 contacts, the full door sweep and every parallel gap to ApprovedEnds.

Run in FreeCAD Python with scripts on PYTHONPATH
    python -B scripts/southeast/clearance.py MODEL.FCStd FRESH.json JOBS
"""

import itertools
import json
import math
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from subprocess import run

import FreeCAD as App
import Part
from western import check_parallel
from western.check_retained import need

OLD = Path("sources/ApprovedEnds/Curves_Assembly.FCStd")
LOCK = "4d59a0944dfc6fe31a089710643c54b7dd0bff0afe844d1311431f026f29e58b"
EPS = 0.00001
CHANGED = {
    f"Module_C3{side}{role}"
    for side, webs in (("A", ("Web01_1", "Web05_1")), ("B", ("Web02_1", "Web06_1")))
    for role in ("UpperFormer", "LowerFormer", *webs)
}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def inspect(target, job, total, out):
    with tempfile.TemporaryDirectory() as temp:
        docs = []
        revisions = []
        for file, name in [(OLD, "Parent"), (target, "Candidate")]:
            path = Path(temp) / (name + ".FCStd")
            path.write_bytes(file.read_bytes())
            revisions.append(digest(path))
            doc = App.openDocument(str(path))
            doc.recompute()
            need(all("Invalid" not in o.State for o in doc.Objects), name + " solve")
            docs.append(doc)
        need(revisions[0] == LOCK, "ApprovedEnds reference")
        old, now = [
            {
                obj.Name: obj.Shape
                for obj in doc.Objects
                if obj.TypeId == "Part::Feature" and obj.Role != "Reference"
            }
            for doc in docs
        ]
        need(len(now) == 337 and old.keys() == now.keys(), "Physical inventory")
        need(CHANGED | {"DoorSweep"} <= now.keys(), "Changed set or door")
        counts = {"affected": 0, "door": 0, "direct": 0, "new": 0}
        contacts = {}
        boxes = [{k: o.BoundBox for k, o in shapes.items()} for shapes in (old, now)]
        pairs = [
            (a, b)
            for a, b in itertools.combinations(sorted(now), 2)
            if a in CHANGED or b in CHANGED or "DoorSweep" in (a, b)
        ]
        # Check both envelopes. Preserve inherited contacts even if a
        # candidate has lost enough material to miss a former contact.
        direct = [
            (a, b) for a, b in pairs if any(box[a].intersect(box[b]) for box in boxes)
        ]
        for a, b in pairs[job::total]:
            counts["affected"] += int(a in CHANGED or b in CHANGED)
            counts["door"] += int("DoorSweep" in (a, b))
        for a, b in direct[job::total]:
            counts["direct"] += 1
            prior, overlap = [
                abs(shapes[a].common(shapes[b]).Volume) for shapes in (old, now)
            ]
            need(math.isfinite(prior + overlap), f"Invalid overlap {a} {b}")
            if max(prior, overlap) >= EPS:
                need(
                    min(prior, overlap) >= EPS and abs(overlap - prior) <= EPS,
                    f"Changed interference {a} {b} {prior} {overlap}",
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
                    "sha256": revisions[1],
                    "parallel": parallel,
                    "direct": len(direct),
                },
                allow_nan=False,
            )
        )


def main(target, out, cores):
    need(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1", "Runtime"
    )
    need(digest(OLD) == LOCK, "Parent")
    need(cores > 0 and not out.exists(), "Fresh output")
    candidate = digest(target)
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
    need(
        {r["sha256"] for r in rows} == {candidate}
        and digest(target) == candidate
        and digest(OLD) == LOCK,
        "Mixed revisions",
    )
    counts = {k: sum(row["counts"][k] for row in rows) for k in rows[0]["counts"]}
    need(
        counts["affected"] == 2660
        and counts["door"] == 336
        and counts["direct"] > 0
        and {r["direct"] for r in rows} == {counts["direct"]},
        "Pair count",
    )
    contacts = {k: v for row in rows for k, v in row["contacts"].items()}
    need(sum("DoorSweep" in k for k in contacts) == 2, "Inherited door lip contacts")
    with out.open("x") as f:
        json.dump(
            {
                "status": "PASS",
                "counts": counts,
                "contacts": contacts,
                "sha256": candidate,
                "parent": LOCK,
                "checker_sha256": digest(Path(__file__)),
                "parallel_checker_sha256": digest(Path(check_parallel.__file__)),
                "freecad": App.Version()[:3],
                "occ": Part.OCC_VERSION,
                "threshold_mm3": EPS,
                "parallel": rows[0]["parallel"],
            },
            f,
            indent=2,
            sort_keys=True,
            allow_nan=False,
        )
        f.write("\n")
    print("PASS", counts, len(contacts), "inherited contacts", candidate)


if __name__ == "__main__":
    if sys.argv[1] == "--shard":
        inspect(
            Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), Path(sys.argv[5])
        )
    else:
        main(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
