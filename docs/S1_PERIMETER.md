# S1 curved perimeter

[Open S1 in FreeCAD](../sources/S1/S1_Perimeter.FCStd) · [Open the complete trial assembly](../sources/S1/S1_Assembly.FCStd) · [Compare eight views offline](s1/Review.html)

One continuous upper strip and one lower strip carry the curved facing. At two web ends the strips widen inward, preserving the facing curve. Both webs stop 2 mm short of their old ends. The rounded and angled shoulders each take two flush fingers with a countersunk fixing between them.

![The trial shows the rounded shoulder on the left and the angled shoulder on the right.](s1/Both.png)

The rounded shoulder at 09B-03 uses two tangent arcs on each side. At 01C-02 the straight diagonals meet the strip through 4 mm radii. The angled version uses less length along the strip. Both keep the outer finger in its original position. Hide the upper former in FreeCAD to see [the web ends](s1/Open.png). The ten-part file opens on S1. The full file starts with the remaining modules hidden.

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
| MP-CAM-002 | All slots require coverage. | The historical negative case remains. Independent idealised wall probes reject absent, displaced and shallow paths. These probes cannot establish a finished slot on their own. |

### Assembly comparison

The trial changes four of 341 physical parts. The other 337 match R15. The comparison covers 1,358 affected pairs, with 65 requiring exact intersections in the initial study. No new overlaps were found. The inherited facing overlaps of about 0.004864 mm³ each remain unchanged within 0.00001 mm³. The measured minimum web gaps to the facing are 1.999599 and 1.999609 mm. Existing screw and driver checks cover 398 positions. The four new axes have Ø8 × 45 mm clear driver approaches. No physical fastener selection is implied.

### Replay

Follow the [regression procedure](ENGINEERING_CHECKS.md) for the pinned runtimes and exact-commit workflow. For an isolated check from a clean checkout with the pinned assembly runtime in MARYPORT_RUNTIME, run the following commands.

```bash
run=$(mktemp -d)
python3 -B scripts/run_s1.py "$run/S1" --runtime "$MARYPORT_RUNTIME"
python3 -B scripts/s1/sockets.py > "$run/06B-R12.json"
```

The native check opens the committed documents, rebuilds from R15 and verifies the four changed shapes. The full workflow also compares the fresh R13 replay. It binds S1/Saved.json, Joints.json, Assembly.json, Historical06B.json and both models to the tested commit. Use the optional `--generate` flag with a fresh output path to rebuild both documents and eight views using Xvfb, xauth and software GL. Run the GUI worker through the launcher only.

**Manufacturing remains BLOCKED.** No CAM changes form part of this study. The S1 trial needs eight slot cuts in total, revised profiles, four countersunk fixings, four edge pilots and checks for nesting, holding tabs, setups, tool changes, simulation and physical fit. These steps are NOT RUN for the proposed geometry. Strength analysis is outside this study.
