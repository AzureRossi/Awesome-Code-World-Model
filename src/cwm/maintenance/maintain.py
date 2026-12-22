"""Shared scheduled maintenance and offline queue inspection."""

import json
import sqlite3
from contextlib import closing
from typing import Literal

from cwm import automation
from cwm.catalog.core import load_catalog, validate_catalog
from cwm.maintenance.queue import connect, move, runtime
from cwm.maintenance.screen import client, cycle, price, screen, usage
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
    return {
        "initial_papers": n,
        "estimated_initial_usd": round(price(rates, n * 350, n * 20), 5),
        "assumption": "350 input and 20 output tokens per paper. Excludes deeper review and retries.",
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
        "target_reached": committed >= config["budget"]["target"],
        "sync_through": {
            r[0]: json.loads(r[1])
            for r in db.execute("SELECT key,value FROM state WHERE key LIKE 'through:%'")
        },
        "budget_usd": config["budget"],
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
):
    """Run an explicit maintenance operation. Submission requires --open-pr."""
    settings = automation.settings()["harvest"]
    config = automation.settings()["screening"]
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
    report = {"runtime": str(folder), "action": action, "categories": settings["categories"]}
    if dry_run or action == "status":
        with closing(
            sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) if path.exists() else connect(":memory:")
        ) as db:
            db.row_factory = sqlite3.Row
            report.update(summary(db, config, stage, limit or 20))
            report.update(estimate(config, limit or report["counts"].get("initial", 0)))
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
            report["sync"] = sync(db, papers, settings, days)
        if action in ("weekly", "updates"):
            report["updates"] = updates(db, papers, limit or len(papers))
        if action in ("daily", "screen", "prepare", "weekly"):
            if paid:
                try:
                    if action in ("daily", "screen"):
                        with client() as api:
                            screen(db, api, config, limit or 500)
                    if action != "screen":
                        from cwm.intake.proposals import prepare

                        prepare(db, config, catalog, vocab, min(limit or 1, 3))
                except Exception as exc:
                    raise ValueError(
                        f"Processing stopped ({type(exc).__name__}). Inspect status and outstanding reservations."
                    ) from None
            else:
                report["openai"] = "Disabled. Use --paid for model processing."
        if open_pr:
            from cwm.intake.submit import submit_ready

            report["created"] = submit_ready(db, catalog, vocab, open_pr, min(limit or 1, 3))
        report.update(summary(db, config, stage, 20))
    print(json.dumps(report, indent=2))
    return int(any("error" in row for row in report.get("sync", {}).values()))
