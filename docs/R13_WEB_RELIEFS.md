# R13 half-lap relief review

**MP-GEO-002 · review candidate · manufacture BLOCKED**

## Defect and proposed correction

R12 commit `091622e4febfaab5fce6092aef85879262efe652` specifies square internal corners in both halves of 45 web crossings. The nominal Ø3.175 mm profile cutter leaves timber in those corners. The two members overlap at eight sampled positions per crossing. The [regression](../tests/test_r13_web.py) retains the independent crossing inventory and reproduces all 360 conflicts using the original stored profiles.

R13 adds one through relief at each inside corner. Each centre sits 1 mm along each edge into the open slot from the square corner. The proposed Ø3.175 mm relief extends at most 0.5875 mm past either wall. It leaves the registered planes, slot width away from the roots, nominal 50 mm lap depth, bore positions and stock thickness unchanged. The 90 half slots use 180 reliefs on 46 parts across 16 blanks. End webs `01D-07` and `05B-04` have no complete crossing.

For example, `01A-05` meets `02A-04` at assembly XYZ (445, 667.5, 1400) mm. The lower slot in `01A-05` has relief centres at X 440 and 450 mm, Z 1399 mm. The upper slot in `02A-04` has centres at Y 662.5 and 672.5 mm, Z 1401 mm. Each axis follows its own stock normal. The locked rigid transforms map the positions back to sheet XY. The key `01A-05/02A-04/0` identifies the first member, its mate and the lower numbered edge of the mating stock.

## Independent checks

- The [geometry code](../scripts/r13/web.py) reconstructs the intersections from the hash-checked R12 stock register. It checks cylinder cuts against the analytical timber loss of 23.852004 mm³ per root and measures the through walls on the reopened model. It intersects each pair of solids and verifies that both members clear all eight historical sample points at that crossing.
- For each member, the saved profile must reach both full-depth tangent runs with the Ø3.175 mm end mill. Six-decimal Path serialization is checked within 0.000002 mm, including the stored lower plane at −11.999999 mm. This is a numerical check only.
- In local slot coordinates the possible residual timber at a tangent corner lies within a square of side 1.5875 mm. The measured plunge disc must contain every vertex of that square. Its convexity then guarantees coverage throughout. The nominal radial reserve is 1.5875 − √2 = 0.173286 mm. This number measures coverage of corner waste. It gives no assembly clearance allowance for timber thickness or cutter runout.
- The [native replay](../scripts/r13/web_cam.py) checks each saved and recomputed plunge, end mill, G54 datum, screw seat clearance, park, linked clone and model. It cuts the actual measured cylinders from each aligned solid before relief and compares the result in both directions against the final assembly projection. The existing R12 absolute volume limit is 0.002 mm³ per part. A disposable editable operation with a 1 mm shift must fail.
- The [unit tests](../tests/test_r13_web.py) reject a missing relief, shallow cut, offset centre, wrong tool diameter and missing profile tangent. Run them with `python3 -B -m unittest discover -s tests -p test_r13_web.py`. The full native workflow additionally requires FreeCAD 1.1.4 for assembly and FreeCAD 1.0.0 for CAM.

## Review sequence and limits

Each `Maryport_R13_<blank>_Web_Reliefs.FCStd` is a separate preview in the original fixture frame. Its place in the proposed sequence is after the screw-down fixture handoff and any collar pilot job, before outer profiling. On collar blanks the existing pause, tool change back to T1 and Z datum check still apply. The relief job returns to the registered park. The original blank and datum must remain registered across these handoffs.

These previews have zero rates and no postprocessor. The swept checks cover the local half-lap residuals under nominal geometry. They assume removal of profile waste. Physical joint fit and strength, actual plywood thickness, centre-cutting capability, runout, through depth, workholding, controller behaviour and feeds remain unverified. The owner must review the 0.5875 mm local wall change. No cutting authority or released G-code is implied.
