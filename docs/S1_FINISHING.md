# S1 · Former seats and matching web ends

[Part key and exploded views](S1_PERIMETER.md#s1-exploded-view) · [Assembly trial](../sources/S1/S1_Assembly.FCStd) · [Eight-slot former sheet](../sources/S1/CAM/Maryport_06B_S1_8.FCStd)

**Engineering review only. Manufacturing is blocked.** The S1 frame at ae9030f already has the four matching screw pairs. The work here transfers the geometry into editable CAM for just A, B, C and D. No change to the frame, other modules, track risers or original CAM archives. Dimensions below are in mm.

## Joint register

| Joint | Shoulder | Former and cycle | Web and edge | Assembly X, Y | Head entry Z | Pilot entry Z | Tip Z |
|---|---|---|---|---|---:|---:|---:|
| A–C | Rounded | A 06B-02 · 3 | C 09B-03 upper | 451.596596, 1558.333333 | 1450 | 1438 | 1424 |
| A–D | Angled | A 06B-02 · 4 | D 01C-02 upper | 451.596528, 1781.666667 | 1450 | 1438 | 1424 |
| B–C | Rounded | B 06B-01 · 11 | C 09B-03 lower | 451.596596, 1558.333333 | 1350 | 1362 | 1376 |
| B–D | Angled | B 06B-01 · 10 | D 01C-02 lower | 451.596528, 1781.666667 | 1350 | 1362 | 1376 |

All four fixings are halfway between the finger centres. A and B retain twelve earlier head positions each. They have fourteen countersinks apiece, including the four new pairs above. Four original positions on A are staggered by 6 relative to B. The two grid stations also have slightly different X values. Registration uses the original axes individually.

## Find the CAM

The regression artifact contains the following editable FreeCAD jobs under S1Finishing. Each file represents a separate nominal setup. The order below describes dependencies. It is not a controller program.

| Part | Input and sequence | Result |
|---|---|---|
| A | S1 eight-slot 06B sheet, released former, then S1_A_06B-02_Seats.FCStd | Top face presented to T4. |
| B | Same sheet, released former turned over, then S1_B_06B-01_Seats.FCStd | Underside presented to T4. |
| C | Sheets/Maryport_S1_09B_Tabs.FCStd, then Diamond/09B-03-Face.FCStd and Diamond/09B-03-Edge.FCStd | Revised nominal web with its original R15 diamond seats and pilots. |
| C | S1_C_09B-03_Face.FCStd, then the matching Upper and Lower files | T1 web end followed by two separate T2 registrations. |
| D | Sheets/Maryport_S1_01C_Tabs.FCStd, then S1_D_01C-02_Face.FCStd and its matching Upper and Lower files | Same end treatment at D's own station. |

### Why C and D need fresh blanks

The old sheet contour cut into the lower inner finger by about 4.16, leaving each web roughly 599 mm³ short. The replacement 09B and 01C jobs omit that old rebate at all eight depths. They supersede the corresponding R14 sheets in this trial. The nine-sheet nest, original part locations, through paths, 70 tab positions, 12 fixture positions and 73 bore targets remain. Other parts on the two sheets stay fixed. The retained setup sequences in Sheets/rough.json include the screw-down pause, 01C collar-tool changes and the R13 half-lap stages. C's two replacement diamond jobs use the revised blank. Never combine the old and new alternatives.

The nominal handoff assumes released, cleaned and inspected parts with the pre-existing non-profile features complete. It is not an end-to-end simulation of blank release. The inherited square roots at the outer fingers need finishing and inspection where a round cutter leaves material. The separate rear-edge fixing of each web at Z1426.75 stays in the model and remains outside the four perimeter pairs. Its existing machining hold remains.

### Datums and tools

Each supplemental job has its own G54, input solid, target, linked clone, tool and manual start. At the end of each setup a retract to Z18 and park at X0 Y−25 precede M5 and M0. Reorientation, tool selection and fresh registration are mandatory between independent setups. No feeds, spindle speeds or postprocessor are supplied for these secondary operations.

* **A and B** use T4 with an Ø8 major diameter, Ø2 flat and 90° included angle. Local (X,Y,Z) is (Y−1335,500−X,Z−1450) for A and (Y−1335,X,1350−Z) for B, in assembly coordinates. The 06B job has already formed Ø3.5 through clearances. The T4 tip reaches −2.10. The resulting Ø6.2 mouth tapers to the through bore 1.35 below the exposed surface.
* **C and D broad face** uses (X,Z−1350,centre Y−6−Y). The face datum puts the broad surface at zero and the opposite face at −12. T1 is a Ø3.175 flat end mill. Eight 1.5-deep layers clear the four bays and eight R1.5875 root reliefs per web. The end trim sets the tip back 2. All depth entries start outside the web.
* **C and D edges** use (X,Y−centre Y,Z−1450) for the top and (X,centre Y−Y,1350−Z) for the bottom. The fingers define Z0. The web shoulder is 12 below them. The Ø2 T2 drill reaches Z−26 for a 14-deep pilot including the 118° point. The upper job starts with both pilots uncut. The lower job includes the completed upper hole. Nominal material beside a pilot measures 5 to each broad face and 9.825 to the nearest root relief along X.

## Evidence and limitations

The [replay](../scripts/run_s1_finishing.py) follows the assembly and 06B checks in the [regression workflow](ENGINEERING_CHECKS.md). For an isolated repeat, use a fresh results directory containing the exact-commit S1 and Sheet06B outputs and a verified R14 directory beside its R13 inputs.

~~~bash
python3 -B scripts/run_s1_finishing.py "$results" --runtime "$MARYPORT_RUNTIME" --r14 "$prior/R14"
~~~

Inspect S1Finishing/verified.json for the commit, input hashes, file list and independently reconstructed seat and pilot axes. A.json through D.json include the matched operations, saved and recomputed motion signatures, tool identities, removal volumes, comparison bounds and rejected faults. The full run binds the reports into the root verification.json.

The sheet replay checks unchanged motions, model and clone pairs, bore coverage, wiring gauges, fixtures and retention at seven stock sections. Secondary verification compares the complete nominal solids and cutter envelopes. Exact solid differences must remain below 0.0001 mm³. FreeCAD stores path words to six decimal places. The replay measures rounding separately, bounds swept differences from the actual shifts and checks the saved volume. Nearly coincident seat surfaces use a 0.000001 mm Boolean tolerance with the displacement bound included in the volume limit. The web end report records the independent bound on accumulated displacement of the long profile walls. These are numerical checks only.

**Still open.** Verify actual plywood, tool diameter, cutting length, registration, workholding, release and tab cleanup, cutter and holder access, rear-edge operations, screw fit and splitting. T1 reaches the nominal far face with zero breakthrough allowance. The edge setup requires clearance to reach the recessed shoulders. Controller handoffs, full machine simulation and physical trials remain unverified. All inherited project release holds remain in force.
