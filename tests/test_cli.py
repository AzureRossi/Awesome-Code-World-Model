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
        "sync-docs",
        "query",
        "query-input",
        "identify",
        "enrich",
        "audit",
        "review",
        "serve",
        "internal issue",
        "internal pr",
        "internal issue-preflight",
        "maintain",
        "internal maintenance",
        "internal gate",
    ],
)
def test_help(command):
    result = cli(*command.split(), "--help")
    assert result.returncode == 0 and "Usage:" in result.stdout, result.stderr


def test_invalid_options():
    for args in [
        ("check", "--out", "dist"),
        ("format", "--write", "--check"),
        ("check", "--docs", "--allow-draft"),
    ]:
        result = cli(*args)
        assert result.returncode and not result.stdout and result.stderr and "Traceback" not in result.stderr


def test_json_output(built_site):
    check = cli("check", "--format", "json")
    assert check.returncode == 0 and json.loads(check.stdout) == []
    live = cli("query", "scope:core code:yes", "--ids")
    snapshot = cli("query", "--catalog", str(built_site / "papers.json"), "scope:core code:yes", "--ids")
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


def test_stale_docs_json_is_not_success(monkeypatch, capsys):
    from cwm import build
    from cwm import cli as commands

    monkeypatch.setattr(build, "stale_documents", lambda source: {ROOT / "README.md": "stale"})
    assert commands.check(docs=True, format="json") == 1
    assert "README.md" in json.loads(capsys.readouterr().out)[0]["message"]
