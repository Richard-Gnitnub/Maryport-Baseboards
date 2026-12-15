# R14 · Reinforcing stars at grid crossings

**Recommendation.** Leave stars out of the R14 parts and CAM. If a frame racks during handling, trial a removable underside gusset at a fixed crossing within that module. Start with a full-size S1 specimen. Both plate sizes clear the underside at 03D-04 × 09B-03 and 03D-04 × 01C-02. Both foul track supports above these crossings. S1 is a useful test because its new western holes leave just 14.365 mm to the [half-lap reliefs](R14_CLEARANCES.md#remaining-timber).

The photograph suggests a diamond plate with an arm along each web. Its scale, material, joints and fixings are unknown. A plate fixed to both webs could resist relative rotation at a loose half-lap. The amount of restraint depends on joint slip and load transfer through the attachments. A local plate does not put back material removed by wiring holes between crossings. No stiffness allowance has been credited for it.

## What fits

FreeCAD checked 45 half-laps on both faces with two assumed 6 mm thick plates. All dimensions below are in millimetres. Span means tip to tip along either web. The two layouts vary both the plate size and attachment spacing.

| Trial span | Probe offset from centre | Contact available on full webs | Top positions clear | Underside positions clear | Top positions hitting risers |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 32 | 2,112 mm² | 7/45 | 31/45 | 32/45 |
| 70 | 22 | 1,392 mm² | 7/45 | 33/45 | 31/45 |

All 90 underside plate envelopes avoid positive-volume clashes. A plate can still sit over a former, cover access to a fixing or bridge a split. The trial only counts contact on the intended pair of webs. The smaller plate recovers two underside positions at the cost of 34% less nominal web contact and a shorter attachment lever arm. It is not proven mechanically equivalent. Covering all 33 would add 132 attachment points and about 0.485 litres of plate material before drilling.

- **Web006, C2A.** At X 222.5 and X 445, Y 667.5, both sizes extend onto C2B and obstruct access to existing A/B screws. Keep both positions free.
- **C3B.** The 100 mm plate at 02A-02 × 04D-06 (X 2250, Y 500) reaches the C3A cheek across the skew joint. The smaller plate stays off the other module but lacks full contact on the intended webs. Keep the split separable.
- **C4.** Both trial sizes have incomplete web support at 05B-03 × 09B-02 and 07A-07 × 09B-02. Neither trial intrudes into the modelled door sweep.

### Location register

Each pair below refers to the two original sheet part IDs. All 45 crossings come from the [locked grid register and crossing calculation](../scripts/r13/web.py).

| Trial result | Crossings |
| --- | --- |
| Excluded below at both sizes | 01A-05 × 02A-04, 01A-05 × 03D-02, 01C-03 × 08D-02, 01C-04 × 03D-01, 02A-02 × 04D-06, 02A-02 × 05D-10, 02A-04 × 04D-07, 02D-03 × 04B-03, 03D-01 × 07D-05, 03D-01 × 07D-12, 05B-03 × 09B-02, 07A-07 × 09B-02 |
| Clear below only with the smaller layout | 02A-04 × 03D-07, 02D-03 × 03D-06 |
| Clear above at both sizes | 01A-06 × 07A-03, 01A-06 × 08D-02, 01A-07 × 07A-03, 01D-02 × 05D-10, 01D-04 × 03D-06, 07A-01 × 07D-05, 07A-01 × 07D-12 |

## How the screen works

The reference is [R13](../sources/R13/Maryport_R13_Corrective_Review.FCStd) at commit `3218a52f3be81f74b1c9a915aa347a62fcc7b49a`. The [R14 study](../sources/R14/Maryport_R14_Wiring_Review.FCStd) has SHA-256 `6a953c3b63b36b4e1e850ac7c26c87ab4fb4ff949af549c4e1674649a6979e19`. FreeCAD 1.1.4 and OCCT 7.8.1 reopened and recomputed both assemblies. The same 180 cases were evaluated independently in each. The results agree across both revisions.

1. For each crossing from `plan()`, centre the diamond on the two registered web mid-planes. Extrude it outward from Z 1350 below or Z 1450 above. Intersect each trial separately with all 338 physical parts, the door sweep and the 386 scheduled driver envelopes from the [fixing manifest](../sources/R12/assembly-review/Maryport_R12_Closed_Perimeters_Review_Pack.zip). Exclude reference guides.
2. Intersect the inner plate face with the actual coplanar outer faces of both webs. For span D, each centred 12 mm strip has area 12D − 72. Subtract the shared 12 × 12 square once. Require the combined area to agree with 24D − 288 within 0.01 mm². Reject contact over 0.01 mm² with a different module.
3. At each of four axial offsets, check that a nominal Ø3 × 18 cylinder lies fully inside its intended web and misses the shanks of scheduled frame screws. Check an outward Ø8 × 45 driver envelope from the outer plate surface against assembled solids and the door sweep. Use 0.00001 mm³ for numerical volume comparisons. The dimensions describe probes only.
4. The measured Ø30 web passages are centred at Z 1400. At a full-depth 100 mm seat, the closest vertical extent of a bore is 35 mm from the web edge, leaving at least 17 mm vertically to the end of an 18 mm probe. This calculation excludes stepped sections such as Web006. This is a geometric separation only. Physical tolerances, cable bends, connector space, tool bodies, wiring installation and the full lift-out movement still need separate checks.

## What would justify a plate

Use matched samples of the actual ply, slot fit, hole pattern, finish and adhesive. Compare the bare R14 crossing with each candidate under the same reversible racking load and support conditions. Record rotation or diagonal change, displacement after unloading, fastener slip, splitting and veneer separation after repeated handling. Repeat at module level before extrapolating to track alignment. Agree service load and allowable movement before testing. A measurable improvement must outweigh extra assembly work, weight and lost access.

A centred probe in a 12 mm plywood edge has only 6 mm to either face. Actual screw performance depends on the panel and joint details. [APA technical note E830](https://www.apawood.org/guides-tools-training/technical-document-library/technical-notes/fastener-loads-for-plywood-screws/) distinguishes panel-edge lateral tests from withdrawal tests. If a bonded variant is considered, assess the surfaces, bond process and environmental conditions as described in the [USDA Wood Handbook, chapter 10](https://research.fs.usda.gov/treesearch/62250). No load values were transferred to Maryport.

**PASS** for completion of the geometric comparison. **FAIL** for a universal plate at every crossing. **NOT RUN** for structural analysis and specimen trials. **BLOCKED** for design adoption and manufacture. No stars, fixing cuts or reinforcement operations were added.
