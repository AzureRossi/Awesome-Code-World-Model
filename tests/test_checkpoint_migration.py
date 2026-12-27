"""Exercise writable upgrades and read-only inspection on disposable checkpoints."""

import json
import sqlite3
from contextlib import closing

import pytest
from sqlalchemy import select

from cwm.maintenance import maintain, queue
from cwm.maintenance.db import checkpoint, connect
from cwm.maintenance.models import Work
from cwm.maintenance.proposal_notes import describe


def test_v1_upgrade_preserves_ids_followups_and_deduplication(tmp_path, capsys):
    path = tmp_path / "maintenance.sqlite3"
    url = "https://github.com/example/project"
    hub = "https://huggingface.co/example/model"
    venue = "NeurIPS 2024 https://openreview.net/forum?id=abc"
    flags = {"gated": "manual"}
    changes = {"conference": [venue], "activity": [url + " sha: old → new"], "access:" + hub: flags}
    key = "sources:work"
    with connect(path) as db, checkpoint(db):
        db.connection().exec_driver_sql("DROP TABLE alembic_version")
        db.connection().exec_driver_sql("PRAGMA user_version=1")
        db.connection().exec_driver_sql("CREATE TABLE calls(id INTEGER PRIMARY KEY)")
        queue.save(db, "links:work", {"conference": [venue], "access:" + hub: flags})
        queue.enqueue(db, key, {"paper": "work"}, "rejected")
        queue.enqueue(db, key, {"paper": "work", "changes": changes}, "submitted")
        db.flush()
        db.connection().exec_driver_sql("UPDATE work SET pr='pr/1' WHERE stage='submitted'")
        original = (
            db.connection().exec_driver_sql("SELECT id FROM work WHERE stage='submitted'").fetchone()[0]
        )
        queue.enqueue(db, "old", {"version": 1}, "rejected")

    maintain.run("status", state_dir=tmp_path)
    assert "usage" not in json.loads(capsys.readouterr().out)
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 1
    for _ in range(2):
        with connect(path) as db:
            assert db.connection().exec_driver_sql("PRAGMA user_version").fetchone()[0] == 2
            assert db.connection().exec_driver_sql("SELECT count(*) FROM work").fetchone()[0] == 4
            row = db.get(Work, original)
            assert row.stage == "submitted" and row.pr == "pr/1"
            source = row.source
            leads = source["changes"]
            assert leads["activity"][0]["url"] == url
            assert "old → new" in describe(leads["activity"][0], {}, {})
            assert "NeurIPS 2024" in describe(leads["conference"][0], {}, {})
            assert queue.state(db, "links:work") == {
                "conference": leads["conference"],
                "activity:" + hub: flags,
            }
            followup = db.get(Work, "followup:" + original)
            assert followup.stage == "manual"
            result = followup.result
            assert result["prior_pr"] == "pr/1"
            assert result["leads"]["unresolved"] == leads["conference"] + leads["access"]
            assert not queue.enqueue(db, key, source, "research")
            assert not queue.enqueue(db, "old", {"version": 1}, "initial")


def test_failed_upgrade_is_atomic(tmp_path):
    path = tmp_path / "old.sqlite3"
    with connect(path) as db, checkpoint(db):
        db.connection().exec_driver_sql("DROP TABLE alembic_version")
        db.connection().exec_driver_sql("PRAGMA user_version=1")
        db.connection().exec_driver_sql("CREATE TABLE calls(id INTEGER PRIMARY KEY)")
        queue.enqueue(db, "a", {}, "research", "double_core")
        queue.save(db, "links:a", {"conference": ["invalid"]})
    with pytest.raises(ValueError):
        with connect(path):
            pytest.fail("Unexpected successful migration")
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 1
        assert db.execute("SELECT reason FROM work").fetchone()[0] == "double_core"
        assert db.execute("SELECT count(*) FROM calls").fetchone()[0] == 0
        assert not db.execute("SELECT 1 FROM sqlite_master WHERE name='alembic_version'").fetchone()


def test_alembic_adopts_v2_without_replaying_research(tmp_path, monkeypatch):
    from cwm.maintenance import updates

    path = tmp_path / "queue.sqlite"
    with connect(path) as db, checkpoint(db):
        db.connection().exec_driver_sql("DROP TABLE alembic_version")
        queue.enqueue(db, "existing", {"paper": "work", "changes": {}}, "submitted")
    monkeypatch.setattr(updates, "classify_updates", lambda *_: pytest.fail("Already normalized"))
    with connect(path) as db:
        assert (
            db.connection().exec_driver_sql("SELECT version_num FROM alembic_version").fetchone()[0]
            == "0002_research_queue"
        )
        assert db.scalar(select(Work.stage)) == "submitted"


def test_unknown_alembic_revision_fails_closed(tmp_path):
    from cwm.errors import CwmError

    path = tmp_path / "queue.sqlite"
    with connect(path) as db, checkpoint(db):
        db.connection().exec_driver_sql("UPDATE alembic_version SET version_num='future'")
    with pytest.raises(CwmError, match="Cannot upgrade"):
        with connect(path):
            pytest.fail("Unexpected successful migration")
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT version_num FROM alembic_version").fetchone()[0] == "future"
