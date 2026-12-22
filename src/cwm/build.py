"""Validate paper sources and generate repository documents and a static site."""

import json
import os
import re
import subprocess
from dataclasses import asdict, dataclass
from functools import cached_property

from cwm import ROOT
from cwm.catalog.core import ValidationError, derive_catalog, load_catalog, load_collection, validate_catalog
from cwm.catalog.schema import SchemaLoadError, load_schema
from cwm.publishing.render import build_site, deployment_repository, render_documents, view_model


def data_only_revision(base):
    """Identify approved data-only changes for deferred generated-doc synchronization."""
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
            re.fullmatch(r"data/(?:papers/[a-z0-9-]+\.yaml|taxonomy/[a-z0-9-]+\.yaml|news\.yaml)", path)
            for path in paths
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
    metadata: dict
    schema: dict
    repository: str
    allow_draft: bool

    @cached_property
    def public_catalog(self):
        if self.allow_draft:
            raise ValueError("Publication requires strict validation")
        return derive_catalog(self.catalog)


def load(repository=None, *, allow_draft=False):
    """Load and validate one revision for the requested operation."""
    metadata = load_collection(ROOT)
    repository = repository or deployment_repository(metadata, ROOT)
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise ValueError("--repository must be owner/name")
    catalog, vocabularies = load_catalog(collection=metadata)
    try:
        schema = load_schema()
        errors = validate_catalog(catalog, vocabularies, allow_draft=allow_draft, schema=schema)
    except SchemaLoadError as exc:
        errors = [ValidationError("schema/", "", "schema", str(exc), "Check the YAML schema modules.")]
    if errors:
        raise InvalidCatalog(errors)
    return Collection(catalog, vocabularies, metadata, schema, repository, allow_draft)


def query_data():
    source = load()
    return {"catalog": source.public_catalog, "vocabularies": source.vocabularies}


def stale_documents(source):
    view = view_model(
        source.public_catalog, source.vocabularies, source.repository, collection=source.metadata
    )
    return {
        path: content
        for path, content in render_documents(view).items()
        if not path.exists() or path.read_text() != content
    }


def sync_documents(source):
    for path, content in stale_documents(source).items():
        path.write_text(content)


def check_documents(source, base=None):
    stale = stale_documents(source)
    if not stale:
        return
    message = "Generated documents out of date: " + ", ".join(str(path.relative_to(ROOT)) for path in stale)
    if not base or not data_only_revision(base):
        raise ValueError(message)
    return message


def publish(source, out=None, *, github_stars=False, community_signals=False, signal_cache=None):
    deployed = (
        os.getenv("CWM_PUBLISHED_SHA") == os.getenv("GITHUB_SHA")
        and os.getenv("GITHUB_SHA")
        and os.getenv("GITHUB_REF_PROTECTED") == "true"
        and os.getenv("GITHUB_REF") == "refs/heads/main"
        and os.getenv("GITHUB_ACTIONS") == "true"
    )
    catalog = {**source.public_catalog, "publication": "verified" if deployed else "preview"}
    if github_stars or community_signals:
        from cwm.publishing.stars import enrich_stars

        catalog = enrich_stars(catalog, os.getenv("GITHUB_TOKEN"), signal_cache, include_hf=community_signals)
    build_site(
        catalog,
        source.vocabularies,
        source.repository,
        out or ROOT / "dist",
        collection=source.metadata,
        schema=source.schema,
    )
