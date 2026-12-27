"""Local, recoverable work queue. Never a source for publishing."""

from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextvars import copy_context
from datetime import date

from sqlalchemy import func, select, update
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from cwm import ROOT
from cwm.catalog.json_source import digest
from cwm.errors import CwmError
from cwm.maintenance.db import checkpoint
from cwm.maintenance.models import State, Work

MAX_WORKERS = 4


def run_parallel(items, submit, finish):
    """Claim and persist on the caller thread. Drain outstanding work on the first error."""
    pending = {}
    failure = None
    items = iter(items)
    end = object()
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        while True:
            try:
                while failure is None and len(pending) < MAX_WORKERS and not any(f.done() for f in pending):
                    item = next(items, end)
                    if item is end:
                        break
                    work = submit(item)
                    if work is not None:
                        pending[pool.submit(copy_context().run, work)] = item
            except Exception as exc:
                failure = exc
            if not pending:
                break
            done, _ = wait(pending, return_when=FIRST_COMPLETED)
            for future in done:
                item = pending.pop(future)
                try:
                    finish(item, future.result())
                except Exception as exc:
                    failure = failure or exc
    if failure:
        raise failure


def runtime(state_dir):
    path = state_dir.expanduser().resolve()
    if path.is_relative_to(ROOT):
        raise CwmError("--state-dir must be outside the checkout")
    return path


def state(db: Session, key: str, default=None):
    entry = db.get(State, key)
    return entry.value if entry else default


def save(db: Session, key: str, value):
    stmt = insert(State).values(key=key, value=value)
    upsert = stmt.on_conflict_do_update(index_elements=[State.key], set_={"value": stmt.excluded.value})
    db.scalar(upsert.returning(State), execution_options={"populate_existing": True})


def enqueue(db: Session, key: str, source: dict, stage: str, reason: str = "", *, result=None) -> bool:
    # arXiv comments provide context without requeuing previously screened records.
    fingerprint = digest({k: v for k, v in source.items() if k != "comments"})
    row = db.get(Work, key)
    if row:
        sibling = select(Work.id).where(Work.fingerprint == fingerprint, func.instr(Work.id, key + ":") == 1)
        if row.fingerprint == fingerprint or db.scalar(sibling) is not None:
            return False
        if int(source.get("version", 0)) < int(row.source.get("version", 0)):
            return False
        # Preserve existing-paper signals, reservations, proposals and PRs.
        if "paper" in source or row.stage in {"waiting", "ready", "submitted", "retry", "manual"}:
            key = f"{key}:{fingerprint}"
            row = None
    if row is None:
        row = Work(id=key)
        db.add(row)
    row.fingerprint = fingerprint
    row.source = source
    row.received = date.today().isoformat()
    row.pr = None
    row.move(stage, reason, result)
    return True


def retire_older_versions(db: Session):
    """Keep only the latest canonical arXiv version eligible for Daily."""
    active = Work.stage.in_(("initial", "grading", "research"))
    aid = Work.source["arxiv"].as_string()
    version = Work.source["version"].as_integer()
    rank = func.row_number().over(
        partition_by=aid, order_by=(version.desc(), (~active).desc(), Work.stage.desc(), Work.id)
    )
    ranked = (
        select(Work.id, rank.label("position"))
        .where(Work.source["paper"].as_string().is_(None), aid.is_not(None), version > 0)
        .cte()
    )
    older = select(ranked.c.id).where(ranked.c.position > 1)
    with checkpoint(db):
        db.execute(
            update(Work)
            .where(active, Work.pr.is_(None), Work.id.in_(older))
            .values(stage="rejected", reason="Superseded arXiv version")
        )


def start_work(db: Session, rows, stage: str):
    """Claim a whole batch atomically before network I/O."""
    with checkpoint(db):
        for row in rows:
            changed = db.execute(
                update(Work)
                .where(Work.id == row.id, Work.fingerprint == row.fingerprint, Work.stage == stage)
                .values(stage="waiting", resume_stage=stage)
            )
            if not changed.rowcount:
                raise CwmError("Candidate changed during processing")
