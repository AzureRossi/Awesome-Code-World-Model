"""Operations for trusted workflow jobs. Defer optional agent imports until execution."""

from cyclopts import App

internal = App(name="internal", help="Trusted workflow operations.", show=False)

internal.command("cwm.maintenance.checkpoint:run", name="checkpoint", help="Find a trusted prior run.")
internal.command("cwm.maintenance.maintain:run", name="maintain", help="Trusted maintenance steps.")
internal.command("cwm.review.approval:run", name="approval", help="Check independent human approval.")
internal.command(
    "cwm.publishing.metrics_update:run", name="submit-metrics", help="Submit a trusted daily refresh."
)


review = App(name="pr-review", help="Run an independent PR review.")
internal.command(review)
review.command("cwm.review.pr_review:start", name="start", help="Authorize and mark the revision pending.")
review.command(
    "cwm.review.pr_review:assess_revision", name="assess", help="Assess the revision and write its artifact."
)
review.command(
    "cwm.review.pr_review:publish", name="publish", help="Verify the artifact and publish the report."
)

issue = App(name="issue", help="Generate or submit a draft from a Quick Issue.")
internal.command(issue)
issue.command("cwm.intake.issue_check:run", name="check", help="Check Quick Issue authorization.")
issue.command("cwm.intake.issue_to_pr:generate", name="generate", help="Prepare an external draft artifact.")
issue.command(
    "cwm.intake.issue_to_pr:submit", name="submit", help="Validate the artifact and submit a draft PR."
)
internal.command(
    "cwm.review.change_checklist:check_transitions",
    name="check-transitions",
    help="Check changes to reviewed facts and scopes.",
)


@internal.command
def validate(*, base: str | None = None):
    """Strictly validate one revision, check generated documents and build the test site."""
    from cwm import actions
    from cwm.automation import settings
    from cwm.build import build_site_files, load, sync_readme

    settings()
    source = load()
    if warning := sync_readme(source, check=True, base=base):
        actions.warning(warning)
    build_site_files(source)
