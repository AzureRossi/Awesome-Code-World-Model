"""Offline weekly revision and access-change checks."""

import json
from unittest.mock import Mock

from cwm.maintenance import activity

GITHUB = "https://github.com/Org/Project"
HUB = "https://huggingface.co/datasets/org/project"
OLD = "a" * 40
NEW = "b" * 40


def test_default_branch_and_release_share_one_lead(monkeypatch):
    row = {
        "nameWithOwner": "Org/Project",
        "isPrivate": False,
        "defaultBranchRef": {"target": {"oid": OLD}},
        "latestRelease": None,
    }
    post = Mock(return_value={"data": {"repository": row}})
    monkeypatch.setenv("GITHUB_TOKEN", "test")
    monkeypatch.setattr(activity.GitHub, "post", post)
    baseline, leads, failed = activity.inspect_activity([GITHUB], {})
    assert not leads and not failed
    post.assert_called_once_with(
        "/graphql", {"query": activity.REPOSITORY, "variables": {"owner": "org", "name": "project"}}
    )
    row.update(defaultBranchRef={"target": {"oid": NEW}}, latestRelease={"databaseId": 123})
    updated, leads, failed = activity.inspect_activity([GITHUB], baseline)
    assert not failed and len(leads) == 1 and leads[0].startswith(GITHUB)
    assert NEW in leads[0] and "123" in leads[0]
    assert activity.inspect_activity([GITHUB], updated) == (updated, [], 0)
    row["latestRelease"] = None
    assert activity.inspect_activity([GITHUB], updated)[1] == [f"{GITHUB} release: 123 → None"]
    for invalid in [{"data": {"repository": None}}, {"data": {"repository": row}, "errors": [{}]}]:
        post.return_value = invalid
        assert activity.inspect_activity([GITHUB], updated) == ({}, [], 1)
    monkeypatch.delenv("GITHUB_TOKEN")
    assert activity.inspect_activity([GITHUB], updated) == ({}, [], 1)


def test_hub_preserves_legacy_access_and_checks_revision(monkeypatch):
    card = {"id": "org/project", "private": False, "gated": False, "sha": OLD}

    def download(url, limit):
        assert url.startswith("https://huggingface.co/api/datasets/org/project?")
        return url, json.dumps(card), "application/json", False, False

    monkeypatch.setattr(activity, "download", download)
    legacy = {"access:" + HUB: {"private": False, "gated": "manual"}}
    baseline, leads, failed = activity.inspect_activity([HUB], legacy)
    assert not failed and leads == [f"{HUB} gated: manual → False"]
    card["sha"] = NEW
    assert activity.inspect_activity([HUB], baseline)[1] == [f"{HUB} sha: {OLD} → {NEW}"]
    card["id"] = "org/project-old"
    assert activity.inspect_activity([HUB], baseline) == ({}, [], 1)
    assert activity.inspect_activity(["https://huggingface.co/collections/org/papers"], {}) == ({}, [], 0)
