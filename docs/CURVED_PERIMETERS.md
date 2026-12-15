# Curved perimeter survey and decisions

## Scope

The owner chose the [S1 treatment](S1_FLUSH.md) for every curved run. The upper and lower former edges meet the mating cheeks flush. Web ends sit slightly inside both glue edges. The later scenic fascia glues to these edges and to straight front walls. Omit the old curved facing, retire its dedicated fasteners and restore obsolete cheek notches. Keep working notches at straight wall joints.

Use two fingers and a centred screw at each layer where stock, crossing geometry, wiring and tool access permit. Preserve the existing fingers in tight spaces. The S1 2 mm inset remains a trial dimension. Leave S1, the angular C4 return, the straight modules, the installed diamonds and track risers in place. Strength testing is outside this review.

## Survey of the parent

The starting point is [PR #12](https://github.com/Richard-Gnitnub/Maryport-Baseboards/pull/12), head `8e93f9a3fa4f03eea91779f427330911f5f831b2`. The [native assembly](../sources/S1/Flush/S1_Assembly.FCStd) has SHA-256 `eda3fc539f17581a3952e511191bf2dad13312b604f988772c940b17a15f00e1`. All dimensions below are in millimetres in assembly coordinates. The transition stations come from horizontal sections at Z 1365. They locate the existing straight lands before trimming.

| Module | Former sheets | Facing blank | Keep | Web ends on curved part |
|---|---|---|---|---|
| C1A | 03A, 04A | 09D-02 | Local collar support near Y 2078 | 06, 07, 08 |
| C1B | 01B, 02B | 01D-05 | Straight wall from X 768.330 to 1335 | 03, 09 |
| C2A | 05A, 06A | 02D-02 | Local collar support near Y 1262 | 08, 09, 10 |
| C2B | 08A, 09A | 09C-01 | Straight wall from X 1064.564 to 1335 | 03, 04, 07 |
| C3A | 03A, 04A | 06D-05 | Straight wall from X 1750 to 1905.025 | 01, 05 |
| C3B | 01A, 02A | 07D-04 | Straight wall from Y 843.557 to 1000 | 02, 06 |

C1B webs 04 and 05 and C2B web 05 meet straight walls. Preserve all four straight wall tongues, their cheek notches and the 12 collar pilots on those walls. The other six collar pilots need two local supports at the existing packers. Allow for the original top and bottom fixings. Clipping a 50 mm section out of each old curved wall requires a thickness envelope just over 12 mm. Check stock explicitly before assigning a setup.

A trial screw 30 mm inboard of the end runs into the lower half-lap of C1B web 09 and C2B web 07. The corresponding stations on C1B web 03 and C2B web 04 land in their existing fingers. Retain these four joints. Check the short C3A web 05, both W02 crossings, the C2A diamond and the C3B clearance individually.

## Acceptance before handoff

* Check both layers against the three shared cheek tips at (602.269664, 2833.268523), (649.247009, 634.623312) and (2203.859177, 566.773723). Check continuous glue edges and the inset at all 15 curved web ends.
* Compare saved and recomputed native solids with the parent. Check the complete layout, wiring, fastener axes, driver access, clearances, collisions and the door envelope. Preserve unrelated parts and matching straight joints.
* The parent toolpaths miss all 62 existing socket centres across the 12 formers at Z −11.95. Reproduce this defect. Verify each original and added socket through the stock, separately from its outer profile. Match the sheet jobs, secondary operations, pilots, workholding, pauses and retained parts to the revised geometry.
* Keep physical work outside digital CI. This survey records the starting conditions. It supplies no new CAD, toolpath verification or manufacturing approval.
