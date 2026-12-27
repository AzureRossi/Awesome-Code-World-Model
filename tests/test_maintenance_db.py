"""SQLite transaction and identity-map behavior across maintenance sessions."""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from cwm.errors import CwmError
from cwm.maintenance.db import checkpoint, connect
from cwm.maintenance.models import State, Work
from cwm.maintenance.queue import enqueue, save, start_work, state


@pytest.mark.parametrize("change", ["stage", "fingerprint"])
def test_stale_claim_rolls_back_whole_batch(tmp_path, change):
    path = tmp_path / "queue.sqlite"
    with connect(path) as db:
        with checkpoint(db):
            for key in "ab":
                enqueue(db, key, {"title": key}, "initial")
        rows = db.scalars(select(Work).order_by(Work.id)).all()
        with connect(path) as peer, peer.begin():
            if change == "stage":
                peer.get(Work, "b").move("manual")
            else:
                enqueue(peer, "b", {"title": "new"}, "initial")
        with pytest.raises(CwmError, match="Candidate changed"):
            start_work(db, rows, "initial")
        assert rows[0].stage == "initial" and rows[0].resume_stage is None
        start_work(db, rows[:1], "initial")
        with connect(path, readonly=True) as observer:
            assert observer.get(Work, "a").stage == "waiting"
            assert observer.get(Work, "a").resume_stage == "initial"
            assert observer.get(Work, "b").stage == ("manual" if change == "stage" else "initial")


def test_state_upsert_refreshes_session_and_readonly_rejects_writes(tmp_path):
    path = tmp_path / "queue #1.sqlite"
    with connect(path) as db, checkpoint(db):
        save(db, "cursor", {"n": 1})
        cached = db.get(State, "cursor")
        save(db, "cursor", {"n": 2})
        assert cached.value == {"n": 2}
    with connect(path, readonly=True) as db:
        assert state(db, "cursor") == {"n": 2}
        with pytest.raises(OperationalError, match="readonly"), checkpoint(db):
            save(db, "cursor", {})
        assert state(db, "cursor") == {"n": 2}


def test_orm_metadata_matches_alembic_head():
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    from cwm.maintenance.models import Base

    with connect(":memory:") as db:
        context = MigrationContext.configure(db.connection())
        assert compare_metadata(context, Base.metadata) == []
