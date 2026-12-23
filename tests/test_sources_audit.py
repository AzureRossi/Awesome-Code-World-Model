import copy
from datetime import date
from unittest.mock import Mock

import pytest

from cwm import ROOT
from cwm.catalog.core import ValidationError
from cwm.intake import audit, sources


@pytest.fixture
def atom():
    return sources.parse_atom((ROOT / "tests/fixtures/arxiv.xml").read_bytes())


def test_atom_versions_and_entities(atom):
    rows, total = atom
    assert rows[0]["publications"][0]["arxiv"] == "2608.25927"
    assert rows[0]["publications"][0]["version"] == "v2"
    assert rows[1]["publications"][0]["version"] == "v3"
    assert "&" in rows[1]["title"]
    assert total == 2
    from xml.etree import ElementTree as ET

    feed = ET.fromstring((ROOT / "tests/fixtures/arxiv.xml").read_bytes())
    assert rows[0]["abstract"] == feed.find("a:entry/a:summary", sources.NS).text
    summary = feed.find("a:entry/a:summary", sources.NS)
    summary.text = " First paragraph.\n\nSecond paragraph with  intentional spacing. "
    assert sources.parse_atom(ET.tostring(feed))[0][0]["abstract"] == summary.text
    entry = feed.find("a:entry", sources.NS)
    entry.remove(entry.find("a:updated", sources.NS))
    assert "updated" not in sources.parse_atom(ET.tostring(feed))[0][0]["publications"][0]
    with pytest.raises(ValueError):
        sources.parse_atom(
            b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://arxiv.org/api/errors#bad_query</id></entry></feed>'
        )


def test_transient_http_retry(monkeypatch):
    request = Mock(return_value=Mock(status=200, read=Mock(return_value=b"ok")))
    monkeypatch.setattr(sources.urllib3, "request", request)
    assert sources.fetch("https://oaipmh.arxiv.org/oai") == b"ok"
    assert request.call_args.kwargs["redirect"] is False
    assert request.call_args.kwargs["preload_content"] is False
    with pytest.raises(ValueError):
        sources.fetch("https://example.org")
    retry = request.call_args.kwargs["retries"]
    assert retry.is_retry("GET", 429) and not retry.is_retry("GET", 404)
    assert retry.get_retry_after(Mock(headers={"Retry-After": "15"})) == 15


def test_audit_reports_links_and_overdue_code(monkeypatch, catalog_data):
    papers = catalog_data[0]["papers"]
    paper = next(
        p
        for p in papers
        if p.get("resources_checked") and not any(r["kind"] == "code" for r in p.get("resources", []))
    )
    monkeypatch.setattr(audit, "check_url", lambda url: 404)
    report = audit.audit([paper], today=date(2027, 3, 1), workers=2)
    assert {r["status"] for r in report["links"]} == {404}
    assert report["overdue_code"][0]["id"] == paper["id"]
    assert "404" in audit.markdown(report)
    unchecked = {key: value for key, value in paper.items() if key != "resources_checked"}
    report = audit.audit([unchecked], today=date(2027, 3, 1), workers=2)
    assert not report["overdue_code"]
    assert report["unchecked_code"][0]["id"] == paper["id"]


@pytest.mark.parametrize("module", [audit])
def test_invalid_catalog_aborts_before_network(module, monkeypatch, catalog_data, capsys):
    catalog, vocabularies = copy.deepcopy(catalog_data)
    catalog["_errors"] = [
        ValidationError("data/papers/example.yaml", "", "yaml", "Malformed YAML", "Repair source")
    ]
    monkeypatch.setattr(module, "load_catalog", lambda root: (catalog, vocabularies))
    operation = "audit"
    monkeypatch.setattr(
        module, operation, Mock(side_effect=AssertionError("invalid catalog must not be used"))
    )
    monkeypatch.setattr("sys.argv", [module.__file__])
    with pytest.raises(SystemExit) as error:
        module.run()
    assert error.value.code == 2
    assert "Malformed YAML" in capsys.readouterr().err
