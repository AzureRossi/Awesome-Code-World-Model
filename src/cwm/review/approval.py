"""Read-only feedback on human approval of a paper revision."""

import os
from datetime import datetime

from cwm.github import GitHub, GitHubError
from cwm.review.pr_context import authorize, current_review, same_revision, snapshot


def independent_approval(client, snap, since):
    latest = {}
    for row in client.reviews(snap.number):
        user = row["user"]
        if user["type"] == "User" and row["state"] in {"APPROVED", "CHANGES_REQUESTED", "DISMISSED"}:
            latest[user["login"].casefold()] = row
    approved = False
    for login, row in latest.items():
        if login == snap.author.casefold() or not authorize(client, login, snap.contributor_login):
            continue
        if row["state"] == "CHANGES_REQUESTED":
            return False
        if (
            row["state"] == "APPROVED"
            and row["commit_id"] == snap.head_sha
            and datetime.fromisoformat(row["submitted_at"]) > datetime.fromisoformat(since)
        ):
            approved = True
    return approved


def validated_run(client, snap):
    """The validate job may have finished before its downstream dispatch job exits."""
    runs = client.pages(
        client.repo("/actions/workflows/check.yml/runs"),
        {"event": "pull_request", "head_sha": snap.head_sha},
        key="workflow_runs",
    )
    # Never fall back to an older green run after a failed or pending validation.
    run = next((r for r in runs if any(p["number"] == snap.number for p in r["pull_requests"])), None)
    if not run or not any(
        p["number"] == snap.number and p["head"]["sha"] == snap.head_sha and p["base"]["sha"] == snap.base_sha
        for p in run["pull_requests"]
    ):
        return None
    jobs = client.pages(client.repo(f"/actions/runs/{run['id']}/jobs"), key="jobs")
    if any(
        job["conclusion"] == "success"
        and any(
            step["name"].startswith("[cwm-strict] ") and step["conclusion"] == "success"
            for step in job["steps"]
        )
        for job in jobs
    ):
        return run
    return None


def strict_ci_passed(client, snap):
    run = validated_run(client, snap)
    return bool(run and run["conclusion"] == "success")


def readiness(client, pr):
    snap = snapshot(client, pr, inspect=False)
    if not snap.paper_paths:
        return
    review_status = current_review(client, snap)
    if snap.draft or not review_status:
        raise GitHubError("Complete the automated paper review on the current revision before approval")
    if not snap.contributor or not independent_approval(client, snap, review_status["created_at"]):
        raise GitHubError(
            "An independent maintainer must approve the current revision after automated paper review"
        )
    if not strict_ci_passed(client, snap):
        raise GitHubError("Strict PR validation must pass for this head and current main before merging")
    if not same_revision(client, snap) or current_review(client, snap) != review_status:
        raise GitHubError("PR changed while its approval was checked")
    return f"Ready to merge manually at head `{snap.head_sha}` and base `{snap.base_sha}`."


def report(verdict):
    print(verdict)
    if path := os.getenv("GITHUB_STEP_SUMMARY"):
        with open(path, "a") as out:
            print("### " + verdict, file=out)


def run(*, repository: str, pr: int):
    client = GitHub(repository, os.environ["GITHUB_TOKEN"])
    try:
        verdict = readiness(client, pr)
    except GitHubError as exc:
        report(f"Not ready to merge — {exc}")
        raise
    if verdict:
        report(verdict)
