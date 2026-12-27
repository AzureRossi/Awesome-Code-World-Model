import pytest
from pydantic_ai import RunUsage
from ruamel.yaml import YAML

from cwm import automation
from cwm.agents.usage import meter


@pytest.mark.parametrize("key", ["PR_NUMBER", "CWM_ISSUE_NUMBER"])
def test_meter(key, monkeypatch, capsys):
    for k, v in dict(
        GITHUB_ACTIONS="true", GITHUB_RUN_ID="123", GITHUB_RUN_ATTEMPT="2", GITHUB_JOB="research"
    ).items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("PR_NUMBER", raising=False)
    monkeypatch.delenv("CWM_ISSUE_NUMBER", raising=False)
    model = automation.settings().models.review
    with meter(model, RunUsage()):
        pass
    assert not capsys.readouterr().out
    monkeypatch.setenv(key, "53")
    counts = RunUsage()
    with meter(model, counts):
        counts.input_tokens = 100
        counts.cache_read_tokens = 40
        counts.cache_write_tokens = 10
        counts.output_tokens = 5
    with pytest.raises(ValueError, match="secret"), meter(model, RunUsage()):
        raise ValueError("secret")
    logs = capsys.readouterr().out
    assert "105 reported tokens" in logs
    assert logs.count("::endgroup::") == 2
    good, partial = [
        YAML(typ="safe", pure=True).load(group.split("\n", 1)[1].split("::endgroup::")[0])
        for group in logs.split("::group::CWM_USAGE")[1:]
    ]
    assert good["estimated_usd"] == pytest.approx(
        (50 * model.input + 40 * model.cache_read + 10 * model.cache_write + 5 * model.output) / 1e6
    )
    assert good["pr" if key == "PR_NUMBER" else "issue"] == 53 and good["session"] == "completed"
    assert partial["estimated_usd"] is None and partial["session"] == "interrupted"
    assert "secret" not in logs


def test_usage_summary(monkeypatch, tmp_path):
    from cwm.agents.usage import run_summary

    path = tmp_path / "summary"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(path))
    run_summary(
        [
            dict(
                stage="research",
                model="model",
                input_tokens=100,
                cache_read_tokens=90,
                cache_write_tokens=5,
                output_tokens=10,
                spent=0.03,
            )
        ],
        partial=True,
    )
    text = path.read_text()
    assert "110 reported tokens" in text and "$0.030000" in text and "(partial)" in text
    assert "| 100 | 90 | 5 | 10 |" in text
