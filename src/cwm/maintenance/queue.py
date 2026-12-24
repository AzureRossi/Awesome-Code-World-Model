"""Local, recoverable work queue. Never a source for publishing."""

import json
import sqlite3
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import date

from cwm import ROOT
from cwm.catalog.json_source import digest
from cwm.errors import CwmError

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
                        pending[pool.submit(work)] = item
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


def connect(path):
    db = sqlite3.connect(path, timeout=10)
    try:
        migrate(db)
    except BaseException:
        db.close()
        raise
    return db


def migrate(db):
    db.row_factory = sqlite3.Row
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version > 1:
        raise CwmError("Unsupported newer checkpoint version")
    if version == 0:
        db.executescript("""
        BEGIN IMMEDIATE;
        CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS work (
          id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, source TEXT NOT NULL,
          stage TEXT NOT NULL, reason TEXT NOT NULL DEFAULT '', received TEXT NOT NULL,
          result TEXT, pr TEXT);
        CREATE TABLE IF NOT EXISTS calls (
          id INTEGER PRIMARY KEY, stage TEXT, model TEXT, cost REAL, tokens TEXT,
          stamp TEXT DEFAULT CURRENT_TIMESTAMP);
        """)
        columns = {row["name"] for row in db.execute("PRAGMA table_info(calls)")}
        for name, kind in (("work_id", "TEXT"), ("cache_read", "INTEGER"), ("cache_write", "INTEGER")):
            if name not in columns:
                db.execute(f"ALTER TABLE calls ADD COLUMN {name} {kind}")
        db.execute("ALTER TABLE work ADD COLUMN resume_stage TEXT")
        db.execute("""UPDATE work SET resume_stage=reason, reason='Interrupted or failed'
                      WHERE stage IN ('waiting','retry') AND reason IN ('initial','research')""")
        db.execute("""UPDATE work SET stage='deferred' WHERE stage='research'
                      AND reason='uncertain' AND json_extract(source,'$.paper') IS NULL""")
        db.execute("PRAGMA user_version=1")
        db.commit()


def state(db, key, default=None):
    row = db.execute("SELECT value FROM state WHERE key=?", (key,)).fetchone()
    return json.loads(row[0]) if row else default


def save(db, key, value):
    db.execute("INSERT OR REPLACE INTO state VALUES (?,?)", (key, json.dumps(value)))


def move(db, key, stage, reason="", result=None):
    db.execute(
        "UPDATE work SET stage=?,reason=?,result=?,resume_stage=CASE WHEN ? = 'retry' THEN resume_stage END WHERE id=?",
        (stage, reason, json.dumps(result) if result is not None else None, stage, key),
    )


def enqueue(db, key, source, stage, reason=""):
    # arXiv comments provide context. Adding them must not requeue previously screened records.
    fingerprint = digest({k: v for k, v in source.items() if k != "comments"})
    old = db.execute("SELECT * FROM work WHERE id=?", (key,)).fetchone()
    if old:
        if (
            old["fingerprint"] == fingerprint
            or db.execute("SELECT 1 FROM work WHERE id=?", (f"{key}:{fingerprint}",)).fetchone()
        ):
            return False
        previous = json.loads(old["source"])
        if int(source.get("version", 0)) < int(previous.get("version", 0)):
            return False
        # Existing-paper signals have their own lifetime, independent of the
        # observed links baseline. Never replace a reservation, result or PR.
        if "paper" in source or old["stage"] in {"waiting", "ready", "submitted", "retry", "manual"}:
            key = f"{key}:{fingerprint}"
    db.execute(
        """INSERT INTO work(id,fingerprint,source,stage,received) VALUES (?,?,?,?,?)
        ON CONFLICT(id) DO UPDATE SET fingerprint=excluded.fingerprint,source=excluded.source,
        received=excluded.received,pr=NULL""",
        (key, fingerprint, json.dumps(source), stage, date.today().isoformat()),
    )
    move(db, key, stage, reason)
    return True


def retire_older_versions(db):
    """Daily looks up the latest canonical arXiv record, even for an older queued version."""
    with db:
        db.execute("""
            WITH ranked AS (
                SELECT id, row_number() OVER (
                    PARTITION BY json_extract(source, '$.arxiv')
                    ORDER BY json_extract(source, '$.version') DESC,
                             stage NOT IN ('initial', 'grading', 'research') DESC, stage DESC, id
                ) AS position
                FROM work
                WHERE json_extract(source, '$.paper') IS NULL
                  AND json_extract(source, '$.arxiv') IS NOT NULL
                  AND json_extract(source, '$.version') > 0
            )
            UPDATE work SET stage='rejected', reason='Superseded arXiv version'
            WHERE stage IN ('initial', 'grading', 'research') AND pr IS NULL
              AND id IN (SELECT id FROM ranked WHERE position > 1)
        """)


def start_work(db, rows, stage):
    """Commit in-flight candidates before network I/O. Retry interrupted work explicitly."""
    with db:
        for row in rows:
            changed = db.execute(
                "UPDATE work SET stage='waiting', resume_stage=? WHERE id=? AND fingerprint=? AND stage=?",
                (stage, row["id"], row["fingerprint"], stage),
            )
            if not changed.rowcount:
                raise CwmError("Candidate changed during processing")
