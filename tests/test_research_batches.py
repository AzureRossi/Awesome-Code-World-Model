"""Offline research concurrency, failure recovery and upstream pacing."""

import subprocess
from contextlib import closing, nullcontext
from threading import Barrier, Event
from types import SimpleNamespace

import pytest
from conftest import maintenance_config

from cwm import automation
from cwm.agents import llm, source_tools
from cwm.intake import proposals
from cwm.maintenance import maintain
from cwm.maintenance.queue import connect, enqueue, run_parallel


def test_research_drains_peers_and_checkpoints_partial_usage(monkeypatch):
    # Two model requests finish after a failed peer. One lookup is still pre-billing.
    entered = Barrier(4, timeout=10)
    failed = Event()
    called = set()
    record = maintain.record_usage

    def record_usage(db, config, stage, counts, work_id):
        cost = record(db, config, stage, counts, work_id)
        if counts.input_tokens == 10:
            failed.set()
        return cost

    def bibliography(aid, occupied):
        if aid == "d":
            entered.wait()
            assert failed.wait(10)
        return {"id": aid}

    def investigate(base, *args, usage, **kwargs):
        key = base["id"]
        called.add(key)
        entered.wait()
        if key == "a":
            usage.input_tokens = 10
            raise RuntimeError("provider refused")
        assert failed.wait(10)
        usage.input_tokens = 20
        if key == "c":
            raise proposals.InvalidProposal("Evidence missing")
        result = proposals.FactCheckResult[proposals.PaperFacts](facts={})
        return result, dict(base, title="New paper")

    monkeypatch.setattr(llm, "api_key", lambda: "offline")
    monkeypatch.setattr(llm, "get_model", object)
    monkeypatch.setattr(proposals, "bibliography", bibliography)
    monkeypatch.setattr(proposals, "fact_check", investigate)
    monkeypatch.setattr(maintain, "record_usage", record_usage)
    config = automation.settings()
    with closing(connect(":memory:")) as db:
        for key in "abcde":
            enqueue(db, key, {"arxiv": key}, "research", "relevant")
        with pytest.raises(RuntimeError, match="provider refused"):
            maintain.prepare(db, config, {"papers": []}, {}, task="daily")

        assert called == {"a", "b", "c"}
        assert dict(db.execute("SELECT id,stage FROM work")) == {
            "a": "waiting",
            "b": "ready",
            "c": "manual",
            "d": "research",
            "e": "research",
        }
        assert db.execute("SELECT reason FROM work WHERE id='d'").fetchone()[0] == "relevant"
        assert maintain.usage(db)[0]["input_tokens"] == 50
        assert maintain.usage(db)[0]["requests"] == 3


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
def test_budget_drains_claimed_work_and_preserves_queue(monkeypatch, task):
    from cwm.maintenance import queue

    barrier = Barrier(2, timeout=5)
    monkeypatch.setattr(queue, "MAX_WORKERS", 2)
    monkeypatch.setattr(llm, "api_key", lambda: "offline")
    monkeypatch.setattr(llm, "get_model", object)
    monkeypatch.setattr(proposals, "bibliography", lambda aid, _: {"id": aid})
    config = maintenance_config(**{f"{task}_research_usd": 0.01})
    papers = [{"id": key} for key in "abcd"] if task == "weekly" else []

    def investigate(*args, usage, **kwargs):
        barrier.wait()
        usage.input_tokens = 10000
        return proposals.FactCheckResult[proposals.PaperFacts](facts={}), None

    monkeypatch.setattr(proposals, "fact_check", investigate)
    with closing(connect(":memory:")) as db:
        for key in "abcd":
            enqueue(db, key, {"paper": key} if papers else {"arxiv": key}, "research", "relevant")
        run = maintain.prepare(db, config, {"papers": papers}, {}, task=task)
        assert run["budget_reached"] and run["attempted"] == 2
        assert maintain.backlog(db, task) == {"research": 2}
        maintain.prepare(db, config, {"papers": papers}, {}, task=task)
        assert [r[0] for r in db.execute("SELECT work_id FROM calls ORDER BY work_id")] == list("abcd")
