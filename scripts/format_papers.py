#!/usr/bin/env python3
"""Write paper cards in a consistent, comment-preserving YAML format."""

import argparse
import os
import stat
import tempfile
from collections.abc import Mapping
from copy import deepcopy
from io import StringIO
from pathlib import Path

import yaml
from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap, CommentedSeq
from ruamel.yaml.resolver import VersionedResolver
from yaml_source import PaperDataError, decode_yaml, read_bytes
from ruamel.yaml.scalarstring import (DoubleQuotedScalarString, FoldedScalarString,
                                      LiteralScalarString, SingleQuotedScalarString)


ROOT = Path(__file__).resolve().parents[1]
WIDTH = 100
GROUPS = (
    ('id', 'title', 'short_title', 'authors', 'institutions'),
    ('publications', 'published', 'date_basis', 'identifiers'),
    ('summary',),
    ('scope', 'tasks', 'contributions', 'dimensions'),
    ('code_usage', 'worlds', 'proxies', 'conditioning', 'components'),
    ('models', 'model_overview', 'training'),
    ('datasets',),
    ('benchmarks', 'evaluations', 'relations'),
    ('resources', 'resources_checked', 'resources_note'),
    ('performance_note',),
    ('author_statements', 'verification', 'module_coverage', 'added'),
    ('abstract',),
)
FIELD_ORDER = tuple(key for group in GROUPS for key in group)
NESTED_ORDER = {
    'publications': ('type', 'venue', 'year', 'date', 'updated', 'version', 'arxiv', 'doi', 'openreview',
                     'identifiers', 'title', 'authors', 'recognition', 'source', 'resource', 'provenance', 'evidence'),
    'resources': ('id', 'kind', 'url', 'role', 'provenance', 'note', 'reachability', 'checked', 'evidence'),
    'datasets': ('id', 'name', 'parent', 'version', 'origin', 'purpose', 'modalities', 'coverage', 'access', 'scale',
                 'scale_note', 'resource', 'releases', 'license', 'annotations', 'paired_with', 'exclusions',
                 'evidence', 'other_terms'),
    'model_overview': ('base_models', 'training_methods', 'engines', 'delivery', 'inference_acceleration'),
    'benchmarks': ('id', 'name', 'input', 'artifact', 'checks', 'caveat', 'source'),
}


class CatalogResolver(VersionedResolver):
    @property
    def versioned_resolver(self):
        """Use the catalog loader's implicit scalar resolution rules."""
        return yaml.SafeLoader.yaml_implicit_resolvers


def yaml_engine():
    engine = YAML(typ='rt')
    engine.Resolver = CatalogResolver
    # Match PyYAML's reader so existing unquoted booleans and numbers keep their types.
    engine.version = (1, 1)
    engine.width = WIDTH
    engine.indent(mapping=2, sequence=4, offset=2)
    return engine


def scalar(value):
    if not isinstance(value, str):
        # Normalize round-trip numeric presentation (e.g. octal or hexadecimal).
        if isinstance(value, bool):
            return bool(value)
        if isinstance(value, int):
            return int(value)
        if isinstance(value, float):
            return float(value)
        return value
    if any(character in '\r\x85\u2028\u2029' or (ord(character) < 32 and character not in '\n\t')
           for character in value):
        return DoubleQuotedScalarString(value)
    if '\n' in value:
        return LiteralScalarString(value)
    if len(value) > WIDTH - 30 and value == value.strip():
        return FoldedScalarString(value)
    # Quote strings resolved as booleans, numbers, null or dates by PyYAML.
    # Both the catalog loader and round-trip editor must agree on their meaning.
    if any(tag != 'tag:yaml.org,2002:str' and pattern.match(value)
           for tag, pattern in yaml.SafeLoader.yaml_implicit_resolvers.get(value[:1], [])):
        return SingleQuotedScalarString(value)
    return str(value)


def trailing_comment(container, key):
    """Locate ruamel's comment token after a mapping value or a sequence item."""
    entry = container.ca.items.get(key)
    slot = 2 if isinstance(container, CommentedMap) else 0
    if entry and entry[slot] is not None:
        return entry, slot
    child = container[key]
    if isinstance(child, CommentedMap) and child:
        return trailing_comment(child, next(reversed(child)))
    if isinstance(child, CommentedSeq) and child:
        return trailing_comment(child, len(child) - 1)
    return None


def attach_leading_comments(mapping):
    """Move standalone comments to the following sibling before reordering.

    The round-trip loader associates a standalone comment with the preceding
    value. Preserve the common convention of a comment introducing its next key.
    """
    keys = list(mapping)
    for previous, key in zip(keys, keys[1:]):
        if key not in (mapping.lc.data or {}):
            continue
        found = trailing_comment(mapping, previous)
        if found is None:
            continue
        entry, slot = found
        token = entry[slot]
        if not hasattr(token, 'value'):
            continue
        lines = token.value.split('\n')
        column = mapping.lc.key(key)[1]
        for index, line in enumerate(lines):
            indentation = token.start_mark.column if index == 0 else len(line) - len(line.lstrip())
            if not (line.lstrip().startswith('#') and indentation == column):
                continue
            # Keep inline and deeper comments with their original value.
            preceding = '\n'.join(lines[:index])
            if preceding.strip():
                token.value = preceding.rstrip('\n') + '\n'
            else:
                entry[slot] = None
            leading = '\n'.join(text.lstrip().removeprefix('#').removeprefix(' ')
                                for text in lines[index:]).rstrip('\n')
            mapping.yaml_set_comment_before_after_key(key, before=leading, indent=column)
            break


def prepare(value, field=None, root=False):
    if isinstance(value, Mapping):
        result = value if isinstance(value, CommentedMap) else CommentedMap(value)
        result.fa.set_block_style()
        order = FIELD_ORDER if root else NESTED_ORDER.get(field, ())
        if order:
            ordered = [key for key in order if key in result]
            ordered.extend(key for key in result if key not in order)
            if ordered != list(result):
                attach_leading_comments(result)
                for key in ordered:
                    result.move_to_end(key)
        for key, item in list(result.items()):
            result[key] = prepare(item, field=key)
        return result
    if isinstance(value, list):
        result = value if isinstance(value, CommentedSeq) else CommentedSeq(value)
        for index, item in enumerate(result):
            result[index] = prepare(item, field=field)
        compact = (all(not isinstance(item, (Mapping, list, LiteralScalarString, FoldedScalarString)) for item in result)
                   and sum(len(str(item)) + 3 for item in result) < WIDTH - 20
                   and not (result.ca.items or result.ca.comment or result.ca.end))
        if compact:
            result.fa.set_flow_style()
        else:
            result.fa.set_block_style()
        return result
    return scalar(value)


def plain_value(value):
    """Discard round-trip presentation metadata, including styled scalar subclasses."""
    if isinstance(value, Mapping):
        return {plain_value(key): plain_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [plain_value(item) for item in value]
    if isinstance(value, str):
        return str(value)
    if isinstance(value, bool):
        return bool(value)
    if isinstance(value, int):
        return int(value)
    if isinstance(value, float):
        return float(value)
    return value


def same_values(left, right):
    """Compare YAML data recursively, including exact scalar types."""
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(same_values(value, right[key]) for key, value in left.items())
    if isinstance(left, list):
        return len(left) == len(right) and all(same_values(a, b) for a, b in zip(left, right))
    return left == right


def render_paper(record):
    stream = StringIO()
    data = prepare(deepcopy(record), root=True)
    engine = yaml_engine()
    # Emit ordinary YAML without a version directive, with explicit nulls.
    engine.version = None
    engine.representer.add_representer(type(None), lambda representer, value: representer.represent_scalar('tag:yaml.org,2002:null', 'null'))
    engine.dump(data, stream)
    # The emitter preserves comments and their blank lines. Add one blank line
    # between populated top-level groups when there is no existing separation.
    lines = []
    sections = {key: index for index, group in enumerate(GROUPS) for key in group}
    previous = None
    for line in stream.getvalue().removesuffix('\n').split('\n'):
        key, separator, _ = line.partition(':')
        if separator and key in sections:
            section = sections[key]
            if previous is not None and section != previous and lines:
                boundary = len(lines)
                while boundary and lines[boundary - 1].startswith('#'):
                    boundary -= 1
                if boundary and lines[boundary - 1].strip():
                    lines.insert(boundary, '')
            previous = section
        lines.append(line)
    return '\n'.join(lines) + '\n'


def format_paper(record):
    """Serialize a plain or round-trip mapping, retaining comments and exact scalar values."""
    if not isinstance(record, Mapping):
        raise ValueError('Expected a paper mapping')
    content = render_paper(record)
    # A standalone comment moved before a sequence item's first mapping key
    # may initially be emitted after the dash. A round trip settles it into
    # the emitter's stable presentation.
    if isinstance(record, CommentedMap):
        content = render_paper(yaml_engine().load(content))
    if not same_values(plain_value(record), yaml.safe_load(content)):
        raise ValueError('Formatting would change YAML values or types')
    return content


def read_paper(path):
    text, _ = decode_yaml(read_bytes(path))
    return yaml_engine().load(text)


def atomic_write(path, content):
    """Replace a card only after its entire contents have been written."""
    mode = stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o644
    with tempfile.NamedTemporaryFile(mode='w', dir=path.parent, encoding='utf-8', newline='\n', delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()
            temporary.chmod(mode)
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def write_paper(path, record):
    """Write a new card or edit one loaded by read_paper, which retains comments."""
    atomic_write(Path(path), format_paper(record))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check', action='store_true', help='Check format without changing files')
    mode.add_argument('--write', action='store_true', help='Format paper YAML files in place')
    parser.add_argument('paths', type=Path, nargs='*', help='Paper files (defaults to data/papers/*.yaml)')
    args = parser.parse_args()
    changed = []
    directory = ROOT / 'data/papers'
    if not args.paths and (directory.parent.is_symlink() or directory.is_symlink() or not directory.is_dir()):
        parser.error('Expected an ordinary paper source directory')
    for path in args.paths or sorted(directory.glob('*.yaml')):
        try:
            original, value = decode_yaml(read_bytes(path))
            formatted = format_paper(yaml_engine().load(original))
        except (PaperDataError, OSError, ValueError) as exc:
            parser.error(f'{path}: {str(exc).replace("::", "∷")}')
        if original != formatted:
            # Verify the catalog's YAML reader sees identical values and types.
            if not same_values(value, yaml.safe_load(formatted)):
                parser.error(f'{path}: formatting would change YAML values')
            changed.append(path)
            if args.write:
                atomic_write(path, formatted)
    if args.check and changed:
        print('Noncanonical paper format:')
        print('\n'.join(str(path) for path in changed))
        return 1
    print(f'{"Formatted" if args.write else "Checked"} paper YAML ({len(changed)} changes).')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
