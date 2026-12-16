# Project state · 16 December 2026

## 29 diamonds and revised stock

[Current frame](sources/Diamonds29/Frame.FCStd) · [Panel](sources/Diamonds29/Panel.FCStd) · [Review](docs/diamonds29/Review.md) · [Owner selection](sources/Diamonds29/selection.json)

The 16 December owner decision carries forward the 30-site study from `301c0f1` except C2B 16. The exception for C3B 20 is limited to its south pilot on 01D-02. The original 3 diamonds remain and 26 are added. Frame and panel are separate from the `f7dc182` checkpoint. The required inputs job checks the full frame, panel, drawing and delivery. Its diamond-review artifact binds measurements to the exact tested commit, attempt and runtime.

**FAIL** for 18 of 28 earlier 12 mm blanks against the new 610 × 1,220 mm limit. **BLOCKED** for current 12 mm CAM and manufacturing. Keep the 107 manually fabricated risers outside CAM. Resolve oversized profiles, updated web cuts and depth discrepancies before selecting replacements. New toolpaths, simulation and physical validation are **NOT RUN**.

## Earlier eight-sheet CAM nesting

[Setup and acceptance](docs/EIGHT_SHEET_CAM.md) · [Sheet plan](docs/eight-sheet/approved.svg) · [Earlier selection](sources/EightSheet/selection.json)

The owner selected eight nominal 12 mm sheets for the design at `77c4d874e18e556bdb47be011a13d692e14b9267`. The 28 editable blank setups contain 155 parts, including 60 inside 24 former openings. All 107 track-bed risers remain in the assembly for manual fabrication. R12 retains its independent nine-sheet record.

The required inputs job records CAD fit, saved setup identities and recomputed geometry against its exact commit. See its historical-eight-sheet artifact and the pull request for run results. Seven model depths FAIL nominal stock agreement. Toolpaths, simulation and physical validation are NOT RUN. Manufacturing remains BLOCKED.

## Curved perimeter coverage and square collar shoulders

[Parent frame](sources/Perimeters/Curves_Assembly.FCStd) · [Coverage and replay](docs/PERIMETER_COVERAGE.md) · [Approved shoulder](docs/perimeter-coverage/Collar-chamfer.svg)

The owner approved the relieved shoulders at C1A collar 02 and C2A collar 04 after reviewing the southeast sweep at `782b1381a7c7c72748de1890a9777ebdd10302d7`. The other 370 shape records are unchanged. This entry supersedes the earlier shoulder study status. The historic drawings, viewers, CAD revisions and machining evidence remain tied to their respective models.

The required workflow applies current joint, seat, clearance, western, square-end and C3 inspections to new frame assemblies. The local review and PR carry exact-commit evidence. Revised CAM, workholding and physical trials remain outstanding. Manufacturing is BLOCKED.

## Integrated design · C3A and C3B southeast sweep

[Current assembly](sources/Southeast/Curves_Assembly.FCStd) · [Approved plan](docs/southeast/C3-southeast.svg) · [Engineering record](docs/SOUTHEAST.md)

The owner approved both layers of the C3 return drawn against `9d3b80f77d1b53b45d9134e7c208be6ad5261260`. Four former rims and four web ends changed. The approved square ends, all seats, track and western perimeter remain in place. The required workflow now checks the C3 sweep alongside the global end inspection. Previous entries describe their respective revisions.

See the local delivery for exact-commit results. Remote CI and owner review remain outstanding. Manufacturing is BLOCKED.

## Integrated design · Approved S1 and C3 square ends

[Design record and replay](docs/APPROVED_ENDS.md) · [Current assembly](sources/ApprovedEnds/Curves_Assembly.FCStd)

The owner approved the amended assembly at `19cac6aec98c72f3372f5f36c6cfbca354b6223a`. This entry supersedes the preview status below. The integrated model preserves all 372 shapes and the saved all-visible view. The global square-end check applies to successor assemblies. The southeast rim at C3A and C3B remains unchanged pending a separate plan review.

See the local delivery for exact-commit checks. The owner-reviewed pull request and remote checks remain outstanding. Manufacturing is BLOCKED. Earlier entries describe their own revisions.

## Square-end rule · S1 and C3 assembly preview

[Rule, review notes and replay](docs/SQUARE_ENDS.md) · [Full preview](sources/SquareEnds/Curves_Assembly.FCStd) · [S1](docs/square-ends/S1.svg) · [C3](docs/square-ends/C3.svg) · [West](docs/square-ends/Western.svg)

The global rule covers mating cheeks and seam panels. The item 6 assembly at `5d41f3b85f705ec4ab190e27f279cd74cc51d9ef` remains the design of record. The preview corrects the two S1 bevels and notch shoulders and the upper and lower rear C3 tongues and their matching seats. These geometry changes await owner review. Earlier dated entries describe their own revisions.

The previous design fails the new geometric rule. Local FreeCAD inspections of the preview cover all 22 panels, 132 end sections and 224 shoulders. The input job now runs the geometric inspection for successor assemblies. Confirm remote execution on the owner-reviewed PR. The delivery records the exact local commit, checks and remaining risks. The 4.25 mm minimum S1 return needs machining review. Revised CAM and physical testing are NOT RUN. Manufacturing is BLOCKED.

## Western perimeter · item 6 integrated

[All-visible FreeCAD assembly](sources/Western/Curves_Assembly.FCStd) · [Geometry, interface checks and replay](docs/WESTERN.md)

The owner approved the western sweep from the item 6 review of `5ba21f3c7e3a448ee62e871d54b8b771371966de`. Both layers now follow the 5,280 mm centre arc and smooth returns across all five western modules. Thirteen web bodies extend to a 2 mm setback. All fixing and finger positions, square cheeks, collars, track and 204 parallel gaps remain fixed. Only ten formers and thirteen webs change. Earlier entries describe their respective revisions.

Local native checks and a second build passed. The delivery records the exact commit and unit checks. The new archive tests are registered. Native western checks require separate replay and have no dedicated remote gate. Review the 5.01 mm S1 returns and fascia support at C1 and C2 before fabrication. The collar chamfer remains a separate study. Revised CAM, remote CI and physical validation are NOT RUN. Manufacturing is BLOCKED.

## Square cheek ends · item 5 integrated

[All-visible FreeCAD assembly](sources/SquareCheeks/Curves_Assembly.FCStd) · [Design record and replay](docs/SQUARE_CHEEKS.md) · [Approved plan comparisons](docs/square-cheeks/plans/Plans.html)

The owner approved the item 5 plans at `799a138428b9e21d4a640f8f593f4f1275690e57`. The assembly now has square upper and lower tongue ends on all six mating cheeks and matching former shoulders. The prior assembly and comparison sheets remain unchanged. The outside edge, leg collars, centres of the cheeks, C3 rear tabs and S1 seam bevels retain their previous geometry.

The square collar shoulder chamfer and item 6 western perimeter are separate studies awaiting review. No change to the web setback or cheek clearances is approved by those drawings. CAM, hardware and physical validation remain open. Manufacturing is blocked.

## Earlier item 5 comparison

[Module plans](docs/square-cheeks/plans/README.md) · [Offline viewer](docs/square-cheeks/plans/Plans.html) · [All-visible item 4 assembly](docs/square-cheeks/plans/FreeCAD/Maryport-All-visible.FCStd)

The review now covers C1, C2 and C3. Six isolated FreeCAD sections show the proposed upper and lower joints in plan. For future review copies, save an explicit camera and enable every relevant parent group and shape. Reopen and recompute each copy before delivery. Keep section views separate from the approved assembly.

[Current and proposed ends](docs/square-cheeks/C2A-square-cheeks.svg) · [Twelve ends and limits](docs/square-cheeks/README.md)

The C2 pair illustrates a common square stop on each layer. The existing 76 mm centre faces remain square. The proposed upper and lower tongue ends sit 38 and 67 mm back, with the matching formers extended. The twelve proposed ends have passed local paired checks. C3 rear tabs and the S1 seam bevels remain separate findings. These comparison files predate integration.

The item 4 revision at `d74fcbd5d0f992c4bd0bf9e74d8423a0de44bc9b` passed 374 tests, all eight native stages, 60 joint views, 16 collar views and the viewer link check. The delivery keeps those reports separate from the drawing checks. Revised CAM, manufacturing approval and hardware verification remain outstanding.

## Square collars · item 4 integrated

[Latest assembly](sources/SquareCollar/Curves_Assembly.FCStd) · [Offline viewer](sources/SquareCollar/Curves.html) · [Design and verification](docs/SQUARE_COLLARS.md)

The owner approved the two square sleeves, leg relocation and separate collar margins at `3c43df9`. The new assembly uses 2 mm to the cheek and 2.25 mm to Web 02. The parallel-web rule stays at 40 mm minimum with a 50 mm target. The earlier L proposal for these two sites is superseded. Other supported corners retain their L collars.

Before editing, all 365 tests, seven native stages and 60 browser views passed at the review commit. The new native replay and viewer checks cover both leg stations. Fresh evidence accompanies the exact delivery commit. Manufacturing is blocked. Hardware, physical validation and revised CAM remain outstanding.

## Approved drawing record · item 4

[Compare the two collars](docs/square-collar/01-Collar-types.svg) · [Exploded square collar](docs/square-collar/02-Square-collar-exploded.svg) · [Interfaces and evidence](docs/square-collar/README.md)

Keep the L collar at supported corners such as C1-03. A four-sided sleeve at C1-02 and C2-04 would replace the curved supports and packers. The proposed flange clears the cheek by 2 mm and Web 02 by 2.25 mm. The approved parallel web rule remains unchanged. The trial requires moving both legs and replacing both open lower notches. The owner subsequently approved these dimensions and integration.

The two sheets use the unchanged item 3a assembly at `24f8616`. The probes screen both corners. Three tests check drawing geometry, missing features and damaged variants. The local evidence bundle identifies the exact drawing commit and tool versions. This review revision predates the CAD and viewer changes. Physical validation and remote CI remain outstanding. Manufacturing remains blocked.

## Earlier flanged L collar · superseded concept

The [exploded proposal](docs/collar-review/C1A-collar.svg) shows a 4 mm integral flange at C1-02, mirrored at C2-04. [Interface measurements and options](docs/collar-review/README.md) use the retained Web 07 geometry and require identical local measurements on the item 3a assembly. Both supports and packers remain in CAD. Screw specification, material, tolerances, assembly access and strength need review before integration.

Item 3a at `24f86166169e90814558cefb0cfa879839ed8d20` passed all 359 tests, the seven-part FreeCAD replay and 60 browser views. The unchanged C2B corner gap remains outside the parallel rule. Three additional tests cover the collar drawing and reject missing or altered detail. Evidence is delivered with each local revision. No revised collar CAD, CAM, physical validation, remote CI or manufacturing release.

## Parallel webs · item 3a integrated

[Assembly and checks](docs/PARALLEL_WEBS.md) · [Viewer](sources/ParallelWeb/Curves.html) · [FreeCAD](sources/ParallelWeb/Curves_Assembly.FCStd)

The owner approved the C2A Web 08 move and global 40 mm minimum with 50 mm target for parallel spans only. Web 08 now clears its cheek by 50 mm. C2B Web 03 stays fixed. Of 204 parallel gaps, only the retained 43.731477 mm C1B Web 09 gap lies between minimum and target. Both fixed risers retain full bearing. The assembly preserves 370 shape records byte for byte.

Before editing, all 325 review cases and the Web 07 assembly replay passed. The feature branch also retains main's PR #14 regression tests and workflow at `42b847e1097fe21aecad6715e25482814fe0a169`. All 347 combined cases passed before adding the parallel-web checks. Exact-commit results accompany the delivery. Revised CAM, remote CI and physical validation are NOT RUN locally. Manufacturing remains BLOCKED.

## C2A Web 08 · approved position study

The owner specified 40 mm minimum and 50 mm target for parallel webs only. The [revised plans](docs/c2-parallel/C2A-Web08-parallel.svg) supersede the two-move trial below. Only C2A Web 08 moves, up 35.12 mm to give 50 mm clear. The proposed web shortens 21.47 mm for a 2 mm tip setback. C2B Web 03 stays in place with an 18.36 mm corner gap. Both C2A shoulders need adaptation at integration.

The pre-edit suite passed 322 cases. Three new tests cover the [position study](docs/c2-parallel/README.md), loss and geometric drift. Exact-commit results accompany the drawing. CAD, viewer and CAM remain unchanged. Revised assembly fit, simulation and physical validation are NOT RUN. Manufacturing remains BLOCKED.

## C2 web clearance · superseded two-move trial

The owner agreed 40 mm minimum and 50 mm target clearance from mating cheeks. The [matched plan views](docs/c2-clearance/C2-web-clearance.svg) compare C2A Web 08 and C2B Web 03 at Web 07 commit `1d5e5c12efc9376e290dd06d07bfe1256a75db65` with [two proposed moves](docs/c2-clearance/README.md). Each proposed tip is 2.00 mm inside both former curves. All four rear sockets require wider lands at the existing pitches. Current webs remain at their original positions pending review.

The pre-edit suite passed 319 cases. Three new tests check the drawing and reject loss or displacement. Exact-commit evidence accompanies the review. No CAD, viewer or CAM changes. Revised assembly fit, manufacturing simulation and physical validation are NOT RUN. Manufacturing remains BLOCKED.

## Web 07 · items 1–3 integrated for design review

[Design and joint register](docs/WEB07_INTEGRATION.md) · [Native assembly](sources/Web07/Curves_Assembly.FCStd) · [Review viewer](sources/Web07/Curves.html)

The owner approved the rear-only C3B Web 02 detail for both former layers and integration of the common Web 07 and crossing rules. The new candidate has 14 paired ends and one rear-only end on each layer. The 35 mm shift includes both half-laps, the rear mortise and fixing, wiring and support under unmoved risers 09 and 11. The separate review file retains the previous design for regression.

The retained 301 cases and native parent passed before editing. See the exact-commit Web07/Verified.json and unit evidence with the delivery for the revised checks. The pre-integration status entries below describe earlier revisions. The updated CAD needs new manufacturing inputs. Revised CAM, remote CI and physical validation are NOT RUN locally. Manufacturing remains BLOCKED. Collar redesign, square cheek ends and smoothing the west edge remain separate decisions.

## C3B Web 02 · single rear finger

The owner selected the second finger in the lateral comparison. The [revised plan](docs/c3b-single/README.md) retains the upper finger at 46 mm and screw at 28 mm. Omit the front finger and its socket. A corresponding lower finger at 56 mm with screw at 33 mm is an assumption for review. This C3B exception leaves the global standard unchanged.

The 35 mm lateral shift remains a drawing trial. All earlier interfaces and the fixed-end conflict remain open. Collar work is deferred. All 298 pre-edit cases passed. Three additional tests cover this revision. Exact-commit results accompany the drawing. No CAD or CAM changes. Revised assembly fit, full replay, remote CI and physical checks are NOT RUN. Manufacturing is BLOCKED.

## C3B Web 02 · lateral move under review

The owner clarified the whole web moves right in the joint viewer. The [lateral comparison](docs/c3b-lateral/README.md) supersedes the earlier tip options. The 35 mm offset is illustrative. Keeping the native curved edge and 2 mm minimum setback at X 2285 requires another 65.190126 mm of length. Both former layers use the Web 07 finger and fixing pattern. The upper shoulder widens. The current fixed-end check would reject this relocation. No protected reference or check changed.

The rear mortise, two half-laps, lower tab and rebate, riser bearing and wiring need assembly review. The owner deferred collar work. CAD and CAM are unchanged. The prior 295 cases passed before editing. Three new cases check the drawing. See the local exact-commit evidence for results. Remote enforcement of new cases awaits integration. Full revised assembly replay, CAM simulation and physical validation are NOT RUN. Manufacturing is BLOCKED.

## Crossing rule approved · C3B Web 02 options open

The owner approved [C1B R2](docs/c1b-return/02-C1B-03-09-R2-exploded.svg) at `4ccf68aa148f34dbdb384b6942df100f06588ca3`. The [global crossing rule](docs/crossings/README.md) retains material through the shoulder to the existing return on both layers. The register covers 15 curved ends, including current singles. Fourteen have crossings. C3A 05 ends at a cheek. Individual pitches and exceptions still need review.

The [C3B Web 02 comparison](docs/c3b-options/README.md) places two tips side by side on the same proposed paired joint. Keeping the tip retains a minimum 2.000 mm gap. Trimming 2 mm axially leaves 3.083717 mm and fails the fixed-end and setback checks. The owner has not selected an option. Keep both checks in force.

The 289 pre-edit cases passed. Six new cases cover the rule and comparison. Replay the saved and recomputed crossing inventory and the Web 07 source sections with the verified runtime. See the exact-commit reports for local results. No native CAD, CAM, protected reference or existing test changed. The new checks are local until owner-reviewed integration. Revised assembly fit, full CAM replay and physical validation are NOT RUN. Manufacturing is BLOCKED.

## Approved curved web standard and C1B drawing R2

The owner approved [C1A Web 07](docs/web07/01-C1A-07-exploded.svg) at `f401d39c75ae566380370b84e336d5506bd5e9f8` as the global standard for curved web ends, including singles. The [decision record](docs/c1b-return/decision.json) preserves this scope. Apply it when the affected designs are integrated. Individual variations still require review.

The owner requested one drawing revision on [C1B, upper former A](docs/c1b-return/02-C1B-03-09-R2-exploded.svg). Continue the Web 09 shoulder at 94 mm to the retained edge at transverse offset −25.73048 mm, with an R4 inside corner. This fills the recess and preserves the 0.15 mm model gap at Web 09. Both plan windows extend to show the return. The lower former, webs, fixing positions, existing drawings, native CAD and CAM are unchanged. C3B remains open. No geometry integration, machining release or physical validation follows from this review.

Reproduce from the unchanged Web 07 native sections using the [reference replay](docs/web07/README.md#reproduction). Run `node docs/c1b-return/draw.cjs NEW_DIRECTORY` for this sheet. Use the unchanged drawing standard for rendering and verification. The pre-edit 283 tests passed. Six additional acceptance cases cover the approved standard and the revised return. See exact-commit evidence for test results. Physical validation is NOT RUN and manufacturing remains BLOCKED.

## Web 07 drawing review · items 1–3

The owner selected C1A Web 07 as the curved end standard and requested SVG review before integration. The [three review drawings](docs/web07/README.md) use the unchanged PR #13 head `e25b1e6ced734951a0a252bf26ff586f3662d58d`. The branch adds drawings, their provenance and nine tests. The 274 pre-existing cases passed before work. The expanded development suite passed 283 cases. Compare the exact checkout and its fresh test records before reliance.

C1B 03 proposes a shorter 26 mm upper pitch to retain riser 10. C1B 09 and C3B 02 need replacement stock. A proposed 2 mm C3B axial trim fails the retained digital setback check at 3.083717 mm. The original tip remains an option. Six other single ends still need individual solutions. Integration awaits drawing review. No CAD, CAM, viewer, accepted test, reference or tolerance changed. Full replay of a revised layout and physical tests are NOT RUN. Manufacturing remains BLOCKED.

## Parallel digital checks

[PR #13](https://github.com/Richard-Gnitnub/Maryport-Baseboards/pull/13) merged at `ef07b131afd87f3b6135652a1a6e33f9e77b086a`. Its tree matches head `e25b1e6ced734951a0a252bf26ff586f3662d58d`. The [previous check](https://github.com/Richard-Gnitnub/Maryport-Baseboards/actions/runs/49647061304) took 76 min 14 s. All 274 tests, the retained input checks and the CAM archive check passed on the merged base.

The owner requested a separate CI branch. The [parallel replay](docs/ENGINEERING_CHECKS.md#parallel-replay) changes scheduling and evidence transfer only. The 22 new tests cover worker results, evidence integrity and former sheet reconciliation. All 296 tests passed during development. Compare `verification.json` and `parallel/summary.json` from the exact candidate with a full local replay before accepting a timing or coverage claim. Existing geometry and CAM references remain unchanged. Physical validation is NOT RUN and manufacturing remains BLOCKED.

## All curved perimeters

[PR #12](https://github.com/Richard-Gnitnub/Maryport-Baseboards/pull/12) merged at `5eec1bfe527984f0fd175ee16fd7cabebb0c392d` after [CI passed](https://github.com/Richard-Gnitnub/Maryport-Baseboards/actions/runs/49627021428) on `8e93f9a3fa4f03eea91779f427330911f5f831b2`. The trees match. The base integrity, CAM archive, collar checks and 225 unit tests passed before editing the model.

The owner requested S1 treatment on the remaining curved runs, four retained straight walls, two local collar supports and paired fingers and screws wherever space permits. The [corner candidate](docs/CURVED_PERIMETERS.md) changes 29 of 340 physical parts. The [whole assembly](sources/Curves/Curves_Assembly.FCStd) has SHA-256 `a028fa95f42481efd988907dd3a778cc9986231a0b1b46e9ff85c13d371b6287`. Preserve S1 and the earlier references separately. The 2 mm setback and 16 mm support blanks are design proposals. No track riser moved. No strength testing was requested.

Development checks cover 30 setbacks, 74 sockets, 12 fixing pairs, all 70 corner risers, 22 legs, 149 openings, 23 routes and 9,454 affected pairs. The corner bodies clear the door. Two pre-existing lip contacts remain unchanged. The six revised secondary web setups, three cheek tip cuts, wall and support operations and former sheet replays are digital studies. Check [the complete procedure](docs/ENGINEERING_CHECKS.md#curved-perimeter-replay), Curves.json and the exact commit in verification.json before relying on any test result. FreeCAD 1.1.4 checks the assembly and 1.0.0 checks CAM. Physical validation is NOT RUN. Manufacturing remains BLOCKED.

## Corner survey

The [six-run survey](docs/CURVED_PERIMETERS.md) records owner decisions, retained wall and collar interfaces, and a missed-socket defect on the S1 parent at `8e93f9a`. The pre-edit integrity, CAM import and collar checks and 225 tests passed. This checkpoint contains no geometry changes. Corner replay and physical trials are NOT RUN. Manufacturing remains BLOCKED.

## S1 curved fascia review

[PR #11](https://github.com/Richard-Gnitnub/Maryport-Baseboards/pull/11) merged at `2129619c0c96b8270f58dc1817331809411ee5eb` after [digital CI passed](https://github.com/Richard-Gnitnub/Maryport-Baseboards/actions/runs/49609167783) on head `d3759803f5d9a4840d4933f4f46841d0c1e30fc9`. The merge and PR head trees match. On that base the local input, CAM and collar checks and 197 tests passed. Preserve the previous trial as a separate reference.

The owner approved the [exploded concept](docs/drawing-standard/reference/approved-example.svg) and removal of the two old front notches. The [S1-only revision](docs/S1_FLUSH.md) removes E, extends the two glue edges to the mating cheeks and keeps C and D inside the curve. The 2.00 mm minimum setback is provisional. The proposed work changes no other module or track riser. The new [drawing standard](docs/drawing-standard/README.md) keeps the accepted example, a reusable template, browser proof, native projection replay and independent callout checks together.

Development checks passed 225 tests. The trial uses FreeCAD 1.1.4 for the two native documents and 1.0.0 for revised CAM. Check the [source hashes](scripts/flush/source.py) and inspect Flush.json for the exact commit, 16 active jobs, four pilot matches and drawing evidence. Use the [full replay](docs/ENGINEERING_CHECKS.md) to bind those reports to the integration base. The pre-existing door contacts are confined to LipWell and LipWall at Z 1500.2–1500.4 mm. Neither changed. Keep them separate from the S1 frame check. Physical validation is NOT RUN. Manufacturing remains BLOCKED.

## Digital CI and workshop validation

The owner requested a separate digital result. The [CI procedure](docs/ENGINEERING_CHECKS.md#what-the-github-check-means) records stages and elapsed time. No workshop sign-off is required for a pull request. Existing release holds and retained evidence remain unchanged. The first PR #11 run was cancelled by owner request after the diamond checks. The revised reporting tests include a real failing pipeline and missing and stale reports. The local suite passed 197 cases. Use verification.json and the GitHub run for the exact tested revision.

## S1 perimeter design trial

[Compare the two shoulders and see the four missing slot cuts](docs/S1_PERIMETER.md). The owner requested one perimeter first. The separate [S1 frame](sources/S1/S1_Perimeter.FCStd) and [full assembly](sources/S1/S1_Assembly.FCStd) derive from the retained R15 master at 301c0f1. The two formers and both corresponding web ends change. The facing and mating interfaces stay fixed. C3B clearance was accepted separately. Track risers come last.

The initial FreeCAD 1.1.4 trial and independent reconstruction agree on eight flush fingers, four fixing axes and no new overlap in 1,358 affected pairs. R12 and R13 saved 06B paths **FAIL** coverage for the original four sockets. The regression requires this historical defect to remain detectable. The [corrected jobs](docs/S1_PERIMETER.md#corrected-06b-jobs) cover all four original slots and all eight S1 slots respectively. Native FreeCAD development checks passed with both saved and solved paths. The first-face bores and seven-layer blank replay passed. Three inner tabs move on the widened copy only. The owner requested the [A–D finishing operations](docs/S1_FINISHING.md) for S1 only. Starting from ae9030f, keep both S1 documents and both 06B inputs unchanged. Native development replays passed 28 head seats, two web ends, four pilot axes and the retained C diamond operations. The original 09B and 01C profiles remove part of each new lower finger. The separate trial replacements preserve that stock. The local suite passed 194 tests. Check S1, Sheet06B and S1Finishing/verified.json against the tested commit and the root evidence in a full run. **Manufacturing remains BLOCKED** pending the inherited holds, physical setup, outer root finishing, rear-edge operations, fastener fit and machine validation. No other perimeter changed.

## Diamond placement screening

[R15 merged in PR #9](https://github.com/Richard-Gnitnub/Maryport-Baseboards/pull/9) at `c1fffb788d34d6b0d03e1e884889074399d2aa86` after [CI passed](https://github.com/Richard-Gnitnub/Maryport-Baseboards/actions/runs/49544259012) on `c73e2ab948b8e4df8415d6df89f015319215056f`. Their trees match. The owner requested placement tests and a whole-project assessment. Keep the assembly hash below, prior jobs and three installed sites unchanged. No additional plate locations were approved.

[Placement assessment](docs/DIAMOND_PLACEMENT.md) covers all 45 complete crossings and accounts for two end webs. Three sites reproduce R15. Another 27 fit individually. The owner included 17 sites with reduced wiring gaps as candidates only. Record both distances, keep the 14.36 mm minimum for new cuts, and retain the prior minimum for all existing installations. Fifteen sites touch boundaries and stay excluded. Two native development runs agreed on all measurements. The local 139-test suite passed. Use the [complete procedure](docs/ENGINEERING_CHECKS.md), root verification.json and Diamonds/Coverage.json for exact-commit replay results. Combined placements, additional CAM and physical trials are NOT RUN. Strength testing is outside this assessment. **Manufacturing remains BLOCKED.**

## R15 internal reinforcement candidate

The owner approved selective flush internal crossings and requested a broader transition. [R15](docs/R15_INTERNAL_GUSSETS.md) uses a nominal 160 mm diamond at S1, C2A and C3B. It changes six webs and introduces three plates and twelve fixing pairs. Dimensions and physical performance remain under review. Preserve R12, R13 and the merged [R14](https://github.com/Richard-Gnitnub/Maryport-Baseboards/pull/8) at `bf54677d1c58935e4485902c40938ad863dc7566` ([integration replay](https://github.com/Richard-Gnitnub/Maryport-Baseboards/actions/runs/49533013662)). The new assembly SHA-256 is `289f12fb8aa29f99838d9b6e1262b6f18038cfe2de8656fe41391ca5185330e0`.

The local 128-test suite and development replays passed. The [full check](docs/ENGINEERING_CHECKS.md) uses FreeCAD 1.1.4 with OCCT 7.8.1 for the assembly and FreeCAD 1.0.0 with OCCT 7.7.2 for 13 supplemental jobs. Check verification.json for the exact commit, event base and evidence hashes. Physical checks are NOT RUN. All inherited release holds remain. **Manufacturing remains BLOCKED.**

## R14 wiring candidate

The owner requested [R14](docs/R14_WIRING.md) after the [R13 merge](https://github.com/Richard-Gnitnub/Maryport-Baseboards/pull/7) at `3218a52f3be81f74b1c9a915aa347a62fcc7b49a`. Its [post-merge replay](https://github.com/Richard-Gnitnub/Maryport-Baseboards/actions/runs/49522404590) passed. R14 has separate source bytes with SHA-256 `6a953c3b63b36b4e1e850ac7c26c87ab4fb4ff949af549c4e1674649a6979e19`. Retain R12 and R13 unchanged.

The review proposes 96 retained, 12 relocated and 41 new wiring holes. Check [C3 and the stepped webs](docs/R14_CLEARANCES.md) before approving any design change. The [star investigation](docs/R14_REINFORCEMENT.md) recommends an underside trial at S1 only. The [17 replacement CAM jobs](docs/R14_CAM.md) and measured schedule are generated in the regression artifact. Check its root verification.json against the exact commit and event base. The 107-case local suite and native development checks passed. Exact integration results are recorded by the workflow. Physical tests remain outstanding. **Manufacturing remains BLOCKED.**

## R13 corrective candidate

The owner requested correction of the FreeCAD review findings on main at `091622e4febfaab5fce6092aef85879262efe652`. [R13](docs/R13_CORRECTIVE_REVIEW.md) is a separate review candidate. It preserves all original inputs and adds a reproducible complete assembly, sheet and relief previews, permanent fault controls and a register of unresolved work. The [native assembly](sources/R13/Maryport_R13_Corrective_Review.FCStd) has SHA-256 `2f8ab3053abcf559c66b1fdd3eadde39554abf76a72d05a8747f3c66a1f14283`.

Use the [complete replay](docs/ENGINEERING_CHECKS.md) and inspect the Actions artifact for the exact HEAD and integration base. The run binds both revisions in `verification.json`. The bonded stud concept, radiused reliefs, riser support changes and roughing allowances need owner review. Finishing and physical validation remain outstanding. **Manufacturing remains BLOCKED.**

## R12 decision

**R12 Nine Sheets Holding Tabs** is the owner-selected working package. The closed-perimeter design has historical approval. No repository commit is ratified as an engineering or manufacturing baseline. **Manufacturing remains BLOCKED.** All ten [recovered requirements](requirements/requirements.json) await provenance confirmation. The [framework dependency](integration/framework.json) has no approved revision.

The [regression review](docs/R12_REGRESSION_REVIEW.md) covers merge `35affeaf60448ee318c11ed7c054eb86f1bcd14c`. This branch adds executable controls for findings from that review. Check Git for the current HEAD before relying on prior results.

## Sources and scope

- PR #3 merged the [original package](docs/HOLDING_TABS_IMPORT.md) in `baeeb29c4883cc3347f137938d5e6d6df40277e4`. The ZIP SHA-256 is `7a3505907e8a5c03b74cade0254a4a3137cdc0a19414d75e9ed341bb44cf68a4`. Its [manifest](baselines/R12/holding_tabs_manifest.json) covers 324 members, including 32 sheet jobs, three trials and 255 aligned BReps.
- PR #4 merged [GitHub Actions](.github/workflows/regression.yml) in `70aea65f4d6a3265f2eec467fea826a3c6f747a9`. The [main run](https://github.com/Richard-Gnitnub/Maryport-Baseboards/actions/runs/48897283104) after PR #5 passed. On 15 December the owner made the repository public and selected the Class 97302 branch policy.
- PR #5 merged the [collar preview](docs/COLLAR_PILOT_CAM.md) in `35affeaf60448ee318c11ed7c054eb86f1bcd14c`. Nine separate Ø2 mm drilling jobs sit between screw-down and profiling. The [sequence](baselines/R12/collar_pilot_sequence.json) records both manual tool changes. Of 126 scheduled pilots, 42 have saved cycles and local stock replay. Six need datum reconciliation, 60 need reverse-face setups and 18 need formed-part setups.
- The external closed-perimeter review ZIP, assembly, 255 DXFs and cut-list CSV were located and checked against the [alignment record](sources/R12/nine-sheet-holding-tabs/files/Approved_Features/Feature_Source_Alignment.json). The [assembly and review pack](docs/ASSEMBLY_REGRESSION.md) are now retained in this branch. The historical cut-list CSV is external. The review assembly is distinct from an approved parametric master. The [historical manifest](baselines/R12/reference_manifest.json) predates these recoveries. All four historical reference files are absent from the checkout. Only the external CSV matched. The same-named cut-list PDF differs.

## Verification and next work

The local review passed 18 tests and replayed all 35 original jobs, 255 part solids and CAM clones, 24 former openings, 708 first-face bores and 42 supplemental pilots. Separate assembly checks passed all 12 modules and detected the old open-perimeter defect. These results predate the new CI assembly stage. The [review](docs/R12_REGRESSION_REVIEW.md) records controls that escaped detection and the exact limits of these results.

### Regression controls added after review

The [regression procedure](docs/ENGINEERING_CHECKS.md) includes 46 mandatory test cases, comparison with the integration base, saved and recomputed collar operations and clones, both handoffs, stock evidence, tab and kerf comparisons and whole-assembly replay. The [lock](baselines/R12/regression_lock.json) retains the ten draft requirements and test identities. It confers no design approval. The tested commit, event base and report digests belong in the run's verification.json.

GitHub main protection was enabled and verified on 15 December. Pull requests must be up to date, pass the GitHub Actions `maryport-regression` check and resolve review conversations. The owner can merge their own passing pull requests. Administrators are covered. Force pushes and branch deletion are disabled.

### Outstanding work

1. Recover the exact remaining references, establish the parametric source and reconcile feature acceptance and tolerances with the owner. Establish an approved framework revision.
2. Resolve the 884 outstanding fixing operations, including the 84 blocked collar pilots. Resolve the 05B-01 narrow opening, remaining face work and seven 12.04 mm solids. Verify the Jackpot postprocessor, controller handoffs, real screw and cutter clearance, fixtures and physical trials before proposing release.
