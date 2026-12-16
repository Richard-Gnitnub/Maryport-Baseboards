"""Promote the owner-reviewed assembly without resaving its geometry or camera."""

import sys
from copy import copy
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

REVIEW = Path("sources/SquareEnds/Curves_Assembly.FCStd")
REVIEW_SHA = "0beef08e914c533811a55bb93bf207b45e5da527510a2b34a302aaff64990915"


def promote(output):
    if sha256(REVIEW.read_bytes()).hexdigest() != REVIEW_SHA:
        raise ValueError("The assembly differs from the reviewed revision")
    with ZipFile(REVIEW) as source:
        doc = source.read("Document.xml")
        for old, new in (
            (b'<String value="Raw"/>', b'<String value="Maryport - Approved square ends"/>'),
            (b'<String value="Review only. S1', b'<String value="Integrated design. S1'),
        ):
            if doc.count(old) != 1:
                raise ValueError("Ambiguous document property")
            doc = doc.replace(old, new)
        with ZipFile(output, "x") as dest:
            for member in source.infolist():
                data = doc if member.filename == "Document.xml" else source.read(member)
                dest.writestr(copy(member), data)


if __name__ == "__main__":
    promote(Path(sys.argv[1]))
