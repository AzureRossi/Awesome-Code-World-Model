"""Load the paper sources and collect schema and cross-record validation errors."""

import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from jsonschema import Draft202012Validator, FormatChecker

from cwm import ROOT
from cwm.catalog.coverage import coverage_counts
from cwm.catalog.curation import parse_curation, reference_issues
from cwm.catalog.facts import (
    MISSING_TERMS,
    comparison_reference_issues,
    evaluation_reference_issues,
    validate_facts,
    vocabulary_issues,
)
from cwm.catalog.identifiers import (
    collect_identifiers,
    identifier_fields,
    identifier_key,
    identifier_url,
    paper_keys,
    publication_links,
)
from cwm.catalog.schema import load_schema
from cwm.catalog.yaml_source import PaperDataError, decode_yaml, read_bytes


@dataclass
class ValidationError:
    file: str
    field: str
    code: str
    message: str
    hint: str


def paper_file(identifier):
    return f"data/papers/{identifier}.yaml"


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


def load_collection(root=ROOT):
    """Read shared collection metadata independently of the deployment repository."""
    _, metadata = decode_yaml(read_bytes(Path(root) / "data/collection.yaml"))
    if not isinstance(metadata, dict) or set(metadata) - {
        "upstream_repository",
        "description",
        "citation",
        "curated_at",
    }:
        raise PaperDataError("data/collection.yaml: invalid collection fields")
    upstream = metadata.get("upstream_repository")
    if not isinstance(upstream, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", upstream):
        raise PaperDataError("data/collection.yaml: expected upstream_repository as owner/name")
    citation = metadata.get("citation")
    if (
        not isinstance(citation, dict)
        or set(citation) != {"key", "title", "author", "journal", "year"}
        or type(citation["year"]) is not int
        or not 1000 <= citation["year"] <= 9999
    ):
        raise PaperDataError("data/collection.yaml: invalid citation fields or year")
    for key in ("description", "key", "title", "author", "journal"):
        value = metadata.get(key) if key == "description" else citation[key]
        if not isinstance(value, str) or not value.strip():
            raise PaperDataError(f"data/collection.yaml: expected text for {key}")
    if "curated_at" in metadata:
        try:
            metadata["curated_at"] = date.fromisoformat(str(metadata["curated_at"])).isoformat()
        except ValueError as exc:
            raise PaperDataError("data/collection.yaml: invalid curated_at date") from exc
    return metadata


def load_catalog(root=ROOT, *, collection=None):
    """Load source facts and structurally checked editorial selections without public projections."""
    root = Path(root)
    if (root / "data").is_symlink() or not (root / "data").is_dir():
        raise PaperDataError("data: expected an ordinary data directory")
    errors = []
    try:
        _, vocabularies = decode_yaml(read_bytes(root / "data/vocabularies.yaml"))
    except (OSError, PaperDataError) as exc:
        errors.append(
            ValidationError("data/vocabularies.yaml", "", "yaml", str(exc), "Repair the vocabulary source.")
        )
        vocabularies = {}
    if collection is None:
        collection = load_collection(root)
    papers = []
    directory = root / "data/papers"
    if directory.is_symlink() or not directory.is_dir():
        errors.append(
            ValidationError(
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
        if (
            path.is_symlink()
            or not path.is_file()
            or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*\.yaml", path.name)
        ):
            errors.append(
                ValidationError(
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
            errors.append(ValidationError(file, "", "yaml", str(exc), "Repair the YAML syntax."))
            continue
        if "resource_status" in record:
            errors.append(
                ValidationError(
                    file,
                    "resource_status",
                    "derived",
                    "Derived field belongs in the generated catalog",
                    "Remove it from the YAML source.",
                )
            )
        if record.get("id") != path.stem:
            errors.append(
                ValidationError(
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
    curation, issues = parse_curation(root)
    errors.extend(ValidationError(*issue, "Correct the editorial taxonomy source.") for issue in issues)
    catalog = {
        "curated_at": collection.get("curated_at") or max(days, default=""),
        "description": collection["description"],
        "papers": papers,
        "curation": curation,
    }
    if errors:
        catalog["_errors"] = errors
    return catalog, vocabularies


def derive_catalog(catalog):
    """Derive public metadata once, after successful source validation."""
    papers = [{**paper, "resource_status": resource_status(paper)} for paper in catalog["papers"]]
    return {**catalog, "papers": papers, "module_coverage": coverage_counts(papers)}


def secure_url(value):
    try:
        parsed = urlsplit(value)
        return (
            parsed.scheme == "https"
            and bool(parsed.hostname)
            and parsed.username is None
            and "\\" not in value
            and not any(c.isspace() or ord(c) < 32 for c in value)
            and (parsed.port is None or parsed.port > 0)
        )
    except ValueError:
        return False


def validate_catalog(catalog, vocabularies, allow_draft=False, *, schema=None):
    errors = list(catalog.get("_errors", []))
    schema = schema if schema is not None else load_schema()
    if allow_draft:
        schema = {**schema, "required": [k for k in schema["required"] if k not in ("summary", "scope")]}
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    vocabulary_errors = list(vocabulary_issues(vocabularies))
    for field, code, message in vocabulary_errors:
        errors.append(
            ValidationError(
                "data/vocabularies.yaml",
                field,
                code,
                message,
                "Check the vocabulary and task group definitions.",
            )
        )
    dimensions = {d["id"]: d for d in vocabularies["dimensions"]} if not vocabulary_errors else {}
    seen_ids = set()
    valid_records = []
    for p in catalog["papers"]:
        file = paper_file(p.get("id", "?"))

        def check(
            condition, field, code, message, hint="Correct the field using the schema and primary sources."
        ):
            if not condition:
                errors.append(ValidationError(file, field, code, message, hint))

        raw = {k: v for k, v in p.items() if k != "resource_status"}
        schema_errors = list(validator.iter_errors(raw))
        for error in schema_errors:
            check(
                False,
                ".".join(map(str, error.absolute_path)),
                "schema",
                error.message,
                "See schema/paper.schema.yaml and its modules.",
            )
        verification = p.get("verification")
        identifier = p.get("id")
        if isinstance(identifier, str):
            check(identifier not in seen_ids, "id", "duplicate", f"Duplicate id: {identifier}")
            seen_ids.add(identifier)
        if schema_errors:
            continue
        valid_records.append(p)
        if not vocabulary_errors and "scope" in p:
            check(p["scope"] in vocabularies["scopes"], "scope", "vocabulary", "Unknown scope")
        if not vocabulary_errors and "dimensions" in p:
            for key, values in p["dimensions"].items():
                check(
                    key in dimensions and set(values) <= set(dimensions[key]["values"]),
                    f"dimensions.{key}",
                    "vocabulary",
                    "Unknown dimension or value",
                )
                check(
                    not MISSING_TERMS.intersection(values) or len(values) == 1,
                    f"dimensions.{key}",
                    "contradiction",
                    "A missing state cannot coexist with other values for the same field",
                )
        checked = verification["checked"]
        work_keys = set(paper_keys(p))
        check(
            not p["published"] or p["published"] <= checked,
            "published",
            "date",
            "Date is later than verification",
        )
        check(
            bool(p["published"]) == (p["date_basis"] != "unknown"),
            "date_basis",
            "date",
            "Date basis and publication date disagree",
        )
        check(
            p["date_basis"] != "arxiv_first_submission" or any(key.startswith("arxiv:") for key in work_keys),
            "date_basis",
            "date",
            "An arXiv first-submission date requires an arXiv identifier",
        )
        if not allow_draft and any(key.startswith("arxiv:") for key in work_keys):
            check(
                bool(p.get("publications")),
                "publications",
                "identity",
                "A paper with an arXiv identity must have a publication record",
            )
        if "summary" in p:
            check(bool(p["summary"].strip()), "summary", "empty", "Summary must contain text")
        benchmarks = p.get("benchmarks", [])
        for i, b in enumerate(benchmarks):
            check(
                all(value.strip() for value in b.values()),
                f"benchmarks.{i}",
                "empty",
                "Benchmark fields must contain text",
            )
            check(secure_url(b["source"]), f"benchmarks.{i}.source", "url", "Expected safe HTTPS URL")
        resources = p.get("resources", [])
        links = [("verification.source", verification["source"])]
        links.extend(
            (f"resources.{i}.{key}", r[key]) for i, r in enumerate(resources) for key in ("url", "provenance")
        )
        resources_by_id = {r["id"]: r for r in resources}
        resource_urls = [r["url"] for r in resources]
        for i, record in enumerate(p.get("publications", [])):
            path = f"publications.{i}"
            publication_keys = {
                key for kind, value, _ in identifier_fields(record) if (key := identifier_key(value, kind))
            }
            for field in ("source", "provenance"):
                if record.get(field):
                    links.append((f"{path}.{field}", record[field]))
            if record.get("source"):
                source_key = identifier_key(record["source"])
                check(
                    not source_key or source_key in publication_keys,
                    f"{path}.source",
                    "identity",
                    "Record the stable publication identifier explicitly",
                )
                derived = {identifier_url(key) for key in publication_keys}
                check(
                    record["source"] not in derived,
                    f"{path}.source",
                    "duplicate",
                    "Derive canonical publication URLs from their identifiers",
                )
                check(
                    record["source"] not in resource_urls,
                    f"{path}.source",
                    "duplicate",
                    "Reference an existing resource by ID",
                )
            if record.get("resource"):
                resource = resources_by_id.get(record["resource"])
                check(
                    resource is not None, f"{path}.resource", "reference", "Unknown publication resource ID"
                )
                if resource:
                    resource_key = identifier_key(resource["url"])
                    check(
                        not resource_key or resource_key in publication_keys,
                        f"{path}.resource",
                        "identity",
                        "Record the stable publication identifier explicitly",
                    )
            publication_date = record.get("date")
            if publication_date:
                check(
                    publication_date <= checked,
                    f"{path}.date",
                    "date",
                    "Publication date is later than verification",
                )
                if p["published"]:
                    check(
                        publication_date >= p["published"],
                        f"{path}.date",
                        "date",
                        "Publication predates the first public release",
                    )
            if record.get("updated"):
                check(
                    record["updated"] <= checked,
                    f"{path}.updated",
                    "date",
                    "Update date is later than verification",
                )
                check(
                    not publication_date or record["updated"] >= publication_date,
                    f"{path}.updated",
                    "date",
                    "Update date predates publication",
                )
                if not publication_date:
                    check(
                        not p["published"] or record["updated"] >= p["published"],
                        f"{path}.updated",
                        "date",
                        "Update date predates the first public release",
                    )
            if (
                any(key.startswith("arxiv:") for key in publication_keys)
                and p["date_basis"] == "arxiv_first_submission"
                and record["type"] == "preprint"
                and publication_date
            ):
                check(
                    publication_date == p["published"],
                    f"{path}.date",
                    "date",
                    "arXiv first submission and first public date disagree",
                )
        for field, value in links:
            check(secure_url(value), field, "url", "Expected safe HTTPS URL")
        check(
            len(resource_urls) == len(set(resource_urls)),
            "resources",
            "duplicate",
            "Register each resource URL once per paper",
        )
        # A canonical citation URL is derived from the publication. An alternate PDF or independently sourced page is retained.
        citation_urls = set(publication_links(p))
        for i, resource in enumerate(resources):
            if resource["kind"] == "paper":
                key = identifier_key(resource["url"])
                check(
                    not key or key in work_keys,
                    f"resources.{i}.url",
                    "identity",
                    "Record the stable publication identifier explicitly",
                )
                if resource["url"] in citation_urls:
                    referenced = any(
                        pub.get("resource") == resource["id"] for pub in p.get("publications", [])
                    )
                    check(
                        referenced,
                        f"resources.{i}.url",
                        "duplicate",
                        "Use the publication link instead of duplicating it in resources",
                    )
        if "resource_status" in p:
            check(
                p["resource_status"] == resource_status(p),
                "resource_status",
                "resources",
                "Resource status and evidence disagree",
            )
        if not vocabulary_errors:
            validate_facts(p, vocabularies, check, secure_url, strict=not allow_draft)
    identity, identity_issues = collect_identifiers(
        [p for p in catalog["papers"] if isinstance(p.get("id"), str)]
    )
    for identifier, field, code, message in identity_issues:
        if (
            field != "id" or code != "duplicate"
        ):  # Duplicate IDs were checked independently of schema validity.
            errors.append(
                ValidationError(
                    paper_file(identifier), field, code, message, "Review the stable work identifiers."
                )
            )
    for identifier, field, code, message in comparison_reference_issues(
        valid_records, identity["by_external"]
    ):
        errors.append(
            ValidationError(
                paper_file(identifier),
                field,
                code,
                message,
                "Check the method citation in the same evaluation context.",
            )
        )
    for identifier, field, code, message in evaluation_reference_issues(valid_records):
        errors.append(
            ValidationError(
                paper_file(identifier), field, code, message, "Use an exact documented work and object ID."
            )
        )
    if "curation" in catalog:
        for file, field, code, message in reference_issues(catalog["curation"], catalog["papers"]):
            errors.append(
                ValidationError(
                    file, field, code, message, "Review the curated member against the paper source."
                )
            )
    return errors
