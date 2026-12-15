# R13 outside profile review

**Manufacturing remains BLOCKED.** MP-CAM-002 / R13-ROUGHING covers 32 separate occupied blanks. Each saved job is a review candidate in the same lower-left coordinate system as its R12 source. The three independent R12 trial documents and the separate collar pilot previews remain in the original regression. No controller output is produced.

## Reproduce

Run the [complete replay](../scripts/run_regression.sh) against an independently verified base. The [R13 runner](../scripts/run_r13.py) reopens and checks the candidate assembly before supplying 51 changed, rigidly transformed part BReps and 46 pre-relief web BReps. To repeat the sheet stage separately with those verified inputs and the pinned runtime, use a new output directory.

```sh
python3 -B scripts/r13/profile.py --breps "$R13_BREPS" \
  --wheel "$ASSEMBLY_RUNTIME/shapely.whl" --output "$NEW_PROFILE_DIRECTORY" --workers 4
```

The sheet worker uses the FreeCAD 1.0.0 command-line launcher in `FREECAD_CMD`, OCCT 7.7.2, the same verified Shapely wheel as the assembly replay and the R12 stock harness with GEOS. Open `Sheet_01/Maryport_R13_01A_Tabs.FCStd` for the first blank. The active `Tabs01A_05` operation links to `Profile01A_05` and its hidden `R13Outline01A_05` face. Regenerate after any change to the part. The outline is a generated reference and does not automatically follow manual changes to the assembly.

## What changed

- The audit of commit `091622e4febfaab5fce6092aef85879262efe652` found outside cutter overlap at 37 near-face witnesses across 23 parts and 13 independently screened vertex cases. The union covers 25 parts. [The fixed coordinates](../scripts/r13/profile_checks.py) come from the original review in blank space. [The negative test](../tests/test_r13_profile.py) requires the original native paths to fail every case individually, including both cases unique to the second screen.
- The generator projects the outer face wires of the full-depth solid into XY and takes their exterior union. Wire discretisation and simplification each use 0.001 mm. Existing independent opening operations remain active. The 23 affected non-web profiles receive 0.035 mm extra roughing stock to accommodate arc fitting. The two affected web profiles keep the original slot tangents at zero extra offset. The 0.035 mm allowance is a review choice. Final dimensions and tolerances require owner approval.
- Seven additional profiles follow the two new C1 wiring clearances and five revised riser outlines. Web generation uses the pre-relief solid to preserve the square slot walls for the [separate relief jobs](R13_WEB_RELIEFS.md). The visible model and linked clone use the final design. The blind underside feature on 03B-04 needs another setup.
- The generator re-solves 04A-02 before saving to persist the entry change identified in R12. All jobs must retain their ordered fixture and cutting stages. The R12 manual tool changes and the supplemental relief stage remain separate requirements.

## Evidence and limits

`profile.json` records source geometry and document hashes, profile identities, native operation order and the lowest screened clearance for each of 255 aligned parts. Each document is saved, closed, reopened and recomputed. The worker checks visible solids and linked CAM clones against the applicable BRep using the retained R12 material checks. After recomputation it checks each field of the cleaned solid BReps at the R12 audit's numerical threshold of 1e-9, repeating material checks if needed. Every stored active move is compared with its solved counterpart, including fixture handoffs. The per-field numerical threshold is 0.00001. A shallow arc can have different fitted I/J centre offsets on recomputation. If only I/J change, the check requires identical start and end coordinates, consistent radii, the same direction, sweeps under 90° and a proven whole-trajectory error no greater than 0.00001 mm. For the difference between two arcs parameterised by equal sweep fractions, the bound is the maximum endpoint error plus one eighth of the maximum second derivative norm, with extra floating-point margin. The report records each such bound. Intentional profile changes are exempt only from the comparison with the original R12 trajectory.

The worker checks every BRep vertex and both native stock sections at Z −0.05 and −11.95 mm, for 510 sections. It compares all XY cutting passes conservatively with each section. The R12 0.025 mm screen is a diagnostic threshold. Small nominal deviations still need review. The independent witness checks clip ramps to the witness depth and linearise arcs with a 0.0005 mm chord limit. Changed outside passes must also clear adjacent registered part and allowance envelopes. None of these samples proves continuous three-dimensional shape agreement.

`profile-stock.json` contains the independent layered replay against the original fixture and opening plans. The check retains the ordered operations and scheduled positions, including 267 outside perimeters, 1,246 outside holding tabs, 24 former openings and 192 fixture screws. It checks tabs against residual stock and tests clearance over screws. The 12 rectangular allowance and trial blanks in this sheet inventory have no independent approved solid. Their outlines are included in stock replay only.

`profile-holds.json` checks saved active paths independently of live FreeCAD objects. It reports all 50 material witnesses and six original exterior residuals at Z −6 mm. The following dispositions concern the exterior passes only.

| Parts | Review disposition |
| --- | --- |
| 02D-03 | Check the cross-lap corner against the separate web relief replay. |
| 02A-04 and 05B-04 | End recesses retain material outside the crossing relief pattern. Finishing remains blocked. |
| 05B-01, 08B-01 and 08C-02 | Raised-bed recesses retain material with the Ø3.175 mm cutter. Finishing remains blocked. |

The [05B-01 narrow internal opening and stepped stock](R13_FINISHING.md) are separate holds. Rough silhouettes preserve material for secondary operations on angled or partial-depth faces. A full stock pass cannot establish the finished geometry, tool access, workholding or physical fit. Machine release, controller simulation and physical trials remain outstanding.
