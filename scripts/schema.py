"""Assemble and validate the source schema; export the self-contained JSON Schema."""

import argparse
import json
import re
from math import isfinite
from pathlib import Path
from urllib.parse import unquote

import yaml
from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError

SCHEMA_DIR = Path(__file__).resolve().parents[1] / 'schema'
ROOT_FILE = 'paper.schema.yaml'
# Preserve the original property order for validation diagnostics and intake prompts.
MODULES = ('datasets.yaml', 'annotations.yaml', 'technical.yaml', 'training.yaml',
           'evaluation.yaml', 'common.yaml', 'resources.yaml', 'identity.yaml')
MERGED_KEYS = ('properties', '$defs')


class SchemaLoadError(ValueError):
    """An invalid or missing schema source."""


def read_yaml(path):
    """Read plain JSON-compatible YAML and diagnose ambiguous or duplicate keys."""
    try:
        loader = yaml.SafeLoader(path.read_text(encoding='utf-8'))
    except OSError as exc:
        raise SchemaLoadError(f'{path.name}: cannot read schema file: {exc.strerror}') from exc

    def invalid(node, location, message):
        raise SchemaLoadError(f'{path.name}:{node.start_mark.line + 1}: {location}: {message}')

    def construct(node, location, ancestors):
        if node in ancestors:
            invalid(node, location, 'Cyclic YAML alias')
        ancestors = ancestors | {node}
        if isinstance(node, yaml.MappingNode) and node.tag == 'tag:yaml.org,2002:map':
            result = {}
            for key_node, value_node in node.value:
                key = construct(key_node, location, ancestors)
                if not isinstance(key, str):
                    invalid(key_node, location, 'Mapping keys must be strings')
                child = f'{location}.{key}'
                if key in result:
                    invalid(key_node, child, 'Duplicate mapping key')
                result[key] = construct(value_node, child, ancestors)
            return result
        if isinstance(node, yaml.SequenceNode) and node.tag == 'tag:yaml.org,2002:seq':
            return [construct(item, f'{location}[{i}]', ancestors) for i, item in enumerate(node.value)]
        if not isinstance(node, yaml.ScalarNode):
            invalid(node, location, 'Expected a plain JSON value')
        try:
            value = loader.construct_object(node, deep=True)
        except yaml.YAMLError as exc:
            invalid(node, location, exc.problem or str(exc))
        if type(value) not in (str, int, float, bool, type(None)) or (type(value) is float and not isfinite(value)):
            invalid(node, location, 'Expected a finite JSON value (quote date-like strings)')
        if type(value) in (int, float) and not re.fullmatch(r'-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?', node.value):
            invalid(node, location, 'Use JSON numeric syntax or quote the string')
        if type(value) is bool and node.value not in ('true', 'false'):
            invalid(node, location, 'Use true/false for booleans or quote the string')
        return value

    try:
        node = loader.get_single_node()
        if node is None:
            raise SchemaLoadError(f'{path.name}: empty schema file')
        document = construct(node, '$', set())
        if not isinstance(document, dict):
            raise SchemaLoadError(f'{path.name}: expected a schema mapping')
        return document
    except yaml.YAMLError as exc:
        raise SchemaLoadError(f'{path.name}: {exc}') from exc
    finally:
        loader.dispose()


def check_references(schema, origins):
    def visit(value, path=()):
        if isinstance(value, dict):
            source = origins.get(path[:2], ROOT_FILE)
            if path and '$id' in value:
                raise SchemaLoadError(f'{source}: {".".join(map(str, path))}.$id: nested schema IDs are unsupported')
            if '$dynamicRef' in value or '$recursiveRef' in value:
                raise SchemaLoadError(f'{source}: {".".join(map(str, path))}: use a local $ref')
            ref = value.get('$ref')
            if ref is not None:
                target = schema
                try:
                    if ref != '#' and not ref.startswith('#/'):
                        raise ValueError('Only local JSON Pointer references are supported')
                    if ref != '#':
                        for part in unquote(ref[2:]).split('/'):
                            if re.search(r'~(?![01])', part):
                                raise ValueError('Invalid JSON Pointer escape')
                            key = part.replace('~1', '/').replace('~0', '~')
                            if isinstance(target, list):
                                if not re.fullmatch(r'0|[1-9][0-9]*', key):
                                    raise ValueError('Invalid JSON Pointer array index')
                                target = target[int(key)]
                            else:
                                target = target[key]
                    if not isinstance(target, (dict, bool)):
                        raise ValueError('Reference target must be a schema')
                except (KeyError, IndexError, TypeError, ValueError) as exc:
                    raise SchemaLoadError(f'{source}: {".".join(map(str, path))}.$ref: invalid reference {ref!r}') from exc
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
            raise SchemaLoadError(f'{ROOT_FILE}: {key}: expected a mapping')
        origins.update({(key, name): ROOT_FILE for name in schema[key]})
    for filename in MODULES:
        fragment = read_yaml(directory / filename)
        if not fragment:
            raise SchemaLoadError(f'{filename}: expected a nonempty schema fragment')
        for key, values in fragment.items():
            if key not in MERGED_KEYS or not isinstance(values, dict):
                raise SchemaLoadError(f'{filename}: {key}: expected properties or $defs mapping')
            for name, value in values.items():
                if name in schema[key]:
                    raise SchemaLoadError(f'{filename}: {key}.{name}: duplicate definition (already in {origins[key, name]})')
                schema[key][name] = value
                origins[key, name] = filename
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as exc:
        path = tuple(exc.absolute_path)
        source = origins.get(path[:2], ROOT_FILE)
        raise SchemaLoadError(f'{source}: {".".join(map(str, path))}: {exc.message}') from exc
    check_references(schema, origins)
    return schema


def schema_json(schema):
    return json.dumps(schema, ensure_ascii=False, indent=2, allow_nan=False) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check', action='store_true', help='Check the source schema')
    mode.add_argument('--out', type=Path, help='Export a self-contained JSON Schema')
    args = parser.parse_args()
    try:
        schema = load_schema()
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(schema_json(schema), encoding='utf-8', newline='\n')
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
