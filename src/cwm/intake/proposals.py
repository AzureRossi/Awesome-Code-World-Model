"""Prepare evidence-backed patches outside the checkout."""

import time
from datetime import date
from urllib.parse import urlencode

from pydantic import MISSING, Field, PrivateAttr

from cwm.agents.source_tools import SourceReader, fetch_arxiv_atom, inspected_evidence
from cwm.catalog.core import ValidationError, paper_file, validate_catalog
from cwm.catalog.coverage import transition_errors
from cwm.catalog.curation import taxonomy_navigation
from cwm.catalog.facts import technical
from cwm.catalog.identifiers import new_paper_id, paper_keys
from cwm.intake.sources import parse_atom
from cwm.schema import PaperFacts, PaperPatch
from cwm.schema.common import SourceModel, Unique
from cwm.schema.identity import PublicationRecord


class InvalidProposal(ValueError):
    """A proposal failed deterministic validation or exhausted its research limits."""


class PublicationFacts(SourceModel):
    """A publication lead needs only the complete proposed citation history."""

    publications: Unique[PublicationRecord] | MISSING = MISSING


class FactCheckResult[FactsT: SourceModel](SourceModel):
    """One proposal containing only the writable facts selected for its source."""

    _draft: dict | None = PrivateAttr(default=None)
    facts: FactsT
    evidence: list[str] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)


class RevisionResult(FactCheckResult[PaperFacts]):
    confirm_revision: bool = Field(
        default=False,
        description="Confirm only after inspecting and citing revision_url and checking the incoming title "
        "and abstract. The verified fields are copied directly from arXiv.",
    )


def patch_model(metadata):
    """The supplied primary bibliography is read-only."""
    return PaperFacts if metadata.get("publications") else PaperPatch


def fact_check(
    metadata, form, vocabularies, model, catalog, *, usage=None, reader=None, before=None, allow_draft=False
):
    from pydantic_ai import PromptedOutput
    from pydantic_ai.exceptions import UnexpectedModelBehavior, UsageLimitExceeded

    from cwm.agents.llm import research

    curation = catalog.get("curation", {})
    output = FactCheckResult[patch_model(metadata)]
    context = dict(source=metadata, context=form)
    if not before:
        context["taxonomy"] = taxonomy_navigation(curation)
    elif form.get("arxiv"):
        from cwm.maintenance.revisions import changed_text

        changes = changed_text(before, form)
        if changes:
            output = RevisionResult
            context["revision_url"] = f"https://arxiv.org/abs/{form['arxiv']}v{form['version']}"
            context["changed_fields"] = sorted(changes)
    elif form.get("changes") and form["changes"].keys() <= {"conference", "publication"}:
        output = FactCheckResult[PublicationFacts]
        context["source"] = {
            k: metadata[k]
            for k in ("title", "authors", "published", "publications", "identifiers", "resources")
            if k in metadata
        }

    def lookup_objects(name: str) -> list[dict]:
        """Find catalog benchmark and dataset IDs by a nonempty name fragment for cross-paper references."""
        needle = name.strip().casefold()
        if not needle:
            return []
        return [
            {"paper": paper["id"], "kind": kind, "id": obj["id"], "name": obj["name"]}
            for paper in catalog["papers"]
            for kind in ("benchmarks", "datasets")
            for obj in technical(paper).get(kind, [])
            if needle in obj["name"].casefold() or needle == obj["id"].casefold()
        ][:20]

    reader = reader or SourceReader(max_calls=12, max_bytes=30 * 1024 * 1024, deadline=time.monotonic() + 180)

    def validate(result):
        base = metadata
        if isinstance(result, RevisionResult):
            if not result.confirm_revision:
                if result.facts.present_fields:
                    raise ValueError(
                        "Confirm the revision first or return empty facts and explain the conflict."
                    )
                return
            url = context["revision_url"]
            if not any(inspected_evidence([line], {url}) for line in result.evidence):
                raise ValueError(f"Inspect and cite the matching revision {url}.")
            if not any(
                p.get("arxiv") == form["arxiv"]
                and str(p.get("version", "")).removeprefix("v") == str(form["version"])
                for p in metadata["publications"]
            ):
                raise ValueError("Revision does not match the verified preprint.")
            base = {**metadata, **{field: form[field] for field in changes}}
        elif not result.facts.present_fields:
            return
        if not inspected_evidence(result.evidence, reader.inspected_urls):
            raise ValueError("Cite exact URLs inspected with fetch_url, one per evidence line.")
        result._draft = apply_proposal(
            base,
            result.facts.model_dump(),
            catalog,
            vocabularies,
            before=before,
            allow_draft=allow_draft,
            observed=reader.inspected_urls,
        )

    try:
        return research(
            model,
            "classify",
            context,
            PromptedOutput(output),
            tools=(lookup_objects,),
            usage=usage,
            reader=reader,
            validate=validate,
            taxonomy=curation,
        )
    except UsageLimitExceeded as exc:
        raise InvalidProposal(f"Research limit reached: {exc}") from exc
    except TimeoutError as exc:
        raise InvalidProposal("Research timed out before validation.") from exc
    except UnexpectedModelBehavior as exc:
        raise InvalidProposal("No validated proposal after model retries.") from exc


def evidence_sources(value):
    if isinstance(value, list):
        return {url for item in value for url in evidence_sources(item)}
    if not isinstance(value, dict):
        return set()
    urls = {url for item in value.values() for url in evidence_sources(item)}
    if "location" in value and isinstance(value.get("source"), str):
        urls.add(value["source"])
    return urls


def proposal_errors(paper, vocabularies, catalog):
    """Check the draft against every work and exact object in the candidate catalog."""
    return validate_catalog(
        {**catalog, "papers": [*catalog["papers"], paper]}, vocabularies, allow_draft=True
    )


def proposal_evidence_errors(paper, candidate):
    """New publications and links need locatable primary evidence."""
    for field in ("publications", "resources"):
        entries = candidate.get(field, [])
        if not isinstance(entries, list):
            continue
        for index, entry in enumerate(entries):
            if not isinstance(entry, dict) or entry in paper.get(field, []) or entry.get("evidence"):
                continue
            yield ValidationError(
                paper_file(paper["id"]),
                f"{field}.{index}",
                "evidence",
                "add primary-source evidence for the proposed object.",
                "Locate and cite the source.",
            )


def check_replacement(prior, value, path):
    """Require existing facts and their bindings to survive an automated replacement."""
    if path.endswith(".evidence"):
        old_sources = prior if isinstance(prior, list) else [prior]
        new_sources = value if isinstance(value, list) else [value]
        if any(source not in new_sources for source in old_sources):
            raise ValueError(f"Removing evidence from {path} requires manual review")
    elif isinstance(prior, list) and isinstance(value, list):
        if path.startswith("technical_details.conditioning.") and path.endswith(".injection_methods"):
            return  # A documented refinement of the same conditioning relation.
        if len(value) < len(prior):
            raise ValueError(f"Removing entries from {path} requires manual review")
        if path == "technical_details.training.stages" or path.rsplit(".", 1)[-1] in {
            "authors",
            "contributions",
        }:
            remaining = iter(value)
            for old in prior:
                for new in remaining:
                    try:
                        check_replacement(old, new, path + ".item")
                        break
                    except ValueError:
                        continue
                else:
                    raise ValueError(f"Removing or reordering entries from {path} requires manual review")
            return
        # Consume exact rows first. An ambiguous refinement needs a human,
        # not a guess based on the previous array position.
        remaining = list(value)
        refinements = []
        for old in prior:
            if old in remaining:
                remaining.remove(old)
            elif isinstance(old, dict):
                refinements.append(old)
            else:
                raise ValueError(f"Removing or changing entries from {path} requires manual review")
        for old in refinements:
            matches = []
            failure = None
            for index, new in enumerate(remaining):
                if not isinstance(new, dict) or "id" in old and old["id"] != new.get("id"):
                    continue
                try:
                    check_replacement(old, new, path + ".item")
                except ValueError as exc:
                    failure = exc
                else:
                    matches.append(index)
            if len(matches) != 1:
                if len(matches) > 1:
                    raise ValueError(f"Ambiguous replacement in {path} requires manual review")
                if path in ("technical_details.conditioning", "technical_details.code_usage"):
                    label = path.split(".")[-1].replace("_", " ")
                    reason = f": {failure}" if failure else ""
                    raise ValueError(f"Removing a {label} relation requires manual review{reason}")
                raise failure or ValueError(f"Removing an object from {path} requires manual review")
            remaining.pop(matches[0])
    elif isinstance(prior, dict) and isinstance(value, dict):
        if prior.keys() - value.keys():
            raise ValueError(f"Supply the complete object at {path}")
        for key in prior:
            if (
                path.startswith("resources.")
                and key in ("checked", "reachability")
                and value.get("checked", "") >= prior.get("checked", "")
            ):
                continue
            if (
                path.endswith(".release")
                and value.get("evidence")
                and value["evidence"] != prior.get("evidence")
            ):
                if (
                    key == "released"
                    and (
                        prior[key] is None
                        and isinstance(value[key], bool)
                        or prior[key] is False
                        and value[key] is True
                    )
                    or key in ("coverage", "access", "plan")
                    and prior[key] in ("unknown", "undisclosed")
                    or key == "coverage"
                    and prior[key] == "partial"
                    and value[key] == "full"
                ):
                    continue
            check_replacement(prior[key], value[key], f"{path}.{key}")
    elif path == "resources_checked" and isinstance(value, str) and value >= prior:
        return
    elif prior != value or type(prior) is not type(value):
        raise ValueError(f"Changing {path} requires manual review")


def merge_facts(base, patch, path=""):
    """Patch only supplied keys. Lists are complete ordered replacements."""
    result = base.copy()
    for key, value in patch.items():
        prior = base.get(key)
        location = f"{path}.{key}" if path else key
        if isinstance(prior, dict) and isinstance(value, dict) and key != "evidence":
            if location.endswith(".release"):
                merged = {**prior, **value}
                check_replacement(prior, merged, location)
                result[key] = merged
            else:
                result[key] = merge_facts(prior, value, location)
        else:
            if key in base:
                check_replacement(prior, value, location)
            result[key] = value
    return result


def apply_proposal(metadata, facts, catalog, vocab, *, before=None, allow_draft=False, observed=None):
    """Accept an entire validated patch or return diagnostics. Never salvage individual rows."""
    model = patch_model(metadata)
    if type(facts) is not model:
        if isinstance(facts, PaperFacts):
            facts = facts.model_dump()
        facts = model.model_validate(facts)
    facts = facts.model_dump()
    if observed is not None:
        if missing := evidence_sources(facts) - evidence_sources(metadata) - observed:
            raise ValueError(f"Inspect field sources before citing them: {sorted(missing)[:4]}")
    if "id" in metadata:
        base = metadata
    else:
        if not facts.get("title") or not facts.get("authors"):
            raise ValueError("Supply the title and authors from the primary source.")
        key = metadata.get("identifier")
        today = date.today().isoformat()
        base = dict(
            id=new_paper_id("", facts["title"], [key] if key else [], {p["id"] for p in catalog["papers"]}),
            short_title=facts["title"],
            published=None,
            date_basis="unknown",
            added=today,
            verification=dict(basis="primary_metadata", checked=today, source=metadata["url"]),
        )
    if not before and base.get("publications") and "publications" in facts:
        if base["publications"][0] not in facts["publications"]:
            raise ValueError("Keep the original preprint unchanged in publications.")
    draft = merge_facts(base, facts)
    if key := metadata.get("identifier"):
        if key not in paper_keys(draft):
            raise ValueError("Include the submitted source identifier in the publication history.")
    for name, module in draft.get("module_coverage", {}).items():
        if module.get("status") == "reviewed" and module != (before or {}).get("module_coverage", {}).get(
            name
        ):
            raise ValueError(f"Use partial for {name}. Only a human can confirm coverage.")
    if problems := list(proposal_evidence_errors(base, draft)):
        raise ValueError("; ".join(f"{e.field}: {e.message}" for e in problems[:4]))
    validate_draft(catalog, vocab, draft, before, allow_draft=allow_draft)
    return draft


def bibliography(aid, occupied):
    rows, _ = parse_atom(
        fetch_arxiv_atom("https://export.arxiv.org/api/query?" + urlencode({"id_list": aid}))
    )
    row = next((r for r in rows if "arxiv:" + aid in paper_keys(r)), None)
    if not row:
        raise ValueError("Missing canonical bibliography")
    paper = {k: row[k] for k in ("title", "authors", "abstract", "published", "publications")}
    today = date.today().isoformat()
    paper.update(
        id=new_paper_id("", row["title"], paper_keys(row), occupied),
        short_title=row["title"],
        date_basis="arxiv_first_submission",
        added=today,
        verification=dict(basis="primary_abstract", checked=today, source=row["url"]),
    )
    return paper


def validate_draft(catalog, vocab, draft, before, *, allow_draft=False):
    if before and (
        draft["id"] != before["id"]
        or draft["added"] != before["added"]
        or not set(paper_keys(before)) <= set(paper_keys(draft))
    ):
        raise ValueError("Cannot remove publication history or change permanent identity")
    others = [p for p in catalog["papers"] if not before or p["id"] != before["id"]]
    errors = validate_catalog({**catalog, "papers": [*others, draft]}, vocab, allow_draft=allow_draft)
    if errors:
        raise ValueError("; ".join(f"{e.field} [{e.code}]: {e.message}" for e in errors[:4]))
    if problems := transition_errors(before, draft, allow_draft=allow_draft):
        raise ValueError("; ".join(problems))
