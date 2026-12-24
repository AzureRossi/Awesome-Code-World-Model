"""One automated paper review per revision. Only trusted jobs can publish it."""

import os
import re
import time
from datetime import UTC, datetime, timedelta
from typing import Literal

from pydantic import Field

from cwm import ROOT, automation
from cwm.agents.llm import get_model, research
from cwm.agents.source_tools import SourceReader
from cwm.catalog.curation import parse_curation, taxonomy_navigation
from cwm.catalog.identifiers import identifier_key, paper_keys, publication_links
from cwm.catalog.json_source import decode_json
from cwm.github import GitHub, GitHubError
from cwm.review.approval import validated_run
from cwm.review.pr_context import (
    ReviewRevision,
    authorize,
    current_review,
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


class ReviewCitation(SourceModel):
    paper_id: PaperId
    url: HttpsUrl = Field(max_length=2048)
    location: Text = Field(max_length=400)


class Report(SourceModel):
    critical: list[Text] = Field(default_factory=list, max_length=12)
    blockers: list[Text] = Field(default_factory=list, max_length=12)
    incomplete: list[Text] = Field(default_factory=list, max_length=3)
    corrections: list[Text] = Field(default_factory=list, max_length=3)
    evidence: list[ReviewCitation] = Field(default_factory=list, max_length=24)
    limitations: list[str] = Field(default_factory=list, max_length=12)
    taxonomy: list[Nomination] = Field(default_factory=list, max_length=12)

    @property
    def verdict(self) -> Literal["changes", "incomplete", "passed"]:
        if self.critical or self.blockers:
            return "changes"
        if self.incomplete or not self.evidence:
            return "incomplete"
        return "passed"


class ReviewArtifact(SourceModel):
    revision: ReviewRevision
    report: Report


def check_coverage(snap, report):
    papers = {p["paper_id"]: p["after"] for p in snap.proposals}
    covered = set()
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
    if missing := papers.keys() - covered:
        raise ValueError(f"Inspect and cite a primary paper source for each missing ID: {sorted(missing)}")


def assess(snap, *, usage=None):
    config = automation.settings()["review"]
    if snap.invalid or snap.mixed or snap.publication_errors:
        return Report(
            blockers=(
                snap.invalid
                + snap.publication_errors
                + (["Separate unrelated changes."] if snap.mixed else [])
            )[:12]
        )
    if not config["enabled"]:
        return Report(
            incomplete=["Automated paper review disabled. Enable it on main and request a fresh review."]
        )
    if len(snap.proposals) > config["max_papers"]:
        return Report(blockers=["Split this proposal into smaller reviews."])
    tree, errors = parse_curation(ROOT)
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
        max_calls=config["max_tool_calls"],
        max_bytes=30 * 1024 * 1024,
        deadline=time.monotonic() + config["timeout_seconds"],
    )
    model = get_model("review")
    if not model:
        raise GitHubError("Missing credentials for automated paper review")

    def validate(report):
        if any(e.url not in reader.inspected_urls for e in report.evidence):
            raise ValueError("Cite only exact URLs inspected with fetch_url.")
        if not report.incomplete:
            check_coverage(snap, report)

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
    proposed = set(re.findall("[a-z0-9-]+", snap.suggestions))
    for ids in snap.nominations.values():
        proposed.update(row["node"] for row in ids)
    report.taxonomy = [
        n for n in report.taxonomy if n.node in nodes and (n.node in proposed) == (n.decision != "suggest")
    ]
    return report


def safe(value):
    return "`" + " ".join(str(value).split()).replace("`", "ˋ").replace("@", "＠")[:700] + "`"


def summary(snap, report, previous=""):
    verdict = report.verdict
    title, guidance = {
        "changes": ("Changes required", "Fix P0 and P1 items before approval."),
        "incomplete": ("Review incomplete", "Request a fresh review before approval."),
        "passed": (
            "Review passed",
            "No required edits. Strict CI and independent approval are still required.",
        ),
    }[verdict]
    lines = [
        f"{MARKER}<!-- verdict:{verdict} -->",
        "## Automated paper review",
        f"**{title}** · P0 {len(report.critical)} · P1 {len(report.blockers)} · P2 {len(report.corrections)}",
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
        ("P0 · Critical", report.critical),
        ("P1 · Required fixes", report.blockers),
        ("Verification gaps", report.incomplete),
        ("Confirm before approval", requests),
        ("P2 · Optional suggestions", report.corrections),
        ("Evidence", [f"{e.paper_id} — {e.url} — {e.location}" for e in report.evidence]),
        ("Limitations", report.limitations),
    ]:
        if items:
            lines.extend(["### " + label, *["- " + safe(i) for i in items]])
    if report.taxonomy:
        icons = {"agree": "✅", "disagree": "❌", "suggest": "💡"}
        lines.append("### Taxonomy (optional)")
        lines.extend(
            f"- {icons[n.decision]} {safe(n.node)} {safe(n.paper_id or '')} {safe(n.object or '')} — {safe(n.reason)}"
            for n in report.taxonomy
        )
    text = "\n\n".join(lines)
    if len(text.encode()) > 60000:
        raise GitHubError("Split the PR to keep all confirmation requests visible")
    return text


def check_hourly_limit(client, since):
    # A conservative run ceiling, independent of the provider's spending limit.
    limit = automation.settings()["review"]["hourly_limit"]
    runs = client.pages(
        client.repo("/actions/workflows/paper-review.yml/runs"),
        {"created": ">=" + since, "exclude_pull_requests": "true"},
        key="workflow_runs",
    )
    # The workflow guard skips ordinary comments before any job runs.
    # Count failures and in-flight runs regardless of their display names.
    if sum(r["conclusion"] != "skipped" for r in runs) > limit:
        raise GitHubError("Hourly review limit exceeded")


def approved_bot_ci(client, snap, run_id):
    """GitHub records approval of a bot PR as attempt 2 of an action_required run."""
    if snap.author != "github-actions[bot]" or snap.head_repo != snap.repository or snap.mixed:
        return False
    run = validated_run(client, snap)
    return bool(
        run
        and str(run["id"]) == run_id
        and run["run_attempt"] == 2
        and run["actor"]["login"] == snap.author
        and run["head_repository"]["full_name"] == snap.head_repo
        and run["head_sha"] == snap.head_sha
        and run["conclusion"] in (None, "success")
        and authorize(client, run["triggering_actor"]["login"])
        and client.get(client.repo(f"/actions/runs/{run['id']}/attempts/1"))["conclusion"]
        == "action_required"
    )


def run(command, repository, pr, file, head, actor):
    client = GitHub(repository, os.environ["GITHUB_TOKEN"])
    snap = snapshot(client, pr, inspect=command != "start")
    if not snap.paper_paths or snap.draft:
        return
    approved_ci = os.getenv("APPROVED_CI") if command == "start" else None
    if approved_ci:
        if actor != "github-actions[bot]" or not approved_bot_ci(client, snap, approved_ci):
            raise GitHubError("Expected approved CI for this bot PR revision")
        if revision_status(client, snap):
            print("This revision already received a review request.")
            return
    elif actor and not authorize(client, actor):
        raise GitHubError("Maintainer required")

    def status(state):
        client.post(
            client.repo("/statuses/" + snap.head_sha),
            dict(context=review_status_context(pr), state=state, description=f"Base {snap.base_sha}"),
        )

    if command == "start":
        if head is not None and head != snap.head_sha:
            raise GitHubError("PR changed after CI")
        if head is not None and current_review(client, snap):
            print("This head and base already passed automated review.")
            return
        status("pending")
        with open(os.environ["GITHUB_OUTPUT"], "a") as out:
            print("head=" + snap.head_sha, file=out)
        return
    if snap.head_sha != head:
        raise GitHubError("PR changed during review")
    if command == "review":
        if automation.settings()["review"]["enabled"] and not (
            snap.invalid or snap.mixed or snap.publication_errors
        ):
            since = (datetime.now(UTC) - timedelta(hours=1)).isoformat(timespec="seconds")
            check_hourly_limit(client, since)
        file.write_text(ReviewArtifact(revision=snap.context, report=assess(snap)).model_dump_json())
        return
    if file.is_file():
        try:
            payload = ReviewArtifact.model_validate(decode_json(file.read_bytes()))
        except ValueError as exc:
            raise GitHubError("Invalid review artifact") from exc
        if payload.revision != snap.context:
            raise GitHubError("Review result no longer matches the current PR")
        report = payload.report
        if report.verdict == "passed":
            check_coverage(snap, report)
    else:
        report = Report(incomplete=["Review unavailable. Check the research job log."])
    comment = next(
        (
            c
            for c in client.comments(pr)
            if c["user"]["login"] == "github-actions[bot]" and c["body"].startswith(MARKER)
        ),
        None,
    )
    text = summary(snap, report, comment["body"] if comment else "")
    if not same_revision(client, snap):
        raise GitHubError("PR changed before publishing review")
    if comment:
        client.patch(client.repo(f"/issues/comments/{comment['id']}"), {"body": text})
    else:
        client.post(client.repo(f"/issues/{pr}/comments"), {"body": text})
    if not same_revision(client, snap):
        raise GitHubError("PR changed while publishing review")
    status(
        "success" if report.verdict == "passed" and automation.settings()["review"]["enabled"] else "failure"
    )
