"""Read-only integrations. Paid calls require a second explicit opt-in."""

import json
import os
import time
from contextlib import closing
from types import SimpleNamespace

import pytest
from pydantic_ai import RunUsage

from cwm import automation
from cwm.agents.llm import get_model
from cwm.agents.source_tools import SourceReader
from cwm.catalog.core import load_catalog
from cwm.intake.proposals import bibliography, fact_check
from cwm.maintenance import queue, screen
from cwm.review.pr_review import assess

pytestmark = [pytest.mark.live, pytest.mark.skipif(os.getenv("CWM_LIVE") != "1", reason="Set CWM_LIVE=1")]
paid = pytest.mark.skipif(os.getenv("CWM_LIVE_PAID") != "1", reason="Set CWM_LIVE_PAID=1 for model calls")


@pytest.fixture(scope="module")
def worldbind():
    paper = bibliography("2612.11686", set())
    assert paper["title"] == "WorldBind: Explicit Correspondence Makes 4D Composition Easy"
    assert paper["authors"] and "XYZ" in paper["abstract"]
    return paper


def test_arxiv(worldbind):
    assert worldbind["verification"]["source"] == "https://arxiv.org/abs/2612.11686"


@paid
def test_intake(worldbind):
    catalog, vocab = load_catalog()
    usage = RunUsage()
    try:
        result = fact_check(worldbind, {}, vocab, get_model(), catalog, usage=usage, allow_draft=True)
    finally:
        print("Intake", usage)
    assert result._draft and result._draft["publications"] == worldbind["publications"]
    assert result.evidence and usage.tool_calls


@paid
def test_screen(worldbind):
    with closing(queue.connect(":memory:")) as db, screen.client() as api:
        queue.enqueue(db, worldbind["id"], worldbind, "initial")
        db.commit()
        screen.screen(db, api, automation.settings()["maintenance"], 1)
        print(screen.usage(db))
        assert db.execute("SELECT stage FROM work").fetchone()[0] == "research"


@paid
def test_review(worldbind):
    snap = SimpleNamespace(
        proposals=[dict(before=None, after=worldbind, paper_id=worldbind["id"])],
        invalid=[],
        publication_errors=[],
        mixed=False,
        nominations={},
        suggestions="",
    )
    usage = RunUsage()
    try:
        report = assess(snap, usage=usage)
    finally:
        print("Review", usage)
    assert report.evidence and usage.tool_calls


@pytest.mark.parametrize("source", ["github", "hf", "pdf"])
def test_sources(source):
    reader = SourceReader(max_calls=1, max_bytes=30 * 1024 * 1024, deadline=time.monotonic() + 60)
    if source == "github":
        raw = reader.search_github("pytorch/pytorch in:name")
        expected = "pytorch/pytorch"
    elif source == "hf":
        raw = reader.search_huggingface("openai/clip-vit-base-patch32", "models")
        expected = "openai/clip-vit-base-patch32"
    else:
        raw = reader.fetch_url("https://arxiv.org/pdf/2612.11686", find="WorldBind")
        expected = "WorldBind"
    result = json.loads(raw)
    assert result["status"] == "ok" and expected in result["text"]
