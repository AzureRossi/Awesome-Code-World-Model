"""Command line interface for the repository checkout."""

import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Literal

from cyclopts import App
from jinja2 import TemplateError
from pydantic import ValidationError as ModelError

from cwm import ROOT
from cwm.errors import CwmError, fail
from cwm.workflow_cli import internal

app = App(name="cwm", help="Maintain and search the Code World Models catalog.")

app.command(internal)
for name, target, description in [
    ("format", "catalog.format_papers", "Check paper YAML by default. Use --write to apply changes."),
    ("schema", "catalog.schema", "Check schemas by default. Export JSON with --out FILE."),
    ("audit", "intake.audit", "Check resource URLs and report availability."),
    ("review", "review.change_checklist", "Compare changes against a base SHA and print a review checklist."),
]:
    app.command(f"cwm.{target}:run", name=name, help=description)


app.command(
    "cwm.intake.check_proposal:check_proposal",
    name="check-proposal",
    help="Check an external draft against the catalog.",
)


@app.command(help="Report coverage gaps. Repeat --paper and --module to filter.")
def coverage(*, paper: list[str] | None = None, module: list[str] | None = None):
    from cwm.build import load
    from cwm.catalog.coverage import MODULE_FIELDS, inventory

    if module and set(module) - set(MODULE_FIELDS):
        fail("Unknown module. Choose from " + ", ".join(MODULE_FIELDS))
    papers = load().catalog["papers"]
    if paper:
        missing = set(paper) - {p["id"] for p in papers}
        if missing:
            raise CwmError("Unknown paper IDs: " + ", ".join(sorted(missing)))
        papers = [p for p in papers if p["id"] in paper]
    result = inventory(papers, module or MODULE_FIELDS, paper_details=bool(paper or module))
    print(json.dumps(result, ensure_ascii=False, indent=2))


@app.command
def maintain(
    action: Literal["daily", "weekly", "status"] = "status",
    *,
    state_dir: Path | None = None,
    dry_run: bool = False,
    limit: int | None = None,
    candidate: str | None = None,
):
    """Daily and weekly use billable models. Use --dry-run to preview. Never submit."""
    from cwm.maintenance.maintain import run

    if candidate and action != "status":
        fail("Use --candidate with status")
    return run(action, state_dir=state_dir, dry_run=dry_run, limit=limit, candidate=candidate)


Output = Literal["text", "json"]


def report(operation, format, repository=None, *, allow_draft=False):
    """Emit the diagnostic array once, after validation and all requested I/O."""
    from cwm import build
    from cwm.catalog import CatalogIssue

    errors = []
    try:
        source = build.load(repository, allow_draft=allow_draft)
        operation(source)
    except build.InvalidCatalog as exc:
        errors = exc.errors
    except (OSError, CwmError, ModelError, TemplateError) as exc:
        errors = [CatalogIssue("", "", "operation", str(exc), "Review the reported input or operation.")]
    if format == "json":
        print(json.dumps([asdict(e) for e in errors], ensure_ascii=False, indent=2))
    elif errors:
        for e in errors:
            print(e, file=sys.stderr)
    else:
        print(f"Validated {len(source.catalog['papers'])} papers.")
    return int(bool(errors))


@app.command
def check(*, allow_draft: bool = False, format: Output = "text"):
    """Validate records and the generated README. Draft checks skip the README."""
    from cwm.automation import settings
    from cwm.build import sync_readme

    def validate(source):
        settings()
        if not allow_draft:
            sync_readme(source, check=True)

    return report(
        validate,
        format,
        allow_draft=allow_draft,
    )


@app.command
def build(
    *,
    out: Path | None = None,
    published: bool = False,
    repository: str | None = None,
    format: Output = "text",
):
    """Build an offline preview. Use --published for the deployment snapshot."""
    from cwm.build import build_site_files

    return report(lambda source: build_site_files(source, out, published=published), format, repository)


@app.command
def metrics():
    """Refresh GitHub and Hugging Face observations in data/metrics.json."""
    from cwm.build import load
    from cwm.github import github_token
    from cwm.publishing.metrics import refresh

    token = github_token()
    if not token:
        print("No GitHub token. Refreshing Hugging Face only.", file=sys.stderr)
    refresh(load().public_catalog["papers"], token)


@app.command
def sync_readme(*, format: Output = "text"):
    """Regenerate README.md from the validated catalog."""
    from cwm.build import sync_readme

    return report(sync_readme, format)


@app.command
def identify(source: str, /, *, title: str | None = None, short_title: str | None = None):
    """Resolve a publication identifier, optionally suggesting a permanent ID."""
    from cwm.catalog.identifiers import identifier_index, identifier_key, new_paper_id
    from cwm.catalog.loader import load_catalog

    key = identifier_key(source)
    if not key:
        fail("Unrecognized identifier")
    catalog, _ = load_catalog()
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

    from cwm.build import build_site_files, load

    with TemporaryDirectory() as tmp:
        directory = Path(tmp) / "site"
        build_site_files(load(), directory, mock=mock)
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
    try:
        return app(result_action="return_value")
    except ModuleNotFoundError as exc:
        if exc.name not in {"openai", "pydantic_ai", "pypdf"}:
            raise
        fail("This command needs the agent group. Run uv run --group agent cwm ...")
    except (OSError, CwmError, ModelError, TemplateError, json.JSONDecodeError) as exc:
        fail(str(exc), 1)
