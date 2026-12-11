"""Read the independent R12 former opening inventory."""

from hashlib import sha256
import json
from pathlib import Path


def group_openings(plan_path):
    raw = Path(plan_path).read_bytes()
    plan = json.loads(raw)
    projects = {}
    identifiers = set()
    for row in plan["projects"]:
        path = row["path"]
        if path in projects or not row["openings"]:
            raise ValueError(f"Missing or repeated approved openings for {path}.")
        projects[path] = row["openings"]
        for item in row["openings"]:
            identifier = item["opening_id"]
            if identifier in identifiers:
                raise ValueError(f"Repeated approved opening identifier {identifier}.")
            identifiers.add(identifier)
            boundary = item["native_boundary"]
            if len(boundary) < 4 or boundary[0] != boundary[-1]:
                raise ValueError(f"Opening {identifier} is not a closed approved polygon.")
            if [v["thickness_fraction"] for v in item["section_evidence"]] != [.05, .5, .95]:
                raise ValueError(f"Opening {identifier} lacks three approved stock section references.")
    if not identifiers or len(identifiers) != plan["opening_count"]:
        raise ValueError("Approved opening plan has an incomplete inventory.")
    return projects, sha256(raw).hexdigest()


def operation_names(opening):
    part = opening["part_id"].replace("-", "_")
    return f"InnerTabs{part}", f"Tabs{part}"
