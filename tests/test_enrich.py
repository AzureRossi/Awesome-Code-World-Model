"""Regression for external fact enrichment and review-aware gap inventory."""

import copy

from cwm.catalog.core import load_catalog
from cwm.catalog.format_papers import write_paper
from cwm.intake.enrich import inspect_proposal, inventory


def test_enrichment_reports_presence_separately_from_review(catalog_data):
    catalog, _ = catalog_data
    paper = next(p for p in catalog["papers"] if p["id"] == "worldrender")
    report = inventory([paper], ["datasets", "models"], paper_details=True)
    assert report["coverage"]["datasets"]["unrecorded"] == 1
    assert report["field_presence"]["datasets"] == 1
    assert report["field_presence"]["models"] == 0
    assert report["records"][0]["modules"]["datasets"]["coverage"] is None


def test_external_enrichment_checks_full_candidate_and_does_not_write(tmp_path):
    catalog, vocabulary = load_catalog()
    paper = copy.deepcopy(next(p for p in catalog["papers"] if p["id"] == "worldrender"))
    paper["summary"] += " Proposed clarification."
    path = tmp_path / "worldrender.yaml"
    write_paper(path, paper)
    original = path.read_bytes()
    report = inspect_proposal(catalog, vocabulary, path)
    assert not report["validation_errors"] and not report["transition_errors"]
    assert not report["publication_validation_errors"] and report["requires_human_approval"]
    assert set(report["changes"]) == {"summary"}
    assert path.read_bytes() == original
    paper["verification"]["status"] = "verified"
    write_paper(path, paper)
    assert inspect_proposal(catalog, vocabulary, path)["validation_errors"]
