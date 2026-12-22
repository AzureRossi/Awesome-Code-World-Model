"""Optional facts preserve object context, evidence and the publication contract."""

from copy import deepcopy

import pytest
from jsonschema import Draft202012Validator

from cwm import ROOT
from cwm.catalog.core import load_catalog, resource_status, validate_catalog
from cwm.catalog.coverage import COVERAGE_STATUSES, MODULE_FIELDS, coverage_counts
from cwm.catalog.facts import descendants, resolve_term
from cwm.catalog.format_papers import format_paper
from cwm.catalog.identifiers import preferred_identifier
from cwm.catalog.schema import load_schema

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
        if p["id"] not in catalog["curation"]["reverse"]
        and p.get("publications")
        and p.get("resources")
        and p["verification"]["checked"] >= EVIDENCE["checked"]
    )
    p["models"] = [
        {"id": "renderer", "role": "renderer", "generates": ["rgb"]},
        {"id": "teacher", "role": "teacher"},
    ]
    p["conditioning"] = [
        {"target": "renderer", "signal": "depth", "stages": ["inference"], "role": "input"},
        {"target": "teacher", "signal": "normals", "stages": ["training"], "role": "supervision"},
    ]
    p["datasets"] = [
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
    p["training"] = {
        "stages": [
            {
                "id": "adapt",
                "model": "renderer",
                "kind": "finetuning",
                "methods": ["step_distillation"],
                "parameter_updates": ["lora"],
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
    p["evaluations"] = [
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
            "models",
            "conditioning",
            "datasets",
            "training",
            "resources",
            "evaluations",
            "classification",
        )
    }
    return catalog, vocabularies, p


def test_schema_and_coverage_are_independent(catalog_data, facts):
    schema = load_schema()
    Draft202012Validator.check_schema(schema)
    assert set(MODULE_FIELDS) == set(schema["properties"]["module_coverage"]["properties"])
    assert set(COVERAGE_STATUSES) == {
        "unrecorded",
        *schema["$defs"]["module_review"]["properties"]["status"]["enum"],
    }
    assert {field for fields in MODULE_FIELDS.values() for field in fields} == set(schema["properties"]) - {
        "id",
        "added",
        "verification",
        "module_coverage",
        "author_statements",
    }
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
    assert coverage_counts([p])["models"]["partial"] == 1
    assert coverage_counts([p])["worlds"]["unrecorded"] == 1
    # A scoped partial review does not give other modules positive coverage.
    assert coverage_counts([p])["worlds"]["reviewed"] == 0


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
    p["conditioning"][0]["target"] = "corpus"  # dataset, not a model
    p["training"]["stages"][0]["data"][0]["subset"] = "not_defined"
    p["training"]["stages"][0]["model"] = "unregistered"
    p["components"][0]["release"]["resource"] = "renderer"
    p["evaluations"][0]["datasets"] = ["teacher"]
    p["datasets"][1]["parent"] = "derived"
    p["proxies"] = [{"id": "proxy", "target": "teacher"}]
    p["conditioning"][1].update(proxy="proxy", target="renderer")
    fields = {e.field for e in validate_catalog(c, t) if e.code == "reference"}
    assert {
        "conditioning.0.target",
        "training.stages.0.data.0.subset",
        "training.stages.0.model",
        "components.0.release.resource",
        "evaluations.0.datasets",
        "datasets.1.parent",
        "datasets.2.parent",
        "conditioning.1",
    } <= fields


def test_duplicate_local_ids_and_relations(facts):
    c, t, p = facts
    p["models"].append({"id": "corpus", "role": "renderer"})
    p["conditioning"].append({**p["conditioning"][0], "evidence": EVIDENCE})
    p["training"]["stages"][0]["data"].append(
        {"dataset": "pairs", "sampling_ratio": 0.1, "ratio_basis": "samples"}
    )
    p["evaluations"][0]["comparisons"].append({**p["evaluations"][0]["comparisons"][0], "evidence": EVIDENCE})
    p["datasets"][0]["releases"].append({**p["datasets"][0]["releases"][0], "access": "gated"})
    fields = {e.field for e in validate_catalog(c, t) if e.code == "duplicate"}
    assert {
        "models.2.id",
        "conditioning.2",
        "training.stages.0.data.2",
        "evaluations.0.comparisons.1",
        "datasets.0.releases.1",
    } <= fields


def test_sampling_distributions_only_checked_when_complete_and_same_basis(facts):
    c, t, p = facts
    stage = p["training"]["stages"][0]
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
    use = p["training"]["stages"][0]["data"][0]
    assert not validate_catalog(c, t)  # Private training corpus with a public evaluation release.
    use["subset"] = "eval"
    assert any(
        e.code == "contradiction" and e.field == "training.stages.0.data.0" for e in validate_catalog(c, t)
    )
    del use["subset"]
    p["datasets"][0]["purpose"] = ["evaluation"]
    assert any(
        e.code == "contradiction" and e.field == "training.stages.0.data.0" for e in validate_catalog(c, t)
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
    reference = p["evaluations"][0]["comparisons"][0]["reference"]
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


def test_scale_range_scope_and_numeric_validity(facts):
    c, t, p = facts
    measures = p["datasets"][1]["scale"]
    measures[0]["maximum"] = 90
    assert any(e.code == "scale" for e in validate_catalog(c, t))
    measures[0]["maximum"] = 200
    measures.append({"unit": "hours", "qualifier": "exact", "value": 150})
    assert any(
        e.code == "duplicate" and e.field.startswith("datasets.1.scale") for e in validate_catalog(c, t)
    )
    measures[1]["scope"] = "Training only"
    assert not validate_catalog(c, t)
    measures[1]["value"] = float("nan")
    assert any(e.code == "scale" for e in validate_catalog(c, t))


def test_draft_coverage_and_primary_source_requirements(facts):
    c, t, p = facts
    p["module_coverage"]["conditioning"] = {"status": "not_checked"}
    p["components"][1]["release"].pop("evidence")
    errors = validate_catalog(c, t)
    assert any(e.code == "coverage" and e.field == "conditioning.0" for e in errors)
    assert any(e.code == "evidence" and e.field == "components.1.release" for e in errors)
    assert not validate_catalog(c, t, allow_draft=True)
    assert any(e.code == "coverage" for e in validate_catalog(c, t))
    p["conditioning"][0]["evidence"] = {**EVIDENCE, "source": "https://example.com@evil.example/"}
    assert any(
        e.code == "url" and e.field == "conditioning.0.evidence.source"
        for e in validate_catalog(c, t, allow_draft=True)
    )


def test_required_condition_is_explicit_and_nullable(facts):
    c, t, p = facts
    for value in (True, False, None):
        p["conditioning"][0]["required"] = value
        assert not validate_catalog(c, t)
    p["conditioning"][0]["required"] = "yes"
    assert any(e.code == "schema" and e.field == "conditioning.0.required" for e in validate_catalog(c, t))


def test_date_basis_and_release_date_evidence(facts):
    c, t, p = facts
    p["date_basis"] = "unknown"
    p["components"][1]["release"]["released_on"] = "2026-12-20"
    fields = {e.field for e in validate_catalog(c, t) if e.code == "date"}
    assert {"date_basis", "components.1.release.released_on"} <= fields


def test_evidence_scopes_and_other_terms(facts):
    c, t, p = facts
    p["conditioning"][0]["signal"] = "other"
    assert any(e.code == "other" for e in validate_catalog(c, t))
    p["conditioning"][0]["other_terms"] = [
        {
            "vocabulary": "condition_signal",
            "label": "Z-buffers in original format",
            "reason": "The source specifies a different packed representation",
            "evidence": EVIDENCE,
        }
    ]
    assert not validate_catalog(c, t)
    term = p["conditioning"][0]["other_terms"][0]
    term["label"] = "Surface normals"
    assert any(e.code == "other" and e.field == "conditioning.0.signal" for e in validate_catalog(c, t))
    term["label"] = "Z-buffers in original format"
    p["conditioning"][0]["stages"] = ["unknown", "inference"]
    assert any(
        e.code == "contradiction" and e.field == "conditioning.0.stages" for e in validate_catalog(c, t)
    )
    p["conditioning"][0]["stages"] = ["inference"]
    p["conditioning"][0]["role"] = "other"
    assert any(e.code == "vocabulary" and e.field == "conditioning.0.role" for e in validate_catalog(c, t))


def test_vocabulary_hierarchy_and_aliases(facts):
    c, t, p = facts
    v = t["vocabularies"]["training_method"]
    v["aliases"] = {"step_distill": "step_distillation", "step_distill_alias": "step_distill"}
    assert resolve_term(v, "step_distill_alias") == "step_distillation"
    assert descendants(v, "distillation") == {"distillation", "step_distillation"}
    assert descendants(v, "step_distill_alias") == {"step_distillation"}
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
    for name in ("vocabularies.yaml", "collection.yaml"):
        (root / "data" / name).write_text((ROOT / "data" / name).read_text())
    from datetime import date

    raw = {k: v for k, v in p.items() if k != "resource_status"}
    raw["module_coverage"]["models"]["evidence"] = {**EVIDENCE, "checked": date.fromisoformat("2026-12-19")}
    source = root / "data/papers" / f"{p['id']}.yaml"

    content = format_paper(raw)
    source.write_text(content)
    loaded, _ = load_catalog(root)
    assert source.read_text() == content
    assert loaded["papers"][0]["module_coverage"]["models"]["evidence"]["checked"] == "2026-12-19"


def test_duplicate_yaml_keys_are_rejected_without_losing_facts(tmp_path):
    (tmp_path / "data/papers").mkdir(parents=True)
    for name in ("vocabularies.yaml", "collection.yaml"):
        (tmp_path / "data" / name).write_text((ROOT / "data" / name).read_text())
    source = tmp_path / "data/papers/example.yaml"
    source.write_text("id: example\nrelease: {released: true, released: false}\n")
    catalog, vocabularies = load_catalog(tmp_path)
    errors = validate_catalog(catalog, vocabularies)
    assert any(e.code == "yaml" and 'duplicate key "released"' in e.message for e in errors)


def test_work_level_delivery_does_not_assert_inference_acceleration(catalog_data):
    catalog, _ = catalog_data
    by_id = {paper["id"]: paper for paper in catalog["papers"]}
    streaming = by_id["streaming-cwm"]["model_overview"]
    assert streaming["delivery"] == ["streaming"]
    assert streaming["inference_acceleration"]["supported"] is None
    assert "techniques" not in streaming["inference_acceleration"]
    accelerated = by_id["worldscape-3"]["model_overview"]
    assert accelerated["delivery"] == ["streaming", "world_expansion"]
    assert accelerated["inference_acceleration"]["supported"] is True
    assert accelerated["inference_acceleration"]["techniques"] == [
        "few-step distillation",
        "adaptive KV cache",
    ]
    for paper in by_id.values():
        overview = paper.get("model_overview", {})
        techniques = overview.get("inference_acceleration", {}).get("techniques", [])
        assert not {"streaming", "world_streaming"} & set(techniques)
