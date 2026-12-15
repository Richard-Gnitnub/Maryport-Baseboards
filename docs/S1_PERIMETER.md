# S1 curved perimeter

[Open S1 in FreeCAD](../sources/S1/S1_Perimeter.FCStd) · [Open the complete trial assembly](../sources/S1/S1_Assembly.FCStd) · [Compare eight views offline](s1/Review.html)

One continuous upper strip and one lower strip carry the curved facing. At two web ends the strips widen inward, preserving the facing curve. Both webs stop 2 mm short of their old ends. The rounded and angled shoulders each take two flush fingers with a countersunk fixing between them.

![The trial shows the rounded shoulder on the left and the angled shoulder on the right.](s1/Both.png)

The rounded shoulder at 09B-03 uses two tangent arcs on each side. At 01C-02 the straight diagonals meet the strip through 4 mm radii. The angled version uses less length along the strip. Both keep the outer finger in its original position. Hide the upper former in FreeCAD to see [the web ends](s1/Open.png). The ten-part file opens on S1. The full file starts with the remaining modules hidden.

## S1 exploded view

![Ten S1 components, separated and labelled in FreeCAD.](s1/S1-assembly.png)

| Mark | Part | Role |
|---|---|---|
| A, B | Upper former 06B-02 and lower former 06B-01 | Carry the curved facing and locate the web ends. |
| C, D | Y webs 09B-03 and 01C-02 | Meet the rounded and angled shoulders respectively. |
| E | Curved facing | Follows the outside edges of A and B. A small gap separates it from both web tips. |
| F, G | X web 03D-04 and diamond plate | The plate reinforces the crossing of C and F. |
| H | Rear wall panel 03D-03 | Straight back edge of the module. |
| J, K | Mating cheeks 06D-11 and 07D-01 | Join S1 to C1 and C2 respectively. |

![A and B pulled away from webs C and D. Close-up of the A–C joint.](s1/S1-joints.png)

A **finger** is the projecting part of the web. A **slot** is its matching opening in the former. The **shoulder** is the locally widened area of the former. The **outer** slot is nearest the curved facing. The **inner** slot is 40 mm further into the frame. The round clearance bore passes through the former. Its countersink seats the screw head. The smaller pilot enters the web edge. Colours identify features. The views separate the parts for discussion and do not prescribe an assembly sequence.

## Corrected 06B jobs

[See the matching A–D setups and joint register](S1_FINISHING.md). The two former countersink jobs and the two web machining sequences apply only to the S1 widened design.

| Alternative FreeCAD jobs | Finger slots | Through bores | Contours |
|---|---:|---:|---|
| [S1 widened formers](../sources/S1/CAM/Maryport_06B_S1_8.FCStd) | 8 | 28 | Revised inner edges around the four shoulders. |
| [Original single fingers](../sources/S1/CAM/Maryport_06B_Original_4.FCStd) | 4 | 24 | Original profiles and tab positions retained. |

These files describe alternative designs of the same blank. The widened S1 version goes with the double-finger frame above. The original version repairs the historical omission independently. Never combine the two job sequences.

![S1 cutter sweep across four shoulders with eight finger slots.](s1/S1-06B-Cuts.png)

Both preserve the separate fixture stage, six screw positions, original park and manual handoff. Stage 2 places the new native Custom operations after through bores and before either inner or outside profile. Each slot has a separate web and position label. The 3.175 mm T1 cutter clears seven lanes and the walls, then enters each corner relief vertically. This repeats at eight levels, 1.5 mm apart, down to the nominal 12 mm stock floor. The same tool serves these operations. The files have no configured postprocessor.

Three of the twelve inner holding tabs would lie inside the widened shoulders. S1 relocates one on B and two on A, retaining six on each former and the original 8 × 2 mm specification. Outside tabs stay fixed. The centre profiles use 0.015 mm extra offset towards waste to keep the curve approximation clear of the shoulder. The original check still limits wall deviation to 0.065 mm.

The saved and recomputed slot operations are checked against the three registered DXF sections and analytic relief geometry. Each depth is checked independently, including the centre, four wall positions, four corner reliefs, remaining islands and overcuts. The 140-edge DXF approximates circular corners. The checker reports both missing and extra areas against those facets and enforces a 0.003 mm drawing envelope. This is a numerical comparison for the review, not an approved fit tolerance. The nominal analytic area limit is 0.0001 mm² per section. The seven-layer blank replay separately checks stock, holding tabs, retained waste, fixtures and park. Checks on through bores retain the original minimum of 98.3% floor coverage.

## Why the old 06B paths fail

In the original arrangement, each of the two webs has one finger at the top and one underneath. That requires two slots in the upper former and two in the lower. This FreeCAD view separates the R15 parts by 68 mm on each side for clarity. The facing and other parts are hidden.

![The original upper and lower formers have four red slots for the teal fingers.](s1/Original-joints.png)

The drawing on the left shows one required slot, including relief at each corner. On the right, green bands show the registered cutter sweep at mid-thickness. Both edge cuts miss the entire red area. The web finger would meet solid plywood.

![Drawing versus saved cutter sweep at the upper end of 09B-03.](s1/06B-slot.png)

![All four original slot locations on the two curved strips.](s1/06B-all.png)

The section views use the original DXF middle loops translated to sheet coordinates. The paths come from the active fixture and part operations in the [retained 06B job](../sources/R12/nine-sheet-holding-tabs/files/Sheet_06/Maryport_R12_06B_Tabs.FCStd). The strips are rotated together for viewing. The plotted width includes the full 3.175 mm cutter diameter. These are saved-path overlays, with no stock simulation.

| Original slot | Upper 06B-02 | Lower 06B-01 |
|---|---:|---:|
| 09B-03, distance from slot centre to closest swept edge | 10.1181 mm | 10.1181 mm |
| 01C-02, distance from slot centre to closest swept edge | 10.1167 mm | 10.1167 mm |

Every required slot fits inside a 9.357 mm radius, including the corner reliefs. The nearest cutter sweep lies outside that entire envelope. The [audit](../scripts/s1/sockets.py) checks all three DXF sections and four depths, including the surface and 11.95 mm below it. All 24 through-bore centres are reached. The 24 countersinks remain separate. R12 and the R13 replay share the same active operation paths. The regression passes when it detects the known historical failure. **Slot coverage in those jobs remains FAIL.**

## Trial dimensions and checks

The [R15 master](../sources/R15/Maryport_R15_Internal_Gussets.FCStd) at base 301c0f1 is unchanged. The photos guided the shoulder shapes. Dimensions below are proposed values for the S1 trial. No broader rollout or extra diamonds are included. Track risers remain unchanged for later design.

| Requirement | Design | Acceptance |
|---|---|---|
| MP-GEO-001 | Keep the continuous outside curve. The upper and lower formers are 12 mm thick and widen from about 24 and 48 mm respectively to 70.22 mm at each web. | Reopen both documents, compare widths, check tangency and valid single solids. Retain facing geometry and the two existing former contacts. |
| MP-GEO-002 | Eight flush 12 mm fingers in 12.2 mm slots. The added fingers sit 40 mm inboard. Set back both web tips 2 mm. | Check all eight volumes, reliefs and positions. Reject the missing joint and a restored tip. Verify the original S1 diamond, its four fixings and its insertion space. |
| MP-GEO-003 | Four Ø3.5 mm bores with Ø6.2 mm 90° countersinks. Ø2 mm web pilots extend 14 mm including the tip. | Verify centres and depths, reject missing or shifted pilots, check access and retain 149 wiring openings and 23 routes. |
| MP-CAM-002 | All slots require coverage. | The historical negative case remains. Independent stock checks on both repaired jobs reject missing, shifted and shallow cuts, uncut islands and gouges. |

### Assembly comparison

The trial changes four of 341 physical parts. The other 337 match R15. The comparison covers 1,358 affected pairs, with 65 requiring exact intersections in the initial study. No new overlaps were found. The inherited facing overlaps of about 0.004864 mm³ each remain unchanged within 0.00001 mm³. The measured minimum web gaps to the facing are 1.999599 and 1.999609 mm. Existing screw and driver checks cover 398 positions. The four new axes have Ø8 × 45 mm clear driver approaches. No physical fastener selection is implied.

### Replay

Follow the [regression procedure](ENGINEERING_CHECKS.md) for the pinned runtimes and exact-commit workflow. For an isolated check from a clean checkout with the pinned assembly runtime in MARYPORT_RUNTIME, run the following commands.

```bash
run=$(mktemp -d)
python3 -B scripts/run_s1.py "$run/S1" --runtime "$MARYPORT_RUNTIME"
python3 -B scripts/s1/sockets.py > "$run/06B-R12.json"
FREECAD_CMD=/path/to/freecadcmd python3 -B scripts/run_s1_cam.py "$run/Sheet06B" --runtime "$MARYPORT_RUNTIME"
```

The native check opens the committed documents, rebuilds from R15 and verifies the four changed shapes. The full workflow also compares the fresh R13 replay. It binds S1/Saved.json, Joints.json, Assembly.json, Historical06B.json and both models to the tested commit. Use the optional `--generate` flag with a fresh output path to rebuild both documents and eight views using Xvfb, xauth and software GL. Run the GUI worker through the launcher only.

The [06B replay](../scripts/run_s1_cam.py) uses the separate FreeCAD 1.0.0 CAM runtime. It rebuilds both jobs from locked inputs and checks the saved documents and regenerated copies. The two slot inventories are independent. Results under Sheet06B include verified.json and one report for each variant. See the reports for the archive hashes, saved and solved motions, cross-sections, local scrap, through bores and stock retention.

**Manufacturing remains BLOCKED.** The [S1 finishing replay](S1_FINISHING.md) checks the separate head seats, replacement web blanks, end cuts and pilot operations. The physical setups, finishing, controller handoffs and full machine simulation remain open. No postprocessed cutting files are supplied.
