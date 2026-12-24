"""Regression for external fact enrichment and review-aware gap inventory."""

import copy

from cwm.catalog.coverage import inventory
from cwm.catalog.format_papers import write_paper
from cwm.catalog.loader import load_catalog
from cwm.intake.check_proposal import inspect_proposal


def test_enrichment_reports_presence_separately_from_review():
    paper = {
        "id": "fixture",
        "title": "Synthetic inventory",
        "verification": {"source": "https://example.org"},
        "technical_details": {"datasets": [{"id": "corpus", "name": "Corpus"}]},
    }
    report = inventory([paper], ["technical_details"], paper_details=True)
    assert report["coverage"]["technical_details"]["unrecorded"] == 1
    assert report["field_presence"]["technical_details.datasets"] == 1
    assert report["field_presence"]["technical_details.models"] == 0
    assert report["records"][0]["modules"]["technical_details"]["coverage"] is None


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
    from cwm.catalog.records import affected_evaluations

    origin = {"id": "source", "technical_details": {"datasets": [{"id": "data", "name": "Old"}]}}
    usage = {"dataset_refs": [{"paper": "source", "dataset": "data"}]}
    consumer = {"id": "consumer", "technical_details": {"evaluations": [usage]}}
    unrelated = {"id": "other", "technical_details": {"evaluations": [{"datasets": ["data"]}]}}
    papers = [origin, consumer, unrelated]
    assert not affected_evaluations(papers, origin, origin)
    updated = copy.deepcopy(origin)
    updated["technical_details"]["datasets"][0]["name"] = "New"
    assert affected_evaluations(papers, origin, updated) == ["consumer"]


def test_review_modules_cover_the_technical_schema_once():
    from cwm.catalog.coverage import MODULE_FIELDS, review_module
    from cwm.schema.details import TechnicalDetails

    paths = [path for fields in MODULE_FIELDS.values() for path in fields]
    assert len(paths) == len(set(paths))
    assert {path for path in paths if path.startswith("technical_details.")} == {
        "technical_details." + name for name in TechnicalDetails.model_fields
    }
    assert review_module("technical_details.memory.0") == "technical_details"
    assert review_module("technical_details.training.stages.0") == "technical_details"
    assert review_module("technical_details.code_usage.0") == "technical_details"
    assert review_module("components.0") == "resources"
