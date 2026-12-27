"""Read-only integrations. Paid calls require a second explicit opt-in."""

import json
import time
from types import SimpleNamespace

import pytest
from pydantic_ai import RunUsage
from sqlalchemy import select

from cwm import automation
from cwm.agents.llm import get_model
from cwm.agents.source_tools import SourceReader
from cwm.catalog.loader import load_catalog
from cwm.intake.proposals import bibliography, fact_check
from cwm.maintenance import queue, screen
from cwm.maintenance.db import connect
from cwm.maintenance.models import Work
from cwm.review.pr_review import assess

pytestmark = pytest.mark.live


@pytest.fixture(scope="module")
def worldbind():
    paper = bibliography("2612.11686", set())
    assert paper["title"] == "WorldBind: Explicit Correspondence Makes 4D Composition Easy"
    assert paper["authors"] and "XYZ" in paper["abstract"]
    return paper


def test_arxiv(worldbind):
    assert worldbind["verification"]["source"] == "https://arxiv.org/abs/2612.11686"


@pytest.mark.llm
def test_intake(worldbind):
    catalog, vocab = load_catalog()
    usage = RunUsage()
    try:
        result, draft = fact_check(worldbind, {}, vocab, get_model(), catalog, usage=usage, allow_draft=True)
    finally:
        print("Intake", usage)
    assert draft and draft["publications"] == worldbind["publications"]
    assert result.evidence and usage.tool_calls


@pytest.mark.llm
def test_screen(worldbind):
    with connect(":memory:") as db:
        queue.enqueue(db, worldbind["id"], worldbind, "initial")
        db.commit()
        from cwm.agents import llm
        from cwm.agents.usage import collect_usage

        with collect_usage() as rows:
            screen.screen(db, llm.classify, automation.settings(), 1)
        print(rows)
        assert db.scalar(select(Work.stage)) == "research"


@pytest.mark.llm
def test_review(worldbind):
    snap = SimpleNamespace(
        proposals=[dict(before=None, after=worldbind, paper_id=worldbind["id"])],
        invalid=[],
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
