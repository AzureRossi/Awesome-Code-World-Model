"""Screening must checkpoint each paid batch, even when a sibling fails."""

import json
from threading import Barrier, Event
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from cwm import automation
from cwm.maintenance import queue, screen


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
    config = dict(automation.settings()["maintenance"], batch_size=1)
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
        "c": "research",
        "b": "initial",
        "a": "initial",
    }
    assert screen.usage(db)[0]["requests"] == 2

    api.responses.parse.side_effect = lambda **r: completed(json.loads(r["input"])[0]["id"])
    assert screen.screen(db, api, config, 4) == 2
    assert api.responses.parse.call_count == 4
    assert db.execute("SELECT stage FROM work WHERE id='d'").fetchone()[0] == "waiting"


def test_incomplete_output_and_lost_response_require_explicit_retry(db):
    config = dict(automation.settings()["maintenance"], batch_size=2)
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
