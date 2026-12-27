"""The generated JSON Schema and runtime models share the source contract."""

import json

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from pydantic import ValidationError
from ruamel.yaml import YAML

from cwm.catalog.format_papers import format_paper, same_values
from cwm.catalog.loader import decode_paper_yaml
from cwm.catalog.schema import load_schema, schema_json, taxonomy_schema
from cwm.schema import DraftPaper, Paper, PaperFacts, PaperPatch
from cwm.schema.taxonomy import TaxonomyTab, TaxonomyTopic


def test_field_projection_shares_schema_and_isolates_results():
    from cwm.catalog.fields import _field_catalog, _source_fields, field_catalog, source_fields
    from cwm.catalog.schema import paper_schema

    paper_schema.cache_clear()
    _source_fields.cache_clear()
    _field_catalog.cache_clear()
    for build in (source_fields, field_catalog):
        fields = build()
        fields["technical_details.datasets.scale.qualifier"]["options"].clear()
        assert build()["technical_details.datasets.scale.qualifier"]["options"] == [
            "exact",
            "approximate",
            "at_least",
            "at_most",
            "range",
        ]

    assert paper_schema.cache_info().misses == 1
    load_schema()
    assert paper_schema.cache_info().misses == 1


def test_bad_config_reports_filename_without_contents(tmp_path, monkeypatch):
    from cwm import automation
    from cwm.errors import CwmError

    monkeypatch.setattr(automation, "ROOT", tmp_path)
    (tmp_path / "config").mkdir()
    (tmp_path / "config/agents.yaml").write_text("secret: [")
    with pytest.raises(CwmError, match="config/agents.yaml") as error:
        automation.read_config("agents")
    assert "secret" not in str(error.value)


def test_schema_export_is_self_contained_and_deterministic():
    schema = load_schema()
    Draft202012Validator.check_schema(schema)
    assert schema_json(schema) == schema_json(load_schema())
    assert schema == json.loads(schema_json(schema))
    schema["properties"]["title"].clear()
    assert load_schema()["properties"]["title"]


def test_all_source_records_match_runtime_and_external_schema():
    from cwm.catalog.loader import load_catalog

    catalog, _ = load_catalog()
    validator = Draft202012Validator(load_schema(), format_checker=FormatChecker())
    for paper in catalog["papers"]:
        validator.validate(paper)
        assert same_values(Paper.model_validate(paper).model_dump(), paper)


def test_recursive_taxonomy_source_contract():
    from cwm import ROOT
    from cwm.catalog.yaml_source import decode_yaml, read_bytes

    schema = taxonomy_schema()
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    for path in sorted((ROOT / "data/taxonomy").rglob("*.yaml")):
        _, tab = decode_yaml(read_bytes(path))
        validator.validate(tab)
        assert same_values(
            (TaxonomyTab if path.name == "index.yaml" else TaxonomyTopic).model_validate(tab).model_dump(),
            tab,
        )


@pytest.fixture
def sparse_paper():
    return {
        "id": "draft",
        "title": "Example",
        "short_title": "Example",
        "authors": [],
        "published": None,
        "date_basis": "unknown",
        "tldr": "A summary",
        "verification": {
            "basis": "primary_metadata",
            "checked": "2026-12-20",
            "source": "https://example.org",
        },
        "added": "2026-12-20",
    }


@pytest.mark.parametrize(
    "patch, valid",
    [
        ({"authors": []}, True),
        ({"authors": [1]}, False),
        ({"tldr": None}, False),
        ({"tldr": " "}, False),
        ({"published": "2026-02-30"}, False),
        ({"technical_details": {}}, True),
        ({"domains": ["video", "video"]}, False),
        ({"domains": ["video", "games"]}, True),
        ({"domains": ["other"]}, False),
        (
            {
                "technical_details": {
                    "models": [{"id": "example", "base_models": ["Example model"]}],
                    "acceleration": [{"supported": None, "note": "Not reported."}],
                }
            },
            True,
        ),
        ({"module_coverage": {}}, False),
        ({"module_coverage": {"technical_details": {"status": "partial"}}}, False),
        ({"module_coverage": {"technical_details": {"status": "not_checked"}}}, True),
        ({"publications": [{"type": "report", "year": 2026.0, "updated": None}]}, True),
        ({"publications": [{"type": "report", "year": "2026"}]}, False),
        ({"publications": [{"type": "report", "source": "https://example.org", "resource": "code"}]}, False),
        ({"publications": [{"type": "report", "provenance": "https://example.org"}]}, False),
        ({"components": [{"id": "code", "kind": "inference", "release": {"released": None}}]}, True),
        ({"components": [{"id": "code", "kind": "code", "release": {"released": None}}]}, False),
        ({"components": [{"id": "code", "kind": "inference", "release": {"released": True}}]}, False),
        (
            {
                "components": [
                    {"id": "code", "kind": "inference", "release": {"applicable": False, "released": None}}
                ]
            },
            False,
        ),
        (
            {
                "components": [
                    {"id": "code", "kind": "inference", "release": {"released": False, "plan": "announced"}}
                ]
            },
            False,
        ),
        (
            {
                "components": [
                    {
                        "id": "code",
                        "kind": "inference",
                        "release": {
                            "released": True,
                            "coverage": "full",
                            "access": "public",
                            "plan": "undisclosed",
                        },
                    }
                ]
            },
            False,
        ),
        (
            {
                "technical_details": {
                    "datasets": [{"id": "data", "name": "Data", "resource": None, "scale_note": None}]
                }
            },
            True,
        ),
        (
            {
                "technical_details": {
                    "datasets": [{"id": "data", "name": "Data", "releases": [{"subset": "Test"}]}]
                }
            },
            True,
        ),
        (
            {
                "technical_details": {
                    "datasets": [
                        {
                            "id": "data",
                            "name": "Data",
                            "scale": [{"unit": "hours", "qualifier": "exact", "value": -1}],
                        }
                    ]
                }
            },
            False,
        ),
        (
            {
                "technical_details": {
                    "datasets": [
                        {
                            "id": "data",
                            "name": "Data",
                            "scale": [{"unit": "hours", "qualifier": "range", "minimum": 1}],
                        }
                    ]
                }
            },
            False,
        ),
        (
            {
                "technical_details": {
                    "datasets": [
                        {
                            "id": "data",
                            "name": "Data",
                            "scale": [{"unit": "hours", "qualifier": "range", "minimum": 1, "maximum": 2.5}],
                        }
                    ]
                }
            },
            True,
        ),
        (
            {
                "technical_details": {
                    "training": {"stages": [{"id": "stage", "models": ["model"], "sampling_complete": True}]}
                }
            },
            False,
        ),
        (
            {
                "technical_details": {
                    "training": {
                        "stages": [
                            {
                                "id": "stage",
                                "models": ["model"],
                                "data": [
                                    {"dataset": "data", "ratio_basis": "samples", "sampling_ratio": 1.1}
                                ],
                            }
                        ]
                    }
                }
            },
            False,
        ),
        (
            {
                "technical_details": {
                    "training": {
                        "stages": [
                            {
                                "id": "stage",
                                "models": ["model"],
                                "data": [{"dataset": "data", "sampling_ratio": 0.3}],
                            }
                        ]
                    }
                }
            },
            False,
        ),
        (
            {
                "technical_details": {
                    "training": {
                        "stages": [{"id": "stage", "models": ["model"], "data_disclosure": "complete"}]
                    }
                }
            },
            False,
        ),
        ({"unknown_field": True}, False),
    ],
)
def test_structural_contract_parity(sparse_paper, patch, valid):
    record = {**sparse_paper, **patch}
    validator = Draft202012Validator(load_schema(), format_checker=FormatChecker())
    assert validator.is_valid(record) is valid
    if valid:
        assert same_values(Paper.model_validate(record).model_dump(), record)
        assert same_values(decode_paper_yaml(format_paper(record).encode()), record)
    else:
        with pytest.raises(ValidationError):
            Paper.model_validate(record)


def test_local_resource_and_interoperable_scale_constraints(sparse_paper):
    from cwm.schema.datasets import MAX_QUANTITY

    resource = {
        "id": "code",
        "kind": "code",
        "url": "https://example.org/code",
        "provenance": "https://example.org",
        "reachability": "reachable",
    }
    valid = {
        **sparse_paper,
        "resources": [{**resource, "checked": "2026-12-20"}],
        "technical_details": {
            "datasets": [
                {
                    "id": "data",
                    "name": "Data",
                    "scale": [{"unit": "hours", "qualifier": "exact", "value": MAX_QUANTITY}],
                }
            ]
        },
    }
    validator = Draft202012Validator(load_schema(), format_checker=FormatChecker())
    assert validator.is_valid(valid)
    assert same_values(Paper.model_validate(valid).model_dump(), valid)
    for invalid in (
        {**valid, "resources": [resource]},
        {
            **valid,
            "technical_details": {
                "datasets": [
                    {
                        "id": "data",
                        "name": "Data",
                        "scale": [{"unit": "hours", "qualifier": "exact", "value": MAX_QUANTITY + 1}],
                    }
                ]
            },
        },
    ):
        assert not validator.is_valid(invalid)
        with pytest.raises(ValidationError):
            Paper.model_validate(invalid)


def test_draft_and_patch_omission_and_protected_fields(sparse_paper):
    draft = {k: v for k, v in sparse_paper.items() if k not in ("tldr",)}
    assert same_values(DraftPaper.model_validate(draft).model_dump(), draft)
    with pytest.raises(ValidationError):
        Paper.model_validate(draft)
    assert PaperPatch.model_validate({}).model_dump() == {}
    assert PaperPatch.model_validate({"published": None}).model_dump() == {"published": None}
    assert PaperFacts.model_validate(
        {"technical_details": {"simulation": [{"engines": ["Example engine"]}]}}
    ).model_dump() == {"technical_details": {"simulation": [{"engines": ["Example engine"]}]}}
    for field in ("id", "added", "verification", "short_title", "author_statements"):
        with pytest.raises(ValidationError):
            PaperPatch.model_validate({field: None})
    with pytest.raises(ValidationError):
        PaperFacts.model_validate({"title": "Protected title"})


def test_source_aliases_are_independently_reusable():
    from pydantic import TypeAdapter

    from cwm.schema.common import HttpsUrl, LocalId, PaperId, secure_url

    for alias, value in (
        (LocalId, "object_1"),
        (PaperId, "paper-1"),
        (HttpsUrl, "https://EXAMPLE.org:443/path?q=@value"),
    ):
        adapter = TypeAdapter(alias)
        assert adapter.validate_python(value, strict=True) == value
        with pytest.raises(ValidationError):
            adapter.validate_python(value + "\n", strict=True)

    assert not secure_url("HTTPS://example.org")
    assert not secure_url("https://example.org:65536")
    assert not secure_url("https://user@example.org")
    assert secure_url("https://example.org/path?q=@value")


def test_explicit_missing_cannot_satisfy_conditional_presence():
    from pydantic import MISSING

    from cwm.schema.common import ModuleCoverage, ModuleReview
    from cwm.schema.evaluation import Evaluation
    from cwm.schema.identity import IdentifierSet, PublicationRecord, Reference
    from cwm.schema.resources import Release
    from cwm.schema.taxonomy import TaxonomyPlacement
    from cwm.schema.technical import Model
    from cwm.schema.training import TrainingDataUse

    evidence = {"source": "https://example.org", "location": "Section 1", "checked": "2026-12-20"}
    for model, payload in (
        (IdentifierSet, {"arxiv": MISSING}),
        (Reference, {"doi": MISSING}),
        (ModuleCoverage, {"models": MISSING}),
        (ModuleReview, {"status": "reviewed", "scope": MISSING, "evidence": MISSING}),
        (Model, {"id": MISSING}),
        (Evaluation, {"suite": MISSING, "evidence": evidence}),
        (TrainingDataUse, {"dataset": "dataset", "sampling_ratio": 0.5, "ratio_basis": MISSING}),
        (Release, {"applicable": MISSING}),
        (Release, {"released": True, "coverage": MISSING, "access": MISSING}),
    ):
        with pytest.raises(ValidationError):
            model.model_validate(payload)
    assert Release(released=None).model_dump() == {"released": None}
    assert Release(applicable=False, released=MISSING).model_dump() == {"applicable": False}
    assert PublicationRecord(type="report", resource="resource", source=MISSING).model_dump() == {
        "type": "report",
        "resource": "resource",
    }
    assert TaxonomyPlacement(node="node", reason="Reason", order=MISSING).model_dump() == {
        "node": "node",
        "reason": "Reason",
    }


@pytest.mark.parametrize(
    "source", ["https://user@example.org", "https://example.org/a b", "https://example.org/path\\file"]
)
def test_unsafe_urls_fail_source_and_exported_schema(sparse_paper, source):
    record = {**sparse_paper, "verification": {**sparse_paper["verification"], "source": source}}
    assert not Draft202012Validator(load_schema(), format_checker=FormatChecker()).is_valid(record)
    with pytest.raises(ValidationError):
        Paper.model_validate(record)


def test_draft_schema_allows_uncollected_classification_and_rejects_removed_fields():
    from jsonschema import Draft202012Validator

    validator = Draft202012Validator(load_schema())
    draft = {
        "id": "draft",
        "title": "Draft study",
        "short_title": "Draft",
        "authors": ["Alice"],
        "publications": [{"type": "preprint", "arxiv": "2612.12345", "date": "2026-12-19"}],
        "published": "2026-12-19",
        "date_basis": "arxiv_first_submission",
        "added": "2026-12-20",
        "verification": {
            "basis": "primary_abstract",
            "checked": "2026-12-20",
            "source": "https://arxiv.org/abs/2612.12345",
        },
    }
    assert not validator.is_valid(draft)
    draft.update(tldr="Summary")
    for field, value in [
        ("arxiv", "2612.12345"),
        ("type", "preprint"),
        ("publication", {}),
        ("doi", "10.1234/test"),
        ("category", "g_rendering"),
        ("track", "generation"),
        ("collections", []),
        ("classic", False),
    ]:
        assert not validator.is_valid({**draft, field: value})
    draft["verification"]["status"] = "verified"
    assert not validator.is_valid(draft)
    draft["verification"].pop("status")
    assert validator.is_valid(draft)


def test_formatter_round_trip_comments_exact_values_and_order(tmp_path):

    from cwm.catalog.format_papers import format_paper, read_paper, write_paper

    path = tmp_path / "card.yaml"
    original = """# Personal reading note
title: Example # Preserve title annotation
abstract: |-
  Original first line.
  Original second line.
id: example
authors: [Alice, Bob]
published: null
tldr: Example summary
resources:
  - kind: code
    id: source
    url: https://example.com/code
verification:
  status: draft
"""
    path.write_text(original)
    write_paper(path, read_paper(path))
    content = path.read_text()
    assert YAML(typ="safe", pure=True).load(content) == YAML(typ="safe", pure=True).load(original)
    assert "# Personal reading note" in content and "# Preserve title annotation" in content
    assert "authors: [Alice, Bob]" in content and "published: null" in content
    assert content.index("id: example") < content.index("title: Example") < content.index("abstract:")
    assert format_paper(read_paper(path)) == content


@pytest.mark.parametrize(
    "value",
    [
        "yes",
        "off",
        "123",
        "2026-12-19",
        "null",
        "leading\ntrailing\n",
        "a\r\nb\n",
        "a\u2029b\n",
        "  edge  ",
        "long text " * 60,
    ],
)
def test_formatter_preserves_string_values(value):

    from cwm.catalog.format_papers import format_paper, yaml_engine

    card = {"id": "example", "abstract": value}
    content = format_paper(card)
    assert YAML(typ="safe", pure=True).load(content) == card
    assert format_paper(yaml_engine().load(content)) == content


def test_formatter_preserves_scalar_types_and_comment_ownership():
    from datetime import date

    from cwm.catalog.format_papers import format_paper, same_values, yaml_engine

    content = """abstract: |+
  This is the original abstract.

# Work identity comment
id: example
title: Example # Inline title comment
published: 2026-12-19
resources:
  - kind: code
    # Resource ID comment
    id: repository
authors: [y, n, 'yes', 'no']
tldr: An example paper
other:
  values: [1, 1.0, true, false, null, '1', '1e3', 012]
"""
    formatted = format_paper(yaml_engine().load(content))
    restored = YAML(typ="safe", pure=True).load(formatted)
    assert same_values(restored, YAML(typ="safe", pure=True).load(content))
    assert restored["published"] == date(2026, 12, 19)
    assert "# Work identity comment\nid: example" in formatted
    assert "title: Example # Inline title comment" in formatted
    assert "# Resource ID comment" in formatted
    assert format_paper(yaml_engine().load(formatted)) == formatted
    assert not same_values({"a": True}, {"a": 1})
    assert not same_values({"a": 1}, {"a": 1.0})


def test_formatter_avoids_trailing_wrapping_whitespace():
    from cwm.catalog.format_papers import format_paper

    card = {
        "id": "example",
        "resources_note": "The source provides an appendix with specific release details and measurements.",
    }
    content = format_paper(card)
    assert all(line == line.rstrip() for line in content.splitlines())


def test_formatter_covers_every_source_property():
    from cwm.catalog.format_papers import FIELD_ORDER

    assert len(FIELD_ORDER) == len(set(FIELD_ORDER))
    assert set(FIELD_ORDER) == set(load_schema()["properties"])


def test_yaml_12_round_trip_types_and_quotes(tmp_path):
    from datetime import date

    from cwm.catalog.format_papers import format_paper, read_paper, same_values
    from cwm.catalog.yaml_source import decode_yaml

    raw = b"""'id': "example"
"title": "Quoted title" # Keep
authors: ['Alice', "Bob"]
values: [yes, no, on, off, y, n, true, false, null, ~, 'null', 012, 0o12, 1e3, '012', 2026-12-19, '2026-12-19']
"""
    values = [
        "yes",
        "no",
        "on",
        "off",
        "y",
        "n",
        True,
        False,
        None,
        None,
        "null",
        12,
        10,
        1000.0,
        "012",
        date(2026, 12, 19),
        "2026-12-19",
    ]
    path = tmp_path / "example.yaml"
    path.write_bytes(raw)
    assert same_values(decode_yaml(raw)[1]["values"], values)
    content = format_paper(read_paper(path))
    assert content.startswith("id: example\n")
    assert " ".join(content.splitlines()[1].split()) == "title: Quoted title # Keep"
    assert "authors: [Alice, Bob]" in content
    assert same_values(decode_yaml(content.encode())[1]["values"], values)
    path.write_text(content)
    assert format_paper(read_paper(path)) == content


@pytest.mark.parametrize(
    "raw",
    [
        b"%YAML 1.1\n---\na: off",
        b"a: &unused 1",
        b"a: *missing",
        b"a: {<<: {b: 1}}",
        b"a: {true: 1}",
        b"a: {x: 1, 'x': 2}",
        b"a: !!python/object:builtins.object {}",
        b"a: !!omap [{1: 2}]",
        b"a: !!pairs [{true: 2}]",
        b"a: !!bool nonsense",
        b"a: 2026-02-30",
        b"---\na: 1\n---\na: 2",
    ],
)
def test_bounded_yaml_reader(raw):
    from cwm.catalog.yaml_source import PaperDataError, decode_yaml

    with pytest.raises(PaperDataError):
        decode_yaml(raw)


def test_generated_field_metadata_reuses_source_and_preserves_constraints():
    from cwm.catalog.fields import DERIVED, field_catalog, source_fields

    source = source_fields()
    fields = field_catalog()
    assert not set(DERIVED) & source.keys()
    assert fields["technical_details.models.roles"]["vocabulary"] == "model_role"
    assert (
        fields["training_data_uses.methods"]["vocabulary"]
        == source["technical_details.training.stages.methods"]["vocabulary"]
    )
    assert fields["training_data_uses.sampling_ratio"]["minimum"] == 0
    assert fields["training_data_uses.sampling_ratio"]["maximum"] == 1
    assert set(fields["dataset_scales.qualifier"]["options"]) == {
        "exact",
        "approximate",
        "range",
        "at_most",
        "at_least",
    }
    assert fields["dataset_scales.value"]["collections"] == ["dataset_scales"]
    assert fields["evaluation_comparisons.result_source"]["vocabulary"] == "comparison_source"
    assert fields["technical_details.training.stages.data.sampling_ratio"]["queryable"] is False
    assert fields["training_data_uses.sampling_ratio"]["queryable"] is True


@pytest.mark.parametrize("value", [24, 24.0, 12.5, 0, -1, True])
def test_video_measurements_preserve_numeric_source_type(sparse_paper, value):
    record = {
        **sparse_paper,
        "technical_details": {
            "video_generation": {
                "configurations": [
                    {
                        "frame_rate": value,
                        "generation_throughput": value,
                        "duration_seconds": value,
                    }
                ]
            }
        },
    }
    valid = type(value) is not bool and value > 0
    validator = Draft202012Validator(load_schema(), format_checker=FormatChecker())
    assert validator.is_valid(record) == valid
    if valid:
        assert same_values(Paper.model_validate(record).model_dump(), record)
        assert same_values(decode_paper_yaml(format_paper(record).encode()), record)
    else:
        with pytest.raises(ValidationError):
            Paper.model_validate(record)


def test_training_updates_require_explicit_model_binding(sparse_paper):
    stage = {"id": "adapt", "models": ["renderer", "planner"], "parameter_updates": ["lora"]}
    record = {**sparse_paper, "technical_details": {"training": {"stages": [stage]}}}
    validator = Draft202012Validator(load_schema(), format_checker=FormatChecker())
    assert not validator.is_valid(record)
    with pytest.raises(ValidationError):
        Paper.model_validate(record)
    del stage["parameter_updates"]
    stage["parameter_updates_by_model"] = [{"model": "renderer", "methods": ["lora"]}]
    assert validator.is_valid(record)
    assert same_values(Paper.model_validate(record).model_dump(), record)


@pytest.mark.parametrize(
    "value, valid", [(24, True), (24.0, True), (12.5, False), (0, False), (-1, False), (True, False)]
)
def test_video_frame_and_sampling_counts_are_integral(sparse_paper, value, valid):
    record = {
        **sparse_paper,
        "technical_details": {
            "video_generation": {"configurations": [{"context_frames": value, "chunk_frames": value}]},
            "acceleration": [{"sampling_steps": value}],
        },
    }
    validator = Draft202012Validator(load_schema(), format_checker=FormatChecker())
    assert validator.is_valid(record) == valid
    if valid:
        assert same_values(Paper.model_validate(record).model_dump(), record)
        assert same_values(decode_paper_yaml(format_paper(record).encode()), record)
    else:
        with pytest.raises(ValidationError):
            Paper.model_validate(record)


def test_references_names_dates_and_techniques():
    from pydantic import TypeAdapter

    from cwm.schema.common import SourceDate
    from cwm.schema.datasets import Dataset
    from cwm.schema.details import Acceleration
    from cwm.schema.evaluation import BenchmarkReference, DatasetReference

    for model, item in [(BenchmarkReference, "benchmark"), (DatasetReference, "dataset")]:
        model.model_validate({"paper": "valid-id", item: "local_ref"})
        with pytest.raises(ValidationError):
            model.model_validate({"paper": "bad_id", item: "local_ref"})
    with pytest.raises(ValidationError):
        Dataset(id="sample", name="   ")
    for techniques in ([], [""], ["  "], ["a", "a"]):
        with pytest.raises(ValidationError):
            Acceleration(techniques=techniques)
    with pytest.raises(ValidationError):
        TypeAdapter(SourceDate).validate_python("2026-01-01\n")


def test_bounded_reader_accepts_formatter_output():
    from cwm.catalog.format_papers import yaml_engine
    from cwm.catalog.loader import bounded_yaml

    text = "title: Test\nauthors:\n  - Alice # author\nabstract: |+\n  exact\n\n"
    canonical = format_paper(yaml_engine().load(text))
    assert bounded_yaml(canonical.encode())["abstract"] == "exact\n\n"
