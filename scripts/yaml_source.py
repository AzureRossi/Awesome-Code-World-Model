"""Bounded YAML source access before ordinary or privileged catalog parsing."""

import yaml

MAX_FILE_BYTES = 256 * 1024
MAX_YAML_EVENTS = 20_000
MAX_YAML_DEPTH = 32


class PaperDataError(ValueError):
    """An invalid or unsafe data document."""


class PaperLoader(yaml.SafeLoader):
    """Reject repeated or nonstring keys before YAML silently replaces a fact."""

    def construct_mapping(self, node, deep=False):
        if isinstance(node, yaml.MappingNode):
            seen = set()
            for key_node, _ in node.value:
                key = self.construct_object(key_node, deep=False)
                if not isinstance(key, str):
                    raise yaml.constructor.ConstructorError(None, None, 'Paper mapping keys must be strings', key_node.start_mark)
                if key in seen:
                    raise yaml.constructor.ConstructorError(None, None, f'Duplicate mapping key: {key}', key_node.start_mark)
                seen.add(key)
        return super().construct_mapping(node, deep=deep)


def read_bytes(path):
    """Read one ordinary file without allocating an unbounded buffer."""
    if path.is_symlink() or not path.is_file():
        raise PaperDataError('Expected an ordinary YAML source file')
    with path.open('rb') as stream:
        return stream.read(MAX_FILE_BYTES + 1)


def decode_yaml(content, loader=PaperLoader):
    if not isinstance(content, bytes) or len(content) > MAX_FILE_BYTES:
        raise PaperDataError('YAML exceeds the size limit')
    try:
        text = content.decode('utf-8')
        depth = 0
        for index, event in enumerate(yaml.parse(text, Loader=loader)):
            if index >= MAX_YAML_EVENTS or isinstance(event, yaml.AliasEvent) or getattr(event, 'anchor', None):
                raise PaperDataError('YAML contains anchors or aliases, or exceeds the node limit')
            if isinstance(event, (yaml.MappingStartEvent, yaml.SequenceStartEvent)):
                depth += 1
                if depth > MAX_YAML_DEPTH:
                    raise PaperDataError('YAML is nested too deeply')
            elif isinstance(event, (yaml.MappingEndEvent, yaml.SequenceEndEvent)):
                depth -= 1
        return text, yaml.load(text, Loader=loader)
    except (UnicodeError, yaml.YAMLError, RecursionError, TypeError) as exc:
        raise PaperDataError(str(exc)) from None
