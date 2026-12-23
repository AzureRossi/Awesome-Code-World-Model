"""Operations for trusted workflow jobs. Defer optional agent imports until execution."""

from pathlib import Path
from typing import Literal

from cyclopts import App

internal = App(name="internal", help="Trusted workflow operations.", show=False)

internal.command("cwm.intake.preflight:run", name="issue-preflight", help="Check Quick Issue authorization.")
internal.command("cwm.maintenance.maintain:run", name="maintenance", help="Trusted maintenance steps.")
internal.command("cwm.review.approval:run", name="approval", help="Check independent human approval.")
internal.command(
    "cwm.publishing.metrics_update:run", name="submit-metrics", help="Submit a trusted daily refresh."
)


@internal.command(help="Run an independent PR review.")
def pr(
    command: Literal["start", "review", "publish"],
    /,
    *,
    repository: str,
    pr: int,
    file: Path | None = None,
    head: str | None = None,
    actor: str | None = None,
):
    from cwm.review.pr_review import run

    return run(command, repository, pr, file, head, actor)


@internal.command(help="Prepare or validate an issue draft.")
def issue(
    *,
    issue: Path | None = None,
    pr_body: Path | None = None,
    artifact_dir: Path | None = None,
    validate_artifact: Path | None = None,
    submit: str | None = None,
):
    from cwm.intake.issue_to_pr import run

    return run(
        issue=issue,
        pr_body=pr_body,
        artifact_dir=artifact_dir,
        validate_artifact=validate_artifact,
        submit=submit,
    )


@internal.command
def validate(*, base: str | None = None):
    """Strictly validate one revision, check generated documents and build the test site."""
    import sys

    from cwm.automation import settings
    from cwm.build import load, publish, sync_readme

    settings()
    source = load()
    if warning := sync_readme(source, check=True, base=base):
        print(f"::warning::{warning}", file=sys.stderr)
    publish(source)
