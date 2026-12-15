"""Run the original R12 assembly checks inside the verified FreeCAD process."""
import json
import os
from pathlib import Path
import sys

import FreeCAD as App
import Part


def main():
    work = Path.cwd()
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(work / name) for name in ('wheel', 'Source', 'maryport-baseboard-regression')]
    import shapely
    import test_regression_controls
    import verify_all_shallow
    import verify_perimeters

    versions = ('.'.join(App.Version()[:3]), Part.OCC_VERSION, shapely.__version__)
    if not __debug__ or versions != ('1.1.4', '7.8.1', '2.1.2'):
        raise RuntimeError(f'Unqualified assembly runtime or disabled assertions: {versions}')
    candidate = work / 'Maryport_R12_Closed_Perimeters_Review.FCStd'
    old = work / 'maryport-r12-100mm-regression-trial/Maryport_R12_100mm_Baseboard_Trial.FCStd'
    holes = work / 'Verification/Maryport_R12_Closed_Perimeters_Fixing_Manifest.json'
    results = Path(os.environ['MARYPORT_ASSEMBLY_RESULTS'])

    def write_report(name, report):
        (results / name).write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
        print(f"{name} recorded {len(report['failures'])} finding(s)", flush=True)

    for path, name in [(candidate, 'Perimeter_Verification.json'), (old, 'Old_Open_Negative.json')]:
        doc = App.openDocument(str(path))
        try:
            counts = len(doc.Objects), sum(obj.TypeId == 'Part::Feature' for obj in doc.Objects)
            if counts != (599, 327):
                raise ValueError(f'{path.name}: incomplete native load, got {counts}, expected (599, 327)')
            report = verify_perimeters.verify(doc, work)
            report['saved_native_sha256'] = verify_perimeters.digest(path)
            write_report(name, report)
        finally:
            App.closeDocument(doc.Name)

    test_regression_controls.run(work / 'coupons', None)
    (work / 'coupons/Negative_Controls.json').rename(results / 'Negative_Controls.json')
    assembly = verify_all_shallow.regression(candidate, holes, work, diagnostic=False)
    write_report('Assembly_Regression.json', assembly)


if __name__ == '__main__':
    main()
