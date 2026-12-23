"""Read-only feedback on human approval of a paper revision."""

import os
from datetime import datetime

from cwm.github import GitHub, GitHubError
from cwm.review.pr_context import authorize, same_revision, snapshot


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


def run(*, repository: str, pr: int):
    client = GitHub(repository, os.environ["GITHUB_TOKEN"])
    snap = snapshot(client, pr, inspect=False)
    if not snap.paper_paths:
        return
    statuses = client.pages(client.repo(f"/commits/{snap.head_sha}/statuses"))
    research = next((s for s in statuses if s["context"] == f"cwm/research #{pr}"), None)
    if (
        snap.draft
        or not research
        or research["creator"]["login"] != "github-actions[bot]"
        or research["state"] != "success"
        or research.get("description") != f"Base {snap.base_sha}"
    ):
        raise GitHubError("Complete the independent review on the current revision before approval")
    if not snap.contributor or not independent_approval(client, snap, research["created_at"]):
        raise GitHubError("An independent maintainer must approve the current revision after research")
    if not same_revision(client, snap):
        raise GitHubError("PR changed while its approval was checked")
