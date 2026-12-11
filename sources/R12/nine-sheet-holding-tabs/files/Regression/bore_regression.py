"""Check the programmed first-face bores against the approved source inventory."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from math import isclose
from pathlib import Path
from zipfile import ZipFile

from geometry import Geometry, point
from stock_regression import FreeCADProject


def require(condition, message):
    if not condition:
        raise ValueError(message)


def key(item):
    return (item["part_id"],*(round(float(item[n]),6) for n in
                             ("x_mm","y_mm","diameter_mm","bottom_z_mm")))


def cut_area(item):
    return point((float(item["x_mm"]),float(item["y_mm"]))).buffer(
        float(item["diameter_mm"])/2,quadrants=96)


def verify_project(root, expected):
    path = root/expected["path"]
    evidence = {"path":expected["path"],"sha256":sha256(path.read_bytes()).hexdigest(),"operations":[]}
    try:
        with ZipFile(path) as archive:
            cam = FreeCADProject(archive)
            order = cam.ordered("Job")
            op_map = {record["operation"]:record for record in expected["approved_bore_operations"]}
            require([name for name in order if name.startswith("ApprovedBores")]==list(op_map),
                    "Active top-face bores differ from the approved operation list.")
            require(order[:len(op_map)]==list(op_map),"Top-face bores run after another Stage 2 operation.")
            for name, item in op_map.items():
                op, _ = cam.read(name,(0.,0.,10.))
                depth = item["depth_mm"]
                require(op.tool and isclose(op.tool.diameter,3.175,abs_tol=.0001)
                        and isclose(op.minimum_z,depth,abs_tol=.002),
                        f"{name} cutter or bore floor changed.")
                require(all(isclose(float(row["bottom_z_mm"]),depth,abs_tol=.002)
                            for row in item["bores"]),f"{name} contains a feature at another depth.")
                expected_discs = [cut_area(row) for row in item["bores"]]
                expected_floor = Geometry.union(expected_discs)
                upper = op.swept(-.06)
                floor = op.swept(min(-.001,depth+.02))
                coverage = [floor.intersection(disc).area/disc.area for disc in expected_discs]
                require(min(coverage)>=.983,
                        f"{name} clears only {min(coverage):.2%} of an approved bore at its floor.")
                outside = max(area.difference(expected_floor.buffer(.04)).area for area in (upper,floor))
                require(outside<.15,f"{name} cuts {outside:.4f} mm² outside the approved bore locations.")
                evidence["operations"].append({"name":name,"bores_checked":len(coverage),"depth_mm":depth,
                    "minimum_floor_coverage":round(min(coverage),7),"outside_area_mm2":round(outside,6)})
        evidence["passed"] = True
    except (ValueError,KeyError,RuntimeError) as exc:
        evidence.update(passed=False,failure=str(exc))
    return evidence


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("project",type=Path)
    cli.add_argument("--source-plan",type=Path,required=True)
    cli.add_argument("--cut-plan",type=Path,required=True)
    cli.add_argument("--report",type=Path,required=True)
    args = cli.parse_args()
    source = json.loads(args.source_plan.read_text())
    planned = json.loads(args.cut_plan.read_text())
    rows = [feature for job in planned["jobs"] for op in job["approved_bore_operations"] for feature in op["bores"]]
    source_rows = Counter(key(item) for item in source["supported"])
    require(source_rows and Counter(key(row) for row in rows)==source_rows,
            "Programmed top bores do not match the source inventory.")
    jobs = [verify_project(args.project,job) for job in planned["jobs"]]
    count = sum(op["bores_checked"] for job in jobs for op in job["operations"] if job["passed"])
    success = all(j["passed"] for j in jobs) and count==len(rows)
    args.report.parent.mkdir(parents=True,exist_ok=True)
    args.report.write_text(json.dumps({"passed":success,"job_count":len(jobs),"source_bore_count":len(rows),
        "verified_bore_count":count,"source_plan_sha256":sha256(args.source_plan.read_bytes()).hexdigest(),
        "cut_plan_sha256":sha256(args.cut_plan.read_bytes()).hexdigest(),"jobs":jobs},indent=2)+"\n")
    for job in jobs:
        if not job["passed"]:
            print(f"BORE FAIL {job['path']} {job['failure']}")
    if not success:
        raise SystemExit(1)
    print(f"PASS: {count} approved top-face bores")


if __name__=="__main__":
    main()
