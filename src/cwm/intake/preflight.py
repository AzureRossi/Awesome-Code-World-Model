"""Trusted Quick Issue permission checks."""

import os

from cwm.github import SHA, GitHub, human_writer


def positive_id(value):
    if type(value) is not int or not 0 < value < 2**63:
        raise ValueError("Expected a positive GitHub integer ID")
    return value


def issue_preflight(github, issue, actor, base_sha):
    """Fail closed on missing permission, stale base or an unexpected branch response."""
    positive_id(issue)
    if not human_writer(github, actor):
        raise ValueError("A human collaborator with live write access must apply the draft label")
    live = github.get(github.repo(f"/issues/{issue}"))
    if (
        live.get("state") != "open"
        or "pull_request" in live
        or not {"paper", "to-pr"}.issubset(label["name"] for label in live["labels"])
    ):
        return {"create": "false"}
    branch = f"paper/issue-{issue}"
    existing = github.get(github.repo("/git/ref/heads/" + branch), allow_404=True)
    if existing is not None:
        if (
            existing.get("ref") != "refs/heads/" + branch
            or existing.get("object", {}).get("type") != "commit"
        ):
            raise ValueError("Unexpected existing draft reference")
        return {"create": "false"}
    main = github.get(github.repo("/git/ref/heads/main"))
    if (
        not SHA.fullmatch(base_sha or "")
        or main.get("ref") != "refs/heads/main"
        or main.get("object", {}).get("type") != "commit"
        or main["object"].get("sha") != base_sha
    ):
        raise ValueError("The trusted event base is stale. Request a fresh draft against current main.")
    return {"create": "true"}


def run(*, repository: str, issue: int, actor: str, base_sha: str):
    github = GitHub(repository, os.environ["GITHUB_TOKEN"])
    outputs = issue_preflight(github, issue, actor, base_sha)
    with open(os.environ["GITHUB_OUTPUT"], "a") as stream:
        stream.write("create=" + outputs["create"] + "\n")
