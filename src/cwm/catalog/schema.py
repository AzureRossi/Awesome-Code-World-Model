"""Assemble and validate the source schema; export the self-contained JSON Schema."""

import json
import re
from math import isfinite
from pathlib import Path
from urllib.parse import unquote

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError
from referencing import Registry
from referencing.exceptions import Unresolvable
from referencing.jsonschema import DRAFT202012
from ruamel.yaml import ScalarNode
from ruamel.yaml.constructor import ConstructorError

from cwm import ROOT
from cwm.catalog.yaml_source import CatalogConstructor, PaperDataError, decode_yaml, read_bytes
from cwm.errors import fail

SCHEMA_DIR = ROOT / "schema"
ROOT_FILE = "paper.schema.yaml"
# Preserve the original property order for validation diagnostics and intake prompts.
MODULES = (
    "datasets.yaml",
    "annotations.yaml",
    "technical.yaml",
    "training.yaml",
    "evaluation.yaml",
    "common.yaml",
    "resources.yaml",
    "identity.yaml",
)
MERGED_KEYS = ("properties", "$defs")


class SchemaLoadError(ValueError):
    """An invalid or missing schema source."""


class SchemaConstructor(CatalogConstructor):
    """Schema literals must round-trip through JSON without YAML coercions."""

    def construct_object(self, node, deep=False):
        def invalid(message):
            raise ConstructorError(None, None, message, node.start_mark)

        value = super().construct_object(node, deep=deep)
        if isinstance(node, ScalarNode):
            if type(value) not in (str, int, float, bool, type(None)) or (
                type(value) is float and not isfinite(value)
            ):
                invalid("Expected a finite JSON value (quote date-like strings)")
            if type(value) in (int, float) and not re.fullmatch(
                r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?", node.value
            ):
                invalid("Use JSON numeric syntax or quote the string")
            if (type(value) is bool and node.value not in ("true", "false")) or (
                not node.style and node.value.lower() in {"yes", "no", "on", "off"}
            ):
                invalid("Use true/false for booleans or quote the string")
        return value


def read_yaml(path):
    try:
        _, document = decode_yaml(read_bytes(path), constructor=SchemaConstructor)
    except (OSError, PaperDataError) as exc:
        raise SchemaLoadError(f"{path.name}: cannot read schema file: {exc}") from exc
    if not isinstance(document, dict):
        raise SchemaLoadError(f"{path.name}: expected a schema mapping")
    return document


def check_references(schema, origins):
    resolver = Registry().resolver_with_root(DRAFT202012.create_resource(schema))

    def visit(value, path=()):
        if isinstance(value, dict):
            source = origins.get(path[:2], ROOT_FILE)
            if path and "$id" in value:
                raise SchemaLoadError(
                    f"{source}: {'.'.join(map(str, path))}.$id: nested schema IDs are unsupported"
                )
            if "$dynamicRef" in value or "$recursiveRef" in value:
                raise SchemaLoadError(f"{source}: {'.'.join(map(str, path))}: use a local $ref")
            ref = value.get("$ref")
            if ref is not None:
                try:
                    if ref != "#" and not ref.startswith("#/"):
                        raise ValueError("Only local JSON pointers are supported")
                    if re.search(r"~(?![01])", unquote(ref)):
                        raise ValueError("Invalid JSON Pointer escape")
                    target = resolver.lookup(ref).contents
                    if not isinstance(target, (dict, bool)):
                        raise ValueError("Reference target must be a schema")
                except (Unresolvable, KeyError, IndexError, TypeError, ValueError) as exc:
                    raise SchemaLoadError(
                        f"{source}: {'.'.join(map(str, path))}.$ref: invalid reference {ref!r}"
                    ) from exc
            for key, item in value.items():
                visit(item, (*path, key))
        elif isinstance(value, list):
            for index, item in enumerate(value):
                visit(item, (*path, index))

    visit(schema)


def load_schema(directory=SCHEMA_DIR):
    """Return a fresh, self-contained Draft 2020-12 JSON Schema."""
    schema = read_yaml(directory / ROOT_FILE)
    origins = {}
    for key in MERGED_KEYS:
        if not isinstance(schema.get(key), dict):
            raise SchemaLoadError(f"{ROOT_FILE}: {key}: expected a mapping")
        origins.update({(key, name): ROOT_FILE for name in schema[key]})
    for filename in MODULES:
        fragment = read_yaml(directory / filename)
        if not fragment:
            raise SchemaLoadError(f"{filename}: expected a nonempty schema fragment")
        for key, values in fragment.items():
            if key not in MERGED_KEYS or not isinstance(values, dict):
                raise SchemaLoadError(f"{filename}: {key}: expected properties or $defs mapping")
            for name, value in values.items():
                if name in schema[key]:
                    raise SchemaLoadError(
                        f"{filename}: {key}.{name}: duplicate definition (already in {origins[key, name]})"
                    )
                schema[key][name] = value
                origins[key, name] = filename
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as exc:
        path = tuple(exc.absolute_path)
        source = origins.get(path[:2], ROOT_FILE)
        raise SchemaLoadError(f"{source}: {'.'.join(map(str, path))}: {exc.message}") from exc
    check_references(schema, origins)
    return schema


def schema_json(schema):
    return json.dumps(schema, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def run(*, check: bool = False, out: Path | None = None):
    if check == (out is not None):
        fail("Choose --check or --out")
    try:
        schema = load_schema()
        if out:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(schema_json(schema), encoding="utf-8", newline="\n")
    except ValueError as exc:
        fail(str(exc))
