"""Inspect an external correction against the full catalog."""

import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from cwm.catalog import CatalogIssue, paper_file
from cwm.catalog.coverage import changed_fields, transition_errors
from cwm.catalog.loader import decode_paper_yaml
from cwm.catalog.records import affected_evaluations
from cwm.catalog.validate import validate_catalog
from cwm.catalog.yaml_source import read_bytes
from cwm.errors import CwmError


def inspect_proposal(catalog, vocabularies, source):
    """Compare a draft with its formal record; do not modify the catalog or approve facts."""
    content = read_bytes(source)
    proposed = decode_paper_yaml(content)
    before = next((p for p in catalog["papers"] if p["id"] == proposed.get("id")), None)
    if before is None:
        raise CwmError("Enrichment requires an existing permanent paper ID")
    if "resource_status" in proposed:
        raise CwmError("The proposal must contain source fields only")
    if proposed.get("added") != before["added"]:
        raise CwmError("Preserve the original added date")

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
            for field in sorted(changed_fields(before, proposed))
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
                CatalogIssue(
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


def check_proposal(file: Path, /):
    from cwm.build import load

    data = load()
    result = inspect_proposal(data.catalog, data.vocabularies, file)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(
        any(
            result.get(field)
            for field in ("validation_errors", "transition_errors", "publication_validation_errors")
        )
    )
