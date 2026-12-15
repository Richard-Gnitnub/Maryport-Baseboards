"""Verify the complete curved-perimeter revision on top of fresh S1 evidence."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor, as_completed
from multiprocessing import get_context
from pathlib import Path

from curves import accept, ends, handoff, source
from engineering_integrity import git
from r14.plan import ROOT, digest, require

AREAS = {"Assembly": 0, "Ends": 21, "Formers": 22, "Walls": 40}


def write(path, data):
    with path.open("x") as f:
        json.dump(data, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")


def artifacts(folder):
    result = {}
    for path in sorted(folder.rglob("*")):
        require(not path.is_symlink(), "Linked corner output")
        if path.is_file() and path.suffix not in (".log", ".txt"):
            result[path.relative_to(folder).as_posix()] = digest(path)
    require(result, "Empty corner evidence " + folder.name)
    return result


def compile_reports(results, commit):
    folder = results / "Curves"
    prior = handoff.read(results / "Flush.json")
    require(
        prior["commit"] == commit
        and prior["status"] == "PASS"
        and prior["manufacturing"] == "BLOCKED"
        and digest(source.MODEL) == source.SHA,
        "Stale corner input",
    )
    reports = {}
    for area, n in AREAS.items():
        path = folder / (area + ".json")
        section = handoff.read(path)
        row = section["report"]
        jobs = row["jobs"]
        require(
            section["commit"] == commit
            and section["model"] == source.SHA
            and row["status"] == "PASS"
            and row["manufacturing"] == "BLOCKED"
            and len(jobs) == len(set(jobs)) == n
            and all(item.endswith(".FCStd") for item in jobs)
            and set(jobs)
            == {
                p.relative_to(folder / area).as_posix()
                for p in (folder / area).rglob("*.FCStd")
            },
            "Wrong component manifest " + area,
        )
        require(section["hashes"] == artifacts(folder / area), "Changed output " + area)
        reports[area] = row
    a = reports["Assembly"]
    require(
        a
        == {
            **handoff.read(folder / "Assembly/Assembly.json"),
            "jobs": [],
            "sha256": digest(folder / "Assembly/Assembly.json"),
        },
        "Assembly report changed",
    )
    require(
        a["commit"] == commit
        and a["model"] == source.SHA
        and a["regeneration"] == "PASS"
        and a["sha256"] == digest(folder / "Assembly/Assembly.json")
        and a["pairs"]["new"] == 0
        and a["openings"] == 149
        and a["routes"] == 23
        and a["collar_pilots"] == 126,
        "Incomplete assembly evidence",
    )
    accept.axes(a["axes"])
    accept.edges(a["edges"])
    accept.sockets(a["sockets"])
    f = reports["Formers"]
    w = reports["Walls"]
    require(f["model_sha256"] == w["model_sha256"] == source.SHA, "Mixed CAM sources")
    require(
        (f["prior_missing"], f["slots"], f["seats"], f["through"]) == (62, 74, 142, 177)
        and w["pilot_counts"] == {"wing": 18, "edge": 14}
        and w["seats"] == 6
        and w["clearances"] == 6,
        "Curved machining inventory",
    )
    checks = {p: handoff.read(folder / "Ends" / (p + ".json")) for p in ends.ENDS}
    require(
        reports["Ends"] == ends.check(checks, folder / "Ends"), "Stale secondary setups"
    )
    files = {}
    for p in sorted(folder.rglob("*")):
        require(not p.is_symlink(), "Linked corner evidence")
        if p.is_file() and p.suffix in (".FCStd", ".json", ".brep", ".brp"):
            files[p.relative_to(results).as_posix()] = digest(p)
    order, jobs = handoff.record(results, reports)
    return {
        "status": "PASS",
        "commit": commit,
        "model": source.SHA,
        "manufacturing": "BLOCKED",
        "physical_validation": "NOT RUN",
        "files": files,
        "sheets": order,
        "active_jobs": jobs,
        "joint_axes": handoff.joints(folder, a),
        "parent": digest(results / "Flush.json"),
    }


def validate(results, commit):
    path = results / "Curves.json"
    record = handoff.read(path)
    require(
        record == compile_reports(results, commit), "Changed curved perimeter evidence"
    )
    return {**record["files"], path.name: digest(path)}


def run(results, runtime):
    from curves import former, wall

    commit = git("rev-parse", "HEAD").decode().strip()
    require(
        not git("status", "--porcelain")
        and not results.is_relative_to(ROOT)
        and handoff.read(results / "Flush.json")["commit"] == commit,
        "Fresh S1 results required",
    )
    folder = results / "Curves"
    folder.mkdir()

    def component(name, report):
        write(
            folder / (name + ".json"),
            dict(
                commit=commit,
                model=source.SHA,
                report=report,
                hashes=artifacts(folder / name),
            ),
        )
        print("PASS", name, len(report["jobs"]), "corner jobs", flush=True)

    # The inherited stock adapter has a single GEOS context and WKT reader.
    # Give concurrent callers separate interpreters and library contexts.
    with ProcessPoolExecutor(max_workers=3, mp_context=get_context("spawn")) as pool:
        tasks = [
            (name, pool.submit(func, results, folder / name, runtime))
            for name, func in (
                ("Assembly", accept.run),
                ("Formers", former.run),
                ("Walls", wall.run),
                ("Ends", ends.run),
            )
        ]
        areas = {future: name for name, future in tasks}
        for future in as_completed(areas):
            component(areas[future], future.result())
    require(
        git("rev-parse", "HEAD").decode().strip() == commit
        and not git("status", "--porcelain"),
        "Candidate changed during corner replay",
    )
    write(results / "Curves.json", compile_reports(results, commit))
    validate(results, commit)
    print("PASS six curved runs · 32 sheet selections · 12 matched fixing pairs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    parser.add_argument("--runtime", type=Path, required=True)
    args = parser.parse_args()
    run(args.results.resolve(), args.runtime.resolve())
