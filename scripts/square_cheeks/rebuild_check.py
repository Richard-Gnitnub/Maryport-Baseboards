"""Compare independently built native documents down to the save timestamp."""

from pathlib import Path
import json
import sys
from hashlib import sha256
from zipfile import ZipFile
from xml.etree import ElementTree as ET


def normalized(z):
    doc = ET.fromstring(z.read("Document.xml"))
    stamp = doc.find('Properties/Property[@name="LastModifiedDate"]/String')
    if stamp is None:
        raise ValueError("Missing save timestamp")
    stamp.set("value", "")
    return ET.tostring(doc)


def compare(a, b):
    if a.samefile(b):
        raise ValueError("Need separate builds")
    with ZipFile(a) as x, ZipFile(b) as y:
        keys = x.namelist()
        if len(keys) != len(set(keys)) or keys != y.namelist():
            raise ValueError("Archive inventory")
        diff = [k for k in keys if x.read(k) != y.read(k)]
        if set(diff) - {"Document.xml"} or normalized(x) != normalized(y):
            raise ValueError("Unexpected native differences")
        return dict(
            primary=sha256(a.read_bytes()).hexdigest(),
            rebuild=sha256(b.read_bytes()).hexdigest(),
            members=len(keys),
            changed=diff,
            equal_breps=sum(k.endswith(".brp") for k in keys),
            only_save_timestamp_excluded=True,
        )


if __name__ == "__main__":
    print(json.dumps(compare(Path(sys.argv[1]), Path(sys.argv[2])), indent=2))
