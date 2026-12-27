"""Numeric counters only. No prompts, URLs, model output or exception text."""

import os
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from io import StringIO

from ruamel.yaml import YAML


def estimate_usd(model, counts):
    read = counts.cache_read_tokens
    write = counts.cache_write_tokens
    ordinary = counts.input_tokens - read - write
    return (
        ordinary * model.input
        + read * model.cache_read
        + write * model.cache_write
        + counts.output_tokens * model.output
    ) / 1_000_000


@contextmanager
def meter(model, counts):
    item = os.getenv("PR_NUMBER") or os.getenv("CWM_ISSUE_NUMBER")
    if not item or not os.getenv("GITHUB_ACTIONS"):
        yield
        return
    started = time.monotonic()
    outcome = "interrupted"
    try:
        yield
        outcome = "completed"
    finally:
        try:
            record = {
                "schema": 1,
                "recorded_utc": datetime.now(UTC).isoformat(),
                "workflow": os.getenv("GITHUB_WORKFLOW"),
                "run_id": os.environ["GITHUB_RUN_ID"],
                "attempt": int(os.environ["GITHUB_RUN_ATTEMPT"]),
                "job": os.environ["GITHUB_JOB"],
                "pr" if os.getenv("PR_NUMBER") else "issue": int(item),
                "model": model.name,
                "session": outcome,
                "seconds": round(time.monotonic() - started, 2),
                "requests": counts.requests,
                "tool_calls": counts.tool_calls,
                "input_tokens": counts.input_tokens,
                "output_tokens": counts.output_tokens,
                "cache_read_tokens": counts.cache_read_tokens,
                "cache_write_tokens": counts.cache_write_tokens,
                "estimated_usd": estimate_usd(model, counts)
                if counts.input_tokens or counts.output_tokens
                else None,
            }
            output = StringIO()
            YAML().dump(record, output)
            cost = record["estimated_usd"]
            price = "unknown cost" if cost is None else f"estimated ${cost:.6f}"
            total = counts.input_tokens + counts.output_tokens
            print(f"::group::CWM_USAGE | {outcome} | {total:,} reported tokens | {price}")
            print(output.getvalue(), end="")
            print("::endgroup::", flush=True)
            run_summary(
                [dict(record, stage="Review" if "pr" in record else "Issue intake", spent=cost)],
                partial=outcome != "completed",
            )
        except Exception:
            print("CWM_USAGE unavailable", flush=True)


def run_summary(rows, *, partial=False):
    """Only trusted model configuration and numeric usage go into the public summary."""
    from cwm import actions
    from cwm.review import markdown_literal

    if not os.getenv("GITHUB_STEP_SUMMARY"):
        return
    try:
        total = sum(r["input_tokens"] + r["output_tokens"] for r in rows)
        cost = sum(r["spent"] for r in rows if r["spent"] is not None)
        price = f"${cost:.6f}" if total and all(r["spent"] is not None for r in rows) else "unknown"
        lines = [
            "## Model usage" + (" (partial)" if partial else ""),
            "",
            f"**{total:,} reported tokens** · Estimated cost **{price}**",
            "",
            "| Stage | Model | Input | Cache read | Cache write | Output | Est. USD |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
        ]
        for row in rows:
            values = [
                f"{row[k]:,}"
                for k in ("input_tokens", "cache_read_tokens", "cache_write_tokens", "output_tokens")
            ]
            price = f"{row['spent']:.6f}" if row["spent"] is not None else "unknown"
            lines.append(
                "| " + " | ".join([row["stage"], markdown_literal(row["model"]), *values, price]) + " |"
            )
        lines.extend(["", "Cache reads and writes are included in input. Only reported usage is counted."])
        actions.summary("\n".join(lines))
    except Exception:
        actions.warning("Unable to write the model usage summary.")
