# Curved perimeter review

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

## Implemented corner candidate

[Open the complete layout in FreeCAD](../sources/Curves/Curves_Assembly.FCStd). The parent S1 files remain intact. In the new layout, gold marks the twelve corner formers, green marks the six webs with new paired joints and blue marks the four retained front walls and two local collar supports. The door envelope stays available as a hidden reference. No scenic fascia is modelled.

The [generator](../scripts/curves/model.py) builds directly on the S1 assembly. Each new glue curve consists of tangent circular arcs through the measured contact stations. One side of each seam carries a straight 12 mm land over the cheek. Removing just the original triangular tips from both edges of 06D-03, 05D-05 and 02D-10 makes room for these lands. At the S1 ends, 06D-09 and 06D-10 recover their front stock across the old 25 mm notch and angled pilot. The four working straight cheek joints keep their original geometry.

The wall trims are at X 769 on C1B, X 1065 on C2B, X 1905 on C3A and Y 844 on C3B. C1A retains Y 2048–2098 and C2A retains Y 1242–1292 as local blocks. These blocks span less than 16 mm in X. Use the dedicated 16 mm stock studies to inspect their shape and the original wing, packing and bridge interfaces. A straight 12 mm replacement would lose stock at the contact faces.

### Web joint schedule

All dimensions are in mm. The first finger stays fixed. Pitch is centre to centre. The pilot is midway between fingers. The last two columns measure along the web from its outer end. Each fresh socket copies the original corner relief and is nominally 12.2 × 12.2 for a 12 × 12 finger. The former shoulder has an R4 transition. Each new fixing has a Ø3.5 clearance, a Ø6.2 × 90° outward seat and a matching Ø2 pilot 14 deep including its point.

| Web | Part | Upper pitch | Lower pitch | Pilot from end, upper | Pilot from end, lower |
|---|---|---:|---:|---:|---:|
| C1A 07 | 05D-09 | 36 | 46 | 28 | 33 |
| C1A 08 | 03D-06 | 46 | 46 | 33 | 33 |
| C2A 09 | 03D-07 | 26 | 46 | 23 | 33 |
| C2B 03 | 02A-03 | 43 | 65 | 32.5 | 43.5 |
| C3A 01 | 02C-10 | 46 | 46 | 33 | 33 |
| C3B 06 | 02C-09 | 46 | 46 | 33 | 33 |

Using the lower pitch on both faces initially removed 1.800 mm² of bearing at C1 riser 19 and 4.624 mm² at each of C2 risers 17 and 25. The shorter upper pitches retain the full contact surfaces. No riser moves. The S1 bearing advisory remains separate.

Nine curved ends retain single joints. The C1B 03/09 and C2B 04/07 crossings occupy the fixing station. C1A 06 and C2A 10 run into the W02 half-laps just beyond the proposed second finger. C2A 08 and C3B 02 have deep lower cutouts at the split. C3A 05 already carries the opposite cheek joint in a web only 60.30 long. C2B 05 and C1B 04/05 keep their existing straight wall interfaces.

### Read the CAM evidence

Use the [regression procedure](ENGINEERING_CHECKS.md#curved-perimeter-replay). In the resulting Curves.json, `sheets` identifies exactly one current profile for each of the 32 blanks. The `active_jobs` map gives the SHA-256 of each selected FreeCAD job. Paths beginning with `sources/` refer to the repository. Other paths start in the regression output folder. The job inventory includes multiple setups on the same part. Use the recorded fixture and operation sequence. Never combine a superseded parent and its replacement.

| Area | Jobs | Scope |
|---|---:|---|
| Curves/Formers | 22 | Ten complete sheet replacements and twelve outward countersink setups. Inspect 62 original and 12 new through sockets, 177 through bores and 142 head seats. |
| Curves/Walls | 40 | Six sheet replacements, eight wall and support milling setups and 26 drilling setups. These retain the four straight joints and all 18 collar wing pilots. |
| Curves/Ends | 21 | Six broad faces and twelve edge pilots for the paired webs, plus the three A-side cheek tips. These secondary cuts use the existing profiled parts. Finish the retained C2A diamond operations on 03D-07 before its new end cuts. |
| Inherited | 62 | Sixteen other sheet profiles, 16 relief and nine collar jobs, eleven retained R15 jobs and ten S1 secondary jobs. |

The retained R12 06D collar job uses the earlier outline as its drill reference. The six pilot axes on 06D-09 still match the current part. The revised 06D sheet controls the actual profile. Keep these distinct when reviewing the two files.

For secondary end work, X increases inward from the original end. The broad-face Y coordinate is assembly Z minus 1350. Change registration for each edge. The outermost finger edge is the height datum. The pilot starts at −12 and ends at −26. Eight T1 passes clear the open rebates on each broad face. Manual stops separate setups. The [reconciliation](../scripts/curves/handoff.py) compares the archived pilot cycles with the corresponding former seat operations in both saved and recomputed evidence.

**Manufacturing remains BLOCKED.** Complete stock qualification, dressing the two support faces, removal of residual lands, internal corner cleanup, registration and workholding trials, hardware and glue trials, real machine simulation and controller validation before release. Prior holds remain open. The CAM documents are editable review jobs. No cutting program is issued.
