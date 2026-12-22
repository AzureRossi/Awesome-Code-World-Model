"""Re-evaluate the live PR. A workflow event only identifies a candidate number."""

import os
import re
from datetime import datetime

from cwm import ROOT, automation
from cwm.github import GitHub, ReviewError
from cwm.review.pr_context import authorize, snapshot, trusted_base_matches

CONTEXT = "cwm/review"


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


def decision(client, snap):
    if not snap.paper_paths:
        return "success", "No paper changes"
    if snap.mixed or snap.invalid or snap.publication_errors:
        return "failure", "Separate unrelated edits and resolve validation errors"
    if snap.draft:
        return "pending", "Mark ready after completing the proposal"
    if not automation.settings()["review"]["enabled"]:
        return "failure", "Enable independent research on trusted main"
    check = client.research_check(snap)
    if not check or check["status"] != "completed":
        return "pending", "Waiting for the current App check"
    if check["conclusion"] != "success":
        return "failure", "Resolve the research check"
    if not snap.contributor or not independent_approval(client, snap, check["completed_at"]):
        return "pending", "Waiting for an independent maintainer approval after review"
    return "success", "Independent approval verified"


def run(*, repository: str, locator: str):
    match = re.fullmatch(r"PR ([1-9][0-9]{0,9})", locator)
    if not match:
        raise ReviewError("Invalid PR locator")
    client = GitHub(repository, os.environ["GITHUB_TOKEN"])
    number = int(match[1])
    pr = client.pull(number)
    if pr["state"] != "open" or pr["base"]["ref"] != "main":
        return
    snap = snapshot(client, number)
    if not trusted_base_matches(ROOT, snap.base_sha):
        raise ReviewError("Recheck against current main")
    status, description = decision(client, snap)
    live = client.pull(number)
    if (
        live["state"] != "open"
        or live["base"]["sha"] != snap.base_sha
        or live["head"]["sha"] != snap.head_sha
        or live["base"]["ref"] != "main"
        or live["draft"] != snap.draft
    ):
        raise ReviewError("PR changed during approval check")

    def record(state, message):
        client.post(
            client.repo("/statuses/" + snap.head_sha), dict(context=CONTEXT, state=state, description=message)
        )

    if status == "success" and snap.paper_paths and os.getenv("CWM_AUTO_MERGE") == "true":
        branch = client.get(client.repo("/branches/main"))
        if not branch["protected"] or not client.repository_info()["allow_auto_merge"]:
            raise ReviewError("Protected main and repository auto-merge are required")
        if not live.get("auto_merge"):
            # Keep the required status pending while arming native auto-merge.
            record("pending", "Enabling protected auto-merge")
            result = client.post(
                "/graphql",
                {
                    "query": "mutation($input:EnablePullRequestAutoMergeInput!){enablePullRequestAutoMerge(input:$input){clientMutationId}}",
                    "variables": {
                        "input": {
                            "pullRequestId": live["node_id"],
                            "expectedHeadOid": snap.head_sha,
                            "mergeMethod": "SQUASH",
                        }
                    },
                },
            )
            if result.get("errors") or not result.get("data", {}).get("enablePullRequestAutoMerge"):
                raise ReviewError("Native auto-merge unavailable. Check rules and App permissions.")
    record(status, description)
