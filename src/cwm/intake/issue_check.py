"""Trusted Quick Issue permission checks."""

from cwm import actions
from cwm.errors import CwmError
from cwm.github import SHA, GitHub, human_writer


def check_issue_draft(github, issue, actor, base_sha):
    """Fail closed on missing permission, stale base or an unexpected branch response."""
    if type(issue) is not int or issue <= 0:
        raise CwmError("Expected a positive GitHub integer ID")
    if not human_writer(github, actor):
        raise CwmError("A human collaborator with live write access must apply the draft label")
    live = github.get(github.repo(f"/issues/{issue}"))
    if (
        live.get("state") != "open"
        or "pull_request" in live
        or not {"paper", "to-pr"}.issubset(label["name"] for label in live["labels"])
    ):
        return False
    branch = f"paper/issue-{issue}"
    existing = github.get(github.repo("/git/ref/heads/" + branch), allow_404=True)
    if existing is not None:
        if (
            existing.get("ref") != "refs/heads/" + branch
            or existing.get("object", {}).get("type") != "commit"
        ):
            raise CwmError("Unexpected existing draft reference")
        return False
    main = github.get(github.repo("/git/ref/heads/main"))
    if (
        not SHA.fullmatch(base_sha or "")
        or main.get("ref") != "refs/heads/main"
        or main.get("object", {}).get("type") != "commit"
        or main["object"].get("sha") != base_sha
    ):
        raise CwmError("The trusted event base is stale. Request a fresh draft against current main.")
    return True


def run(*, repository: str, issue: int, actor: str, base_sha: str):
    github = GitHub(repository)
    actions.output("create", check_issue_draft(github, issue, actor, base_sha))
