"""Validate paper sources and generate repository documents and a static site."""

import re
import subprocess
from dataclasses import dataclass
from functools import cached_property

from cwm import ROOT
from cwm.catalog.loader import derive_catalog, load_citation, read_sources
from cwm.catalog.validate import validate_records
from cwm.errors import CwmError
from cwm.publishing import metrics
from cwm.publishing.render import build_site, render_readme, upstream_repository, view_model
from cwm.schema.common import PAPER_ID_PATTERN, REPOSITORY_NAME_PATTERN


def data_only_revision(base):
    """Identify approved data-only changes for deferred README synchronization."""
    if not re.fullmatch(r"[a-f0-9]{40}", base):
        return False
    result = subprocess.run(
        ["git", "diff", "--no-renames", "--name-only", "-z", base, "--"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    paths = result.stdout.rstrip("\0").split("\0")
    return (
        result.returncode == 0
        and bool(paths)
        and all(
            re.fullmatch(rf"data/(?:papers/{PAPER_ID_PATTERN}\.yaml|news\.yaml|metrics\.json)", path)
            for path in paths
        )
    )


class InvalidCatalog(CwmError):
    def __init__(self, errors):
        self.errors = errors
        super().__init__("\n".join(map(str, errors)))


@dataclass(frozen=True)
class LoadedCatalog:
    catalog: dict
    vocabularies: dict
    citation: dict
    repository: str
    allow_draft: bool

    @cached_property
    def public_catalog(self):
        if self.allow_draft:
            raise CwmError("Publication requires strict validation")
        return derive_catalog(self.catalog)


def load(repository=None, *, allow_draft=False):
    """Load and validate one revision for the requested operation."""
    citation = load_citation(ROOT)
    repository = repository or upstream_repository(citation)
    if not re.fullmatch(REPOSITORY_NAME_PATTERN, repository):
        raise CwmError("--repository must be owner/name")
    catalog, vocabularies, errors = read_sources(citation=citation)
    errors.extend(validate_records(catalog["papers"], vocabularies, allow_draft=allow_draft))
    if errors:
        raise InvalidCatalog(errors)
    return LoadedCatalog(catalog, vocabularies, citation, repository, allow_draft)


def sync_readme(source, *, check=False, base=None):
    view = view_model(source.public_catalog, source.vocabularies, source.repository, citation=source.citation)
    documents = {
        ROOT / name: render_readme(view, template=f"{name}.j2") for name in ("README.md", "README.zh-CN.md")
    }
    stale = [path for path, content in documents.items() if not path.exists() or path.read_text() != content]
    if not check:
        for path in stale:
            path.write_text(documents[path])
        return
    if not stale:
        return
    names = ", ".join(path.name for path in stale)
    message = f"Generated documents out of date ({names}). Run uv run cwm sync-readme."
    if base and data_only_revision(base):
        return message
    raise CwmError(message)


def build_site_files(source, out=None, *, published=False):
    catalog = {**source.public_catalog, "publication": "published" if published else "preview"}
    catalog = metrics.project(catalog, metrics.load())
    build_site(
        catalog,
        source.vocabularies,
        source.repository,
        out or ROOT / "dist",
        citation=source.citation,
    )
