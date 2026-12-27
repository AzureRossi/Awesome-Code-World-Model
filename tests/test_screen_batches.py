"""Screening must checkpoint each paid batch, even when a sibling fails."""

import json
from threading import Barrier, Event
from unittest.mock import Mock

import pytest
from conftest import maintenance_config
from sqlalchemy import func, select

from cwm.agents.llm import ProviderError
from cwm.maintenance import maintain, migration, queue, screen
from cwm.maintenance.db import connect
from cwm.maintenance.models import Work


@pytest.fixture
def db():
    with connect(":memory:") as conn:
        for key in "abcd":
            queue.enqueue(conn, key, {"title": key}, "initial")
        conn.commit()
        yield conn


def completed(key):
    return batch({key: "relevant"})


def test_refusal_drains_paid_sibling_and_stops_new_batches(db, monkeypatch):
    config = maintenance_config(batch_size=1)
    monkeypatch.setattr(queue, "MAX_WORKERS", 2)
    api = Mock()
    started = Barrier(2, timeout=5)
    refused = Event()
    wait = queue.wait

    def wait_for_failure(*args, **kwargs):
        result = wait(*args, **kwargs)
        refused.set()
        return result

    monkeypatch.setattr(queue, "wait", wait_for_failure)

    def parse(**request):
        key = json.loads(request["prompt"])[0]["id"]
        assert key in ("d", "c")
        started.wait()
        if key == "d":
            raise ProviderError("refusal")
        assert refused.wait(5)
        return completed(key)

    api.side_effect = parse
    with pytest.raises(ProviderError, match="refusal"):
        screen.screen(db, api, config, 4)
    assert api.call_count == 2
    assert dict(db.execute(select(Work.id, Work.stage)).all()) == {
        "d": "waiting",
        "c": "grading",
        "b": "initial",
        "a": "initial",
    }

    api.side_effect = lambda **r: completed(json.loads(r["prompt"])[0]["id"])
    assert screen.screen(db, api, config, 4) == 2
    assert api.call_count == 7
    assert db.get(Work, "d").stage == "waiting"


def test_incomplete_output_and_lost_response_require_explicit_retry(db):
    config = maintenance_config(batch_size=2)
    api = Mock()
    api.side_effect = [
        None,
        TimeoutError(),
    ]
    with pytest.raises(TimeoutError):
        screen.screen(db, api, config, 4)
    assert dict(db.execute(select(Work.stage, func.count()).group_by(Work.stage)).all()) == {
        "waiting": 2,
        "retry": 2,
    }
    assert screen.screen(db, api, config, 4) == 0
    assert api.call_count == 2


def batch(labels):
    return screen.ScreeningResult(items=[{"id": key, "decision": value} for key, value in labels.items()])


def test_grading_is_independent_per_model(db):
    config = maintenance_config()
    api = Mock()
    api.side_effect = [
        batch({"a": "core", "b": "uncertain", "c": "relevant", "d": "unrelated"}),
        batch({"a": "core", "b": "core", "c": "relevant"}),
    ]
    queue.enqueue(db, "old", {"title": "old"}, "research", "relevant")
    screen.screen(db, api, config, 4)
    first, second = [call.kwargs for call in api.call_args_list]
    assert first["model"] == config.models.initial
    assert second["model"] == config.models.intake
    assert json.loads(second["prompt"]) == [r for r in json.loads(first["prompt"]) if r["id"] != "d"]
    for request in (first, second):
        guide = request["instructions"]
        assert "compare protocols" in guide
        assert "Camera or ray embeddings" in guide
        assert "Reusable components" in guide
        assert "without future latents" in guide
        assert "## Technical modules" not in guide
    assert "for both core and relevant" in second["instructions"]
    assert "Geometry reconstruction" in second["instructions"]
    row = db.get(Work, "b")
    row.source = dict(row.source, published="2026-12-24")
    from datetime import date

    rows = maintain.research_queue(db, "daily", today=date(2026, 12, 24))
    assert [(r.id, r.reason) for r in rows] == [
        ("b", "core"),
        ("a", "core"),
        ("c", "relevant"),
        ("old", "relevant"),
    ]
    assert db.get(Work, "d").stage == "rejected"


@pytest.mark.parametrize("failure", ["lost", "invalid"])
def test_resume_grading_never_repeats_first_pass(db, failure):
    config = maintenance_config()
    api = Mock()
    api.side_effect = [
        batch({"a": "core", "b": "core", "c": "uncertain", "d": "relevant"}),
        TimeoutError() if failure == "lost" else batch({"a": "core"}),
        batch({"a": "core", "b": "unrelated", "c": "uncertain", "d": "unrelated"}),
    ]
    if failure == "lost":
        with pytest.raises(TimeoutError):
            screen.screen(db, api, config, 4)
    else:
        screen.screen(db, api, config, 4)
    assert screen.screen(db, api, config, 4) == 0
    assert api.call_count == 2
    maintain.recover(db, "a")
    maintain.recover(db)
    assert maintain.backlog(db, "daily") == {"grading": 4}
    screen.screen(db, api, config, 4)
    assert [c.kwargs["model"] for c in api.call_args_list] == [
        config.models.initial,
        config.models.intake,
        config.models.intake,
    ]
    assert dict(db.execute(select(Work.id, Work.stage)).all()) == {
        "a": "research",
        "b": "deferred",
        "c": "deferred",
        "d": "deferred",
    }
    assert db.get(Work, "a").reason == "core"


def test_legacy_double_core_has_same_priority_as_core(db):
    queue.enqueue(db, "older", {"published": "2026-12-01"}, "research", "double_core")
    queue.enqueue(db, "newer", {"published": "2026-12-02"}, "research", "core")
    queue.enqueue(db, "latest", {"published": "2026-12-03"}, "research", "relevant")
    db.connection().exec_driver_sql("DROP TABLE alembic_version")
    db.connection().exec_driver_sql("PRAGMA user_version=1")
    db.commit()
    migration.migrate(db.get_bind())
    assert [r.id for r in maintain.research_queue(db, "daily")] == ["newer", "older", "latest"]
