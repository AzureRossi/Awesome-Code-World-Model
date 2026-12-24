"""Decode persisted JSON mappings without silently overwriting duplicate keys."""

import hashlib
import json

from cwm.errors import CwmError


def _unique_mapping(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise CwmError("Duplicate JSON object key")
    return result


def decode_json(content):
    return json.loads(content, object_pairs_hook=_unique_mapping)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
