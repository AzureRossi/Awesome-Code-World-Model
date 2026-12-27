"""Per-run native counters only. Never persist prompts, responses or provider details."""

import json
import os
import sys
from collections import defaultdict
from contextlib import contextmanager
from contextvars import ContextVar

from cwm import actions
from cwm.review import markdown_literal

_sessions = ContextVar("usage_sessions", default=None)
_COUNTERS = (
    "requests",
    "tool_calls",
    "input_tokens",
    "cache_read_tokens",
    "cache_write_tokens",
    "output_tokens",
)


@contextmanager
def collect_usage():
    """Group sessions after all workers have drained, including on failure."""
    from pydantic_ai import RunUsage

    sessions, rows = [], []
    token = _sessions.set(sessions)
    partial = True
    try:
        yield rows
        partial = False
    finally:
        _sessions.reset(token)
        totals = defaultdict(RunUsage)
        for stage, model, counts in sessions:
            totals[stage, model].incr(counts)
        for (stage, model), counts in sorted(totals.items()):
            rows.append(dict(stage=stage, model=model, **{k: getattr(counts, k) for k in _COUNTERS}))
        if rows and os.getenv("GITHUB_ACTIONS"):
            try:
                print("CWM_USAGE", json.dumps(dict(partial=partial, usage=rows)), file=sys.stderr, flush=True)
                lines = [
                    "## Model usage" + (" (partial)" if partial else ""),
                    "",
                    "| Stage | Model | Requests | Tools | Input | Cache read | Cache write | Output |",
                    "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
                ]
                for row in rows:
                    values = [
                        row["stage"],
                        markdown_literal(row["model"]),
                        *(f"{row[k]:,}" for k in _COUNTERS),
                    ]
                    lines.append("| " + " | ".join(values) + " |")
                actions.summary("\n".join(lines))
            except OSError:
                actions.warning("Unable to write the model usage summary.")


@contextmanager
def meter(stage, model, counts):
    if not isinstance(model, str):
        yield
        return
    if (sessions := _sessions.get()) is None:
        with collect_usage():
            _sessions.get().append((stage, model, counts))
            yield
    else:
        sessions.append((stage, model, counts))
        yield
