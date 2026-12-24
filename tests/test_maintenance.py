"""Offline contracts for incremental discovery, billing, approval and feeds."""

import json
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import Mock
from xml.etree import ElementTree as ET

import pytest

from cwm import automation
from cwm.catalog.core import load_catalog
from cwm.intake import proposals, submit
from cwm.maintenance import maintain, screen, sync, updates
from cwm.maintenance.queue import connect, enqueue, move, state
from cwm.publishing.feeds import feeds

RAW = b"""<OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/"><ListRecords>
<record><header/><metadata><arXivRaw xmlns="http://arxiv.org/OAI/arXivRaw/">
<id>2610.99999</id><version version="v1"><date>Sun, 11 Oct 2026 15:05:12 GMT</date></version>
<title>Test world</title><categories>cs.RO cs.CV</categories><abstract>Observation.</abstract>
</arXivRaw></metadata></record><resumptionToken>next</resumptionToken></ListRecords></OAI-PMH>"""


@pytest.fixture(autouse=True)
def offline_sources(monkeypatch):
    monkeypatch.setattr(updates.editions, "discover", lambda *_: ({}, 0))
    monkeypatch.setattr(updates, "inspect_activity", lambda *_: ({}, [], 0))


@pytest.fixture
def db():
    conn = connect(":memory:")
    yield conn
    conn.close()


@pytest.fixture
def config():
    return deepcopy(automation.settings()["maintenance"])


def seed(db, stage="initial"):
    row = sync.raw_page(RAW)[0][0]
    with db:
        enqueue(db, row["arxiv"], row, stage)
    return db.execute("SELECT * FROM work").fetchone()


def response(text_format, items):
    usage = Mock()
    usage.model_dump.return_value = {"input_tokens": 200, "output_tokens": 10}
    return SimpleNamespace(status="completed", usage=usage, output_parsed=text_format(items=items))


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

    config = {"categories": ["cs.CV", "cs.RO"], "lookback_days": 2}
    report = sync.sync(db, [], config, reader=partial)
    assert report["cs.RO"]["error"] and state(db, "through:cs.RO") is None
    with db:
        move(db, row["arxiv"], "rejected")
    sync.sync(db, [], config, reader=lambda *_: [row])
    assert db.execute("SELECT stage FROM work").fetchall()[0][0] == "rejected"
    sync.sync(db, [], config, reader=lambda *_: [dict(row, version=2), row])
    assert db.execute("SELECT count(*) FROM work WHERE stage='initial'").fetchone()[0] == 1
    with pytest.raises(ValueError):
        sync.raw_page(RAW.replace(b"11 Oct 2026", b"impossible"))
    with pytest.raises(ValueError):
        sync.raw_page(b'<x><error code="badResumptionToken"/></x>')


@pytest.mark.parametrize("values", [[], ["wrong"], ["2610.99999"] * 2])
def test_invalid_response_never_rejects(db, config, values):
    seed(db)
    api = Mock()
    api.responses.parse.side_effect = lambda **kw: response(
        kw["text_format"], [{"id": k, "decision": "unrelated"} for k in values]
    )
    screen.screen(db, api, config, 1)
    assert db.execute("SELECT stage FROM work").fetchone()[0] == "retry"
    maintain.recover(db)
    assert db.execute("SELECT stage FROM work").fetchone()[0] == "initial"


def test_single_pass_recall_and_dedup(db, config):
    row = seed(db)
    api = Mock()

    def respond(**body):
        assert "tools" not in body
        assert set(json.loads(body["input"])[0]) == {"id", "title", "categories", "abstract"}
        item = {"id": row["id"], "decision": "uncertain"}
        return response(body["text_format"], [item])

    api.responses.parse.side_effect = respond
    screen.screen(db, api, config, 1)
    screen.screen(db, api, config, 1)
    assert api.responses.parse.call_count == 1
    assert db.execute("SELECT stage FROM work").fetchone()[0] == "research"
    assert screen.usage(db)[0]["spent"] > 0


def test_legacy_waiting_and_usage(tmp_path, config):
    import sqlite3

    path = tmp_path / "legacy.db"
    old = sqlite3.connect(path)
    old.executescript("""
        CREATE TABLE calls(id INTEGER PRIMARY KEY, cycle TEXT, stage TEXT, model TEXT,
           prices TEXT, targets TEXT, reserved REAL, cost REAL, tokens TEXT, stamp TEXT);
        INSERT INTO calls(stage,model,cost,tokens) VALUES ('research','old',0.03,'[15,4]');
        INSERT INTO calls(stage,model,reserved) VALUES ('research','old',0.12);
    """)
    old.close()
    db = connect(path)
    with db:
        enqueue(db, "legacy", {"paper": "work"}, "waiting", "research")
        screen.record_usage(db, config, "initial", SimpleNamespace(input_tokens=5, output_tokens=2))
    assert sum(r["input_tokens"] for r in screen.usage(db)) == 20
    assert maintain.backlog(db, "weekly") == {"waiting": 1}
    maintain.recover(db)
    assert maintain.backlog(db, "weekly") == {"research": 1}
    db.close()


def test_update_signal_and_failure(db):
    paper = {
        "id": "paper",
        "title": "Title",
        "resources": [{"kind": "project", "url": "https://example.org"}],
    }
    tools = Mock()
    tools.search_publications.return_value = json.dumps({"status": "ok", "text": "[]"})

    def run(text):
        with db:
            db.execute("DELETE FROM state WHERE key LIKE 'checked:%'")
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
    with db:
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
        maintain.prepare(db, config, catalog, vocab, 1)
    assert not db.execute("SELECT 1 FROM calls").fetchone()
    monkeypatch.setenv("LLM_API_KEY", "offline")
    monkeypatch.setattr("cwm.agents.llm.get_model", object)
    monkeypatch.setattr("cwm.agents.llm.research", check)
    maintain.prepare(db, config, catalog, vocab, 1)
    row = db.execute("SELECT * FROM work").fetchone()
    assert row["stage"] == "ready", row["reason"]
    draft = json.loads(row["result"])["draft"]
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
    monkeypatch.setattr(submit, "GitHub", Mock(return_value=client))
    monkeypatch.setattr(submit.subprocess, "check_output", Mock(side_effect=["abc", b""]))
    maintain.open_pr(db, row, catalog, vocab, "test/example")
    if conflict:
        assert not output.exists()
        client.post.assert_not_called()
        assert db.execute("SELECT stage FROM work").fetchone()[0] == "manual"
        return
    assert not output.exists()
    assert (
        not client.post.call_args.args[1]["draft"]
        and db.execute("SELECT stage FROM work").fetchone()[0] == "submitted"
    )


def test_dry_run_no_io(tmp_path, monkeypatch, capsys):
    dest = tmp_path / "state"
    monkeypatch.setenv("CWM_RUNTIME", str(dest))
    maintain.run("daily", limit=500, dry_run=True)
    report = json.loads(capsys.readouterr().out)
    assert report["initial_papers"] == 500
    # The per-paper estimate alone excludes the repeated instructions and schema.
    assert report["estimated_initial_usd"] > 0.0225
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
        "news": [event, {"title": "Maintenance"}],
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
        feeds({**view, "news": [event, event]})
    with pytest.raises(ValueError):
        feeds({**view, "papers": []})


def test_feed_links(built_site):
    home = (built_site / "index.html").read_text()
    assert 'type="application/rss+xml"' in home and 'type="application/feed+json"' in home
    assert len(json.loads((built_site / "feed.json").read_text())["items"]) == 100
    assert json.loads((built_site / "index.json").read_text())["feeds"]["json"] == "feed.json"


def test_catchup_resumes_after_last_complete_window(db):
    config = {"categories": ["cs.CV"], "lookback_days": 28}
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
    with db:
        db.execute("DELETE FROM state WHERE key LIKE 'checked:%'")
    tools.search_publications.return_value = json.dumps(dict(status="unavailable"))
    assert updates.updates(db, papers, 1, lambda: tools)["inconclusive_sources"] == 1
    assert updates.updates(db, papers, 1, lambda: tools)["checked"] == 1


@pytest.mark.parametrize(
    "section,field,value",
    [
        ("review", "enabled", "true"),
        ("review", "max_papers", True),
        ("review", "hourly_limit", 0),
        ("maintenance", "batch_size", 1000),
        ("maintenance", "daily_limit", 0),
        ("maintenance", "daily_limit", 1501),
        ("maintenance", "enabled", "true"),
        ("maintenance", "categories", []),
        ("maintenance", "unknown", 42),
    ],
)
def test_strict_policy(section, field, value):
    policy = automation.read("automation")
    policy[section][field] = value
    with pytest.raises(ValueError):
        automation.Policy.model_validate(policy)


def test_invalid_prices_aliases_and_endpoint():
    agents = automation.read("agents")
    for url in ["http://example.org", "https://user:password@example.org", "https://example.org/?token=bad"]:
        with pytest.raises(ValueError):
            automation.Agents.model_validate(dict(agents, base_url=url))
    with pytest.raises(ValueError):
        automation.Agents.model_validate(dict(agents, tasks=dict(agents["tasks"], review="absent")))
    with pytest.raises(ValueError):
        automation.Model(name="model", input=float("inf"), output=1)


def test_weekly_merges_sources_without_scraping_platform_navigation(db, monkeypatch):
    url = "https://github.com/example/repo"
    paper = dict(id="work", title="Work", resources=[dict(kind="code", url=url)])
    tools = Mock()
    tools.search_publications.return_value = json.dumps({"status": "ok", "text": "[]"})
    lead = url + " sha: old → new"
    monkeypatch.setattr(updates, "inspect_activity", lambda *_: ({}, [lead], 0))
    monkeypatch.setattr(updates.editions, "discover", lambda *_: ({"work": ["NeurIPS 2024"]}, 0))
    assert updates.updates(db, [paper], 1, lambda: tools)["queued"] == 1
    tools.fetch_url.assert_not_called()
    source = json.loads(db.execute("select source from work").fetchone()[0])
    assert source["changes"] == {"conference": ["NeurIPS 2024"], "activity": [lead]}


def test_stale_identifier_does_not_block_the_next_ready_proposal(db, config, monkeypatch):
    catalog, vocab = load_catalog()
    work = next(p for p in catalog["papers"] if p["id"] == "worldrender")
    for key in ("a", "b", "c"):
        enqueue(db, key, {"title": key}, "ready")
        move(
            db,
            key,
            "ready",
            result=dict(draft=dict(work, id=key), source_digest=None, evidence=[], uncertainties=[]),
        )
    enqueue(db, "pending", {"paper": "worldrender"}, "research")
    real_submit = submit.submit_paper

    def send(repo, draft, *args, **kw):
        if draft["id"] == "a":
            return real_submit(repo, draft, *args, **kw)
        return "https://example.org/pr", True

    monkeypatch.setattr(submit, "submit_paper", send)
    assert maintain.submit_ready(db, catalog, vocab, "offline/test", task="daily") == 2
    stages = dict(db.execute("SELECT id,stage FROM work"))
    assert stages == {"a": "manual", "b": "submitted", "c": "submitted", "pending": "research"}
    assert "duplicate" in db.execute("SELECT reason FROM work WHERE id='a'").fetchone()[0]


def test_weekly_requires_factual_change_and_matches_venue_without_doi():
    url = "https://github.com/org/repo"
    before = {
        "resources": [dict(id="code", url=url)],
        "publications": [dict(type="preprint", openreview="abc")],
    }
    changes = {"conference": ["NeurIPS 2024"], "activity": [url + " sha: old → new"]}
    source = {"changes": changes}
    assert updates.lead_disposition(source, before, before) == {"applied": [], "unresolved": ["NeurIPS 2024"]}
    draft = dict(before, publications=[dict(type="conference", venue="NeurIPS", year=2024, openreview="abc")])
    assert updates.lead_disposition(source, before, draft) == {"applied": ["NeurIPS 2024"], "unresolved": []}
    draft["components"] = [dict(id="model", resource="code", release={"released": True})]
    assert (
        updates.lead_disposition(source, before, draft)["applied"]
        == changes["conference"] + changes["activity"]
    )


def test_noise_only_history_is_retired_before_model_call(db, config, monkeypatch):
    paper = {"id": "work"}
    source = {"paper": "work", "changes": {"https://example.org": ["https://github.com/features/actions"]}}
    enqueue(db, "noise", source, "research")
    db.execute("UPDATE work SET result='{}' WHERE id='noise'")
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    maintain.prepare(db, config, {"papers": [paper]}, {}, task="weekly")
    row = db.execute("SELECT * FROM work").fetchone()
    assert row["stage"] == "rejected" and row["result"] == "{}" and json.loads(row["source"]) == source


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
    with db:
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

    from cwm.publishing.news import LinkKind, validate_news
    from cwm.publishing.render import NEWS_LINK_LABELS, news_links

    assert set(get_args(LinkKind)) == NEWS_LINK_LABELS.keys()
    entry = {
        "date": "2026-12-20",
        "body": "New code",
        "links": [{"kind": "paper", "url": "https://example.org"}],
        "event": {"id": "code-release", "paper": "example", "type": "code_released"},
    }
    assert validate_news({"news": [entry]}, {"example"}) == [entry]
    assert news_links(entry, "https://example.org/") == "[Paper](https://example.org)"
    for invalid in (
        {"news": [{**entry, "date": "2026-02-30"}]},
        {"news": [{**entry, "body": ""}]},
        {"news": [{**entry, "body": "We released [Example](paper:missing)."}]},
        {"news": [entry, entry]},
        {"news": [{**entry, "event": {**entry["event"], "paper": "missing"}}]},
    ):
        with pytest.raises(ValueError):
            validate_news(invalid, {"example"})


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
    with db:
        for key in ("2026-01-01", "2026-12-01"):
            enqueue(db, key, {"published": key}, "initial")
    api = Mock()
    api.responses.parse.side_effect = lambda **kw: response(
        kw["text_format"], [{"id": "2026-12-01", "decision": "relevant"}]
    )
    screen.screen(db, api, config, 1)
    assert dict(db.execute("select id,stage from work")) == {
        "2026-01-01": "initial",
        "2026-12-01": "research",
    }


def test_daily_continues_after_manual_and_ignores_weekly_ready(db, config, monkeypatch):
    monkeypatch.setattr("cwm.agents.llm.api_key", lambda: "offline")
    monkeypatch.setattr("cwm.agents.llm.get_model", object)
    monkeypatch.setattr(proposals, "bibliography", lambda aid, _: {"id": aid})

    def investigate(base, *args, **kwargs):
        result = proposals.FactCheckResult[proposals.PaperFacts](facts={}, uncertainties=["uncertain"])
        if base["id"] != "a":
            result._draft = {**base, "title": "New paper"}
        return result

    monkeypatch.setattr(proposals, "fact_check", investigate)
    with db:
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
    assert db.execute("SELECT count(distinct pr) FROM work").fetchone()[0] == 6


@pytest.mark.parametrize("stage", ["waiting", "ready", "manual", "submitted", "research"])
def test_weekly_signals_survive_baseline_advance(db, stage):
    first = {"paper": "work", "changes": {"publication": ["https://doi.org/10.1234/first"]}}
    second = {"paper": "work", "changes": {"project": ["https://github.com/org/project"]}}
    with db:
        enqueue(db, "sources:work", first, stage)
        db.execute("UPDATE work SET result='{}',pr='saved'")
        original = dict(db.execute("SELECT * FROM work").fetchone())
        assert enqueue(db, "sources:work", second, "research")
        assert not enqueue(db, "sources:work", second, "research")
        assert not enqueue(db, "sources:work", first, "research")
    assert dict(db.execute("SELECT * FROM work WHERE id='sources:work'").fetchone()) == original
    assert db.execute("SELECT count(*) FROM work").fetchone()[0] == 2


def test_weekly_detected_doi_requires_a_matching_update(db, monkeypatch):
    doi = "10.1109/cvpr52733.2024.01536"
    url = "https://doi.org/" + doi
    source = {"paper": "holodeck", "changes": {"publication": [url]}}
    before = {"id": "holodeck", "publications": [{"type": "conference", "venue": "CVPR 2024"}]}
    draft = {**before, "contributions": ["New experiment"]}
    result = {"draft": draft, "source_digest": maintain.digest(before), "evidence": [], "uncertainties": []}
    send = Mock(return_value=("https://example.org/pr/3", True))
    monkeypatch.setattr(submit, "submit_paper", send)
    with db:
        enqueue(db, "sources:holodeck", source, "ready")
        move(db, "sources:holodeck", "ready", result=result)
    args = (db, {"papers": [before]}, {}, "org/repo")
    assert maintain.submit_ready(*args, task="weekly") == 0
    send.assert_not_called()
    assert maintain.backlog(db, "weekly") == {"manual": 1}
    # Simulate an existing checkpoint where an unrelated PR was already opened.
    with db:
        move(db, "sources:holodeck", "submitted", result=result)
    for _ in range(2):
        updates.updates(db, [], 1)
    assert maintain.backlog(db, "weekly") == {"manual": 1}
    draft["publications"] = [dict(before["publications"][0], doi=doi)]
    with db:
        move(db, "followup:sources:holodeck", "ready", result=result)
    assert maintain.submit_ready(*args, task="weekly") == 1
    notes = send.call_args.args[4]
    assert url in notes and "Applied" in notes and "Unresolved" in notes


def test_provider_rejection_stops_before_next_batch(tmp_path, monkeypatch):
    from contextlib import nullcontext

    monkeypatch.setattr("cwm.maintenance.queue.MAX_WORKERS", 1)

    monkeypatch.setenv("CWM_RUNTIME", str(tmp_path))
    monkeypatch.setattr(maintain, "load_catalog", lambda: ({"papers": []}, {}))
    monkeypatch.setattr(maintain, "validate_catalog", lambda *_: [])
    api = Mock()
    exc = RuntimeError("sensitive")
    exc.status_code = 429
    api.responses.parse.side_effect = exc
    monkeypatch.setattr(maintain, "client", lambda: nullcontext(api))
    monkeypatch.setitem(automation.settings()["maintenance"], "batch_size", 1)
    path = tmp_path / "maintenance.sqlite3"
    conn = connect(path)
    with conn:
        for key in "ab":
            enqueue(conn, key, {"title": key}, "initial")
    with pytest.raises(ValueError, match="HTTP 429") as stopped:
        maintain.run("process", task="daily")
    assert "sensitive" not in str(stopped.value)
    api.responses.parse.assert_called_once()
    assert maintain.backlog(conn, "daily") == {"waiting": 1, "initial": 1}
    assert not screen.usage(conn)
    conn.close()


def test_weekly_dry_run(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CWM_RUNTIME", str(tmp_path / "unused"))
    maintain.run("weekly", dry_run=True)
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
    config["categories"] = ["cs.RO"]
    sync.sync(db, [paper], config, reader=lambda *_: [dict(row, version=2), dict(row, version=3)])
    assert maintain.backlog(db, "daily") == {}
    assert maintain.backlog(db, "weekly") == {"research": 2}
    assert updates.lead_disposition(dict(row, version=2), paper, paper)["unresolved"] == [
        "arXiv:2610.99999v2"
    ]


def test_process_ready_backlog_without_model(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CWM_RUNTIME", str(tmp_path))
    monkeypatch.setattr(maintain, "load_catalog", lambda: ({"papers": []}, {}))
    monkeypatch.setattr(maintain, "validate_catalog", lambda *_: [])
    monkeypatch.setattr(maintain, "client", lambda: pytest.fail("No screening with a ready proposal"))
    conn = connect(tmp_path / "maintenance.sqlite3")
    with conn:
        enqueue(conn, "paper", {"title": "New"}, "ready")
    conn.close()
    maintain.run("process", task="daily")
    result = json.loads(capsys.readouterr().out)
    assert result["resume"] == "Submit the prepared batch"


def test_failed_response_halts_screening(db, config, monkeypatch):
    monkeypatch.setattr("cwm.maintenance.queue.MAX_WORKERS", 1)
    config["batch_size"] = 1
    with db:
        for key in "ab":
            enqueue(db, key, {"title": key}, "initial")
    api = Mock()
    api.responses.parse.return_value = SimpleNamespace(status="failed", usage=None)
    with pytest.raises(RuntimeError, match="Provider rejected"):
        screen.screen(db, api, config, 2)
    api.responses.parse.assert_called_once()
    assert maintain.backlog(db, "daily") == {"waiting": 1, "initial": 1}


def test_arxiv_comments_do_not_requeue_old_checkpoint(db):
    row = sync.raw_page(RAW)[0][0]
    row.pop("comments")
    enqueue(db, row["arxiv"], row, "rejected")
    assert not enqueue(db, row["arxiv"], dict(row, comments="Accepted at ICLR"), "initial")
    assert db.execute("SELECT stage FROM work").fetchone()[0] == "rejected"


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
    db.execute("UPDATE work SET received='2026-12-21' WHERE id=?", (key,))
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    assert maintain.prepare(db, config, catalog, vocab, task="weekly")["prepared"] == 1
    row = db.execute("SELECT * FROM work WHERE id=?", (key,)).fetchone()
    result = json.loads(row["result"])
    assert row["stage"] == "ready" and result["source_digest"] == maintain.digest(paper)
    assert result["leads"] == {"applied": ["arXiv:" + pub["arxiv"] + "v12"], "unresolved": []}
    assert not db.execute("SELECT 1 FROM calls").fetchone()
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
    response._draft = {"id": "new", "title": "New"}
    check = Mock(return_value=response)
    monkeypatch.setattr(proposals, "fact_check", check)
    for n in (1, 0):
        assert maintain.prepare(db, config, {"papers": []}, {}, task="daily") == {
            "attempted": n,
            "prepared": n,
        }
    check.assert_called_once()
    assert dict(
        db.execute(
            "SELECT json_extract(source,'$.version'),stage FROM work WHERE json_extract(source,'$.paper') IS NULL"
        )
    ) == {1: "waiting", 2: "rejected", 3: "ready"}
    assert maintain.backlog(db, "weekly") == {"research": 1}


def test_edition_retry_leaves_successful_resource_checks_alone(db, monkeypatch):
    paper = dict(id="work", title="Work")
    tools = Mock()
    tools.search_publications.return_value = json.dumps(dict(status="ok", text="[]"))
    lead = dict(venue="NeurIPS", year=2024, source="")
    discover = Mock(side_effect=[({}, 1), ({"work": [lead]}, 0)])
    monkeypatch.setattr(updates.editions, "discover", discover)

    def run():
        return updates.updates(db, [paper], 1, lambda: tools)

    assert run()["inconclusive_sources"] == 1
    assert run()["queued"] == 1
    assert run()["queued"] == 0
    assert discover.call_count == 2
    tools.search_publications.assert_called_once()
    assert state(db, "links:work")["conference"] == [lead]


@pytest.mark.parametrize(
    "lead",
    [
        "NeurIPS 2024 https://openreview.net/forum?id=abc",
        dict(venue="NeurIPS", year=2024, source="https://openreview.net/forum?id=abc"),
    ],
)
def test_conference_disposition_preserves_identifier(lead):
    source = {"changes": {"conference": [lead]}}

    def check(**pub):
        return updates.lead_disposition(
            source, {}, {"publications": [dict(type="conference", venue="NeurIPS", year=2024, **pub)]}
        )

    assert check(openreview="def")["unresolved"] == [lead]
    assert check(openreview="abc")["applied"] == [lead]
    assert check(source="https://proceedings.neurips.cc/paper/123")["applied"] == [lead]


def test_workshop_does_not_resolve_main_conference():
    preprint = dict(type="preprint", arxiv="2401.00001", version="v2")
    before = {"publications": [preprint, dict(type="workshop", venue="NeurIPS", year=2024)]}
    source = dict(arxiv=preprint["arxiv"], version=2, journal="NeurIPS 2024")
    assert updates.lead_disposition(source, before, before)["unresolved"] == ["NeurIPS 2024"]
    after = {"publications": [*before["publications"], dict(type="conference", venue="NeurIPS", year=2024)]}
    assert updates.lead_disposition(source, before, after)["applied"] == ["NeurIPS 2024"]


@pytest.mark.parametrize("task", ["daily", "weekly"])
def test_local_research_requires_key_before_collection(tmp_path, monkeypatch, task):
    dest = tmp_path / "state"
    monkeypatch.setenv("CWM_RUNTIME", str(dest))
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    with pytest.raises(ValueError, match="LLM_API_KEY"):
        maintain.run(task)
    assert not dest.exists()


@pytest.mark.parametrize("task", ["daily", "weekly"])
def test_local_maintenance_researches_by_default(tmp_path, monkeypatch, task):
    from contextlib import nullcontext

    monkeypatch.setenv("CWM_RUNTIME", str(tmp_path))
    monkeypatch.setenv("LLM_API_KEY", "offline")
    monkeypatch.setattr(maintain, "load_catalog", lambda: ({"papers": []}, {}))
    monkeypatch.setattr(maintain, "validate_catalog", lambda *_: [])
    monkeypatch.setattr(maintain, "sync", lambda *_: {})
    monkeypatch.setattr(maintain, "updates", lambda *_: {})
    monkeypatch.setattr(maintain, "client", nullcontext)
    screen = Mock(return_value={})
    prepare = Mock(return_value={})
    monkeypatch.setattr(maintain, "screen", screen)
    monkeypatch.setattr(maintain, "prepare", prepare)
    maintain.run(task)
    assert screen.call_count == int(task == "daily")
    assert prepare.call_args.kwargs["task"] == task
