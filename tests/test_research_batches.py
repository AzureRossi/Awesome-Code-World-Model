"""Offline research concurrency, failure recovery and upstream pacing."""

import subprocess
from contextlib import nullcontext
from threading import Barrier, Event
from types import SimpleNamespace

import pytest
from conftest import maintenance_config
from sqlalchemy import select

from cwm import automation
from cwm.agents import llm, source_tools
from cwm.intake import proposals
from cwm.maintenance import maintain
from cwm.maintenance.db import connect
from cwm.maintenance.models import Work
from cwm.maintenance.queue import enqueue, run_parallel


def test_research_drains_peers_and_preserves_waiting(monkeypatch):
    # Two model requests finish after a failed peer. One lookup is still pre-billing.
    entered = Barrier(4, timeout=10)
    failed = Event()
    called = set()
    monkeypatch.setattr(maintain, "Event", lambda: failed)

    def bibliography(aid, occupied):
        if aid == "d":
            entered.wait()
            assert failed.wait(10)
        return {"id": aid}

    def investigate(base, *args, **kwargs):
        key = base["id"]
        called.add(key)
        entered.wait()
        if key == "a":
            raise RuntimeError("provider refused")
        assert failed.wait(10)
        if key == "c":
            raise proposals.InvalidProposal("Evidence missing")
        result = proposals.FactCheckResult[proposals.PaperFacts](facts={})
        return result, dict(base, title="New paper")

    monkeypatch.setattr(llm, "api_key", lambda: "offline")
    monkeypatch.setattr(llm, "get_model", object)
    monkeypatch.setattr(proposals, "bibliography", bibliography)
    monkeypatch.setattr(proposals, "fact_check", investigate)
    config = automation.settings()
    with connect(":memory:") as db:
        for key in "abcde":
            enqueue(db, key, {"arxiv": key}, "research", "relevant")
        with pytest.raises(RuntimeError, match="provider refused"):
            maintain.prepare(db, config, {"papers": []}, {}, task="daily")

        assert called == {"a", "b", "c"}
        assert dict(db.execute(select(Work.id, Work.stage)).all()) == {
            "a": "waiting",
            "b": "ready",
            "c": "manual",
            "d": "research",
            "e": "research",
        }
        assert db.get(Work, "d").reason == "relevant"


def test_arxiv_metadata_and_agent_reads_share_one_clock(monkeypatch):
    now = 0.0
    starts = []

    def sleep(delay):
        nonlocal now
        now += delay

    def child(*args, timeout, **kwargs):
        starts.append((now, timeout, source_tools._ARXIV_LOCK.locked()))
        return SimpleNamespace(stdout="{}")

    monkeypatch.setattr(source_tools, "_next_arxiv", 0.0)
    monkeypatch.setattr(source_tools, "time", SimpleNamespace(monotonic=lambda: now, sleep=sleep))
    monkeypatch.setattr(source_tools.subprocess, "run", child)

    def metadata(url, *, timeout):
        starts.append((now, timeout.total, source_tools._ARXIV_LOCK.locked()))
        return nullcontext(SimpleNamespace(status=200, headers={}, read=lambda limit: b"<feed/>"))

    monkeypatch.setattr(source_tools, "public_response", metadata)
    assert source_tools.fetch_arxiv_atom("https://export.arxiv.org/api/query") == b"<feed/>"
    source_tools.run_child({"url": "https://github.com/team/paper"}, 10)
    with pytest.raises(subprocess.TimeoutExpired):
        source_tools.run_child({"url": "https://arxiv.org/abs/2612.12345"}, 2)
    source_tools.run_child({"url": "https://arxiv.org/pdf/2612.12345"}, 10)
    assert starts == [(0, 20, True), (0, 10, False), (3.2, 6.8, True)]


def test_queue_drains_claimed_work_if_input_fails():
    started = Event()
    release = Event()
    saved = []

    def rows():
        yield "claimed"
        assert started.wait(5)
        release.set()
        raise ValueError("queue read failed")

    def work():
        started.set()
        assert release.wait(5)
        return "done"

    with pytest.raises(ValueError, match="queue read failed"):
        run_parallel(rows(), lambda item: work, lambda item, result: saved.append((item, result)))
    assert saved == [("claimed", "done")]


@pytest.mark.parametrize("task", ["daily", "weekly"])
def test_limit_bounds_concurrent_work_and_preserves_queue(monkeypatch, task):
    from cwm.maintenance import queue

    barrier = Barrier(2, timeout=5)
    monkeypatch.setattr(queue, "MAX_WORKERS", 4)
    monkeypatch.setattr(llm, "api_key", lambda: "offline")
    monkeypatch.setattr(llm, "get_model", object)
    monkeypatch.setattr(proposals, "bibliography", lambda aid, _: {"id": aid})
    config = maintenance_config(**{f"{task}_research_limit": 2})
    papers = [{"id": key} for key in "abcd"] if task == "weekly" else []

    def investigate(*args, **kwargs):
        barrier.wait()
        return proposals.FactCheckResult[proposals.PaperFacts](facts={}), None

    monkeypatch.setattr(proposals, "fact_check", investigate)
    with connect(":memory:") as db:
        for key in "abcd":
            enqueue(db, key, {"paper": key} if papers else {"arxiv": key}, "research", "relevant")
        run = maintain.prepare(db, config, {"papers": papers}, {}, task=task)
        assert run["limit_reached"] and run["attempted"] == 2
        assert maintain.backlog(db, task) == {"research": 2}
        maintain.prepare(db, config, {"papers": papers}, {}, task=task)
        assert dict(db.execute(select(Work.id, Work.stage)).all()) == dict.fromkeys("abcd", "rejected")


@pytest.mark.parametrize("status", [401, 402, 403, 429, 503, "timeout", "connection", "credits"])
def test_provider_failure_scope(monkeypatch, status):
    import httpx
    import openai
    from pydantic_ai.exceptions import ModelAPIError, ModelHTTPError

    from cwm.maintenance import queue

    request = httpx.Request("POST", "https://example.org")
    if status in ("timeout", "connection"):
        error = ModelAPIError(model_name="offline", message="private")
        transport = openai.APITimeoutError if status == "timeout" else openai.APIConnectionError
        error.__cause__ = transport(request=request)
    else:
        error = ModelHTTPError(
            status_code=500 if status == "credits" else status,
            model_name="offline",
            body={"message": "private", "code": "credit_balance_exhausted" if status == "credits" else None},
        )
    failure = llm.provider_error(error)
    assert "private" not in str(failure)
    monkeypatch.setattr(queue, "MAX_WORKERS", 1)
    monkeypatch.setattr(llm, "api_key", lambda: "offline")
    monkeypatch.setattr(proposals, "bibliography", lambda aid, _: {"id": aid})

    def check(base, *args, **kwargs):
        if base["id"] == "a":
            raise failure
        return proposals.FactCheckResult[proposals.PaperFacts](facts={}), dict(base, title="New paper")

    monkeypatch.setattr(proposals, "fact_check", check)
    with connect(":memory:") as db:
        for key in "ab":
            enqueue(db, key, {"arxiv": key}, "research")

        def run():
            return maintain.prepare(db, automation.settings(), {"papers": []}, {}, task="daily")

        if status in ("timeout", "connection", 503):
            assert run()["prepared"] == 1
            assert db.get(Work, "a").stage == "retry"
            assert db.get(Work, "a").resume_stage == "research"
            assert db.get(Work, "b").stage == "ready"
        else:
            with pytest.raises(llm.ProviderError):
                run()
            assert db.get(Work, "a").stage == "waiting"
            assert db.get(Work, "b").stage == "research"
