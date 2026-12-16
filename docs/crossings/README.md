# Curved web crossings

The owner approved [C1B drawing R2](../c1b-return/02-C1B-03-09-R2-exploded.svg) at `4ccf68aa148f34dbdb384b6942df100f06588ca3` as the crossing detail. Apply its principle to both formers at every curved end, including the current singles. Use the [Web 07 standard](../c1b-return/decision.json) for the joint.

Carry the shoulder to the existing return with an R4 blend. Keep material between adjoining shoulders wherever the interfaces allow. Do not cut a recess simply because the webs cross. Preserve required openings, cutter reliefs and working clearances. Keep both half-laps, the web positions, existing finger and socket centres, fixings, bearing under each riser and wiring. Show any necessary local exception in plan and section before integration.

On C1B upper former A the straight continues at 94 mm from Web 09's tip, blending into the existing edge at transverse offset −25.73048 mm. Those stations belong to C1B. Select the pitch and check clearances separately at each end and layer.

## Where the crossing affects the end

The [register](rule.json) covers all 15 ends on A and B. Its first finger centre, axial width and crossing distances are existing dimensions in mm. Measure inward from the retained tip along the stated axis. Each `nearest` entry gives the mating web, the side from which the lap opens and the two limits of the mating web, rounded to 0.001 mm. Rounding expresses reporting precision only. Preserve all crossings farther along the same web.

| Case | Ends | Local decision |
|---|---|---|
| R2 | C1B 03 × 09 | Retain the reviewed shoulder. Check the lower return and replacement Web 09 stock during integration. |
| paired | C2B 04 × 07 | Draw both together. Web 07 has a 10 mm first finger along its axis. Resolve the lower lap, replacement stock and riser 22 before choosing pitches. |
| W02 | C1A 06 × 02 and C2A 10 × 02 | Lower laps begin at 58.324 and 58.313. A direct Web 07 copy reaches 62. Review the two lower ends separately and preserve risers 15 and 23 above. |
| standard, review | C1A 07 and 08, C2A 08 and 09, C2B 03, C3A 01, C3B 06 | Use 07 as the standard. Check the individual stock, pitches, risers and installed diamonds against the [end survey](../web07/README.md#other-curved-ends). |
| setback | C3B 02 | Tip change remains open. The 2 mm axial trim fails the retained setback check. |
| cheek | C3A 05 | No grid crossing. Keep the opposite cheek joint on this 60.30 mm web. |

## Verification

The tests compare the register with the original R12 sheet transformations and the approved R2 digest. The separate FreeCAD check reopens a temporary copy of the assembly from `e25b1e6ced734951a0a252bf26ff586f3662d58d`, SHA-256 `a028fa95f42481efd988907dd3a778cc9986231a0b1b46e9ff85c13d371b6287`. It checks 30 first fingers and samples complementary stock at 26 distinct crossings on these webs, before and after recompute. Fourteen ends have at least one crossing. The complete layout inventory remains in the [R15 assessment](../DIAMOND_PLACEMENT.md).

After the [input checks](../ENGINEERING_CHECKS.md), use the [verified runtime](../web07/README.md#reproduction) from the repository root. Set `u` to its extracted `squashfs-root/usr` directory.

```bash
python3 -B -m unittest discover -s tests -p test_crossing_rule.py -v
HOME=$(mktemp -d) LD_LIBRARY_PATH="$u/lib" PYTHONPATH="$u/lib" "$u/bin/python" -B docs/crossings/verify.py
```

Only the retained geometry and drawing rule are checked. Revised native fit, CAM replay and physical validation are NOT RUN. Manufacturing remains BLOCKED.
