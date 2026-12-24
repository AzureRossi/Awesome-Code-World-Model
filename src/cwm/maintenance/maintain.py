"""Shared scheduled maintenance and offline queue inspection."""

import json
import sqlite3
import time
from contextlib import closing
from typing import Literal
from xml.etree.ElementTree import ParseError

from cwm import automation
from cwm.catalog.core import load_catalog, validate_catalog
from cwm.catalog.identifiers import identifier_index
from cwm.catalog.json_source import digest
from cwm.maintenance.queue import connect, move, runtime
from cwm.maintenance.screen import (
    ScreeningResult,
    client,
    cycle,
    price,
    request,
    reserve,
    screen,
    settle,
    usage,
)
from cwm.maintenance.sync import sync
from cwm.maintenance.updates import updates

Action = Literal[
    "daily",
    "weekly",
    "sync",
    "screen",
    "updates",
    "prepare",
    "submit",
    "status",
    "retry",
    "initialize",
    "reconcile",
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


def summary(db, config, stage, limit):
    records = [
        dict(r)
        for r in db.execute(
            """SELECT id,stage,received,reason,pr,
        json_extract(source,'$.title') title FROM work WHERE (? IS NULL OR stage=?)
        ORDER BY received DESC,id LIMIT ?""",
            (stage, stage, limit),
        )
    ]
    costs = usage(db)
    committed = sum(r["spent"] + r["held"] for r in costs)
    return {
        "cycle": cycle(),
        "committed_usd": round(committed, 6),
        "sync_through": {
            r[0]: json.loads(r[1])
            for r in db.execute("SELECT key,value FROM state WHERE key LIKE 'through:%'")
        },
        "budget_usd": config["monthly_budget_usd"],
        "usage": costs,
        "counts": dict(db.execute("SELECT stage,count(*) FROM work GROUP BY stage")),
        "pending_calls": [
            dict(r) for r in db.execute("SELECT id,stage,reserved FROM calls WHERE cost IS NULL")
        ],
        "recent": records,
    }


def recover(db, key, call_id):
    with db:
        if call_id is not None:
            # Keep the full cost on ambiguous outcomes. Never assume a failed connection was free.
            call = db.execute("SELECT * FROM calls WHERE id=? AND cost IS NULL", (call_id,)).fetchone()
            if not call:
                raise ValueError("Only unresolved calls can be reconciled")
            db.execute("UPDATE calls SET cost=reserved,cycle=? WHERE id=?", (cycle(), call_id))
            for target, fp in json.loads(call["targets"]).items():
                if db.execute(
                    "SELECT 1 FROM work WHERE id=? AND fingerprint=? AND stage='waiting' AND reason=?",
                    (target, fp, call["stage"]),
                ).fetchone():
                    move(db, target, "retry", call["stage"])
        else:
            if key:
                row = db.execute("SELECT * FROM work WHERE id=?", (key,)).fetchone()
                if not row or row["stage"] not in ("retry", "manual", "rejected") or row["pr"]:
                    raise ValueError("Specify an unsubmitted manual, retry or rejected candidate")
                stage = "research" if "paper" in json.loads(row["source"]) else "initial"
                move(db, key, stage, "Explicit rescreen")
            else:
                for row in list(db.execute("SELECT id,reason FROM work WHERE stage='retry'")):
                    move(db, row["id"], row["reason"])


def run(
    action: Action = "status",
    *,
    paid: bool = False,
    days: int | None = None,
    limit: int | None = None,
    stage: str | None = None,
    candidate: str | None = None,
    call: int | None = None,
    open_pr: str | None = None,
    dry_run: bool = False,
    task: Literal["daily", "weekly"] | None = None,
):
    """Run an explicit maintenance operation. Submission requires --open-pr."""
    config = automation.settings()["maintenance"]
    if (limit is not None and not 1 <= limit <= (100000 if dry_run else 10000)) or (
        days is not None and not 1 <= days <= 365
    ):
        raise ValueError("Use limit 1..10000 (100000 for estimates) and days 1..365")
    if bool(open_pr) != (action == "submit"):
        raise ValueError("Use submit with --open-pr OWNER/REPO")
    if action == "reconcile" and not call:
        raise ValueError("Specify --call after checking the provider")
    folder = runtime()
    path = folder / "maintenance.sqlite3"
    report = {"runtime": str(folder), "action": action, "categories": config["categories"]}
    if dry_run or action == "status":
        with closing(
            sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) if path.exists() else connect(":memory:")
        ) as db:
            db.row_factory = sqlite3.Row
            report.update(summary(db, config, stage, limit or 20))
            count = report["counts"].get("initial", 0)
            if action == "daily":
                count = config["daily_limit"]
            report.update(estimate(config, limit or count))
            if candidate:
                row = db.execute("SELECT result FROM work WHERE id=?", (candidate,)).fetchone()
                if not row:
                    raise ValueError("Unknown candidate")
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
        if action in ("retry", "reconcile"):
            recover(db, candidate, call if action == "reconcile" else None)
        if action in ("daily", "sync"):
            report["sync"] = sync(db, papers, config, days)
        if action in ("weekly", "updates"):
            report["updates"] = updates(db, papers, limit or len(papers))
        if action in ("daily", "screen", "prepare", "weekly"):
            if paid:
                try:
                    if action in ("daily", "screen"):
                        with client() as api:
                            screen(db, api, config, limit or config["daily_limit"])
                    if action != "screen":
                        prepare(
                            db,
                            config,
                            catalog,
                            vocab,
                            min(limit or 1, 3) if action == "prepare" else 1,
                            task=action if action in ("daily", "weekly") else task,
                        )
                except Exception as exc:
                    raise ValueError(
                        f"Processing stopped ({type(exc).__name__}). Inspect status and outstanding reservations."
                    ) from None
            else:
                report["openai"] = "Disabled. Use --paid for model processing."
        if open_pr:
            report["created"] = submit_ready(db, catalog, vocab, open_pr, min(limit or 1, 3))
        report.update(summary(db, config, stage, 20))
    print(json.dumps(report, indent=2))
    return int(any("error" in row for row in report.get("sync", {}).values()))


def prepare(db, config, catalog, vocab, limit, *, task=None):
    available = limit - db.execute("SELECT count(*) FROM work WHERE stage='ready'").fetchone()[0]
    if available <= 0:
        return

    from pydantic_ai.usage import RunUsage

    from cwm.agents.llm import INPUT_LIMIT, OUTPUT_LIMIT, api_key, get_model
    from cwm.intake.proposals import FactCheckResult, InvalidProposal, PaperFacts, bibliography, fact_check

    records = {p["id"]: p for p in catalog["papers"]}
    index = identifier_index(catalog["papers"])["by_external"]
    rows = list(
        db.execute(
            """SELECT * FROM work WHERE stage='research'
               AND (? IS NULL OR (json_extract(source, '$.paper') IS NOT NULL) = ?)
               ORDER BY (reason='relevant') DESC, (json_extract(source, '$.changes.publication') IS NOT NULL) DESC,
                        received DESC, json_extract(source, '$.published') DESC, id LIMIT ?""",
            (task, task == "weekly", available),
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
        body = dict(max_output_tokens=OUTPUT_LIMIT, input_limit=INPUT_LIMIT + 40000)
        if not api_key():
            raise ValueError("Set LLM_API_KEY before paid research")
        cid = reserve(db, config, "research", body, [row])
        if not cid:
            break
        usage = RunUsage()
        try:
            proposal = fact_check(
                base,
                source if before else {},
                vocab,
                get_model(),
                catalog,
                usage=usage,
                before=before,
                allow_draft=before is None,
            )
        except InvalidProposal as exc:
            proposal = FactCheckResult[PaperFacts](facts={}, uncertainties=[str(exc)])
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


def open_pr(db, row, catalog, vocab, repo):
    from cwm.intake.submit import InvalidProposal, submit_paper

    result = json.loads(row["result"])
    draft = result["draft"]
    before = next((p for p in catalog["papers"] if p["id"] == draft["id"]), None)
    if (digest(before) if before else None) != result["source_digest"]:
        with db:
            move(db, row["id"], "manual", "Formal record changed; reconcile before submission", result)
        return False
    notes = json.dumps({k: result[k] for k in ("evidence", "uncertainties")}, ensure_ascii=True)
    try:
        url, created = submit_paper(
            repo,
            draft,
            catalog,
            vocab,
            "Automated proposal. Inspect evidence and scope.\n\n    " + notes[:12000],
            before=before,
        )
    except InvalidProposal as exc:
        with db:
            move(db, row["id"], "manual", f"Catalog conflict: {exc}", result)
        return False
    with db:
        if created:
            db.execute("UPDATE work SET pr=? WHERE id=?", (url, row["id"]))
        move(db, row["id"], "submitted" if created else "manual", url, result)
    return created


def submit_ready(db, catalog, vocab, repo, limit):
    """Count actual PRs. A conflicting proposal must not strand later work."""
    created = 0
    for row in db.execute("SELECT * FROM work WHERE stage='ready' ORDER BY received,id").fetchall():
        if open_pr(db, row, catalog, vocab, repo):
            created += 1
            if created >= limit:
                break
    return created
