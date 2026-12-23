"""Identity, publication and reverse-index contracts without external services."""

import json
import subprocess
import sys
from copy import deepcopy

import pytest

from cwm import ROOT
from cwm.catalog.core import validate_catalog
from cwm.catalog.coverage import coverage_counts
from cwm.catalog.identifiers import (
    identifier_index,
    identifier_key,
    new_paper_id,
    paper_keys,
    preferred_identifier,
)
from cwm.publishing.projection import machine_files

EVIDENCE = {"source": "https://example.org/paper", "location": "Table 2", "checked": "2026-12-19"}


@pytest.fixture
def works(catalog_data):
    catalog, vocabularies = deepcopy(catalog_data)
    catalog["papers"] = []
    catalog["curation"] = {"tabs": []}
    catalog["module_coverage"] = coverage_counts([])

    def record(identifier, **fields):
        p = dict(
            authors=["Example author"],
            tldr="Synthetic identity record.",
            verification={
                "basis": "primary_metadata",
                "checked": "2026-12-19",
                "source": "https://example.org",
            },
            added="2026-12-19",
            resources_checked="2026-12-19",
            id=identifier,
            title="Synthetic same title",
            short_title=identifier,
            published="2026-01-01",
            date_basis="official_release",
            resources=[
                {
                    "id": "paper",
                    "kind": "paper",
                    "url": f"https://example.org/{identifier}",
                    "provenance": f"https://example.org/{identifier}",
                }
            ],
            resource_status={
                "status": "not_found",
                "evidence": [],
                "checked": "2026-12-19",
                "basis": "",
            },
        )
        p.update(fields)
        return p

    source = record("fixture-source")
    target = record(
        "fixture-target",
        date_basis="arxiv_first_submission",
        publications=[
            {
                "type": "conference",
                "venue": "ExampleConf",
                "year": 2026,
                "date": "2026-12-01",
                "doi": "https://doi.org/10.1234/FORMAL",
                "openreview": "AbCd_99",
                "recognition": ["oral"],
            },
            {
                "type": "preprint",
                "venue": "arXiv",
                "arxiv": "https://arxiv.org/pdf/2601.99999v2.pdf",
                "date": "2026-01-01",
            },
        ],
    )
    source.setdefault("technical_details", {})["evaluations"] = [
        {
            "suite": "Example benchmark",
            "role": "used",
            "version": "v1",
            "task": "A",
            "split": "test",
            "evidence": EVIDENCE,
            "comparisons": [
                {"label": "Prior variant", "reference": {"arxiv": "2601.99999v1"}, "result_source": "quoted"},
                {"label": "Ablated model", "kind": "ablation", "reference": {"arxiv": "2601.99999"}},
            ],
        },
        {
            "suite": "Other benchmark",
            "role": "used",
            "version": "v2",
            "task": "B",
            "split": "dev",
            "evidence": {**EVIDENCE, "location": "Table 3"},
            "comparisons": [{"label": "Other model", "reference": {"doi": "10.1234/missing"}}],
        },
    ]
    source["module_coverage"] = {
        "evaluations": {"status": "partial", "scope": ["full_text"], "evidence": EVIDENCE}
    }
    source["relations"] = [
        {
            "kind": "citation",
            "label": "Background",
            "reference": {"doi": "doi:10.1234/FORMAL"},
            "evidence": EVIDENCE,
        },
        {
            "kind": "dependency",
            "label": "External implementation",
            "reference": {"openreview": "NotIndexed"},
            "evidence": EVIDENCE,
        },
    ]
    return catalog, vocabularies, record, source, target


def test_python_and_node_normalize_the_same_namespaces():
    cases = [
        ("arXiv:2601.99999v2", None, "arxiv:2601.99999"),
        ("https://export.arxiv.org/pdf/2601.99999v3.pdf#page=2", None, "arxiv:2601.99999"),
        ("https://arxiv.org/abs/hep-th/9901001v2", None, "arxiv:hep-th/9901001"),
        ("DOI:10.1234/A.B", None, "doi:10.1234/a.b"),
        ("https://dx.doi.org/10.1234/A%2FB?source=x", None, "doi:10.1234/a/b"),
        ("https://openreview.net/pdf?id=AbCd_99", None, "openreview:AbCd_99"),
        ("AbCd_99", "openreview", "openreview:AbCd_99"),
        ("abcd_99", "openreview", "openreview:abcd_99"),
        ("https://openreview.net/forum?id=AbCd_99&id=Other", None, None),
        ("https://openreview.net/forum?id=&id=AbCd_99", None, None),
        ("https://example.org/abs/2601.99999", None, None),
        ("arxiv:2601.99999v0", None, None),
        ("https://doi.org/10.1234/a", "arxiv", None),
        ("10.1234/contains space", "doi", None),
        ("https://doi.org/10.1234/a/../b", None, None),
        ("https://doi.org/10.1234/a%2F..%2Fb", None, "doi:10.1234/a/../b"),
        (r"https://doi.org/10.1234/a\b", None, None),
        ("２６０１.９９９９９", None, None),
        ("https://openreview.net/forum//?id=AbCd", None, None),
        ("https://%61rxiv.org/abs/2601.99999", None, None),
        ("https://arxiv.org/abs/../abs/2601.99999", None, None),
        ("http://@arxiv.org/abs/2601.99999", None, None),
    ]
    expected = [case[2] for case in cases]
    assert [identifier_key(value, kind) for value, kind, _ in cases] == expected
    script = "const i=require('./site/identity.js');const rows=JSON.parse(require('fs').readFileSync(0,'utf8'));console.log(JSON.stringify(rows.map(([v,k])=>i.key(v,k||undefined))))"
    output = subprocess.run(
        ["node", "-e", script], cwd=ROOT, input=json.dumps(cases), text=True, capture_output=True, check=True
    )
    assert json.loads(output.stdout) == expected


def test_identity_and_permanent_slug_all_source_shapes(works):
    catalog, vocabularies, record, source, target = works
    doi_only = record("fixture-doi", identifiers={"doi": ["DOI:10.1234/Only"]})
    arxiv_only = record(
        "fixture-arxiv",
        publications=[{"type": "preprint", "arxiv": "2601.99998", "version": "v3", "date": "2026-01-01"}],
        date_basis="arxiv_first_submission",
    )
    review_only = record("fixture-openreview", identifiers={"openreview": ["ABCDef"]})
    project = record("fixture-project")
    catalog["papers"] += [doi_only, arxiv_only, review_only, project]
    assert not validate_catalog(catalog, vocabularies)
    index = identifier_index(catalog["papers"])
    assert index["by_external"]["doi:10.1234/only"] == doi_only["id"]
    assert index["by_external"]["openreview:ABCDef"] == review_only["id"]
    assert index["by_external"]["arxiv:2601.99998"] == arxiv_only["id"]
    assert index["by_id"][project["id"]] == []
    assert preferred_identifier(doi_only, "arxiv") is None
    assert preferred_identifier(doi_only, "doi") == "10.1234/only"
    assert new_paper_id("Read Me", "Long title", ["arxiv:2601.99999"], set()) == "read-me"
    assert new_paper_id("Read Me", "Title", ["arxiv:2601.99999"], {"read-me"}) == "read-me-arxiv-2601-99999"
    assert (
        new_paper_id("", "A very long title with many different words", ["arxiv:2601.99999"], set())
        == "arxiv-2601-99999"
    )
    assert new_paper_id("Unnamed Project", "A project", [], {"unnamed-project"}) == "unnamed-project-2"


def test_unindexed_reference_resolves_through_all_aliases_after_intake(works):
    catalog, vocabularies, record, source, target = works
    catalog["papers"].append(source)
    catalog["module_coverage"] = coverage_counts(catalog["papers"])
    assert not validate_catalog(catalog, vocabularies)
    initial = machine_files(catalog, vocabularies)["comparisons.json"]
    assert "target_id" not in initial["entries"][0]
    assert initial["by_reference"]["arxiv:2601.99999"] == [0]
    assert "doi:10.1234/formal" not in initial["by_reference"]
    catalog["papers"].append(target)
    catalog["module_coverage"] = coverage_counts(catalog["papers"])
    assert not validate_catalog(catalog, vocabularies)
    files = machine_files(catalog, vocabularies)
    reverse = files["comparisons.json"]
    assert reverse["entries"][0]["target_id"] == target["id"]
    assert reverse["entries"][0]["reference"] == {"arxiv": "2601.99999v1"}
    for alias in ["arxiv:2601.99999", "doi:10.1234/formal", "openreview:AbCd_99", "id:fixture-target"]:
        assert reverse["by_reference"][alias] == [0]
    assert reverse["by_target"][target["id"]] == [0]
    assert reverse["entries"][1]["kind"] == "ablation"
    source["technical_details"]["evaluations"][0]["comparisons"][1]["reference"] = {
        "doi": "10.1234/source-variant"
    }
    source["identifiers"] = {"doi": ["10.1234/source-variant"]}
    assert not validate_catalog(catalog, vocabularies)
    ablation = machine_files(catalog, vocabularies)["comparisons.json"]["entries"][1]
    assert "target_id" not in ablation
    source["technical_details"]["evaluations"][0]["comparisons"][1]["reference"] = {"arxiv": "2601.99999"}
    source.pop("identifiers")
    assert reverse["by_suite"]["Example benchmark"] == [0]
    assert reverse["by_suite"]["Other benchmark"] == [2]
    assert reverse["entries"][0]["split"] == "test"
    index = files["index.json"]
    assert index["identifiers"]["by_id"][target["id"]] == paper_keys(target)
    assert index["benchmark_usage"]["Example benchmark"]["evaluated_by"] == [source["id"]]
    assert index["relations"][0]["target_id"] == target["id"]
    assert index["relations"][1]["kind"] == "dependency" and "target_id" not in index["relations"][1]
    assert files == machine_files(catalog, vocabularies)
    assert files["papers/fixture-target.json"]["paper"]["publications"][0]["venue"] == "ExampleConf"
    assert "arxiv" not in files["papers/fixture-target.json"]["paper"]
    assert preferred_identifier(target, "arxiv") == "2601.99999"
    assert target["published"] == "2026-01-01"
    assert "publication" not in target
    target["publications"].reverse()
    other = machine_files(catalog, vocabularies)
    assert other["papers/fixture-target.json"]["paper"]["publications"][0]["venue"] == "arXiv"
    assert other["papers/fixture-target.json"]["paper"]["published"] == "2026-01-01"
    assert other["comparisons.json"] == reverse


def test_conflicts_and_duplicate_alias_rows_are_reported(works):
    catalog, vocabularies, record, source, target = works
    catalog["papers"] += [source, target]
    other = record("fixture-other", identifiers={"doi": ["10.1234/other"]})
    catalog["papers"].append(other)
    comparison = source["technical_details"]["evaluations"][0]["comparisons"][0]
    comparison["reference"]["doi"] = "10.1234/other"
    assert any(
        e.code == "reference" and "different indexed papers" in e.message
        for e in validate_catalog(catalog, vocabularies)
    )
    with pytest.raises(ValueError, match="different indexed papers"):
        machine_files(catalog, vocabularies)
    comparison["reference"].pop("doi")
    source["technical_details"]["evaluations"][0]["comparisons"].append(
        {"label": "Prior variant", "reference": {"openreview": "AbCd_99"}}
    )
    assert any(
        e.code == "duplicate" and "Repeated method variant" in e.message
        for e in validate_catalog(catalog, vocabularies)
    )
    source["technical_details"]["evaluations"][0]["comparisons"].pop()
    other["identifiers"]["doi"] = ["https://doi.org/10.1234/FORMAL"]
    assert any(
        e.code == "duplicate" and "doi:10.1234/formal" in e.message
        for e in validate_catalog(catalog, vocabularies)
    )
    with pytest.raises(ValueError, match="Duplicate external identifier"):
        machine_files(catalog, vocabularies)
    other["identifiers"]["doi"] = ["10.1234/other"]
    source["relations"].append(
        {"kind": "citation", "label": "Self", "reference": {"doi": "10.1234/source"}, "evidence": EVIDENCE}
    )
    source["identifiers"] = {"doi": ["10.1234/source"]}
    assert any(
        e.code == "reference" and "source paper itself" in e.message
        for e in validate_catalog(catalog, vocabularies)
    )
    other["id"] = target["id"]
    assert any(e.code == "duplicate" and e.field == "id" for e in validate_catalog(catalog, vocabularies))


def test_duplicate_work_identifier_is_rejected(works):
    catalog, vocabularies, _, _, target = works
    target["identifiers"] = {"doi": ["10.1234/FORMAL"]}
    catalog["papers"].append(target)
    assert any(
        e.code == "duplicate" and "Repeated work identifier" in e.message
        for e in validate_catalog(catalog, vocabularies)
    )


def test_publication_links_require_explicit_canonical_identity(works):
    catalog, vocabularies, record, _, target = works
    duplicate = record(
        "fixture-source-duplicate",
        publications=[{"type": "conference", "source": "https://doi.org/10.1234/FORMAL"}],
    )
    catalog["papers"] += [target, duplicate]
    assert any(
        e.field == "publications.0.source" and e.code == "identity"
        for e in validate_catalog(catalog, vocabularies)
    )

    duplicate["resources"][0]["url"] = "https://doi.org/10.1234/FORMAL"
    duplicate.pop("publications")
    assert any(
        e.field == "resources.0.url" and e.code == "identity" for e in validate_catalog(catalog, vocabularies)
    )

    duplicate["publications"] = [{"type": "conference", "resource": "paper"}]
    assert any(
        e.field == "publications.0.resource" and e.code == "identity"
        for e in validate_catalog(catalog, vocabularies)
    )

    duplicate["publications"][0]["doi"] = "10.1234/FORMAL"
    errors = validate_catalog(catalog, vocabularies)
    assert any(e.field == "publications.0.doi" and e.code == "duplicate" for e in errors)
    assert not any(e.field == "publications.0.resource" and e.code == "identity" for e in errors)


def test_publication_alternate_version_url_keeps_declared_identity(works):
    catalog, vocabularies, record, _, _ = works
    alternative = record(
        "fixture-versioned-pdf",
        date_basis="arxiv_first_submission",
        publications=[
            {
                "type": "preprint",
                "identifiers": {"arxiv": ["2601.99998"]},
                "date": "2026-01-01",
                "source": "https://arxiv.org/pdf/2601.99998v3.pdf",
            }
        ],
    )
    catalog["papers"].append(alternative)
    assert not validate_catalog(catalog, vocabularies)
    alternative["publications"][0]["date"] = "2026-01-02"
    assert any(
        e.field == "publications.0.date" and "first public date disagree" in e.message
        for e in validate_catalog(catalog, vocabularies)
    )
    alternative["publications"][0].pop("date")
    alternative["publications"][0]["updated"] = "2025-12-31"
    assert any(
        e.field == "publications.0.updated" and "first public release" in e.message
        for e in validate_catalog(catalog, vocabularies)
    )


def test_browser_cli_and_publication_priority(works, server_url, tmp_path):
    from urllib.parse import urlencode

    from playwright.sync_api import sync_playwright

    catalog, vocabularies, record, source, target = works
    catalog["papers"] += [source, target]
    catalog["module_coverage"] = coverage_counts(catalog["papers"])
    assert not validate_catalog(catalog, vocabularies)
    public = catalog
    (tmp_path / "papers.json").write_text(json.dumps(public))
    (tmp_path / "vocabularies.json").write_text(json.dumps(vocabularies))
    from cwm.catalog.fields import field_catalog

    (tmp_path / "fields.json").write_text(json.dumps(field_catalog()))
    payload = {**public, "vocabularies": {**vocabularies, "fields": field_catalog()}}
    cases = [
        ("https://arxiv.org/pdf/2601.99999v5.pdf", target["id"]),
        ("https://doi.org/10.1234/FORMAL", target["id"]),
        ("openreview:AbCd_99", target["id"]),
        ("https://openreview.net/forum?id=AbCd_99", target["id"]),
        ("id:fixture-target", target["id"]),
        (
            'any(e.suite == "Example benchmark" and "id:fixture-target" in e.baseline_keys for e in technical_details.evaluations)',
            source["id"],
        ),
        (
            'any(e.suite == "Example benchmark" and "doi:10.1234/formal" in e.baseline_keys for e in technical_details.evaluations)',
            source["id"],
        ),
        (
            'any(e.suite == "Example benchmark" and "openreview:AbCd_99" in e.baseline_keys for e in technical_details.evaluations)',
            source["id"],
        ),
    ]
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 900}, accept_downloads=True)
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.route(
            "**/catalog.js",
            lambda route: route.fulfill(
                content_type="application/javascript",
                body="window.CWM_CATALOG = " + json.dumps(payload) + ";",
            ),
        )
        for command, identifier in cases:
            cli = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "cwm",
                    "query",
                    "--catalog",
                    str(tmp_path / "papers.json"),
                    "--ids",
                    command,
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            assert json.loads(cli.stdout)["papers"] == [identifier]
            page.goto(server_url + "/?" + urlencode({"q": command}))
            page.wait_for_selector(".paper-card")
            assert page.locator(".paper-card").evaluate_all("nodes=>nodes.map(node=>node.dataset.paper)") == [
                identifier
            ]
        page.goto(server_url + "/?" + urlencode({"q": "doi:10.1234/formal", "paper": target["id"]}))
        dialog = page.locator("#detail-dialog")
        dialog.wait_for()
        history = dialog.locator(".publication-history .fact-group")
        assert history.count() == 2
        assert "ExampleConf" in history.nth(0).inner_text() and "Preferred" in history.nth(0).inner_text()
        assert "arXiv" in history.nth(1).inner_text()
        if dialog.locator(".detail-citation").get_attribute("open") is None:
            dialog.locator(".detail-citation summary").click()
        assert "10.1234/formal" in dialog.locator("#citation-text").inner_text()
        assert "eprint" not in dialog.locator("#citation-text").inner_text()
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors
        browser.close()


def test_publication_date_and_citation_year_are_independent_of_arxiv_timeline(works):
    catalog, vocabularies, _, _, target = works
    target["publications"][0].update(date="2026-02-01", year=2027)
    catalog["papers"].append(target)
    assert not validate_catalog(catalog, vocabularies)
    assert target["published"] == "2026-01-01"


def test_manual_ids_cannot_collide_in_bibtex_keys(works):
    catalog, vocabularies, record, _, _ = works
    catalog["papers"] += [record("fixture-ab-c"), record("fixture-a-bc")]
    assert any(e.code == "citation_key" for e in validate_catalog(catalog, vocabularies))
