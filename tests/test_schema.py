"""Source modules must assemble a deterministic, self-contained JSON Schema."""

import json
import shutil

import pytest
from ruamel.yaml import YAML

from cwm.catalog.schema import SCHEMA_DIR, load_schema, read_yaml, schema_json


@pytest.fixture
def schema_files(tmp_path):
    directory = tmp_path / "schema"
    shutil.copytree(SCHEMA_DIR, directory)
    return directory


def test_schema_export_is_self_contained_and_deterministic(schema_files):
    schema = load_schema(schema_files)
    assert not (schema_files / "paper.schema.json").exists()
    assert schema_json(schema) == schema_json(load_schema(schema_files))
    assert schema == json.loads(schema_json(schema))
    schema["properties"]["title"].clear()
    assert load_schema(schema_files)["properties"]["title"]


@pytest.mark.parametrize(
    "source, diagnostic",
    [
        ("properties:\n  title: {}\n  title: {}\n", r'(?s)duplicate key "title".*line 3'),
        ("properties:\n  true: {}\n", "mapping keys must be strings"),
        ("description: 2026-12-19\n", "quote date-like strings"),
        ("description: yes\n", "Use true/false"),
        ("minimum: .inf\n", "finite JSON value"),
        ("minimum: 012\n", "JSON numeric syntax"),
        ("value: &cycle [*cycle]\n", "anchors or aliases"),
        ("value: !!set {apple: null}\n", "Explicit YAML tags"),
    ],
)
def test_invalid_yaml_has_file_and_key_diagnostics(tmp_path, source, diagnostic):
    path = tmp_path / "broken.yaml"
    path.write_text(source)
    with pytest.raises(ValueError, match=diagnostic) as exc:
        read_yaml(path)
    assert "broken.yaml:" in str(exc.value)


def test_quoted_strings_and_special_characters_are_preserved(tmp_path):
    path = tmp_path / "strings.yaml"
    path.write_text("""pattern: '^\\d+[.#]$'
ref: '#/$defs/text'
values: ['yes', 'null', '2026-12-19', '001', true, 1, null]
""")
    result = read_yaml(path)
    assert result["pattern"] == r"^\d+[.#]$"
    assert result["ref"] == "#/$defs/text"
    assert [type(value) for value in result["values"]] == [str, str, str, str, bool, int, type(None)]


@pytest.mark.parametrize(
    "fragment, diagnostic",
    [
        ("properties:\n  title: {}\n", r"properties.title: duplicate"),
        ("required: []\n", r"required: expected properties or \$defs mapping"),
        ("{}\n", "nonempty schema fragment"),
        ("properties:\n  extension: {$ref: '#/$defs/absent'}\n", "invalid reference"),
        ("properties:\n  extension: {$ref: 'https://example.com/remote'}\n", "invalid reference"),
        ("properties:\n  extension: {type: typo}\n", "properties.extension.type"),
        ("properties:\n  extension: {$dynamicRef: https://example.com/remote}\n", r"use a local \$ref"),
        ("properties:\n  extension: {$id: https://example.com/nested}\n", "nested schema IDs"),
    ],
)
def test_module_errors_are_rejected(schema_files, fragment, diagnostic):
    (schema_files / "technical.yaml").write_text(fragment)
    with pytest.raises(ValueError, match=diagnostic) as exc:
        load_schema(schema_files)
    assert "technical.yaml" in str(exc.value)


def test_missing_module_and_fresh_schema(schema_files):
    module = schema_files / "technical.yaml"
    module.unlink()
    with pytest.raises(ValueError, match="technical.yaml: cannot read schema file"):
        load_schema(schema_files)
    shutil.copy2(SCHEMA_DIR / module.name, module)
    root = schema_files / "paper.schema.yaml"
    root.write_text(root.read_text().replace("title: Paper record", "title: Updated paper record"))
    assert load_schema(schema_files)["title"] == "Updated paper record"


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
    draft.update(summary="Summary", scope="core")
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
summary: Example summary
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
summary: An example paper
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

    raw = b"""id: example
title: "Quoted title" # Keep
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
    assert 'title: "Quoted title" # Keep' in content
    assert """authors: ['Alice', "Bob"]""" in content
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
