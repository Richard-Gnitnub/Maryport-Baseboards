# R12 collar pilot drilling preview

Nine supplemental FreeCAD jobs program 42 upper-face leg collar pilots on the existing R12 blank datum. Each pilot uses a Ø2 mm drill with a 118° point and a 9 mm depth to the tip. The original holding-tabs CAM package remains the source for stock, screw locations and the first and last operations. The [job sequence](../baselines/R12/collar_pilot_sequence.json) pairs each drilling file with its original blank, document hash and park position.

## Tool-change sequence

The preview uses three independent jobs with manual starts. Keep the same XY work offset across all three. The drill and the profile cutter each require their own stock-top Z setting.

| Order | FreeCAD job | Handoff |
| --- | --- | --- |
| 1 | `JobFixture` in the original `*_Tabs.FCStd` | The saved job retracts and parks. The existing screw-down step and the change from Ø3.175 mm to Ø2 mm happen at this stop. |
| 2 | `JobCollarPilots` in the matching `*_Collar_Pilots.FCStd` | The drill cycles retract and the job returns to the same park. The change back to Ø3.175 mm happens at this stop. |
| 3 | `Job` in the original `*_Tabs.FCStd` | The original R12 bore and profile jobs follow a separate start. |

Each boundary requires an operator start. This preview uses job ends for the stops. Jackpot postprocessing, spindle control, machine clearance and physical workholding remain unverified. See the [V1 Engineering tool-change reference](https://docs.v1e.com/tools/milling-basics/) for controller-specific behavior. The preview tool has no production feeds or speeds, and manufacturing release remains blocked.

## Coverage

| Fixing schedule disposition | Pilots |
| --- | ---: |
| Saved upper-face drill cycles on the shared datum | 42 |
| Upper-face entry at Z −0.04 mm on 12.04 mm parts `06D-02` and `08C-13`. Stock datum reconciliation required. | 6 |
| Reverse-face entries. Verified flip datum and fixture required. | 60 |
| Formed parts. Blank positions and setup required. | 18 |

These are the 126 frame fixing pilots in `FixingScheduleCoverage.json`. The six Ø3.2 mm edge bores in collar packing pieces `07A-11` and `07A-12` remain a separate setup. The recovered R12 fixing manifest and schedule were compared against the CAM coverage record. Joint IDs, receiving objects, drill diameters, tip depths, source positions and directions match for all 126.

The recovered `Maryport_R12_Closed_Perimeters_Review_Pack.zip` has SHA-256 `b988d4e807482dde498a4358a41aab55d90c44bb351776628fdfb204e71ac81c`, matching the R12 feature alignment manifest. Its original fixing schedule CSV and fixing manifest JSON have hashes `9d2a0f07cc45e284e0239e935d6ced7fb7cddb59be6c505b7912176eff56537e` and `4713c3872ac8f669edc9c033320f4295d76dc9c1b8d368486ac4179375cf027f` respectively.

## Verification

Run from the repository root:

```bash
.venv/bin/python scripts/project_checks.py collar
FREECAD_CMD=/path/to/freecadcmd bash scripts/run_collar_pilot_regression.sh /path/to/results
```

The first command compares the saved FreeCAD cycles with the fixing schedule. It checks inventory, tool, centre, depth, retraction, park, modeled screw clearance and blocked setup accounting. The full command also uses FreeCAD's solid kernel to subtract each saved drill sweep from local blank stock and compare the result with the original bore void. GitHub Actions keeps both fresh reports alongside the original R12 regression reports.

To regenerate the previews from the same archive, use FreeCAD 1.0.0 and call `build_all()` from `scripts/build_collar_pilot_jobs.py`, passing an empty output directory. The module docstring shows the FreeCAD console invocation.
