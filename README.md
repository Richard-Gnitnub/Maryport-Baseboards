# Maryport-Baseboards

Engineering repository for the Maryport model railway baseboards and CNC manufacturing workflow.

**Current review** · [29 diamonds on the complete frame](sources/Diamonds29/Frame.FCStd) · [6 mm panel](sources/Diamonds29/Panel.FCStd) · [Drawing](docs/diamonds29/Diamonds.svg) · [Decisions and checks](docs/diamonds29/Review.md)

**12 mm CAM on hold** · Maximum stock is 610 × 1,220 mm. The historical setups exceed the limit on 18 blanks and precede the updated web cuts.

**Historical CAM layout** · [Eight-sheet setup and checks](docs/EIGHT_SHEET_CAM.md) · [Approved sheet drawing](docs/eight-sheet/approved.svg) · [155 CAM parts](sources/EightSheet/parts.csv) · [107 manual risers](sources/EightSheet/manual.csv). Superseded for current stock. Manufacturing blocked.

**Curved frame before the additional diamonds** · [All-visible FreeCAD assembly](sources/Perimeters/Curves_Assembly.FCStd) · [Regression coverage and verification](docs/PERIMETER_COVERAGE.md) · [Square collar shoulder](docs/perimeter-coverage/Collar-chamfer.svg)

**Earlier square collar design · item 4** · [Square collar assembly](sources/SquareCollar/Curves_Assembly.FCStd) · [Offline viewer](sources/SquareCollar/Curves.html) · [Changes and checks](docs/SQUARE_COLLARS.md)

**Earlier curved runs** · [Open the complete layout in FreeCAD](sources/Curves/Curves_Assembly.FCStd) · [Review corner joints, collar supports and CAM](docs/CURVED_PERIMETERS.md)

**S1 curved fascia trial** · [Exploded SVG](docs/s1/flush/S1-exploded.svg) · [S1 in FreeCAD](sources/S1/Flush/S1_Perimeter.FCStd) · [Complete layout](sources/S1/Flush/S1_Assembly.FCStd) · [CAM selection and verification](docs/S1_FLUSH.md) · [Drawing standard](docs/drawing-standard/README.md). Only S1 changes. Flush.json records the CAM selection for this trial.

**Previous S1 perimeter trial** · [Exploded diagram and corrected 06B jobs](docs/S1_PERIMETER.md) · [Open S1 in FreeCAD](sources/S1/S1_Perimeter.FCStd) · [Full trial assembly](sources/S1/S1_Assembly.FCStd). [A–D finishing jobs and datums](docs/S1_FINISHING.md). Two alternative 06B repairs preserve the master layout and older jobs.

**Diamond placement** · [See the whole-layout assessment and 27 additional options](docs/DIAMOND_PLACEMENT.md). FreeCAD screens all 45 full crossings, then saves independent trials for passing joints. The assembly still has three plates.

**R15 internal reinforcement** · [Open the complete FreeCAD assembly](sources/R15/Maryport_R15_Internal_Gussets.FCStd) · [Inspect the fitted and exploded joints](docs/R15_INTERNAL_GUSSETS.md) · [Plate CAM](docs/R15_PLATE_CAM.md) · [Web CAM](docs/R15_WEB_CAM.md). Three flush trial plates. Manufacturing remains blocked.

**R14 wiring review** · [Open the complete FreeCAD model](sources/R14/Maryport_R14_Wiring_Review.FCStd) · [Inspect the layout and checks](docs/R14_WIRING.md) · [Find the CAM sheets](docs/R14_CAM.md) · [Compare reinforcing stars](docs/R14_REINFORCEMENT.md). Manufacturing remains blocked.

**R13 corrective review** · [Open the whole FreeCAD assembly](sources/R13/Maryport_R13_Corrective_Review.FCStd) · [Review the changes and release holds](docs/R13_CORRECTIVE_REVIEW.md). The review candidate has separate geometry and CAM previews. Manufacturing remains blocked.

The retained historical package is **R12 Nine Sheets Holding Tabs**, imported from the owner's supplied Library archive on 11 December 2026. The package contains 32 sheet jobs and three trial FreeCAD documents. Open the files under [sources/R12/nine-sheet-holding-tabs/files](sources/R12/nine-sheet-holding-tabs/files).

- [Open the whole R12 assembly in FreeCAD](sources/R12/assembly-review/Maryport_R12_Closed_Perimeters_Review.FCStd)
- [Whole-assembly checks and source pack](docs/ASSEMBLY_REGRESSION.md)
- [Regression and new feature acceptance](docs/ENGINEERING_CHECKS.md)
- [Current package and verification scope](docs/HOLDING_TABS_IMPORT.md)
- [Collar pilot machining preview](docs/COLLAR_PILOT_CAM.md)
- [Holding-tabs source manifest](baselines/R12/holding_tabs_manifest.json)
- [Project state](PROJECT_STATE.md)
- [AI development governance](AGENTS.md)
- [PyCharm setup](docs/PYCHARM.md)
- [R12 import and acceptance](docs/IMPORT.md)
- [Requirement register](requirements/requirements.json)
- [R12 reference manifest](baselines/R12/reference_manifest.json)

The engineering release remains BLOCKED. Do not manufacture from unverified source or simulation evidence.
