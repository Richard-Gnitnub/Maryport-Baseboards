# R15 · Flush reinforcement at three internal crossings

[Open the complete FreeCAD assembly](../sources/R15/Maryport_R15_Internal_Gussets.FCStd) · [Plate CAM](R15_PLATE_CAM.md) · [Web CAM](R15_WEB_CAM.md) · [Reproduce the checks](ENGINEERING_CHECKS.md)

**Review candidate. Manufacturing BLOCKED.** In FreeCAD, start underneath the frame and expand the group **R15 · Flush internal gussets · underside**. Hide a plate to inspect the two seats on each web. The source contains the entire assembly, including hidden review geometry. The [generator](../scripts/r15/geometry.py) contains the joint construction and [design parameters](../scripts/r15/design.py).

| S1 fitted, viewed from below | S1 with the plate lowered 60 mm |
|---|---|
| ![Four fixing seats around the continuous cross](R15_S1.png) | ![The two milled ledges on each web](R15_S1_exploded.png) |

## Scope and location

The owner requested selective internal reinforcement with flush fingers, screws and a broader transition like the photographed crossing. R15 develops the earlier [R14 investigation](R14_REINFORCEMENT.md) into three trial locations. The 160 mm diamond is a design choice. The photograph sets the arrangement only. No dimensions, material properties or load rating were inferred from it.

All dimensions are millimetres. The assembly axes meet at each existing half-lap. Gaps to surrounding parts are minimum solid distances, rounded to 0.01 mm.

| Site | Along Y × along X | Centre X, Y | To closest mating cheek | To closest edge part |
|---|---|---|---:|---:|
| S1 | 03D-04 × 09B-03 | 251.564037, 1558.333333 | 837.86 | 89.48 |
| C2A | 03D-02 × 03D-07 | 222.5, 890 | 169.57 | 88.65 |
| C3B | 01D-02 × 04D-06 | 2500, 500 | 211.23 | 116.15 |

FreeCAD names each web for its fixed grid coordinate. The X grid web runs along Y and the Y grid web runs along X. C2A moves in from Web006. C3B stays inside the skew boundary. No mating cheek, seam, perimeter part, leg collar or other web receives a new cut. The six selected webs keep their original 12 mm thickness and depth outside the local seats and pilots.

## How the joint fits

- A 6 mm plate sits flush at the underside, from Z1350 to Z1356. Its nominal 160 mm diagonal is measured **before** the four tip slots are cut. The central cross is formed by two 64.30 × 12.30 through slots. Four 12.30 wide open notches start 55.85 from the centre. The original webs pass through the centre and reappear at all four edges.
- Each web retains the whole middle 64 mm including its original half-lap. Only two bands from 32 to 56 either side of centre receive 6 mm deep seats. The 24 mm bands alternate with the uncut web fingers. Nominal clearance is 0.15 per side. R1.5875 cutter reliefs clear the inside corners. Net bearing is 404.36 mm² on each web, 808.72 mm² per plate.
- Four fixings sit on the web centrelines, 44 from the crossing. Each has a Ø3.5 clearance bore, a 90° Ø6.2 countersink 1.35 deep on the exposed face and a coaxial Ø2 pilot entering the web at Z1356. The 14 mm pilot depth includes the 118° drill point. All dimensions require a trial with selected hardware and measured stock.

## Wiring and access

All 149 R14 openings and 23 cable paths stay in place. The nearby S1 pair on 09B-03 serves two distinct runs. Their centres at X287.5 and X333.128073 leave 15.628 mm of material between Ø30 bores. Neither hole becomes a fixing. See the [wiring register](R14_WIRING.md).

| Site | Least gap from a wiring wall to a new seat or pilot | Existing minimum on the web running along X, retained |
|---|---:|---:|
| S1 | 16.065 | 14.365 |
| C2A | 16.181 | 15.628 |
| C3B | 18.106 | 8.432 |

Local reductions still matter. At X170 on S1 the gap changes from 35 to 32.680. At X170 on C2A it changes from 30.923 to 16.181. The limiting C3B section remains at the old half-lap. The 14.36 minimum for **new** cuts is a geometric comparison against the prior wiring study. It provides no strength rating.

## Acceptance and handoff

The [feature register](../requirements/feature_acceptance.json) ties the four R15 features to retained requirements and separate intact, missing and damaged tests. The [independent dimensions and formulae](../scripts/r15/acceptance.py) check material removal, bearing, cable gaps and the fixing schedule. The [native checks](../scripts/r15/native.py) reopen and recompute the candidate and a fresh build from the pinned R14 assembly. They compare the 341 physical parts and door sweep, 3,033 pairs involving changed or new parts, the 45 mm vertical insertion path, 386 existing access and screw envelopes, and Ø8 × 45 driver access for each new fixing. Negative controls use uncut R14 webs and displaced plates.

The replay retains all R14 sheet stages. It adds one three-plate job on a separate proposed 600 × 240 × 6 blank and two secondary setups for each released web. Inspect the [plate](R15_PLATE_CAM.md) and [web](R15_WEB_CAM.md) datums, tool changes, pauses, geometric stock comparisons and limits separately. In the regression artifact use R15/Fixings.csv for assembly axes, R15/sequence.json for the link to the original sheets and R15/verified.json for file digests. The root verification.json identifies the tested commit and tools.

## Physical decisions still open

Test one representative crossing first. Measure actual ply thickness and cutter fit, seat contact, insertion, underside flushness, screw head fit, edge splitting and access. Compare racking and deflection under the same load with an unmodified crossing. A wider plate changes the load path. The geometry check cannot establish a strength improvement.

Confirm the offcut, tool reach, workholding, re-registration, bridge retention and controller behaviour. All 884 unresolved original cuts, the 05B-01 opening, stepped stock, other finishing and hardware decisions remain in the [inherited release holds](R13_CORRECTIVE_REVIEW.md). Separate exploratory manufacturing studies are outside this revision. No controller output or permission to cut accompanies R15.
