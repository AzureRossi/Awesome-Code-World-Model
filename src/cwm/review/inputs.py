"""Fingerprint trusted research inputs independently of approval handling."""

import subprocess

from cwm.catalog.json_source import digest
from cwm.schema.common import PAPER_PATH


def research_key(root, snap, *, legacy=False):
    paths = [".github", "config", "data/taxonomy", "pyproject.toml", "uv.lock", "src"]
    paths.extend(path for path in snap.paper_paths if PAPER_PATH.fullmatch(path))
    tree = subprocess.check_output(["git", "ls-tree", "-rz", "HEAD", "--", *sorted(paths)], cwd=root)
    excluded = {b"src/cwm/review/approval.py", b"src/cwm/review/inputs.py"}
    files = [row for row in tree.split(b"\0") if row and row.partition(b"\t")[2] not in excluded]
    inputs = digest([row.hex() for row in files])
    # Transition for new papers reviewed on 92a77b5. Match the entire audited
    # input set before reconstructing its old, non-recursive Git listing.
    if legacy:
        if inputs != "7d89d2199835c4a924fa0b3957757c945a570b1a4f85dc69ba441bed4d37d27b":
            return None
        old = subprocess.check_output(["git", "ls-tree", "-z", "HEAD", "--", *sorted(paths)], cwd=root)
        inputs = b"\0".join(
            b"040000 tree 01c9f11fe51c5068f37f02213dac398711233c93\tsrc" if row.endswith(b"\tsrc") else row
            for row in old.split(b"\0")
        ).hex()
    return digest([inputs, sorted(snap.paper_blobs), snap.suggestions, snap.contributor])
