"""Export the standard, self-contained validation schemas from source models."""

import json
from copy import deepcopy
from functools import cache
from pathlib import Path

from jsonschema import Draft202012Validator
from pydantic import TypeAdapter

from cwm.errors import fail
from cwm.schema import Paper
from cwm.schema.taxonomy import TaxonomyTab, TaxonomyTopic


@cache
def paper_schema():
    """Shared validation schema for field discovery and publication. Treat as read-only."""
    return Paper.model_json_schema(mode="validation")


def load_schema():
    schema = deepcopy(paper_schema())
    Draft202012Validator.check_schema(schema)
    return schema


def taxonomy_schema():
    schema = TypeAdapter(TaxonomyTab | TaxonomyTopic).json_schema(mode="validation")
    Draft202012Validator.check_schema(schema)
    return schema


def schema_json(schema):
    return json.dumps(schema, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def run(*, out: Path | None = None):
    schema = load_schema()
    taxonomy_schema()
    from cwm.catalog.records import vocabulary_issues
    from cwm.catalog.vocabularies import vocabularies

    if problems := list(vocabulary_issues(vocabularies())):
        fail("; ".join(str(issue) for issue in problems))
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(schema_json(schema), encoding="utf-8", newline="\n")
