#!/usr/bin/env bash
# Run against an exact committed checkout. Keep all replay output outside the tree.
set -euo pipefail
if [[ $# != 3 || ! "$1" =~ ^[0-9a-f]{40}$ ]]; then
    echo 'Usage: run_regression.sh BASE_SHA NEW_RESULTS_DIRECTORY ASSEMBLY_RUNTIME_DIRECTORY' >&2
    exit 2
fi
base=$1
results=$(realpath -m -- "$2")
runtime=$(realpath -- "$3")
cd -- "$(dirname -- "$0")/.."
export PYTHONDONTWRITEBYTECODE=1 QT_QPA_PLATFORM=offscreen
mkdir -- "$results"
stage() {
    printf '\nDigital regression · %02dm %02ds elapsed · %s\n' "$((SECONDS/60))" "$((SECONDS%60))" "$1"
}
stage 'Verifying locked inputs, tests and profile controls'
if git cat-file -e "$base:scripts/engineering_integrity.py" 2>/dev/null; then
    git show "$base:scripts/engineering_integrity.py" | python3 -I - --base "$base"
elif [[ "$base" != 35affeaf60448ee318c11ed7c054eb86f1bcd14c ]]; then
    echo 'FAIL: expected a reviewed base or the exact R12 bootstrap commit' >&2
    exit 1
fi
python3 scripts/engineering_integrity.py --base "$base" --report "$results/integrity.json"
python3 scripts/project_checks.py cam
python3 scripts/project_checks.py test --report "$results/unit.json" 2>&1 | tee "$results/unit.log"
python3 scripts/verify_profile_controls.py --report "$results/R12_Profile_Controls.json"
original=$(mktemp -d)
cleanup() {
    if [[ -n ${placement_pid:-} ]]; then wait "$placement_pid" || true; fi
    if [[ -n ${gusset_pid:-} ]]; then wait "$gusset_pid" || true; fi
    if [[ -n ${wiring_pid:-} ]]; then wait "$wiring_pid" || true; fi
    if [[ -n ${corrective_pid:-} ]]; then wait "$corrective_pid" || true; fi
    if [[ -n ${assembly_pid:-} ]]; then wait "$assembly_pid" || true; fi
    rm -rf -- "$original"
}
trap cleanup EXIT
# Use separate runtimes and scratch directories for the assembly and CAM.
stage 'Replaying R12 through R14 assemblies and original sheet jobs'
python3 scripts/run_assembly_regression.py "$results" --runtime "$runtime" > "$results/assembly-replay.log" 2>&1 &
assembly_pid=$!
python3 scripts/run_r13.py "$results" --runtime "$runtime" > "$results/r13-replay.log" 2>&1 &
corrective_pid=$!
python3 scripts/run_r14.py "$results" --runtime "$runtime" --stage assembly > "$results/r14-replay.log" 2>&1 &
wiring_pid=$!
cp -a sources/R12/nine-sheet-holding-tabs/files "$original/files"
bash "$original/files/Regression/run_maryport_cam_regression.sh" "$results" 2>&1 | tee "$results/replay.log"
stage 'Replaying collar pilot stock'
bash scripts/run_collar_pilot_regression.sh "$results" 2>&1 | tee "$results/collar-replay.log"
if ! wait "$assembly_pid"; then
    assembly_pid=
    tail -c 2500 "$results/assembly-replay.log" >&2
    exit 1
fi
assembly_pid=
tail -n 2 "$results/assembly-replay.log"
# Reuse the disk budget of the completed R12 assembly runtime.
stage 'Checking R15 reinforcement'
python3 scripts/run_r15.py "$results" --runtime "$runtime" --stage build > "$results/r15-replay.log" 2>&1 &
gusset_pid=$!
if ! wait "$corrective_pid"; then
    corrective_pid=
    tail -c 2500 "$results/r13-replay.log" >&2
    exit 1
fi
corrective_pid=
tail -n 2 "$results/r13-replay.log"
if ! wait "$wiring_pid"; then
    wiring_pid=
    tail -c 2500 "$results/r14-replay.log" >&2
    exit 1
fi
wiring_pid=
# Both the R13 and R14 assembly runtimes have finished. Keep independent
# placement trials outside the sheet and installed-gusset output directories.
stage 'Checking diamond placements and R14 wiring jobs'
python3 scripts/run_diamond_coverage.py "$results/Diamonds" --runtime "$runtime" > "$results/placement.log" 2>&1 &
placement_pid=$!
python3 scripts/run_r14.py "$results" --runtime "$runtime" --stage jobs 2>&1 | tee -a "$results/r14-replay.log"
if ! wait "$gusset_pid"; then
    gusset_pid=
    tail -c 3200 "$results/r15-replay.log" >&2
    exit 1
fi
gusset_pid=
stage 'Verifying R15 plate and web jobs'
python3 scripts/run_r15.py "$results" --runtime "$runtime" --stage finish 2>&1 | tee -a "$results/r15-replay.log"
if ! wait "$placement_pid"; then
    placement_pid=
    tail -c 2500 "$results/placement.log" >&2
    exit 1
fi
placement_pid=
tail -n 2 "$results/placement.log"
# Reuse the assembly runtime disk budget after the other workers finish.
stage 'Checking S1 assembly and historical slot defects'
python3 scripts/run_s1.py "$results/S1" --runtime "$runtime"
python3 scripts/s1/sockets.py --r13 "$results/R13/profiles/Sheet_06/Maryport_R13_06B_Tabs.FCStd" \
    > "$results/S1/Historical06B.json"
stage 'Recomputing 06B sheet paths'
python3 scripts/run_s1_cam.py "$results/Sheet06B" --runtime "$runtime"
stage 'Recomputing S1 seat and pilot jobs'
python3 scripts/run_s1_finishing.py "$results" --runtime "$runtime"
stage 'Checking the flush S1 assembly, CAD drawing, cheek sheets and former jobs'
python3 scripts/run_flush.py "$results" --runtime "$runtime"
stage 'Replaying the six corner runs, paired joints, wall and collar jobs'
python3 scripts/run_curves.py "$results" --runtime "$runtime"
stage 'Rebuilding Web 07 and checking both former layers'
python3 scripts/run_web07.py "$results/Web07" --runtime "$runtime"
stage 'Replaying all parallel web clearances and the relocated C2A interfaces'
python3 scripts/run_parallel_web.py "$results/ParallelWeb" --runtime "$runtime"
stage 'Rebuilding square collars and checking leg seats, cheek clearances and access'
python3 scripts/run_square_collar.py "$results/SquareCollar" --runtime "$runtime"
stage 'Validating evidence for this commit'
python3 scripts/verify_regression_evidence.py "$results"
