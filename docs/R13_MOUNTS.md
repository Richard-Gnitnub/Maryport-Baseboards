# R13 lift-out bearing mounts

**Provisional fit study. Hardware, bond design, installation and manufacturing remain BLOCKED.**

[MP-GEO-003](../requirements/requirements.json) requires the original fixing bores and leg clearances to survive the change. The comparison source is R12 commit `091622e4febfaab5fce6092aef85879262efe652`.

The R12 fixing manifest gives eight Ø5.5 mm holes through two 6 mm bearing angles and two 12 mm headers. The bearing mounts are separate from the 1,276 scheduled fixing cuts. A Ø5 mm cylinder projecting 5 mm behind each header intersects a leg or collar in all eight positions. This rules out that rear projection. The native assembly does not establish an actual fastener choice.

## Candidate geometry

[The generator and verifier](../scripts/r13/mount.py) read the original axes from the SHA-256 checked fixing manifest in the [R12 assembly pack](../sources/R12/assembly-review/). The header face against the angle is station 0 mm. Positive distances point into the doorway. The new group `R13BearingMounts` holds 24 provisional solids. The two-digit suffix identifies the axis in manifest order.

| Positions | Header | Bearing | Obstruction | Nominal end clearance |
| --- | --- | --- | --- | --- |
| 01, 02 | 01D-08 | West | S6 collar 01 | 1.00 mm |
| 03, 04 | 01D-08 | West | S6 leg 01 | 1.10 mm |
| 05, 06 | 01D-06 | East | C4 collar 02 | 1.00 mm |
| 07, 08 | 01D-06 | East | C4 leg 02 | 1.10 mm |

| Solid | Stations, mm | Interpretation |
| --- | --- | --- |
| `R13Stud` | −11 to +13 | Ø5 mm major diameter of a captive M5 stud |
| `R13Bond` | −11 to 0 | Ø5 to Ø5.5 mm annulus in header, 0.25 mm nominal radial fill |
| `R13Nut` | +6 to +11.5 | Ø11 mm flange envelope with Ø5 mm thread allowance, leaving 1.5 mm of exposed stud |

The envelopes represent proposed space allocations. Threads, nut flats, adhesive penetration and fillets are unmodelled. The candidate leaves the header, leg, collar, angle, pilots and original bore coordinates unchanged. It adds no drilling operation or header cut. The smallest distance between a bearing hole and a pilot wall remains 2.459871 mm in the west header. Structural adequacy of that ligament remains open.

## Acceptance and limits

After save, reopen and recomputation, the native check measures the actual cylinder axes, diameters, end faces and volume. It checks both bore walls, flange support, hardware interference and clearance to the rear obstruction. It reproduces the conflicting rear projection at every position. Numeric comparisons use 0.00001 mm and 0.0001 mm³ for model calculations only.

Each nut has a clear straight Ø16 × 45 mm approach from the exposed bearing face. This checks one socket envelope only. The lowest removable solid sits at least 15.5 mm above the highest mount envelope throughout a straight upward lift. With the lift-out and nuts removed, bearing extraction is sampled along each stud axis at 0, 2, 4, 6, 9, 13 and 15 mm. Intermediate motion, hand clearance and the complete removal route need physical verification.

[Unit tests](../tests/test_r13_mount.py) protect the inventory and signed dimensions. Native controls remove a bond, shift a stud into the rear obstruction, offset a nut and obstruct the socket. Each condition must fail for the intended reason. No control edits the saved assembly.

An owner-approved, purpose-rated retention system, substrate and adhesive compatibility, usable thread engagement, assembly sequence, tolerances, cure, pull-out and shear capacity, repeated handling and bench trials are unresolved. A passing geometry check cannot release this detail for manufacture.
