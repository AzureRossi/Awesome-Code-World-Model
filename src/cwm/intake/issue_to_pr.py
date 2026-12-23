"""Turn a submission into a draft YAML record or a manual review checklist."""

import json
import os
import re
import tempfile
import time
from pathlib import Path
from textwrap import indent
from typing import Annotated
from xml.etree.ElementTree import ParseError

from pydantic import Field

from cwm import ROOT
from cwm.agents.llm import get_model
from cwm.agents.source_tools import MAX_RESPONSE_BYTES, SourceReader
from cwm.catalog.core import load_catalog, validate_catalog
from cwm.catalog.format_papers import write_paper
from cwm.catalog.identifiers import identifier_index, identifier_key, identifier_url, paper_keys
from cwm.errors import fail
from cwm.intake.proposals import bibliography, fact_check, proposal_errors
from cwm.intake.sources import canonical_arxiv, normalized_title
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


def make_draft(issue, root=ROOT, model=None, review_context=None):
    form = parse_issue(issue.get("body") or "")

    def finish(paper, evidence, uncertainties):
        if review_context is not None:
            # Transfer bounded plain data between trusted jobs. The writing job
            # re-renders it with the original event's submitted text.
            review_context.update(
                evidence=clipped_text("\n".join(evidence), 12000),
                uncertainties=[clipped_text(item, 1000) for item in uncertainties[:30]],
            )
            if len(uncertainties) > 30:
                review_context["uncertainties"].append("Further review items omitted; repeat source checks.")
        return paper, review_notes(issue, evidence, uncertainties, draft=bool(paper))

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
        from pydantic_ai.exceptions import ModelHTTPError

        try:
            result = fact_check(metadata, form, vocabularies, model, catalog, allow_draft=True)
        except ModelHTTPError as exc:
            reason = f"HTTP {exc.status_code}"
            if isinstance(exc.body, dict) and exc.body.get("code") == "credit_balance_exhausted":
                reason += ", provider credits exhausted"
            fail(f"Model request failed ({reason}). No draft created for issue #{issue['number']}.")
        except Exception as exc:
            uncertainties.append(f"Automated fact check failed ({type(exc).__name__}); inspect manually.")
            return finish(None, evidence, uncertainties)
        evidence.extend(result.evidence)
        uncertainties.extend(result.uncertainties)
        paper = result._draft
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


def write_new_record(root, paper):
    path = Path(root) / "data/papers" / f"{paper['id']}.yaml"
    # Reserve the permanent filename before the shared serializer writes it.
    path.touch(exist_ok=False)
    try:
        write_paper(path, paper)
    except Exception:
        path.unlink()
        raise
    return path


def write_draft_artifact(directory, paper, context):
    directory.mkdir(parents=True, exist_ok=False)
    write_paper(directory / "paper.yaml", paper)
    (directory / "review.json").write_text(json.dumps(context, ensure_ascii=False), encoding="utf-8")


class DraftNotes(SourceModel):
    evidence: str = Field(max_length=12000)
    uncertainties: list[Annotated[str, Field(max_length=1000)]] = Field(max_length=31)


def validate_draft_artifact(directory, issue, root=ROOT):
    """Validate the proposal from the read-only generation job before any write."""
    from cwm.catalog.core import bounded_yaml
    from cwm.catalog.coverage import transition_errors
    from cwm.catalog.json_source import decode_json
    from cwm.catalog.yaml_source import MAX_FILE_BYTES

    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("Draft artifact must be an ordinary directory")
    entries = {path.name: path for path in directory.iterdir()}
    if set(entries) != {"paper.yaml", "review.json"} or any(
        path.is_symlink() or not path.is_file() for path in entries.values()
    ):
        raise ValueError("Expected exactly two regular draft artifact files")
    if (
        entries["paper.yaml"].stat().st_size > MAX_FILE_BYTES
        or entries["review.json"].stat().st_size > 512 * 1024
    ):
        raise ValueError("Draft artifact exceeds its size limit")
    paper = bounded_yaml(entries["paper.yaml"].read_bytes())
    catalog, vocabularies = load_catalog(root)
    if validate_catalog(catalog, vocabularies):
        raise ValueError("The trusted base catalog is not publishable")
    if proposal_errors(paper, vocabularies, catalog):
        raise ValueError("Draft artifact fails catalog validation")
    if (
        transition_errors(None, paper, allow_draft=True)
        or any(m.get("status") == "reviewed" for m in paper.get("module_coverage", {}).values())
        or "author_statements" in paper
    ):
        raise ValueError("Draft artifact includes protected approval or editorial fields")
    form = parse_issue(issue.get("body") or "")
    source = form.get("Primary source URL / arXiv ID", "")
    key = identifier_key(source)
    if (
        not source
        or paper["verification"].get("source") != (identifier_url(key) if key else source)
        or (key and key not in paper_keys(paper))
    ):
        raise ValueError("Draft artifact does not describe the submitted primary source")
    try:
        context = DraftNotes.model_validate(decode_json(entries["review.json"].read_bytes()))
    except ValueError:
        raise ValueError("Invalid draft review context") from None
    notes = review_notes(
        issue, [context.evidence] if context.evidence else [], context.uncertainties, draft=True
    )
    return paper, notes


def run(
    *,
    issue: Path | None = None,
    pr_body: Path | None = None,
    artifact_dir: Path | None = None,
    validate_artifact: Path | None = None,
    submit: str | None = None,
):
    if submit and not validate_artifact:
        fail("Submission requires a validated artifact")
    if artifact_dir and validate_artifact:
        fail("Choose one artifact mode")
    if issue:
        issue = json.loads(issue.read_text())
    elif os.environ.get("GITHUB_EVENT_PATH"):
        event = Path(os.environ["GITHUB_EVENT_PATH"])
        if event.stat().st_size > 1024 * 1024:
            fail("Issue event exceeds the input size limit")
        issue = json.loads(event.read_bytes()).get("issue")
    else:
        if not os.getenv("ISSUE_JSON"):
            fail("Supply --issue or a GitHub issue event.")
        issue = json.loads(os.environ["ISSUE_JSON"])
    if (
        not isinstance(issue, dict)
        or type(issue.get("number")) is not int
        or issue["number"] <= 0
        or (issue.get("body") is not None and not isinstance(issue["body"], str))
    ):
        fail("Expected a GitHub issue with a positive number and text body")
    context = {}
    if validate_artifact is not None:
        try:
            paper, notes = validate_draft_artifact(validate_artifact, issue)
        except (ValueError, OSError, RecursionError, TypeError, KeyError, AttributeError):
            fail("Draft artifact could not be validated. Review the generation workflow output.\n")
    else:
        try:
            model = get_model()
        except Exception:
            model = None
        try:
            paper, notes = make_draft(issue, model=model, review_context=context)
        except ValueError as exc:
            paper = None
            notes = review_notes(issue, [], [str(exc)], draft=False)
    if submit:
        from cwm.intake.submit import submit_paper

        catalog, vocab = load_catalog()
        url, created = submit_paper(submit, paper, catalog, vocab, notes, issue=issue["number"])
        print("Created" if created else "Already proposed", url)
        return
    review_path = pr_body
    if review_path is None:
        with tempfile.NamedTemporaryFile(prefix="cwm-paper-review-", suffix=".md", delete=False) as file:
            review_path = Path(file.name)
    review_path.write_text(notes)
    if paper:
        if artifact_dir is not None:
            write_draft_artifact(artifact_dir, paper, context)
            print("Draft artifact prepared.")
        else:
            print(write_new_record(ROOT, paper).relative_to(ROOT))
    else:
        print("Manual review required.")
        if os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
                summary.write(notes)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as output:
            output.write(f"draft_available={str(bool(paper)).lower()}\n")
    print(f"Review checklist: {review_path}")
