"""Prepare evidence-backed patches outside the checkout."""

import json
import time
from datetime import date
from typing import Any
from urllib.parse import urlencode
from xml.etree.ElementTree import ParseError

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr

from cwm.agents.source_tools import SourceReader, fetch_arxiv_atom, inspected_evidence
from cwm.catalog.core import ValidationError, paper_file, validate_catalog
from cwm.catalog.identifiers import identifier_index, new_paper_id, paper_keys
from cwm.catalog.schema import load_schema
from cwm.intake.sources import parse_atom
from cwm.maintenance.queue import digest, move
from cwm.maintenance.screen import reserve, settle
from cwm.review.pr_context import transition_errors


class InvalidProposal(ValueError):
    """A proposal failed deterministic validation or exhausted its research limits."""


class PaperFactCheckResult(BaseModel):
    """One schema-guided proposal; the paper schema defines the actual facts."""

    model_config = ConfigDict(extra="forbid")
    _draft: dict | None = PrivateAttr(default=None)
    facts: dict[str, Any]
    evidence: list[str] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)


# These fields are owned by intake or attributed human review.
INTAKE_FIELDS = {"id", "short_title", "verification", "added", "author_statements"}
BIBLIOGRAPHY_FIELDS = {"title", "authors", "abstract", "published", "date_basis"}


def fact_check(
    metadata, form, vocabularies, model, catalog, *, usage=None, reader=None, before=None, allow_draft=False
):
    from dataclasses import replace

    from jsonschema import Draft202012Validator
    from pydantic_ai.capabilities import PrepareOutputTools
    from pydantic_ai.exceptions import UnexpectedModelBehavior, UsageLimitExceeded

    from cwm.agents.llm import research

    compact = {
        "scopes": vocabularies["scopes"],
        "dimensions": {d["id"]: d["values"] for d in vocabularies["dimensions"]},
        "vocabularies": vocabularies.get("vocabularies", {}),
    }
    schema = load_schema()
    excluded = INTAKE_FIELDS | (BIBLIOGRAPHY_FIELDS if metadata.get("publications") else set())
    proposal_schema = PaperFactCheckResult.model_json_schema()
    proposal_schema["$defs"] = schema["$defs"]
    proposal_schema["properties"]["facts"] = {
        "type": "object",
        "properties": {k: v for k, v in schema["properties"].items() if k not in excluded},
        "additionalProperties": False,
    }
    objects = []
    for paper in catalog["papers"]:
        definitions = {
            kind: [{field: obj[field] for field in ("id", "name")} for obj in paper[kind]]
            for kind in ("benchmarks", "datasets")
            if paper.get(kind)
        }
        if definitions:
            objects.append(
                {
                    "paper": paper["id"],
                    "title": paper["title"],
                    "identifiers": paper_keys(paper),
                    **definitions,
                }
            )
    reader = reader or SourceReader(max_calls=12, max_bytes=30 * 1024 * 1024, deadline=time.monotonic() + 180)

    def output_schema(ctx, tools):
        return [replace(tool, parameters_json_schema=proposal_schema, strict=False) for tool in tools]

    validator = Draft202012Validator(proposal_schema)

    def validate(result):
        if not result.facts:
            return
        if error := next(validator.iter_errors(result.model_dump()), None):
            raise ValueError(f"{error.json_path}: {error.message}")
        if not inspected_evidence(result.evidence, reader.observations):
            raise ValueError("Cite exact URLs inspected with fetch_url, one per evidence line.")
        observed = {s[k] for s in reader.observations for k in ("url", "requested_url")}
        if missing := evidence_sources(result.facts) - evidence_sources(metadata) - observed:
            raise ValueError(f"Inspect field sources before citing them: {sorted(missing)[:4]}")
        result._draft = apply_proposal(
            metadata, result.facts, catalog, vocabularies, before=before, allow_draft=allow_draft
        )

    try:
        return research(
            model,
            "classify",
            dict(source=metadata, context=form, terms=compact, objects=objects),
            PaperFactCheckResult,
            capabilities=[PrepareOutputTools(output_schema)],
            usage=usage,
            reader=reader,
            validate=validate,
        )
    except (UnexpectedModelBehavior, UsageLimitExceeded) as exc:
        raise InvalidProposal("No validated output within the research limits. Inspect manually.") from exc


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


def apply_proposal(metadata, facts, catalog, vocab, *, before=None, allow_draft=False):
    """Accept an entire validated patch or return diagnostics. Never salvage individual rows."""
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
    draft = {**base, **facts}
    if key := metadata.get("identifier"):
        if key not in paper_keys(draft):
            raise ValueError("Include the submitted source identifier in the publication history.")
    if (
        not before
        and base.get("publications")
        and base["publications"][0] not in draft.get("publications", [])
    ):
        raise ValueError("Keep the original preprint unchanged in publications.")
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
    if problems := transition_errors(before, draft):
        raise ValueError("; ".join(problems))


def prepare(db, config, catalog, vocab, limit):
    available = limit - db.execute("SELECT count(*) FROM work WHERE stage='ready'").fetchone()[0]
    if available <= 0:
        return

    from pydantic_ai.usage import RunUsage

    from cwm.agents.llm import INPUT_LIMIT, OUTPUT_LIMIT, api_key, get_model

    records = {p["id"]: p for p in catalog["papers"]}
    index = identifier_index(catalog["papers"])["by_external"]
    rows = list(
        db.execute(
            "SELECT * FROM work WHERE stage='research' ORDER BY received,id LIMIT ?",
            (available,),
        )
    )
    for row in rows:
        key = row["id"]
        source = json.loads(row["source"])
        before = records.get(source.get("paper"))
        if not before and ("arxiv:" + key in index or "paper" in source):
            with db:
                move(db, key, "manual", "Reconcile changed identity")
            continue
        try:
            if not before:
                time.sleep(3.2)
            base = before or bibliography(key, set(records))
        except (ValueError, OSError, ParseError) as exc:
            with db:
                move(db, key, "retry", "research", {"error": str(exc)})
            continue
        body = dict(max_output_tokens=OUTPUT_LIMIT + 4000, input_limit=INPUT_LIMIT + 40000)
        if not api_key():
            raise ValueError("Set LLM_API_KEY before paid research")
        cid = reserve(db, config, "research", body, [row])
        if not cid:
            break
        usage = RunUsage()
        try:
            proposal = fact_check(base, source, vocab, get_model(), catalog, usage=usage, before=before)
        except InvalidProposal as exc:
            proposal = PaperFactCheckResult(facts={}, uncertainties=[str(exc)])
        response = {"usage": {"input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens}}
        call = db.execute("SELECT * FROM calls WHERE id=?", (cid,)).fetchone()
        with db:
            settle(db, call, response)
            draft = proposal._draft
            result = proposal.model_dump(exclude={"facts"})
            if not draft or draft == base:
                move(
                    db,
                    key,
                    "manual" if proposal.uncertainties else "rejected",
                    "No substantiated change",
                    result,
                )
                continue
            result.update(draft=draft, source_digest=digest(base) if before else None)
            move(db, key, "ready", "Independent review required", result)
