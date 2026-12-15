# R14 • C3 joint and web clearances

**PASS for nominal wiring geometry. Structural approval and manufacturing remain BLOCKED.** The straight gauge fits the skew C3 joint. The first physical checks should cover the smaller remaining sections around Web006, both S1 half-laps and the C3 pilots.

This independent check used FreeCAD 1.1.4 and OCCT 7.8.1. It reopened and recomputed the [R14 assembly](../sources/R14/Maryport_R14_Wiring_Review.FCStd), SHA-256 `6a953c3b63b36b4e1e850ac7c26c87ab4fb4ff949af549c4e1674649a6979e19`, against [R13](../sources/R13/Maryport_R13_Corrective_Review.FCStd) at `3218a52f3be81f74b1c9a915aa347a62fcc7b49a`. All coordinates below are assembly millimetres. Centre height is Z 1400.

## C3 can use a perpendicular cut

The two 12 mm cheeks are skewed by 0.914878° relative to the wiring run. Keep one global X direction for the cable. Centre each opening where that line meets its own panel mid-plane. The two cut axes are parallel and offset by 0.191628 mm along the joint. Register the panels using the existing dowels and fasteners.

| Panel | X at Y 170 | X at Y 280 | Remaining material at Y 170 | Remaining material at Y 280 |
|---|---:|---:|---:|---:|
| 02D-10 | 2191.522336 | 2193.278925 | 16.170 | 10.990 |
| 02D-11 | 2203.523866 | 2205.280455 | 16.343 | 10.914 |

On each face the Ø30 gauge projects to an ellipse with major diameter `30 / cos θ`. Its centre shifts by `6 tan θ` from the mid-plane towards one end of the major axis. A circular cut normal to the face therefore needs at least `30 / cos θ + 12 tan θ = 30.195453` mm. The greatest offset occurs at the two faces.

| Trial on each cheek | Result for the global Ø30 cylinder |
|---|---|
| Ø30 along global X | Clear. Would require the cut to be angled relative to the sheet. |
| Ø30 normal to stock | **FAIL**. Approximately 17.792 mm³ of timber obstructs each passage per cheek. |
| Ø30.19 normal to stock | **FAIL**. Approximately 0.00176 mm³ remains in each passage per cheek. |
| Ø30.20 normal to stock | Clear by only 0.00227 mm radially at the limiting point. |
| 30.4 × 30 obround, R15 ends | Clear in the nominal model. No vertical reserve. |
| **Ø30.4 normal to stock** | **PASS**. Both runs clear both cheeks. Minimum nominal radial reserve 0.10227 mm. |

R14 uses the last option for these four openings only. A full Ø30 solid cylinder intersected neither cheek on either run. As a cross-check, projections sampled every degree around each circle on all eight faces of the four holes agreed with the analytical minimum. The 0.10227 mm is a geometric reserve. Tool size, registration, stock variation and assembly movement consume it. Verify the assembled passage with the actual harness and intended clearance before releasing the setup.

## Remaining timber

For all 149 wiring holes, measure the shortest distance from the cylindrical wall to another face of the same solid. Exclude that wall and its two entry surfaces. This includes blind pilots, slot reliefs and stepped edges. The check counts 96 unchanged, 12 relocated and 41 added holes.

| Group | Count | Minimum distance | Where |
|---|---:|---:|---|
| C3 replacement pair | 4 | 10.914 | 02D-11 at Y 280, near the end of a Ø2 pilot |
| C1 and C2 replacement pairs | 8 | 15.628 | C2 inner opening to the new western passage |
| West auxiliary | 18 | 14.365 | S1 webs 09B-03 and 01C-02 at a half-lap relief |
| East auxiliary | 9 | 30.000 | Between openings at X 2580 and X 2640 |
| Cross-passages | 14 | 25.799 | S6 web 01D-07 |
| Retained positions | 96 | 8.432 | 02A-02, 02C-09, 02C-10 and 04D-06 at existing half-lap reliefs |

The western line at X 287.5 adds holes in ten Y webs, four seam panels and four A/B cheeks. The eastern line adds nine Y-web holes. Moving the trial eastern line from X 2690 to X 2640 increases the minimum local distance from 23 to 30 mm. The line returns to X 2580 through the existing joints to avoid hardware. At C4 it stops at Y 2855. A final sideways turn there would hit 05B-03. The existing 10 mm jog of the inner route leaves 9.413 mm at that web end.

## Effect on web sections

Section each changed web through the hole centre, perpendicular to the web length. Integrate the full 12 mm width in both models, including any steps. The 33 new web openings occur on 32 webs. The other eight added openings are in joint panels.

| Section | Openings | Area before / after (mm²) | Area loss | Second moment before / after (mm⁴) | Reduction |
|---|---:|---:|---:|---:|---:|
| Full 100 mm depth | 31 | 1,200 / 840 | 30.0% | 1,000,000 / 973,000 | 2.70% |
| 03D-01 at X 287.5 | 1 | 1,148.77 / 788.77 | 31.3% | 895,772 / 866,753 | 3.24% |
| **01A-05, Y grid Web006 at X 287.5** | 1 | 946.51 / 586.51 | 38.0% | 503,762 / 475,267 | **5.66%** |

The moment is about the horizontal centroidal axis parallel to the bore. A centred Ø30 cut in a full web leaves 35 mm above and below. At the centre section, subtracting a 12 × 30 rectangle gives `12 × (100³ − 30³) / 12` mm⁴. For the two stepped sections, sum the area moments of the remaining faces about their combined centroid using the [parallel-axis method](https://engineeringstatics.org/pdf/statics.pdf#page=399). Web006 has only 76 mm of depth at mid-thickness, leaving 23 mm above and below. Its upper step varies across the width. The adjacent retained hole leaves 15.628 mm between openings.

These are local geometric changes. The 2.70% figure cannot predict whole-layout stiffness. The calculation gives no shear capacity or joint strength. Plywood construction and direction affect mechanical properties, and holes concentrate stress. See the [USDA Wood Handbook, chapter 12](https://research.fs.usda.gov/treesearch/62260) and [Forest Products Laboratory report 1510](https://research.fs.usda.gov/treesearch/25682). Neither provides an allowable spacing for these panels.

## Validation before release

**NOT RUN** for physical fit, load testing, racking, cable bend radius or repeated assembly. Specify the plywood lay-up, service loads, transport supports and acceptable track displacement before testing. Compare matched R13 and R14 bays in the same stock and joints. Measure mid-span deflection, diagonal movement, seam slip and permanent set after unloading. Inspect the half-laps, stepped sections, pilots and hole edges for cracks and separation. Repeat with the proposed reinforcement as a separate variable. Do not credit the reinforcement with additional capacity without measured results.
