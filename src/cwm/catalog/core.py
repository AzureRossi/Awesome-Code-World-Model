"""Load the paper sources and collect schema and cross-record validation errors."""

import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from pydantic import ValidationError as ModelValidationError

from cwm import ROOT
from cwm.catalog.coverage import coverage_counts
from cwm.catalog.curation import parse_curation, reference_issues
from cwm.catalog.facts import (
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
from cwm.catalog.vocabularies import vocabularies as source_vocabularies
from cwm.catalog.yaml_source import PaperDataError, decode_yaml, read_bytes
from cwm.schema import DraftPaper, Paper
from cwm.schema.common import HTTPS_URL_PATTERN, REPOSITORY_NAME_PATTERN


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


def load_citation(root=ROOT):
    """Read only the CFF fields needed by the catalog and the site."""
    _, cff = decode_yaml(read_bytes(Path(root) / "CITATION.cff"))
    try:
        if not re.fullmatch(r"https://github\.com/" + REPOSITORY_NAME_PATTERN, cff["repository-code"]):
            raise ValueError("expected a GitHub repository-code URL")
        if not cff["authors"] or not cff["abstract"].strip() or not cff["title"].strip():
            raise ValueError("missing title, authors or abstract")
        for author in cff["authors"]:
            if not author["given-names"].strip() or not author["family-names"].strip():
                raise ValueError("missing author name")
        date.fromisoformat(str(cff["date-released"]))
    except (KeyError, AttributeError, TypeError, ValueError) as exc:
        raise PaperDataError(f"CITATION.cff: {exc}") from exc
    return cff


def load_catalog(root=ROOT, *, citation=None):
    """Load source facts and structurally checked editorial selections without public projections."""
    root = Path(root)
    if (root / "data").is_symlink() or not (root / "data").is_dir():
        raise PaperDataError("data: expected an ordinary data directory")
    errors = []
    vocabularies = source_vocabularies()
    if citation is None:
        citation = load_citation(root)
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
    curation, issues = parse_curation(root, papers)
    errors.extend(ValidationError(*issue, "Correct the editorial taxonomy source.") for issue in issues)
    catalog = {
        "curated_at": max(days, default=""),
        "description": citation["abstract"],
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


def validate_catalog(catalog, vocabularies, allow_draft=False):
    errors = list(catalog.get("_errors", []))
    model = DraftPaper if allow_draft else Paper
    vocabulary_errors = list(vocabulary_issues(vocabularies))
    for field, code, message in vocabulary_errors:
        errors.append(
            ValidationError(
                "src/cwm/schema/terms/",
                field,
                code,
                message,
                "Check the vocabulary and task group definitions.",
            )
        )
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
        schema_errors = []
        try:
            validated = model.model_validate(raw)
        except ModelValidationError as exc:
            schema_errors = exc.errors(include_url=False, include_input=False)
            for error in schema_errors:
                location = error["loc"]
                # Evidence permits one source or an ordered list. Pydantic includes
                # its union branch names in loc; public diagnostics use source paths.
                if "evidence" in location:
                    index = location.index("evidence") + 1
                    branch = location[index : index + 1]
                    if branch and (branch[0] == "Evidence" or str(branch[0]).startswith("function-after[")):
                        source = raw
                        for part in location[:index]:
                            source = source[part]
                        if isinstance(source, (dict, list)) and (
                            isinstance(source, dict) != (branch[0] == "Evidence")
                        ):
                            continue
                        location = location[:index] + location[index + 1 :]
                code = "schema"
                if error["type"] in {"finite_number", "less_than_equal"} and "scale" in error["loc"]:
                    code = "scale"
                elif error["type"] == "finite_number" and "sampling_ratio" in error["loc"]:
                    code = "ratio"
                elif error["type"] == "reachability_date":
                    code = "date"
                elif error["type"] == "https_url" or error.get("ctx", {}).get("pattern") == HTTPS_URL_PATTERN:
                    code = "url"
                check(
                    False,
                    ".".join(map(str, location)),
                    code,
                    error["msg"],
                    "See the source models in src/cwm/schema/ and the exported schema.json.",
                )
        identifier = p.get("id")
        if isinstance(identifier, str):
            check(identifier not in seen_ids, "id", "duplicate", f"Duplicate id: {identifier}")
            seen_ids.add(identifier)
        if schema_errors:
            continue
        valid_records.append(p)
        checked = validated.verification.checked
        work_keys = set(paper_keys(p))
        check(
            not validated.published or validated.published <= checked,
            "published",
            "date",
            "Date is later than verification",
        )
        check(
            bool(validated.published) == (validated.date_basis != "unknown"),
            "date_basis",
            "date",
            "Date basis and publication date disagree",
        )
        check(
            validated.date_basis != "arxiv_first_submission"
            or any(key.startswith("arxiv:") for key in work_keys),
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
        resources = p.get("resources", [])
        resources_by_id = {r["id"]: r for r in resources}
        resource_urls = [r["url"] for r in resources]
        for i, record in enumerate(p.get("publications", [])):
            path = f"publications.{i}"
            publication_keys = {
                key for kind, value, _ in identifier_fields(record) if (key := identifier_key(value, kind))
            }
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
                if validated.published:
                    check(
                        publication_date >= validated.published,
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
                        not validated.published or record["updated"] >= validated.published,
                        f"{path}.updated",
                        "date",
                        "Update date predates the first public release",
                    )
            if (
                any(key.startswith("arxiv:") for key in publication_keys)
                and validated.date_basis == "arxiv_first_submission"
                and record["type"] == "preprint"
                and publication_date
            ):
                check(
                    publication_date == validated.published,
                    f"{path}.date",
                    "date",
                    "arXiv first submission and first public date disagree",
                )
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
            validate_facts(p, vocabularies, check, strict=not allow_draft)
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


def bounded_yaml(content):
    """Reject recursive/expanded YAML, excessive depth, duplicate keys and unsafe tags."""
    from cwm.catalog.format_papers import format_paper, yaml_engine

    try:
        record = decode_paper_yaml(content)
        text = content.decode("utf-8")
        if "resource_status" in record:
            raise PaperDataError("Derived fields cannot occur in paper source YAML")
        canonical = format_paper(yaml_engine().load(text))
        if canonical != text:
            raise PaperDataError("Paper YAML is not formatted; run uv run cwm format --write")
        return record
    except (PaperDataError, UnicodeError, RecursionError, TypeError, ValueError) as exc:
        if isinstance(exc, PaperDataError):
            raise
        raise PaperDataError(f"Invalid paper YAML ({type(exc).__name__})") from None
    except Exception as exc:
        # ruamel.yaml has its own parser exceptions; keep untrusted text out of logs.
        raise PaperDataError(f"Paper formatting failed ({type(exc).__name__})") from None
