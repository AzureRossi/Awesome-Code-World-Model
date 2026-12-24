"""Validate paper models, publication histories and cross-record references."""

from pydantic import MISSING
from pydantic import ValidationError as ModelValidationError

from cwm.catalog import CatalogIssue, paper_file
from cwm.catalog.facts import PaperChecks
from cwm.catalog.identifiers import (
    collect_identifiers,
    identifier_fields,
    identifier_key,
    identifier_url,
    paper_keys,
    publication_links,
)
from cwm.catalog.loader import resource_status
from cwm.catalog.records import (
    comparison_reference_issues,
    evaluation_reference_issues,
    vocabulary_issues,
)
from cwm.catalog.taxonomy import reference_issues
from cwm.schema import DraftPaper, Paper
from cwm.schema.common import HTTPS_URL_PATTERN


def validate_catalog(catalog, vocabularies, allow_draft=False):
    """Recheck taxonomy references after changing papers in memory."""
    errors = validate_records(catalog["papers"], vocabularies, allow_draft)
    if "taxonomy" in catalog:
        errors.extend(reference_issues(catalog["taxonomy"], catalog["papers"]))
    return errors


def validate_records(papers, vocabularies, allow_draft=False):
    errors = []
    model = DraftPaper if allow_draft else Paper
    vocabulary_errors = list(vocabulary_issues(vocabularies))
    errors.extend(vocabulary_errors)
    valid_records = []
    for p in papers:
        file = paper_file(p.get("id", "?"))

        def check(
            condition, field, code, message, hint="Correct the field using the schema and primary sources."
        ):
            if not condition:
                errors.append(CatalogIssue(file, field, code, message, hint))

        raw = {k: v for k, v in p.items() if k != "resource_status"}
        schema_errors = []
        try:
            validated = model.model_validate(raw)
        except ModelValidationError as exc:
            schema_errors = exc.errors(include_url=False, include_input=False)
            for error in schema_errors:
                location = error["loc"]
                # Scale is discriminated by qualifier. Its tag is not a YAML key.
                if "scale" in location:
                    tag = location.index("scale") + 2
                    if len(location) > tag and isinstance(location[tag - 1], int):
                        location = location[:tag] + location[tag + 1 :]
                # Evidence permits one source or an ordered list. Pydantic includes
                # its union branch names in loc; public diagnostics use source paths.
                if "evidence" in location:
                    index = location.index("evidence") + 1
                    branch = location[index : index + 1]
                    if branch and (branch[0] in ("single-source", "source-list")):
                        source = raw
                        for part in location[:index]:
                            source = source[part]
                        if isinstance(source, (dict, list)) and (
                            isinstance(source, dict) != (branch[0] == "single-source")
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
        if schema_errors:
            continue
        valid_records.append(p)
        check_publications(validated, p, check, allow_draft)
        if "resource_status" in p:
            check(
                p["resource_status"] == resource_status(p),
                "resource_status",
                "resources",
                "Resource status and evidence disagree",
            )
        if not vocabulary_errors:
            PaperChecks(validated, vocabularies, check, strict=not allow_draft).validate()
    identity, identity_issues = collect_identifiers([p for p in papers if isinstance(p.get("id"), str)])
    errors.extend(identity_issues)
    errors.extend(comparison_reference_issues(valid_records, identity["by_external"]))
    errors.extend(evaluation_reference_issues(valid_records))
    return errors


def check_publications(validated: Paper | DraftPaper, p, check, allow_draft):
    publications = validated.publications if validated.publications is not MISSING else ()
    resources = validated.resources if validated.resources is not MISSING else ()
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
            bool(publications),
            "publications",
            "identity",
            "A paper with an arXiv identity must have a publication record",
        )
    resources_by_id = {r.id: r for r in resources}
    resource_urls = [r.url for r in resources]
    for i, record in enumerate(publications):
        path = f"publications.{i}"
        publication_keys = {
            key
            for kind, value, _ in identifier_fields(p["publications"][i])
            if (key := identifier_key(value, kind))
        }
        if record.source is not MISSING:
            source_key = identifier_key(record.source)
            check(
                not source_key or source_key in publication_keys,
                f"{path}.source",
                "identity",
                "Record the stable publication identifier explicitly",
            )
            derived = {identifier_url(key) for key in publication_keys}
            check(
                record.source not in derived,
                f"{path}.source",
                "duplicate",
                "Derive canonical publication URLs from their identifiers",
            )
            check(
                record.source not in resource_urls,
                f"{path}.source",
                "duplicate",
                "Reference an existing resource by ID",
            )
        if record.resource is not MISSING:
            resource = resources_by_id.get(record.resource)
            check(resource is not None, f"{path}.resource", "reference", "Unknown publication resource ID")
            if resource:
                resource_key = identifier_key(resource.url)
                check(
                    not resource_key or resource_key in publication_keys,
                    f"{path}.resource",
                    "identity",
                    "Record the stable publication identifier explicitly",
                )
        publication_date = None if record.date is MISSING else record.date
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
        if record.updated is not MISSING and record.updated is not None:
            check(
                record.updated <= checked,
                f"{path}.updated",
                "date",
                "Update date is later than verification",
            )
            check(
                not publication_date or record.updated >= publication_date,
                f"{path}.updated",
                "date",
                "Update date predates publication",
            )
            if not publication_date:
                check(
                    not validated.published or record.updated >= validated.published,
                    f"{path}.updated",
                    "date",
                    "Update date predates the first public release",
                )
        if (
            any(key.startswith("arxiv:") for key in publication_keys)
            and validated.date_basis == "arxiv_first_submission"
            and record.type == "preprint"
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
        if resource.kind == "paper":
            key = identifier_key(resource.url)
            check(
                not key or key in work_keys,
                f"resources.{i}.url",
                "identity",
                "Record the stable publication identifier explicitly",
            )
            if resource.url in citation_urls:
                referenced = any(pub.resource == resource.id for pub in publications)
                check(
                    referenced,
                    f"resources.{i}.url",
                    "duplicate",
                    "Use the publication link instead of duplicating it in resources",
                )
