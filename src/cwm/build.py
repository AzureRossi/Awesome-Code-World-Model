"""Validate paper sources and generate repository documents and a static site."""

import json
import os
import re
import subprocess
from dataclasses import asdict, dataclass
from functools import cached_property

from cwm import ROOT
from cwm.catalog.core import derive_catalog, load_catalog, load_citation, validate_catalog
from cwm.catalog.fields import field_catalog
from cwm.publishing import metrics
from cwm.publishing.render import build_site, deployment_repository, render_readme, view_model
from cwm.schema.common import REPOSITORY_NAME_PATTERN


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
            re.fullmatch(r"data/(?:papers/[a-z0-9-]+\.yaml|news\.yaml|metrics\.json)", path) for path in paths
        )
    )


class InvalidCatalog(ValueError):
    def __init__(self, errors):
        self.errors = errors
        super().__init__(json.dumps([asdict(e) for e in errors], ensure_ascii=False))


@dataclass(frozen=True)
class Collection:
    catalog: dict
    vocabularies: dict
    citation: dict
    repository: str
    allow_draft: bool

    @cached_property
    def public_catalog(self):
        if self.allow_draft:
            raise ValueError("Publication requires strict validation")
        return derive_catalog(self.catalog)


def load(repository=None, *, allow_draft=False):
    """Load and validate one revision for the requested operation."""
    citation = load_citation(ROOT)
    repository = repository or deployment_repository(citation)
    if not re.fullmatch(REPOSITORY_NAME_PATTERN, repository):
        raise ValueError("--repository must be owner/name")
    catalog, vocabularies = load_catalog(citation=citation)
    errors = validate_catalog(catalog, vocabularies, allow_draft=allow_draft)
    if errors:
        raise InvalidCatalog(errors)
    return Collection(catalog, vocabularies, citation, repository, allow_draft)


def query_data():
    source = load()
    return {
        "catalog": metrics.project(source.public_catalog, metrics.load(), history=False),
        "vocabularies": {**source.vocabularies, "fields": field_catalog()},
    }


def sync_readme(source, *, check=False, base=None):
    view = view_model(source.public_catalog, source.vocabularies, source.repository, citation=source.citation)
    content = render_readme(view)
    path = ROOT / "README.md"
    if path.exists() and path.read_text() == content:
        return
    if not check:
        path.write_text(content)
        return
    message = "README.md is out of date. Run uv run cwm sync-readme."
    if base and data_only_revision(base):
        return message
    raise ValueError(message)


def publish(source, out=None, *, mock=False):
    deployed = (
        os.getenv("CWM_PUBLISHED_SHA") == os.getenv("GITHUB_SHA")
        and os.getenv("GITHUB_SHA")
        and os.getenv("GITHUB_REF") == "refs/heads/main"
        and os.getenv("GITHUB_ACTIONS") == "true"
    )
    catalog = {**source.public_catalog, "publication": "published" if deployed else "preview"}
    if mock and deployed:
        raise ValueError("Mock metrics are restricted to local preview")
    data = metrics.mock_metrics(catalog["papers"]) if mock else metrics.load()
    catalog = metrics.project(catalog, data)
    if mock:
        catalog["mock_metrics"] = True
    build_site(
        catalog,
        source.vocabularies,
        source.repository,
        out or ROOT / "dist",
        citation=source.citation,
    )
