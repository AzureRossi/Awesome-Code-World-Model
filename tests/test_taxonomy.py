"""Editorial membership derives from the source paper and exact objects."""

from copy import deepcopy

import pytest
from ruamel.yaml import YAML

from cwm.catalog.taxonomy import derive_memberships, parse_taxonomy
from cwm.catalog.validate import validate_catalog


def source(tmp_path, tab, nodes):
    directory = tmp_path / "data/taxonomy" / tab
    directory.mkdir(parents=True, exist_ok=True)
    yaml = YAML(typ="safe")
    yaml.dump({"id": tab, "title": tab.title(), "topics": ["theme"]}, directory / "index.yaml")
    yaml.dump({"nodes": nodes}, directory / "theme.yaml")


def node(id, children=None, direction=None):
    result = {
        "id": id,
        "title": "Editorial title",
        "content": "The specific object is required.",
    }
    if children is not None:
        result["children"] = children
    if direction is not None:
        result["direction"] = direction
    return result


def test_same_object_cross_direction_and_ancestor_deduplication(tmp_path):
    paper = {
        "id": "work",
        "technical_details": {
            "benchmarks": [
                {"id": "one", "taxonomy": ["gen", {"node": "gen-child", "reason": "Reason", "order": 0}]},
                {"id": "two", "taxonomy": ["understand"]},
            ]
        },
    }
    source(
        tmp_path,
        "benchmarks",
        [node("gen", [node("gen-child")], "generation"), node("understand", direction="understanding")],
    )
    tree, issues = parse_taxonomy(tmp_path, [paper])
    assert not issues
    assert tree["cross_direction"]["benchmarks"] == []
    assert tree["tabs"][0]["nodes"][0]["counts"] == {"objects": 1, "papers": 1}
    assert tree["tabs"][0]["counts"] == {"objects": 2, "papers": 1}
    paper["technical_details"]["benchmarks"][0]["taxonomy"].append("understand")
    tree, issues = derive_memberships(tree, [paper])
    assert not issues
    assert tree["cross_direction"]["benchmarks"] == [{"paper": "work", "benchmark": "one"}]
    assert len(tree["reverse"]["work"]) == 4


def test_dataset_subset_direction_independence_and_paper_only_links(tmp_path):
    paper = {
        "id": "work",
        "technical_details": {
            "datasets": [{"id": "first", "taxonomy": ["gen"]}, {"id": "second", "taxonomy": ["understand"]}]
        },
    }
    source(
        tmp_path,
        "datasets",
        [node("gen", direction="generation"), node("understand", direction="understanding")],
    )
    tree, errors = parse_taxonomy(tmp_path, [paper])
    assert not errors and not tree["cross_direction"]["datasets"]
    assert tree["tabs"][0]["counts"] == {"objects": 2, "papers": 1}
    paper["taxonomy"] = ["gen"]
    _, errors = derive_memberships(tree, [paper])
    assert any("type" in err.message for err in errors)


@pytest.mark.parametrize(
    "nodes",
    [[node("same"), node("same")], [{"id": "invalid"}], [{**node("old"), "members": [{"paper": "work"}]}]],
)
def test_rejects_structurally_invalid_nodes(tmp_path, nodes):
    source(tmp_path, "generation", nodes)
    _, errors = parse_taxonomy(tmp_path)
    assert errors


def test_rejects_duplicate_and_dangling_placements(tmp_path):
    source(tmp_path, "generation", [node("one")])
    tree, errors = parse_taxonomy(
        tmp_path, [{"id": "paper", "taxonomy": ["one", {"node": "one"}, "unknown"]}]
    )
    assert len(errors) == 2
    assert "Duplicate" in errors[0].message and "Unknown" in errors[1].message
    assert tree["tabs"][0]["counts"]["papers"] == 1


def test_alias_cycle_rejected_without_traversal(tmp_path):
    source(tmp_path, "generation", [node("one")])
    (tmp_path / "data/taxonomy/generation/theme.yaml").write_text("nodes: &cycle [*cycle]")
    _, errors = parse_taxonomy(tmp_path)
    assert any("anchors or aliases" in error.message for error in errors)


def test_taxonomy_symlink_and_deep_source_fail_closed(tmp_path):
    source(tmp_path, "generation", [node("one")])
    path = tmp_path / "data/taxonomy/generation/theme.yaml"
    external = tmp_path / "external.yaml"
    external.write_text("nodes: []")
    path.unlink()
    path.symlink_to(external)
    source(tmp_path, "understanding", [node("two")])
    (tmp_path / "data/taxonomy/understanding/theme.yaml").write_bytes(b"x: " + b"[" * 40 + b"0" + b"]" * 40)
    tree, errors = parse_taxonomy(tmp_path)
    assert not tree["tabs"] and len(errors) == 2


def test_rejects_nonstring_resource_direction(tmp_path):
    source(tmp_path, "datasets", [node("invalid", direction=["generation"])])
    _, errors = parse_taxonomy(tmp_path)
    assert any(e.field.endswith(".direction") and "generation" in e.message for e in errors)


def test_membership_is_rederived_after_paper_overlay(catalog_data):
    catalog, vocab = deepcopy(catalog_data)
    paper = next(p for p in catalog["papers"] if p["id"] == "worldrender")
    assert not validate_catalog(catalog, vocab)
    paper["taxonomy"] = ["missing-node"]
    assert any(
        e.code == "taxonomy" and e.file.endswith("worldrender.yaml") for e in validate_catalog(catalog, vocab)
    )


def test_renaming_and_moving_nodes_preserves_paper_facts(tmp_path):
    paper = {"id": "work", "taxonomy": [{"node": "stable", "reason": "A reason"}]}
    baseline = deepcopy(paper)
    source(tmp_path, "generation", [node("stable")])
    first, errors = parse_taxonomy(tmp_path, [paper])
    assert not errors
    new = node("stable")
    new["title"] = "New display name"
    source(tmp_path, "generation", [node("parent", [new])])
    second, errors = parse_taxonomy(tmp_path, [paper])
    assert not errors and first != second
    assert paper == baseline
    assert second["tabs"][0]["nodes"][0]["all_members"] == [{"paper": "work"}]


def test_exact_protocol_and_cross_paper_dataset_references(catalog_data):
    catalog, vocabulary = deepcopy(catalog_data)
    target = next(p for p in catalog["papers"] if p["id"] == "worldrender")
    source_paper = next(p for p in catalog["papers"] if p["id"] != "worldrender")
    evidence = {
        "source": source_paper["verification"]["source"],
        "location": "Synthetic test only",
        "checked": source_paper["verification"]["checked"],
    }
    source_paper.setdefault("module_coverage", {})["evaluations"] = {
        "status": "partial",
        "scope": ["full_text"],
        "evidence": evidence,
    }
    source_paper.setdefault("technical_details", {}).setdefault("datasets", []).append(
        {"id": "local-corpus", "name": "Local test corpus"}
    )
    source_paper.setdefault("technical_details", {})["evaluations"] = [
        {
            "protocol": {
                "paper": "worldrender",
                "benchmark": target["technical_details"]["benchmarks"][0]["id"],
            },
            "datasets": ["local-corpus"],
            "dataset_refs": [
                {"paper": "worldrender", "dataset": target["technical_details"]["datasets"][0]["id"]}
            ],
            "evidence": evidence,
        }
    ]
    assert not validate_catalog(catalog, vocabulary)
    first = source_paper["technical_details"]["evaluations"][0]
    second = {
        **first,
        "dataset_refs": [
            {"paper": "worldrender", "dataset": target["technical_details"]["datasets"][1]["id"]}
        ],
    }
    source_paper["technical_details"]["evaluations"].append(second)
    # Two exact evaluation contexts can share one source location.
    assert not validate_catalog(catalog, vocabulary)
    second["dataset_refs"] = [
        *first["dataset_refs"],
        {"paper": source_paper["id"], "dataset": "local-corpus"},
    ]
    errors = validate_catalog(catalog, vocabulary)
    assert any(
        e.code == "duplicate" and e.field == "technical_details.evaluations.1.dataset_refs" for e in errors
    )
    assert any(e.code == "duplicate" and e.field == "technical_details.evaluations.1" for e in errors)
    source_paper["technical_details"]["evaluations"].pop()
    source_paper["technical_details"]["evaluations"][0]["protocol"]["benchmark"] = target[
        "technical_details"
    ]["datasets"][0]["id"]
    assert any(
        e.code == "reference" and e.field == "technical_details.evaluations.0.protocol"
        for e in validate_catalog(catalog, vocabulary)
    )


def test_duplicate_protocol_ids_are_rejected(catalog_data):
    catalog, vocabulary = deepcopy(catalog_data)
    paper = next(p for p in catalog["papers"] if p["id"] == "worldrender")
    paper["technical_details"]["benchmarks"].append(
        {**paper["technical_details"]["benchmarks"][0], "name": "Different protocol with duplicated ID"}
    )
    assert any(
        e.code == "duplicate" and e.field == "technical_details.benchmarks.1.id"
        for e in validate_catalog(catalog, vocabulary)
    )


@pytest.mark.parametrize("other", ["generation", "understanding"])
def test_application_overlap_requires_the_same_object(tmp_path, other):
    source(tmp_path, "datasets", [node("usage", direction="applications"), node("origin", direction=other)])
    datasets = [{"id": "one", "taxonomy": ["usage"]}, {"id": "two", "taxonomy": ["origin"]}]
    papers = [{"id": "work", "technical_details": {"datasets": datasets}}]
    tree, issues = parse_taxonomy(tmp_path, papers)
    assert not issues and not tree["cross_direction"]["datasets"]
    datasets[0]["taxonomy"].append("origin")
    tree, issues = derive_memberships(tree, papers)
    assert not issues
    assert tree["cross_direction"]["datasets"] == [{"paper": "work", "dataset": "one"}]


def test_markdown_references_and_compact_agent_context(tmp_path):
    from cwm.catalog.taxonomy import taxonomy_context, taxonomy_navigation
    from cwm.catalog.taxonomy_markdown import rendered_content

    image = tmp_path / "site" / "diagram.svg"
    image.parent.mkdir()
    image.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"/>')
    source(
        tmp_path,
        "generation",
        [
            {
                "id": "root",
                "title": "Root",
                "content": "Ancestor distinction.",
                "children": [
                    {
                        "id": "child",
                        "title": "Child",
                        "content": "First **paragraph**. [A work](paper:work) and [Later](topic:later).\n\n"
                        "![Diagram](diagram.svg)\n\n`[Example](paper:absent)`\n\n| A | B |\n|---|---|\n| 1 | 2 |",
                    },
                    {"id": "empty", "title": "No prose", "content": ""},
                ],
            }
        ],
    )
    source(tmp_path, "understanding", [{"id": "later", "title": "Later"}])
    # Review can inspect trusted definitions without a complete catalog.
    tree, errors = parse_taxonomy(tmp_path)
    assert not errors
    _, errors = parse_taxonomy(tmp_path, [])
    assert any("paper:work" in e.message and "child" in e.field for e in errors)
    papers = [{"id": "work"}]
    tree, errors = parse_taxonomy(tmp_path, papers)
    assert not errors and not tree["reverse"]
    assert tree["tabs"][0]["nodes"][0]["counts"]["papers"] == 0
    nav = taxonomy_navigation(tree)
    assert nav["child"] == {
        "id": "child",
        "title": "Child",
        "tab": "generation",
        "parent": "root",
        "depth": 1,
        "direction": "generation",
    }
    assert all("content" not in row for row in nav.values())
    context = taxonomy_context(tree, "child")
    assert context["ancestors"][-1]["content"] == "Ancestor distinction."
    assert context["node"]["content"].startswith("First **paragraph**")
    rendered = rendered_content(tree, papers, tmp_path / "site")["nodes"]
    assert "empty" not in rendered
    assert 'href="index.html?paper=work"' in rendered["child"]
    assert 'data-detail="work"' in rendered["child"]
    assert "mode=taxonomy&amp;tab=understanding&amp;node=later" in rendered["child"]
    assert "<strong>paragraph</strong>" in rendered["child"]
    assert '<img src="diagram.svg"' in rendered["child"]
    assert "taxonomy-table-scroll" in rendered["child"]
    assert "paper:absent" in rendered["child"]
    assert "content" in tree["tabs"][0]["nodes"][0]["children"][0]


@pytest.mark.parametrize(
    "content",
    [
        "[Broken](topic:missing)",
        "[Bad](javascript:alert(1))",
        "[Bad](file:///etc/passwd)",
        "![Remote](https://example.org/image.png)",
        "![Traversal](../diagram.svg)",
        "![Missing](missing.png)",
    ],
)
def test_taxonomy_unsafe_or_broken_links(content, tmp_path):
    source(tmp_path, "generation", [{"id": "root", "title": "Root", "content": content}])
    _, errors = parse_taxonomy(tmp_path)
    assert errors and all("root.content" in e.field for e in errors)


def test_markup_escapes_html_and_code(tmp_path):
    from cwm.catalog.taxonomy_markdown import render_markdown

    content = "<script>alert(1)</script>\n\n```\n[Example](paper:missing)\n```\n\n~~old~~"
    html = render_markdown(content, papers=set(), topics={}, site_root=tmp_path)
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert "<code>" in html and "paper:missing" in html
    assert "<s>old</s>" in html
