"""Common catalog diagnostics and paper paths."""

from dataclasses import dataclass


@dataclass(frozen=True)
class CatalogIssue:
    file: str
    field: str
    code: str
    message: str
    hint: str

    def __str__(self):
        return f"{self.file}: {self.field} [{self.code}] {self.message} — {self.hint}"


def paper_file(identifier):
    return f"data/papers/{identifier}.yaml"
