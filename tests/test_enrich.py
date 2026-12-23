"""Regression for external fact enrichment and review-aware gap inventory."""

import copy

from cwm.catalog.core import load_catalog
from cwm.catalog.format_papers import write_paper
from cwm.intake.enrich import inspect_proposal, inventory


def test_enrichment_reports_presence_separately_from_review():
    paper = {
        "id": "fixture",
        "title": "Synthetic inventory",
        "verification": {"source": "https://example.org"},
        "technical_details": {"datasets": [{"id": "corpus", "name": "Corpus"}]},
    }
    report = inventory([paper], ["datasets", "models"], paper_details=True)
    assert report["coverage"]["datasets"]["unrecorded"] == 1
    assert report["field_presence"]["technical_details.datasets"] == 1
    assert report["field_presence"]["technical_details.models"] == 0
    assert report["records"][0]["modules"]["datasets"]["coverage"] is None


def test_external_enrichment_checks_full_candidate_and_does_not_write(tmp_path):
    catalog, vocabulary = load_catalog()
    paper = copy.deepcopy(next(p for p in catalog["papers"] if p["id"] == "worldrender"))
    paper["tldr"] += " Proposed clarification."
    path = tmp_path / "worldrender.yaml"
    write_paper(path, paper)
    original = path.read_bytes()
    report = inspect_proposal(catalog, vocabulary, path)
    assert not report["validation_errors"] and not report["transition_errors"]
    assert not report["publication_validation_errors"] and report["requires_human_approval"]
    assert set(report["changes"]) == {"tldr"}
    assert path.read_bytes() == original
    paper["verification"]["status"] = "verified"
    write_paper(path, paper)
    assert inspect_proposal(catalog, vocabulary, path)["validation_errors"]


def test_new_domains_in_incomplete_draft_require_classification_at_publication(tmp_path):
    catalog, vocabulary = load_catalog()
    paper = copy.deepcopy(next(p for p in catalog["papers"] if p["id"] == "worldrender"))
    paper["domains"] = ["software"]
    path = tmp_path / "worldrender.yaml"
    write_paper(path, paper)
    report = inspect_proposal(catalog, vocabulary, path)
    assert not report["validation_errors"] and not report["transition_errors"]
    assert any("domains" in e["message"] for e in report["publication_validation_errors"])


def test_changed_definitions_surface_incoming_evaluations():
    from cwm.catalog.facts import affected_evaluations

    origin = {"id": "source", "technical_details": {"datasets": [{"id": "data", "name": "Old"}]}}
    usage = {"dataset_refs": [{"paper": "source", "dataset": "data"}]}
    consumer = {"id": "consumer", "technical_details": {"evaluations": [usage]}}
    unrelated = {"id": "other", "technical_details": {"evaluations": [{"datasets": ["data"]}]}}
    papers = [origin, consumer, unrelated]
    assert not affected_evaluations(papers, origin, origin)
    updated = copy.deepcopy(origin)
    updated["technical_details"]["datasets"][0]["name"] = "New"
    assert affected_evaluations(papers, origin, updated) == ["consumer"]
