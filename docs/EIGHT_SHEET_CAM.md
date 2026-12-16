# Maryport · Historical eight-sheet CAM layout

**On hold** · The [current decision](diamonds29/Review.md) limits purchased stock to 610 × 1,220 mm. Eighteen blanks exceed it. This record predates the 26 extra diamonds and their web cuts. Keep these setups for regression only.

[Approved sheet drawing](eight-sheet/approved.svg) · [Blanks](../sources/EightSheet/blanks.csv) · [CAM parts](../sources/EightSheet/parts.csv) · [Former openings](../sources/EightSheet/formers.csv) · [Manual risers](../sources/EightSheet/manual.csv)

![Eight sheets with all 28 blanks and the nested perimeter parts](eight-sheet/approved.png)

## Owner decision · 16 December 2026

Use the eight-sheet layout reviewed against [the complete perimeter assembly](../sources/Perimeters/Curves_Assembly.FCStd) at `77c4d874e18e556bdb47be011a13d692e14b9267` for the primary nominal 12 mm plywood jobs. [Selection](../sources/EightSheet/selection.json) records the decision, design digest and input identities. The original drawing and register headings retain their review wording. The selection uses the `proposed` entries in the reviewed stock file. This approval covers nesting and editable setups only.

The original R12 nine-sheet schedule, trial documents, holding tabs and later historical jobs retain their original checks. Keep them for traceability. Their toolpaths and screw locations do not apply to these blanks. The separate 270 × 900 × 10 mm lift-out lip allowance remains outside the eight sheets.

## Stock and parts

Start from eight unsawn 1,220 × 2,440 × 12 mm sheets, grain along Y. The saw allowance is 4 mm. The blank register gives each lower-left sheet origin and size in millimetres. Each FreeCAD job has its own lower-left XY origin and Z0 on the stock top. Angles in the part register are counterclockwise from the former job axes. Retain the 16 quarter turns, two 0.78° turns and two 0.2057° turns. The 680 × 1,480 mm planning envelope still needs confirmation on the machine.

| Sheets | Blanks per sheet | Full-width remainder per sheet |
|---|---|---|
| 01 | A to D | 172 mm |
| 02 | A to D | 322 mm |
| 03 and 04 | A and B | 1,046 mm |
| 05 to 08 | A to D | None |

Keep the original part IDs when changing blanks. Look up the destination in the part register. Of the 268 source references, 155 go to 28 CAM jobs, 107 go to manual fabrication, two packers (07A-11 and 07A-12) are retired and four items (02D-02, 02D-04, 09D-02 and L01) sit outside the primary jobs. All 14 raised track beds stay in CAM. The plan nests 60 parts in all 24 upper and lower former openings. Seven of the eight additional transfers remain in CAM. The eighth, 08D-04, joins 01A-03 and 01A-04 in the manual register.

Keep the risers in the assembly. Retain the eight foot reliefs across 03D-08, 07B-16, 05D-08, 03B-04 and 09C-07, including the separate Ø7 × 0.5 mm underside pocket on 03B-04. Follow the current assembly positions of 01A-03 and 03B-05. Resolve the S1 bearing advisories for 08B-07 and 08B-09. Neither large offcut is assigned a riser job.

## Source and acceptance

The stock and placement hashes are `2cfb654b141812b00fd471a5c4450d0679d5289b9a2fd64c3316f66f830fb9f9` and `41963f647c508aee4821fa23dd0dbf8f9b9997ef8aeba20c7ea468a5d2fb4ae9`. The independent review report with digest `06a043f4feca7e44ed7edf71dc509c15db17ee850b558cafc27a30dfe67846a0` supplies the bounds in `reference.json`, volume and clearance checks. Preserve these inputs across replays.

- Reopen and recompute the 647-object assembly. Match all 107 riser roles and 47 current solids to the source register. Apply the recorded web datum corrections before the R12 alignment. Preserve the 108 remaining original machining solids, including their allowances. [Retained geometry](../sources/EightSheet/retained.json) records each source job, digest, internal member and member digest for the unchanged BRep bytes in `retained.zip`.
- Require a 20 mm stock edge margin. Check the principal opening from both faces, the 12 mm minimum envelope-to-wall distance and a full-depth rounded 11.99 mm interference probe. Check other pairs at 12 mm where a nested part is involved and 6 mm elsewhere. Use the actual contours for the two close pairs on 03A and 04A. Measurement tolerance is 0.0001 mm.
- Screen six trial seat circles of radius 4.5 mm on each blank. Their centres lie 10 mm from each side at 10 mm, half length and length minus 10 mm along Y. Check 6 mm clearance from the disk. These circles are references only.
- Save and reopen every editable FreeCAD Job. Retain the top view, visible parts, wireframe stock, trial references and desktop CAM editor. Inspect both saved and recomputed stock, source geometry, model copies, placements, trial seats and empty command lists. Reject changed stock, displaced parts, duplicate or missing IDs, reintroduced risers, tools, inherited motions and stale evidence.

## Replay and release

Use the [project verification procedure](ENGINEERING_CHECKS.md) on a clean commit with the pinned FreeCAD 1.1.4 and OCCT 7.8.1 runtime. Choose a fresh external output directory.

```sh
python3 -B scripts/project_checks.py cam --report "$OUT/selection.json"
python3 -B scripts/project_checks.py test --report "$OUT/tests.json"
python3 -B scripts/eight_sheet/gate.py "$RUNTIME" "$OUT/eight-sheet"
```

The native check writes `fit.json`, 28 editable files in `jobs/`, `jobs/report.json` and a commit-bound `summary.json` containing input, runtime and output digests. GitHub retains the corresponding eight-sheet artifact from the required inputs job. Confirm its commit matches the checkout under review.

| Status | Scope |
|---|---|
| PASS criteria | All identities, native fit limits and reopened setups above, with the retained project checks. See the exact revision reports for results. |
| FAIL | 01D-03, 05B-02, 06D-02, 07A-09, 07D-14, 08C-09 and 08C-13 span 12.04 mm against nominal 12 mm stock. This is a model discrepancy. Actual plywood remains unmeasured. |
| BLOCKED | Manufacturing. Confirm usable travel, stock, grain, registered faces, contour access, depth and manual supports. Resolve tooling, retaining tabs, cutting order inside each opening and workholding before release. The engineering framework approval remains outstanding. |
| NOT RUN | New cutting operations, postprocessing, simulation, physical workholding and workshop trials. |
