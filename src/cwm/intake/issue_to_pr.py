"""Turn a submission into a draft YAML record or a manual review checklist."""

import json
import re
import time
from copy import deepcopy
from pathlib import Path
from textwrap import indent
from typing import Annotated
from xml.etree.ElementTree import ParseError

from pydantic import Field

from cwm import ROOT, actions
from cwm.agents.llm import get_model, provider_error
from cwm.agents.source_tools import SourceReader
from cwm.catalog.format_papers import write_paper
from cwm.catalog.identifiers import identifier_index, identifier_key, identifier_url, paper_keys
from cwm.catalog.loader import load_catalog
from cwm.catalog.validate import validate_catalog
from cwm.errors import CwmError, fail
from cwm.intake.proposals import InvalidProposal, bibliography, fact_check, proposal_errors
from cwm.intake.sources import canonical_arxiv, normalized_title
from cwm.net import MAX_RESPONSE_BYTES
from cwm.schema.common import SourceModel, secure_url


def fetch_url(url):
    reader = SourceReader(max_calls=1, max_bytes=MAX_RESPONSE_BYTES, deadline=time.monotonic() + 20)
    result = json.loads(reader.fetch_url(url))
    if result.get("status") != "ok" or not result["text"].strip():
        return None
    return result["text"] + (
        "\n[Only bounded source content was available.]" if result.get("limited") else ""
    )


def parse_issue(body):
    match = re.search(r"(?m)^### Primary source URL / arXiv ID[ \t]*\n+([^\n]+)", body.replace("\r", ""))
    return {"Primary source URL / arXiv ID": match[1].strip()} if match else {}


TRUNCATED = "\n    [Truncated. Consult the original issue or repeat the source review for remaining details.]"


def clipped_text(text, limit):
    data = text.encode("utf-8", errors="replace")
    if len(data) <= limit:
        return data.decode("utf-8")
    return data[: limit - len(TRUNCATED.encode("utf-8"))].decode("utf-8", errors="ignore") + TRUNCATED


def review_notes(issue, evidence, uncertainties, *, draft):
    """Keep untrusted text inside bounded, indented Markdown code blocks."""
    number = int(issue["number"])
    notes = [
        f"Closes #{number}" if draft else f"Manual review for issue #{number}",
        "## Independent review",
        "Check primary sources independently using the review-paper skill. A maintainer must approve the final changes.",
    ]
    for label, text, limit in [
        ("Original submission (unverified)", issue.get("body") or "", 20000),
        ("Proposed evidence", "\n".join(evidence), 12000),
        ("Human review", "\n".join(uncertainties), 10000),
    ]:
        if text:
            block = indent(text.replace("\r", "\n"), "    ")
            notes.extend(["## " + label, clipped_text(block, limit)])
    return "\n\n".join(notes) + "\n"


def fact_check_failure(exc):
    """Only return fixed diagnostics. Provider exceptions may contain private data."""
    from pydantic_ai.exceptions import UnexpectedModelBehavior, UsageLimitExceeded

    cause = exc.__cause__ if isinstance(exc, InvalidProposal) else exc
    if isinstance(cause, UsageLimitExceeded):
        for marker, label in (
            ("input_tokens_limit", "input tokens"),
            ("output_tokens_limit", "output tokens"),
            ("Research output budget exhausted", "output tokens"),
            ("tool_calls_limit", "tool calls"),
            ("request_limit", "model requests"),
        ):
            if marker in str(cause):
                return f"Research usage limit reached ({label})."
        return "Research usage limit reached before validation."
    if isinstance(cause, TimeoutError):
        return "Research timed out before validation."
    if isinstance(cause, UnexpectedModelBehavior):
        return "The model did not produce a valid proposal after retries."
    return "Automated fact check failed. Inspect the proposal manually."


def make_draft(issue, root=ROOT, model=None):
    form = parse_issue(issue.get("body") or "")

    def finish(paper, evidence, uncertainties, *, failure=None):
        context = dict(
            evidence=clipped_text("\n".join(evidence), 12000),
            uncertainties=[clipped_text(item, 1000) for item in uncertainties[:30]],
        )
        if len(uncertainties) > 30:
            context["uncertainties"].append("Further review items omitted; repeat source checks.")
        if failure:
            context["failure"] = failure
            uncertainties = [failure, *uncertainties]
        return paper, review_notes(issue, evidence, uncertainties, draft=bool(paper)), context

    source = form.get("Primary source URL / arXiv ID", "")
    catalog, vocabularies = load_catalog(root)
    papers = catalog["papers"]
    known = identifier_index(papers)["by_external"]
    source_key = identifier_key(source)
    if source_key in known:
        return finish(
            None,
            [],
            [
                f"Review submitted context against existing record {known[source_key]}.",
                "Prepare a targeted draft update after confirming work identity. Preserve the permanent ID and prior evidence.",
            ],
        )
    aid = canonical_arxiv(source)
    source_url = identifier_url(source_key) if source_key else source
    uncertainties = [
        "Confirm identity, inclusion scope, track, contributions, protocols and evidence before approval.",
        "Locate outstanding publication history, resources, release and technical details in primary sources.",
    ]
    evidence = []
    occupied = {p["id"] for p in papers} | {path.stem for path in (Path(root) / "data/papers").glob("*.yaml")}
    if aid:
        try:
            paper = bibliography(aid, occupied)
            metadata = paper
        except (OSError, ValueError, ParseError):
            return finish(
                None,
                [],
                [
                    f"Retry primary arXiv metadata for {aid}; the automatic fetch did not return a usable record.",
                    "Confirm title, authors, date and abstract before drafting YAML.",
                ],
            )
        evidence.append(f"{source_url} — {metadata['abstract']}")
    else:
        if not model or not secure_url(source_url):
            return finish(
                None,
                [],
                [
                    "Resolve the submitted primary source and its identity. Extract source bibliography before drafting YAML.",
                    "Check all submitted identifiers and candidate titles before creating or editing a record.",
                ],
            )
        source_text = fetch_url(source_url)
        if source_text is None:
            uncertainties.append(
                "Primary source retrieval was incomplete; verify the bibliography against accessible publisher or author material."
            )
            return finish(None, evidence, uncertainties)
        metadata = {"url": source_url, "identifier": source_key, "source_text": source_text}

    if model is not None:
        from pydantic_ai.exceptions import AgentRunError, ModelHTTPError, UsageLimitExceeded

        try:
            result, paper = fact_check(
                deepcopy(metadata), form, vocabularies, model, catalog, allow_draft=True
            )
        except ModelHTTPError as exc:
            reason = f"Model request failed ({provider_error(exc)})."
            actions.output("failure_reason", reason)
            actions.summary(reason)
            fail(f"{reason} No draft created for issue #{issue['number']}.")
        except (AgentRunError, InvalidProposal, TimeoutError) as exc:
            reason = fact_check_failure(exc)
            cause = exc.__cause__ if isinstance(exc, InvalidProposal) else exc
            if not aid or not isinstance(cause, UsageLimitExceeded):
                return finish(None, evidence, uncertainties, failure=reason)
            # Reuse only the original Atom record, never a partially validated model patch.
            paper = metadata
            if errors := proposal_errors(paper, vocabularies, catalog):
                return finish(None, evidence, uncertainties + [e.message for e in errors], failure=reason)
            notice = (
                f"{reason} Only arXiv metadata was retained. Verify scope and complete the draft manually."
            )
            uncertainties.insert(0, notice)
            actions.warning(notice)
            actions.summary(notice)
            actions.output("metadata_notice", notice)
        else:
            evidence.extend(result.evidence)
            uncertainties.extend(result.uncertainties)
            if not paper:
                return finish(
                    None, evidence, uncertainties + ["No supported in-scope proposal. Inspect manually."]
                )
    else:
        uncertainties.append("Model unavailable; complete the missing facts manually.")
        if errors := proposal_errors(paper, vocabularies, catalog):
            return finish(None, evidence, uncertainties + [e.message for e in errors])
    for existing in papers:
        if normalized_title(existing["title"]) == normalized_title(paper["title"]):
            uncertainties.append(
                f"Check possible duplicate {existing['id']}: normalized title matches but stable identity differs."
            )
    return finish(paper, evidence, uncertainties)


def write_draft_artifact(directory, paper, context):
    directory.mkdir(parents=True, exist_ok=False)
    write_paper(directory / "paper.yaml", paper)
    (directory / "review.json").write_text(json.dumps(context, ensure_ascii=False), encoding="utf-8")


class DraftNotes(SourceModel):
    evidence: str = Field(max_length=12000)
    uncertainties: list[Annotated[str, Field(max_length=1000)]] = Field(max_length=31)


def validate_draft_artifact(directory, issue, catalog, vocabularies):
    """Validate the proposal from the read-only generation job before any write."""
    from cwm.catalog.coverage import transition_errors
    from cwm.catalog.json_source import decode_json
    from cwm.catalog.loader import bounded_yaml
    from cwm.catalog.yaml_source import MAX_FILE_BYTES, regular_directory, regular_file

    if not regular_directory(directory):
        raise CwmError("Draft artifact must be an ordinary directory")
    entries = {path.name: path for path in directory.iterdir()}
    if set(entries) != {"paper.yaml", "review.json"} or any(
        not regular_file(path) for path in entries.values()
    ):
        raise CwmError("Expected exactly two regular draft artifact files")
    if (
        entries["paper.yaml"].stat().st_size > MAX_FILE_BYTES
        or entries["review.json"].stat().st_size > 512 * 1024
    ):
        raise CwmError("Draft artifact exceeds its size limit")
    paper = bounded_yaml(entries["paper.yaml"].read_bytes())
    if validate_catalog(catalog, vocabularies):
        raise CwmError("The trusted base catalog is not publishable")
    if proposal_errors(paper, vocabularies, catalog):
        raise CwmError("Draft artifact fails catalog validation")
    if (
        transition_errors(None, paper, allow_draft=True)
        or any(m.get("status") == "reviewed" for m in paper.get("module_coverage", {}).values())
        or "author_statements" in paper
    ):
        raise CwmError("Draft artifact includes protected approval or editorial fields")
    form = parse_issue(issue.get("body") or "")
    source = form.get("Primary source URL / arXiv ID", "")
    key = identifier_key(source)
    if (
        not source
        or paper["verification"].get("source") != (identifier_url(key) if key else source)
        or (key and key not in paper_keys(paper))
    ):
        raise CwmError("Draft artifact does not describe the submitted primary source")
    try:
        context = DraftNotes.model_validate(decode_json(entries["review.json"].read_bytes()))
    except ValueError as exc:
        raise CwmError("Invalid draft review context") from exc
    notes = review_notes(
        issue, [context.evidence] if context.evidence else [], context.uncertainties, draft=True
    )
    return paper, notes


def read_issue(path):
    if path.stat().st_size > 1024 * 1024:
        fail("Issue event exceeds the input size limit")
    issue = json.loads(path.read_bytes())
    if isinstance(issue, dict):
        issue = issue.get("issue", issue)
    if (
        not isinstance(issue, dict)
        or type(issue.get("number")) is not int
        or issue["number"] <= 0
        or (issue.get("body") is not None and not isinstance(issue["body"], str))
    ):
        fail("Expected a GitHub issue with a positive number and text body")
    return issue


def submit(*, repository: str, artifact_dir: Path, issue: Path):
    from cwm.intake.submit import submit_paper

    issue = read_issue(issue)
    catalog, vocab = load_catalog()
    paper, notes = validate_draft_artifact(artifact_dir, issue, catalog, vocab)
    url, created = submit_paper(repository, paper, catalog, vocab, notes, issue=issue["number"])
    print("Created" if created else "Already proposed", url)


def generate(*, artifact_dir: Path, issue: Path):
    issue = read_issue(issue)
    model = get_model()
    try:
        paper, notes, context = make_draft(issue, model=model)
    except ValueError:
        paper = None
        context = {"failure": "Issue input or proposal validation failed."}
        notes = review_notes(issue, [], [context["failure"]], draft=False)
    if paper:
        write_draft_artifact(artifact_dir, paper, context)
        print("Draft artifact prepared.")
    else:
        actions.summary(notes, echo=True)
        if reason := context.get("failure"):
            actions.output("failure_reason", reason)
            fail(reason)
        actions.warning("Manual review required. No draft was generated.")
    actions.output("draft_available", bool(paper))
