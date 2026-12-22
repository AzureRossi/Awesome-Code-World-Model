"""One independent research result per revision. Only trusted jobs can publish it."""

import json
import os
import re
import time
from datetime import UTC, datetime, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from cwm import ROOT, automation
from cwm.agents.llm import get_model, research
from cwm.agents.source_tools import SourceReader
from cwm.catalog.curation import parse_curation
from cwm.catalog.identifiers import identifier_key, paper_keys, publication_links
from cwm.github import GitHub, ReviewError
from cwm.review.pr_context import authorize, snapshot

MARKER = "<!-- cwm-review -->"


class Nomination(BaseModel):
    node: str
    decision: Literal["agree", "disagree", "suggest"]
    reason: str = Field(min_length=1, max_length=400)


class Evidence(BaseModel):
    paper_id: str
    url: str = Field(pattern=r"^https://\S+$", max_length=2048)
    location: str = Field(pattern=r"\S", max_length=400)


class Report(BaseModel):
    model_config = ConfigDict(extra="forbid")
    blockers: list[str] = Field(default_factory=list, max_length=12)
    questions: list[str] = Field(default_factory=list, max_length=12)
    corrections: list[str] = Field(default_factory=list, max_length=12)
    evidence: list[Evidence] = Field(default_factory=list, max_length=24)
    limitations: list[str] = Field(default_factory=list, max_length=12)
    taxonomy: list[Nomination] = Field(default_factory=list, max_length=12)


def topics(nodes):
    for node in nodes:
        yield node["id"], [node[k] for k in ("title", "question", "boundary")]
        yield from topics(node["children"])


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


def assess(snap):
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
        return Report(blockers=["Independent review disabled. Enable research on trusted main and rerun."])
    if len(snap.proposals) > config["max_papers"]:
        return Report(blockers=["Split this proposal into smaller reviews."])
    tree, errors = parse_curation(ROOT)
    if errors:
        raise ReviewError("Invalid trusted taxonomy")
    nodes = dict(pair for tab in tree["tabs"] for pair in topics(tab["nodes"]))
    context = dict(
        changes=[{k: p[k] for k in ("before", "after")} for p in snap.proposals],
        nodes=nodes,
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
        raise ReviewError("Missing independent research credentials")

    def validate(report):
        inspected = {o[k] for o in reader.observations for k in ("url", "requested_url")}
        if any(e.url not in inspected for e in report.evidence):
            raise ValueError("Cite only exact URLs inspected with fetch_url.")
        check_coverage(snap, report)

    report = research(model, "review", context, Report, reader=reader, validate=validate)
    proposed = set(re.findall("[a-z0-9-]+", snap.suggestions))
    for ids in snap.nominations.values():
        proposed.update(ids)
    report.taxonomy = [
        n for n in report.taxonomy if n.node in nodes and (n.node in proposed) == (n.decision != "suggest")
    ]
    return report


def safe(value):
    return "`" + " ".join(str(value).split()).replace("`", "ˋ").replace("@", "＠")[:700] + "`"


def summary(snap, report):
    lines = [MARKER, "## Independent paper review", f"Head `{snap.head_sha}` · base `{snap.base_sha}`"]
    requests = []
    for p in [] if snap.invalid else snap.proposals:
        old = (p["before"] or {}).get("module_coverage", {})
        for name, module in p["after"].get("module_coverage", {}).items():
            if isinstance(module, dict) and module.get("status") == "reviewed" and old.get(name) != module:
                requests.append(f"{p['paper_id']} / {name} — {module.get('scope')}")
    for label, items in [
        ("Blocking issues", report.blockers),
        ("Confirm before approval", requests),
        ("Questions", report.questions),
        ("Suggested corrections", report.corrections),
        ("Evidence", [f"{e.paper_id} — {e.url} — {e.location}" for e in report.evidence]),
        ("Limitations", report.limitations),
    ]:
        if items:
            lines.extend(["### " + label, *["- " + safe(i) for i in items]])
    if report.taxonomy:
        icons = {"agree": "✅", "disagree": "❌", "suggest": "💡"}
        lines.append("### Taxonomy (optional)")
        lines.extend(f"- {icons[n.decision]} {safe(n.node)} — {safe(n.reason)}" for n in report.taxonomy)
    text = "\n\n".join(lines)
    if len(text.encode()) > 60000:
        raise ReviewError("Split the PR to keep all confirmation requests visible")
    return text


def check_hourly_limit(client, since):
    # A conservative run ceiling, independent of the provider's spending limit.
    limit = automation.settings()["review"]["hourly_limit"]
    runs = client.pages(
        client.repo("/actions/workflows/paper-review.yml/runs"),
        {"created": ">=" + since, "exclude_pull_requests": "true"},
        key="workflow_runs",
    )
    if sum(r["conclusion"] != "skipped" and r["display_title"].startswith("PR ") for r in runs) > limit:
        raise ReviewError("Hourly review limit exceeded")


def run(command, repository, pr, file, check_id, actor):
    client = GitHub(repository, os.environ["GITHUB_TOKEN"])
    snap = snapshot(client, pr, inspect=command != "start")
    if not snap.paper_paths or snap.draft:
        return
    if actor and not authorize(client, actor):
        raise ReviewError("Maintainer required")
    if command == "start":
        client.post(client.repo("/statuses/" + snap.head_sha), dict(context="cwm/review", state="pending"))
        check = client.post(
            client.repo("/check-runs"),
            dict(
                name="cwm/research",
                head_sha=snap.head_sha,
                external_id=f"{pr}:{snap.base_sha}",
                status="in_progress",
            ),
        )
        with open(os.environ["GITHUB_OUTPUT"], "a") as out:
            print("check_id=" + str(int(check["id"])), file=out)
        return
    if command == "review":
        if automation.settings()["review"]["enabled"] and not (
            snap.invalid or snap.mixed or snap.publication_errors
        ):
            since = (datetime.now(UTC) - timedelta(hours=1)).isoformat(timespec="seconds")
            check_hourly_limit(client, since)
        file.write_text(json.dumps(dict(revision=snap.context, report=assess(snap).model_dump())))
        return
    check = client.research_check(snap)
    if not check or check["id"] != check_id or check["status"] != "in_progress":
        raise ReviewError("Stale review")
    if file.is_file():
        payload = json.loads(file.read_bytes())
        if payload["revision"] != snap.context:
            raise ReviewError("Review result no longer matches the current PR")
        report = Report.model_validate(payload["report"])
        if not report.blockers:
            check_coverage(snap, report)
    else:
        report = Report(blockers=["Review unavailable. Request a fresh review."])
    text = summary(snap, report)
    comment = next(
        (
            c
            for c in client.comments(pr)
            if str(c["user"]["id"]) == os.environ["CWM_APP_BOT_ID"] and c["body"].startswith(MARKER)
        ),
        None,
    )
    if comment:
        client.patch(client.repo(f"/issues/comments/{comment['id']}"), {"body": text})
    else:
        client.post(client.repo(f"/issues/{pr}/comments"), {"body": text})
    client.patch(
        client.repo(f"/check-runs/{check_id}"),
        dict(
            status="completed",
            conclusion="success"
            if report.evidence and not report.blockers and automation.settings()["review"]["enabled"]
            else "failure",
            output=dict(title="Paper review", summary=text),
        ),
    )
