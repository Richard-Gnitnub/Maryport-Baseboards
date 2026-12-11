# Project state — 11 December 2026

## Current version
**R12 Nine Sheets Holding Tabs** is the current working package, selected by the owner through the supplied Library link. The original ZIP and all 324 extracted members are available under `sources/R12/nine-sheet-holding-tabs/`, including 32 sheet jobs, three trial FreeCAD documents and 255 aligned part BReps. See [the import record](docs/HOLDING_TABS_IMPORT.md) and [source manifest](baselines/R12/holding_tabs_manifest.json).

## Baseline
R12 is the historical approved closed-perimeter design revision. No repository commit has been ratified as the engineering or manufacturing baseline. The historical `baselines/R12/reference_manifest.json` and requirement register remain unchanged; their recovery status predates this CAM import. The four cut-list/layout reference files remain absent. The full parametric assembly/master and original profiles still need recovery.

## Active work
PR #3 merged the holding-tabs package in `baeeb29c4883cc3347f137938d5e6d6df40277e4`. The original archive SHA-256 is `7a3505907e8a5c03b74cade0254a4a3137cdc0a19414d75e9ed341bb44cf68a4`. Branch `ci/maryport-regression` adds GitHub Actions to test pull requests to `main` and pushes to `main`.

## Verification
Before import, the local Python 3.12.3 virtual environment and four importer tests passed. Historical reference integrity and engineering release were BLOCKED as expected.

After import, SHA-256 and inventory verification passes for the original archive and all 324 members. All 35 FreeCAD documents pass ZIP CRC and XML structure checks. All 13 infrastructure tests pass, including rejection of changed, missing or redirected source files. These checks establish import fidelity only. Exact-commit verification is recorded in the update PR.

Read-only inspection confirmed that supplied reports bind to the imported FCStd files and linked plans, and all 255 BRep hashes match the feature manifest. Fresh local replay with GEOS 3.14.1 passed all 35 saved stock jobs, 24 former openings and 708 top-face bores. GEOS 3.12.1 gave lower coverage on closed cutter paths, so the workflow uses Ubuntu 26.04 with GEOS 3.14. It runs the bundled suite with checksum-verified FreeCAD 1.0.0 and uploads the generated reports. See the CI pull request and its `maryport-regression` job for exact-commit results.

Manufacturing and formal baseline approval remain **BLOCKED**. The workflow covers the saved R12 CAM jobs, including native voxel replay and the approved part solids in the pack. The full assembly, original profiles, pending machining and physical setup evidence remain outstanding.

Framework integration remains BLOCKED pending verification and approval of a compatible revision. GitHub currently returns HTTP 403 for branch protection on this private repository. The `maryport-regression` job provides a check that can be required when the account plan supports branch protection.

## Known defects and open machining scope
Prevent infilled perimeter openings, dropped bores, incomplete mating details, lost tabs and unsimulated operations. The imported package contains preservation checks and historical negative-control results; these are not new acceptance results.

Resolve the 05B-01 narrow opening, remaining face/head-seat/edge/reverse operations, seven solids with 12.04 mm thickness, physical fixture/test-cut validation and the Jackpot postprocessor. Confirm the separate Stage 1 and Stage 2 handover, controller behavior and actual screw/cutter clearance on the machine. See the original package README for its precise simulation scope.

## Next actions
1. Review the CI pull request and configure the `maryport-regression` check as required when GitHub branch protection becomes available.
2. Recover and import the four exact historical reference files, assembly/master and original profiles; reconcile further CAM corrections against this package.
3. Retain the CI reports for the exact candidate and investigate failed checks before proposing changes to source or tolerances.
4. Reconcile source approvals, feature acceptance and tolerances; approve and pin a tested regression framework when available.
5. Complete outstanding machining, controller and workholding checks before proposing an engineering baseline or manufacturing release.
