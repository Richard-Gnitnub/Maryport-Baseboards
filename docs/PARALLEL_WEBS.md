# Parallel web clearance · item 3a

[Viewer](../sources/ParallelWeb/Curves.html) · [FreeCAD assembly](../sources/ParallelWeb/Curves_Assembly.FCStd) · [Approved drawing](c2-parallel/C2A-Web08-parallel.svg)

## Integration

The owner approved the parallel-only rule and the Web 08 position shown at `49377e6322f7a2466c06ecf85f22dc2f40aa1e51`. The earlier two-web trial is superseded. Web 08 moves up 35.123312 mm. Its working length decreases by 21.473011 mm to hold the nominal 2 mm setback to both glue edges. The existing 1.95–2.05 mm acceptance band is unchanged. Both mating cheeks and all other web centre lines remain fixed.

| C2A component | Change for MP-GEO-002 | Verification |
|---|---|---|
| Web 08 · 01A-05 | Move the rear tongue and pilot along the same wall. Keep the paired stations at 10/25/40 and 10/33/56 mm. | Fit, blind pilot, screw access, full-width tip, both through tabs, three 30 mm wiring passages, all fixed route gauges. |
| Webs 01 and 02 | Transfer top half-laps and the reliefs to the new Y station. Adjust rebates at the former openings. | Centre planes X 222.5 and 445, lap seat Z 1400, old cuts filled. |
| Rear wall · Perimeter03 | Move the complete mortise and fixing by the same amount. | Original and revised profiles, closure of old joint, engagement and driver access. |
| A · 06A-01 | Widen the shoulder and the strip below the two fixed risers. Transfer two sockets and a countersink. | Full bearing at risers 10 and 21, five R4 transitions, retaining 0.15 mm nominal clearance at the web return. |
| B · 05A-01 | Extend the shoulder across the tab positions. Move four sockets and the seat. | Three R4 transitions, two end fingers, two 10 mm tabs and both transverse rebates. |

The first build left four narrow remnants from the original crossing reliefs below Web 08. They overlapped the new lower strip by 78.4643 mm³. The corrected rebate removes those remnants. A permanent negative test reintroduces the old geometry to verify rejection. The existing minute C2A outer seam contacts are assessed against the original solids at the unchanged 0.00001 mm³ interference threshold. No increase is allowed beyond that tolerance.

## Parallel web clearance

The 40 mm minimum applies to the clear gap between facing material edges of parallel webs and mating panels with a positive common span in plan. The target is 50 mm. The survey uses the opposite broad vertical planes of each 12 mm physical board to determine its orientation. It checks the 100 mm height, position, thickness, solid, role and global placement. It compares the signed gap along the common normal against the minimum before rounding. Parallel spans that only meet at a point, end-on joints, crossing webs and skew faces do not qualify.

The independent plan limits come from the saved and recomputed Web 07 assembly at `1d5e5c1` (SHA-256 `9e528e5b72dbdc5eb739c6a401fdc1db372072971d0d60ce934835b10246dbe6`). Only the C2A Web 08 envelope changes, to the approved drawing at `49377e6`. Its tip centre is X 601.027027, Y 702.623312 mm. The lower edge in plan is 696.623312 mm and the C2A cheek edge is 646.623312 mm. C2B Web 03 remains on X 667.5 with tip Y 608.944398 mm. Its 18.364326 mm gap is corner to corner across perpendicular stock.

The assembly contains 48 physical grid webs. The six module mating cheeks belong to C1A, C1B, C2A, C2B, C3A and C3B. The 16 seam panels are both sides of these eight joints.

| Joint ID | First panel owner | Second panel owner |
|---|---|---|
| C1_S1 | C1A | S1 |
| S1_C2 | S1 | C2A |
| C2_S3 | C2B | S3 |
| S3_C3 | S3 | C3A |
| C3_S4 | C3B | S4 |
| S4_S5 | S4 | S5 |
| S5_C4 | S5 | C4 |
| S6_C1 | S6 | C1B |

Of 1,056 combinations, 560 have different directions and 292 lack positive common span. C3A and C3B mating cheek normals are approximately (0.999872520, −0.015966955) up to sign, giving 0.914878° skew from the grid. The direction check excludes these faces while keeping the separate C3 seam panels. All 204 parallel gaps, including across frames, are subject to the minimum. Evidence identifies 47 same-frame pairs separately, 10 involving module cheeks and 37 involving seam panels. The retained C1B Web 09 gap of 43.731477 mm is the only shortfall against the target and satisfies the minimum. C2A Web 08 reaches 50.000 mm. No exemption from the 40 mm minimum applies.

Native controls reject a missing web, a rotated copy, the original Web 08 position and a falsified gap. The unit tests separately check the 40 and 50 mm boundaries, omitted pairs, invalid readings and positional drift. These checks concern plan clearance. Assembly contacts, fixings, joints, manufacturing and physical verification require their own evidence.

## Reproduction and evidence

The Web 07 parent remains available under sources/Web07. The saved candidate has SHA-256 `d846febc4a678170df83048b88ce34d7991b760e0be22118bd397a59a5720d17`. Only six of the 376 stored shape records change. During export the builder compares every untouched record with its source before preserving its exact bytes. FreeCAD normalisation of floating-point direction values below 1e-10 and the OCCT Checked flag are the only permitted serialisation differences. Restoring these records prevents a thousandth of a millimetre rounding change in the C2B viewer. The recomputed solids and rebuilt assembly are compared independently.

Run in a clean feature checkout with the [qualified runtime](ENGINEERING_CHECKS.md), FreeCAD 1.1.4, OCCT 7.8.1 and the viewer Playwright environment. The parent replay remains mandatory in CI. The separate parallel-web replay verifies the complete assembly inventory, 2,025 changed pairs, the full door sweep, 89 slots, 58 end fingers, 424 fixing positions, all routes, risers and legs. It compares the viewer against freshly sliced native profiles and binds results to the checkout and run.

```bash
out=$(mktemp -d)
python3 -B scripts/project_checks.py test --report "$out/unit.json"
python3 -B scripts/run_web07.py "$out/Web07" --runtime "$runtime"
python3 -B scripts/run_parallel_web.py "$out/ParallelWeb" --runtime "$runtime"
node scripts/parallel_web/viewer/browser.cjs sources/ParallelWeb "$out/ParallelWeb/view.json" "$out/browser"
node scripts/web07/viewer/link.cjs sources/ParallelWeb "$out/link.json"
```

The revised stock needs new CAM, including both C2A formers, three webs and the rear panel. Previous toolpaths are unsuitable. Revised CAM simulation and physical checks are NOT RUN. Manufacturing remains BLOCKED. The collar, square cheek and western curve studies remain separate.
