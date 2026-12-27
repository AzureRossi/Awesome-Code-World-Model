"""Offline contracts for incremental discovery, queue recovery, approval and feeds."""

import json
from copy import deepcopy
from datetime import date
from unittest.mock import Mock
from xml.etree import ElementTree as ET

import pytest
from conftest import maintenance_config
from sqlalchemy import delete, func, select

from cwm import automation
from cwm.catalog.loader import load_catalog
from cwm.intake import proposals, submit
from cwm.maintenance import maintain, screen, sync, updates
from cwm.maintenance.db import checkpoint, connect
from cwm.maintenance.models import State, Work
from cwm.maintenance.queue import enqueue, state
from cwm.publishing.feeds import feeds
from cwm.publishing.news import validate_news

RAW = b"""<OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/"><ListRecords>
<record><header/><metadata><arXivRaw xmlns="http://arxiv.org/OAI/arXivRaw/">
<id>2610.99999</id><version version="v1"><date>Sun, 11 Oct 2026 15:05:12 GMT</date></version>
<title>Test world</title><categories>cs.RO cs.CV</categories><abstract>Observation.</abstract>
</arXivRaw></metadata></record><resumptionToken>next</resumptionToken></ListRecords></OAI-PMH>"""


@pytest.fixture(autouse=True)
def offline_sources(monkeypatch):
    monkeypatch.setattr(updates.conferences, "discover", lambda *_: ({}, 0))
    monkeypatch.setattr(updates, "inspect_activity", lambda *_: ({}, [], 0))


@pytest.fixture
def db():
    with connect(":memory:") as session:
        yield session


@pytest.fixture
def config():
    return deepcopy(automation.settings())


def seed(db, stage="initial"):
    row = sync.raw_page(RAW)[0][0]
    with checkpoint(db):
        enqueue(db, row["arxiv"], row, stage)
    return db.scalar(select(Work))


def response(items):
    return screen.ScreeningResult(items=items)


def test_oai_paging_partial_and_restart(db, monkeypatch):
    row = sync.raw_page(RAW)[0][0]
    assert row["categories"] == ["cs.CV", "cs.RO"]
    monkeypatch.setattr(sync.time, "sleep", lambda _: None)
    fetch = Mock(side_effect=[RAW, b'<OAI-PMH><error code="noRecordsMatch"/></OAI-PMH>'])
    monkeypatch.setattr(sync, "fetch", fetch)
    assert list(sync.harvest("cs.RO", "2026-10-11", "2026-10-11")) == [row]
    assert "resumptionToken=next" in fetch.call_args.args[0]

    def partial(category, *args):
        yield row
        if category == "cs.RO":
            raise OSError()

    config = maintenance_config(categories=["cs.CV", "cs.RO"], lookback_days=2)
    report = sync.sync(db, [], config, reader=partial)
    assert report["cs.RO"]["error"] and state(db, "through:cs.RO") is None
    with checkpoint(db):
        db.get(Work, row["arxiv"]).move("rejected")
    sync.sync(db, [], config, reader=lambda *_: [row])
    assert db.scalar(select(Work.stage)) == "rejected"
    sync.sync(db, [], config, reader=lambda *_: [dict(row, version=2), row])
    assert db.scalar(select(func.count()).where(Work.stage == "initial")) == 1
    with pytest.raises(ValueError):
        sync.raw_page(RAW.replace(b"11 Oct 2026", b"impossible"))
    with pytest.raises(ValueError):
        sync.raw_page(b'<x><error code="badResumptionToken"/></x>')


@pytest.mark.parametrize("values", [[], ["wrong"], ["2610.99999"] * 2])
def test_invalid_response_never_rejects(db, config, values):
    seed(db)
    api = Mock()
    api.side_effect = lambda **kw: response([{"id": k, "decision": "unrelated"} for k in values])
    screen.screen(db, api, config, 1)
    assert db.scalar(select(Work.stage)) == "retry"
    maintain.recover(db)
    assert db.scalar(select(Work.stage)) == "initial"


def test_missing_result_does_not_submit_or_repeat_research(db, config, monkeypatch):
    row = seed(db, "ready")
    send = Mock(side_effect=AssertionError)
    monkeypatch.setattr(submit, "submit_paper", send)
    assert not maintain.open_pr(db, row, {}, {}, "owner/library")
    assert db.scalar(select(Work.stage)) == "manual"
    send.assert_not_called()
    row.resume_stage = "grading"
    maintain.recover(db, row.id)
    api = Mock()
    api.side_effect = lambda **kw: response([{"id": row.id, "decision": "uncertain"}])
    screen.screen(db, api, config, 1)
    assert db.scalar(select(Work.stage)) == "deferred"


def test_two_pass_defers_uncertain_and_deduplicates(db, config):
    row = seed(db)
    api = Mock()

    def respond(**body):
        assert "tools" not in body
        assert ("Apply explicit exclusions first" in body["instructions"]) == (
            body["model"] == config.models.initial
        )
        assert "Topic assignment" not in body["instructions"]
        assert "Collection boundaries" in body["instructions"]
        assert set(json.loads(body["prompt"])[0]) == {"id", "title", "categories", "abstract"}
        item = {"id": row.id, "decision": "uncertain"}
        return response([item])

    api.side_effect = respond
    screen.screen(db, api, config, 1)
    screen.screen(db, api, config, 1)
    assert api.call_count == 2
    assert db.scalar(select(Work.stage)) == "deferred"


def test_legacy_waiting_and_removed_calls(tmp_path):
    import sqlite3

    path = tmp_path / "legacy.db"
    old = sqlite3.connect(path)
    old.executescript("""
        CREATE TABLE calls(id INTEGER PRIMARY KEY, cycle TEXT, stage TEXT, model TEXT,
           prices TEXT, targets TEXT, reserved REAL, cost REAL, tokens TEXT, stamp TEXT);
        INSERT INTO calls(stage,model,cost,tokens) VALUES ('research','old',0.03,'[15,4]');
        INSERT INTO calls(stage,model,reserved) VALUES ('research','old',0.12);
    """)
    old.executescript("""
        CREATE TABLE work(id TEXT PRIMARY KEY,fingerprint TEXT,source TEXT,stage TEXT,reason TEXT,received TEXT,result TEXT,pr TEXT);
        INSERT INTO work(id,source,stage,reason) VALUES ('legacy','{"paper":"work"}','waiting','research');
    """)
    old.close()
    with connect(path) as db:
        assert db.connection().exec_driver_sql("PRAGMA user_version").fetchone()[0] == 2
        assert {
            r[0] for r in db.connection().exec_driver_sql("SELECT name FROM sqlite_master WHERE type='table'")
        } == {
            "alembic_version",
            "state",
            "work",
        }
        assert maintain.backlog(db, "weekly") == {"waiting": 1}
        maintain.recover(db)
        assert maintain.backlog(db, "weekly") == {"research": 1}


def test_update_signal_and_failure(db):
    paper = {
        "id": "paper",
        "title": "Title",
        "resources": [{"kind": "project", "url": "https://example.org"}],
    }
    tools = Mock()
    tools.search_publications.return_value = json.dumps({"status": "ok", "text": "[]"})

    def run(text):
        with checkpoint(db):
            db.execute(delete(State).where(State.key.startswith("checked:")))
        tools.fetch_url.return_value = json.dumps({"status": "ok" if text else "unavailable", "text": text})
        return updates.updates(db, [paper], 1, lambda: tools)

    assert run("Project")["queued"] == 0
    assert run("https://github.com/org/repo/commit/1")["queued"] == 0
    assert run("https://huggingface.co/org/weights")["queued"] == 1
    assert run("")["inconclusive_sources"] == 1
    assert run("https://huggingface.co/org/weights")["queued"] == 0


@pytest.mark.parametrize("conflict", [None, "pr", "orphan"])
def test_correction_and_pr(db, config, monkeypatch, conflict, tmp_path):
    output = tmp_path / "output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    catalog, vocab = load_catalog()
    paper = next(p for p in catalog["papers"] if p["id"] == "worldrender")
    url = paper["verification"]["source"]
    with checkpoint(db):
        enqueue(db, "sources:worldrender", {"paper": "worldrender"}, "research")

    def check(*args, reader, validate, **kwargs):
        reader.inspected_urls.add(url)
        result = proposals.FactCheckResult[proposals.PaperFacts](
            facts={"institutions": [*paper.get("institutions", []), "Example University"]},
            evidence=[url + " abstract"],
        )

        validate(result)
        return result

    monkeypatch.delenv("LLM_API_KEY", raising=False)
    with pytest.raises(ValueError, match="LLM_API_KEY"):
        maintain.prepare(db, config, catalog, vocab, task="weekly")
    monkeypatch.setenv("LLM_API_KEY", "offline")
    monkeypatch.setattr("cwm.agents.llm.get_model", object)
    monkeypatch.setattr("cwm.agents.llm.research", check)
    maintain.prepare(db, config, catalog, vocab, task="weekly")
    row = db.scalar(select(Work))
    assert row.stage == "ready", row.reason
    draft = row.result["draft"]
    assert "status" not in draft["verification"]
    assert draft["institutions"] == [*paper.get("institutions", []), "Example University"]
    with pytest.raises(ValueError):
        proposals.validate_draft(catalog, vocab, dict(paper, added="2000-01-01"), paper)
    client = Mock(repository="test/example")
    client.repo = lambda path: path
    client.get.side_effect = [
        {"object": {"sha": "abc"}},
        [],
        {} if conflict == "orphan" else None,
        {"tree": {"sha": "tree"}},
    ]
    client.open_pulls.return_value = (
        [{"number": 5, "head": {"sha": "aaa"}, "html_url": "https://example.org/pr/5"}]
        if conflict == "pr"
        else []
    )
    client.pages.return_value = [{"filename": "data/papers/worldrender.yaml"}]
    client.post.side_effect = [
        {"sha": "tree2"},
        {"sha": "commit"},
        {},
        {"number": 7, "html_url": "https://example.org/pr/7"},
    ]
    monkeypatch.setenv("GITHUB_TOKEN", "offline")
    monkeypatch.setenv("CWM_APP_SLUG", config.review.submission_app)
    monkeypatch.setattr(submit, "GitHub", Mock(return_value=client))
    monkeypatch.setattr(submit, "git_head", lambda root: "abc")
    monkeypatch.setattr(submit, "git_dirty", lambda root: False)
    maintain.open_pr(db, row, catalog, vocab, "test/example")
    if conflict:
        assert not output.exists()
        client.post.assert_not_called()
        assert db.scalar(select(Work.stage)) == "manual"
        return
    assert not output.exists()
    assert not client.post.call_args.args[1]["draft"] and db.scalar(select(Work.stage)) == "submitted"


def test_dry_run_no_io(tmp_path, config, capsys):
    dest = tmp_path / "state"
    maintain.run("daily", limit=500, dry_run=True, state_dir=dest)
    report = json.loads(capsys.readouterr().out)
    assert report["initial_papers"] == 500
    assert report["research_limit"] == config.maintenance.daily_research_limit
    assert "usage" not in report
    assert not dest.exists()


def test_event_parity_and_rebuild(catalog_data):
    p = dict(catalog_data[0]["papers"][0], tldr="A <b> & source.")
    event = {
        "event": {"type": "code_released", "id": "repo-release", "paper": p["id"]},
        "date": p["added"],
        "body": "Training & inference",
    }
    view = {
        "SITE_URL": "https://example.org/fork/",
        "catalog": {"description": "Collection"},
        "papers": [p],
        "news": validate_news({"news": [event, {"date": p["added"], "body": "Maintenance"}]}, [p]),
    }
    output = feeds(view)
    assert output == feeds(view)
    items = json.loads(output["feed.json"])["items"]
    xml = ET.fromstring(output["feed.xml"])
    assert (
        [r.findtext("guid") for r in xml.findall("./channel/item")]
        == [r["id"] for r in items]
        == ["update/repo-release", "added/" + p["id"]]
    )
    assert items[0]["_cwm"]["detail_url"].startswith(view["SITE_URL"])
    with pytest.raises(ValueError):
        validate_news({"news": [event, event]}, [p])
    with pytest.raises(ValueError):
        validate_news({"news": [event]}, [])
    with pytest.raises(ValueError, match="predates"):
        validate_news({"news": [{**event, "date": "1900-01-01"}]}, [p])


def test_feed_links(built_site):
    home = (built_site / "index.html").read_text()
    assert 'type="application/rss+xml"' in home and 'type="application/feed+json"' in home
    assert len(json.loads((built_site / "feed.json").read_text())["items"]) == 100
    assert json.loads((built_site / "index.json").read_text())["feeds"]["json"] == "feed.json"


def test_catchup_resumes_after_last_complete_window(db):
    config = maintenance_config(categories=["cs.CV"], lookback_days=28)
    cursor = "through:cs.CV"
    today = sync.datetime.now(sync.UTC).date()
    sync.save(db, cursor, str(today - sync.timedelta(days=28)))
    windows = []

    def interrupted(_, start, end):
        windows.append((start, end))
        if len(windows) == 3:
            raise OSError("interrupted")
        return []

    sync.sync(db, [], config, reader=interrupted)
    assert state(db, cursor) == str(windows[1][1])
    sync.sync(db, [], config, reader=lambda *_: [])
    assert state(db, cursor) == str(today)


def test_publication_links():
    links = ["https://doi.org/10.1234/example", "https://openreview.net/forum?id=abc"]
    assert updates.release_links(" ".join(links)) == links


def test_weekly_covers_catalog_and_failed_lookups_remain_due(db, catalog_data):
    papers = catalog_data[0]["papers"]
    tools = Mock()
    tools.search_publications.return_value = json.dumps(dict(status="ok", text="[]"))
    tools.fetch_url.return_value = json.dumps(dict(status="ok", text=""))
    assert updates.updates(db, papers, len(papers), lambda: tools)["checked"] == len(papers)
    assert updates.updates(db, papers, len(papers), lambda: tools)["checked"] == 0
    with checkpoint(db):
        db.execute(delete(State).where(State.key.startswith("checked:")))
    tools.search_publications.return_value = json.dumps(dict(status="unavailable"))
    assert updates.updates(db, papers, 1, lambda: tools)["inconclusive_sources"] == 1
    assert updates.updates(db, papers, 1, lambda: tools)["checked"] == 1


@pytest.mark.parametrize(
    "section,field,value",
    [
        ("review", "enabled", "true"),
        ("review", "submission_app", "example[bot]"),
        ("review", "max_papers", True),
        ("review", "hourly_limit", 0),
        ("maintenance", "batch_size", 1000),
        ("maintenance", "daily_limit", 0),
        ("maintenance", "daily_research_limit", 0),
        ("maintenance", "weekly_research_limit", True),
        ("maintenance", "daily_limit", 1501),
        ("maintenance", "enabled", True),
        ("maintenance", "categories", []),
        ("maintenance", "unknown", 42),
    ],
)
def test_strict_policy(section, field, value):
    policy = automation.read_config("automation")
    policy[section][field] = value
    with pytest.raises(ValueError):
        automation.Policy.model_validate(policy)


def test_invalid_models_aliases_and_endpoint():
    agents = automation.read_config("agents")
    for url in ["http://example.org", "https://user:password@example.org", "https://example.org/?token=bad"]:
        with pytest.raises(ValueError):
            automation.Agents.model_validate(dict(agents, base_url=url))
    with pytest.raises(ValueError):
        automation.Agents.model_validate(dict(agents, tasks=dict(agents["tasks"], review="absent")))
    with pytest.raises(ValueError):
        automation.Agents.model_validate(dict(agents, models=dict(agents["models"], standard=" ")))


def test_weekly_merges_sources_without_scraping_platform_navigation(db, monkeypatch):
    url = "https://github.com/example/repo"
    paper = dict(id="work", title="Work", resources=[dict(kind="code", url=url)])
    tools = Mock()
    tools.search_publications.return_value = json.dumps({"status": "ok", "text": "[]"})
    lead = {"url": url, "changes": {}}
    monkeypatch.setattr(updates, "inspect_activity", lambda *_: ({}, [lead], 0))
    monkeypatch.setattr(
        updates.conferences,
        "discover",
        lambda *_: ({"work": [{"venue": "NeurIPS", "year": 2024, "source": ""}]}, 0),
    )
    assert updates.updates(db, [paper], 1, lambda: tools)["queued"] == 1
    tools.fetch_url.assert_not_called()
    source = db.scalar(select(Work.source))
    assert source["changes"] == {
        "conference": [{"venue": "NeurIPS", "year": 2024, "source": ""}],
        "activity": [lead],
    }


def test_stale_identifier_does_not_block_the_next_ready_proposal(db, config, monkeypatch):
    catalog, vocab = load_catalog()
    work = next(p for p in catalog["papers"] if p["id"] == "worldrender")
    for key in ("a", "b", "c"):
        enqueue(db, key, {"title": key}, "ready")
        db.get(Work, key).move(
            "ready",
            result=dict(draft=dict(work, id=key), source_digest=None, evidence=[], uncertainties=[]),
        )
    enqueue(db, "pending", {"paper": "worldrender"}, "research")
    monkeypatch.setenv("CWM_APP_SLUG", config.review.submission_app)
    real_submit = submit.submit_paper

    def send(repo, draft, *args, **kw):
        if draft["id"] == "a":
            return real_submit(repo, draft, *args, **kw)
        return "https://example.org/pr", True

    monkeypatch.setattr(submit, "submit_paper", send)
    assert maintain.submit_ready(db, catalog, vocab, "offline/test", task="daily") == 2
    stages = dict(db.execute(select(Work.id, Work.stage)).all())
    assert stages == {"a": "manual", "b": "submitted", "c": "submitted", "pending": "research"}
    assert "duplicate" in db.get(Work, "a").reason


def test_weekly_requires_factual_change_and_matches_venue_without_doi():
    url = "https://github.com/org/repo"
    before = {
        "resources": [dict(id="code", url=url)],
        "publications": [dict(type="preprint", openreview="abc")],
    }
    changes = {
        "conference": [{"venue": "NeurIPS", "year": 2024, "source": ""}],
        "activity": [{"url": url, "changes": {}}],
    }
    source = {"changes": changes}
    assert updates.classify_updates(source, before, before) == {
        "applied": [],
        "unresolved": [{"venue": "NeurIPS", "year": 2024, "source": ""}],
    }
    draft = dict(before, publications=[dict(type="conference", venue="NeurIPS", year=2024, openreview="abc")])
    assert updates.classify_updates(source, before, draft) == {
        "applied": [{"venue": "NeurIPS", "year": 2024, "source": ""}],
        "unresolved": [],
    }
    draft["components"] = [dict(id="model", resource="code", release={"released": True})]
    assert (
        updates.classify_updates(source, before, draft)["applied"]
        == changes["conference"] + changes["activity"]
    )


def test_noise_only_history_is_retired_before_model_call(db, config, monkeypatch):
    paper = {"id": "work"}
    source = {"paper": "work", "changes": {"https://example.org": ["https://github.com/features/actions"]}}
    enqueue(db, "noise", source, "research")
    db.get(Work, "noise").result = {}
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    maintain.prepare(db, config, {"papers": [paper]}, {}, task="weekly")
    row = db.scalar(select(Work))
    assert row.stage == "rejected" and row.result == {} and row.source == source


def test_weekly_checks_all_resources_and_compares_initial_links():
    urls = [f"https://example.org/project/{i}" for i in range(9)]
    known = "https://github.com/org/known"
    new = "https://huggingface.co/org/new"
    paper = dict(
        id="work",
        title="Work",
        resources=[
            *(dict(kind="project", url=url) for url in urls),
            dict(kind="code", url=known),
        ],
    )
    tools = Mock()
    tools.search_publications.return_value = json.dumps(dict(status="ok", text="[]"))

    def fetch(url):
        text = f"{known} {new}" if url == urls[-1] else ""
        return json.dumps(dict(status="ok", text=text))

    tools.fetch_url.side_effect = fetch
    _, baseline, changes, failed = updates.inspect_paper((paper, {}, lambda: tools))
    assert not failed
    assert changes == {urls[-1]: [new]}
    assert set(baseline) == set(urls)
    _, _, changes, failed = updates.inspect_paper((paper, baseline, lambda: tools))
    assert not changes and not failed


def test_weekly_incomplete_reads_remain_due_and_preserve_baseline(db):
    url = "https://example.org/project"
    paper = dict(id="work", title="Work", resources=[dict(kind="project", url=url)])
    tools = Mock()
    tools.search_publications.return_value = json.dumps(dict(status="ok", text="[]"))
    tools.fetch_url.return_value = json.dumps(
        dict(status="ok", text="https://github.com/org/new", limited=True)
    )
    with checkpoint(db):
        sync.save(db, "links:work", {url: ["https://github.com/org/old"]})
    report = updates.updates(db, [paper], 1, lambda: tools)
    assert report["inconclusive_sources"] == 1 and report["queued"] == 0
    assert state(db, "checked:work") is None
    assert state(db, "links:work") == {url: ["https://github.com/org/old"]}
    tools.fetch_url.return_value = json.dumps(dict(status="ok", text=""))
    tools.search_publications.return_value = json.dumps(dict(status="ok", text="[]", limited=True))
    assert updates.updates(db, [paper], 1, lambda: tools)["inconclusive_sources"] == 1
    assert state(db, "checked:work") is None


def test_news_source_validates_dates_events_and_all_badge_kinds():
    from typing import get_args

    from cwm.publishing.news import LinkKind
    from cwm.publishing.render import NEWS_LINK_LABELS, news_links

    assert set(get_args(LinkKind)) == NEWS_LINK_LABELS.keys()
    entry = {
        "date": "2026-12-20",
        "body": "New code",
        "links": [{"kind": "paper", "url": "https://example.org"}],
        "event": {"id": "code-release", "paper": "example", "type": "code_released"},
    }
    assert validate_news({"news": [entry]}, [{"id": "example", "added": entry["date"]}]) == [entry]
    assert news_links(entry, "https://example.org/") == "[Paper](https://example.org)"
    for invalid in (
        {"news": [{**entry, "date": "2026-02-30"}]},
        {"news": [{**entry, "body": ""}]},
        {"news": [{**entry, "body": "We released [Example](paper:missing)."}]},
        {"news": [entry, entry]},
        {"news": [{**entry, "event": {**entry["event"], "paper": "missing"}}]},
    ):
        with pytest.raises(ValueError):
            validate_news(invalid, [{"id": "example", "added": entry["date"]}])


def test_release_links_ignore_site_navigation_and_fragments():
    text = """https://github.com/team https://github.com/team/project#leaderboard
    https://github.com/team/project/ https://huggingface.co/ https://huggingface.co/blog
    https://huggingface.co/docs/hub https://huggingface.co/papers/2612.11686
    https://huggingface.co/datasets/team/data#readme https://github.com/team/project/issues/9"""
    assert updates.release_links(text) == [
        "https://github.com/team/project",
        "https://huggingface.co/datasets/team/data",
    ]


def test_screen_prioritizes_recent_publications(db, config):
    with checkpoint(db):
        for key in ("2026-01-01", "2026-12-01"):
            enqueue(db, key, {"published": key}, "initial")
    api = Mock()
    api.side_effect = lambda **kw: response([{"id": "2026-12-01", "decision": "relevant"}])
    screen.screen(db, api, config, 1)
    assert dict(db.execute(select(Work.id, Work.stage)).all()) == {
        "2026-01-01": "initial",
        "2026-12-01": "research",
    }


def test_daily_continues_after_manual_and_ignores_weekly_ready(db, config, monkeypatch):
    monkeypatch.setattr("cwm.agents.llm.api_key", lambda: "offline")
    monkeypatch.setattr("cwm.agents.llm.get_model", object)
    monkeypatch.setattr(proposals, "bibliography", lambda aid, _: {"id": aid})

    def investigate(base, *args, **kwargs):
        result = proposals.FactCheckResult[proposals.PaperFacts](facts={}, uncertainties=["uncertain"])
        return result, {**base, "title": "New paper"} if base["id"] != "a" else None

    monkeypatch.setattr(proposals, "fact_check", investigate)
    with checkpoint(db):
        enqueue(db, "weekly", {"paper": "old"}, "ready")
        for key in "abcdefg":
            enqueue(db, key, {"arxiv": key}, "research")
    result = maintain.prepare(db, config, {"papers": []}, {}, task="daily")
    assert result == {"attempted": 7, "prepared": 6}
    assert maintain.backlog(db, "daily") == {"manual": 1, "ready": 6}
    assert maintain.backlog(db, "weekly") == {"ready": 1}
    created = []

    def send(repo, draft, *args, **kwargs):
        if draft["id"] == "d" and "d" not in created:
            created.append("d")
            raise OSError("interruption")
        created.append(draft["id"])
        return "https://example.org/pr/" + draft["id"], True

    monkeypatch.setattr(submit, "submit_paper", send)
    with pytest.raises(OSError):
        maintain.submit_ready(db, {"papers": []}, {}, "org/repo", task="daily")
    assert maintain.backlog(db, "daily") == {"manual": 1, "ready": 4}
    assert maintain.submit_ready(db, {"papers": []}, {}, "org/repo", task="daily") == 4
    assert created == list("bcddefg")
    assert maintain.backlog(db, "weekly") == {"ready": 1}
    assert db.scalar(select(func.count(Work.pr.distinct()))) == 6


@pytest.mark.parametrize("stage", ["waiting", "ready", "manual", "submitted", "research"])
def test_weekly_signals_survive_baseline_advance(db, stage):
    first = {"paper": "work", "changes": {"publication": ["https://doi.org/10.1234/first"]}}
    second = {"paper": "work", "changes": {"project": ["https://github.com/org/project"]}}
    with checkpoint(db):
        enqueue(db, "sources:work", first, stage)
        item = db.get(Work, "sources:work")
        item.result, item.pr = {}, "saved"
        db.flush()
        original = db.execute(select(Work.__table__)).one()
        assert enqueue(db, "sources:work", second, "research")
        assert not enqueue(db, "sources:work", second, "research")
        assert not enqueue(db, "sources:work", first, "research")
    assert db.execute(select(Work.__table__).where(Work.id == "sources:work")).one() == original
    assert db.scalar(select(func.count()).select_from(Work)) == 2


def test_weekly_detected_doi_requires_a_matching_update(db, monkeypatch):
    doi = "10.1109/cvpr52733.2024.01536"
    url = "https://doi.org/" + doi
    source = {"paper": "holodeck", "changes": {"publication": [url]}}
    before = {"id": "holodeck", "publications": [{"type": "conference", "venue": "CVPR 2024"}]}
    draft = {**before, "contributions": ["New experiment"]}
    result = {"draft": draft, "source_digest": maintain.digest(before), "evidence": [], "uncertainties": []}
    send = Mock(return_value=("https://example.org/pr/3", True))
    monkeypatch.setattr(submit, "submit_paper", send)
    with checkpoint(db):
        enqueue(db, "sources:holodeck", source, "ready")
        db.get(Work, "sources:holodeck").move("ready", result=result)
    args = (db, {"papers": [before]}, {}, "org/repo")
    assert maintain.submit_ready(*args, task="weekly") == 0
    send.assert_not_called()
    assert maintain.backlog(db, "weekly") == {"manual": 1}
    # Simulate an existing checkpoint where an unrelated PR was already opened.
    with checkpoint(db):
        db.get(Work, "sources:holodeck").move("submitted", result=result)
    db.connection().exec_driver_sql("DROP TABLE alembic_version")
    db.connection().exec_driver_sql("PRAGMA user_version=1")
    db.commit()
    from cwm.maintenance.migration import migrate

    for _ in range(2):
        migrate(db.get_bind())
    assert maintain.backlog(db, "weekly") == {"manual": 1}
    draft["publications"] = [dict(before["publications"][0], doi=doi)]
    with checkpoint(db):
        db.get(Work, "followup:sources:holodeck").move("ready", result=result)
    assert maintain.submit_ready(*args, task="weekly") == 1
    notes = send.call_args.args[4]
    assert url in notes and "Applied" in notes and "Unresolved" not in notes


@pytest.mark.parametrize("result", [{}, [], None])
def test_queue_preserves_empty_results(db, result):
    row = seed(db)
    row.move("ready", result=result)
    stored = db.scalar(select(Work))
    assert stored.result == result
    assert not maintain.open_pr(db, stored, {}, {}, "owner/library")


@pytest.mark.parametrize("task", ["daily", "weekly"])
def test_process_requires_key_before_writing(tmp_path, monkeypatch, task):
    monkeypatch.setattr(maintain.llm, "api_key", lambda: None)
    with pytest.raises(maintain.CwmError, match="LLM_API_KEY"):
        maintain.run("process", task=task, state_dir=tmp_path / "unused")
    assert not (tmp_path / "unused").exists()


def test_provider_rejection_stops_before_next_batch(tmp_path, monkeypatch):
    monkeypatch.setattr(maintain.llm, "api_key", lambda: "mock")
    monkeypatch.setattr("cwm.maintenance.queue.MAX_WORKERS", 1)

    monkeypatch.setattr(maintain, "load_catalog", lambda: ({"papers": []}, {}))
    monkeypatch.setattr(maintain, "validate_catalog", lambda *_: [])
    api = Mock()
    api.side_effect = maintain.llm.ProviderError("HTTP 429")
    monkeypatch.setattr(maintain.llm, "classify", api)
    policy = maintenance_config(batch_size=1)
    monkeypatch.setattr(automation, "settings", lambda: policy)
    path = tmp_path / "maintenance.sqlite3"
    with connect(path) as conn:
        with conn.begin():
            for key in "ab":
                enqueue(conn, key, {"title": key}, "initial")
        with pytest.raises(ValueError, match="HTTP 429") as stopped:
            maintain.run("process", task="daily", state_dir=tmp_path)
        assert "sensitive" not in str(stopped.value)
        api.assert_called_once()
        assert maintain.backlog(conn, "daily") == {"waiting": 1, "initial": 1}


def test_weekly_dry_run(tmp_path, monkeypatch, capsys):
    maintain.run("weekly", dry_run=True, state_dir=tmp_path / "unused")
    report = json.loads(capsys.readouterr().out)
    assert "initial_papers" not in report and report["queued_research"] == 0
    assert not (tmp_path / "unused").exists()


def test_daily_harvest_routes_revisions_to_weekly(db, config):
    row = sync.raw_page(RAW)[0][0]
    paper = {
        "id": "test",
        "title": row["title"],
        "publications": [{"type": "preprint", "arxiv": row["arxiv"]}],
    }
    config = maintenance_config(categories=["cs.RO"])
    sync.sync(db, [paper], config, reader=lambda *_: [dict(row, version=2), dict(row, version=3)])
    assert maintain.backlog(db, "daily") == {}
    assert maintain.backlog(db, "weekly") == {"research": 2}
    assert updates.classify_updates(dict(row, version=2), paper, paper)["unresolved"] == [
        "arXiv:2610.99999v2"
    ]


def test_process_ready_backlog_without_model(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(maintain.llm, "api_key", lambda: None)
    monkeypatch.setattr(maintain, "load_catalog", lambda: ({"papers": []}, {}))
    monkeypatch.setattr(maintain, "validate_catalog", lambda *_: [])
    monkeypatch.setattr(maintain.llm, "classify", lambda: pytest.fail("No screening with a ready proposal"))
    with connect(tmp_path / "maintenance.sqlite3") as conn, conn.begin():
        enqueue(conn, "paper", {"title": "New"}, "ready")
    maintain.run("process", task="daily", state_dir=tmp_path)
    result = json.loads(capsys.readouterr().out)
    assert result["resume"] == "Submit the prepared batch"


def test_failed_response_halts_screening(db, config, monkeypatch):
    monkeypatch.setattr("cwm.maintenance.queue.MAX_WORKERS", 1)
    config = maintenance_config(batch_size=1)
    with checkpoint(db):
        for key in "ab":
            enqueue(db, key, {"title": key}, "initial")
    api = Mock()
    api.side_effect = maintain.llm.ProviderError("Provider rejected screening")
    with pytest.raises(RuntimeError, match="Provider rejected"):
        screen.screen(db, api, config, 2)
    api.assert_called_once()
    assert maintain.backlog(db, "daily") == {"waiting": 1, "initial": 1}


def test_arxiv_comments_do_not_requeue_old_checkpoint(db):
    row = sync.raw_page(RAW)[0][0]
    row.pop("comments")
    enqueue(db, row["arxiv"], row, "rejected")
    assert not enqueue(db, row["arxiv"], dict(row, comments="Accepted at ICLR"), "initial")
    assert db.scalar(select(Work.stage)) == "rejected"


def test_metadata_only_revision_prepares_once_without_calling_model(db, config, catalog_data, monkeypatch):
    catalog, vocab = catalog_data
    paper = next(p for p in catalog["papers"] if p["id"] == "object-anchor")
    pub = next(p for p in paper["publications"] if p.get("arxiv"))
    source = dict(
        paper=paper["id"],
        arxiv=pub["arxiv"],
        title=paper["title"],
        abstract=paper["abstract"],
        published=paper["published"],
        updated="2026-12-20",
        version=12,
    )
    key = "revision:" + pub["arxiv"]
    enqueue(db, key, source, "research")
    db.get(Work, key).received = "2026-12-21"
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    assert maintain.prepare(db, config, catalog, vocab, task="weekly")["prepared"] == 1
    row = db.get(Work, key)
    result = row.result
    assert row.stage == "ready" and result["source_digest"] == maintain.digest(paper)
    assert result["leads"] == {"applied": ["arXiv:" + pub["arxiv"] + "v12"], "unresolved": []}
    assert maintain.prepare(db, config, catalog, vocab, task="weekly")["attempted"] == 0


def test_daily_only_researches_latest_queued_version(db, config, monkeypatch):
    aid = "2401.00001"
    for version in (1, 2, 3):
        enqueue(db, aid, {"arxiv": aid, "version": version}, "waiting" if version == 1 else "research")
    enqueue(db, "revision:" + aid, {"arxiv": aid, "paper": "old", "version": 2}, "research")
    monkeypatch.setenv("LLM_API_KEY", "offline")
    monkeypatch.setattr("cwm.agents.llm.get_model", object)
    monkeypatch.setattr(proposals, "bibliography", lambda *_: {"id": "new"})
    response = proposals.FactCheckResult[proposals.PaperFacts](facts={})
    check = Mock(return_value=(response, {"id": "new", "title": "New"}))
    monkeypatch.setattr(proposals, "fact_check", check)
    for n in (1, 0):
        assert maintain.prepare(db, config, {"papers": []}, {}, task="daily") == {
            "attempted": n,
            "prepared": n,
        }
    check.assert_called_once()
    assert check.call_args.kwargs["discovery"] is True
    assert dict(
        db.execute(
            select(Work.source["version"].as_integer(), Work.stage).where(maintain.task_filter("daily"))
        ).all()
    ) == {1: "waiting", 2: "rejected", 3: "ready"}
    assert maintain.backlog(db, "weekly") == {"research": 1}


def test_edition_retry_leaves_successful_resource_checks_alone(db, monkeypatch):
    paper = dict(id="work", title="Work")
    tools = Mock()
    tools.search_publications.return_value = json.dumps(dict(status="ok", text="[]"))
    lead = dict(venue="NeurIPS", year=2024, source="")
    discover = Mock(side_effect=[({}, 1), ({"work": [lead]}, 0)])
    monkeypatch.setattr(updates.conferences, "discover", discover)

    def run():
        return updates.updates(db, [paper], 1, lambda: tools)

    assert run()["inconclusive_sources"] == 1
    assert run()["queued"] == 1
    assert run()["queued"] == 0
    assert discover.call_count == 2
    tools.search_publications.assert_called_once()
    assert state(db, "links:work")["conference"] == [lead]


def test_conference_disposition_preserves_identifier():
    lead = dict(venue="NeurIPS", year=2024, source="https://openreview.net/forum?id=abc")
    source = {"changes": {"conference": [lead]}}

    def check(**pub):
        return updates.classify_updates(
            source, {}, {"publications": [dict(type="conference", venue="NeurIPS", year=2024, **pub)]}
        )

    assert check(openreview="def")["unresolved"] == [lead]
    assert check(openreview="abc")["applied"] == [lead]
    assert check(source="https://proceedings.neurips.cc/paper/123")["applied"] == [lead]


def test_workshop_does_not_resolve_main_conference():
    preprint = dict(type="preprint", arxiv="2401.00001", version="v2")
    before = {"publications": [preprint, dict(type="workshop", venue="NeurIPS", year=2024)]}
    source = dict(arxiv=preprint["arxiv"], version=2, journal="NeurIPS 2024")
    assert updates.classify_updates(source, before, before)["unresolved"] == ["NeurIPS 2024"]
    after = {"publications": [*before["publications"], dict(type="conference", venue="NeurIPS", year=2024)]}
    assert updates.classify_updates(source, before, after)["applied"] == ["NeurIPS 2024"]


@pytest.mark.parametrize("task", ["daily", "weekly"])
def test_local_research_requires_key_before_collection(tmp_path, monkeypatch, task):
    dest = tmp_path / "state"
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    with pytest.raises(ValueError, match="LLM_API_KEY"):
        maintain.run(task, state_dir=dest)
    assert not dest.exists()


@pytest.mark.parametrize("task", ["daily", "weekly"])
def test_local_maintenance_researches_by_default(tmp_path, monkeypatch, task):
    monkeypatch.setenv("LLM_API_KEY", "offline")
    monkeypatch.setattr(maintain, "load_catalog", lambda: ({"papers": []}, {}))
    monkeypatch.setattr(maintain, "validate_catalog", lambda *_: [])
    monkeypatch.setattr(maintain, "sync", lambda *_: {})
    votes = Mock(return_value={"2610.99999": 7})
    monkeypatch.setattr(maintain, "daily_upvotes", votes)
    monkeypatch.setattr(maintain, "updates", lambda *_: {})
    screen = Mock(return_value={})
    prepare = Mock(return_value={})
    monkeypatch.setattr(maintain, "screen", screen)
    monkeypatch.setattr(maintain, "prepare", prepare)
    maintain.run(task, state_dir=tmp_path)
    assert votes.call_count == int(task == "daily")
    assert screen.call_count == int(task == "daily")
    assert prepare.call_args.kwargs["task"] == task


def test_legacy_uncertain_is_deferred_until_explicit_rescreen(tmp_path, config):
    path = tmp_path / "legacy.sqlite"
    with connect(path) as db:
        row = seed(db, "research")
        with checkpoint(db):
            row.move("research", "uncertain")
            db.flush()
            db.connection().exec_driver_sql("ALTER TABLE work DROP COLUMN resume_stage")
            db.connection().exec_driver_sql("DROP TABLE alembic_version")
            db.connection().exec_driver_sql("PRAGMA user_version=0")
    with connect(path) as db:
        assert maintain.prepare(db, config, {"papers": []}, {}, task="daily")["attempted"] == 0
        assert maintain.backlog(db, "daily") == {"deferred": 1}
        maintain.recover(db)
        assert maintain.backlog(db, "daily") == {"deferred": 1}
        maintain.recover(db, row.id)
        assert maintain.backlog(db, "daily") == {"initial": 1}


def test_exclusion_survives_optional_uncertainties():
    result = proposals.FactCheckResult[proposals.PaperFacts](
        facts={}, out_of_scope=True, uncertainties=["No later publication found"]
    )
    assert maintain.research_result(result, None, None, {})[0] == "rejected"
    result.out_of_scope = False
    result.uncertainties = ["Scope unclear"]
    assert maintain.research_result(result, None, None, {})[0] == "manual"


def test_daily_rank_includes_old_relevant_and_ignores_received(db, config):
    from cwm.maintenance.queue import save

    # Existing checkpoint candidate, with more votes than any core paper.
    enqueue(db, "old", {"arxiv": "2610.10000", "published": "2026-10-01"}, "research", "relevant")
    for i, (key, day) in enumerate(zip("abcde", [1, 2, 2, 3, 4], strict=True), 1):
        enqueue(db, key, {"arxiv": f"2610.1000{i}", "published": f"2026-10-0{day}"}, "initial")
    api = Mock()
    api.side_effect = lambda **kw: response(
        [{"id": k, "decision": "core" if k in "abcd" else "relevant"} for k in "abcde"]
    )
    assert screen.screen(db, api, config, 24) == 5
    db.get(Work, "c").received = "2027-01-01"

    def order():
        return [row.id for row in maintain.research_queue(db, "daily", today=date(2026, 10, 7))]

    assert order() == list("dbcae") + ["old"]
    save(db, "hf_upvotes", {"2610.10000": 500, "2610.10001": 7, "2610.10002": 1, "2610.10003": 1})
    assert order() == list("abcd") + ["old", "e"]
    db.get(Work, "a").move("ready", result={"draft": {"id": "a"}})
    save(db, "hf_upvotes", {"2610.10001": 999})
    assert order() == list("dbce") + ["old"]
    assert not enqueue(db, "a", {"arxiv": "2610.10001", "published": "2026-10-01"}, "initial")
    assert screen.screen(db, api, config, 24) == 0
    assert api.call_count == 2


def test_daily_upvotes_batch_and_failure(monkeypatch):
    def download(url, limit):
        if "2026-12-22" in url:
            raise OSError("offline")
        items = [
            {"paper": {"id": "2612.12345v2", "upvotes": 7 if "2026-12-24" in url else 2}},
            {"paper": {"id": "bad", "upvotes": 99}},
            {"paper": {"id": "2612.12346", "upvotes": False}},
            {},
        ]
        return url, json.dumps(items).encode(), "application/json", False, False

    fetch = Mock(side_effect=download)
    monkeypatch.setattr(sync, "download", fetch)
    assert sync.daily_upvotes(date(2026, 12, 24)) == {"2612.12345": 7}
    assert fetch.call_count == 3
    assert sync.daily_upvotes(date(2026, 12, 22)) == {}
    assert fetch.call_count == 4


def test_daily_priority_uses_seven_first_public_days_and_fills_from_history(db, config, monkeypatch):
    from cwm.maintenance import queue

    today = date(2026, 12, 24)
    for key, tier, day, votes in [
        ("old-relevant", "relevant", 17, 900),
        ("new-relevant", "relevant", 24, 800),
        ("old-core", "core", 17, 700),
        ("new-core", "core", 18, 0),
    ]:
        enqueue(
            db, key, {"arxiv": key, "published": f"2026-12-{day}", "updated": "2026-12-24"}, "research", tier
        )
        queue.save(db, "hf_upvotes", {**state(db, "hf_upvotes", {}), key: votes})
    expected = ["new-core", "old-core", "new-relevant", "old-relevant"]
    assert [r.id for r in maintain.research_queue(db, "daily", today=today)] == expected
    # With no recent work left, every older candidate can consume the remaining allowance.
    for key in ("new-core", "new-relevant"):
        db.get(Work, key).move("ready")
    monkeypatch.setattr(queue, "MAX_WORKERS", 1)
    monkeypatch.setattr("cwm.agents.llm.api_key", lambda: "offline")
    monkeypatch.setattr("cwm.agents.llm.get_model", object)
    monkeypatch.setattr(proposals, "bibliography", lambda aid, _: {"id": aid})
    called = []

    def research(base, *args, **kwargs):
        called.append(base["id"])
        return proposals.FactCheckResult[proposals.PaperFacts](facts={}), None

    monkeypatch.setattr(proposals, "fact_check", research)
    maintain.prepare(db, config, {"papers": []}, {}, task="daily")
    assert called == ["old-core", "old-relevant"]


def test_lock_precedes_checkpoint_open(tmp_path, monkeypatch):
    import fcntl

    opener = Mock(side_effect=AssertionError("Opened the database before locking"))
    monkeypatch.setattr(maintain, "connect", opener)
    with (tmp_path / "run.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with pytest.raises(BlockingIOError):
            maintain.run("initialize", state_dir=tmp_path)
    opener.assert_not_called()


def test_migration_failure_closes_connection(monkeypatch):
    from cwm.maintenance import db as database

    connections = []

    def fail(connection):
        connections.append(connection)
        raise ValueError("migration failed")

    monkeypatch.setattr(database, "migrate", fail)
    with pytest.raises(ValueError, match="migration failed"), connect(":memory:"):
        pytest.fail("Unexpected successful migration")
    assert connections[0].closed


def test_proposal_markdown():
    from cwm.maintenance.proposal_notes import proposal_notes

    paper = {"published": "2026-12-07", "publications": [{"arxiv": "2612.11498", "version": "v1"}]}
    draft = dict(paper, publications=[dict(paper["publications"][0], updated="2026-12-07")])
    result = {"evidence": ["https://arxiv.org/abs/2612.11498v1 — v1 dated 2026-12-07"], "uncertainties": []}
    leads = {"applied": ["arXiv:2612.11498v1"], "unresolved": []}
    text = proposal_notes(paper, draft, result, leads)
    assert "Added the missing update date (2026-12-07)" in text
    assert "2026-12-07 (unchanged)" in text
    assert "[arXiv 2612.11498v1]" in text
    assert "Unresolved" not in text and "[]" not in text
    leads["unresolved"].append("unverified")
    result["uncertainties"].append("@here\n# [click](javascript:test) <script>")
    text = proposal_notes(paper, draft, result, leads)
    assert "### Unresolved" in text and "- unverified" in text
    assert "@here" not in text and "<script>" not in text and "](javascript" not in text
