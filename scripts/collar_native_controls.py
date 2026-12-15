"""Run deliberate defects on disposable FreeCAD previews after the positive replay."""

import FreeCAD as App

from verify_collar_cam import ROOT, SOURCE


def shift_x(obj):
    placement = obj.Placement
    placement.Base = placement.Base + App.Vector(10, 0, 0)
    obj.Placement = placement


def check_negative_controls(setup, directory, recompute, check_parts, compare):
    entry, = [item for item in setup.entries if item['blank_id'] == '01C']
    path = directory / entry['collar_fcstd']
    source = App.openDocument(str(ROOT / SOURCE / entry['source_fcstd']))
    controls = {}

    def verify_models(doc):
        check_parts(doc, source, setup.eligible['01C'], compare)

    def reject(name, modify, check, diagnostic):
        doc = App.openDocument(str(path))
        try:
            modify(doc)
            try:
                check(doc)
            except ValueError as error:
                if diagnostic not in str(error):
                    raise
                controls[name] = str(error)
            else:
                raise ValueError(f'Collar negative control escaped detection: {name}')
        finally:
            App.closeDocument(doc.Name)

    def move_pilot(doc):
        locations = doc.CollarPilotDrill.Locations
        locations[0] = locations[0] + App.Vector(1, 0, 0)
        doc.CollarPilotDrill.Locations = locations

    def move_park(doc):
        doc.CollarPilotPark.Gcode = ['G0 Z10.0', 'G0 X404.5 Y5.0']

    def move_both(doc):
        shift_x(doc.Part01C_09)
        shift_x(doc.Clone)

    try:
        reject('editable_pilot', move_pilot, recompute, 'CollarPilotDrill: recomputed motions differ')
        reject('editable_park', move_park, recompute, 'CollarPilotPark: recomputed motions differ')
        reject('moved_model', move_both, verify_models, '01C-09: placement or outer extents changed')
        reject('moved_clone', lambda doc: shift_x(doc.Clone), verify_models,
               '01C-09 CAM clone: placement or outer extents changed')
    finally:
        App.closeDocument(source.Name)
    print(f'PASS: rejected {len(controls)} native collar defects', flush=True)
    return controls
