"""Read-only feedback on human approval of a paper revision."""

import json
import re
from datetime import datetime

from cwm import actions
from cwm.github import GitHub, GitHubError, human_writer
from cwm.review.pr_context import authorize, revision_status, same_revision, snapshot


def human_decision(client, snap, since):
    latest = {}
    for row in client.reviews(snap.number):
        user = row["user"]
        if user["type"] == "User" and row["state"] in {"APPROVED", "CHANGES_REQUESTED", "DISMISSED"}:
            latest[user["login"].casefold()] = row
    decision = "awaiting-approval"
    for login, row in latest.items():
        if login == snap.author.casefold() or not authorize(client, login, snap.contributor_login):
            continue
        if row["state"] == "CHANGES_REQUESTED":
            return "changes-requested"
        if (
            row["state"] == "APPROVED"
            and row["commit_id"] == snap.head_sha
            and datetime.fromisoformat(row["submitted_at"]) > datetime.fromisoformat(since)
        ):
            decision = "approved"
    return decision


def validated_run(client, snap, *, allow_previous_base=False):
    """The validate job may have finished before its downstream dispatch job exits."""
    base = r"[a-f0-9]{40}" if allow_previous_base else snap.base_sha
    runs = client.pages(
        client.repo("/actions/workflows/check.yml/runs"),
        {"event": "pull_request", "head_sha": snap.head_sha},
        key="workflow_runs",
    )
    # A newer pending or failed run must shadow any previous success.
    for run in runs:
        links = run["pull_requests"]
        if any(p["number"] == snap.number for p in links):
            if not any(
                p["number"] == snap.number
                and p["head"]["sha"] == snap.head_sha
                and re.fullmatch(base, p["base"]["sha"])
                for p in links
            ):
                return None
            break
        if (
            not links
            and snap.head_repo != snap.repository
            and (
                (run.get("head_repository") or {}).get("full_name") == snap.head_repo
                and run.get("head_branch") == snap.head_ref
                and run.get("head_sha") == snap.head_sha
            )
        ):
            # Only pure paper diffs can rely on the trusted workflow's run-name.
            if (
                snap.mixed
                or snap.invalid
                or not re.fullmatch(rf"PR #{snap.number} base {base}", run.get("display_title") or "")
            ):
                return None
            break
    else:
        return None
    jobs = client.pages(client.repo(f"/actions/runs/{run['id']}/jobs"), key="jobs")
    return run if any(job["name"] == "strict" and job["conclusion"] == "success" for job in jobs) else None


def automatic_ci(client, snap, run_id):
    """Accept the latest strict run, including a fork's first authorized attempt."""
    run = validated_run(client, snap)
    if not run or run["id"] != run_id or run["conclusion"] != "success":
        return False
    if run["run_attempt"] == 1:
        return True
    return (
        snap.head_repo != snap.repository
        and run["run_attempt"] == 2
        and human_writer(client, run["triggering_actor"]["login"])
        and client.get(client.repo(f"/actions/runs/{run_id}/attempts/1"))["conclusion"] == "action_required"
    )


def strict_ci_passed(client, snap):
    run = validated_run(client, snap, allow_previous_base=True)
    return bool(run and run["conclusion"] == "success")


def readiness(client, snap):
    """One decision for both the read-only queue and the final approval job."""
    if snap.draft:
        return {"state": "draft"}
    if snap.invalid or snap.mixed or not snap.contributor:
        return {"state": "manual-inspection"}
    status = revision_status(client, snap)
    ci = strict_ci_passed(client, snap)
    research = status["state"] if status else "missing-or-stale"
    if not ci:
        state = "check-ci"
    elif research != "success":
        state = "check-review"
    else:
        state = human_decision(client, snap, status["created_at"])
        if not same_revision(client, snap) or revision_status(client, snap) != status:
            state = "changed"
    return {"state": state, "ci": ci, "research": research}


def check_merge_ready(client, pr):
    snap = snapshot(client, pr)
    if not snap.paper_paths:
        return
    state = readiness(client, snap)["state"]
    if state != "approved":
        messages = {
            "check-ci": "Strict PR validation must pass for the current revision before merging",
            "check-review": "Complete the automated paper review on the current revision before approval",
            "changed": "PR changed while its approval was checked",
            "draft": "Mark the completed paper PR ready for review",
            "manual-inspection": "Check the catalog, contributor and changed files before approval",
            "changes-requested": "Resolve outstanding changes requested by an independent maintainer",
            "awaiting-approval": "An independent maintainer must approve after automated paper review",
        }
        raise GitHubError(messages[state])
    return f"Ready to merge manually at head `{snap.head_sha}` and base `{snap.base_sha}`."


def report(verdict):
    print(verdict)
    actions.summary("### " + verdict)


def run(*, repository: str, pr: int):
    client = GitHub(repository)
    try:
        verdict = check_merge_ready(client, pr)
    except GitHubError as exc:
        report(f"Not ready to merge — {exc}")
        raise
    if verdict:
        report(verdict)


def review_queue(*, repository: str):
    """List open paper PRs for independent inspection. Never approve or merge."""
    client = GitHub(repository)
    rows = []
    for pr in client.open_pulls():
        number = pr["number"]
        row = {"pr": number, "url": f"https://github.com/{repository}/pull/{number}"}
        try:
            snap = snapshot(client, number)
            if not snap.paper_paths:
                continue
            row.update(
                author=snap.author,
                contributor=snap.contributor,
                papers=snap.paper_paths,
                head=snap.head_sha,
                base=snap.base_sha,
            )
            row.update(readiness(client, snap))
        except GitHubError as exc:
            row.update(state="unavailable", error=str(exc))
        rows.append(row)
    print(json.dumps(rows, indent=2))
