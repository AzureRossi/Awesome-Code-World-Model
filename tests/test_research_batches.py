"""Offline research concurrency, failure recovery and upstream pacing."""

import subprocess
from contextlib import closing
from threading import Barrier, Event
from types import SimpleNamespace

import pytest

from cwm import automation
from cwm.agents import llm, source_tools
from cwm.intake import proposals
from cwm.maintenance import maintain
from cwm.maintenance.queue import connect, enqueue


def test_research_drains_peers_and_checkpoints_partial_usage(monkeypatch):
    # Two model requests finish after a failed peer. One lookup is still pre-billing.
    entered = Barrier(4, timeout=10)
    failed = Event()
    called = set()
    record = maintain.record_usage

    def record_usage(db, config, stage, counts):
        record(db, config, stage, counts)
        if counts.input_tokens == 10:
            failed.set()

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
        result._draft = dict(base, title="New paper")
        return result

    monkeypatch.setattr(llm, "api_key", lambda: "offline")
    monkeypatch.setattr(llm, "get_model", object)
    monkeypatch.setattr(proposals, "bibliography", bibliography)
    monkeypatch.setattr(proposals, "fact_check", investigate)
    monkeypatch.setattr(maintain, "record_usage", record_usage)
    config = automation.settings()["maintenance"]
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
    source_tools.run_child({"url": "https://export.arxiv.org/api/query"}, 10)
    source_tools.run_child({"url": "https://github.com/team/paper"}, 10)
    with pytest.raises(subprocess.TimeoutExpired):
        source_tools.run_child({"url": "https://arxiv.org/abs/2612.12345"}, 2)
    source_tools.run_child({"url": "https://arxiv.org/pdf/2612.12345"}, 10)
    assert starts == [(0, 10, True), (0, 10, False), (3.2, 6.8, True)]
