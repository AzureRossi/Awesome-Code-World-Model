"""Smoke tests for the installed command and its machine-readable interface."""

import json
import subprocess
import sys

import pytest

from cwm import ROOT


def cli(*args):
    return subprocess.run([sys.executable, "-m", "cwm", *args], cwd=ROOT, capture_output=True, text=True)


@pytest.mark.parametrize(
    "command",
    [
        "build",
        "check",
        "format",
        "schema",
        "sync-readme",
        "identify",
        "coverage",
        "check-proposal",
        "internal check-transitions",
        "internal issue generate",
        "internal issue submit",
        "audit",
        "review",
        "review-queue",
        "serve",
        "preview",
        "metrics",
        "internal issue",
        "internal pr-review",
        "internal issue check",
        "maintain",
        "internal maintain",
        "internal approval",
        "internal submit-metrics",
    ],
)
def test_help(command):
    result = cli(*command.split(), "--help")
    assert result.returncode == 0 and "Usage:" in result.stdout, result.stderr


def test_invalid_options():
    for args in [
        ("check", "--out", "dist"),
        ("format", "--check"),
        ("schema", "--check"),
        ("coverage", "--proposal", "unused.yaml"),
        ("review", "--base", "HEAD", "--check-transitions"),
    ]:
        result = cli(*args)
        assert result.returncode and not result.stdout and result.stderr and "Traceback" not in result.stderr


def test_json_output():
    check = cli("check", "--format", "json")
    assert check.returncode == 0 and json.loads(check.stdout) == []


def test_identifier():
    result = cli("identify", "https://arxiv.org/abs/2610.28630")
    assert result.returncode == 0 and json.loads(result.stdout)["id"] == "solarrenderer"


def test_operation_error_is_the_final_json_result(tmp_path):
    (tmp_path / "notes").write_text("protected")
    result = cli("build", "--out", str(tmp_path), "--format", "json")
    assert result.returncode != 0
    errors = json.loads(result.stdout)
    assert errors[0]["code"] == "operation" and "empty" in errors[0]["message"]
    assert (tmp_path / "notes").read_text() == "protected"


def test_stale_readme_json_is_not_success(monkeypatch, capsys):
    from cwm import build
    from cwm import cli as commands

    monkeypatch.setattr(build, "render_readme", lambda view, template: "stale")
    assert commands.check(format="json") == 1
    assert "README.md" in json.loads(capsys.readouterr().out)[0]["message"]


@pytest.mark.parametrize("phase", ["start", "assess", "publish"])
def test_internal_review_phases(monkeypatch, phase):
    from types import SimpleNamespace

    from cwm.cli import app
    from cwm.review import pr_review

    calls = []
    monkeypatch.setattr(pr_review, "GitHub", lambda repo: repo)

    def snapshot(client, pr, *, inspect):
        calls.append((client, pr, inspect))
        return SimpleNamespace(paper_paths=[])

    monkeypatch.setattr(pr_review, "snapshot", snapshot)
    args = ["internal", "pr-review", phase, "--repository", "org/repo", "--pr", "7"]
    app(
        args + (["--ci-run", "123"] if phase == "start" else ["--file", "review.json", "--head", "abc"]),
        result_action="return_value",
    )
    assert calls == [("org/repo", 7, phase != "start")]
    with pytest.raises(SystemExit):
        app(args + (["--file", "review.json"] if phase == "start" else ["--head", "abc"]))


def test_schema_and_format_check_by_default(tmp_path):
    schema = tmp_path / "schema.json"
    assert cli("schema").returncode == 0
    assert cli("schema", "--out", str(schema)).returncode == 0
    assert "properties" in json.loads(schema.read_text())
    paper = tmp_path / "paper.yaml"
    paper.write_text("id:    sample\n")
    assert cli("format", str(paper)).returncode == 1
    assert paper.read_text() == "id:    sample\n"
    assert cli("format", "--write", str(paper)).returncode == 0
    assert cli("format", str(paper)).returncode == 0


def test_missing_github_token_is_an_operational_error(monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    result = cli("internal", "approval", "--repository", "org/repo", "--pr", "1")
    assert result.returncode == 1
    assert "GitHub token is unavailable" in result.stderr and "Traceback" not in result.stderr
