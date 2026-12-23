"""Public research catalog contracts."""

import copy
import csv
import io
import json
import subprocess
import sys

from playwright.sync_api import sync_playwright

from cwm import ROOT
from cwm.catalog.identifiers import preferred_identifier
from cwm.catalog.schema import load_schema
from cwm.publishing.projection import machine_files


def test_machine_records_are_complete_and_compact(catalog_data, built_site):
    catalog, vocabularies = catalog_data
    index = json.loads((built_site / "index.json").read_text())
    assert "schema_version" not in index and "taxonomy_version" not in index
    assert index["paper_count"] == len(index["papers"]) == len(catalog["papers"])
    assert index["module_coverage"] == catalog["module_coverage"]
    assert all(sum(counts.values()) == index["paper_count"] for counts in index["module_coverage"].values())
    assert len({p["id"] for p in index["papers"]}) == index["paper_count"]
    assert json.loads((built_site / "vocabularies.json").read_text()) == vocabularies
    assert json.loads((built_site / "curation.json").read_text()) == catalog["curation"]
    assert not (built_site / "taxonomy.json").exists()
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
    assert set(catalog["curation"]["reverse"]) < set(by_id)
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
    assert machine_files(*catalog_data)["index.json"]["publication"] == "preview"


def test_compact_index_accepts_sparse_structured_data(catalog_data):
    catalog, vocabularies = copy.deepcopy(catalog_data)
    paper = catalog["papers"][0]
    paper.setdefault("technical_details", {})["datasets"] = [
        {"id": "corpus", "name": "Only the name is established"}
    ]
    entry = machine_files(catalog, vocabularies)["index.json"]["papers"][0]
    assert entry["dataset_count"] == 1
    assert "public_data" not in entry


def test_exact_object_reference_index(catalog_data):
    catalog, vocabulary = copy.deepcopy(catalog_data)
    defining = next(p for p in catalog["papers"] if p.get("technical_details", {}).get("benchmarks"))
    protocol = defining["technical_details"]["benchmarks"][0]
    dataset_paper = next(p for p in catalog["papers"] if p.get("technical_details", {}).get("datasets"))
    dataset = dataset_paper["technical_details"]["datasets"][0]
    using = next(p for p in catalog["papers"] if p["id"] not in (defining["id"], dataset_paper["id"]))
    evidence = {"source": "https://example.org/paper", "location": "Section 4", "checked": "2026-12-20"}
    using.setdefault("technical_details", {}).setdefault("datasets", []).append(
        {"id": "local-corpus", "name": "Local dataset"}
    )
    context = {
        "suite": protocol["name"],
        "evidence": evidence,
        "role": "used",
        "protocol": {"paper": defining["id"], "benchmark": protocol["id"]},
        "datasets": ["local-corpus"],
        "dataset_refs": [{"paper": dataset_paper["id"], "dataset": dataset["id"]}],
    }
    using.setdefault("technical_details", {})["evaluations"] = [
        {"suite": protocol["name"], "evidence": evidence},  # a name alone does not resolve the object
        context,
    ]
    objects = machine_files(catalog, vocabulary)["index.json"]["objects"]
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
    objects = machine_files(catalog, vocabulary)["index.json"]["objects"]
    local = next(
        row for row in objects["datasets"] if row["paper"] == using["id"] and row["dataset"] == "local-corpus"
    )
    assert local["evaluated_by"] == [{"paper": using["id"], **context}]
    # Explicit proposed protocols remain discoverable without claiming actual use.
    proposal = {**context, "role": "proposed"}
    using.setdefault("technical_details", {})["evaluations"] = [proposal]
    index = machine_files(catalog, vocabulary)["index.json"]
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
    machine = machine_files(catalog, vocabularies)
    reverse = machine["comparisons.json"]
    assert machine["index.json"]["comparison_index"] == "comparisons.json"
    assert reverse["source_count"] == 1
    assert reverse["entries"][0]["target_id"] == target["id"]
    assert "target_id" not in reverse["entries"][1] and "target_id" not in reverse["entries"][2]
    assert reverse["by_reference"][f"arxiv:{preferred_identifier(target, 'arxiv')}"] == [0]
    assert reverse["by_suite"]["Other test"] == [2]
    assert reverse["entries"][2]["evaluation_evidence"]["location"] == "Table 2"
    assert all(row["source_id"] == source["id"] for row in reverse["entries"])


def query_cli(built_site, command, *options):
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "cwm",
            "query",
            "--catalog",
            str(built_site / "papers.json"),
            *options,
            command,
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def test_agent_queries_and_exports(catalog_data, built_site):
    catalog, vocabularies = catalog_data
    papers = catalog["papers"]
    # Match against independent predicates, with no frozen global count or order.
    cases = {
        "code.linked == True": lambda p: any(r["kind"] == "code" for r in p.get("resources", [])),
        "data.linked == True and weights.linked == True": lambda p: (
            {"data", "weights"} <= {r["kind"] for r in p.get("resources", [])}
        ),
        "public_data == True": lambda p: any(
            d.get("access") == "public" for d in p.get("technical_details", {}).get("datasets", [])
        ),
        'any(d.coverage == "partial" for d in technical_details.datasets)': lambda p: any(
            d.get("coverage") == "partial" for d in p.get("technical_details", {}).get("datasets", [])
        ),
        '"closed_loop" in technical_details.interaction': lambda p: (
            "closed_loop" in p.get("technical_details", {}).get("interaction", [])
        ),
        "https://arxiv.org/pdf/2612.11702v1.pdf#page=3": lambda p: p["id"] == "worldrender",
    }
    for command, predicate in cases.items():
        response = json.loads(query_cli(built_site, command))
        ids = {p["id"] for p in response["papers"]}
        assert ids == {p["id"] for p in papers if predicate(p)}, command
        assert response["count"] == len(ids)
        assert response["catalog_count"] == len(papers)
        assert response["coverage_note"]
        assert all(p["verification"]["source"].startswith("https://") for p in response["papers"])
        rows = csv.DictReader(io.StringIO(query_cli(built_site, command, "--format", "csv")))
        assert {r["id"] for r in rows} == ids
        assert len(
            [
                line
                for line in query_cli(built_site, command, "--format", "bibtex").splitlines()
                if line.startswith("@")
            ]
        ) == len(ids)
    for tab in catalog["curation"]["tabs"]:
        # All nodes have independent source/derived membership tests. Exercise a
        # CLI invocation per tab here, including descendant expansion.
        node = tab["nodes"][0]
        response = json.loads(query_cli(built_site, "", "--node", node["id"], "--ids"))
        assert set(response["papers"]) == {m["paper"] for m in node["all_members"]}


def test_website_cli_and_exports_share_ids(server_url, built_site):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(accept_downloads=True)
        node = json.loads((built_site / "curation.json").read_text())["tabs"][0]["nodes"][0]["id"]
        for command in ["public_data == True", "code.linked == True", f'"{node}" in taxonomy_nodes']:
            expected = json.loads(query_cli(built_site, command, "--ids"))["papers"]
            page.goto(server_url)
            page.locator("#search").fill(command)
            page.locator("#search").press("Enter")
            page.wait_for_function(
                '(n) => document.querySelectorAll(".paper-card").length===n', arg=len(expected)
            )
            ids = page.locator(".paper-card").evaluate_all("nodes=>nodes.map(node=>node.dataset.paper)")
            assert ids == expected
            if not page.locator("#export-csv").is_visible():
                page.locator(".export-menu summary").click()
            with page.expect_download() as event:
                page.locator("#export-csv").click()
            with event.value.path().open() as stream:
                assert [r["id"] for r in csv.DictReader(stream)] == expected
        browser.close()


def test_exact_curated_objects_across_browser_cli_and_exports(server_url, built_site):
    from urllib.parse import urlencode

    curation = json.loads((built_site / "curation.json").read_text())
    from cwm.publishing.render import curation_nodes

    datasets = next(tab for tab in curation["tabs"] if tab["id"] == "datasets")
    node = next(
        item for item, _ in curation_nodes(datasets["nodes"]) if item["id"] == "generation-paired-data"
    )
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
            cli = json.loads(query_cli(built_site, command, "--entity", "datasets", "--ids"))
            assert {(row["paper"], row["id"]) for row in cli["objects"]} == members
            assert cli["count"] == len(members)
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
    response = json.loads(query_cli(tmp_path, command))
    assert [p["id"] for p in response["papers"]] == [positive["id"]]
    assert response["papers"][0]["technical_details"]["conditioning"][0]["evidence"] == evidence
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
        assert [p["id"] for p in json.loads(query_cli(tmp_path, joined))["papers"]] == [positive["id"]]
        page.goto(server_url + "/?" + urlencode({"q": joined, "layout": "table", "fields": "data"}))
        page.locator('.research-table td[data-field="data"] .matrix-cell-more > summary').click()
        dataset = page.locator(".research-table .dataset-entry").first.inner_text()
        assert "actual training subset" in dataset
        assert "unrelated release subset" not in dataset
        browser.close()
