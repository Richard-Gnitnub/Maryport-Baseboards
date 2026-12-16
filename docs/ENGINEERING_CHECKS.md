# Maryport regression and feature acceptance

The [15 December review](R12_REGRESSION_REVIEW.md) describes the gaps on main at `35affeaf60448ee318c11ed7c054eb86f1bcd14c`. This procedure applies to the subsequent controls. Manufacturing remains **BLOCKED**.

## What the GitHub check means

GitHub requires one check named `maryport-regression`. It runs even when a dependency fails or is skipped. It needs every worker to succeed and the same full evidence verification used locally. Workshop trials and manufacturing approval remain separate. Passing the digital checks never authorises cutting.

## Diamond register and stock hold

The [29-diamond review](diamonds29/Review.md) requires the independent study register, the owner selection and a current frame, panel and drawing. The last native input check reads the historical jobs from this same run. It must reproduce rejection of all 18 oversized blanks, confirm that no primary job is selected and verify both copies of the current review. Blocking an obsolete delivery is expected. Accepting it fails the workflow.

The diamond-review artifact contains the exact files, their hashes, the saved and recomputed inspection results, and the identity of the historical report. Use the selected frame for future revisions. A newly discovered, unclassified frame blocks the check. Require independent review of changes to the selection, expected results, feature register and workflow.

## Historical eight-sheet nesting

The [eight-sheet procedure](EIGHT_SHEET_CAM.md) adds a separate native check to the required inputs job. The CAM command first verifies the R12 import, then reconciles the approved selection. The eight-sheet gate checks the actual openings and reopens all 28 editable setups. It requires a clean checkout, a fresh directory, the inspected revision and runtime, and an exact match between measured and saved inventories. The resulting artifact covers nesting only. Historical holding and motion checks still apply to their original revisions.

## Parallel replay

[PR #13](https://github.com/Richard-Gnitnub/Maryport-Baseboards/actions/runs/49647061304) took 76 min 14 s on GitHub. The R14 jobs finished after 25 min 51 s of replay. The corner checks started at 49 min 57 s and finished at 75 min 19 s. Only the wall jobs need the three replacement S1 cheek sheets. The [workflow](../.github/workflows/regression.yml) now starts each group as soon as its inputs are available.

| Group | Inputs | Work |
|---|---|---|
| Retained inputs | Event base and tested checkout | Run both integrity checks, CAM import, all unit tests and profile controls. Run the separate square-end, southeast, perimeter, historical eight-sheet and diamond inspections. |
| Reference | Passed inputs | Replay the R12 assembly, original jobs and collar pilot stock. |
| Parents | Passed inputs | Run R13 and the R14 assembly in parallel, then verify R14 CAM against R13. |
| Parts | Passed inputs | Build R15 and check S1 independently. Recompute 06B. |
| Diamonds | Passed inputs | Reproduce all 45 crossing trials. Replay Web 07, parallel web and square collar revisions. |
| Corners | Passed inputs | Verify the whole assembly and 21 web and cheek jobs in isolated processes. |
| Three former groups | Parents | Recompute ten blanks and twelve seat setups. Keep each seat with its blank. |
| Finishing | Parents and parts | Reconcile R15. Reproduce the 06B defect. Run S1 finishing, flush CAD, drawing and CAM, then the four walls and two supports. |
| Required check | All ten successful worker artifacts | Reassemble the former jobs in their original order, verify the complete handoff and run the full evidence verifier. |

The [shared action](../.github/actions/replay/action.yml) checks the base before running project code on each runner. The [stage runner](../scripts/parallel_ci.py) checks the exact commit, event base, run ID, attempt, Python, GEOS and pinned runtime digests. Each [manifest](../scripts/parallel_evidence.py) covers only new files. A worker cannot replace inherited evidence. Extra, missing, changed, linked or overlapping files fail the check. Use **Re-run all jobs** for a fresh attempt. A partial rerun cannot use another attempt's outputs.

Open `maryport-regression-report` for the historical replays. For the current assembly and CAM layout, also inspect the separate `square-ends`, `southeast`, `perimeters` `historical-eight-sheet` and `diamond-review` artifacts for the same run attempt. Each has a `summary.json` and individual FreeCAD reports. Compare the commit, file identities and expected rejections against the [perimeter acceptance record](PERIMETER_COVERAGE.md). Inspect `verification.json` for report hashes and `parallel/summary.json` for individual stage times. These overlap and exclude provisioning and file transfer. Use the GitHub elapsed time to compare workflows. The per-stage logs preserve raw output, including workshop notices. `digital-replay.log` concatenates those logs in stage order. Failed workers retain their partial results separately.

## Recover context

Check the remote, worktree, branch, exact HEAD, intended base and local edits before changing a model. Read [project state](../PROJECT_STATE.md), [requirements](../requirements/requirements.json) and the applicable decisions. Verify source hashes. Do this again after handoff or compaction. Preserve conflicting references and record the disagreement. A similarly named file, chat summary or passing historical report cannot replace a reviewed input.

Run these checks before executing the retained simulation scripts.

```bash
git status --short --branch
git rev-parse HEAD origin/main
.venv/bin/python scripts/project_checks.py cam
.venv/bin/python scripts/project_checks.py test
.venv/bin/python scripts/project_checks.py collar
```

The [R12 lock](../baselines/R12/regression_lock.json) identifies the imported manifests, original test files, ten draft requirements, assembly sources and mandatory tests. Its digest is pinned in the checker. Test discovery fails on an empty suite, missing or duplicate identities, unexpected skips, expected failures and incomplete execution. The quick collar check validates editable pilot locations, park, handoffs, work offsets and saved commands. Native replay additionally forces a new FreeCAD solve, compares motions and checks every part and linked clone before and after recomputation.

## Admit a new engineering feature

1. Record the requirement, independent source, affected interfaces, unchanged features and permitted tolerances. Retain existing inputs. Give a successor a separate revision and source directory.
2. Add a unique record to [feature acceptance](../requirements/feature_acceptance.json). Use a requirement ID, acceptance description, exact changed paths and three distinct unittest IDs. Put new tests in a new module under `tests/`. The collar entry shows the format.
3. The **present** test must accept an intact candidate. The **missing** test must detect omission. The **corrupt** test must detect a plausible defect, such as a shifted pilot retaining the same volume. Check the specific rejection reason. Use disposable copies and independent expectations. Repeat relevant native, assembly, export and manufacturing checks.
4. The integration comparison checks source files, common CAD formats, build scripts and requirements against the Git event base. Existing inputs, tests, feature assignments and the lock are retained. Add new cases for new engineering paths. Reviewers must check that a claimed requirement and each test actually cover the change. New file types and unconventional generators require explicit coverage. Any intentional revision to a retained reference or approval requires separate owner review.

## S1 perimeter trial

The [S1 check](S1_PERIMETER.md) compares both native documents to the R15 source and checks the two web stations on both faces. The full run also reopens the R12 and replayed R13 saved paths. The four missed 06B slots serve as a required negative case. Inspect S1/Historical06B.json separately from S1/Joints.json and S1/Assembly.json. The separate [06B replay](S1_PERIMETER.md#corrected-06b-jobs) requires both repaired jobs, fresh native geometry and clone checks, registered saved and recomputed slot cuts, correct fixture and tab retention, and matching Sheet06B report hashes. An expected failure of the old toolpaths provides no machining clearance for the new geometry.

The [S1 finishing check](S1_FINISHING.md) follows both replays. Require the two web sheet replacements, both C diamond setups, all eight finishing jobs and their saved and recomputed evidence. Check S1Finishing/verified.json against the S1 and Sheet06B reports and the R14 sheet identities. The original lower profiles must fail the finger-stock check.

## Diamond placement

The [placement assessment](DIAMOND_PLACEMENT.md) runs independently in CI. The local script starts it alongside the R14 sheet replay after both earlier assembly workers exit. It checks the entire stock register, compares existing R15 sites with reconstructed joints, then tries each remaining location independently. The standalone command and the full workflow use the same worker. Inspect Diamonds/Coverage.csv for each decision. Use Coverage.json for the measured distances, control results and native trial identities. The final verifier reconciles every row, rechecks the R14 bore register and R15 limits, and hashes each saved trial on the exact commit. The existing master and CAM stay unchanged.

## R15 internal reinforcement candidate

The local script runs [R15](R15_INTERNAL_GUSSETS.md) after the R12 assembly stage. CI starts R15 after the input checks. It rebuilds from pinned R14, checks the saved assembly and measures the three joints independently. Inspect R15/assembly.json and Fixings.csv, then the [plate](R15_PLATE_CAM.md) and [web](R15_WEB_CAM.md) folders. The final step reconciles every fixing with saved CAM coordinates and matches six input webs to the retained sheet jobs in R14/cam. R15/sequence.json records these handoffs. The root verifier checks report and job hashes against R15/verified.json. Missing evidence fails the run. The procedure preserves all earlier checks and manufacturing holds.

## R14 wiring candidate

The full workflow also [rebuilds R14](R14_WIRING.md) in FreeCAD 1.1.4. The native stage checks the saved layout, both doorway ends, contact changes, Web006, C3, linked passages and damaged controls. After R13 passes, FreeCAD 1.0.0 rebuilds 17 editable replacement jobs. The verifier reconciles all 149 drawing centres with the measured sheet paths. The root verification.json binds the R14 reports and job hashes to the exact tested tree. A missing or changed report fails the run. [CAM inspection](R14_CAM.md) and physical review remain separate.

## R13 review candidate

The [S1 curved fascia](S1_FLUSH.md) runs after the original S1 checks. Node.js 22 or newer runs the vector generator with built-in modules. The independent assembly worker uses the pinned FreeCAD 1.1.4 runtime. It supplies recomputed contours for a byte comparison with the SVG. See the [drawing standard](drawing-standard/README.md) for visual review and the separate browser proof.

Run the full workflow below. It retains R12 and adds the [R13 construction, native controls, whole assembly and CAM replay](R13_CORRECTIVE_REVIEW.md). Inspect the root verification report and the R13 folder together. A failed, skipped or incomplete stage blocks the review. Resolve design decisions separately before release.

## Reproduce the complete workflow

Use a clean committed checkout, the intended integration base, Python 3.12, GEOS 3.14 and a verified FreeCAD 1.0.0 command-line launcher for CAM. See [the shared action](../.github/actions/replay/action.yml) for its checksum and installation. The [whole assembly](ASSEMBLY_REGRESSION.md) requires a separate FreeCAD 1.1.4 runtime.

```bash
set -euo pipefail
base=$(git rev-parse origin/main)
run=$(mktemp -d)
bash scripts/install_assembly_runtime.sh "$run/runtime"
FREECAD_CMD=/path/to/freecadcmd bash scripts/run_regression.sh "$base" "$run/results" "$run/runtime"
for step in square_ends southeast perimeter_coverage eight_sheet; do
    python3 -B "scripts/$step/gate.py" "$run/runtime" "$run/$step"
done
python3 -B scripts/carry/gate.py "$run/runtime" "$run/eight_sheet" "$run/delivery"
```

The runner requires a new results directory. It uses the previous integration commit's integrity checker when available. The first installation accepts only the exact historical R12 merge as its bootstrap base. GitHub also compares retained paths before running project code. Subsequent changes to the workflow itself still require independent owner review.

Inspect `verification.json` for the tested commit and report digests. Profile checks compare saved paths with the original ZIP, tab coordinates with the independent schedules and trial kerfs with the retained operations. Missing or stale evidence fails. Passing these checks does not establish machine readiness.

## Main branch

Local setup installs the pre-push guard without overwriting other hooks. Run `bash scripts/install_main_guard.sh` to install it in another checkout. This covers only that clone.

`bash scripts/protect_main.sh` applies the owner-selected policy only to an unprotected Maryport main. GitHub requires a pull request, the current GitHub Actions `maryport-regression` check on an up-to-date branch and resolved conversations. These rules apply to administrators. Force pushes and branch deletion are disabled. Zero mandatory approvals allow the owner to review and merge their own passing pull requests. Agents have no automatic merge authority.

## Curved perimeter replay

The full run calls `scripts/run_curves.py` after the S1 controls. It requires a clean tree, a fresh output directory for each stage, the current commit's Flush.json and the original R13–R15 job registers. It runs the complete FreeCAD assembly and isolated CAM sessions. Curves.json binds the results to the candidate commit, source model, S1 parent report, component reports and active jobs. To repeat the remaining historical stages, use the pinned runtimes and freshly verified results through S1 from the same commit. Run the four native inspections above separately against that checkout.

~~~bash
python3 -B scripts/run_curves.py "$results" --runtime "$MARYPORT_RUNTIME"
python3 -B scripts/run_web07.py "$results/Web07" --runtime "$MARYPORT_RUNTIME"
python3 -B scripts/run_parallel_web.py "$results/ParallelWeb" --runtime "$MARYPORT_RUNTIME"
python3 -B scripts/run_square_collar.py "$results/SquareCollar" --runtime "$MARYPORT_RUNTIME"
python3 -B scripts/verify_regression_evidence.py "$results"
~~~

The [scope and setup register](CURVED_PERIMETERS.md) explains which wall, former and secondary jobs to inspect. A superseded file is comparison evidence only. The root verifier checks report digests, active sheet substitutions, paired pilot and seat coordinates, manual stops and the inventory before writing verification.json.
