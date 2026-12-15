# R12 whole-assembly regression

Open the [closed-perimeter assembly](../sources/R12/assembly-review/Maryport_R12_Closed_Perimeters_Review.FCStd) in FreeCAD 1.1.4. It contains the complete layout, including the removable lift-out. The [review pack](../sources/R12/assembly-review/Maryport_R12_Closed_Perimeters_Review_Pack.zip) retains the original 255 DXFs, fixing schedule, assembly, verification records, drawings and source scripts. Keep the imported files unchanged.

This is the R12 **review candidate**. Manufacturing remains **BLOCKED**. These checks cover the saved assembly geometry. CAM replay, controller validation, workholding, material fit and physical trials need separate evidence.

## Provenance

The original ZIP and its native assembly member match the [CAM source alignment record](../sources/R12/nine-sheet-holding-tabs/files/Approved_Features/Feature_Source_Alignment.json). The [assembly manifest](../baselines/R12/assembly_manifest.json) identifies each file and the exact members used by the runner. The fixture ZIP contains only the 25 required project dependencies. These include the B11 references, B13 datum assembly, rail geometry, checker modules and the old open-perimeter design used to test rejection. The latter is deliberately defective.

The runner checks the manifest digest, file inventory, archive digests, selected member hashes and both runtime digests before executing the imported code. It stages only verified inputs in a temporary directory. Historical reports stay outside this directory. A candidate cannot pass by leaving old results in the output folder.

## Reproduce on Linux x86-64

From the repository root with Python 3.12 and curl available, run

```bash
runtime=$(mktemp -d)
results=$(mktemp -d)
bash scripts/install_assembly_runtime.sh "$runtime"
python3 scripts/run_assembly_regression.py "$results" --runtime "$runtime"
```

The installer downloads the FreeCAD 1.1.4 AppImage and Shapely 2.1.2 CPython 3.11 wheel. Reuse the download directory offline by running only the Python command with a fresh results directory. Assembly verification uses OCCT 7.8.1. The separate CAM runtime, FreeCAD 1.0.0, cannot load 30 of the assembly's 599 native objects.

## Acceptance

Each run must produce four new reports that match the independent archived results byte for byte. A zero exit code with missing evidence fails. Inspect the individual reports under `$results/assembly/` if the gate fails. Only a complete match writes `Verified.json`.

| Report | Required result |
| --- | --- |
| `Assembly_Regression.json` | All 12 frames, 22 leg axes, 11 P02 pairs, 1,276 fixing cuts, track and lift-out checks pass. Clash checks cover 496 candidate pairs across 314 solids. |
| `Perimeter_Verification.json` | Both layers of all 12 modules pass. The reopened model contains 599 objects including 327 Part features. |
| `Old_Open_Negative.json` | The earlier open design reproduces all 88 specific failures. |
| `Negative_Controls.json` | The intact coupon passes. The missing bore, shallow bore, intersecting drill paths and deleted manifest row each fail for their own reason. |

If a future design intentionally changes any result, keep the previous evidence and identify the changed requirements. Review the revised source, fixtures and expected results separately before updating any pin. Never replace an expectation with the current run's output to clear a failure.
