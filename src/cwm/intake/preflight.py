"""Trusted Quick Issue permission checks."""

import os
import re


def positive_id(value):
    if type(value) is not int or not 0 < value < 2**63:
        raise ValueError("Expected a positive GitHub integer ID")
    return value


def unique_mapping(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key in draft data")
        result[key] = value
    return result


def same_login(left, right):
    return isinstance(left, str) and isinstance(right, str) and left.casefold() == right.casefold()


def issue_preflight(github, issue, actor, base_sha):
    """Fail closed on missing permission, stale base or an unexpected branch response."""
    positive_id(issue)
    if not re.fullmatch("[A-Za-z0-9-]{1,39}", actor or ""):
        raise ValueError("Invalid issue labeler")
    human = github.get("/users/" + actor, allow_404=True) or {}
    if (
        human.get("type") != "User"
        or not same_login(human.get("login"), actor)
        or github.permission(actor) not in ("admin", "maintain", "write")
    ):
        raise ValueError("A human collaborator with live write access must apply the draft label")
    live = github.get(github.repo(f"/issues/{issue}"))
    if (
        live.get("state") != "open"
        or "pull_request" in live
        or not any(label["name"] == "to-pr" for label in live["labels"])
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
        not re.fullmatch("[a-f0-9]{40}", base_sha or "")
        or main.get("ref") != "refs/heads/main"
        or main.get("object", {}).get("type") != "commit"
        or main["object"].get("sha") != base_sha
    ):
        raise ValueError("The trusted event base is stale. Request a fresh draft against current main.")
    return {"create": "true"}


def run(*, repository: str, issue: int, actor: str, base_sha: str):
    from cwm.github import GitHub

    github = GitHub(repository, os.environ["GITHUB_TOKEN"])
    outputs = issue_preflight(github, issue, actor, base_sha)
    with open(os.environ["GITHUB_OUTPUT"], "a") as stream:
        stream.write("create=" + outputs["create"] + "\n")
