"""Load the paper sources and collect schema and cross-record validation errors."""

import json
import re
from datetime import date
from pathlib import Path

from ruamel.yaml import YAML, YAMLError

from cwm import ROOT
from cwm.catalog import CatalogIssue
from cwm.catalog.coverage import coverage_counts
from cwm.catalog.taxonomy import parse_taxonomy
from cwm.catalog.vocabularies import vocabularies as source_vocabularies
from cwm.catalog.yaml_source import (
    PaperDataError,
    decode_yaml,
    read_bytes,
    regular_directory,
    regular_file,
)
from cwm.schema.common import PAPER_ID_PATTERN, REPOSITORY_NAME_PATTERN


def normalize_dates(value, key=None):
    """Normalize explicitly typed YAML dates, including dates in new evidence objects."""
    if type(value) is date and key in (
        "published",
        "updated",
        "added",
        "resources_checked",
        "checked",
        "released_on",
        "date",
    ):
        return value.isoformat()
    if isinstance(value, list):
        return [normalize_dates(item) for item in value]
    if isinstance(value, dict):
        return {field: normalize_dates(item, field) for field, item in value.items()}
    return value


def decode_paper_yaml(content):
    """Parse a bounded paper mapping and ensure JSON-compatible source values."""
    _, record = decode_yaml(content)
    record = normalize_dates(record)
    if not isinstance(record, dict):
        raise PaperDataError("Expected a paper mapping")
    try:
        json.dumps(record, allow_nan=False)
    except (TypeError, ValueError, RecursionError) as exc:
        raise PaperDataError("Paper values must be JSON-compatible") from exc
    return record


def resource_status(record):
    evidence = list(
        dict.fromkeys(
            r["url"]
            for r in record.get("resources", [])
            if isinstance(r, dict)
            and r.get("kind") not in ("paper", "hf_paper")
            and isinstance(r.get("url"), str)
        )
    )
    checked = record.get("resources_checked")
    return {
        "status": "available" if evidence else "not_found" if checked else "unknown",
        "checked": checked,
        "evidence": evidence,
        "basis": record.get("resources_note", ""),
    }


def load_citation(root=ROOT):
    """Read only the CFF fields needed by the catalog and the site."""
    try:
        cff = YAML(typ="safe", pure=True).load(Path(root) / "CITATION.cff")
        if not re.fullmatch(r"https://github\.com/" + REPOSITORY_NAME_PATTERN, cff["repository-code"]):
            raise ValueError("expected a GitHub repository-code URL")
        if not cff["authors"] or not cff["abstract"].strip() or not cff["title"].strip():
            raise ValueError("missing title, authors or abstract")
        for author in cff["authors"]:
            if not author["given-names"].strip() or not author["family-names"].strip():
                raise ValueError("missing author name")
        date.fromisoformat(str(cff["date-released"]))
    except (YAMLError, KeyError, AttributeError, TypeError, ValueError) as exc:
        raise PaperDataError(f"CITATION.cff: {exc}") from exc
    return cff


def read_sources(root=ROOT, *, citation=None):
    """Load source facts and structurally checked editorial selections without public projections."""
    root = Path(root)
    if not regular_directory(root / "data"):
        raise PaperDataError("data: expected an ordinary data directory")
    errors = []
    vocabularies = source_vocabularies()
    if citation is None:
        citation = load_citation(root)
    papers = []
    directory = root / "data/papers"
    if not regular_directory(directory):
        errors.append(
            CatalogIssue(
                "data/papers",
                "",
                "filename",
                "Expected an ordinary paper source directory",
                "Restore the paper directory.",
            )
        )
        paths = []
    else:
        paths = sorted(directory.iterdir())
    for path in paths:
        file = str(path.relative_to(root))
        if not regular_file(path) or not re.fullmatch(rf"{PAPER_ID_PATTERN}\.yaml", path.name):
            errors.append(
                CatalogIssue(
                    file,
                    "",
                    "filename",
                    "Expected an ordinary permanent paper YAML file",
                    "Use data/papers/<id>.yaml.",
                )
            )
            continue
        try:
            # Dates are source strings, including hand-written unquoted ISO dates.
            record = decode_paper_yaml(read_bytes(path))
        except (OSError, PaperDataError) as exc:
            errors.append(CatalogIssue(file, "", "yaml", str(exc), "Repair the YAML syntax."))
            continue
        if "resource_status" in record:
            errors.append(
                CatalogIssue(
                    file,
                    "resource_status",
                    "derived",
                    "Derived field belongs in the generated catalog",
                    "Remove it from the YAML source.",
                )
            )
        if record.get("id") != path.stem:
            errors.append(
                CatalogIssue(
                    file,
                    "id",
                    "filename",
                    "ID must match filename",
                    "Correct the ID to match the permanent filename.",
                )
            )
        papers.append(record)
    days = [
        d
        for p in papers
        for d in (
            p.get("added"),
            p.get("verification", {}).get("checked") if isinstance(p.get("verification"), dict) else None,
        )
        if isinstance(d, str)
    ]
    papers.sort(key=lambda p: (str(p.get("published") or ""), str(p.get("id") or "")), reverse=True)
    taxonomy, issues = parse_taxonomy(root, papers)
    errors.extend(issues)
    catalog = {
        "curated_at": max(days, default=""),
        "description": citation["abstract"],
        "papers": papers,
        "taxonomy": taxonomy,
    }
    return catalog, vocabularies, errors


def load_catalog(root=ROOT, *, citation=None):
    catalog, vocabularies, errors = read_sources(root, citation=citation)
    if errors:
        raise PaperDataError(f"{errors[0].file}: {errors[0].message}")
    return catalog, vocabularies


def derive_catalog(catalog):
    """Derive public metadata once, after successful source validation."""
    papers = [{**paper, "resource_status": resource_status(paper)} for paper in catalog["papers"]]
    return {**catalog, "papers": papers, "module_coverage": coverage_counts(papers)}


def bounded_yaml(content):
    """Reject recursive/expanded YAML, excessive depth, duplicate keys and unsafe tags."""
    from cwm.catalog.format_papers import format_paper, yaml_engine

    try:
        record = decode_paper_yaml(content)
        text = content.decode("utf-8")
        if "resource_status" in record:
            raise PaperDataError("Derived fields cannot occur in paper source YAML")
        canonical = format_paper(yaml_engine().load(text), original_text=text)
        if canonical != text:
            raise PaperDataError("Paper YAML is not formatted; run uv run cwm format --write")
        return record
    except PaperDataError:
        raise
    except (YAMLError, RecursionError, ValueError) as exc:
        raise PaperDataError(f"Invalid paper YAML ({type(exc).__name__})") from exc
