"""Shared scheduled maintenance and offline queue inspection."""

import json
import sys
from contextlib import ExitStack
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Event
from typing import Literal
from xml.etree.ElementTree import ParseError

from sqlalchemy import func, or_, select, update

from cwm import automation
from cwm.agents import llm
from cwm.agents.usage import collect_usage
from cwm.catalog.identifiers import identifier_index
from cwm.catalog.json_source import digest
from cwm.catalog.loader import load_catalog
from cwm.catalog.validate import validate_catalog
from cwm.errors import CwmError
from cwm.maintenance import arxiv_revisions
from cwm.maintenance.db import checkpoint, connect
from cwm.maintenance.models import State, Work
from cwm.maintenance.proposal_notes import proposal_notes
from cwm.maintenance.queue import (
    retire_older_versions,
    run_parallel,
    runtime,
    save,
    start_work,
    state,
)
from cwm.maintenance.release_links import filter_changes
from cwm.maintenance.screen import screen
from cwm.maintenance.sync import RECENT_DAYS, daily_upvotes, sync
from cwm.maintenance.updates import classify_updates, preserve_followup, updates

Action = Literal[
    "daily",
    "weekly",
    "sync",
    "updates",
    "process",
    "submit",
    "status",
    "retry",
    "initialize",
]


def task_filter(task):
    paper = Work.source["paper"].as_string()
    return paper.is_not(None) if task == "weekly" else paper.is_(None)


def backlog(db, task):
    stages = ("ready", "research", "initial", "grading", "deferred", "manual", "waiting", "retry")
    counts = (
        select(Work.stage, func.count()).where(task_filter(task), Work.stage.in_(stages)).group_by(Work.stage)
    )
    return dict(db.execute(counts).all())


def summary(db, stage, limit):
    recent = select(
        Work.id,
        Work.stage,
        Work.received,
        Work.reason,
        Work.pr,
        Work.source["title"].as_string().label("title"),
    )
    if stage is not None:
        recent = recent.where(Work.stage == stage)
    recent = recent.order_by(Work.received.desc(), Work.id).limit(limit)
    cursors = select(State.key, State.value).where(State.key.startswith("through:"))
    return {
        "backlog": {name: backlog(db, name) for name in ("daily", "weekly")},
        "sync_through": dict(db.execute(cursors).all()),
        "counts": dict(db.execute(select(Work.stage, func.count()).group_by(Work.stage)).all()),
        "recent": [dict(r) for r in db.execute(recent).mappings()],
    }


def recover(db, key=None):
    """Resume failed batches and legacy waiting rows only on explicit retry."""
    with checkpoint(db):
        if key:
            row = db.get(Work, key)
            if not row or row.stage not in ("retry", "waiting", "manual", "rejected", "deferred") or row.pr:
                raise CwmError(
                    "Specify an unsubmitted waiting, manual, retry, deferred or rejected candidate"
                )
            stage = (
                row.resume_stage
                if row.resume_stage in ("initial", "grading", "research")
                else ("research" if "paper" in row.source else "initial")
            )
            row.move(stage, "Explicit retry", row.result if stage == "grading" else None)
        else:
            db.execute(
                update(Work)
                .where(
                    Work.stage.in_(("waiting", "retry")),
                    Work.resume_stage.in_(("initial", "grading", "research")),
                    Work.pr.is_(None),
                )
                .values(stage=Work.resume_stage, resume_stage=None, reason="Explicit retry")
            )


def inspect_queue(path, report, stage, limit, candidate, daily_limit):
    with connect(path, readonly=True) if path.exists() else connect(":memory:") as db:
        report.update(summary(db, stage, limit or 20))
        if report["task"] == "weekly":
            queued = report["backlog"]["weekly"]
            report.update(
                scan_limit=limit or "all due papers",
                queued_research=queued.get("research", 0),
                ready=queued.get("ready", 0),
            )
        else:
            report["initial_papers"] = limit or (
                daily_limit if report["action"] == "daily" else report["counts"].get("initial", 0)
            )
        if candidate:
            row = db.execute(select(Work.result, Work.source).where(Work.id == candidate)).one_or_none()
            if not row:
                raise CwmError("Unknown candidate")
            report["source"] = row.source
            report["result"] = row.result


def process(db, config, catalog, vocab, task, limit):
    result = {}
    try:
        with collect_usage() as rows:
            if task == "daily":
                result["screened"] = screen(db, llm.classify, config, limit or config.maintenance.daily_limit)
            result["research"] = prepare(db, config, catalog, vocab, task=task)
    except llm.ProviderError as exc:
        raise CwmError(
            f"Processing stopped ({exc}). Check provider access, quota and waiting candidates before retry."
        ) from exc
    return dict(result, run_usage=rows)


def run(
    action: Action = "status",
    *,
    state_dir: Path | None = None,
    days: int | None = None,
    limit: int | None = None,
    stage: str | None = None,
    candidate: str | None = None,
    repository: str | None = None,
    dry_run: bool = False,
    task: Literal["daily", "weekly"] | None = None,
):
    """Run an explicit maintenance operation. Submission requires --repository."""
    config = automation.settings()
    if limit is not None and limit < 1 or days is not None and not 1 <= days <= 365:
        raise CwmError("Use a positive limit and days 1..365")
    if action in ("process", "submit") and (not task or limit is not None):
        raise CwmError("Specify --task daily or weekly without --limit")
    if action == "daily" and limit and limit > config.maintenance.daily_limit and not dry_run:
        raise CwmError("Screening limit exceeds daily_limit")
    if action in ("daily", "weekly"):
        task = action
    if bool(repository) != (action == "submit"):
        raise CwmError("Use submit with --repository OWNER/REPO")
    folder = runtime(state_dir or Path.home() / "Documents/Awesome-Code-World-Model/runtime")
    path = folder / "maintenance.sqlite3"
    report = {
        "runtime": str(folder),
        "action": action,
        "task": task,
        "categories": config.maintenance.categories,
    }
    if task in ("daily", "weekly"):
        report["research_limit"] = getattr(config.maintenance, f"{task}_research_limit")
    if dry_run or action == "status":
        inspect_queue(path, report, stage, limit, candidate, config.maintenance.daily_limit)
        print(json.dumps(report, indent=2))
        return 0
    if action in ("daily", "weekly", "process") and not llm.api_key():
        if action == "process" and path.exists():
            inspect_queue(path, report, stage, limit, candidate, config.maintenance.daily_limit)
            if report["backlog"][task].get("ready"):
                report["resume"] = "Submit the prepared batch"
                print(json.dumps(report, indent=2))
                return 0
        raise CwmError("Set LLM_API_KEY for research or use --dry-run")
    import fcntl

    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (folder / "run.lock").open("a") as lock, ExitStack() as stack:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        db = stack.enter_context(connect(path))
        if action == "retry":
            recover(db, candidate)
        elif action == "process" and backlog(db, task).get("ready"):
            report["resume"] = "Submit the prepared batch"
        elif action != "initialize":
            catalog, vocab = load_catalog()
            if errors := validate_catalog(catalog, vocab):
                raise CwmError("Use a valid formal checkout: " + errors[0].message)
            papers = catalog["papers"]
            if action in ("daily", "sync"):
                report["sync"] = sync(db, papers, config, days)
                votes = daily_upvotes(datetime.now(UTC).date())
                with checkpoint(db):
                    save(db, "hf_upvotes", votes)
            elif action in ("weekly", "updates"):
                report["updates"] = updates(db, papers, limit or len(papers))
            if action in ("daily", "weekly", "process"):
                report.update(process(db, config, catalog, vocab, task, limit))
            elif action == "submit":
                report["created"] = submit_ready(db, catalog, vocab, repository, task=task)
        report.update(summary(db, stage, 20))
    print(json.dumps(report, indent=2))
    return int(any("error" in row for row in report.get("sync", {}).values()))


def research_result(proposal, before, base, source, draft=None):
    result = proposal.model_dump(exclude={"facts"})
    if before and ("changes" in source or "arxiv" in source):
        if "arxiv" in source and base != before:
            result["evidence"].append(arxiv_revisions.evidence(source))
        leads = classify_updates(source, before, draft or before)
        result["leads"] = leads
        if not leads["applied"]:
            stage = "manual" if leads["unresolved"] else "rejected"
            return (stage, "No detected change addressed", result)
    if not before and not draft and proposal.out_of_scope:
        return ("rejected", "Out of scope", result)
    if not draft or draft == before:
        stage = "manual" if proposal.uncertainties else "rejected"
        return (stage, "No substantiated change", result)
    result.update(draft=draft, source_digest=digest(before) if before else None)
    return ("ready", "Independent review required", result)


def research_queue(db, task, *, today=None):
    query = select(Work).where(Work.stage == "research", task_filter(task))
    published = Work.source["published"].as_string()
    if task == "weekly":
        publication = or_(
            Work.source["changes", "publication"].as_string().is_not(None),
            Work.source["changes", "conference"].as_string().is_not(None),
        )
        return db.scalars(
            query.order_by(
                (Work.reason == "relevant").desc(),
                publication.desc(),
                Work.received.desc(),
                published.desc(),
                Work.id,
            )
        ).all()

    votes = state(db, "hf_upvotes", {})
    today = today or datetime.now(UTC).date()
    first = (today - timedelta(days=RECENT_DAYS - 1)).isoformat()
    last = today.isoformat()

    def priority(row):
        source = row.source
        recent = first <= (source.get("published") or "") <= last
        return (
            row.reason == "core",
            recent,
            votes.get(source.get("arxiv"), 0),
        )

    # Stable sort preserves publication date and ID within each priority and vote count.
    rows = db.scalars(query.order_by(published.desc(), Work.id))
    return sorted(rows, key=priority, reverse=True)


def investigate(source, before, base, aid, records, catalog, vocab, stopped):
    from cwm.intake.proposals import InvalidProposal, bibliography, fact_check

    try:
        metadata = base or bibliography(aid, set(records))
    except (ValueError, OSError, ParseError) as exc:
        return ("retry", "Metadata fetch failed", {"error": str(exc)})
    # A peer may have hit a provider failure while this worker fetched metadata.
    if stopped.is_set():
        return None
    try:
        proposal, draft = fact_check(
            metadata,
            source if before else {},
            vocab,
            llm.get_model(),
            catalog,
            before=before,
            allow_draft=before is None,
            discovery=before is None,
        )
        return research_result(proposal, before, base, source, draft)
    except llm.ProviderError as exc:
        if exc.transient:
            return ("retry", str(exc), None)
        stopped.set()
        raise
    except InvalidProposal as exc:
        return ("manual", str(exc), {"uncertainties": [str(exc)]})
    except Exception:
        stopped.set()
        raise


def prepare(db, config, catalog, vocab, *, task):
    from functools import partial

    from cwm.intake.proposals import validate_draft

    if task == "daily":
        retire_older_versions(db)
    stats = {"attempted": 0, "prepared": 0}
    records = {p["id"]: p for p in catalog["papers"]}
    index = identifier_index(catalog["papers"])["by_external"]
    rows = research_queue(db, task)

    limit = getattr(config.maintenance, f"{task}_research_limit")
    claimed = 0
    stopped = Event()

    def submit(row):
        nonlocal claimed
        if stopped.is_set():
            return None
        stats["attempted"] += 1
        key = row.id
        source = deepcopy(row.source)
        aid = source.get("arxiv", key)
        before = records.get(source.get("paper"))
        if not before and ("arxiv:" + aid in index or "paper" in source):
            with checkpoint(db):
                row.move("manual", "Reconcile changed identity")
            return None
        if before and "changes" in source:
            source["changes"] = filter_changes(before, source["changes"])
            if not source["changes"] and not source.get("arxiv"):
                with checkpoint(db):
                    # Filtering a stale lead must preserve the previous checkpoint result.
                    row.move("rejected", "No new resource leads", row.result)
                return None
        base = before
        is_revision = before is not None and "arxiv" in source
        if is_revision:
            try:
                base, research = arxiv_revisions.revision(before, source, received=row.received)
                if not research and not source.get("changes"):
                    if base == before:
                        with checkpoint(db):
                            row.move("rejected", "Already current")
                        return None
                    validate_draft(catalog, vocab, base, before)
                    result = dict(
                        draft=base,
                        source_digest=digest(before),
                        leads=classify_updates(source, before, base),
                        evidence=[arxiv_revisions.evidence(source)],
                        uncertainties=[],
                    )
                    with checkpoint(db):
                        row.move("ready", "Verified arXiv metadata", result)
                    stats["prepared"] += 1
                    return None
            except ValueError as exc:
                with checkpoint(db):
                    row.move("manual", "Revision conflict", {"error": str(exc)})
                return None
        if claimed >= limit:
            stats["limit_reached"] = True
            stats["attempted"] -= 1
            return None
        if not llm.api_key():
            raise CwmError("Set LLM_API_KEY before research")
        start_work(db, [row], "research")
        claimed += 1

        return partial(investigate, source, before, base, aid, records, catalog, vocab, stopped)

    def finish(row, decision):
        with checkpoint(db):
            if decision is None:
                # No paid request started. Keep the original source, priority and result.
                row.move("research", row.reason, row.result)
            else:
                row.move(*decision)
                stats["prepared"] += decision[0] == "ready"

    run_parallel(rows, submit, finish)
    return stats


def open_pr(db, row, catalog, vocab, repo, cache=None):
    from cwm.intake.submit import InvalidProposal, submit_paper

    result = deepcopy(row.result)
    if not isinstance(result, dict) or not result.get("draft"):
        with checkpoint(db):
            row.move("manual", "Missing proposal result; inspect checkpoint")
        return False
    draft = result["draft"]
    before = next((p for p in catalog["papers"] if p["id"] == draft["id"]), None)
    if (digest(before) if before else None) != result["source_digest"]:
        with checkpoint(db):
            row.move("manual", "Formal record changed; reconcile before submission", result)
        return False
    source = deepcopy(row.source)
    leads = None
    if before and ("changes" in source or "arxiv" in source):
        if "changes" in source:
            source["changes"] = filter_changes(before, source["changes"])
        leads = classify_updates(source, before, draft)
        result["leads"] = leads
        if not leads["applied"]:
            with checkpoint(db):
                row.move("manual", "No detected change addressed", result)
            return False
    notes = proposal_notes(before, draft, result, leads)
    if len(notes) > 24000:
        with checkpoint(db):
            row.move("manual", "Too many changes for one review", result)
        return False
    try:
        url, created = submit_paper(
            repo,
            draft,
            catalog,
            vocab,
            notes,
            before=before,
            cache=cache,
        )
    except InvalidProposal as exc:
        with checkpoint(db):
            row.move("manual", f"Catalog conflict: {exc}", result)
        return False
    with checkpoint(db):
        if created:
            row.pr = url
            preserve_followup(db, row.id, source, result, url)
        row.move("submitted" if created else "manual", url, result)
    if created:
        print(f"Created {url}", file=sys.stderr, flush=True)
    return created


def submit_ready(db, catalog, vocab, repo, *, task):
    rows = db.scalars(
        select(Work).where(Work.stage == "ready", task_filter(task)).order_by(Work.received, Work.id)
    ).all()
    cache = {}
    return sum(open_pr(db, row, catalog, vocab, repo, cache) for row in rows)
