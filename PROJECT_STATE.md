# Project state — 11 December 2026

## Current version
**R12 Nine Sheets Holding Tabs** is the current working package, selected by the owner through the supplied Library link. The original ZIP and all 324 extracted members are available under `sources/R12/nine-sheet-holding-tabs/`, including 32 sheet jobs, three trial FreeCAD documents and 255 aligned part BReps. See [the import record](docs/HOLDING_TABS_IMPORT.md) and [source manifest](baselines/R12/holding_tabs_manifest.json).

## Baseline
R12 is the historical approved closed-perimeter design revision. No repository commit has been ratified as the engineering or manufacturing baseline. The historical `baselines/R12/reference_manifest.json` and requirement register remain unchanged; their recovery status predates this CAM import. The four cut-list/layout reference files remain absent. The full parametric assembly/master and original profiles still need recovery.

## Active work
Branch: `update/r12-holding-tabs`, based on `70fd0ab3f461da80ae54b83ee8c0777c02989157`. PR #2 already merged the PyCharm environment setup. This update imports the owner-supplied archive with SHA-256 `7a3505907e8a5c03b74cade0254a4a3137cdc0a19414d75e9ed341bb44cf68a4`, adds an import-integrity check and shared PyCharm configuration, and updates source traceability. The supplied geometry, machining settings, requirements and acceptance tolerances are unchanged. Main changes require owner review through a pull request; no automatic merge.

## Verification
Before import, the local Python 3.12.3 virtual environment and four importer tests passed. Historical reference integrity and engineering release were BLOCKED as expected.

After import, SHA-256 and inventory verification passes for the original archive and all 324 members. All 35 FreeCAD documents pass ZIP CRC and XML structure checks. All 13 infrastructure tests pass, including rejection of changed, missing or redirected source files. These checks establish import fidelity only. Exact-commit verification is recorded in the update PR.

Read-only inspection confirmed that supplied reports bind to the imported FCStd files and linked plans, and all 255 BRep hashes match the feature manifest. Historical reports record passing checks; they have not been locally rerun. Fresh CAD regression and CAM simulation: **NOT RUN**. FreeCAD CLI and GEOS C were not discoverable in the project environment. Manufacturing and formal baseline approval: **BLOCKED**. Native files are retained unchanged, not resaved by FreeCAD.

Framework integration remains BLOCKED; no implementation is pinned. `integration/framework.json` records inspected commit `14563d95ed421e212609af7844fa22a5fd50a4fd`, which contained only README and LICENSE. The previous branch-protection concern remains unresolved; this import does not change repository settings.

## Known defects and open machining scope
Prevent infilled perimeter openings, dropped bores, incomplete mating details, lost tabs and unsimulated operations. The imported package contains preservation checks and historical negative-control results; these are not new acceptance results.

Resolve the 05B-01 narrow opening, remaining face/head-seat/edge/reverse operations, seven solids with 12.04 mm thickness, physical fixture/test-cut validation and the Jackpot postprocessor. Confirm the separate Stage 1 and Stage 2 handover, controller behavior and actual screw/cutter clearance on the machine. See the original package README for its precise simulation scope.

## Next actions
1. Review the imported package PR and resolve technical branch protection before merging or releasing.
2. Recover and import the four exact historical reference files, assembly/master and original profiles; reconcile further CAM corrections against this package.
3. Establish a reproducible FreeCAD/GEOS environment and rerun supplied regressions on a scratch copy, retaining fresh evidence for the exact candidate.
4. Reconcile source approvals, feature acceptance and tolerances; approve and pin a tested regression framework when available.
5. Complete outstanding machining, controller and workholding checks before proposing an engineering baseline or manufacturing release.
