"""Exercise single-file writes using local Git history and offline GitHub responses."""

import base64
import subprocess
from unittest.mock import Mock

import pytest

from cwm.github import GitHubError, GitHubRequestError
from cwm.publishing.metrics_update import FILE, submit


@pytest.fixture
def checkout(tmp_path):
    def git(*args):
        return subprocess.check_output(
            [
                "git",
                "-c",
                "user.name=test",
                "-c",
                "user.email=test@example.org",
                "-c",
                "commit.gpgsign=false",
                *args,
            ],
            cwd=tmp_path,
            text=True,
        ).strip()

    git("init", "-q", "-b", "main")
    path = tmp_path / FILE
    path.parent.mkdir()
    path.write_text('{"github":{},"hf":{}}')
    (tmp_path / "paper").write_text("approved")
    git("add", ".")
    git("commit", "-qm", "approved")
    path.write_text(
        '{"github":{},"hf":{"2510.02387":{"checked_at":"2025-01-01T00:00:00Z","changes":[["2025-01-01",4]]}}}'
    )
    return git


def test_conflict_rechecks_main_without_replaying_stale_sha(checkout, tmp_path, monkeypatch):
    monkeypatch.setattr("cwm.publishing.metrics_update.time.sleep", lambda _: pytest.fail("stale SHA"))
    client = Mock(repository="org/library")
    client.request.side_effect = GitHubRequestError("PUT", 409)
    client.get.return_value = {"sha": checkout("hash-object", FILE)}
    assert submit(client, checkout("rev-parse", "HEAD"), tmp_path)
    assert client.request.call_count == 1


def test_single_file_retry_and_fallback(checkout, tmp_path, monkeypatch):
    monkeypatch.setattr("cwm.publishing.metrics_update.time.sleep", lambda _: None)
    client = Mock(repository="org/library")
    client.repo.side_effect = lambda path: path
    client.get.return_value = {"sha": "old"}
    client.open_pulls.return_value = []
    client.post.return_value = {"html_url": "fallback"}
    sha = checkout("rev-parse", "HEAD")
    (tmp_path / "paper").write_text("unrelated worktree edit")
    for failures in [0, 1, 2]:
        client.reset_mock()
        client.request.side_effect = [GitHubError("conflict")] * failures + [{}]
        submit(client, sha, tmp_path)
        calls = [call.args for call in client.request.call_args_list]
        for method, endpoint, body in calls:
            assert (method, endpoint) == ("PUT", "/contents/data/metrics.json")
            assert base64.b64decode(body["content"]) == (tmp_path / FILE).read_bytes()
            assert body["message"] == "bot(metrics): refresh community statistics"
            assert body["sha"] == checkout("rev-parse", "HEAD:" + FILE)
        assert [call[2]["branch"] for call in calls[:2]] == ["main"] * min(2, failures + 1)
        if failures == 2:
            branch = calls[-1][2]["branch"]
            assert client.post.call_args.args[1]["title"] == "bot(metrics): refresh community statistics"
            assert branch.startswith("automation/metrics-")
            assert client.post.call_args.args[1]["head"] == branch
        else:
            client.post.assert_not_called()
    client.reset_mock()
    client.request.side_effect = [GitHubError("blocked")] * 2
    client.open_pulls.return_value = [
        {"head": {"repo": {"full_name": client.repository}, "ref": branch}, "html_url": "pending"}
    ]
    submit(client, sha, tmp_path)
    assert client.request.call_count == 2
    client.post.assert_not_called()
    client.request.side_effect = [GitHubError("timeout")] * 2
    client.get.return_value = {"sha": checkout("hash-object", FILE)}
    assert submit(client, sha, tmp_path) is True
    client.post.assert_not_called()


def test_metrics_arguments_and_output(tmp_path, monkeypatch):
    from cwm.publishing import metrics_update

    output = tmp_path / "output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.setenv("GITHUB_TOKEN", "offline")
    write = Mock(return_value=True)
    monkeypatch.setattr(metrics_update, "submit", write)
    github = Mock()
    monkeypatch.setattr(metrics_update, "GitHub", github)
    with pytest.raises(GitHubError, match="Only main"):
        metrics_update.run(repository="org/repo", sha="a" * 40, ref="refs/heads/other")
    write.assert_not_called()
    metrics_update.run(repository="org/repo", sha="a" * 40, ref="refs/heads/main")
    github.assert_called_once_with("org/repo")
    write.assert_called_once_with(github.return_value, "a" * 40)
    assert output.read_text() == "updated=true\n"


@pytest.mark.parametrize("status", [401, 403])
def test_access_failure_stops_without_retry_or_pr(checkout, tmp_path, status):
    from cwm.github import GitHubRequestError

    client = Mock()
    client.request.side_effect = GitHubRequestError("PUT", status)
    with pytest.raises(GitHubRequestError):
        submit(client, checkout("rev-parse", "HEAD"), tmp_path)
    client.request.assert_called_once()
    client.post.assert_not_called()
    client.open_pulls.assert_not_called()
