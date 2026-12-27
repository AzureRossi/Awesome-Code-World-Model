import json

import pytest
from pydantic_ai import RunUsage

from cwm.agents.usage import collect_usage, meter
from cwm.maintenance.queue import run_parallel


def test_partial_concurrent_summary(monkeypatch, tmp_path, capsys):
    path = tmp_path / "summary"
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(path))

    def run(stage):
        counts = RunUsage(
            requests=2,
            tool_calls=1,
            input_tokens=100,
            cache_read_tokens=40,
            output_tokens=10,
            details={"private": 123},
        )
        with meter(stage, "model", counts):
            pass

    with pytest.raises(ValueError), collect_usage() as rows:
        run_parallel(["initial", "grading", "grading"], lambda item: lambda: run(item), lambda *_: None)
        raise ValueError("secret")
    assert len(rows) == 2
    assert rows[0] == dict(
        stage="grading",
        model="model",
        requests=4,
        tool_calls=2,
        input_tokens=200,
        cache_read_tokens=80,
        cache_write_tokens=0,
        output_tokens=20,
    )
    logs = capsys.readouterr().err
    assert json.loads(logs.removeprefix("CWM_USAGE ")) == dict(partial=True, usage=rows)
    summary = path.read_text()
    assert "(partial)" in summary and "| 4 | 2 | 200 | 80 | 0 | 20 |" in summary
    assert all(word not in logs + summary for word in ("secret", "private", "usd", "$"))


def test_standalone_usage(monkeypatch, capsys):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    with meter("review", "model", RunUsage(requests=1)):
        pass
    assert '"partial": false' in capsys.readouterr().err
