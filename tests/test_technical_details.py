"""Exercise the technical source models and their actual query projections."""

import copy
import json
import subprocess
import sys

import pytest
from jsonschema import Draft202012Validator
from pydantic import ValidationError

from cwm.catalog.core import decode_paper_yaml, validate_catalog
from cwm.catalog.coverage import changed_module_fields, transition_errors
from cwm.catalog.facts import vocabulary_issues
from cwm.catalog.fields import field_catalog, source_fields
from cwm.catalog.format_papers import format_paper
from cwm.catalog.schema import load_schema
from cwm.catalog.vocabularies import vocabularies
from cwm.intake.proposals import check_replacement
from cwm.schema import Paper, PaperFacts
from cwm.schema.details import REPORTED_FIELDS, TECHNICAL_GROUPS

EVIDENCE = {"source": "https://example.org/method", "location": "Sections 3–4", "checked": "2026-12-20"}
PARTIAL = {"status": "partial", "scope": ["full_text"], "evidence": EVIDENCE}


def technical_fixture(identifier="positive"):
    return {
        "id": identifier,
        "title": "Fixture",
        "short_title": "Fixture",
        "authors": [],
        "published": None,
        "date_basis": "unknown",
        "tldr": "Synthetic query fixture",
        "verification": {"basis": "primary_metadata", "checked": "2026-12-20", "source": EVIDENCE["source"]},
        "added": "2026-12-20",
        "domains": ["games"],
        "technical_details": {
            "world_states": [
                {
                    "id": "world",
                    "representation": ["program_variables"],
                    "ownership": ["program"],
                    "dynamics": ["learned"],
                    "writeback": "none",
                    "persistence": [
                        {"scope": "active_region", "offscreen_retained": True, "offscreen_evolves": False}
                    ],
                    "observability": [
                        {"observer": "policy", "access": "partial", "model": "policy"},
                        {"observer": "evaluator", "access": "full"},
                    ],
                    "evidence": EVIDENCE,
                }
            ],
            "models": [{"id": "online"}, {"id": "offline"}, {"id": "policy", "roles": ["policy"]}],
            "code_usage": [
                {
                    "role": "transition",
                    "stages": ["interaction"],
                    "world_state": "world",
                    "evidence": EVIDENCE,
                }
            ],
            "proxies": [
                {
                    "id": "depth-map",
                    "source": "engine",
                    "world_states": ["world"],
                    "modalities": ["depth"],
                    "evidence": EVIDENCE,
                }
            ],
            "conditioning": [
                {
                    "target": "online",
                    "signal": "depth",
                    "stages": ["inference"],
                    "timing": "online",
                    "proxy": "depth-map",
                    "injection_methods": ["concatenation", "feature_fusion"],
                    "evidence": EVIDENCE,
                },
                {
                    "target": "offline",
                    "signal": "depth",
                    "stages": ["inference"],
                    "timing": "precomputed",
                    "proxy": "depth-map",
                    "evidence": EVIDENCE,
                },
            ],
            "datasets": [
                {"id": "public", "name": "Public", "access": "public"},
                {"id": "private", "name": "Private", "access": "private"},
            ],
            "training": {
                "stages": [
                    {
                        "id": "mixed",
                        "models": ["online"],
                        "methods": ["step_distillation"],
                        "data": [{"dataset": "public"}, {"dataset": "private"}],
                    },
                    {
                        "id": "frozen",
                        "models": ["offline"],
                        "parameter_updates_by_model": [{"model": "offline", "methods": ["frozen"]}],
                    },
                ]
            },
            "evaluations": [
                {
                    "suite": "Actual",
                    "role": "used",
                    "comparisons": [{"label": "Baseline"}],
                    "evidence": EVIDENCE,
                },
                {
                    "suite": "Proposed",
                    "role": "proposed",
                    "comparisons": [{"label": "Only Mentioned"}],
                    "evidence": EVIDENCE,
                },
            ],
        },
        "module_coverage": {
            module: copy.deepcopy(PARTIAL)
            for module in (
                "classification",
                "code",
                "models",
                "world_states",
                "proxies",
                "conditioning",
                "training",
                "datasets",
                "evaluations",
            )
        },
    }


def test_python_values_schema_and_directory_agree():
    vocab = vocabularies()
    assert not list(vocabulary_issues(vocab))
    fields = source_fields()
    for name, vocabulary in vocab["vocabularies"].items():
        assert set(vocabulary["values"]) == {
            option
            for field in fields.values()
            if field.get("vocabulary") == name
            for option in field["options"]
        }
    assert fields["domains"]["options"] == list(vocab["vocabularies"]["work_domain"]["values"])
    assert fields["technical_details.datasets.releases.plan"]["vocabulary"] == "release_plan"
    assert fields["technical_details.datasets.scale.qualifier"]["vocabulary"] == "scale_qualifier"
    assert field_catalog()["domains"]["group"] == "Classification"
    for group, modules in TECHNICAL_GROUPS.items():
        for module in modules:
            assert field_catalog()[f"technical_details.{module}"]["group"] == group
    assert all(field_catalog()[f"technical_details.{module}"]["reported"] for module in REPORTED_FIELDS)
    p = technical_fixture()
    assert Paper.model_validate(p).model_dump() == p
    assert Paper.model_validate_json(json.dumps(p)).model_dump() == p
    assert decode_paper_yaml(format_paper(p).encode()) == p
    assert (
        PaperFacts.model_validate(
            {"domains": p["domains"], "technical_details": p["technical_details"]}
        ).model_dump()["technical_details"]
        == p["technical_details"]
    )
    assert Draft202012Validator(load_schema()).is_valid(p)
    bad = copy.deepcopy(p)
    bad["technical_details"]["conditioning"][0]["signal"] = "optical_flow"
    with pytest.raises(ValidationError):
        Paper.model_validate(bad)
    assert not Draft202012Validator(load_schema()).is_valid(bad)


def test_scoped_fact_validation_and_approval_dependency():
    p = technical_fixture()
    vocab = vocabularies()
    assert not validate_catalog({"papers": [p]}, vocab)
    details = p["technical_details"]
    duplicate = copy.deepcopy(details["conditioning"][0])
    duplicate["injection_methods"].reverse()
    duplicate["injection"] = "Different implementation wording."
    details["conditioning"].append(duplicate)
    assert any(
        e.code == "duplicate" and "conditioning" in e.field for e in validate_catalog({"papers": [p]}, vocab)
    )
    details["conditioning"].pop()
    details["world_states"][0]["persistence"][0]["offscreen_retained"] = False
    details["world_states"][0]["persistence"][0]["offscreen_evolves"] = True
    details["proxies"][0]["world_states"] = ["missing"]
    codes = {e.code for e in validate_catalog({"papers": [p]}, vocab)}
    assert {"contradiction", "reference"} <= codes
    before = technical_fixture()
    before["module_coverage"]["conditioning"]["status"] = "reviewed"
    before["module_coverage"]["classification"]["status"] = "reviewed"
    before["module_coverage"]["proxies"]["status"] = "reviewed"
    after = copy.deepcopy(before)
    after["domains"] = ["video"]
    after["technical_details"]["world_states"][0]["writeback"] = "direct"
    after["technical_details"]["proxies"][0]["representation"] = "Modified"
    assert changed_module_fields(before, after, "classification") == ["domains"]
    assert "technical_details.world_states" in changed_module_fields(before, after, "proxies")
    assert "technical_details.proxies" in changed_module_fields(before, after, "conditioning")
    assert len(transition_errors(before, after)) == 3


QUERIES = {
    'any("explicit_state" in w.representation and "learned" in w.dynamics and w.writeback == "none" for w in technical_details.world_states)': [
        "positive"
    ],
    "any(p.offscreen_retained == True and p.offscreen_evolves == False for p in world_persistence)": [
        "positive"
    ],
    "any(p.offscreen_evolves == True for p in world_persistence)": ["split"],
    'any(o.observer == "policy" and o.access == "partial" for o in world_observability)': ["positive"],
    'any(o.observer == "policy" and o.access == "full" for o in world_observability)': ["split"],
    'any(c.target == "online" and c.timing == "online" and c.signal == "depth" for c in technical_details.conditioning)': [
        "positive"
    ],
    'any(c.target == "offline" and c.timing == "precomputed" and c.signal == "depth" for c in technical_details.conditioning)': [
        "positive"
    ],
    'any(c.target == "online" and c.timing == "precomputed" for c in technical_details.conditioning)': [
        "split"
    ],
    'any("public" in s.data_accesses and "private" in s.data_accesses for s in technical_details.training.stages)': [
        "positive"
    ],
    'any("distillation" in s.methods for s in technical_details.training.stages)': ["positive"],
    'any(u.stage == "frozen" and u.model == "offline" and "frozen" in u.methods for u in training_model_updates)': [
        "positive"
    ],
    '"Baseline" in baselines': ["positive"],
    '"Only Mentioned" in baselines': [],
    'not any(o.observer == "evaluator" and o.access == "full" for o in world_observability)': [],
    'not any(o.world_state == "a" and o.observer == "evaluator" and o.access == "full" for o in world_observability)': [
        "positive",
        "split",
    ],
    'not any(u.model == "online" and "frozen" in u.methods for u in training_model_updates)': [],
    'any(w.writeback != "none" for w in technical_details.world_states)': ["split"],
}


def test_real_cli_and_shared_query_binding(tmp_path, server_url, built_site):
    p = technical_fixture()
    split = technical_fixture("split")
    split["technical_details"]["world_states"] = [
        {
            "id": "a",
            "representation": ["program_variables"],
            "dynamics": ["script"],
            "persistence": [
                {"scope": "observation_view", "offscreen_retained": True, "offscreen_evolves": True}
            ],
            "observability": [
                {"observer": "policy", "access": "full"},
                {"observer": "evaluator", "access": "partial"},
            ],
        },
        {"id": "b", "representation": ["neural_state"], "dynamics": ["learned"], "writeback": "direct"},
    ]
    split["technical_details"]["conditioning"] = [
        {"target": "online", "signal": "depth", "timing": "precomputed", "stages": ["inference"]}
    ]
    split["technical_details"]["training"] = {
        "stages": [
            {"id": "private", "models": ["online"], "data": [{"dataset": "private"}]},
            {"id": "public", "models": ["online"], "data": [{"dataset": "public"}]},
        ]
    }
    split["technical_details"].pop("evaluations")
    unknown = technical_fixture("unknown")
    unknown["title"] = "Unreported"
    unknown["technical_details"] = {"world_states": [{"id": "uncertain", "writeback": "unknown"}]}
    # Keep this raw fixture separate from validation tests; it includes intentionally sparse rows.
    data = {"papers": [p, split, unknown]}
    for filename, value in (
        ("papers.json", data),
        ("vocabularies.json", vocabularies()),
        ("fields.json", field_catalog()),
    ):
        (tmp_path / filename).write_text(json.dumps(value))
    for expression, expected in QUERIES.items():
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "cwm",
                "query",
                "--catalog",
                str(tmp_path / "papers.json"),
                "--ids",
                expression,
            ],
            text=True,
            capture_output=True,
            check=True,
        )
        response = json.loads(result.stdout)
        assert response["papers"] == expected, expression
        if expression == next(iter(QUERIES)):
            assert [(row["paper"], row["id"]) for row in response["matched_facts"]] == [("positive", "world")]
    from urllib.parse import urlencode

    from playwright.sync_api import expect, sync_playwright

    payload = json.loads(
        (built_site / "catalog.js").read_text().removeprefix("window.CWM_CATALOG = ").removesuffix(";\n")
    )
    payload["papers"] = data["papers"]
    command = next(iter(QUERIES))
    with sync_playwright() as tool:
        browser = tool.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.route(
            "**/catalog.js",
            lambda route: route.fulfill(
                content_type="application/javascript",
                body="window.CWM_CATALOG = " + json.dumps(payload) + ";",
            ),
        )
        page.goto(server_url + "/?" + urlencode({"q": command}))
        expect(page.locator(".paper-card")).to_have_count(1)
        expect(page.locator(".paper-card")).to_have_attribute("data-paper", "positive")
        results = page.evaluate(
            """expressions=>Object.fromEntries(expressions.map(text=>{
          const {papers,vocabularies,curation}=CWM_CATALOG;
          const parsed=CWM_QUERY.parse(text,vocabularies,papers,curation);
          return [text,CWM_QUERY.select(papers,vocabularies,parsed,{entity:'papers',curation,papers}).papers.map(p=>p.id)];
        }))""",
            list(QUERIES),
        )
        assert results == QUERIES
        assert page.evaluate(
            """text=>{
          const {papers,vocabularies,curation}=CWM_CATALOG;
          return CWM_QUERY.paperWitnesses(papers[0],CWM_QUERY.parse(text,vocabularies,papers,curation).state,{curation,papers}).map(x=>x.row.id)
        }""",
            command,
        ) == ["world"]
        page.locator(".paper-card a[data-detail]").click()
        for group in TECHNICAL_GROUPS:
            expect(page.locator("#detail-content")).to_contain_text(group)
        page.locator("#detail-dialog .close-dialog").click()
        expect(page.locator("#detail-dialog")).to_be_hidden()
        page.locator('[data-view="table"]').click()
        page.locator("#customize-open").click()
        page.locator("#customize-preset").select_option("Interactive Worlds")
        page.locator("#customize-apply").click()
        expect(page.locator('th[data-field="world_states"]')).to_be_visible()
        expect(page.locator(".research-table tbody tr")).to_have_count(1)
        timing = "technical_details.conditioning.timing"
        page.goto(server_url + "/?" + urlencode({"q": 'id == "positive"', "tags": timing}))
        tags = page.locator(".paper-card .card-tag").all_text_contents()
        assert any("online · Depth · Inference · Online · Proxy depth-map" in tag for tag in tags)
        assert any("offline · Depth · Inference · Precomputed · Proxy depth-map" in tag for tag in tags)
        page.goto(
            server_url + "/?" + urlencode({"q": 'id == "positive"', "layout": "table", "fields": timing})
        )
        cell = page.locator(f'.research-table td[data-field="{timing}"]')
        expect(cell.locator("summary")).to_contain_text("2 associated facts")
        cell.locator("summary").click()
        rows = cell.locator(".bound-fact").all_text_contents()
        assert len(rows) == 2
        assert any("online · Depth · Inference · Online · Proxy depth-map" in row for row in rows)
        assert any("offline · Depth · Inference · Precomputed · Proxy depth-map" in row for row in rows)
        page.goto(server_url + "/?" + urlencode({"compare": "positive,split", "cfields": timing}))
        expect(page.locator("#compare-dialog")).to_be_visible()
        compare = page.locator("#compare-content").inner_text()
        assert "online · Depth · Inference · Online · Proxy depth-map" in compare
        assert "offline · Depth · Inference · Precomputed · Proxy depth-map" in compare
        browser.close()
    alias = 'any(c.signal == "optical_flow" for c in technical_details.conditioning)'
    p["technical_details"]["conditioning"][0]["signal"] = "flow"
    (tmp_path / "papers.json").write_text(json.dumps(data))
    result = subprocess.run(
        [sys.executable, "-m", "cwm", "query", "--catalog", str(tmp_path / "papers.json"), "--ids", alias],
        text=True,
        capture_output=True,
        check=True,
    )
    assert json.loads(result.stdout)["papers"] == ["positive"]


def test_condition_patch_preserves_relation_and_evidence():
    rows = technical_fixture()["technical_details"]["conditioning"]
    proposed = copy.deepcopy(rows[::-1])
    proposed[1]["injection_methods"] = ["cross_attention"]
    check_replacement(rows, proposed, "technical_details.conditioning")
    proposed[1]["target"] = "different-model"
    with pytest.raises(ValueError, match="Removing a conditioning relation"):
        check_replacement(rows, proposed, "technical_details.conditioning")
    proposed = copy.deepcopy(rows)
    del proposed[0]["evidence"]
    with pytest.raises(ValueError, match="complete object"):
        check_replacement(rows, proposed, "technical_details.conditioning")


def test_inherited_configuration_review_and_specific_fact_coverage():
    before = technical_fixture()
    before["technical_details"]["video_generation"] = {
        "models": ["online"],
        "configurations": [{"id": "render"}],
    }
    before["module_coverage"]["technical_details"] = copy.deepcopy(PARTIAL)
    before["technical_details"]["conditioning"][0]["configuration"] = "render"
    before["module_coverage"]["conditioning"]["status"] = "reviewed"
    assert not validate_catalog({"papers": [before]}, vocabularies())
    after = copy.deepcopy(before)
    after["technical_details"]["video_generation"]["models"] = ["offline"]
    assert any(
        e.code == "reference" and "configuration" in e.field
        for e in validate_catalog({"papers": [after]}, vocabularies())
    )
    assert "technical_details.video_generation.models" in changed_module_fields(before, after, "conditioning")
    assert transition_errors(before, after)

    p = technical_fixture()
    del p["module_coverage"]["evaluations"]
    p["technical_details"].pop("evaluations")
    p["technical_details"]["benchmarks"] = [
        {
            "id": "b",
            "name": "Protocol",
            "input": "Prompt",
            "artifact": "Code",
            "checks": "Run",
            "caveat": "Fixture",
            "source": EVIDENCE["source"],
            "stages": ["construction"],
        }
    ]
    p["technical_details"]["acceleration"] = [{"sampling_steps": 4}]
    fields = {e.field for e in validate_catalog({"papers": [p]}, vocabularies()) if e.code == "coverage"}
    assert {"technical_details.benchmarks.0", "technical_details.acceleration.0"} <= fields


def test_code_usage_without_ids_has_stable_relation_matching():
    first = {"role": "scene", "stages": ["construction"], "evidence": EVIDENCE}
    second = {"role": "solver", "stages": ["inference"], "evidence": EVIDENCE}
    other = {"role": "target", "stages": ["evaluation"], "evidence": EVIDENCE}
    check_replacement([first, second], [second, first, other], "technical_details.code_usage")
    with pytest.raises(ValueError, match="Removing a code usage relation"):
        check_replacement([first, second], [second, other], "technical_details.code_usage")
