# R14 wiring CAM

**Engineering preview only. Manufacturing remains BLOCKED.** Use the [complete regression](ENGINEERING_CHECKS.md) to produce the editable FreeCAD jobs and their checks. The pinned CAM runtime is FreeCAD 1.0.0 with OCCT 7.7.2. The assembly runtime is separate.

## Inspect the replacement sheets

Open `R14/cam/cam.json` in the regression artifact. Its `sequence` lists all 32 blanks. For each of the 17 changed blanks open the named `R14/cam/Sheet_*/Maryport_R14_*_Tabs.FCStd` file. The 15 unchanged sheets remain under `R13/profiles`. Each R14 sheet **replaces** its R13 sheet. Never run both versions. The `register` array identifies the 53 changed bores on 42 panels by assembly path, part, blank, mid-plane XYZ and sheet XY. The `jobs` array records the corresponding native operation, source and output hashes, measured diameters and stock results.

The fixture stage, screw-down stop, manual tool changes for collar pilots, web-relief stages, parks and G54 registration remain as recorded in the [R13 sequence](../scripts/r13/sequence.py). The existing through-pocket operation in each replacement sheet now carries the revised bore set. Internal FreeCAD names such as `ApprovedBores002` are inherited identifiers. The revised labels identify review geometry. All first-face bore operations precede profiling.

## Geometry and motion checks

- The [CAM register](../scripts/r14/cam.py) projects the design stations into the original rigid stock frames and checks them against the separate assembly schedule. It removes only the 12 obsolete cheek bores, adds their 12 replacements and adds 41 web or joint passages. Original unchanged bore centres retain the five-decimal precision of the locked cut plan. The complete first-face inventory rises from 708 to 749, including 525 bores on the replacement sheets.
- The four C3 apertures in 02D-10 and 02D-11 use separate Ø30.4 mm circles normal to the stock. Their mid-plane centres follow the common wiring runs. See the [C3 review](R14_CLEARANCES.md). The other 145 wiring apertures stay Ø30 mm.
- The [native worker](../scripts/r14/cam_native.py) updates the registered solids, pocket references and linked models. It reopens the jobs, checks 155 part and clone pairs, forces recomputation and compares the saved and solved motion. The other active operations must preserve their R13 motions to 0.00001 mm. The editable negative controls remove one 05B pocket and shift it by 3 mm in disposable copies.
- With a single circular edge, the pocket solver left about 0.001012 mm radially on the Ø30 test. That failed the Ø29.998 digital gauge. Each wiring reference now uses 32 analytic arcs on the exact nominal circle. The test measures concentric rings at each of eight depths using the Ø3.175 tool. Every layer must cover the centre without an island, clear the nominal diameter minus 0.002 mm, and stay inside the nominal wall. This numerical screen gives no allowance for cutter wear, runout or part registration.
- The separate saved-path replay checks all 525 first-face bores on the 17 sheets, 164 perimeters, 776 tabs, five openings and 102 screw locations. It uses the inherited seven stock layers, floor coverage of at least 98.3% and less than 0.15 mm² beyond the original 0.04 mm comparison buffer per bore operation. The analytic wiring test is independent of that area screen.

## Open holds

This stage checks the edited sheet paths and retained handoffs. It does not simulate a combined controller program or resolve the outstanding R13 fixing, finishing, workholding and material holds. No controller output was generated. Review the physical cable envelope, the C3 trial pair, registration, actual cutter diameter and structural tests before considering release.
