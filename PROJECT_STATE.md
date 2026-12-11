# Project state — 11 December 2026

## Current objective
Recover the approved R12 closed-perimeter design and reconcile the latest nine-sheet CAM correction before any further engineering changes. Establish a reproducible PyCharm development environment using the same Git repository.

## Baseline
R12 is the historical approved design revision, but no repository commit has been ratified as the engineering baseline. Four original reference files were recovered from Library and SHA-256 hashed. See baselines/R12/reference_manifest.json. Reference bytes must be imported separately; the manifest is not the CAD source. PR #1 was merged by the owner; its merge does not establish an approved manufacturing baseline.

## Active work
Branch: setup/pycharm-environment, based on main 40e84bc669a74e3d25aa2b9cb909cc2393787633. Owner review required. This candidate provides project-local virtual environment creation, four shared PyCharm run configurations, reference ZIP import, infrastructure tests and an explicitly blocked release gate. Native FreeCAD master, original DXF/profile source, latest corrected CAM jobs, cutter/setup information, and simulation evidence remain outstanding.

## Known defects to prevent
Infilled perimeter openings; dropped bore holes; incomplete full-perimeter mating details; lost holding tabs; operations exported without simulation. Confirm the final fixing-hole/pause/resume sequence on the actual controller.

## Verification
Reference metadata inspected from original cut-list CSV: 268 unique entries, 9 nominal 12 mm sheets, 1 nominal 10 mm offcut, 133 through-profile rows, 122 face-feature rows, 10 blank-allowance rows, 3 CAM-trial rows. These are schedule entries, not proof of machining or actual part count.
Hosted development checks: Python 3.13.5 bootstrap, four importer unit tests, original four reference file import and original checker, expected release refusal, and four run configuration XML parses passed in an isolated scratch Git repository. GitHub blob identity of executable files is to be checked against the tested copies and recorded on the PR. No real PyCharm, Python 3.12 or FreeCAD execution has been verified.
Repository import integrity: BLOCKED until original reference bytes are committed and checked.
CAD regression, manufacturing, simulation, and formal baseline approval: BLOCKED.
Branch protection: main reported unprotected; configuration requires owner-side GitHub settings. Do not merge or release until resolved.
Framework dependency: repository now accessible, but its inspected main commit 14563d95ed421e212609af7844fa22a5fd50a4fd contains only README.md and LICENSE. No version pinned; integration BLOCKED.

## Next actions
1. Review the PyCharm setup PR and resolve technical branch protection. No automatic merge.
2. Run bash scripts/setup_local.sh in the local clone, select its interpreter in PyCharm, and verify the shared configurations.
3. Import the exact four recovered reference files using the ZIP importer; submit original bytes through a PR. Run python3 scripts/verify_reference_import.py from the repository root.
4. Recover native R12 design and latest CAM source, preserving original bytes and checksums.
5. Reconcile historical approvals and establish per-feature acceptance criteria and tolerances from original engineering sources.
6. Implement geometry and CAM regressions using the approved pinned framework; run deliberate defect tests and establish CI parity.
7. Run actual per-job simulation and retain evidence; submit candidate baseline for explicit owner review.
