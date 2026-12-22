"""Editorial nodes preserve exact identity, independent of discovery facts."""

from copy import deepcopy

import pytest
from ruamel.yaml import YAML

from cwm.catalog.core import validate_catalog
from cwm.catalog.curation import parse_curation


def source(tmp_path, tab, nodes):
    directory = tmp_path / "data/taxonomy"
    directory.mkdir(parents=True, exist_ok=True)

    YAML(typ="safe").dump({"id": tab, "title": tab.title(), "nodes": nodes}, directory / f"{tab}.yaml")


def node(id, members=None, children=None, direction=None):
    result = {
        "id": id,
        "title": "Editorial title",
        "question": "What is tested?",
        "boundary": "The specific object is required.",
    }
    if members is not None:
        result["members"] = deepcopy(members)
    if children is not None:
        result["children"] = children
    if direction is not None:
        result["direction"] = direction
    return result


def member(paper="worldrender", **fields):
    return {"paper": paper, "reason": "A documented reading example.", **fields}


def test_same_object_cross_direction_and_ancestor_deduplication(tmp_path, catalog_data):
    catalog, vocabulary = deepcopy(catalog_data)
    worldrender = next(p for p in catalog["papers"] if p["id"] == "worldrender")
    benchmark = worldrender["benchmarks"][0]
    second = {**benchmark, "id": "benchmark-separate", "name": "Separate synthetic protocol"}
    worldrender["benchmarks"].append(second)
    one = member(benchmark=benchmark["id"])
    two = member(benchmark=second["id"])
    source(
        tmp_path,
        "benchmarks",
        [
            node("gen", [one], children=[node("gen-child", [one])], direction="generation"),
            node("understand", [two], direction="understanding"),
        ],
    )
    tree, issues = parse_curation(tmp_path)
    assert not issues
    assert tree["cross_direction"]["benchmarks"] == []
    assert tree["tabs"][0]["nodes"][0]["counts"] == {"objects": 1, "papers": 1}
    assert tree["tabs"][0]["counts"] == {"objects": 2, "papers": 1}
    source(
        tmp_path,
        "benchmarks",
        [
            node("gen", [one], children=[node("gen-child", [one])], direction="generation"),
            node("understand", [two, one], direction="understanding"),
        ],
    )
    tree, issues = parse_curation(tmp_path)
    assert not issues
    assert tree["cross_direction"]["benchmarks"] == [{"paper": "worldrender", "benchmark": benchmark["id"]}]
    assert len(tree["reverse"]["worldrender"]) == 4
    assert not validate_catalog({**catalog, "curation": tree}, vocabulary)


def test_dataset_subset_direction_independence_and_paper_only_links(tmp_path, catalog_data):
    catalog, vocabulary = deepcopy(catalog_data)
    source(
        tmp_path,
        "datasets",
        [
            node(
                "gen",
                [member(dataset="dataset-worldrender-main-training-dataset"), member()],
                direction="generation",
            ),
            node(
                "understand",
                [member(dataset="dataset-worldrender-memory-benchmark")],
                direction="understanding",
            ),
        ],
    )
    tree, issues = parse_curation(tmp_path)
    assert not issues
    assert tree["cross_direction"]["datasets"] == []
    assert tree["tabs"][0]["counts"] == {"objects": 2, "papers": 1}
    assert not validate_catalog({**catalog, "curation": tree}, vocabulary)


@pytest.mark.parametrize(
    "nodes",
    [
        [node("same", [member()]), node("same", [member()])],
        [node("repeated", [member(), member()])],
        [node("wrong-type", [member(dataset="not-permitted")])],
        [node("missing-reason", [{"paper": "worldrender"}])],
        [node("empty", [])],
    ],
)
def test_rejects_structurally_invalid_nodes(tmp_path, nodes):
    source(tmp_path, "generation", nodes)
    _, errors = parse_curation(tmp_path)
    assert errors


def test_alias_cycle_rejected_without_traversal(tmp_path):
    directory = tmp_path / "data/taxonomy"
    directory.mkdir(parents=True)
    (directory / "generation.yaml").write_text(
        "id: generation\ntitle: Generation\nnodes: &cycle\n  - id: cycle\n    children: *cycle\n"
    )
    _, errors = parse_curation(tmp_path)
    assert any("anchors or aliases" in error[-1] for error in errors)


def test_curation_symlink_and_deep_source_fail_closed(tmp_path):
    directory = tmp_path / "data/taxonomy"
    directory.mkdir(parents=True)
    external = tmp_path / "external.yaml"
    external.write_text("id: generation")
    (directory / "generation.yaml").symlink_to(external)
    (directory / "understanding.yaml").write_bytes(b"x: " + b"[" * 40 + b"0" + b"]" * 40)
    tree, errors = parse_curation(tmp_path)
    assert not tree["tabs"]
    assert len(errors) == 2


def test_rejects_nonstring_resource_direction(tmp_path):
    source(tmp_path, "datasets", [node("invalid", [member(dataset="x")], direction=["generation"])])
    _, errors = parse_curation(tmp_path)
    assert any("Direction is inherited" in reason for *_, reason in errors)


def test_curated_object_references_are_rechecked_after_paper_overlay(tmp_path, catalog_data):
    catalog, vocabulary = deepcopy(catalog_data)
    paper = next(p for p in catalog["papers"] if p["id"] == "worldrender")
    dataset = paper["datasets"][0]["id"]
    source(tmp_path, "datasets", [node("gen", [member(dataset=dataset)], direction="generation")])
    tree, issues = parse_curation(tmp_path)
    assert not issues
    candidate = {**catalog, "curation": tree}
    assert not validate_catalog(candidate, vocabulary)
    paper["datasets"].pop(0)
    assert any(
        e.code == "reference" and e.file.startswith("data/taxonomy/")
        for e in validate_catalog(candidate, vocabulary, allow_draft=True)
    )
    assert any(e.code == "reference" for e in validate_catalog(candidate, vocabulary))


def test_renaming_and_moving_nodes_preserves_paper_facts(tmp_path, catalog_data):
    catalog, vocabulary = deepcopy(catalog_data)
    baseline = deepcopy(catalog["papers"])
    source(tmp_path, "generation", [node("stable", [member()])])
    first, errors = parse_curation(tmp_path)
    assert not errors
    new = node("stable", [member()])
    new["title"] = "New display name"
    source(tmp_path, "generation", [node("parent", children=[new])])
    second, errors = parse_curation(tmp_path)
    assert not errors and first != second
    for tree in (first, second):
        assert not validate_catalog({**catalog, "curation": tree}, vocabulary)
    assert catalog["papers"] == baseline


def test_exact_protocol_and_cross_paper_dataset_references(catalog_data):
    catalog, vocabulary = deepcopy(catalog_data)
    target = next(p for p in catalog["papers"] if p["id"] == "worldrender")
    source_paper = next(p for p in catalog["papers"] if p["id"] != "worldrender")
    evidence = {
        "source": source_paper["verification"]["source"],
        "location": "Synthetic test only",
        "checked": source_paper["verification"]["checked"],
    }
    source_paper["module_coverage"] = {
        "evaluations": {"status": "partial", "scope": ["full_text"], "evidence": evidence}
    }
    source_paper.setdefault("datasets", []).append({"id": "local-corpus", "name": "Local test corpus"})
    source_paper["evaluations"] = [
        {
            "protocol": {"paper": "worldrender", "benchmark": target["benchmarks"][0]["id"]},
            "datasets": ["local-corpus"],
            "dataset_refs": [{"paper": "worldrender", "dataset": target["datasets"][0]["id"]}],
            "evidence": evidence,
        }
    ]
    assert not validate_catalog(catalog, vocabulary)
    first = source_paper["evaluations"][0]
    second = {**first, "dataset_refs": [{"paper": "worldrender", "dataset": target["datasets"][1]["id"]}]}
    source_paper["evaluations"].append(second)
    # Two exact evaluation contexts can share one source location.
    assert not validate_catalog(catalog, vocabulary)
    second["dataset_refs"] = [
        *first["dataset_refs"],
        {"paper": source_paper["id"], "dataset": "local-corpus"},
    ]
    errors = validate_catalog(catalog, vocabulary)
    assert any(e.code == "duplicate" and e.field == "evaluations.1.dataset_refs" for e in errors)
    assert any(e.code == "duplicate" and e.field == "evaluations.1" for e in errors)
    source_paper["evaluations"].pop()
    source_paper["evaluations"][0]["protocol"]["benchmark"] = target["datasets"][0]["id"]
    assert any(
        e.code == "reference" and e.field == "evaluations.0.protocol"
        for e in validate_catalog(catalog, vocabulary)
    )


def test_multiple_primary_contributions_are_valid(catalog_data):
    catalog, vocabulary = deepcopy(catalog_data)
    paper = next(p for p in catalog["papers"] if p["id"] == "mpmworlds")
    assert {(c["kind"], c["primary"]) for c in paper["contributions"]} == {
        ("benchmark", True),
        ("dataset", True),
    }
    assert not validate_catalog(catalog, vocabulary)


def test_duplicate_protocol_ids_are_rejected(catalog_data):
    catalog, vocabulary = deepcopy(catalog_data)
    paper = next(p for p in catalog["papers"] if p["id"] == "worldrender")
    paper["benchmarks"].append({**paper["benchmarks"][0], "name": "Different protocol with duplicated ID"})
    assert any(
        e.code == "duplicate" and e.field == "benchmarks.1.id" for e in validate_catalog(catalog, vocabulary)
    )
