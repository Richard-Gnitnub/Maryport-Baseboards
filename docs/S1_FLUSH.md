# S1 curved perimeter with a separate fascia

[Open the drawing](s1/flush/S1-exploded.svg) · [Inspect S1](../sources/S1/Flush/S1_Perimeter.FCStd) · [Inspect the full layout](../sources/S1/Flush/S1_Assembly.FCStd) · [Drawing standard](drawing-standard/README.md)

![Exploded frame, flush cheek joint in plan and section through a web end](s1/flush/S1-exploded.png)

## Design decision

The owner chose the [exploded concept](drawing-standard/reference/approved-example.svg) and subsequently requested removal of the two old front notches. The concept remains unchanged as a drawing reference. This S1 trial uses the parent assembly from PR #11 at `2129619c0c96b8270f58dc1817331809411ee5eb`. The six active letters retain their original meanings. All dimensions are in mm.

| Key | Part | What to inspect |
|---|---|---|
| A / B | 06B-02 upper, 06B-01 lower | Both outside curves meet the actual front tips of J and K with no step. The rounded and angled inner shoulders, four sockets per layer and retained seats stay in place. |
| C / D | 09B-03 and 01C-02 | Both web ends sit just inside the glue edge. All eight fingers finish flush at the top and bottom. The original web geometry, wiring, pilots and C diamond stay unchanged. |
| J / K | 06D-11 and 07D-01 | Restore the front stock across each former 25 mm notch and its angled pilot. Preserve each original end angle, rear joints, dowels, wiring and former fixings. |
| E | 02D-04 | Remove the curved facing, its sheet allowance and its six dedicated fixings. E remains a retired letter. |

The fascia is a later scenic addition. Glue it to the exposed edges of both curved formers and the adjoining straight front walls. No moulded fascia, fixing holes for it or additional front wall are included. All other modules and track risers remain as in the parent. No strength claim is made.

### Shape and checks

The [generator](../scripts/flush/model.py) replaces only the outer band of each former from assembly X = 479.4. The outermost retained relief stops at approximately 478.212. Two pairs of tangent arcs join the individually measured cheek end slopes to a shallow central arc. The two inside cheek corners lie at (502.413814, 1347) and (502.413279, 1993). The crown lies at (480.5, 1670). Restoring the strip at each cheek beyond X = 469 removes the obsolete angled drill point as well as the notch.

The owner specified a small inset. **2.00 mm minimum is a trial dimension.** The central radius is derived from the nearest web corner. Native development measurements were 2.000000 at C and 2.000067 at D on each layer. The regression band of 0.001 is a geometric comparison limit. It does not set a timber machining tolerance. Changing the trial inset to 1.9 and 2.1 in scratch models and restoring 2.0 checked the parameter response.

The separate documents retain [their own SHA-256 identities](../scripts/flush/source.py). The whole-layout file opens with the complete frame visible. The door envelope remains available as a hidden clearance reference. Compare all 340 physical components against the previous 341. Four components change, 336 remain, one is removed. The checks cover 1,354 affected pairs, the four head and pilot axes, hardware access, 149 wiring openings and 23 routes. Only the two existing derailment lips intersect the door envelope, over Z = 1500.2–1500.4. LipWell intersects by 414.514 mm³ and LipWall by 453.560 mm³ in both versions. No whole-layout door clearance claim follows from S1. The test rejects a retained facing, old notch, orphan pilot, interruption of the glue edge or a web shifted towards the fascia.

## Which CAM to open

The regression artifact contains the editable FreeCAD setups. Select precisely the 16 paths and digests under `active_jobs` in **Flush.json**. Retained older setups are comparison evidence. Do not run the alternatives together.

| Folder | Jobs to use | Coverage |
|---|---|---|
| FlushCheeks | Maryport_S1_02D_Tabs.FCStd, Maryport_S1_06D_Tabs.FCStd, Maryport_S1_07D_Tabs.FCStd | 02D loses only the E allowance and its six tabs. 06D and 07D run straight across the former notch at eight levels. Preserve 37 active profiles, 163 tabs, 195 first-face bores and 18 fixture screws across three sheets. |
| FlushFormers | Maryport_06B_S1_Flush.FCStd | Eight sockets and 24 through clearances. Move four outer tab centres along sheet X. Retain all 14 outer and 12 inner tabs. |
| FlushFormers | S1_A_06B-02_Seats.FCStd, S1_B_06B-01_Seats.FCStd | Twelve T4 countersinks per former, Ø6.2 over Ø3.5. The four E seats and clearances disappear. |
| S1Finishing/Sheets | Maryport_S1_09B_Tabs.FCStd and Maryport_S1_01C_Tabs.FCStd | Unchanged C and D web blanks retain the lower fingers. |
| S1Finishing/Diamond | 09B-03-Face.FCStd and 09B-03-Edge.FCStd | Retain the existing plate joint at C. |
| S1Finishing | The six C and D face, upper and lower jobs | Retain the web ends and four Ø2 edge pilots. Use the [original setup datums](S1_FINISHING.md#datums-and-tools). |

The saved and recomputed T4 cycle numbers for A–C, A–D, B–C and B–D are respectively 12, 11, 10 and 9. Match these axes to the retained edge cycles. T4 approaches A from above and B from below. The pilot extends 14 from the shoulder including the point. Each setup requires re-registration. Keep the pause and tool-change handoffs. The two angled E pilots were previously held operations and are now absent from the active design.

The secondary setups retain the [original datums](S1_FINISHING.md#datums-and-tools). The new cheek end of A reaches local Y ≈ −2.414 because its setup uses 500 − X. B reaches local Y ≈ 502.414. Check clamp and stock clearance outside the previous nominal 500 mm span before using either setup.

FreeCAD 1.0 produced an invalid arc at a 06B holding tab in an early trial. The replacement uses split arcs with 0.017 nominal exterior finishing stock. The cheeks keep 0.035 finishing allowance. These roughing allowances require cleanup and inspection. Keep the cheek bevel as a separate finishing operation. The digital replay compares stock sections, tool motion, clearances, clamps, tabs and alternative jobs. It does not model real cutter deflection or physical removal from the sheet.

## Reproduce and review

Use a clean checkout and the [full regression procedure](ENGINEERING_CHECKS.md). The final verifier binds the models, active job index, drawing and reports to the tested commit. For a focused repeat start with that same commit's fresh S1, Sheet06B and S1Finishing evidence and its verified R14 folder. Use a separate fresh directory for the optional GUI rebuild. It uses Xvfb and isolated preferences.

~~~bash
python3 -B scripts/run_flush.py "$results" --runtime "$MARYPORT_RUNTIME" --r14 "$prior/R14"
python3 -B scripts/generate_flush.py "$rebuild" --runtime "$MARYPORT_RUNTIME"
node docs/s1/flush/draw.cjs "$results/FlushAssembly/surfaces.json" "$rebuild/S1-exploded.svg"
cmp "$rebuild/S1-exploded.svg" docs/s1/flush/S1-exploded.svg
python3 -B docs/drawing-standard/check.py docs/s1/flush/S1-exploded.svg
~~~

Fresh FCStd archives may include different timestamps. Independently compare recomputed shapes, inventories and fit. Never copy the generated files over the parent or overwrite the approved drawing reference. Review the PNG and SVG together using the [sheet checklist](drawing-standard/README.md).

**Manufacturing remains blocked.** Physical trials, adhesive and material selection, fascia bending and fit, bevel and root finishing, real workholding, tool and screw access, machine simulation and controller validation remain outstanding. Earlier project holds still apply. No cutting program is issued.
