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
        "query",
        "query-input",
        "identify",
        "coverage",
        "audit",
        "review",
        "serve",
        "preview",
        "metrics",
        "internal issue",
        "internal review",
        "internal issue-preflight",
        "maintain",
        "internal maintenance",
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
        ("format", "--write", "--check"),
    ]:
        result = cli(*args)
        assert result.returncode and not result.stdout and result.stderr and "Traceback" not in result.stderr


def test_json_output(built_site):
    check = cli("check", "--format", "json")
    assert check.returncode == 0 and json.loads(check.stdout) == []
    live = cli("query", "code.linked == True", "--ids")
    snapshot = cli("query", "--catalog", str(built_site / "papers.json"), "code.linked == True", "--ids")
    assert live.returncode == snapshot.returncode == 0
    assert json.loads(live.stdout) == json.loads(snapshot.stdout)
    assert not (built_site / "query.cjs").exists()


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


@pytest.mark.parametrize(
    "args",
    [
        ("--curation", "stale.json"),
        ("--vocabularies", "unused.json"),
        ("--stdin", "--catalog", "unused.json"),
        ("--direct",),
    ],
)
def test_query_rejects_ambiguous_sources(args):
    result = cli("query", *args)
    assert result.returncode and not result.stdout and "Traceback" not in result.stderr


def test_stale_readme_json_is_not_success(monkeypatch, capsys):
    from cwm import build
    from cwm import cli as commands

    monkeypatch.setattr(build, "render_readme", lambda view: "stale")
    assert commands.check(format="json") == 1
    assert "README.md" in json.loads(capsys.readouterr().out)[0]["message"]


@pytest.mark.parametrize("phase", ["start", "review", "publish"])
def test_internal_review_phases(monkeypatch, phase):
    from cwm.cli import app
    from cwm.review import pr_review

    calls = []
    monkeypatch.setattr(pr_review, "run", lambda *args: calls.append(args))
    args = ["internal", "review"]
    if phase != "review":
        args.append(phase)
    app(
        [*args, "--repository", "org/repo", "--pr", "7", "--file", "review.json"],
        result_action="return_value",
    )
    assert calls[0][:3] == (phase, "org/repo", 7)
