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
    """Inspect the queue or run local discovery and preparation. Never submit."""
    from cwm.maintenance.maintain import run

    if candidate and action != "status":
        fail("Use --candidate with status")
    return run(action, dry_run=dry_run, limit=limit, paid=paid, candidate=candidate)


Output = Literal["text", "json"]


def report(operation, format, repository, *, allow_draft=False):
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
def check(
    *,
    docs: bool = False,
    allow_draft: bool = False,
    format: Output = "text",
    repository: str | None = None,
    defer_data_only_from: str | None = None,
):
    """Validate data without writing. Add --docs to check generated documents."""
    from cwm.build import check_documents

    if docs and allow_draft:
        fail("--allow-draft cannot check documents")
    if defer_data_only_from is not None and not docs:
        fail("--defer-data-only-from requires --docs")
    return report(
        lambda source: check_documents(source, defer_data_only_from) if docs else None,
        format,
        repository,
        allow_draft=allow_draft,
    )


@app.command
def build(
    *,
    out: Path | None = None,
    repository: str | None = None,
    github_stars: bool = False,
    community_signals: bool = False,
    signal_cache: Path | None = None,
    format: Output = "text",
):
    """Build the static site (default dist) without updating tracked documents."""
    from functools import partial

    from cwm.build import publish

    return report(
        partial(
            publish,
            out=out,
            github_stars=github_stars,
            community_signals=community_signals,
            signal_cache=signal_cache,
        ),
        format,
        repository,
    )


@app.command
def sync_docs(*, repository: str | None = None, format: Output = "text"):
    """Synchronize the tracked README and benchmark atlas."""
    from cwm.build import sync_documents

    return report(sync_documents, format, repository)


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
    stdin: bool = False,
    catalog: Path | None = None,
    vocabularies: Path | None = None,
    curation: Path | None = None,
):
    """Search validated sources by default, or use --stdin or a built --catalog."""
    if stdin and catalog:
        fail("Choose --stdin or --catalog")
    if (vocabularies or curation) and not catalog:
        fail("--vocabularies and --curation require --catalog")
    if direct and not node:
        fail("--direct requires --node")
    if stdin:
        payload = json.load(sys.stdin)
        if not isinstance(payload, dict) or not {"catalog", "vocabularies"} <= payload.keys():
            fail("Expected a catalog and vocabularies on stdin")
    elif catalog:
        payload = {
            "catalog": json.loads(catalog.read_bytes()),
            "vocabularies": json.loads((vocabularies or catalog.with_name("vocabularies.json")).read_bytes()),
        }
        if curation:
            payload["curation"] = json.loads(curation.read_bytes())
    else:
        from cwm.build import query_data

        payload = query_data()
    text = " ".join(terms)
    if node:
        text += (" node_direct:" if direct else " node:") + node
    request = {"data": payload, "text": text.strip(), "entity": entity, "format": format, "ids": ids}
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
def serve(*, port: int = 8000):
    """Preview the existing dist directory on localhost."""
    from functools import partial
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

    directory = ROOT / "dist"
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
