# R12 Nine Sheets Holding Tabs import

The owner selected this package as the current project version on 11 December 2026. It remains revision R12, with the holding-tabs CAM package now available locally. This imports source material; it does not approve manufacturing or replace the historical reference manifest or requirement register.

## Provenance and files

- Source: [owner-supplied Library file](https://chatgpt.com/library/share/libfile_fde3_f-73f9fb3a908081918c53d211922e3199_70bf8b2512dc8191ac3bdbde9b4d5fe7?account_id=personal).
- Original filename: `Maryport_R12_Nine_Sheets_Holding_Tabs.zip`.
- Archive size: 14,280,223 bytes.
- Archive SHA-256: `7a3505907e8a5c03b74cade0254a4a3137cdc0a19414d75e9ed341bb44cf68a4`.
- Import base commit: `70fd0ab3f461da80ae54b83ee8c0777c02989157` (merged PyCharm setup).
- Original archive: `sources/R12/nine-sheet-holding-tabs/Maryport_R12_Nine_Sheets_Holding_Tabs.zip`.
- Extracted members: `sources/R12/nine-sheet-holding-tabs/files/`.
- Inventory and original hashes: `baselines/R12/holding_tabs_manifest.json`.

All 324 members are preserved byte-for-byte: 35 FreeCAD documents (32 sheet jobs and three trials), 255 aligned BRep references, 18 JSON files, five CSV schedules, seven Python modules, two shell scripts, one PDF and one README. The extracted members total 34,472,753 bytes. Repository attributes disable text conversion for this source directory.

The supplied README describes 267 nested perimeters, 1,246 nested holding tabs, 28 trial tabs, 24 former openings, 255 CAD-backed parts and 708 supported top-face bores. These are package scope statements, not newly measured machining acceptance results.

## Import verification

Run from the project root:

```bash
.venv/bin/python scripts/project_checks.py cam
.venv/bin/python scripts/project_checks.py test
```

The import check verifies the original ZIP and every extracted member against the manifest, including member inventory and native document structure. It never opens or executes a CAD document. PyCharm configuration **05 R12 holding-tabs import integrity** runs the same check.

Read-only inspection also confirmed that `Verification.json` and the supplied native voxel, stock-removal, bore and full-solid reports refer to the exact 35 imported FCStd hashes. Their linked plan hashes and the 255 BRep fixture hashes match the supplied files. The source cut-list hash matches the historical R12 reference manifest. All seven supplied Python modules parse successfully without execution.

The supplied reports record passing checks, but they are **historical imported evidence**. Fresh geometry and CAM simulation are **NOT RUN**. Neither FreeCAD CLI nor GEOS C was discoverable in the project environment during this import. No bundled script was executed and no native source was resaved.

The package's regression entry point accepts a separate output directory:

```bash
bash Regression/run_maryport_cam_regression.sh /absolute/path/to/results
```

Run it from a scratch copy of the extracted package after its FreeCAD, Python and GEOS environment has been established. Keep generated output outside the retained source tree. Import integrity is not a substitute for that simulation or the engineering release gate.

## Remaining engineering work

The original parametric assembly/master, closed-perimeter review archive and original profiles remain external references. The four historical cut-list/layout reference files are still absent from the repository. This package does not establish an owner-ratified baseline commit.

The package retains open machining work: the narrow opening in 05B-01, further face/head-seat/edge/reverse operations, reconciliation of seven 12.04 mm solids, physical fixtures and test cuts, and the Jackpot postprocessor. The voxel replay does not model the complete machine, router, collet, spoilboard or controller. Fixture checks rely on the modeled screw dimensions. Manufacturing release remains **BLOCKED**.

The historical manifest is retained unchanged as a record of the original recovery state. Its `missing_sources` list predates this import; the holding-tabs manifest and this record identify the now-recovered package.
