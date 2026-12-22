"""Local, recoverable work queue. Never a source for publishing."""

import hashlib
import json
import os
import sqlite3
from datetime import date
from pathlib import Path

from cwm import ROOT


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def runtime():
    default = Path.home() / "Documents/Awesome-Code-World-Model/runtime"
    path = Path(os.getenv("CWM_RUNTIME", default)).expanduser().resolve()
    if path.is_relative_to(ROOT):
        raise ValueError("CWM_RUNTIME must be outside the checkout")
    return path


def connect(path):
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.executescript("""
    CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS work (
      id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, source TEXT NOT NULL,
      stage TEXT NOT NULL, reason TEXT NOT NULL DEFAULT '', received TEXT NOT NULL,
      result TEXT, pr TEXT);
    CREATE TABLE IF NOT EXISTS calls (
      id INTEGER PRIMARY KEY, cycle TEXT, stage TEXT, model TEXT, prices TEXT,
      targets TEXT, reserved REAL, cost REAL, tokens TEXT, stamp TEXT DEFAULT CURRENT_TIMESTAMP);
    """)
    return db


def state(db, key, default=None):
    row = db.execute("SELECT value FROM state WHERE key=?", (key,)).fetchone()
    return json.loads(row[0]) if row else default


def save(db, key, value):
    db.execute("INSERT OR REPLACE INTO state VALUES (?,?)", (key, json.dumps(value)))


def move(db, key, stage, reason="", result=None):
    db.execute(
        "UPDATE work SET stage=?,reason=?,result=? WHERE id=?",
        (stage, reason, json.dumps(result) if result else None, key),
    )


def enqueue(db, key, source, stage, reason=""):
    fingerprint = digest(source)
    old = db.execute("SELECT * FROM work WHERE id=?", (key,)).fetchone()
    if old:
        if old["fingerprint"] == fingerprint:
            return False
        previous = json.loads(old["source"])
        if int(source.get("version", 0)) < int(previous.get("version", 0)):
            return False
    db.execute(
        """INSERT INTO work(id,fingerprint,source,stage,received) VALUES (?,?,?,?,?)
        ON CONFLICT(id) DO UPDATE SET fingerprint=excluded.fingerprint,source=excluded.source,
        received=excluded.received,pr=NULL""",
        (key, fingerprint, json.dumps(source), stage, date.today().isoformat()),
    )
    move(db, key, stage, reason)
    return True
