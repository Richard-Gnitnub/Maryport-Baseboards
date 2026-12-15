# R12 source import and acceptance

The initial import PR establishes governance and records the recovered references. It does not change the design or ratify a baseline.

## Reference import
Extract the four original files into baselines/R12/references/ (not an extra nested directory). Run:

    python3 scripts/verify_reference_import.py

The checker validates original byte length and SHA-256 for each recovered reference plus CSV identity, sheet/stock and operation metadata. Its PASS is reference-import integrity only, never CAD/CAM or manufacturing approval. The manifest is immutable once the owner approves the reference set. Any replacement requires a documented change and approval.

## Native source
The owner-supplied R12 nine-sheet holding-tab CAM package is now imported; see [the import record](HOLDING_TABS_IMPORT.md). Its original ZIP, all extracted members, and per-file SHA-256 inventory are retained. The package includes native CAM documents, aligned part BReps, bore schedules and historical regression reports. These are not a recovered parametric assembly master or a newly ratified engineering baseline.

Obtain the R12 closed-perimeter review pack, original assembly and source profiles. Reconcile any further bore/face-feature corrections against this exact imported package. Archive original native CAD, DXF and CAM assets without silently changing them. Compare corrected candidates to the approved source; do not assume the latest timestamp means approved. Record SHA-256, source revision, toolchain and licence/provenance for all imported artefacts.

## Release gates
Recover exact dimensions, tolerances, feature IDs and component inventory from native source. Verify per-part geometry, openings, bores, joint/mating interfaces, stock, toolpaths, tab geometry, workholding, fixing-hole sequence, controlled pause/resume, controller compatibility and actual material removal simulation. The release remains BLOCKED until all applicable tests pass against the exact candidate revision. Keep unsupported or manual checks explicitly outstanding.

## Owner governance

The owner made Maryport public on 15 December 2026. [Main protection](ENGINEERING_CHECKS.md#main-branch) requires an up-to-date passing pull request and resolved review conversations. CODEOWNERS identifies the reviewer. The owner may merge their own passing pull request.
