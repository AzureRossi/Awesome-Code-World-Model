"""Shared scheduled maintenance and offline queue inspection."""

import json
import sqlite3
import sys
from contextlib import ExitStack, closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Event
from typing import Literal
from xml.etree.ElementTree import ParseError

from cwm import automation
from cwm.agents import llm
from cwm.catalog.identifiers import identifier_index
from cwm.catalog.json_source import digest
from cwm.catalog.loader import load_catalog
from cwm.catalog.validate import validate_catalog
from cwm.errors import CwmError
from cwm.maintenance import arxiv_revisions
from cwm.maintenance.queue import (
    connect,
    move,
    retire_older_versions,
    run_parallel,
    runtime,
    save,
    start_work,
    state,
)
from cwm.maintenance.release_links import filter_changes
from cwm.maintenance.screen import (
    client,
    record_usage,
    screen,
    usage,
)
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


TASK_FILTER = "(json_extract(source, '$.paper') IS NOT NULL) = ?"


def backlog(db, task):
    return dict(
        db.execute(
            f"SELECT stage,count(*) FROM work WHERE {TASK_FILTER} AND stage IN ('ready','research','initial','grading','deferred','manual','waiting','retry') GROUP BY stage",
            (task == "weekly",),
        )
    )


def summary(db, stage, limit):
    records = [
        dict(r)
        for r in db.execute(
            """SELECT id,stage,received,reason,pr,
        json_extract(source,'$.title') title FROM work WHERE (? IS NULL OR stage=?)
        ORDER BY received DESC,id LIMIT ?""",
            (stage, stage, limit),
        )
    ]
    return {
        "backlog": {name: backlog(db, name) for name in ("daily", "weekly")},
        "usage": usage(db),
        "sync_through": {
            r[0]: json.loads(r[1])
            for r in db.execute("SELECT key,value FROM state WHERE key LIKE 'through:%'")
        },
        "counts": dict(db.execute("SELECT stage,count(*) FROM work GROUP BY stage")),
        "recent": records,
    }


def recover(db, key=None):
    """Resume failed batches and legacy waiting rows only on explicit retry."""
    with db:
        if key:
            row = db.execute("SELECT * FROM work WHERE id=?", (key,)).fetchone()
            if (
                not row
                or row["stage"] not in ("retry", "waiting", "manual", "rejected", "deferred")
                or row["pr"]
            ):
                raise CwmError(
                    "Specify an unsubmitted waiting, manual, retry, deferred or rejected candidate"
                )
            stage = (
                row["resume_stage"]
                if row["resume_stage"] in ("initial", "grading", "research")
                else ("research" if "paper" in json.loads(row["source"]) else "initial")
            )
            move(
                db,
                key,
                stage,
                "Explicit retry",
                json.loads(row["result"] or "null") if stage == "grading" else None,
            )
        else:
            db.execute("""UPDATE work SET stage=resume_stage, resume_stage=NULL, reason='Explicit retry'
                          WHERE stage IN ('waiting','retry') AND resume_stage IN ('initial','grading','research') AND pr IS NULL""")


def inspect_queue(path, report, stage, limit, candidate, daily_limit):
    with closing(
        sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) if path.exists() else connect(":memory:")
    ) as db:
        db.row_factory = sqlite3.Row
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
            row = db.execute("SELECT result,source FROM work WHERE id=?", (candidate,)).fetchone()
            if not row:
                raise CwmError("Unknown candidate")
            report["source"] = json.loads(row["source"])
            report["result"] = json.loads(row["result"] or "null")


def process(db, config, catalog, vocab, task, limit):
    from openai import APIError
    from pydantic_ai.exceptions import ModelAPIError

    from cwm.maintenance.screen import ProviderRejected

    first_call = db.execute("SELECT coalesce(max(id),0) FROM calls").fetchone()[0]
    result = {}
    try:
        if task == "daily":
            with client() as api:
                result["screened"] = screen(db, api, config, limit or config.maintenance.daily_limit)
        result["research"] = prepare(db, config, catalog, vocab, task=task)
    except (APIError, ModelAPIError, ProviderRejected) as exc:
        detail = llm.provider_error(exc)
        raise CwmError(
            f"Processing stopped ({detail}). Check provider access, quota and waiting candidates before retry."
        ) from exc
    result["run_usage"] = usage(db, first_call)
    return result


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
        db = stack.enter_context(closing(connect(path)))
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
                with db:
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
    query = f"SELECT * FROM work WHERE stage='research' AND {TASK_FILTER}"
    if task == "weekly":
        return db.execute(
            query
            + """
            ORDER BY (reason='relevant') DESC, (json_extract(source, '$.changes.publication') IS NOT NULL
                     OR json_extract(source, '$.changes.conference') IS NOT NULL) DESC,
                     received DESC, json_extract(source, '$.published') DESC, id""",
            (True,),
        ).fetchall()

    votes = state(db, "hf_upvotes", {})
    today = today or datetime.now(UTC).date()
    first = (today - timedelta(days=RECENT_DAYS - 1)).isoformat()
    last = today.isoformat()

    def priority(row):
        source = json.loads(row["source"])
        recent = first <= (source.get("published") or "") <= last
        return (
            row["reason"] in ("core", "double_core"),  # Older checkpoints stored agreement separately.
            recent,
            votes.get(source.get("arxiv"), 0),
        )

    # Stable sort preserves publication date and ID within each priority and vote count.
    rows = db.execute(query + " ORDER BY json_extract(source, '$.published') DESC, id", (False,))
    return sorted(rows, key=priority, reverse=True)


def investigate(source, before, base, aid, records, catalog, vocab, stopped):
    from pydantic_ai.usage import RunUsage

    from cwm.agents.llm import get_model
    from cwm.intake.proposals import InvalidProposal, bibliography, fact_check

    try:
        metadata = base or bibliography(aid, set(records))
    except (ValueError, OSError, ParseError) as exc:
        return None, ("retry", "Metadata fetch failed", {"error": str(exc)})
    # A peer may have hit a provider failure while this worker fetched metadata.
    if stopped.is_set():
        return None, None
    counts = RunUsage()
    try:
        proposal, draft = fact_check(
            metadata,
            source if before else {},
            vocab,
            get_model(),
            catalog,
            usage=counts,
            before=before,
            allow_draft=before is None,
        )
        return counts, research_result(proposal, before, base, source, draft)
    except InvalidProposal as exc:
        return counts, ("manual", str(exc), {"uncertainties": [str(exc)]})
    except Exception as exc:
        stopped.set()
        return counts, exc


def prepare(db, config, catalog, vocab, *, task):
    from functools import partial

    from cwm.intake.proposals import validate_draft

    if task == "daily":
        retire_older_versions(db)
    stats = {"attempted": 0, "prepared": 0}
    records = {p["id"]: p for p in catalog["papers"]}
    index = identifier_index(catalog["papers"])["by_external"]
    rows = research_queue(db, task)

    budget = getattr(config.maintenance, f"{task}_research_usd")
    spent = 0.0
    stopped = Event()

    def submit(row):
        if stopped.is_set():
            return None
        stats["attempted"] += 1
        key = row["id"]
        source = json.loads(row["source"])
        aid = source.get("arxiv", key)
        before = records.get(source.get("paper"))
        if not before and ("arxiv:" + aid in index or "paper" in source):
            with db:
                move(db, key, "manual", "Reconcile changed identity")
            return None
        if before and "changes" in source:
            source["changes"] = filter_changes(before, source["changes"])
            if not source["changes"] and not source.get("arxiv"):
                with db:
                    # Filtering a stale lead must preserve the previous checkpoint result.
                    db.execute(
                        "UPDATE work SET stage='rejected', reason='No new resource leads' WHERE id=?", (key,)
                    )
                return None
        base = before
        is_revision = before is not None and "arxiv" in source
        if is_revision:
            try:
                base, research = arxiv_revisions.revision(before, source, received=row["received"])
                if not research and not source.get("changes"):
                    if base == before:
                        with db:
                            move(db, key, "rejected", "Already current")
                        return None
                    validate_draft(catalog, vocab, base, before)
                    result = dict(
                        draft=base,
                        source_digest=digest(before),
                        leads=classify_updates(source, before, base),
                        evidence=[arxiv_revisions.evidence(source)],
                        uncertainties=[],
                    )
                    with db:
                        move(db, key, "ready", "Verified arXiv metadata", result)
                    stats["prepared"] += 1
                    return None
            except ValueError as exc:
                with db:
                    move(db, key, "manual", "Revision conflict", {"error": str(exc)})
                return None
        if spent >= budget:
            stats["budget_reached"] = True
            stats["attempted"] -= 1
            return None
        if not llm.api_key():
            raise CwmError("Set LLM_API_KEY before research")
        start_work(db, [row], "research")

        return partial(investigate, source, before, base, aid, records, catalog, vocab, stopped)

    def finish(row, outcome):
        nonlocal spent
        counts, decision = outcome
        with db:
            if counts and (counts.input_tokens or counts.output_tokens):
                spent += record_usage(db, config, "research", counts, row["id"])
            if decision is None:
                # No paid request started. Keep the original source, priority and result.
                db.execute(
                    "UPDATE work SET stage='research', resume_stage=NULL, reason=? WHERE id=?",
                    (row["reason"], row["id"]),
                )
            elif not isinstance(decision, Exception):
                move(db, row["id"], *decision)
                stats["prepared"] += decision[0] == "ready"
        if isinstance(decision, Exception):
            # Commit reported usage and retain the ambiguous waiting state before stopping.
            raise decision

    run_parallel(rows, submit, finish)
    return stats


def open_pr(db, row, catalog, vocab, repo, cache=None):
    from cwm.intake.submit import InvalidProposal, submit_paper

    result = json.loads(row["result"] or "null")
    if not isinstance(result, dict) or not result.get("draft"):
        with db:
            move(db, row["id"], "manual", "Missing proposal result; inspect checkpoint")
        return False
    draft = result["draft"]
    before = next((p for p in catalog["papers"] if p["id"] == draft["id"]), None)
    if (digest(before) if before else None) != result["source_digest"]:
        with db:
            move(db, row["id"], "manual", "Formal record changed; reconcile before submission", result)
        return False
    source = json.loads(row["source"])
    notes = "Automated proposal. Inspect evidence and scope."
    if before and ("changes" in source or "arxiv" in source):
        if "changes" in source:
            source["changes"] = filter_changes(before, source["changes"])
        leads = classify_updates(source, before, draft)
        result["leads"] = leads
        if not leads["applied"]:
            with db:
                move(db, row["id"], "manual", "No detected change addressed", result)
            return False
        notes += "\n\n### Detected changes and disposition\n"
        for label in ("applied", "unresolved"):
            notes += f"\n{label.capitalize()}\n\n    " + json.dumps(leads[label]) + "\n"
        if len(notes) > 12000:
            with db:
                move(db, row["id"], "manual", "Too many changes for one review", result)
            return False
    notes += "\n\n    " + json.dumps({k: result[k] for k in ("evidence", "uncertainties")})[:12000]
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
        with db:
            move(db, row["id"], "manual", f"Catalog conflict: {exc}", result)
        return False
    with db:
        if created:
            db.execute("UPDATE work SET pr=? WHERE id=?", (url, row["id"]))
            preserve_followup(db, row["id"], source, result, url)
        move(db, row["id"], "submitted" if created else "manual", url, result)
    if created:
        print(f"Created {url}", file=sys.stderr, flush=True)
    return created


def submit_ready(db, catalog, vocab, repo, *, task):
    rows = db.execute(
        f"SELECT * FROM work WHERE stage='ready' AND {TASK_FILTER} ORDER BY received,id",
        (task == "weekly",),
    ).fetchall()
    cache = {}
    return sum(open_pr(db, row, catalog, vocab, repo, cache) for row in rows)
