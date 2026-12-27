"""One automated paper review per revision. Only trusted jobs can publish it."""

import re
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal

from pydantic import Field

from cwm import ROOT, actions, automation
from cwm.agents.llm import get_model, research, usage_limit_message
from cwm.agents.source_tools import SourceReader
from cwm.catalog.identifiers import identifier_key, paper_keys, publication_links
from cwm.catalog.json_source import decode_json
from cwm.catalog.taxonomy import parse_taxonomy, taxonomy_navigation
from cwm.github import GitHub, GitHubError
from cwm.review import markdown_literal
from cwm.review.approval import automatic_ci
from cwm.review.pr_context import (
    ReviewRevision,
    authorize,
    latest_status,
    review_key,
    review_status_context,
    revision_status,
    same_revision,
    snapshot,
)
from cwm.schema.common import HttpsUrl, LocalId, PaperId, SourceModel, Text

MARKER = "<!-- cwm-review -->"


class Nomination(SourceModel):
    node: LocalId
    paper_id: PaperId | None = None
    object: str | None = None
    decision: Literal["agree", "disagree", "suggest"]
    reason: Text = Field(max_length=400)


class ScopeAssessment(SourceModel):
    decision: Literal["in_scope", "out_of_scope", "uncertain"]
    reason: Text = Field(max_length=400)


class ReviewCitation(SourceModel):
    paper_id: PaperId
    url: HttpsUrl = Field(max_length=2048)
    location: Text = Field(max_length=400)
    scope: ScopeAssessment | None = Field(
        default=None, description="Attach to exactly one primary citation per paper."
    )


class Report(SourceModel):
    critical: list[Text] = Field(default_factory=list, max_length=12)
    blockers: list[Text] = Field(default_factory=list, max_length=12)
    incomplete: list[Text] = Field(default_factory=list, max_length=3)
    corrections: list[Text] = Field(default_factory=list, max_length=3)
    evidence: list[ReviewCitation] = Field(default_factory=list, max_length=24)
    limitations: list[str] = Field(default_factory=list, max_length=12)
    taxonomy: list[Nomination] = Field(default_factory=list, max_length=12)

    @property
    def exclusions(self):
        return [
            f"{e.paper_id} — Out of scope. {e.scope.reason}"
            for e in self.evidence
            if e.scope and e.scope.decision == "out_of_scope"
        ]

    @property
    def verdict(self) -> Literal["changes", "incomplete", "passed"]:
        if self.exclusions or self.critical or self.blockers:
            return "changes"
        if self.incomplete or not self.evidence:
            return "incomplete"
        included = {e.paper_id for e in self.evidence if e.scope and e.scope.decision == "in_scope"}
        if any(
            e.paper_id not in included or (e.scope and e.scope.decision == "uncertain") for e in self.evidence
        ):
            return "incomplete"
        return "passed"


class ReviewArtifact(SourceModel):
    inputs: str = Field(pattern=r"^[a-f0-9]{64}$")
    revision: ReviewRevision
    report: Report


def check_coverage(snap, report):
    papers = {p["paper_id"]: p["after"] for p in snap.proposals}
    covered = set()
    assessed = set()
    for item in report.evidence:
        if item.paper_id not in papers:
            raise ValueError("Cite only papers in this PR.")
        paper = papers[item.paper_id]
        if (
            item.url in publication_links(paper)
            or item.url == paper["verification"]["source"]
            or identifier_key(item.url) in paper_keys(paper)
        ):
            covered.add(item.paper_id)
        elif item.scope:
            raise ValueError("Attach scope only to a primary source for that paper.")
        if item.scope:
            if item.paper_id in assessed:
                raise ValueError("Give exactly one scope assessment per paper.")
            assessed.add(item.paper_id)
    if report.incomplete:
        return
    if missing := papers.keys() - covered:
        raise ValueError(
            f"Inspect and cite a primary paper source for each missing ID: {sorted(missing)}. "
            "If no more tools are available, list unverified IDs and gaps in incomplete."
        )

    if missing := papers.keys() - assessed:
        raise ValueError(f"Give a scope decision and reason on a primary citation for {sorted(missing)}.")


def assess(snap, *, usage=None):
    config = automation.settings().review
    if snap.invalid or snap.mixed:
        return Report(blockers=(snap.invalid + (["Separate unrelated changes."] if snap.mixed else []))[:12])
    if not config.enabled:
        return Report(
            incomplete=["Automated paper review disabled. Enable it on main and request a fresh review."]
        )
    tree, errors = parse_taxonomy(ROOT)
    if errors:
        raise GitHubError("Invalid trusted taxonomy")
    nodes = taxonomy_navigation(tree)
    context = dict(
        changes=[{k: p[k] for k in ("before", "after")} for p in snap.proposals],
        taxonomy=nodes,
        nominations=snap.nominations,
        suggestions=snap.suggestions,
    )
    reader = SourceReader(
        max_calls=config.max_tool_calls,
        max_bytes=30 * 1024 * 1024,
        deadline=time.monotonic() + config.timeout_seconds,
    )
    model = get_model("review")
    if not model:
        raise GitHubError("Missing credentials for automated paper review")

    def validate(report):
        if any(e.url not in reader.inspected_urls for e in report.evidence):
            raise ValueError("Cite only exact URLs inspected with fetch_url.")
        check_coverage(snap, report)

    from pydantic_ai.exceptions import UsageLimitExceeded

    try:
        report = research(
            model,
            "review",
            context,
            Report,
            reader=reader,
            validate=validate,
            taxonomy=tree,
            usage=usage,
        )
    except UsageLimitExceeded as exc:
        return Report(incomplete=[usage_limit_message(exc)])
    except TimeoutError:
        return Report(incomplete=["Research timed out before validation."])

    proposed = {item.strip(" \t`*-") for item in re.split(r"[,\n]", snap.suggestions)} & nodes.keys()
    nominated = {key: {row["node"] for row in rows} for key, rows in snap.nominations.items()}
    sole = snap.proposals[0]["paper_id"] if len(snap.proposals) == 1 else None

    def relevant(note):
        known = note.node in proposed or note.node in nominated.get(note.paper_id or sole, ())
        return note.node in nodes and known == (note.decision != "suggest")

    report.taxonomy = [note for note in report.taxonomy if relevant(note)]
    return report


def scope_summary(snap, report):
    labels = {
        "in_scope": "🟢 In scope",
        "out_of_scope": "🔴 Out of scope",
        "uncertain": "🟡 Scope uncertain",
    }
    citations = {e.paper_id: (i, e) for i, e in enumerate(report.evidence, 1) if e.scope}
    rows = []
    for proposal in snap.proposals:
        paper_id = proposal["paper_id"]
        if paper_id not in citations:
            rows.append(f"- ⚪ **Scope not assessed** · {markdown_literal(paper_id)}")
            continue
        index, citation = citations[paper_id]
        assessment = citation.scope
        rows.append(
            f"- **{labels[assessment.decision]}** · {markdown_literal(paper_id)} — "
            f"{markdown_literal(assessment.reason)} "
            f"(evidence {index}, {markdown_literal(citation.location)})"
        )
    return "### Collection scope\n\n" + ("\n".join(rows) or "⚪ **Scope not assessed**")


def summary(snap, report, previous=""):
    verdict = report.verdict
    critical = report.exclusions + report.critical
    title, guidance = {
        "changes": ("Changes required", "Fix P0 and P1 items before approval."),
        "incomplete": ("Review incomplete", "Request a fresh review before approval."),
        "passed": (
            "Review passed",
            "No required edits. Strict CI and independent approval are still required.",
        ),
    }[verdict]
    lines = [
        f"{MARKER}<!-- verdict:{verdict} --><!-- revision:{snap.head_sha}:{snap.base_sha} -->",
        "## Automated paper review",
        scope_summary(snap, report),
        f"**{title}** · P0 {len(critical)} · P1 {len(report.blockers)} · P2 {len(report.corrections)}",
        guidance,
        f"Head `{snap.head_sha}` · base `{snap.base_sha}`",
    ]
    if verdict == "passed" and previous.startswith(f"{MARKER}<!-- verdict:changes -->"):
        lines.append("**Resolved** — no prior blocking findings remain on this revision.")
    requests = []
    for p in [] if snap.invalid else snap.proposals:
        old = (p["before"] or {}).get("module_coverage", {})
        for name, module in p["after"].get("module_coverage", {}).items():
            if isinstance(module, dict) and module.get("status") == "reviewed" and old.get(name) != module:
                requests.append(f"{p['paper_id']} / {name} — {module.get('scope')}")
    for label, items in [
        ("P0 · Critical", critical),
        ("P1 · Required fixes", report.blockers),
        ("Verification gaps", report.incomplete),
        ("Confirm before approval", requests),
        ("P2 · Optional suggestions", report.corrections),
        (
            "Evidence",
            [f"[{i}] {e.paper_id} — {e.url} — {e.location}" for i, e in enumerate(report.evidence, 1)],
        ),
        ("Limitations", report.limitations),
    ]:
        if items:
            lines.extend(["### " + label, *["- " + markdown_literal(i) for i in items]])
    if report.taxonomy:
        icons = {"agree": "✅", "disagree": "❌", "suggest": "💡"}
        lines.append("### Taxonomy (optional)")
        lines.extend(
            f"- {icons[n.decision]} {markdown_literal(n.node)} {markdown_literal(n.paper_id or '')} {markdown_literal(n.object or '')} — {markdown_literal(n.reason)}"
            for n in report.taxonomy
        )
    text = "\n\n".join(lines)
    if len(text.encode()) > 60000:
        raise GitHubError("Split the PR to keep all confirmation requests visible")
    return text


def check_hourly_limit(client, since, limit):
    # A conservative run ceiling, independent of the provider's spending limit.
    runs = client.pages(
        client.repo("/actions/workflows/paper-review.yml/runs"),
        {"created": ">=" + since, "exclude_pull_requests": "true"},
        key="workflow_runs",
    )
    # The workflow guard skips ordinary comments before any job runs.
    # Count failures and in-flight runs regardless of their display names.
    if sum(r["conclusion"] != "skipped" for r in runs) > limit:
        raise GitHubError("Hourly review limit exceeded")


def review_comment(client, pr):
    return next(
        (
            c
            for c in client.comments(pr)
            if c["user"]["login"] == "github-actions[bot]" and c["body"].startswith(MARKER)
        ),
        None,
    )


def post_status(client, snap, state):
    description = f"Base {snap.base_sha}"
    if state == "success":
        description += f" inputs {review_key(snap)}"
    client.post(
        client.repo("/statuses/" + snap.head_sha),
        dict(context=review_status_context(snap.number), state=state, description=description),
    )


def reuse_research(client, snap):
    """A comment locates the original report. Only a trusted success attests to its inputs."""
    if snap.invalid or snap.mixed or not automation.settings().review.enabled:
        return False
    comment = review_comment(client, snap.number)
    if not comment:
        return False
    source = re.match(
        re.escape(MARKER) + r"<!-- verdict:passed --><!-- revision:([a-f0-9]{40}):([a-f0-9]{40}) -->",
        comment["body"],
    )
    if not source:
        return False
    key = review_key(snap)
    prior = latest_status(client, snap.number, source[1])
    if (
        not prior
        or prior["state"] != "success"
        or prior.get("description") != f"Base {source[2]} inputs {key}"
    ):
        return False
    # Recheck identities, transitions and the merged catalog against today's trusted base.
    checked = current_snapshot(client, snap.number, snap.head_sha)
    if (
        not checked
        or checked.invalid
        or checked.mixed
        or checked.base_sha != snap.base_sha
        or review_key(checked) != key
    ):
        return False
    post_status(client, checked, "success")
    actions.summary(
        f"Reused unchanged research from `{source[1]}` after validation against `{checked.base_sha}`."
    )
    return True


def start(
    *,
    repository: str,
    pr: int,
    head: str | None = None,
    actor: str | None = None,
    ci_run: int | None = None,
):
    client = GitHub(repository)
    snap = snapshot(client, pr, inspect=False)
    if not snap.paper_paths or snap.draft:
        return
    if ci_run is not None:
        if head != snap.head_sha:
            raise GitHubError("PR changed after CI")
        if snap.mixed or snap.invalid or not snap.contributor or not automatic_ci(client, snap, ci_run):
            raise GitHubError("Expected successful strict validation for this paper PR revision")
        if revision_status(client, snap) or reuse_research(client, snap):
            return
    elif not actor or not authorize(client, actor):
        raise GitHubError("Maintainer required")
    post_status(client, snap, "pending")
    actions.output("head", snap.head_sha)


def current_snapshot(client, pr, head):
    snap = snapshot(client, pr, inspect=True)
    if not snap.paper_paths or snap.draft:
        return None
    if snap.head_sha != head:
        raise GitHubError("PR changed during review")
    return snap


def assess_revision(*, repository: str, pr: int, head: str, file: Path):
    client = GitHub(repository)
    if not (snap := current_snapshot(client, pr, head)):
        return
    config = automation.settings().review
    if config.enabled and not (snap.invalid or snap.mixed):
        since = (datetime.now(UTC) - timedelta(hours=1)).isoformat(timespec="seconds")
        check_hourly_limit(client, since, config.hourly_limit)
    file.write_text(
        ReviewArtifact(inputs=review_key(snap), revision=snap.context, report=assess(snap)).model_dump_json()
    )


def publish(*, repository: str, pr: int, head: str, file: Path):
    client = GitHub(repository)
    if not (snap := current_snapshot(client, pr, head)):
        return
    if file.is_file():
        try:
            payload = ReviewArtifact.model_validate(decode_json(file.read_bytes()))
        except ValueError as exc:
            raise GitHubError("Invalid review artifact") from exc
        if payload.revision != snap.context or payload.inputs != review_key(snap):
            raise GitHubError("Review result no longer matches the current PR")
        report = payload.report
        if report.evidence:
            check_coverage(snap, report)
    else:
        report = Report(incomplete=["Review unavailable. Check the research job log."])
    comment = review_comment(client, pr)
    text = summary(snap, report, comment["body"] if comment else "")
    if not same_revision(client, snap):
        raise GitHubError("PR changed before publishing review")
    if comment:
        client.patch(client.repo(f"/issues/comments/{comment['id']}"), {"body": text})
    else:
        client.post(client.repo(f"/issues/{pr}/comments"), {"body": text})
    if not same_revision(client, snap):
        raise GitHubError("PR changed while publishing review")
    post_status(
        client,
        snap,
        "success" if report.verdict == "passed" and automation.settings().review.enabled else "failure",
    )
