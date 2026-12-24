"""Optional facts preserve object context, evidence and the publication contract."""

from copy import deepcopy

import pytest
from jsonschema import Draft202012Validator

from cwm import ROOT
from cwm.catalog.coverage import COVERAGE_STATUSES, MODULE_FIELDS, coverage_counts
from cwm.catalog.format_papers import format_paper
from cwm.catalog.identifiers import preferred_identifier
from cwm.catalog.loader import load_catalog, read_sources, resource_status
from cwm.catalog.records import resolve_term
from cwm.catalog.schema import load_schema
from cwm.catalog.validate import validate_catalog

EVIDENCE = {
    "source": "https://example.com/paper/v1",
    "location": "Section 3 and Table 2",
    "checked": "2026-12-19",
}


@pytest.fixture
def facts(catalog_data):
    catalog, vocabularies = deepcopy(catalog_data)
    # Keep a realistic verified core. All new facts below
    # are synthetic test fixtures describing one model/stage/subset at a time.
    p = next(
        p
        for p in catalog["papers"]
        if p["id"] not in catalog["taxonomy"]["reverse"]
        and p.get("publications")
        and p.get("resources")
        and p["verification"]["checked"] >= EVIDENCE["checked"]
    )
    p.setdefault("technical_details", {})["models"] = [
        {"id": "renderer", "roles": ["renderer"], "generates": ["rgb"]},
        {"id": "teacher", "roles": ["teacher"]},
    ]
    p.setdefault("technical_details", {})["conditioning"] = [
        {
            "target": "renderer",
            "signal": "depth",
            "stages": ["inference"],
            "role": "input",
            "evidence": EVIDENCE,
        },
        {
            "target": "teacher",
            "signal": "normals",
            "stages": ["training"],
            "role": "supervision",
            "evidence": EVIDENCE,
        },
    ]
    p.setdefault("technical_details", {})["datasets"] = [
        {
            "id": "corpus",
            "name": "Closed training corpus",
            "access": "private",
            "purpose": ["training"],
            "releases": [
                {
                    "subset": "eval",
                    "released": True,
                    "coverage": "partial",
                    "access": "public",
                    "purpose": ["evaluation"],
                    "evidence": EVIDENCE,
                    "scale": [{"value": 2000, "unit": "clips", "qualifier": "exact"}],
                }
            ],
        },
        {
            "id": "pairs",
            "name": "Public paired data",
            "origin": "existing",
            "access": "public",
            "resource": None,
            "purpose": ["training"],
            "scale": [{"minimum": 100, "maximum": 200, "unit": "hours", "qualifier": "range"}],
            "scale_note": "100–200 hours in the original table.",
        },
        {"id": "derived", "name": "Derived set", "parent": "pairs", "paired_with": ["corpus"]},
    ]
    p.setdefault("technical_details", {})["training"] = {
        "stages": [
            {
                "id": "adapt",
                "models": ["renderer"],
                "kind": "finetuning",
                "methods": ["step_distillation"],
                "parameter_updates_by_model": [{"model": "renderer", "methods": ["lora"]}],
                "data_disclosure": "complete",
                "sampling_complete": True,
                "data": [
                    {"dataset": "corpus", "sampling_ratio": 0.6, "ratio_basis": "samples"},
                    {"dataset": "pairs", "sampling_ratio": 0.4, "ratio_basis": "samples"},
                ],
            }
        ]
    }
    p.setdefault("resources", []).append(
        {
            "id": "official_paper",
            "kind": "paper",
            "url": "https://example.com/paper/pdf",
            "provenance": EVIDENCE["source"],
        }
    )
    p["resource_status"] = resource_status(p)
    p["components"] = [
        {
            "id": "train_code",
            "kind": "pretraining",
            "model": "renderer",
            "release": {"applicable": True, "released": False, "plan": "announced", "evidence": EVIDENCE},
        },
        {
            "id": "weights",
            "kind": "weights",
            "model": "renderer",
            "release": {"released": True, "coverage": "full", "access": "gated", "evidence": EVIDENCE},
        },
    ]
    p.setdefault("technical_details", {})["evaluations"] = [
        {
            "suite": "Suite A",
            "version": "v1",
            "task": "Revisit",
            "datasets": ["corpus"],
            "evidence": EVIDENCE,
            "comparisons": [
                {"label": "Baseline – large", "reference": {"arxiv": "2612.11702"}, "result_source": "quoted"}
            ],
        }
    ]
    p["tasks"] = ["observation_rendering"]
    p["track"] = {"primary": "method", "secondary": ["dataset"]}
    p["contributions"] = ["Introduce a method.", "Collect paired observations."]
    p["module_coverage"] = {
        key: {"status": "partial", "scope": ["full_text"], "evidence": EVIDENCE}
        for key in (
            "technical_details",
            "resources",
            "evaluations",
            "classification",
        )
    }
    return catalog, vocabularies, p


def test_schema_and_coverage_are_independent(catalog_data, facts):
    schema = load_schema()
    Draft202012Validator.check_schema(schema)
    assert set(MODULE_FIELDS) == set(schema["$defs"]["ModuleCoverage"]["properties"])
    assert set(COVERAGE_STATUSES) == {
        "unrecorded",
        *schema["$defs"]["ModuleReview"]["properties"]["status"]["enum"],
    }
    assert {field for fields in MODULE_FIELDS.values() for field in fields} == (
        set(schema["properties"])
        - {
            "id",
            "added",
            "verification",
            "module_coverage",
            "author_statements",
            "taxonomy",
            "technical_details",
        }
    ) | {"technical_details." + field for field in schema["$defs"]["TechnicalDetails"]["properties"]}
    baseline, vocabularies = catalog_data
    assert set(vocabularies["vocabularies"]["module_status"]["values"]) == set(COVERAGE_STATUSES) - {
        "unrecorded"
    }
    assert "schema_version" not in baseline and "taxonomy_version" not in baseline
    assert baseline["module_coverage"] == coverage_counts(baseline["papers"])
    assert all(
        sum(counts.values()) == len(baseline["papers"]) for counts in baseline["module_coverage"].values()
    )
    c, t, p = facts
    assert not validate_catalog(c, t)
    assert coverage_counts([p])["technical_details"]["partial"] == 1
    assert coverage_counts([p])["bibliography"]["unrecorded"] == 1
    # A scoped partial review does not give other modules positive coverage.
    assert coverage_counts([p])["bibliography"]["reviewed"] == 0


@pytest.mark.parametrize(
    "release",
    [
        {"released": False, "coverage": "full"},
        {"released": False, "access": "public"},
        {"released": None, "access": "public"},
        {"released": True, "coverage": "partial"},
        {"released": True, "access": "public"},
        {"released": True, "coverage": "full", "access": "public", "plan": "announced", "evidence": EVIDENCE},
        {"applicable": False, "released": False},
        {"applicable": False, "plan": "announced", "evidence": EVIDENCE},
        {"released": False, "plan": "explicitly_not_planned"},
    ],
)
def test_release_contradictions_and_unlocated_plans(facts, release):
    c, t, p = facts
    p["components"][0]["release"] = release
    assert any(
        e.code == "schema" and e.field.startswith("components.0.release") for e in validate_catalog(c, t)
    )


def test_mixed_history_and_plan_are_compatible(facts):
    c, t, p = facts
    p["components"][0]["release"] = {
        "released": True,
        "coverage": "partial",
        "access": "gated",
        "plan": "announced",
        "evidence": EVIDENCE,
    }
    p["components"][1]["release"] = {"applicable": False}
    assert not validate_catalog(c, t)
    p["components"][0]["release"].pop("evidence")
    assert any(e.code == "schema" for e in validate_catalog(c, t))


def test_release_history_is_independent_of_unreachable_resources(facts):
    c, t, p = facts
    p["resources"].append(
        {
            "id": "weights_resource",
            "kind": "weights",
            "url": "https://example.com/weights",
            "provenance": EVIDENCE["source"],
            "role": "official",
            "reachability": "unreachable",
            "checked": "2026-12-19",
            "evidence": EVIDENCE,
        }
    )
    # A source record is normally loaded from YAML, where resource status is derived.
    p["resource_status"]["evidence"].append("https://example.com/weights")
    p["resource_status"]["status"] = "available"
    p["components"][1]["release"]["resource"] = "weights_resource"
    assert not validate_catalog(c, t)
    assert p["components"][1]["release"]["released"] is True
    p["components"][1]["release"]["resource"] = "official_paper"
    assert any(
        e.code == "reference" and e.field == "components.1.release.resource" for e in validate_catalog(c, t)
    )
    del p["resources"][-1]["checked"]
    assert any(e.code == "date" and e.field.startswith("resources.") for e in validate_catalog(c, t))


def test_references_must_resolve_to_correct_type_and_context(facts):
    c, t, p = facts
    p["technical_details"]["conditioning"][0]["target"] = "corpus"  # dataset, not a model
    p["technical_details"]["training"]["stages"][0]["data"][0]["subset"] = "not_defined"
    p["technical_details"]["training"]["stages"][0]["models"] = ["unregistered"]
    p["components"][0]["release"]["resource"] = "renderer"
    p["technical_details"]["evaluations"][0]["datasets"] = ["teacher"]
    p["technical_details"]["datasets"][1]["parent"] = "derived"
    p.setdefault("technical_details", {})["proxies"] = [{"id": "proxy", "model": "unregistered"}]
    p["technical_details"]["conditioning"][1].update(proxy="proxy", target="renderer")
    fields = {e.field for e in validate_catalog(c, t) if e.code == "reference"}
    assert {
        "technical_details.conditioning.0.target",
        "technical_details.training.stages.0.data.0.subset",
        "technical_details.training.stages.0.models",
        "components.0.release.resource",
        "technical_details.evaluations.0.datasets",
        "technical_details.datasets.1.parent",
        "technical_details.datasets.2.parent",
        "technical_details.proxies.0.model",
    } <= fields


def test_duplicate_local_ids_and_relations(facts):
    c, t, p = facts
    p["technical_details"]["models"].append({"id": "corpus", "roles": ["renderer"]})
    p["technical_details"]["conditioning"].append(
        {**p["technical_details"]["conditioning"][0], "note": "Alternative description"}
    )
    p["technical_details"]["training"]["stages"][0]["data"].append(
        {"dataset": "pairs", "sampling_ratio": 0.1, "ratio_basis": "samples"}
    )
    p["technical_details"]["evaluations"][0]["comparisons"].append(
        {**p["technical_details"]["evaluations"][0]["comparisons"][0], "evidence": EVIDENCE}
    )
    p["technical_details"]["datasets"][0]["releases"].append(
        {**p["technical_details"]["datasets"][0]["releases"][0], "access": "gated"}
    )
    fields = {e.field for e in validate_catalog(c, t) if e.code == "duplicate"}
    assert {
        "technical_details.models.2.id",
        "technical_details.conditioning.2",
        "technical_details.training.stages.0.data.2",
        "technical_details.evaluations.0.comparisons.1",
        "technical_details.datasets.0.releases.1",
    } <= fields


def test_sampling_distributions_only_checked_when_complete_and_same_basis(facts):
    c, t, p = facts
    stage = p["technical_details"]["training"]["stages"][0]
    stage["data"][0]["sampling_ratio"] = 0.3
    assert any(e.code == "ratio" for e in validate_catalog(c, t))
    stage["data"][0]["ratio_basis"] = "sampling_probability"
    assert not validate_catalog(c, t)
    stage["data"][0]["ratio_basis"] = "samples"
    stage["sampling_complete"] = False
    assert not validate_catalog(c, t)
    stage["data"][0].pop("ratio_basis")
    assert any(e.code == "schema" for e in validate_catalog(c, t))


def test_evaluation_subset_does_not_establish_training_access(facts):
    c, t, p = facts
    use = p["technical_details"]["training"]["stages"][0]["data"][0]
    assert not validate_catalog(c, t)  # Private training corpus with a public evaluation release.
    use["subset"] = "eval"
    assert any(
        e.code == "contradiction" and e.field == "technical_details.training.stages.0.data.0"
        for e in validate_catalog(c, t)
    )
    del use["subset"]
    p["technical_details"]["datasets"][0]["purpose"] = ["evaluation"]
    assert any(
        e.code == "contradiction" and e.field == "technical_details.training.stages.0.data.0"
        for e in validate_catalog(c, t)
    )


def test_canonical_doi_and_resource_url_uniqueness(facts):
    c, t, p = facts
    p["publications"].insert(0, {"type": "journal", "doi": "10.1000/V2.Example"})
    assert not validate_catalog(c, t)
    p["identifiers"] = {"doi": ["10.1000/v2.example"]}
    assert any(e.code == "duplicate" for e in validate_catalog(c, t))
    del p["identifiers"]
    other = next(record for record in c["papers"] if record["id"] != p["id"] and record.get("publications"))
    other["publications"].insert(0, {"type": "journal", "doi": "10.1000/V2.EXAMPLE"})
    assert any(e.field == "publications.0.doi" and e.code == "duplicate" for e in validate_catalog(c, t))
    p["resources"].append({**p["resources"][0], "id": "second_resource", "kind": "project"})
    assert any(e.field == "resources" and e.code == "duplicate" for e in validate_catalog(c, t))


def test_comparison_reference_cannot_point_to_two_papers_or_itself(facts):
    c, t, p = facts
    target = next(x for x in c["papers"] if preferred_identifier(x, "arxiv") == "2612.11702")
    target["identifiers"] = {"doi": ["10.1234/target"]}
    target["publications"].insert(0, {"type": "journal", "doi": "10.1234/formal-target"})
    reference = p["technical_details"]["evaluations"][0]["comparisons"][0]["reference"]
    reference["doi"] = "10.1234/FORMAL-TARGET"
    assert not validate_catalog(c, t)
    other = next(x for x in c["papers"] if x["id"] not in (target["id"], p["id"]))
    other["identifiers"] = {"doi": ["10.1234/other"]}
    reference["doi"] = "10.1234/other"
    assert any(
        e.code == "reference" and "different indexed papers" in e.message for e in validate_catalog(c, t)
    )
    reference.pop("doi")
    reference["arxiv"] = preferred_identifier(p, "arxiv")
    assert any(e.code == "reference" and "source paper itself" in e.message for e in validate_catalog(c, t))


@pytest.mark.parametrize("target", ["dataset", "release", "benchmark"])
def test_invalid_scale_evidence_uses_yaml_path(facts, target):
    c, t, p = facts
    details = p["technical_details"]
    datasets = details["datasets"]
    if target == "benchmark":
        details["benchmarks"] = [{"scale": [{"unit": "clips", "qualifier": "exact", "value": 1}]}]
        obj = details["benchmarks"][0]
    else:
        obj = datasets[1] if target == "dataset" else datasets[0]["releases"][0]
    obj["scale"][0]["evidence"] = {"source": "not-a-url"}
    errors = validate_catalog(c, t)
    assert any(".scale.0.evidence" in e.field for e in errors)


def test_scale_range_scope_and_numeric_validity(facts):
    c, t, p = facts
    measures = p["technical_details"]["datasets"][1]["scale"]
    measures[0]["maximum"] = 90
    assert any(e.code == "scale" for e in validate_catalog(c, t))
    measures[0]["maximum"] = 200
    measures.append({"unit": "hours", "qualifier": "exact", "value": 150})
    assert any(
        e.code == "duplicate" and e.field.startswith("technical_details.datasets.1.scale")
        for e in validate_catalog(c, t)
    )
    measures[1]["scope"] = "Training only"
    assert not validate_catalog(c, t)
    measures[1]["value"] = float("nan")
    assert any(e.code == "scale" for e in validate_catalog(c, t))


def test_draft_coverage_and_primary_source_requirements(facts):
    c, t, p = facts
    p["module_coverage"]["technical_details"] = {"status": "not_checked"}
    p["components"][1]["release"].pop("evidence")
    errors = validate_catalog(c, t)
    assert any(e.code == "coverage" and e.field == "technical_details.conditioning.0" for e in errors)
    assert any(e.code == "evidence" and e.field == "components.1.release" for e in errors)
    assert not validate_catalog(c, t, allow_draft=True)
    assert any(e.code == "coverage" for e in validate_catalog(c, t))
    p["technical_details"]["conditioning"][0]["evidence"] = {
        **EVIDENCE,
        "source": "https://example.com@evil.example/",
    }
    assert any(
        e.code == "url" and e.field == "technical_details.conditioning.0.evidence.source"
        for e in validate_catalog(c, t, allow_draft=True)
    )


def test_required_condition_is_explicit_and_nullable(facts):
    c, t, p = facts
    for value in (True, False, None):
        p["technical_details"]["conditioning"][0]["required"] = value
        assert not validate_catalog(c, t)
    p["technical_details"]["conditioning"][0]["required"] = "yes"
    assert any(
        e.code == "schema" and e.field == "technical_details.conditioning.0.required"
        for e in validate_catalog(c, t)
    )


def test_date_basis_and_release_date_evidence(facts):
    c, t, p = facts
    p["date_basis"] = "unknown"
    p["components"][1]["release"]["released_on"] = "2026-12-20"
    fields = {e.field for e in validate_catalog(c, t) if e.code == "date"}
    assert {"date_basis", "components.1.release.released_on"} <= fields


def test_controlled_terms_and_context(facts):
    c, t, p = facts
    condition = p["technical_details"]["conditioning"][0]
    original = condition["signal"]
    condition["signal"] = "other"
    assert any(e.code == "schema" for e in validate_catalog(c, t))
    condition["signal"] = {"other": "unregistered"}
    assert validate_catalog(c, t)
    condition["signal"] = original
    condition["note"] = "The source describes a packed representation."
    assert not validate_catalog(c, t)
    p["technical_details"]["conditioning"][0]["stages"] = ["unknown", "inference"]
    assert any(
        e.code == "contradiction" and e.field == "technical_details.conditioning.0.stages"
        for e in validate_catalog(c, t)
    )
    p["technical_details"]["conditioning"][0]["stages"] = ["inference"]
    p["technical_details"]["conditioning"][0]["role"] = "other"
    assert any(
        e.code == "schema" and e.field == "technical_details.conditioning.0.role"
        for e in validate_catalog(c, t)
    )


def test_vocabulary_hierarchy_and_aliases(facts):
    c, t, p = facts
    v = t["vocabularies"]["training_method"]
    v["aliases"] = {"step_distill": "step_distillation", "step_distill_alias": "step_distill"}
    assert resolve_term(v, "step_distill_alias") == "step_distillation"
    assert not validate_catalog(c, t)
    v["parents"]["distillation"] = "step_distillation"
    v["aliases"]["step_distill_alias"] = "step_distill_alias"
    errors = validate_catalog(c, t)
    assert any("Cyclic hierarchy" in e.message for e in errors)
    assert any("Unresolved or cyclic alias" in e.message for e in errors)


def test_nested_yaml_dates_are_normalized_without_modifying_source(tmp_path, facts):
    c, t, p = facts
    root = tmp_path
    (root / "data/papers").mkdir(parents=True)
    (root / "CITATION.cff").write_bytes((ROOT / "CITATION.cff").read_bytes())
    from datetime import date

    raw = {k: v for k, v in p.items() if k != "resource_status"}
    raw["module_coverage"]["technical_details"]["evidence"] = {
        **EVIDENCE,
        "checked": date.fromisoformat("2026-12-19"),
    }
    source = root / "data/papers" / f"{p['id']}.yaml"

    content = format_paper(raw)
    source.write_text(content)
    loaded, _ = load_catalog(root)
    assert source.read_text() == content
    assert loaded["papers"][0]["module_coverage"]["technical_details"]["evidence"]["checked"] == "2026-12-19"


def test_duplicate_yaml_keys_are_rejected_without_losing_facts(tmp_path):
    (tmp_path / "data/papers").mkdir(parents=True)
    (tmp_path / "CITATION.cff").write_bytes((ROOT / "CITATION.cff").read_bytes())
    source = tmp_path / "data/papers/example.yaml"
    source.write_text("id: example\nrelease: {released: true, released: false}\n")
    catalog, vocabularies, errors = read_sources(tmp_path)
    assert any(e.code == "yaml" and 'duplicate key "released"' in e.message for e in errors)


def test_work_level_delivery_does_not_assert_inference_acceleration(catalog_data):
    catalog, _ = catalog_data
    by_id = {paper["id"]: paper for paper in catalog["papers"]}
    streaming = by_id["streaming-cwm"]["technical_details"]
    assert streaming["video_generation"]["configurations"][0]["delivery"] == ["streaming"]
    assert streaming["acceleration"][0]["supported"] is None
    assert "techniques" not in streaming["acceleration"][0]
    accelerated = by_id["worldscape-3"]["technical_details"]
    assert accelerated["video_generation"]["configurations"][0]["delivery"] == [
        "streaming",
        "world_expansion",
    ]
    assert accelerated["acceleration"][0]["supported"] is True
    assert accelerated["acceleration"][0]["techniques"] == [
        "few-step distillation",
        "adaptive KV cache",
    ]
    for paper in by_id.values():
        overview = paper.get("technical_details", {})
        techniques = [
            technique for row in overview.get("acceleration", []) for technique in row.get("techniques", [])
        ]
        assert not {"streaming", "world_streaming"} & set(techniques)


def test_joint_training_and_video_configuration_boundaries(facts):
    c, t, p = facts
    details = p["technical_details"]
    details["models"][0].update(roles=["renderer", "generator"], base_models=["MiniMax-H3", "Qwen 3.5"])
    details["models"][1].update(frozen=True)
    details["models"].append({"id": "planner", "roles": ["planner"]})
    details["training"]["status"] = "trained"
    details["training"]["stages"][0].update(
        models=["renderer", "planner"],
        methods=["sft"],
        parameter_updates_by_model=[{"model": "renderer", "methods": ["lora"]}],
        evidence=[EVIDENCE, {**EVIDENCE, "location": "Appendix A"}],
    )
    details["training"]["stages"].append(
        {
            "id": "rl",
            "models": ["planner"],
            "methods": ["reinforcement_learning"],
            "parameter_updates_by_model": [{"model": "planner", "methods": ["full"]}],
        }
    )
    details["video_generation"] = {
        "models": ["renderer"],
        "configurations": [
            {"id": "short", "models": ["renderer"], "resolution": "480p", "frame_rate": 24.0},
            {"id": "large", "models": ["renderer"], "resolution": "720p", "frame_rate": 16.0},
        ],
    }
    details["memory"] = [
        {"models": ["renderer"], "mechanism": "KV cache"},
        {"models": ["planner"], "mechanism": "Scene graph"},
    ]
    details["acceleration"] = [
        {"models": ["renderer"], "video_configurations": ["short"], "sampling_steps": 4}
    ]
    p["module_coverage"]["technical_details"] = {
        "status": "partial",
        "scope": ["full_text"],
        "evidence": EVIDENCE,
    }
    assert not validate_catalog(c, t)
    details["training"]["stages"][1]["models"].append("teacher")
    assert any(
        e.code == "contradiction" and "frozen model" in e.message.lower() for e in validate_catalog(c, t)
    )
    details["training"]["stages"][1]["models"].remove("teacher")
    details["training"]["status"] = "training_free"
    assert any(
        e.code == "contradiction" and e.field == "technical_details.training" for e in validate_catalog(c, t)
    )
    details["training"] = {"status": "training_free", "evidence": EVIDENCE}
    assert not validate_catalog(c, t)
    details["acceleration"][0]["video_configurations"] = ["missing"]
    assert any(e.code == "reference" and "video_configurations" in e.field for e in validate_catalog(c, t))
