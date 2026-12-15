# R14 · Wiring through the whole layout

[Open the FreeCAD assembly](../sources/R14/Maryport_R14_Wiring_Review.FCStd) · [C3 and web clearances](R14_CLEARANCES.md) · [Editable CAM](R14_CAM.md) · [Reinforcement study](R14_REINFORCEMENT.md)

The owner requested a successor to R13 covering whole-layout wiring, extra Y-web passages, C3, structural clearances, CAM and regression. The R13 source at `3218a52f3be81f74b1c9a915aa347a62fcc7b49a` remains intact. R14 proposes different wiring positions on new panels. It confers no approval to revise a production baseline or to machine the parts.

Open the model in FreeCAD 1.1.4. The first view shows the assembled frames, collars and wiring. Select **R14 wiring paths** and press Space to hide all guides. Track, hardware and supports remain in the tree. The guides are Ø16 display solids. The actual openings are Ø30 apart from four Ø30.4 C3 apertures. The assembly retains the inherited solid representation. The [construction parameters](../scripts/r14/plan.py) and [rebuild](../scripts/r14/geometry.py) reproduce it from R13.

![R14 wiring plan with both doorway ends at the top](R14_WIRING.png)

## Reading the plan

All dimensions are assembly millimetres at Z 1400. Each row describes a route option. Where guides share a junction they show possible connections. The model does not size a bundle or reserve separate capacity for simultaneous full-diameter cables.

| Colour | Route | Design decision |
| --- | --- | --- |
| Orange and green | Outer and inner | Connect the S6 and C4 doorway bays through all 11 paired joints. Retain the 10 mm C4 offset and stop before the doorway. |
| Violet panels | A/B joints | C1 and C2 follow the local web axes at X 170 and approximately 333.128. Both sides move together. C3 uses separate panel-normal openings at Y 170 and 280. |
| Red | Cross-passages | One per module. C1A and C2A cross two longitudinal webs each. Leave the short C3A stub and the web past the C4 stop intact. |
| Blue | West auxiliary | X 287.5 passes ten Y webs and eight joint panels. Connect both ends to the inner run at Y 280 and 3060. |
| Blue | East auxiliary | X 2640 crosses nine Y webs. Return to X 2580 at the C3, S4, S5 and C4 boundaries to avoid six dowel positions. Terminate both lines in the open C4 bay. |

The original NW mating pair matched internally, but its wiring centres missed the web lines by 14.00 and 99.14 mm. C2 missed by 14.00 and 146.12 mm. Keep the original two holes in Web006 and add the third west opening. Reuse neither the old cheek drilling patterns nor already drilled panels. Some revised and original holes overlap. The two R13 U-shaped clearances remain in the solids. The shifted route no longer needs them for passage. Any future removal needs a separate profile review.

## Acceptance and evidence

Use the [complete regression](ENGINEERING_CHECKS.md). The workflow retains the R12 and R13 tests and adds the [R14 register](../requirements/feature_acceptance.json). Inspect the following files in its artifact.

| Record under R14 | Check |
| --- | --- |
| `assembly.json`, `ports.json`, `wiring.csv` | Reopen and recompute the saved model, compare an independent rebuild, and match 149 bores on 46 webs and 22 joint panels. Retain two intentionally unbored webs. Check all 338 physical items. |
| `clearance.json`, `faults.json` | Check every segment with a Ø29.998 probe and internal turns with spheres. Require full Ø30 through C3. Detect the old obstructions and test each of the 53 changes missing, intact and shifted 3 mm. |
| `contacts.json`, `sections.json` | Compare 13,293 physical pairs involving the 42 changed parts. Measure all 33 new web openings at full stock width. Check the removed rectangle and centroid shift against the original sections. |
| `cam/cam.json`, `breps/` | Map every measured centre to one saved pocket. Check each depth, changed stock solids and clones, fixture handoffs, 17 replacement jobs and the complete 32-blank sequence. |
| `verified.json`, parent `verification.json` | Validate report hashes, saved jobs, candidate identity, toolchain, tested commit and integration base. |

The independent stock register fixes the panel mid-planes. The original 96 retained centres match the R12 five-decimal sheet coordinates exactly after rounding. New projections use a 0.000001 mm comparison. The saved cutter sweep must cover the required diameter after accounting for the full unrounded centre offset and C3 skew. These are numerical comparisons only.

The contact check found eight inherited positive volumes below 0.00068 mm³. None increased. The comparison threshold is 0.00001 mm³ per pairing or probe intersection. The ligament regression floors of 10.91 mm for C3 and 14.36 mm elsewhere on the new bores guard the proposed locations against loss of material. They give no structural rating.

**BLOCKED** for production. Resolve the [inherited holds](R13_CORRECTIVE_REVIEW.md), engineering baseline, hardware, loads, stock variation and the actual machining allowance. **NOT RUN** for loaded deflection, cable bends, connector access, repeated transport or physical trials. No reinforcing plates were added. The [crossing review](R14_REINFORCEMENT.md) identifies an S1 specimen for comparison.
