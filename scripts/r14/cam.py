"""Project the R14 wiring stations onto the registered R12 blanks, then replay R14 sheet jobs."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "sources/R12/nine-sheet-holding-tabs/files"
FEATURES = SOURCE / "Approved_Features"
CHEEKS = {"06D-03", "06D-04", "05D-05", "06D-01", "02D-10", "02D-11"}
# Independent layout coordinates, mm. The fixed assembly route supplies either
# X or Y. Solve the remaining coordinate at the registered mid-plane, Z -6.
STATIONS = [
    ("C1 outer", "06D-03 06D-04", "X", 170),
    ("C1 inner", "06D-03 06D-04", "X", 333.12807310928457),
    ("C2 outer", "05D-05 06D-01", "X", 170),
    ("C2 inner", "05D-05 06D-01", "X", 333.1280447166087),
    ("C3 outer", "02D-10 02D-11", "Y", 170),
    ("C3 inner", "02D-10 02D-11", "Y", 280),
    ("C1A", "01D-04 02D-03", "Y", 2561.25),
    ("C1B", "07A-01", "X", 778.75),
    ("S1", "03D-04", "Y", 1670),
    ("C2A", "03D-02 02A-04", "Y", 778.75),
    ("C2B", "07A-03", "X", 1001.25),
    ("S3", "03C-05", "X", 1444.25),
    ("C3A", "03C-02", "X", 1875),
    ("C3B", "05D-10", "X", 2375),
    ("S4", "04D-02", "Y", 1335),
    ("S5", "04D-05", "Y", 2005),
    ("C4", "09B-02", "Y", 2715),
    ("S6", "01D-07", "X", 1410),
    ("West", "06D-03 06D-09 04B-03 05D-09 03D-06 06D-04 03D-01 05D-05 06D-10 "
             "01A-05 03D-07 04D-07 06D-01 08D-02 06D-11 07D-01 09B-03 01C-02", "X", 287.5),
    ("East", "05D-10 04D-06 02C-09 02C-01 02C-02 02C-05 02C-06 03C-08 05B-03", "X", 2640),
]


def check(ok, issue):
    if not ok:
        raise ValueError(issue)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def locked(name, checksum):
    raw = (FEATURES / name).read_bytes()
    check(sha256(raw).hexdigest() == checksum, f"Unexpected {name}")
    return json.loads(raw)


def stations():
    parts = locked("Feature_Source_Alignment.json",
                   "180f3ac8824d1c2768c89a0600e14fb6fb290ed3bc841c9567fa71bfced1b3a7")
    index = {r["part_id"]: r for r in parts["parts"]}
    rows = []
    for label, names, axis, station in STATIONS:
        for key in names.split():
            part = index[key]
            m = part["rigid_transform"]
            xyzw = [0., 0., 1400., 1.]
            i = "XY".index(axis)
            xyzw[i] = station
            xyzw[1-i] = (-6 - math.fsum(a*b for a, b in zip(m[2], xyzw))) / m[2][1-i]
            x, y, z = (math.fsum(a*b for a, b in zip(row, xyzw)) for row in m[:3])
            check(abs(z + 6) < 1e-8 and part["source_thickness_mm"] == 12, f"{key} stock plane")
            rows.append(dict(part_id=key, blank_id=key[:3], cad_object=part["cad_object"],
                             route=label, assembly_xyz_mm=xyzw[:3], x_mm=x, y_mm=y,
                             diameter_mm=30.4 if key in ("02D-10", "02D-11") else 30.,
                             bottom_z_mm=-12.))
    check(len(rows) == 53 and len({r["part_id"] for r in rows}) == 42 and
          len({r["blank_id"] for r in rows}) == 17, "R14 wiring inventory incomplete")
    return rows


def plan():
    """Reconcile every original first-face bore. Replace only the twelve obsolete cheek ports."""
    jobs = locked("Feature_Cut_Plan.json", "53b0e2d5c67ba272461e4ac86d45a2069ed04629b6c9cd5ecd3f0288ee90d818")
    rows = stations()
    changed = {}
    obsolete = Counter()
    for job in jobs["jobs"]:
        blank = job["blank_id"]
        additions = [r for r in rows if r["blank_id"] == blank]
        if not additions:
            continue
        operations = []
        for op in job["approved_bore_operations"]:
            bores = []
            for b in op["bores"]:
                if b["diameter_mm"] == 30 and b["part_id"] in CHEEKS:
                    obsolete[b["part_id"]] += 1
                    continue
                bores.append({k: b[k] for k in ("part_id", "x_mm", "y_mm", "diameter_mm", "bottom_z_mm")})
            if op["depth_mm"] == -12:
                bores.extend(additions)
            operations.append(dict(operation=op["operation"], depth_mm=op["depth_mm"], bores=bores))
        check([op["depth_mm"] for op in operations].count(-12) == 1, f"Ambiguous pocket job {blank}")
        changed[blank] = dict(path=job["path"].replace("R12_", "R14_"), blank_id=blank,
                              approved_bore_operations=operations, additions=additions)
    check(obsolete == {pid: 2 for pid in CHEEKS} and len(changed) == 17, "Cheek supersession error")
    return changed


def _inputs(r13, breps):
    # Check source scripts before importing native and stock helpers.
    manifest = ROOT / "baselines/R12/holding_tabs_manifest.json"
    check(digest(manifest) == "72df1093cff1158f1715f35773154cf3bb3a17bcbfa8ad5c8e0811b47d2f189a",
          "Untrusted R12 CAM manifest")
    files = json.loads(manifest.read_bytes())["files"]
    check(len(files) == 324 and all(digest(SOURCE / f["path"]) == f["sha256"] for f in files),
          "Changed R12 CAM input")
    approved = json.loads((r13 / "verified.json").read_bytes())
    for name in ("profiles/profile.json", "sequence.json"):
        check(digest(r13 / name) == approved["reports"][name], f"R13 input changed {name}")
    profiles = json.loads((r13 / "profiles/profile.json").read_bytes())
    check(profiles["status"] == "PASS" and len(profiles["jobs"]) == 32 and
          all(digest(r13 / "profiles" / j["path"]) == j["sha256"] for j in profiles["jobs"])
          and profiles["breps"] == {str(p.relative_to(r13 / "breps")): digest(p)
                                    for p in (r13 / "breps").rglob("*.brep")}, "Stale R13 sheet input")
    refs = {p.stem: digest(p) for p in breps.glob("*.brep")}
    check(set(refs) == {r["part_id"] for r in stations()}, "Unexpected R14 stock-space BReps")
    return refs


def _solve(r13, breps, output, workers):
    from r13.profile import CONSOLE
    # Start large jobs first. Each isolated worker has a disposable FreeCAD profile.
    jobs = sorted(plan().values(), key=lambda j: -len(j["approved_bore_operations"][-1]["bores"]))
    with tempfile.TemporaryDirectory(prefix="maryport-r14-cam-") as scratch:
        def batch(i):
            home = Path(scratch) / str(i)
            home.mkdir()
            items = [j["blank_id"] for j in jobs[i::workers]]
            env = dict(os.environ, HOME=str(home), QT_QPA_PLATFORM="offscreen", PYTHONNOUSERSITE="1",
                       PYTHONDONTWRITEBYTECODE="1", NATIVE=str(Path(__file__).with_name("cam_native.py").resolve()),
                       R13_INPUT=str(r13), R14_CAM=str(output), R14_BREPS=str(breps),
                       R14_BATCH=json.dumps(items))
            for key in ("PYTHONPATH", "PYTHONHOME", "LD_LIBRARY_PATH", "PYTHONOPTIMIZE"):
                env.pop(key, None)
            log = output / f"worker-{i}.log"
            with log.open("xb") as stream:
                proc = subprocess.run([env["FREECAD_CMD"], "-c"], cwd=home, env=env, input=CONSOLE.encode(),
                                      stdout=stream, stderr=subprocess.STDOUT)
            check(proc.returncode == 0 and (home / "verified.json").is_file(),
                  f"R14 native CAM failed: {log.read_bytes()[-1600:]!r}")
            return json.loads((home / "verified.json").read_bytes())

        with ThreadPoolExecutor(workers) as pool:
            return sorted((job for group in pool.map(batch, range(workers)) for job in group),
                          key=lambda j: j["path"])


def _sheet(unit):
    """Replay actual stored geometry, all first-face cuts, stock, openings and retention."""
    from bore_regression import verify_project
    from stock_regression import run_one
    output, job, fixture, openings = unit
    path = output / job["path"]
    bores = verify_project(output, job)
    check(bores["passed"], f"{path.name}: {bores.get('failure')}")
    stock = run_one((job["path"], path.read_bytes(), fixture, openings))
    check(stock["passed"], f"{path.name}: {stock.get('failure')}")
    check(stock["sha256"] == bores["sha256"] == digest(path), f"{path.name} changed during replay")
    return {"stock": stock, "bores": bores}


def _replay(output, workers):
    sys.path.insert(0, str(SOURCE / "Regression"))
    from stock_regression import group_openings
    from verify_profile_controls import (check_tabs, compare_fields, operations,
                                         reference_archive, tab_schedules)
    fixtures = {r["blank_id"]: r for r in json.loads((SOURCE / "FixturePlan.json").read_bytes())["jobs"]}
    openings, _ = group_openings(SOURCE / "Approved_Openings.json")
    units = []
    with reference_archive() as package:
        schedules = tab_schedules(package)
        for key, job in plan().items():
            fixture = fixtures[key]
            name = fixture["path"]
            schedule = schedules[name]
            with ZipFile(output / job["path"]) as candidate, ZipFile(SOURCE / name) as source:
                original, expected = operations(source)
                objects, order = operations(candidate)
                check(order == expected and set(order) == set(schedule), f"{name} changed tab order")
                for item in order:
                    check_tabs(candidate, objects[item], schedule[item])
                    compare_fields(original[item], objects[item], "Base", "PartID", "ToolController",
                                   "Radius", "SegmentationFactor")
            units.append((output, job, fixture, openings.get(name, [])))
    units.sort(key=lambda u: -sum(len(op["bores"]) for op in u[1]["approved_bore_operations"]))
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(_sheet, units))


def gauge(raw, spec):
    """Check native concentric cutting rings at every depth without polygonizing the arcs."""
    targets = {(row["x_mm"], row["y_mm"]): row for row in spec["bores"] if row["diameter_mm"] >= 30}
    layers = {p: {-1.5 * i: [] for i in range(1, 9)} for p in targets}
    check(targets, "No wiring pockets")
    pos = (0., 0., 10.)
    ring = []
    active = None
    for line in raw.splitlines():
        words = line.split("(")[0].split()
        if not words:
            continue
        motion = words[0]
        args = {w[0]: float(w[1:]) for w in words[1:]}
        end = tuple(args.get(k, v) for k, v in zip("XYZ", pos))
        if motion == "G1":
            check(not ring, "Disconnected wiring arc")
            active = next((p for p, row in targets.items()
                           if math.dist(end[:2], p) <= row["diameter_mm"]/2), None)
        elif motion == "G0":
            if active is not None:
                check(ring and pos[:2] == start and abs(sweep - math.tau) < .0001,
                      "Wiring ring does not close")
                layers[active][pos[2]].append((min(ring), max(ring)))
                active, ring = None, []
        elif active is not None:
            check(motion == "G3" and pos[2] == end[2] and pos[2] in layers[active],
                  "Unexpected wiring motion or depth")
            centre = (pos[0] + args["I"], pos[1] + args["J"])
            deviation = math.dist(active, centre)
            r1, r2 = math.dist(pos[:2], centre), math.dist(end[:2], centre)
            check(deviation < .000003 and abs(r1-r2) < .000003, "Off-axis wiring arc")
            if not ring:
                start = pos[:2]
                sweep = 0.
            a, b = (math.atan2(p[1]-active[1], p[0]-active[0]) for p in (pos, end))
            sweep += (b-a) % math.tau
            ring.extend((min(r1, r2)-deviation, max(r1, r2)+deviation))
        pos = end
    check(not ring, "Unretracted wiring operation")
    results = []
    for centre, row in targets.items():
        low = []
        high = []
        for depth, radii in layers[centre].items():
            check(radii, f"{row['part_id']} missing wiring pass at {depth}")
            reach = 0.
            for r_min, r_max in sorted(radii):
                check(r_max - 1.5875 <= reach, "Uncut island in wiring pocket")
                reach = r_min + 1.5875
            low.append(reach*2)
            high.append(2*(max(r[1] for r in radii)+1.5875))
        nominal = row["diameter_mm"]
        check(nominal - .002 <= min(low) <= max(high) <= nominal,
              f"{row['part_id']} wiring gauge fails: {min(low)}, {max(high)}")
        results.append(dict(part=row["part_id"], xy=list(centre), diameter_mm=nominal,
                            min_cut_mm=min(low), max_cut_mm=max(high)))
    return results


def stored_gauges(output, job):
    from verify_profile_controls import operations, prop
    spec, = [o for o in job["approved_bore_operations"] if o["depth_mm"] == -12]
    with ZipFile(output / job["path"]) as archive:
        objects, _ = operations(archive)
        path = prop(objects[spec["operation"]], "Path").get("file")
        return gauge(archive.read(path).decode(), spec)


def verify_schedule(jobs):
    """Independently project the design register and compare active operation assignments."""
    from r14.plan import schedule, stock
    geometry, panels = schedule(), stock()
    expected = plan()
    check(set(jobs) == set(expected), "Missing affected blank")
    paths = {}
    additions = []
    for key, job in jobs.items():
        rows = [b for op in job["approved_bore_operations"] for b in op["bores"]]
        check(rows and sum("route" in r for r in rows) == len(job["additions"]),
              f"{key} missing through pocket")
        for row in rows:
            if "route" not in row:
                continue
            pid = row["part_id"]
            choices = []
            for target in geometry[pid]:
                xy = [sum(a*b for a, b in zip(t, target["centre"] + [1]))
                      for t in panels[pid]["rigid_transform"][:2]]
                if (row["diameter_mm"] == target["diameter"] and
                        math.dist(xy, [row["x_mm"], row["y_mm"]]) < .000001):
                    choices.append(target["path"])
            check(len(choices) == 1, f"{pid} stock target disagrees with R14 assembly")
            paths[pid, choices[0]] = row
            additions.append(row)
        check(job == expected[key], f"{key} altered first-face plan")
    check(len(paths) == len(additions) == sum(map(len, geometry.values())) == 53,
          "Incomplete assembly-to-blank mapping")
    return [dict(row, route=path) for (_, path), row in sorted(paths.items())]


def _order(r13, jobs):
    from r13.sequence import validate as check_sequence
    order = json.loads((r13 / "sequence.json").read_bytes())
    check_sequence(order)
    blanks = order["blanks"]
    for row in blanks:
        if row["blank"] in jobs:
            job = jobs[row["blank"]]
            row["supersedes"] = row["sheet"]
            row["sheet"] = job["path"]
            row["through_operation"] = next(o["operation"] for o in job["approved_bore_operations"]
                                            if o["depth_mm"] == -12)
    return blanks


def run(r13, breps, output, workers=3):
    """Generate review copies in a fresh directory. No controller files are written."""
    r13, breps, output = (Path(p).resolve() for p in (r13, breps, output))
    check(not output.is_relative_to(ROOT) and 1 <= workers <= 8, "Use fresh external CAM output")
    output.mkdir(parents=True)
    refs = _inputs(r13, breps)
    jobs = plan()
    mapping = verify_schedule(jobs)
    native = _solve(r13, breps, output, workers)
    stock = {r["stock"]["path"]: r for r in _replay(output, workers)}
    by_path = {j["path"]: j for j in jobs.values()}
    for row in native:
        row.update(stock[row["path"]])
        row["gauges"] = stored_gauges(output, by_path[row["path"]])
    report = dict(status="PASS", manufacturing="BLOCKED", freecad="1.0.0", occt="7.7.2",
                  wiring=sum(len(r["gauges"]) for r in native),
                  bores=sum(op["bores_checked"] for r in native for op in r["bores"]["operations"]),
                  changes=len(mapping), register=mapping, jobs=native, breps=refs, sequence=_order(r13, jobs))
    (output / "cam.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    return validate(r13, breps, output)


def validate(r13, breps, output):
    """Recheck expected files, measured paths, stock runs and stage handoffs after generation."""
    refs = _inputs(r13, breps)
    jobs = plan()
    report = json.loads((output / "cam.json").read_bytes())
    check(report["status"] == "PASS" and report["manufacturing"] == "BLOCKED"
          and report["freecad"] == "1.0.0" and report["occt"] == "7.7.2"
          and report["breps"] == refs and report["register"] == verify_schedule(jobs)
          and report["sequence"] == _order(r13, jobs), "Invalid R14 CAM provenance")
    expected = {j["path"]: j for j in jobs.values()}
    profiles = json.loads((r13 / "profiles/profile.json").read_bytes())["jobs"]
    parts = {j["path"].replace("R13_", "R14_"): {x["part"] for x in j["profiles"]} for j in profiles}
    files = {str(p.relative_to(output)) for p in output.rglob("*.FCStd")}
    check(len(report["jobs"]) == len(files) == 17 and
          {r["path"] for r in report["jobs"]} == files == set(expected), "Incomplete R14 job inventory")
    count = holes = 0
    checked_parts = set()
    for row in report["jobs"]:
        name = row["path"]
        job = expected[name]
        stock, bores = row["stock"], row["bores"]
        path = output / name
        check(not path.is_symlink() and
              row["sha256"] == stock["sha256"] == bores["sha256"] == digest(path) and
              row["source_sha256"] == digest(r13 / "profiles" / name.replace("R14_", "R13_")),
              f"{name} mismatched sheet identity")
        check(stock["path"] == bores["path"] == name and stock["passed"] and bores["passed"] and
              stock["perimeters"] and stock["fixture_stage"]["screws"] and len(stock["cut_layers"]) == 7 and
              row["operation"] == next(op["operation"] for op in job["approved_bore_operations"]
                                       if op["depth_mm"] == -12) and
              row["checked_commands"] > 0 and len(row["parts"]) == len(parts[name]) and
              set(row["parts"]) == parts[name] and
              row["rejected"] == (["absent", "shift_3mm"] if job["blank_id"] == "05B" else []),
              f"{name} missing stock or native evidence")
        check(row["gauges"] == stored_gauges(output, job), f"{name} saved gauge changed")
        checked_parts.update(row["parts"])
        holes += len(row["gauges"])
        for result, op in zip(bores["operations"], job["approved_bore_operations"], strict=True):
            check(result["name"] == op["operation"] and result["depth_mm"] == op["depth_mm"] and
                  result["bores_checked"] == len(op["bores"]) and result["minimum_floor_coverage"] >= .983
                  and result["outside_area_mm2"] < .15, f"{name} incomplete floor coverage")
            count += result["bores_checked"]
    records = [r["stock"] for r in report["jobs"]]
    check(sum(len(s["perimeters"]) for s in records) == 164 and
          sum(p["tabs"] for s in records for p in s["perimeters"]) == 776 and
          sum(len(s["fixture_stage"]["screws"]) for s in records) == 102 and
          sum(len(s["approved_openings"]) for s in records) == 5, "Incomplete R14 retention evidence")
    check(len(checked_parts) == 155 and set(refs) <= checked_parts and
          count == report["bores"] == 525 and holes == report["wiring"] == 149 and
          report["changes"] == 53, "Incorrect R14 material inventory")
    return report
