"""Inventory technical facts and inspect an external correction against the full catalog."""

import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from cwm.catalog.core import ValidationError, decode_paper_yaml, load_catalog, paper_file, validate_catalog
from cwm.catalog.coverage import MODULE_FIELDS, coverage_counts, transition_errors
from cwm.catalog.facts import affected_evaluations
from cwm.catalog.fields import source_fields
from cwm.catalog.format_papers import same_values
from cwm.catalog.yaml_source import PaperDataError, read_bytes
from cwm.errors import fail


def field_paths():
    """Source paths from the same field catalog used for search and display."""
    for field in source_fields().values():
        path = []
        for part in field["path"].split("."):
            path.append(part)
            if ".".join(p for p in path if p != "[]") in field["collections"]:
                path.append("[]")
        yield tuple(path)


def has_path(value, path):
    if not path:
        return True
    first, *rest = path
    if first == "[]":
        return isinstance(value, list) and any(has_path(item, rest) for item in value)
    return isinstance(value, dict) and first in value and has_path(value[first], rest)


def inventory(papers, modules, *, paper_details=False):
    """Presence counts include explicit null/unknown values; coverage is a separate judgment."""
    counts = coverage_counts(papers)
    result = {"papers": len(papers), "coverage": {module: counts[module] for module in modules}}
    fields = set().union(*(set(MODULE_FIELDS[module]) for module in modules))
    result["field_presence"] = {
        ".".join(path): sum(has_path(paper, path) for paper in papers)
        for path in field_paths()
        if any(
            ".".join(part for part in path if part != "[]") == field
            or ".".join(part for part in path if part != "[]").startswith(field + ".")
            for field in fields
        )
    }
    if paper_details:
        result["records"] = [
            {
                "id": paper["id"],
                "title": paper["title"],
                "source": paper["verification"]["source"],
                "track": paper.get("track"),
                "contributions": paper.get("contributions", []),
                "modules": {
                    module: {
                        "coverage": paper.get("module_coverage", {}).get(module),
                        "recorded_fields": [
                            field for field in MODULE_FIELDS[module] if has_path(paper, field.split("."))
                        ],
                        "unrecorded_fields": [
                            field for field in MODULE_FIELDS[module] if not has_path(paper, field.split("."))
                        ],
                    }
                    for module in modules
                },
            }
            for paper in papers
        ]
    return result


def inspect_proposal(catalog, vocabularies, source):
    """Compare a draft with its formal record; do not modify the catalog or approve facts."""
    content = read_bytes(source)
    proposed = decode_paper_yaml(content)
    before = next((p for p in catalog["papers"] if p["id"] == proposed.get("id")), None)
    if before is None:
        raise ValueError("Enrichment requires an existing permanent paper ID")
    if "resource_status" in proposed:
        raise ValueError("The proposal must contain source fields only")
    if proposed.get("added") != before["added"]:
        raise ValueError("Preserve the original added date")

    def candidate(record):
        # Validation uses all other formal records and checks incoming references too.
        return {**catalog, "papers": [record if p["id"] == before["id"] else p for p in catalog["papers"]]}

    errors = validate_catalog(candidate(proposed), vocabularies, allow_draft=True)
    transitions = transition_errors(before, proposed, allow_draft=True) if not errors else []
    result = {
        "id": before["id"],
        "draft_sha256": hashlib.sha256(content).hexdigest(),
        "changes": {
            field: {
                "before": {"present": field in before, "value": before.get(field)},
                "proposed": {"present": field in proposed, "value": proposed.get(field)},
            }
            for field in sorted(before.keys() | proposed.keys())
            if field not in before or field not in proposed or not same_values(before[field], proposed[field])
        },
        "validation_errors": [asdict(error) for error in errors],
        "transition_errors": transitions,
        "requires_human_approval": True,
    }
    if not errors and not transitions:
        result["affected_evaluations"] = affected_evaluations(catalog["papers"], before, proposed)
        # Check the strict publication contract in memory; no approval is granted.
        strict = validate_catalog(candidate(proposed), vocabularies)
        if not strict:
            strict.extend(
                ValidationError(
                    paper_file(proposed["id"]),
                    "module_coverage",
                    "transition",
                    message,
                    "Supply the required scope and evidence before publication.",
                )
                for message in transition_errors(before, proposed)
            )
        result["publication_validation_errors"] = [asdict(error) for error in strict]
    return result


def run(*, paper: list[str] | None = None, module: list[str] | None = None, proposal: Path | None = None):
    if module and set(module) - set(MODULE_FIELDS):
        fail("Unknown module. Choose from " + ", ".join(MODULE_FIELDS))
    if proposal and (paper or module):
        fail("--proposal is independent of inventory filters")
    try:
        catalog, vocabularies = load_catalog()
        errors = validate_catalog(catalog, vocabularies)
        if errors:
            raise ValueError("Repair the formal catalog before preparing enrichments")
        if proposal:
            result = inspect_proposal(catalog, vocabularies, proposal)
        else:
            papers = catalog["papers"]
            if paper:
                missing = set(paper) - {p["id"] for p in papers}
                if missing:
                    raise ValueError("Unknown paper IDs: " + ", ".join(sorted(missing)))
                papers = [p for p in papers if p["id"] in paper]
            result = inventory(papers, module or MODULE_FIELDS, paper_details=bool(paper or module))
    except (OSError, PaperDataError, ValueError) as exc:
        fail(str(exc), 1)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(
        any(
            result.get(field)
            for field in ("validation_errors", "transition_errors", "publication_validation_errors")
        )
    )
