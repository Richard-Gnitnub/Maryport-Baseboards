#!/usr/bin/env bash
set -euo pipefail

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
project=$(cd -- "$script_dir/.." && pwd)
results=${1:-"$project/regression-results"}
mkdir -p -- "$results"
native="$results/Native_Voxel_Results.json"
stock="$results/Stock_Removal_Results.json"
opening_plan="$project/Approved_Openings.json"
feature_plan="$project/Approved_Features/Feature_Source_Alignment.json"

MARYPORT_SIM_OPENING_PLAN="$opening_plan" MARYPORT_SIM_FEATURE_PLAN="$feature_plan" \
  MARYPORT_SIM_EXPECT_FEATURE_PARTS=255 MARYPORT_SIM_FEATURE_ONLY=0 \
  bash "$script_dir/run_native_voxel.sh" "$project" "$native" 35
python3 "$script_dir/stock_regression.py" "$project" \
  --fixture-plan "$project/FixturePlan.json" --opening-plan "$opening_plan" \
  --report "$stock" --expect-jobs 35
python3 "$script_dir/bore_regression.py" "$project" \
  --source-plan "$project/Approved_Features/RoundBoreOperations.json" \
  --cut-plan "$project/Approved_Features/Feature_Cut_Plan.json" \
  --report "$results/Approved_Bore_Results.json"
python3 - "$native" "$stock" "$feature_plan" "$results/Approved_Bore_Results.json" <<'PY'
from hashlib import sha256
import json
from pathlib import Path
import sys

voxel, stock = (json.loads(Path(p).read_text()) for p in sys.argv[1:3])
native = {p:r["sha256"] for p,r in voxel["files"].items() if r["result"] == "pass"}
layered = {r["path"]:r["sha256"] for r in stock["jobs"] if r["passed"]}
if len(native) != 35 or native != layered:
    raise SystemExit("CAM regression requires 35 matching files in both simulations.")
native_ids = {p["opening_id"] for v in voxel["files"].values() for p in v["approved_model_openings"]}
layered_ids = {p["opening_id"] for v in stock["jobs"] for p in v["approved_openings"]}
if (voxel["approved_opening_plan_sha256"] != stock["approved_opening_plan_sha256"]
        or len(native_ids) != stock["approved_opening_count"] or native_ids != layered_ids):
    raise SystemExit("CAM regression requires matching approved model and toolpath openings.")
plan = Path(sys.argv[3]).read_bytes()
expected_parts = {p["part_id"] for p in json.loads(plan)["parts"]}
approved_parts = [p["part_id"] for v in voxel["files"].values() for p in v["approved_full_solids"]]
if (voxel["approved_feature_plan_sha256"] != sha256(plan).hexdigest()
        or len(approved_parts) != len(expected_parts) or set(approved_parts) != expected_parts):
    raise SystemExit("CAM regression requires the complete independent approved-solid inventory.")
bore = json.loads(Path(sys.argv[4]).read_text())
bore_files = {job["path"]:job["sha256"] for job in bore["jobs"] if job["passed"]}
if (not bore["passed"] or bore_files != native
        or bore["verified_bore_count"] != bore["source_bore_count"]):
    raise SystemExit("CAM regression requires the complete first-face bore replay on the same saved files.")
print(f"PASS: 35 model and toolpath simulations, {len(native_ids)} approved former openings,"
      f" {len(approved_parts)} complete approved part solids and CAM clones,"
      f" {bore['verified_bore_count']} first-face bores")
PY
