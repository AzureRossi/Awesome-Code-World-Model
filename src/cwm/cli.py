"""Command line interface for the repository checkout."""

import json
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Literal

from cyclopts import App

from cwm import ROOT
from cwm.errors import fail
from cwm.workflow_cli import internal

app = App(name="cwm", help="Maintain and search the Code World Models catalog.")

app.command(internal)
for name, target, description in [
    ("format", "catalog.format_papers", "Check paper YAML by default. Use --write to apply changes."),
    ("schema", "catalog.schema", "Check the schema with --check or export JSON with --out FILE."),
    ("audit", "intake.audit", "Check resource URLs and report availability."),
    (
        "enrich",
        "intake.enrich",
        "Report coverage gaps or validate a draft proposal. Repeat --paper and --module to filter.",
    ),
    ("review", "review.review_papers", "Compare changes against a base SHA and print a review checklist."),
]:
    app.command(f"cwm.{target}:run", name=name, help=description)


@app.command
def maintain(
    action: Literal["daily", "weekly", "status"] = "status",
    *,
    dry_run: bool = False,
    limit: int | None = None,
    paid: bool = False,
    candidate: str | None = None,
):
    """Inspect the queue or collect sources locally. Use --paid for model calls. Never submit."""
    from cwm.maintenance.maintain import run

    if candidate and action != "status":
        fail("Use --candidate with status")
    return run(action, dry_run=dry_run, limit=limit, paid=paid, candidate=candidate)


Output = Literal["text", "json"]


def report(operation, format, repository=None, *, allow_draft=False):
    """Emit the diagnostic array once, after validation and all requested I/O."""
    from jinja2 import TemplateError

    from cwm import build as pipeline
    from cwm.catalog.core import ValidationError

    errors = []
    try:
        source = pipeline.load(repository, allow_draft=allow_draft)
        warning = operation(source)
        if warning:
            print(f"::warning::{warning}", file=sys.stderr)
    except pipeline.InvalidCatalog as exc:
        errors = exc.errors
    except (OSError, ValueError, TemplateError) as exc:
        errors = [ValidationError("", "", "operation", str(exc), "Check the source and destination paths.")]
    if format == "json":
        print(json.dumps([asdict(e) for e in errors], ensure_ascii=False, indent=2))
    elif errors:
        for e in errors:
            print(f"{e.file}: {e.field} [{e.code}] {e.message} — {e.hint}", file=sys.stderr)
    else:
        print(f"Validated {len(source.catalog['papers'])} papers.")
    return int(bool(errors))


@app.command
def check(*, allow_draft: bool = False, format: Output = "text"):
    """Validate records and the generated README. Draft checks skip the README."""
    from cwm.build import sync_readme

    return report(
        lambda source: None if allow_draft else sync_readme(source, check=True),
        format,
        allow_draft=allow_draft,
    )


@app.command
def build(
    *,
    out: Path | None = None,
    repository: str | None = None,
    format: Output = "text",
):
    """Build the static site offline using data/metrics.json."""
    from cwm.build import publish

    return report(lambda source: publish(source, out), format, repository)


@app.command
def metrics():
    """Refresh GitHub and Hugging Face observations in data/metrics.json."""
    import os

    from cwm.build import load
    from cwm.publishing.metrics import refresh

    token = os.getenv("GITHUB_TOKEN") or os.getenv("GH_TOKEN")
    if not token:
        print("No GitHub token. Refreshing Hugging Face only.", file=sys.stderr)
    refresh(load().public_catalog["papers"], token)


@app.command
def sync_readme(*, format: Output = "text"):
    """Regenerate README.md from the validated catalog."""
    from cwm.build import sync_readme

    return report(sync_readme, format)


@app.command
def query_input():
    """Stream validated source records and vocabularies as JSON."""
    from cwm.build import query_data

    print(json.dumps(query_data(), ensure_ascii=False, allow_nan=False))


@app.command
def query(
    *terms: str,
    entity: Literal["papers", "datasets", "benchmarks"] = "papers",
    format: Literal["json", "csv", "bibtex"] = "json",
    ids: bool = False,
    node: str | None = None,
    direct: bool = False,
    sort: Literal["newest", "oldest", "title", "stars", "upvotes", "curation"] | None = None,
    stdin: bool = False,
    catalog: Path | None = None,
    vocabularies: Path | None = None,
    curation: Path | None = None,
):
    """Search validated records or use --stdin or --catalog.

    Examples: cwm query 'code.released == True' --ids
    and cwm query --entity benchmarks --format csv.
    Use missing(path) for unrecorded facts. Bind conditions to one object with
    any(e.role == "used" and e.suite == "SIMPLER" for e in technical_details.evaluations)."""
    if stdin and catalog:
        fail("Choose --stdin or --catalog")
    if (vocabularies or curation) and not catalog:
        fail("--vocabularies and --curation require --catalog")
    if direct and not node:
        fail("--direct requires --node")
    from cwm.catalog.json_source import decode_json

    if stdin:
        payload = decode_json(sys.stdin.read())
        if not isinstance(payload, dict) or not {"catalog", "vocabularies"} <= payload.keys():
            fail("Expected a catalog and vocabularies on stdin")
    elif catalog:
        payload = {
            "catalog": decode_json(catalog.read_bytes()),
            "vocabularies": decode_json(
                (vocabularies or catalog.with_name("vocabularies.json")).read_bytes()
            ),
        }
        if curation:
            payload["curation"] = decode_json(curation.read_bytes())
    else:
        from cwm.build import query_data

        payload = query_data()
    if "fields" in payload["catalog"] and "schema" in payload["catalog"]:
        fail("Use the full papers.json records, or a full-record export, for queries.")
    if "fields" not in payload["vocabularies"]:
        if catalog:
            directory = (vocabularies or catalog).parent
            fields = directory / "fields.json"
            if not fields.is_file():
                fail("Use fields.json from the same build as the selected catalog and vocabularies.")
            payload["vocabularies"]["fields"] = decode_json(fields.read_bytes())
        else:
            fail("Query input must include the field catalog produced by cwm query-input.")
    text = " ".join(terms)
    request = {
        "data": payload,
        "text": text.strip(),
        "entity": entity,
        "format": format,
        "ids": ids,
        "node": node,
        "direct": direct,
        "sort": sort,
    }
    return subprocess.run(
        ["node", str(ROOT / "site/query.cjs")],
        input=json.dumps(request, ensure_ascii=False, allow_nan=False).encode(),
    ).returncode


@app.command
def identify(source: str, /, *, title: str | None = None, short_title: str | None = None):
    """Resolve a publication identifier, optionally suggesting a permanent ID."""
    from cwm.catalog.core import load_catalog
    from cwm.catalog.identifiers import identifier_index, identifier_key, new_paper_id

    key = identifier_key(source)
    if not key:
        fail("Unrecognized identifier")
    catalog, _ = load_catalog()
    if catalog.get("_errors"):
        fail("Repair malformed paper records before lookup")
    papers = catalog["papers"]
    match = identifier_index(papers)["by_external"].get(key)
    result = {"identifier": key, "id": match}
    if not match and title:
        result["suggested_id"] = new_paper_id(short_title, title, [key], {p["id"] for p in papers})
    print(json.dumps(result))


@app.command
def preview(*, mock: bool = False, port: int = 8000):
    """Build and serve a temporary local site. --mock uses sample metrics only."""
    from tempfile import TemporaryDirectory

    from cwm.build import load, publish

    with TemporaryDirectory() as tmp:
        directory = Path(tmp) / "site"
        publish(load(), directory, mock=mock)
        _serve(directory, port)


@app.command
def serve(*, port: int = 8000):
    """Serve an existing dist directory on localhost."""
    _serve(ROOT / "dist", port)


def _serve(directory, port):
    from functools import partial
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

    if not (directory / "index.html").is_file():
        fail("Run cwm build first")
    with ThreadingHTTPServer(
        ("127.0.0.1", port), partial(SimpleHTTPRequestHandler, directory=str(directory))
    ) as server:
        print(f"http://127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()


def main():
    if Path(__file__).resolve().parent != ROOT / "src/cwm" or not (ROOT / "pyproject.toml").is_file():
        fail("Run uv sync in the catalog checkout to install cwm in editable mode.")
    try:
        return app(result_action="return_value")
    except ModuleNotFoundError as exc:
        if exc.name not in {"openai", "pydantic_ai", "pypdf"}:
            raise
        fail("This command needs the agent group. Run uv run --group agent cwm ...")
    except (OSError, ValueError) as exc:
        fail(str(exc), 1)
