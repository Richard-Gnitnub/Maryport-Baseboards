# Maryport R13 corrective review

Open the [complete FreeCAD assembly](../sources/R13/Maryport_R13_Corrective_Review.FCStd) in FreeCAD 1.1.4. R13 is a proposal for owner review. **Manufacturing remains BLOCKED.** R12 remains intact at `091622e4febfaab5fce6092aef85879262efe652`.

| Native source | SHA-256 |
| --- | --- |
| [R12 closed assembly](../sources/R12/assembly-review/Maryport_R12_Closed_Perimeters_Review.FCStd) | `593ba4d089bff68d4e2089e32c42f0684438df5babfc6bff0be9489e1b7492ca` |
| R13 review assembly | `2f8ab3053abcf559c66b1fdd3eadde39554abf76a72d05a8747f3c66a1f14283` |

The [construction script](../scripts/r13/assembly.py) applies changes to a disposable copy of the retained assembly. It regenerates native geometry, closes and reopens it, forces recomputation, and compares the result with the submitted model. The comparison covers all 351 Part features by role and BRep digest and checks the remaining group and object inventory. The GUI file also carries colours and visibility settings. The inherited geometry uses stored solids. The historical parametric master is still missing.

## Inspect by feature

| Selection in FreeCAD | Change under review | Independent measurement |
| --- | --- | --- |
| Teal grid, including two violet C1 webs | [180 local Ø3.175 reliefs](R13_WEB_RELIEFS.md) on 46 webs | 45 crossing pairs and 360 historical points. The new jobs must cut the reliefs before profiling. |
| Violet C1 webs 02D-03 and 07D-05 | Open a 32 mm wide U-shaped clearance in each end with R16 nose centred 25 mm behind the cheek | Pass a Ø29.998 mm gauge along the original Ø30 axis at X 432.269664, Z 1400 through both cheeks and 25 mm beyond both exits. This checks local passage only. |
| Blue formed skins 09D-02 and 02D-02 | Extend six Ø2 pilot walls to clear the curved surface | Sweep Ø1.998 from 0.4 mm before to 0.4 mm past each of 126 entries. Recheck original walls and tips with the fixing manifest. These two allowance blanks still need formed-part setups. |
| Seven orange risers | Move two supports and locally relieve five feet as detailed below | Intersect all 214 bearing faces with the opposing surfaces. Check 22 leg tops and 14 supported beds. |
| Bronze group `R13BearingMounts` | [Eight provisional bonded M5 studs](R13_MOUNTS.md) with front nuts | Check rear clearance, nut and socket envelopes and sampled withdrawal. The bond, retention loads and 2.459871 mm header ligament need engineering review. |
| 32 blank jobs in `R13/profiles` | [Revised roughing](R13_PROFILES.md) for 25 historical intrusion cases plus seven changed outlines | Replay 50 material witnesses, all 255 aligned solids, 510 near-face sections, saved and regenerated paths, stock, tabs, openings and fixtures. |

## Riser geometry and assembly order

The features retain the 1450 mm frame top, 1488 mm bed underside and 1500 mm rail support plane. All dimensions below are proposals for review.

- 03B-05 moves −6 mm in X and +13 mm in Y. 01A-03 moves 8 mm along the riser and −13 mm transverse in its rotated frame. The blanks are unchanged. The C2 pair must remain separate. An early trial moving both onto the same support produced 57,905 mm³ of interference.
- 03D-08, 07B-16, 05D-08, 03B-04 and 09C-07 receive eight shallow transverse reliefs in total. The R1.5875 arcs rise 0.1025 mm above the original foot over local gaps. 03B-04 additionally has a Ø7 × 0.5 mm underside pocket over the Ø6.2 screw seat. This pocket requires edge finishing.
- The contact test reuses the historical 0.08 mm² geometric comparison at each plane. It also rejects an area below 94.5% of the original footprint. This additional check limits the amount of material that can be removed to achieve contact. The smallest remaining nominal land is 94.84% on 07B-16. Material removed to define bearing lands reduces total area. Review the revised bearing areas, support spacing, achievable relief depth and structural loading before acceptance.
- Fasten each of the 12 bare module frames separately, including upper and lower former fixings, before fitting adjacent modules, legs, hardware, risers or raised beds. The report maps each of 386 joint IDs to its module and installed obstructions. It tests an Ø8 × 45 mm driver envelope in the local frame. Installing late must reproduce all 36 original obstructions. Service access can require dismantling. The driver diameter is a diagnostic assumption. Collar installation and real tool geometry require separate validation.

## Replay and release holds

Follow [the regression procedure](ENGINEERING_CHECKS.md). The standard run executes both revisions. The R13 folder in the run artifact contains the complete model, the 32 sheet documents, 16 relief previews, 51 revised and 46 pre-relief BReps, and reports. The separate R12 trials, nine collar previews and manual tool changes remain mandatory. No R13 machine program is produced.

- `verification.json` at the artifact root records the tested Git commit and base, tool versions and evidence digests. `R13/verified.json` records the native and CAM inputs for this revision. A pass applies only to the named digital checks.
- `R13/sequence.json` links all blank stages, tool changes and 1,276 fixing cuts to their evidence. Retain the supervised screw-down pause, change to Ø2 where specified, restore Ø3.175 and preserve XY, reset tool Z and wait for operator restart at each tool change. Relief jobs also require a stop at the recorded park. This is a proposed order for review. Controller behaviour has not been verified.
- Of 1,276 cuts, 350 have first-face plan coverage and 42 have collar previews. **884 remain blocked**, including 60 reverse, 18 formed and six local-datum collar pilots. The additionally proposed riser pocket is outside this original inventory. `R13/interfaces.json` records driver access and both riser faces. `R13/corrections.json` records damage controls, measured retention and finishing checks.
- Resolve the [05B-01 internal opening and seven stepped stock cases](R13_FINISHING.md), five remaining exterior recesses and other secondary faces. Check real stock, fixtures, cutter geometry, tool changes, postprocessor and controller. Hardware, adhesive qualification and physical trials remain outstanding. No new physical tolerance, rated load or manufacturing release is inferred.
