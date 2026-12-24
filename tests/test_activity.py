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
    assert not failed and len(leads) == 1
    assert activity.activity_url(leads[0]) == activity.activity_url(f"{GITHUB} sha: old → new") == GITHUB
    assert leads[0]["changes"] == {
        "sha": {"before": OLD, "after": NEW},
        "release": {"before": None, "after": 123},
    }
    assert activity.inspect_activity([GITHUB], updated) == (updated, [], 0)
    row["latestRelease"] = None
    assert activity.inspect_activity([GITHUB], updated)[1] == [
        {"url": GITHUB, "changes": {"release": {"before": 123, "after": None}}}
    ]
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
    assert not failed and leads == [{"url": HUB, "changes": {"gated": {"before": "manual", "after": False}}}]
    card["sha"] = NEW
    assert activity.inspect_activity([HUB], baseline)[1] == [
        {"url": HUB, "changes": {"sha": {"before": OLD, "after": NEW}}}
    ]
    card["id"] = "org/project-old"
    assert activity.inspect_activity([HUB], baseline) == ({}, [], 1)
    navigation = ["https://huggingface.co/collections/org/papers", "https://github.com/features/actions"]
    assert activity.inspect_activity(navigation, {}) == ({}, [], 0)


def test_activity_failure_diagnostic_excludes_query_and_response(monkeypatch, capsys):
    monkeypatch.setattr(activity, "download", Mock(side_effect=ValueError("private response")))
    assert activity.inspect_activity([HUB + "?token=secret"], {}) == ({}, [], 1)
    error = capsys.readouterr().err
    assert "datasets/org/project" in error and "ValueError" in error
    assert "secret" not in error and "private response" not in error
