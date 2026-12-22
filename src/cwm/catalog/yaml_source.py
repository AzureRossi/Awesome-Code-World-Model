"""Bounded YAML source access before ordinary or privileged catalog parsing."""

from ruamel.yaml import YAML, YAMLError
from ruamel.yaml.constructor import SafeConstructor
from ruamel.yaml.events import AliasEvent, CollectionEndEvent, CollectionStartEvent, DocumentStartEvent
from ruamel.yaml.parser import Parser

MAX_FILE_BYTES = 256 * 1024
MAX_YAML_EVENTS = 20_000
MAX_YAML_DEPTH = 32


class PaperDataError(ValueError):
    """An invalid or unsafe data document."""


class BoundedParser(Parser):
    """Apply catalog limits while ruamel consumes the event stream once."""

    count = depth = 0

    def get_event(self):
        event = super().get_event()
        self.count += 1
        if self.count > MAX_YAML_EVENTS or isinstance(event, AliasEvent) or getattr(event, "anchor", None):
            raise PaperDataError("YAML contains anchors or aliases, or exceeds the node limit")
        if getattr(event, "tag", None) is not None:
            raise PaperDataError("Explicit YAML tags are not allowed")
        if isinstance(event, CollectionStartEvent):
            self.depth += 1
            if self.depth > MAX_YAML_DEPTH:
                raise PaperDataError("YAML is nested too deeply")
        elif isinstance(event, CollectionEndEvent):
            self.depth -= 1
        elif isinstance(event, DocumentStartEvent) and event.version not in (None, (1, 2)):
            raise PaperDataError("Expected YAML 1.2")
        return event


class CatalogConstructor(SafeConstructor):
    def construct_mapping(self, node, deep=False):
        for key, _ in node.value:
            if key.tag != "tag:yaml.org,2002:str":
                raise PaperDataError(f"Paper mapping keys must be strings at line {key.start_mark.line + 1}")
        return super().construct_mapping(node, deep=deep)


def read_bytes(path):
    """Read one ordinary file without allocating an unbounded buffer."""
    if path.is_symlink() or not path.is_file():
        raise PaperDataError("Expected an ordinary YAML source file")
    with path.open("rb") as stream:
        return stream.read(MAX_FILE_BYTES + 1)


def decode_yaml(content, *, constructor=CatalogConstructor):
    if not isinstance(content, bytes) or len(content) > MAX_FILE_BYTES:
        raise PaperDataError("YAML exceeds the size limit")
    try:
        text = content.decode("utf-8")
        engine = YAML(typ="safe", pure=True)
        engine.Parser = BoundedParser
        engine.Constructor = constructor
        return text, engine.load(text)
    except PaperDataError:
        raise
    except (YAMLError, RecursionError, TypeError, ValueError, OverflowError) as exc:
        raise PaperDataError(str(exc)) from None
