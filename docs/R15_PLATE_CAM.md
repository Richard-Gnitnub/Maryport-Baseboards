# R15 internal gusset plate CAM

**Manufacturing BLOCKED.** Open `R15/plate/Maryport_R15_Gussets.FCStd` in the complete [regression artifact](ENGINEERING_CHECKS.md). The editable FreeCAD job contains all three plates. The accompanying `plate.json` identifies the assembly sources, arm stations, operation sequence, native comparisons, stock sections and rejected controls.

## Proposed blank and orientation

Use the preview to review a separate **600 × 240 × 6 mm** offcut. This proposal leaves the existing nine-sheet schedule and lip offcut intact. The exposed underside of each plate faces up. The registration rotates each assembly solid 180° about X. Assembly north points towards decreasing sheet Y. G54 is at the lower left, top Z0, bottom Z−6. All dimensions are in millimetres.

| Plate | Centre X | Centre Y | Four Ø3.5 clearance centres |
|---|---:|---:|---|
| S1 | 110 | 120 | (66, 120), (154, 120), (110, 76), (110, 164) |
| C2A | 300 | 120 | (256, 120), (344, 120), (300, 76), (300, 164) |
| C3B | 490 | 120 | (446, 120), (534, 120), (490, 76), (490, 164) |

The uncut diamond has a 160 mm diagonal. The continuous centre cross uses two intersecting 64.30 × 12.30 rectangles. Each of the four 12.30-wide outer notches starts 55.85 from the centre. Two R1.5875 corner reliefs at each closed end keep the rectangle clear. The cutter centre reaches radius 85 in the waste beyond each tip. This clears the complete compensated corner before profiling.

## Review sequence

| Native stage | Proposed operation and verification |
|---|---|
| Fixture | T3 Ø3.5 drill, 118° point. Six provisional clearance holes at X12, 300 and 588 on Y12 and 228. Initial restraint requires separate qualification. |
| SecureBlank | Retract to Z10, park X130 Y5, stop spindle and pause for screw-down and registration checks. |
| Through | T3 drills all 12 clearances. Both drilling stages use tip Z−7.06. The shoulder projects about 0.00849 past nominal stock. The point extends 1.06 into the sacrificial layer. |
| ChangeToSeat | Same park and mandatory stop for manual T3 to T4 change and Z check. |
| Seats | T4 90° countersink, Ø8 major diameter and Ø2 flat tip. Tip Z−2.10 yields a Ø6.2 mouth and 1.35 depth to the Ø3.5 bore. The local tool sketch removes FreeCAD’s generic 1 µm radial offset for pointed tools. |
| ChangeToMill | Same park and mandatory stop for manual T4 to T1 change and Z check. |
| Slots | T1 Ø3.175 flat cutter. Open zigzag passes clear the interiors before finishing the reliefs and rails. All crosses and notches precede outlines. |
| Profiles | T1 cuts the three outlines. Each plate retains four nominal 6 × 1.5 bridges. A 9.175 lift span allows for the cutter diameter. |
| FinishPark | Retract, park and stop spindle. Inspection and manual bridge removal remain outstanding. |

The cutting and parking paths are native drilling and custom FreeCAD operations. The saved M6 command and the command after recomputation must each select the linked tool. Tool changes require operator intervention. No postprocessor, feeds, spindle speeds or controller files are supplied.

## Verification and limits

- The [native worker](../scripts/r15/plate_native.py) independently constructs a solid from the engagement geometry, verifies the three transformed BReps, then reopens the saved document in FreeCAD 1.0.0 with OCCT 7.7.2. Each plate and its linked CAM clone must differ by less than 0.0001 mm³ before and after forced recomputation. The archived, reopened and recomputed motion signatures must agree.
- The [stock replay](../scripts/r15/plate_stock.py) checks the drill point and shoulder, countersink overlap, and Ø3.175 mill sweeps at Z−1.5, −3, −4.5 and −6. The seat adds approximately 12.596216 mm³ of removal per clearance. Each section requires less than 0.0001 mm² of missing or excess slot area. The 246 individual through-slot strokes must retain connected stock. After profiling, the three upper sections each have three plate regions and surrounding waste. The bottom section remains one piece through all 12 bridges.
- The nominal Ø8 fixture-head envelopes project 3 above the surface. The minimum projected cutter clearance in this layout is 17.4125 mm. This checks the nominal cutting tools and fixture positions only.
- Disposable native edits remove a bore, shift a seat, change seat depth, omit a stop, displace a park, omit a slot pass, sever bridges and displace a clone. [Unit tests](../tests/test_r15_plate.py) independently cover underside registration, cycles, handoffs, end reach and bridge widths.

The offcut, initial restraint, fixings, spoilboard, actual tool shapes, runout, holder clearance, tool-change access, controller pause behaviour, material thickness, bridge strength and assembled load performance require physical review. Digital clearance does not authorise cutting.
