"""Compare structured repository signals. A change is a research lead only."""

import json
import re
import sys
from urllib.parse import urlsplit

import urllib3

from cwm.github import SHA, GitHubError
from cwm.maintenance.release_links import GITHUB_NAV, HUB_NAV
from cwm.net import MAX_TEXT_BYTES, download
from cwm.publishing.stars import repository_id

REPOSITORY = """
query($owner: String!, $name: String!) {
  repository(owner: $owner, name: $name) {
    nameWithOwner isPrivate defaultBranchRef { target { oid } } latestRelease { databaseId }
  }
}
"""


def github_signal(client, owner, name):
    repo = f"{owner}/{name}"
    response = client.post("/graphql", {"query": REPOSITORY, "variables": {"owner": owner, "name": name}})
    # Partial GraphQL errors can otherwise make a release appear to have disappeared.
    if not isinstance(response, dict) or response.get("errors"):
        raise ValueError("Incomplete repository response")
    row = response["data"]["repository"]
    if row["isPrivate"] is not False or str(row["nameWithOwner"]).casefold() != repo:
        raise ValueError("Expected the same public repository")
    release = row["latestRelease"]
    if release is not None and type(release["databaseId"]) is not int:
        raise ValueError("Invalid release ID")
    return {"sha": row["defaultBranchRef"]["target"]["oid"], "release": release and release["databaseId"]}


def hub_signal(kind, name):
    fields = ["sha", "private"]
    if kind != "spaces":
        fields.append("gated")
    url = f"https://huggingface.co/api/{kind}/{name}?expand=" + "&expand=".join(fields)
    final, raw, _, _, truncated = download(url, MAX_TEXT_BYTES)
    row = json.loads(raw)
    if truncated or final != url or row["id"] != name or type(row["private"]) is not bool:
        raise ValueError("Incomplete or mismatched Hub metadata")
    if kind != "spaces" and not (type(row["gated"]) is bool or row["gated"] in ("manual", "auto")):
        raise ValueError("Unknown Hub access policy")
    return {key: row[key] for key in fields}


def activity_url(lead):
    """Read the resource link from current observations or older text checkpoints."""
    return lead.partition(" ")[0] if isinstance(lead, str) else lead["url"]


def inspect_activity(urls, previous, github=None):
    """Return successful observations, one lead per changed resource and a failure count."""
    current, leads, failed = {}, [], 0
    for url in urls:
        source = "resource"
        try:
            if repo := repository_id(url):
                if repo[0] in GITHUB_NAV:
                    continue
                source = "github.com/" + "/".join(repo)
                if github is None:
                    raise GitHubError("GitHub token is unavailable")
                signal = github_signal(github, *repo)
            elif (parsed := urlsplit(url)).hostname == "huggingface.co":
                hub = re.fullmatch(r"/(?:(datasets|spaces)/)?([\w.-]+/[\w.-]+)/?", parsed.path)
                if not hub or parsed.path.split("/")[1] in HUB_NAV:
                    continue
                source = "huggingface.co" + parsed.path
                signal = hub_signal(hub[1] or "models", hub[2])
            else:
                continue
            if not SHA.fullmatch(signal["sha"] or ""):
                raise ValueError("Missing revision")
        except (ValueError, TypeError, KeyError, OSError, urllib3.exceptions.HTTPError) as exc:
            # Never log raw URLs, provider responses or exception messages.
            status = getattr(exc, "status", None)
            cause = f"HTTP {status}" if type(status) is int else type(exc).__name__
            print(f"Activity check failed for {source} ({cause}). Keeping prior state.", file=sys.stderr)
            failed += 1
            continue
        key = "activity:" + url
        prior = previous.get(key, previous.get("access:" + url, {}))
        current[key] = signal
        changes = {
            field: {"before": prior[field], "after": value}
            for field, value in signal.items()
            if field in prior and prior[field] != value
        }
        if changes:
            leads.append({"url": url, "changes": changes})
    return current, leads, failed
