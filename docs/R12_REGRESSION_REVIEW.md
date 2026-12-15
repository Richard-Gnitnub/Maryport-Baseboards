# R12 regression review · 15 December 2026

**Manufacturing remains BLOCKED.** The working files passed the current digital checks. Deliberately damaged copies exposed cases those checks accept. Nothing in this review promotes a baseline, alters geometry or authorises a cut.

Reviewed [merge 35affeaf60448ee318c11ed7c054eb86f1bcd14c](https://github.com/Richard-Gnitnub/Maryport-Baseboards/commit/35affeaf60448ee318c11ed7c054eb86f1bcd14c). [The main workflow passed](https://github.com/Richard-Gnitnub/Maryport-Baseboards/actions/runs/48897283104). GitHub reported `protected: false` with no required check contexts on 15 December. The local pre-push hook covers this clone only.

## Findings in priority order

### 1. Editable collar jobs can disagree with the motions that pass replay

[Saved path checks](../scripts/verify_collar_cam.py#L246-L250) read the cached commands. [Stock replay](../scripts/simulate_collar_pilot_stock.py#L103-L130) reads the saved drill path and samples the original sheet part. Both checks accepted these changes in separate copies of blank `01C`.

| Deliberate change | What an independent check found |
| --- | --- |
| Increase the first editable pilot X by 1 mm, leaving cached paths alone | Recomputing the drill moved a pilot from X 384.571 to 385.571 mm. |
| Increase editable park X by 100 mm, leaving the cached path alone | Recomputing the park changed X 304.5 to 404.5 mm. |
| Move preview part `01C-09` and its linked CAM clone 10 mm along X, then save | All six pilot centres intersected material at Z −3 mm in the moved clone. Replay still reported 42 matched voids. |

**First change to make.** Reopen a disposable copy, force both operations to recompute, reject invalid states and compare ordered motions and parameters before and after. Compare every preview part and linked clone with its independent source solid, including placement and both missing and excess material. Retain all three failures as tests. On the actual nine previews, recomputed motions matched and all ten parts and ten clones matched their sources.

### 2. The checks can lose their reference or run without evidence

| Probe | Result on the reviewed commit | Required improvement |
| --- | --- | --- |
| Remove every test module while keeping the tests directory | [Test discovery](../scripts/project_checks.py#L79-L81) returned success with zero tests. | Reject empty discovery, missing required test IDs and unexpected skips. Compare IDs with the reviewed base. |
| Empty the requirement register | All 18 tests still passed. The workflow never reads the register. | Compare requirement IDs, acceptance text and approval state against the reviewed base. Bind each feature to executable evidence or an explicit blocker. |
| Change one README in the ZIP and extracted tree, then update both hashes | [Import verification](../scripts/verify_cam_import.py#L37-L65) accepted a different archive. | Independently check the owner-selected archive digest and retained paths before [executing bundled code](../.github/workflows/regression.yml#L53-L60). Review any baseline change separately. |
| Supply an executable that exits successfully without running FreeCAD | [Collar runner](../scripts/run_collar_pilot_regression.sh#L23-L30) returned success without a stock report in a new directory. | Require fresh reports with matching source, preview and sequence digests, nine distinct blanks and all 42 pilot identities. Reject stale, partial and duplicate evidence. |
| Remove the second manual handoff | The quick `collar` command passed. [Native replay](../scripts/simulate_collar_pilot_stock.py#L38-L54) correctly failed. | Run the same sequence validation from both entry points. Test each missing handoff, reordering, wrong tool and changed datum independently. |

The first four cases are independent failure modes. The archive probe shows that a self-consistent replacement can pass. It does not establish that any retained source was tampered with. The later owner decision and enforced policy are recorded in [project state](../PROJECT_STATE.md).

### 3. Some toolpaths can drift together

The [layered checker](../sources/R12/nine-sheet-holding-tabs/files/Regression/stock_regression.py#L378-L468) compares related paths. The [native checker](../sources/R12/nine-sheet-holding-tabs/files/Regression/native_voxel.py#L209-L232) validates the input solids and stage volume loss. In isolated engineering checks, the following changes passed native, layered and bore checks.

- Shift the outside path, base path and tab centres together by 1 mm in X on `01A-02`.
- Change the tab width setting from 8 to 18 mm while retaining the saved path.
- Shift the `KerfsA` trial paths on `08D-03` by 1 mm in X.

The existing import hashes reject edited original files. These gaps matter when assessing **new candidates**. Compare the swept contour to an independent profile and the tabs and kerfs to their schedules. Check actual remaining material. All 1,274 outside and trial tab centres matched the coordinate schedule on the originals. The 164 inner tabs matched the opening index by operation count. All 70 native stage meshes reported `mesh_reports_closed=false`. Treat their volume changes as diagnostic evidence. They cannot certify finished solid geometry.

### 4. Bring assembly and feature acceptance into CI

The [workflow](../.github/workflows/regression.yml) runs 13 import tests and five collar tests, followed by CAM replay. The imported negative-control JSON files describe earlier runs. CI does not recreate those defects or reopen the complete assembly.

| Requirement | Fresh evidence on unchanged R12 | Missing gate |
| --- | --- | --- |
| MP-GEO-001, 002, 003 | External assembly passed 12 modules, 24 former layers, 11 P02 pairs, 22 leg axes, 1,276 fixing cuts and 496 candidate clash pairs across 314 solids. Lift-out and track checks passed. | Pin assembly, profiles, scripts and fixtures. Repeat the old-open, deleted/short bore, crossing paths and missing manifest row controls on every relevant change. Add missing joint, component and infilled opening tests. |
| MP-CAM-001, 002 | Original ZIP and 324 members matched. Replayed 35 jobs, 255 solids and clones, 24 openings and 708 first-face bores. | Recover all four original references. Check every part, the offcut and all unsupported operations. |
| MP-CAM-003, 004, 005 | Saved workholding and profile checks passed. Nine supplemental jobs replayed 42 pilot voids. | Resolve findings 1–3, simulate the combined setup and retain separate controller, physical workholding and test-cut evidence. |
| MP-REL-001, 002 | Ten draft requirements remain blocked. The owner is named in CODEOWNERS. | Require reviewed feature and test inventories, exact-commit evidence and enforced owner approval. |

### What the fixing counts mean

The assembly fixing manifest and CAM coverage file agree on all 1,276 pairs of joint ID and purpose, including the receiving object, coordinates, axis, diameter and depth. The CAM evidence covers 350 fixing clearances among the 708 first-face bores, plus 42 separately replayed collar pilots. **884 fixing cuts still need setup or machining evidence.** They comprise 364 edge operations, 371 head seats, 60 reverse-face pilots, 58 formed or stock-allowance operations, 27 datum or thickness cases and four angled operations. The 84 blocked collar pilots are included in the 884. These figures count operations, not missing holes in the assembly.

### Acceptance for the next feature

For example, to extend reverse-face collar coverage, identify the affected joint IDs and approved datum first. Demonstrate a failing test for a missing operation. Verify each entry, direction, diameter, depth, receiving solid and handoff after recomputation and replay. Deliberately mirror one entry incorrectly, remove one, duplicate one and shorten one. Each must fail for its own reason. Check the unaffected ID sets, including existing pilots and blocked cases. Never subtract a blocker until matching evidence exists.

## Reproduction and provenance

- Run `scripts/project_checks.py` with `test`, `cam`, `collar`, `references` and `release` separately under Python 3.12.3. The last two returned 1 as expected. Run both replay scripts as in the workflow on fresh scratch copies with FreeCAD 1.0.0 and GEOS 3.14.1.
- The original CAM ZIP SHA-256 is `7a3505907e8a5c03b74cade0254a4a3137cdc0a19414d75e9ed341bb44cf68a4`. The [source alignment record](../sources/R12/nine-sheet-holding-tabs/files/Approved_Features/Feature_Source_Alignment.json) identifies the external review pack, closed assembly and cut-list CSV. The review pack includes 255 DXFs. The local PDF named like the historical cut list has SHA-256 `9e8e6c459c7b6d0c959b9e343193bce8f2294bec6c8120add4df2da1a13eb00f`. It differs from the [historical manifest](../baselines/R12/reference_manifest.json). Keep it separate.
- External assembly checks used FreeCAD 1.1.4, OCCT 7.8.1 and Shapely 2.1.2 with the review pack's `Source/verify_perimeters.py` and the local `maryport-baseboard-regression/verify_all_shallow.py` with the pack's fixing manifest. Verify all 599 objects load, including 327 Part features. A launch without FreeCAD material resources loaded only 272 objects and was discarded. The proper Flatpak runtime reproduced both archived reports byte for byte. The old 100 mm open-perimeter trial reproduced all 88 expected failures. The separate `test_regression_controls.py` accepted the intact coupon and rejected all four damaged controls.
