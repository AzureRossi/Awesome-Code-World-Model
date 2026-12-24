"""Screening must checkpoint each paid batch, even when a sibling fails."""

import json
from threading import Barrier, Event
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from conftest import maintenance_config

from cwm.maintenance import maintain, queue, screen


@pytest.fixture
def db():
    conn = queue.connect(":memory:")
    with conn:
        for key in "abcd":
            queue.enqueue(conn, key, {"title": key}, "initial")
    yield conn
    conn.close()


def completed(key):
    return SimpleNamespace(
        status="completed",
        usage=screen.TokenUsage(input_tokens=50, output_tokens=10),
        output_parsed=screen.ScreeningResult(items=[{"id": key, "decision": "relevant"}]),
    )


def test_refusal_drains_paid_sibling_and_stops_new_batches(db, monkeypatch):
    config = maintenance_config(batch_size=1)
    monkeypatch.setattr(queue, "MAX_WORKERS", 2)
    api = Mock()
    started = Barrier(2, timeout=5)
    refused = Event()
    save = screen.record_usage

    def record(*args):
        save(*args)
        refused.set()

    monkeypatch.setattr(screen, "record_usage", record)

    def parse(**request):
        key = json.loads(request["input"])[0]["id"]
        assert key in ("d", "c")
        started.wait()
        reply = completed(key)
        if key == "d":
            reply.output = [SimpleNamespace(type="message", content=[SimpleNamespace(type="refusal")])]
            reply.output_parsed = None
        else:
            assert refused.wait(5)
        return reply

    api.responses.parse.side_effect = parse
    with pytest.raises(screen.ProviderRejected, match="refusal"):
        screen.screen(db, api, config, 4)
    assert api.responses.parse.call_count == 2
    assert dict(db.execute("SELECT id,stage FROM work")) == {
        "d": "waiting",
        "c": "grading",
        "b": "initial",
        "a": "initial",
    }
    assert screen.usage(db)[0]["requests"] == 2

    api.responses.parse.side_effect = lambda **r: completed(json.loads(r["input"])[0]["id"])
    assert screen.screen(db, api, config, 4) == 2
    assert api.responses.parse.call_count == 7
    assert db.execute("SELECT stage FROM work WHERE id='d'").fetchone()[0] == "waiting"


def test_incomplete_output_and_lost_response_require_explicit_retry(db):
    config = maintenance_config(batch_size=2)
    api = Mock()
    api.responses.parse.side_effect = [
        SimpleNamespace(status="incomplete", usage=screen.TokenUsage(input_tokens=50, output_tokens=10)),
        TimeoutError(),
    ]
    with pytest.raises(TimeoutError):
        screen.screen(db, api, config, 4)
    assert dict(db.execute("SELECT stage,count(*) FROM work GROUP BY stage")) == {"waiting": 2, "retry": 2}
    assert screen.usage(db)[0]["requests"] == 1
    assert screen.screen(db, api, config, 4) == 0
    assert api.responses.parse.call_count == 2


def batch(labels):
    return SimpleNamespace(
        status="completed",
        usage=screen.TokenUsage(input_tokens=50, output_tokens=10),
        output_parsed=screen.ScreeningResult(
            items=[{"id": key, "decision": value} for key, value in labels.items()]
        ),
    )


def test_grading_is_independent_and_billed_per_model(db):
    config = maintenance_config()
    api = Mock()
    api.responses.parse.side_effect = [
        batch({"a": "core", "b": "uncertain", "c": "relevant", "d": "unrelated"}),
        batch({"a": "core", "b": "core", "c": "relevant"}),
    ]
    queue.enqueue(db, "old", {"title": "old"}, "research", "relevant")
    screen.screen(db, api, config, 4)
    first, second = [call.kwargs for call in api.responses.parse.call_args_list]
    assert first["model"] == config.models.initial.name
    assert second["model"] == config.models.intake.name
    assert json.loads(second["input"]) == [r for r in json.loads(first["input"]) if r["id"] != "d"]
    assert "Geometry reconstruction" in second["instructions"]
    assert [tuple(r) for r in db.execute("SELECT stage,model,cost FROM calls ORDER BY id")] == [
        ("initial", first["model"], pytest.approx(10 / 1e6)),
        ("grading", second["model"], pytest.approx(100 / 1e6)),
    ]
    db.execute("""UPDATE work SET source=json_set(source,'$.published','2026-12-24') WHERE id='b'""")
    from datetime import date

    rows = maintain.research_queue(db, "daily", today=date(2026, 12, 24))
    assert [(r["id"], r["reason"]) for r in rows] == [
        ("b", "core"),
        ("a", "core"),
        ("c", "relevant"),
        ("old", "relevant"),
    ]
    assert db.execute("SELECT stage FROM work WHERE id='d'").fetchone()[0] == "rejected"


@pytest.mark.parametrize("failure", ["lost", "invalid"])
def test_resume_grading_never_repeats_first_pass(db, failure):
    config = maintenance_config()
    api = Mock()
    api.responses.parse.side_effect = [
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
    assert api.responses.parse.call_count == 2
    maintain.recover(db, "a")
    maintain.recover(db)
    assert maintain.backlog(db, "daily") == {"grading": 4}
    screen.screen(db, api, config, 4)
    assert [c.kwargs["model"] for c in api.responses.parse.call_args_list] == [
        config.models.initial.name,
        config.models.intake.name,
        config.models.intake.name,
    ]
    assert dict(db.execute("SELECT id,stage FROM work")) == {
        "a": "research",
        "b": "deferred",
        "c": "deferred",
        "d": "deferred",
    }
    assert db.execute("SELECT reason FROM work WHERE id='a'").fetchone()[0] == "core"


def test_legacy_double_core_has_same_priority_as_core(db):
    queue.enqueue(db, "older", {"published": "2026-12-01"}, "research", "double_core")
    queue.enqueue(db, "newer", {"published": "2026-12-02"}, "research", "core")
    queue.enqueue(db, "latest", {"published": "2026-12-03"}, "research", "relevant")
    assert [r["id"] for r in maintain.research_queue(db, "daily")] == ["newer", "older", "latest"]
