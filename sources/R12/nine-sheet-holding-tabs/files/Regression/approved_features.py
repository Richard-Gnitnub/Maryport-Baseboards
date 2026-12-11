"""Verify complete Maryport part solids against frozen source-derived references."""

from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
from tempfile import TemporaryDirectory

import FreeCAD as App
import Part


# Both files use the approved assembly's rigidly placed BRep. Use a kernel
# tolerance for coincident surfaces and a fixed absolute volume limit so even
# a small bore in a long part cannot disappear into a percentage tolerance.
BOOLEAN_TOLERANCE_MM = .000001
VOLUME_TOLERANCE_MM3 = .002
BOUNDS_TOLERANCE_MM = .0001


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fingerprint(raw):
    return sha256(raw).hexdigest()


def is_digest(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def solid_bounds(solid):
    box = solid.BoundBox
    return box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax


@dataclass(frozen=True)
class ApprovedPart:
    part_id: str
    model: str
    source: str
    reference: Path
    reference_sha256: str

    def load_solid(self):
        contents = self.reference.read_bytes()
        require(fingerprint(contents) == self.reference_sha256,
                f"{self.part_id}: approved BRep digest mismatch")
        shape = Part.Shape()
        shape.importBrepFromString(contents.decode("ascii"))
        require(valid_solid(shape), f"{self.part_id}: invalid approved BRep")
        return shape


def feature_inventory(path, expected_count=None):
    """Resolve exact source BReps from a portable release manifest."""
    path = Path(path).resolve()
    raw = path.read_bytes()
    plan = json.loads(raw)
    for key in ("source_archive_sha256", "source_solid_sha256", "cut_list_sha256"):
        require(is_digest(plan[key]), f"Approved feature manifest lacks valid {key}")
    groups = defaultdict(list)
    seen = set()
    seen_reference_files = set()
    for part in plan["parts"]:
        identifier = part["part_id"]
        require(re.fullmatch(r"\d{2}[A-D]-\d{2}", identifier) is not None and identifier not in seen,
                f"Missing or duplicate approved part identifier {identifier}")
        seen.add(identifier)
        blank = part["blank_id"]
        project = part.get("project", f"Sheet_{blank[:2]}/Maryport_R12_{blank}_Tabs.FCStd")
        require(project == f"Sheet_{identifier[:2]}/Maryport_R12_{identifier[:3]}_Tabs.FCStd",
                f"{identifier}: reference is assigned to the wrong stock blank")
        model = part["native_model"]
        require(model == "Part" + identifier.replace("-", "_"), f"{identifier}: wrong native model name")
        source = part["cad_object"]
        require(isinstance(source, str) and bool(source), f"{identifier}: missing approved source object")
        relative = PurePosixPath(part["brep_file"])
        require(not relative.is_absolute() and ".." not in relative.parts and relative.suffix == ".brp",
                f"{identifier}: invalid approved BRep path")
        reference = (path.parent / relative).resolve()
        require(reference.is_relative_to(path.parent) and reference.is_file(),
                f"{identifier}: missing source-derived BRep {relative}")
        require(reference not in seen_reference_files, f"{identifier}: duplicate BRep fixture path")
        seen_reference_files.add(reference)
        require(is_digest(part["brep_sha256"]), f"{identifier}: invalid BRep digest")
        groups[project].append(ApprovedPart(identifier, model, source, reference, part["brep_sha256"]))
    require(bool(seen), "Approved feature inventory is empty")
    if expected_count is not None:
        require(len(seen) == expected_count,
                f"Expected {expected_count} approved solids and found {len(seen)}")
    return dict(groups), fingerprint(raw)


def valid_solid(shape):
    return (shape is not None and not shape.isNull() and shape.isValid()
            and len(shape.Solids) == 1 and shape.Volume > 0)


def native_source_fingerprints(records):
    """Normalise approved references through the same FreeCAD save format as CAM files."""
    if not records:
        return {}
    with TemporaryDirectory(prefix="maryport-approved-features-") as scratch:
        filename = str(Path(scratch) / "ApprovedFeatureReferences.FCStd")
        doc = App.newDocument("ApprovedFeatureReferences")
        try:
            for reference in records:
                model = doc.addObject("Part::Feature", reference.model)
                model.Shape = reference.load_solid()
            doc.recompute()
            doc.saveAs(filename)
        finally:
            App.closeDocument(doc.Name)
        doc = App.openDocument(filename)
        try:
            return {reference.part_id: fingerprint(
                doc.getObject(reference.model).Shape.Solids[0].exportBrepToString().encode("ascii"))
                for reference in records}
        finally:
            App.closeDocument(doc.Name)


def residue_volume(shape):
    if shape.isNull() or not shape.Solids:
        return 0.
    require(shape.isValid(), "Kernel returned invalid material difference geometry")
    return shape.Volume


def compare_material(observed, approved, context, native_reference_sha256=None):
    """Measure both missing and added plywood everywhere in the saved solid."""
    require(valid_solid(observed), f"{context}: saved model is not one valid positive-volume solid")
    largest_bound_error = max(abs(a-b) for a, b in zip(solid_bounds(observed), solid_bounds(approved), strict=True))
    require(largest_bound_error <= BOUNDS_TOLERANCE_MM,
            f"{context}: placement or outer extents changed by {largest_bound_error:.6f} mm")
    observed_solid, = observed.Solids
    approved_solid, = approved.Solids
    require(len(observed.Faces) == len(observed_solid.Faces),
            f"{context}: model has faces beyond its plywood solid")
    observed_brep = observed_solid.exportBrepToString()
    if native_reference_sha256 and fingerprint(observed_brep.encode("ascii")) == native_reference_sha256:
        excess = missing = 0.
        comparison = "native_source_brep_identity"
    elif observed_brep == approved_solid.exportBrepToString():
        excess = missing = 0.
        comparison = "source_brep_identity"
    else:
        excess = residue_volume(observed.cut(approved, BOOLEAN_TOLERANCE_MM))
        missing = residue_volume(approved.cut(observed, BOOLEAN_TOLERANCE_MM))
        comparison = "bidirectional_material_difference"
    difference_message = (f"{context}: approved geometry differs. "
                          f"Excess material {excess:.6f} mm³, missing material {missing:.6f} mm³.")
    require(abs(observed.Volume - approved.Volume) <= VOLUME_TOLERANCE_MM3, difference_message)
    require(excess + missing <= VOLUME_TOLERANCE_MM3, difference_message)
    return {"comparison": comparison, "excess_plywood_mm3": round(excess, 8),
            "missing_plywood_mm3": round(missing, 8),
            "max_xyz_bound_delta_mm": round(largest_bound_error, 8)}


def verify_complete_features(doc, job, records, native_reference_fingerprints=None):
    """Independently check the visible part and CAM's stock-space model clone."""
    if not records:
        return []
    native_reference_fingerprints = native_reference_fingerprints or {}
    clones_by_part = defaultdict(list)
    for clone in job.Model.Group:
        for obj in getattr(clone, "Objects", []):
            clones_by_part[obj.Name].append(clone)
    evidence = []
    for reference in records:
        identifier = reference.part_id
        model = doc.getObject(reference.model)
        require(model is not None and hasattr(model, "Shape"), f"{identifier}: missing native part model")
        require(getattr(model, "SourceCADObject", None) == reference.source,
                f"{identifier}: wrong approved source object")
        approved = reference.load_solid()
        identity = f"{identifier} ({reference.source})"
        native_reference_sha256 = native_reference_fingerprints.get(identifier)
        model_result = compare_material(model.Shape, approved, identity, native_reference_sha256)
        clones = clones_by_part[model.Name]
        require(len(clones) == 1, f"{identifier}: expected exactly one linked CAM model clone")
        clone, = clones
        clone_result = compare_material(clone.Shape, approved, f"{identity} CAM clone", native_reference_sha256)
        evidence.append({"part_id": identifier, "native_model": model.Name, "cam_clone": clone.Name,
                         "approved_source_object": reference.source,
                         "approved_brep_sha256": reference.reference_sha256,
                         "roundtripped_source_brep_sha256": native_reference_sha256,
                         "approved_plywood_volume_mm3": round(approved.Volume, 7),
                         "approved_face_count": len(approved.Faces),
                         "native_face_count": len(model.Shape.Faces),
                         "part_comparison": model_result, "cam_clone_comparison": clone_result})
    return evidence
