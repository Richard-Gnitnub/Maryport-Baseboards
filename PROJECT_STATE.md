# Project state — 11 December 2026

## Current objective
Recover the approved R12 closed-perimeter design and reconcile the latest nine-sheet CAM correction before any further engineering changes.

## Baseline
R12 is the historical approved design revision, but no repository commit has been ratified as the engineering baseline. Four original reference files were recovered from Library and SHA-256 hashed. See baselines/R12/reference_manifest.json. Reference bytes must be imported separately; the manifest is not the CAD source.

## Active work
Branch: bootstrap/r12-baseline-import. This is a candidate import, not an approved manufacturing release. Native FreeCAD master, original DXF/profile source, latest corrected CAM jobs, cutter/setup information, and simulation evidence remain outstanding.

## Known defects to prevent
Infilled perimeter openings; dropped bore holes; incomplete full-perimeter mating details; lost holding tabs; operations exported without simulation. Confirm the final fixing-hole/pause/resume sequence on the actual controller.

## Verification
Reference metadata inspected from original cut-list CSV: 268 unique entries, 9 nominal 12 mm sheets, 1 nominal 10 mm offcut, 133 through-profile rows, 122 face-feature rows, 10 blank-allowance rows, 3 CAM-trial rows. These are schedule entries, not proof of machining or actual part count.
Repository import integrity: BLOCKED until original reference bytes are committed and checked.
CAD regression, manufacturing, simulation, and formal baseline approval: BLOCKED.
Branch protection: main reported unprotected; configuration requires owner-side GitHub settings. Do not merge or release until resolved.
Framework dependency: not yet accessible at Richard-Gnitnub/Engineering-Regression-Framework; no version pinned.

## Next actions
1. Import the exact four recovered reference files into baselines/R12/references/.
2. Run python3 scripts/verify_reference_import.py from the repository root.
3. Recover native R12 design and latest CAM source, preserving original bytes and checksums.
4. Reconcile historical approvals and establish per-feature acceptance criteria and tolerances from original engineering sources.
5. Implement geometry and CAM regressions using the pinned framework; run deliberate defect tests.
6. Run actual per-job simulation and retain evidence; submit candidate baseline for explicit owner review.
