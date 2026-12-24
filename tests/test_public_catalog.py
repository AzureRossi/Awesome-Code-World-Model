"""Public research catalog contracts."""

import copy
import csv
import json

from playwright.sync_api import sync_playwright

from cwm import ROOT
from cwm.catalog.identifiers import preferred_identifier
from cwm.catalog.schema import load_schema
from cwm.publishing.export import build_json_indexes


def test_machine_records_are_complete_and_compact(catalog_data, built_site):
    catalog, vocabularies = catalog_data
    index = json.loads((built_site / "index.json").read_text())
    assert "schema_version" not in index and "taxonomy_version" not in index
    assert index["paper_count"] == len(index["papers"]) == len(catalog["papers"])
    assert index["module_coverage"] == catalog["module_coverage"]
    assert all(sum(counts.values()) == index["paper_count"] for counts in index["module_coverage"].values())
    assert len({p["id"] for p in index["papers"]}) == index["paper_count"]
    assert json.loads((built_site / "vocabularies.json").read_text()) == vocabularies
    assert json.loads((built_site / "taxonomy.json").read_text()) == catalog["taxonomy"]
    schema = json.loads((built_site / "schema.json").read_text())
    assert schema == load_schema()
    assert "x_schema_version" not in schema
    by_id = {p["id"]: p for p in catalog["papers"]}
    for kind in ("benchmarks", "datasets"):
        singular = kind[:-1]
        expected = {
            (p["id"], row["id"])
            for p in catalog["papers"]
            for row in p.get("technical_details", {}).get(kind, [])
        }
        assert {(row["paper"], row[singular]) for row in index["objects"][kind]} == expected
        assert len(index["objects"][kind]) == len(expected) == index[singular + "_count"]
    assert set(catalog["taxonomy"]["reverse"]) < set(by_id)
    for entry in index["papers"]:
        paper = by_id[entry["id"]]
        assert "abstract" not in entry and entry["tldr"] == paper["tldr"]
        for field in ("track", "contributions"):
            assert entry.get(field) == paper.get(field)
        assert not {"category", "cross_categories", "classic", "collections"} & entry.keys()
        assert entry["source"] == paper["verification"]["source"]
        assert (entry.get("public_data") is True) == any(
            d.get("access") == "public" for d in paper.get("technical_details", {}).get("datasets", [])
        )
        assert entry["resource_kinds"] == sorted({r["kind"] for r in paper.get("resources", [])})
        assert entry["detail_url"] == f"papers/{paper['id']}.json"
        detail = json.loads((built_site / entry["detail_url"]).read_text())
        snapshots = {k: entry[k] for k in ("github_stars", "github_star_basis", "hf_upvotes") if k in entry}
        assert detail["paper"] == {**paper, **snapshots}
        assert "schema_version" not in detail and "taxonomy_version" not in detail
        assert detail["page_url"] == entry["page_url"] == f"index.html?paper={paper['id']}"
        assert detail["source"] == entry["source"]
    assert (built_site / "index.json").stat().st_size < (built_site / "papers.json").stat().st_size
    assert {p.stem for p in (built_site / "papers").glob("*.json")} == set(by_id)
    assert str(ROOT) not in (built_site / "index.json").read_text()


def test_local_export_is_a_preview(catalog_data):
    assert build_json_indexes(*catalog_data)["index.json"]["publication"] == "preview"


def test_compact_index_accepts_sparse_structured_data(catalog_data):
    catalog, vocabularies = catalog_data
    paper = dict(
        catalog["papers"][0],
        technical_details={"datasets": [{"id": "corpus", "name": "Only the name is established"}]},
    )
    catalog = dict(catalog, papers=[paper])
    entry = build_json_indexes(catalog, vocabularies)["index.json"]["papers"][0]
    assert entry["dataset_count"] == 1
    assert "public_data" not in entry


def test_exact_object_reference_index(catalog_data):
    catalog, vocabulary = catalog_data
    defining, dataset_paper, using = [dict(p, technical_details={}) for p in catalog["papers"][:3]]
    catalog = dict(catalog, papers=[defining, dataset_paper, using])
    protocol = {"id": "protocol", "name": "Example protocol"}
    dataset = {"id": "corpus", "name": "Example corpus"}
    defining["technical_details"]["benchmarks"] = [protocol]
    dataset_paper["technical_details"]["datasets"] = [dataset]
    evidence = {"source": "https://example.org/paper", "location": "Section 4", "checked": "2026-12-20"}
    using["technical_details"]["datasets"] = [{"id": "local-corpus", "name": "Local dataset"}]
    context = {
        "suite": protocol["name"],
        "evidence": evidence,
        "role": "used",
        "protocol": {"paper": defining["id"], "benchmark": protocol["id"]},
        "datasets": ["local-corpus"],
        "dataset_refs": [{"paper": dataset_paper["id"], "dataset": dataset["id"]}],
    }
    using["technical_details"]["evaluations"] = [
        {"suite": protocol["name"], "evidence": evidence},  # a name alone does not resolve the object
        context,
    ]
    objects = build_json_indexes(catalog, vocabulary)["index.json"]["objects"]
    one = next(
        row
        for row in objects["benchmarks"]
        if row["paper"] == defining["id"] and row["benchmark"] == protocol["id"]
    )
    two = next(
        row
        for row in objects["datasets"]
        if row["paper"] == dataset_paper["id"] and row["dataset"] == dataset["id"]
    )
    local = next(
        row for row in objects["datasets"] if row["paper"] == using["id"] and row["dataset"] == "local-corpus"
    )
    assert (
        one["evaluated_by"]
        == two["evaluated_by"]
        == local["evaluated_by"]
        == [{"paper": using["id"], **context}]
    )
    # Projection also deduplicates an exact object key in a single context.
    context["dataset_refs"].append({"paper": using["id"], "dataset": "local-corpus"})
    objects = build_json_indexes(catalog, vocabulary)["index.json"]["objects"]
    local = next(
        row for row in objects["datasets"] if row["paper"] == using["id"] and row["dataset"] == "local-corpus"
    )
    assert local["evaluated_by"] == [{"paper": using["id"], **context}]
    # Explicit proposed protocols remain discoverable without claiming actual use.
    proposal = {**context, "role": "proposed"}
    using["technical_details"]["evaluations"] = [proposal]
    index = build_json_indexes(catalog, vocabulary)["index.json"]
    object_row = next(
        row
        for row in index["objects"]["datasets"]
        if row["paper"] == using["id"] and row["dataset"] == "local-corpus"
    )
    assert "evaluated_by" not in object_row and object_row["proposed_by"] == [
        {"paper": using["id"], **proposal}
    ]
    assert index["benchmark_usage"][protocol["name"]]["evaluated_by"] == []
    assert index["benchmark_usage"][protocol["name"]]["proposed_by"] == [using["id"]]


def test_comparison_reverse_index_links_only_exact_identifiers(catalog_data):
    catalog, vocabularies = copy.deepcopy(catalog_data)
    source = next(p for p in catalog["papers"] if p["id"] == "worldrender")
    target = next(p for p in catalog["papers"] if p["id"] == "solarrenderer")
    catalog["papers"] = [source, target]
    source.pop("technical_details", None)
    target.pop("technical_details", None)
    # Synthetic test facts exercise the public contract; the actual paper drafts
    # are outside the repository and require reviewer approval.
    evidence = {"source": "https://example.org/version1", "location": "Table 1", "checked": "2026-12-19"}
    source.setdefault("technical_details", {})["evaluations"] = [
        {
            "suite": "Example test",
            "role": "used",
            "task": "A",
            "evidence": evidence,
            "comparisons": [
                {
                    "label": "Renderer A",
                    "reference": {"arxiv": preferred_identifier(target, "arxiv")},
                    "result_source": "rerun",
                },
                {"label": target["short_title"]},
            ],
        },
        {
            "suite": "Other test",
            "role": "used",
            "task": "B",
            "evidence": {**evidence, "location": "Table 2"},
            "comparisons": [{"label": "Renderer A v2", "reference": {"doi": "10.1234/unindexed"}}],
        },
    ]
    machine = build_json_indexes(catalog, vocabularies)
    reverse = machine["comparisons.json"]
    assert machine["index.json"]["comparison_index"] == "comparisons.json"
    assert reverse["source_count"] == 1
    assert reverse["entries"][0]["target_id"] == target["id"]
    assert "target_id" not in reverse["entries"][1] and "target_id" not in reverse["entries"][2]
    assert reverse["by_reference"][f"arxiv:{preferred_identifier(target, 'arxiv')}"] == [0]
    assert reverse["by_suite"]["Other test"] == [2]
    assert reverse["entries"][2]["evaluation_evidence"]["location"] == "Table 2"
    assert all(row["source_id"] == source["id"] for row in reverse["entries"])


def test_website_and_exports_share_ids(server_url, built_site):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(accept_downloads=True)
        node = json.loads((built_site / "taxonomy.json").read_text())["tabs"][0]["nodes"][0]["id"]
        for command in ["public_data == True", "code.linked == True", f'"{node}" in taxonomy_nodes']:
            from urllib.parse import urlencode

            page.goto(server_url + "/?" + urlencode({"q": command}))
            page.wait_for_selector(".paper-card")
            expected = page.locator(".paper-card").evaluate_all("nodes=>nodes.map(node=>node.dataset.paper)")
            assert 0 < len(expected) < len(json.loads((built_site / "papers.json").read_text())["papers"])
            if not page.locator("#export-csv").is_visible():
                page.locator(".export-menu summary").click()
            with page.expect_download() as event:
                page.locator("#export-csv").click()
            with event.value.path().open() as stream:
                assert [r["id"] for r in csv.DictReader(stream)] == expected
        browser.close()


def test_exact_curated_objects_across_browser_and_exports(server_url, built_site):
    from urllib.parse import urlencode

    taxonomy = json.loads((built_site / "taxonomy.json").read_text())
    from cwm.publishing.render import topic_nodes

    datasets = next(tab for tab in taxonomy["tabs"] if tab["id"] == "datasets")
    node = next(item for item, _ in topic_nodes(datasets["nodes"]) if item["id"] == "generation-paired-data")
    expected = {(member["paper"], member["dataset"]) for member in node["all_members"] if "dataset" in member}
    worldrender = ("worldrender", "dataset-worldrender-main-training-dataset")
    assert worldrender in expected
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(accept_downloads=True)
        for command, members in [
            (f'"{node["id"]}" in taxonomy_nodes', expected),
            (f'"{worldrender[0]}/dataset/{worldrender[1]}" in objects', {worldrender}),
        ]:
            page.goto(server_url + "/?" + urlencode({"layout": "table", "q": command}))
            expected_ids = {paper for paper, _ in members}
            page.wait_for_selector(".research-table [data-paper]")
            assert (
                set(
                    page.locator(".research-table [data-paper]").evaluate_all(
                        "els=>els.map(el=>el.dataset.paper)"
                    )
                )
                == expected_ids
            )
            if not page.locator("#export-csv").is_visible():
                page.locator(".export-menu summary").click()
            with page.expect_download() as event:
                page.locator("#export-csv").click()
            with event.value.path().open() as stream:
                assert {row["id"] for row in csv.DictReader(stream)} == expected_ids
            page.locator(".export-menu summary").click()
            with page.expect_download() as event:
                page.locator("#export-json").click()
            payload = json.loads(event.value.path().read_text())
            assert {row["id"] for row in payload["papers"]} == expected_ids
        browser.close()


def test_linked_fact_query_parity(catalog_data, server_url, tmp_path):
    from urllib.parse import urlencode

    catalog, vocabularies = copy.deepcopy(catalog_data)
    positive, negative = catalog["papers"][:2]
    evidence = {"source": "https://example.org/v1", "location": "Section 3", "checked": "2026-12-19"}
    for paper in (positive, negative):
        paper.setdefault("technical_details", {})["models"] = [
            {"id": "renderer", "roles": ["renderer"]},
            {"id": "other", "roles": ["critic"]},
        ]
        paper["module_coverage"] = {
            "conditioning": {"status": "partial", "scope": ["full_text"], "evidence": evidence}
        }
    positive.setdefault("technical_details", {})["conditioning"] = [
        {
            "target": "renderer",
            "signal": "depth",
            "role": "input",
            "stages": ["inference"],
            "required": True,
            "evidence": evidence,
        }
    ]
    negative.setdefault("technical_details", {})["conditioning"] = [
        {"target": "renderer", "signal": "depth", "role": "supervision", "stages": ["training"]},
        {"target": "other", "signal": "depth", "role": "input", "stages": ["inference"], "required": True},
    ]
    positive.setdefault("technical_details", {})["datasets"] = [
        {
            "id": "corpus",
            "name": "Training corpus",
            "access": "private",
            "releases": [
                {
                    "subset": "actual training subset",
                    "released": True,
                    "access": "public",
                    "purpose": ["training"],
                    "evidence": evidence,
                },
                {
                    "subset": "unrelated release subset",
                    "released": True,
                    "access": "public",
                    "purpose": ["training"],
                    "evidence": evidence,
                },
            ],
        }
    ]
    positive.setdefault("technical_details", {})["training"] = {
        "stages": [
            {
                "id": "adapt",
                "models": ["renderer"],
                "methods": ["distillation"],
                "data": [{"dataset": "corpus", "subset": "actual training subset"}],
                "evidence": evidence,
            }
        ]
    }
    (tmp_path / "papers.json").write_text(json.dumps(catalog))
    from cwm.catalog.fields import field_catalog

    (tmp_path / "vocabularies.json").write_text(json.dumps(vocabularies))
    (tmp_path / "fields.json").write_text(json.dumps(field_catalog()))
    command = 'any(c.target == "renderer" and c.signal == "depth" and c.role == "input" and "inference" in c.stages and c.required == True for c in technical_details.conditioning)'
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(accept_downloads=True)
        payload = {**catalog, "vocabularies": {**vocabularies, "fields": field_catalog()}}
        page.route(
            "**/catalog.js",
            lambda route: route.fulfill(
                content_type="application/javascript",
                body="window.CWM_CATALOG = " + json.dumps(payload) + ";",
            ),
        )
        page.goto(server_url)
        page.locator("#search").fill(command)
        page.locator("#search").press("Enter")
        page.wait_for_function('document.querySelectorAll(".paper-card").length === 1')
        assert page.locator(".paper-card").first.get_attribute("data-paper") == positive["id"]
        page.locator(".export-menu summary").click()
        with page.expect_download() as event:
            page.locator("#export-json").click()
        exported = json.loads(event.value.path().read_text())
        assert [p["id"] for p in exported["papers"]] == [positive["id"]]
        assert exported["papers"][0]["technical_details"]["conditioning"][0]["evidence"] == evidence
        joined = 'any("distillation" in u.methods and u.access == "public" for u in training_data_uses)'
        page.locator("#search").fill(joined)
        page.locator("#search").press("Enter")
        page.wait_for_function(
            'document.querySelector(".matched-facts")?.textContent.includes("distillation")'
        )
        assert "unrelated release subset" not in page.locator(".matched-facts").inner_text()
        assert page.locator(".paper-card").first.get_attribute("data-paper") == positive["id"]
        page.goto(server_url + "/?" + urlencode({"q": joined, "layout": "table", "fields": "data"}))
        page.locator('.research-table td[data-field="data"] .matrix-cell-more > summary').click()
        dataset = page.locator(".research-table .dataset-entry").first.inner_text()
        assert "actual training subset" in dataset
        assert "unrelated release subset" not in dataset
        browser.close()
