"""Repository backend."""

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def git_head(root: Path) -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()


def git_dirty(root: Path) -> bool:
    return bool(subprocess.check_output(["git", "status", "--porcelain", "-z"], cwd=root))
