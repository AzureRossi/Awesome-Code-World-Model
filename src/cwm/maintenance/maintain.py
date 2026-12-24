"""Shared scheduled maintenance and offline queue inspection."""

import json
import sqlite3
import sys
from contextlib import closing
from threading import Event
from typing import Literal
from xml.etree.ElementTree import ParseError

from cwm import automation
from cwm.agents.llm import provider_error
from cwm.catalog.core import load_catalog, validate_catalog
from cwm.catalog.identifiers import identifier_index
from cwm.catalog.json_source import digest
from cwm.maintenance import revisions
from cwm.maintenance.links import filter_changes
from cwm.maintenance.queue import connect, move, retire_older_versions, run_parallel, runtime, start_work
from cwm.maintenance.screen import (
    ScreeningResult,
    client,
    price,
    record_usage,
    request,
    screen,
    usage,
)
from cwm.maintenance.sync import sync
from cwm.maintenance.updates import lead_disposition, preserve_followup, updates

Action = Literal[
    "daily",
    "weekly",
    "sync",
    "screen",
    "updates",
    "prepare",
    "process",
    "submit",
    "status",
    "retry",
    "initialize",
]


def estimate(config, n):
    model = config["models"]["initial"]
    rates = [model[k] for k in ("input", "output")]

    batches = (n + config["batch_size"] - 1) // config["batch_size"]
    instructions = request(config, "initial", [])["instructions"]
    overhead = (len(instructions) + len(json.dumps(ScreeningResult.model_json_schema()))) // 4
    return {
        "initial_papers": n,
        "estimated_initial_usd": round(price(rates, n * 350 + batches * overhead, n * 20), 5),
        "assumption": "350 input and 20 output tokens per paper, plus batch instructions and schema at four characters per token. Excludes research and retries.",
    }


TASK_FILTER = "(? IS NULL OR (json_extract(source, '$.paper') IS NOT NULL) = ?)"


def backlog(db, task):
    return dict(
        db.execute(
            f"SELECT stage,count(*) FROM work WHERE {TASK_FILTER} AND stage IN ('ready','research','initial','manual','waiting','retry') GROUP BY stage",
            (task, task == "weekly"),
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
            if not row or row["stage"] not in ("retry", "waiting", "manual", "rejected") or row["pr"]:
                raise ValueError("Specify an unsubmitted waiting, manual, retry or rejected candidate")
            stage = (
                row["reason"]
                if row["reason"] in ("initial", "research")
                else ("research" if "paper" in json.loads(row["source"]) else "initial")
            )
            move(db, key, stage, "Explicit retry")
        else:
            db.execute("""UPDATE work SET stage=reason, reason='Explicit retry'
                          WHERE stage IN ('waiting','retry') AND reason IN ('initial','research') AND pr IS NULL""")


def run(
    action: Action = "status",
    *,
    paid: bool = False,
    days: int | None = None,
    limit: int | None = None,
    stage: str | None = None,
    candidate: str | None = None,
    open_pr: str | None = None,
    dry_run: bool = False,
    task: Literal["daily", "weekly"] | None = None,
):
    """Run an explicit maintenance operation. Submission requires --open-pr."""
    config = automation.settings()["maintenance"]
    if limit is not None and limit < 1 or days is not None and not 1 <= days <= 365:
        raise ValueError("Use a positive limit and days 1..365")
    if action in ("process", "submit") and (not task or limit is not None):
        raise ValueError("Specify --task daily or weekly without --limit")
    if action in ("daily", "screen") and limit and limit > config["daily_limit"] and not dry_run:
        raise ValueError("Screening limit exceeds daily_limit")
    if action in ("daily", "weekly"):
        task = action
    if bool(open_pr) != (action == "submit"):
        raise ValueError("Use submit with --open-pr OWNER/REPO")
    folder = runtime()
    path = folder / "maintenance.sqlite3"
    report = {"runtime": str(folder), "action": action, "task": task, "categories": config["categories"]}
    if dry_run or action == "status":
        with closing(
            sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) if path.exists() else connect(":memory:")
        ) as db:
            db.row_factory = sqlite3.Row
            report.update(summary(db, stage, limit or 20))
            count = report["counts"].get("initial", 0)
            if action == "daily":
                count = config["daily_limit"]
            if task == "weekly":
                queued = report["backlog"]["weekly"]
                report.update(
                    scan_limit=limit or "all due papers",
                    queued_research=queued.get("research", 0),
                    ready=queued.get("ready", 0),
                )
            else:
                report.update(estimate(config, limit or count))
            if candidate:
                row = db.execute("SELECT result,source FROM work WHERE id=?", (candidate,)).fetchone()
                if not row:
                    raise ValueError("Unknown candidate")
                report["source"] = json.loads(row["source"])
                report["result"] = json.loads(row["result"]) if row["result"] else None
        print(json.dumps(report, indent=2))
        return 0
    import fcntl

    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (folder / "run.lock").open("a") as lock, closing(connect(path)) as db:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        catalog, vocab = load_catalog()
        if errors := validate_catalog(catalog, vocab):
            raise ValueError("Use a valid formal checkout: " + errors[0].message)
        papers = catalog["papers"]
        if action == "retry":
            recover(db, candidate)
        if action in ("daily", "sync"):
            report["sync"] = sync(db, papers, config, days)
        if action in ("weekly", "updates"):
            report["updates"] = updates(db, papers, limit or len(papers))
        if action in ("daily", "screen", "prepare", "weekly", "process"):
            if action == "process" and backlog(db, task).get("ready"):
                # Drain proposals checkpointed by an interrupted run before paying for more.
                report["resume"] = "Submit the prepared batch"
            elif paid:
                try:
                    first_call = db.execute("SELECT coalesce(max(id),0) FROM calls").fetchone()[0]
                    if action == "screen" or (task == "daily" and action != "prepare"):
                        with client() as api:
                            report["screened"] = screen(db, api, config, limit or config["daily_limit"])
                    if action != "screen":
                        report["research"] = prepare(
                            db, config, catalog, vocab, limit if action == "prepare" else None, task=task
                        )
                except Exception as exc:
                    detail = provider_error(exc)
                    raise ValueError(
                        f"Processing stopped ({detail}). Check provider access, quota and waiting candidates before retry."
                    ) from None
                report["run_usage"] = usage(db, first_call)
            else:
                report["openai"] = "Disabled. Use --paid for model processing."
        if open_pr:
            report["created"] = submit_ready(db, catalog, vocab, open_pr, task=task)
        report.update(summary(db, stage, 20))
    print(json.dumps(report, indent=2))
    return int(any("error" in row for row in report.get("sync", {}).values()))


def research_result(proposal, before, base, source):
    draft = proposal._draft
    result = proposal.model_dump(exclude={"facts"})
    if before and ("changes" in source or "arxiv" in source):
        if "arxiv" in source and base != before:
            result["evidence"].append(revisions.evidence(source))
        leads = lead_disposition(source, before, draft or before)
        result["leads"] = leads
        if not leads["applied"]:
            stage = "manual" if leads["unresolved"] else "rejected"
            return (stage, "No detected change addressed", result)
    if not draft or draft == before:
        stage = "manual" if proposal.uncertainties else "rejected"
        return (stage, "No substantiated change", result)
    result.update(draft=draft, source_digest=digest(before) if before else None)
    return ("ready", "Independent review required", result)


def prepare(db, config, catalog, vocab, limit=None, *, task=None):
    from pydantic_ai.usage import RunUsage

    from cwm.agents.llm import api_key, get_model
    from cwm.intake.proposals import InvalidProposal, bibliography, fact_check, validate_draft

    if task != "weekly":
        retire_older_versions(db)
    stats = {"attempted": 0, "prepared": 0}
    records = {p["id"]: p for p in catalog["papers"]}
    index = identifier_index(catalog["papers"])["by_external"]
    rows = list(
        db.execute(
            f"""SELECT * FROM work WHERE stage='research' AND {TASK_FILTER}
               ORDER BY (reason='relevant') DESC, (json_extract(source, '$.changes.publication') IS NOT NULL
                       OR json_extract(source, '$.changes.conference') IS NOT NULL) DESC,
                        received DESC, json_extract(source, '$.published') DESC, id LIMIT ?""",
            (task, task == "weekly", limit if limit is not None else -1),
        )
    )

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
                    db.execute(
                        "UPDATE work SET stage='rejected', reason='No new resource leads' WHERE id=?", (key,)
                    )
                return None
        base = before
        is_revision = before is not None and "arxiv" in source
        if is_revision:
            try:
                base, research = revisions.revision(before, source, received=row["received"])
                if not research and not source.get("changes"):
                    if base == before:
                        with db:
                            move(db, key, "rejected", "Already current")
                        return None
                    validate_draft(catalog, vocab, base, before)
                    result = dict(
                        draft=base,
                        source_digest=digest(before),
                        leads=lead_disposition(source, before, base),
                        evidence=[revisions.evidence(source)],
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
        if not api_key():
            raise ValueError("Set LLM_API_KEY before paid research")
        start_work(db, [row], "research")

        def investigate():
            try:
                metadata = base or bibliography(aid, set(records))
            except (ValueError, OSError, ParseError) as exc:
                return None, ("retry", "research", {"error": str(exc)})
            # A peer may have hit a provider failure while this worker fetched metadata.
            if stopped.is_set():
                return None, None
            counts = RunUsage()
            try:
                proposal = fact_check(
                    metadata,
                    source if before else {},
                    vocab,
                    get_model(),
                    catalog,
                    usage=counts,
                    before=before,
                    allow_draft=before is None,
                )
                return counts, research_result(proposal, before, base, source)
            except InvalidProposal as exc:
                return counts, ("manual", str(exc), {"uncertainties": [str(exc)]})
            except Exception as exc:
                stopped.set()
                return counts, exc

        return investigate

    def finish(row, outcome):
        counts, decision = outcome
        with db:
            if counts and (counts.input_tokens or counts.output_tokens):
                record_usage(db, config, "research", counts)
            if decision is None:
                # No paid request started. Keep the original source, priority and result.
                db.execute(
                    "UPDATE work SET stage='research', reason=? WHERE id=?", (row["reason"], row["id"])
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

    result = json.loads(row["result"])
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
        leads = lead_disposition(source, before, draft)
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
        (task, task == "weekly"),
    ).fetchall()
    cache = {}
    return sum(open_pr(db, row, catalog, vocab, repo, cache) for row in rows)
