# R13 finishing holds

**Manufacturing remains BLOCKED.** [The check](../scripts/r13/finishing.py) produces a reference wire and a finishing schedule. Both use millimetres in each sawn blank's lower-left coordinate system. Neither output authorises a cut or changes a CAM job.

[MP-CAM-002](../requirements/requirements.json) requires unresolved setups to stay blocked until the machining evidence exists. The comparison source is R12 commit `091622e4febfaab5fce6092aef85879262efe652`.

## 05B-01 narrow through opening

The [cut index](../sources/R12/nine-sheet-holding-tabs/files/Maryport_R12_Tabbed_Cut_Index.csv) designates this feature on `C3RaisedTrackBed01` as a reference. The sawn blank is 05B. Open `05B-01_reference_only.brp` as a wire in FreeCAD. Its Z plane is 0 mm. The wire follows the exact native middle section translated along Z. There is no tool radius offset.

| Measurement | Value |
| --- | --- |
| X limits | 280.970932 to 322.619836 mm |
| Y limits | 471.598271 to 870.708425 mm |
| Area | 304.372549 mm² |
| Perimeter | 808.551742 mm |
| Maximum horizontal span | 1.139885 mm |

The verifier reloads the exported BRep and matches all 65 line segments against native sections at Z −0.6, −6 and −11.4 mm and the saved CAM reference `CheckOpening05B_01` at Z −12 mm. It also rejects a copy shifted 0.1 mm along X. For a polygon, the widest horizontal span occurs at a vertex height. The span bounds the diameter of any contained circle. The Ø3.175 mm preview cutter therefore cannot enter the opening. The owner must resolve the feature and finishing method before release.

## Stepped stock and collar pilots

The [alignment record](../sources/R12/nine-sheet-holding-tabs/files/Approved_Features/Feature_Source_Alignment.json) identifies seven 12.04 mm envelopes on nominal 12 mm stock. The check measures the two largest parallel face areas and the isolated end planes on the native BReps.

| Parts | Main faces Z, mm | Isolated projection Z, mm |
| --- | --- | --- |
| 06D-02, 07D-14, 08C-13 | −12.04 and −0.04 | 0 |
| 01D-03, 05B-02, 07A-09, 08C-09 | −12 and 0 | −12.04 |

`finishing_holds.json` records these seven holds and the six affected entries from the [fixing schedule](../sources/R12/nine-sheet-holding-tabs/files/Approved_Features/FixingScheduleCoverage.json). Each Ø2 mm pilot points along −Z. The native cone ends at Z −9.04 mm, 9 mm below the **local** entry face at −0.04 mm.

| Part and joint | Wing stations, mm | Blank XY in station order, mm |
| --- | --- | --- |
| 06D-02, Frame_C2Leg01 wing 1 | 14, 32, 50 | (200.03, 93.009844), (182.03, 93.009844), (164.03, 93.009844) |
| 08C-13, Frame_C3Leg01 wing 2 | 14, 32, 50 | (93.01, 926.878), (93.01, 944.878), (93.01, 962.878) |

The verifier checks the rigid transformation of each entry, its cylinder and its 118° tip. With a reopened assembly supplied, the check also compares all eight transformed candidate panels with the locked BReps by two-way solid subtraction. A reference-only run reports zero candidate panels checked. The 0.00001 mm comparison threshold applies to numerical geometry only. [Permanent tests](../tests/test_r13_finishing.py) reject missing holds, shifted coordinates and corrupt reference details.

These six pilots stay outside the 42 preview cycles. They are separate from the six formed entrances on 09D-02 and 02D-02. Toolpaths, simulation, measured stock, workholding, setup datums and physical trials for the held work remain unresolved.
