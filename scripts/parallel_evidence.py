"""Transfer only new replay outputs between workers from the same CI run."""

import json
import re
import shutil
from hashlib import sha256
from pathlib import Path

from engineering_integrity import require


def _entries(folder):
    require(not folder.is_symlink() and folder.is_dir(), f"Missing or linked directory {folder}")
    return {item.name for item in folder.iterdir()}


def _regular(path):
    require(
        not path.is_symlink() and path.is_file() and path.stat().st_nlink == 1,
        f"Missing, linked or nonregular evidence {path}",
    )


def _inventory(root, *, artifact=False):
    def visit(folder):
        names = _entries(folder)
        if artifact and folder != root:
            require(names, f"Unexpected empty directory {folder}")
        for name in names:
            path = folder / name
            require("\\" not in name, f"Ambiguous evidence path {path}")
            if path.is_dir():
                yield from visit(path)
            else:
                _regular(path)
                yield path.relative_to(root).as_posix(), sha256(path.read_bytes()).hexdigest()

    return dict(visit(root))


def _manifest(stage, identity, files):
    require(re.fullmatch(r"[a-zA-Z0-9_-]+", stage), "Invalid stage name")
    require(identity and files, f"Missing identity or empty evidence from {stage}")
    data = {"stage": stage, "identity": identity, "files": files}
    return (json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def _copy(source, destination, files):
    for name, digest in files.items():
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with (source / name).open("rb") as src, path.open("xb") as dst:
            shutil.copyfileobj(src, dst)
        require(sha256(path.read_bytes()).hexdigest() == digest, f"Changed during copy {name}")


def check_inherited(results, inherited):
    """Check every prior file, including auxiliary evidence outside the root register."""
    current = _inventory(results)
    for name, digest in inherited.items():
        require(current.pop(name, None) == digest, f"Inherited evidence changed {name}")
    return current


def package(
    results: Path, destination: Path, stage: str, identity: dict, inherited: dict[str, str]
):
    """Verify previously collected inputs, then publish a disjoint set of files."""
    current = check_inherited(results, inherited)
    manifest = _manifest(stage, identity, current)
    destination.mkdir(parents=True)
    _copy(results, destination / "files", current)
    (destination / "manifest.json").write_bytes(manifest)


def collect(inbox: Path, results: Path, stages: tuple[str, ...], identity: dict) -> dict[str, str]:
    """Validate all manifests and paths before copying any worker's evidence."""
    require(len(set(stages)) == len(stages), "Duplicate stage requested")
    if stages or inbox.exists() or inbox.is_symlink():
        require(_entries(inbox) == set(stages), "Missing or unexpected stage")
    combined = {}
    sources = {}
    for stage in stages:
        folder = inbox / stage
        require(
            _entries(folder) == {"files", "manifest.json"}, f"Incomplete or extra output {stage}"
        )
        manifest = folder / "manifest.json"
        _regular(manifest)
        files = _inventory(folder / "files", artifact=True)
        # Rebuild the canonical manifest from disk. Never use a downloaded path as a copy target.
        require(
            manifest.read_bytes() == _manifest(stage, identity, files),
            f"Wrong run, stage or contents in {stage}",
        )
        require(combined.keys().isdisjoint(files), f"Duplicate evidence from {stage}")
        combined.update(files)
        sources[folder / "files"] = files

    for name in combined:
        require(
            all(p.as_posix() not in combined for p in Path(name).parents), f"Path conflict {name}"
        )
    results.mkdir(parents=True)
    for source, files in sources.items():
        _copy(source, results, files)
    return combined
