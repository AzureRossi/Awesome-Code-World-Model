"""Bounded YAML source access before ordinary or privileged catalog parsing."""

from ruamel.yaml import YAML, YAMLError
from ruamel.yaml.events import DocumentStartEvent

from cwm.errors import CwmError

MAX_FILE_BYTES = 256 * 1024
MAX_YAML_EVENTS = 20_000
MAX_YAML_DEPTH = 32


class PaperDataError(CwmError):
    """An invalid or unsafe data document."""


def check_structure(text):
    for count, event in enumerate(YAML(typ="safe", pure=True).parse(text), 1):
        if count > MAX_YAML_EVENTS or getattr(event, "anchor", None):
            raise PaperDataError("YAML contains anchors or aliases, or exceeds the node limit")
        if getattr(event, "tag", None) is not None:
            raise PaperDataError("Explicit YAML tags are not allowed")
        if getattr(event, "value", None) == "<<" and not event.style:
            raise PaperDataError("YAML merge keys are not allowed")
        if isinstance(event, DocumentStartEvent) and event.version not in (None, (1, 2)):
            raise PaperDataError("Expected YAML 1.2")


def check_keys(value):
    if isinstance(value, dict):
        for key, child in value.items():
            if not isinstance(key, str):
                raise PaperDataError("Paper mapping keys must be strings")
            check_keys(child)
    elif isinstance(value, list):
        for item in value:
            check_keys(item)


def regular_file(path):
    return not path.is_symlink() and path.is_file()


def regular_directory(path):
    return not path.is_symlink() and path.is_dir()


def read_bytes(path):
    """Read one ordinary file without allocating an unbounded buffer."""
    if not regular_file(path):
        raise PaperDataError("Expected an ordinary YAML source file")
    with path.open("rb") as stream:
        return stream.read(MAX_FILE_BYTES + 1)


def load_yaml(path):
    return decode_yaml(read_bytes(path))[1]


def decode_yaml(content):
    if not isinstance(content, bytes) or len(content) > MAX_FILE_BYTES:
        raise PaperDataError("YAML exceeds the size limit")
    try:
        text = content.decode("utf-8")
        check_structure(text)
        engine = YAML(typ="safe", pure=True)
        engine.max_depth = MAX_YAML_DEPTH
        value = engine.load(text)
        check_keys(value)
        return text, value
    except PaperDataError:
        raise
    except (YAMLError, RecursionError, TypeError, ValueError, OverflowError) as exc:
        raise PaperDataError(str(exc)) from exc
