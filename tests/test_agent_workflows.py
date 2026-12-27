"""Offline checks for contributor, reviewer and reader entry points."""

import copy
import re
import subprocess
import sys
from pathlib import Path

from ruamel.yaml import YAML

from cwm import ROOT
from cwm.catalog.validate import validate_catalog
from cwm.intake import proposals
from cwm.intake.issue_to_pr import parse_issue, review_notes
from cwm.review.change_checklist import changed_paths, changes, checklist, revision_context
from cwm.schema import PaperFacts, PaperPatch


def test_issue_entry_points_and_unverified_context():
    directory = ROOT / ".github/ISSUE_TEMPLATE"
    yaml = YAML(typ="safe", pure=True)
    assert yaml.load(directory / "config.yml")["blank_issues_enabled"] is True
    for name, label in (("quick", "paper"), ("bug", "bug"), ("feature", "enhancement")):
        template = yaml.load(directory / f"{name}.yml")
        assert template["labels"] == [label]
        assert sum(field.get("validations", {}).get("required", False) for field in template["body"]) == 1

    fields = yaml.load(directory / "quick.yml")["body"]
    assert [field["id"] for field in fields] == ["source"]
    label = fields[0]["attributes"]["label"]
    assert label == "Primary source URL / arXiv ID"
    issue = {"number": 42, "body": f"### {label}\r\n\r\n{label} value"}
    assert parse_issue(issue["body"]) == {label: label + " value"}
    assert "Independent review" in review_notes(issue, [], [], draft=True)


def test_attribution_is_separate_from_paper_facts(catalog_data):
    catalog, vocabularies = catalog_data
    paper = copy.deepcopy(catalog["papers"][0])
    assert "author_statements" not in PaperFacts.model_fields
    assert "author_statements" not in PaperPatch.model_fields
    paper["author_statements"] = [
        {
            "kind": "author_statement",
            "speaker": "Example author",
            "claim": "A release is planned.",
            "scope": "Training",
            "evidence": {
                "source": "https://example.org/issue/1",
                "location": "Comment 1",
                "checked": "2026-12-19",
            },
        }
    ]
    one = {"papers": [paper]}
    rules = vocabularies
    assert not validate_catalog(one, rules)
    statement = paper["author_statements"][0]
    del statement["evidence"]
    assert any("author_statements" in e.field for e in validate_catalog(one, rules))


def test_review_diff_includes_untracked_and_omits_untrusted_text(tmp_path, monkeypatch):
    from cwm.review import change_checklist

    monkeypatch.setattr(change_checklist, "ROOT", tmp_path)

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path, text=True).strip()

    git("init", "-q")
    papers = tmp_path / "data/papers"
    papers.mkdir(parents=True)
    previous = papers / "old.yaml"
    previous.write_text("verification: {basis: primary_abstract}\n")
    git("add", "data")
    git(
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.org",
        "-c",
        "commit.gpgsign=false",
        "commit",
        "--quiet",
        "-m",
        "fixture",
    )
    base = git("rev-parse", "HEAD")
    previous.write_text("verification: {basis: primary_abstract}\ndatasets: []\n")
    (papers / "new.yaml").write_text('verification: {basis: primary_metadata}\ntldr: "untrusted content"\n')
    (tmp_path / "untrusted note.txt").write_text("additional change")
    paths = changed_paths(base)
    result = "\n".join(checklist(changes(base, paths), revision_context(base, paths, base)))
    assert "New proposal." in result and "Correction." in result and "subset access" in result
    assert "untrusted content" not in result
    assert f"Base revision: `{base}`" in result and f"Proposed PR head: `{base}`" in result
    assert "working tree contains changes" in result
    assert "Paper YAML paths changed: 2. Other paths changed: 1." in result
    assert "untrusted note.txt" not in result


def test_taxonomy_review_reports_member_and_reason_changes(tmp_path, monkeypatch):
    from cwm.review import change_checklist

    monkeypatch.setattr(change_checklist, "ROOT", tmp_path)

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path, text=True).strip()

    git("init", "-q")
    path = tmp_path / "data/papers/work.yaml"
    path.parent.mkdir(parents=True)
    record = {
        "id": "work",
        "technical_details": {
            "datasets": [
                {"id": "first", "taxonomy": [{"node": "paired-data", "reason": "An existing reason."}]}
            ]
        },
    }
    YAML(typ="safe").dump(record, path)
    git("add", "data")
    git(
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.org",
        "-c",
        "commit.gpgsign=false",
        "commit",
        "--quiet",
        "-m",
        "fixture",
    )
    base = git("rev-parse", "HEAD")
    record["technical_details"]["datasets"][0]["taxonomy"][0]["reason"] = "Updated rationale"
    record["technical_details"]["datasets"].append(
        {"id": "second", "taxonomy": [{"node": "paired-data", "reason": "Example @reader"}]}
    )
    YAML(typ="safe").dump(record, path)
    paths = changed_paths(base)
    output = "\n".join(change_checklist.taxonomy_checklist(paths, changes(base, paths)))
    assert "Changed" in output and "Updated rationale" in output and "dataset/first" in output
    assert "Added" in output and "dataset/second" in output and "@reader" not in output


def test_draft_and_strict_checks_are_separated():
    workflow = read_workflow("check.yml")
    assert "ready_for_review" in workflow["on"]["pull_request"]["types"]
    assert workflow["permissions"] == {"contents": "read"}
    steps = workflow["jobs"]["validate"]["steps"]
    runs = {step["run"]: step.get("if", "") for step in steps if "run" in step}
    assert runs["cwm check --allow-draft"] == "env.DRAFT == 'true'"
    review = next(step for step in steps if "HEAD_SHA" in step.get("env", {}))
    assert workflow["jobs"]["validate"]["env"]["DRAFT"] == "${{ github.event.pull_request.draft || false }}"
    assert 'if [[ "$DRAFT" == true ]]; then args+=(--allow-draft); fi' in review["run"]
    strict = [condition for command, condition in runs.items() if "cwm internal validate " in command]
    assert len(strict) == 1 and "env.DRAFT != 'true'" in strict[0]
    assert "pytest -v --reuse-site" in runs
    assert "--allow-draft" not in (ROOT / ".github/workflows/publish.yml").read_text()


def test_approved_bot_ci_dispatch_is_isolated():
    dispatch = read_workflow("check.yml")["jobs"]["request-review"]
    assert dispatch["needs"] == "validate" and dispatch["permissions"] == {"actions": "write"}
    for guard in (
        "github.run_attempt == 2",
        "github.actor == 'github-actions[bot]'",
        "github.event.pull_request.user.login == 'github-actions[bot]'",
        "github.event.pull_request.head.repo.full_name == github.repository",
        "!github.event.pull_request.draft",
    ):
        assert guard in dispatch["if"]
    (step,) = dispatch["steps"]
    assert "uses" not in step and "secrets." not in str(step)
    assert "gh workflow run paper-review.yml" in step["run"] and "--ref main" in step["run"]
    assert 'approved_ci="$GITHUB_RUN_ID"' in step["run"]
    pending = read_workflow("paper-review.yml")["jobs"]["pending"]
    assert pending["permissions"]["actions"] == "read"
    assert "github.event.workflow_run.run_attempt == 1" in pending["if"]
    assert '--approved-ci "$CI_RUN_ID"' in pending["steps"][-1]["run"]
    assert pending["steps"][-1]["env"]["CI_RUN_ID"] == "${{ inputs.approved_ci }}"


def test_issue_generation_and_publication_have_separate_permissions():
    workflow = read_workflow("issue-to-pr.yml")
    assert workflow["permissions"] == {}
    assert workflow["concurrency"]["cancel-in-progress"] == "false"
    generate, publish = workflow["jobs"]["generate"], workflow["jobs"]["publish"]
    assert "github.event.label.name == 'to-pr'" in generate["if"]
    assert "contains(github.event.issue.labels.*.name, 'paper')" in generate["if"]
    assert all(value == "read" for value in generate["permissions"].values())
    assert publish["permissions"] == {"contents": "read", "issues": "read"}
    steps = {step.get("id"): step for step in generate["steps"] if step.get("id")}
    for job, action in ((generate, "generate"), (publish, "submit")):
        by_id = {step["id"]: step for step in job["steps"] if "id" in step}
        assert "if" not in by_id["check_issue"]
        assert list(by_id).index("check_issue") < list(by_id).index(action)
        assert by_id[action]["if"] == "steps.check_issue.outputs.create == 'true'"
    generation = steps["generate"]
    assert generation["env"] == {
        "LLM_API_KEY": "${{ secrets.LLM_API_KEY }}",
        "LOGFIRE_TOKEN": "${{ secrets.LOGFIRE_TOKEN }}",
        "CWM_ISSUE_NUMBER": "${{ github.event.issue.number }}",
    }
    assert "issue generate --artifact-dir" in generation["run"]
    assert '--issue "$GITHUB_EVENT_PATH"' in generation["run"]
    assert all("LLM_API_KEY" not in step.get("env", {}) for step in publish["steps"])
    scripts = "\n".join(step.get("run", "") for step in publish["steps"])
    assert '--issue "$GITHUB_EVENT_PATH"' in scripts
    assert "issue submit --artifact-dir" in scripts and "internal issue check" in scripts
    assert '--repository "$GITHUB_REPOSITORY"' in scripts and "git push" not in scripts
    for job in (generate, publish):
        checkout = next(step for step in job["steps"] if step.get("uses", "").startswith("actions/checkout@"))
        assert checkout["with"] == {"ref": "${{ github.sha }}", "persist-credentials": "false"}


def read_workflow(name):
    return YAML(typ="base", pure=True).load(ROOT / ".github/workflows" / name)


def test_review_comment_accepts_only_a_standalone_command(tmp_path):
    import json
    import os

    steps = read_workflow("paper-review.yml")["jobs"]["pending"]["steps"]
    script = next(step["run"] for step in steps if step.get("id") == "start")
    event = tmp_path / "event.json"
    for body, expected in [
        ("  /review \n", True),
        ("/review", True),
        ("please /review", False),
        ("/review later", False),
        ("/review\nother", False),
    ]:
        event.write_text(json.dumps({"comment": {"body": body}}))
        result = subprocess.run(
            ["bash", "-euc", "cwm() { echo called; }\n" + script],
            env={
                **os.environ,
                "EVENT": "issue_comment",
                "GITHUB_EVENT_PATH": str(event),
                "ACTOR": "maintainer",
                "GITHUB_REPOSITORY": "owner/library",
                "PR_NUMBER": "1",
                "CI_RUN_ID": "",
                "GITHUB_OUTPUT": str(tmp_path / "output"),
            },
            capture_output=True,
            text=True,
            check=True,
        )
        assert ("called" in result.stdout) == expected


def test_review_research_permissions_and_trusted_comment_publication():
    workflow = read_workflow("paper-review.yml")
    assert "Review PR #{0}" in workflow["run-name"]
    assert {key: job["name"] for key, job in workflow["jobs"].items()} == {
        "pending": "Prepare review",
        "research": "Verify paper claims",
        "publish": "Publish review report",
    }
    for job in ("research", "publish"):
        assert "github.run_attempt == 1" in workflow["jobs"][job]["if"]
    assert workflow["permissions"] == {} and workflow["concurrency"]["cancel-in-progress"] == "false"
    assert set(workflow["on"]) == {"workflow_run", "issue_comment", "workflow_dispatch"}
    assert workflow["on"]["workflow_run"] == {"workflows": ["Validate collection"], "types": ["completed"]}
    guard = workflow["jobs"]["pending"]["if"]
    assert "workflow_run.pull_requests[0].base.sha == github.sha" in guard
    assert "workflow_run.event == 'pull_request'" in guard and "workflow_run.conclusion == 'success'" in guard
    jobs = workflow["jobs"]
    assert all(value == "read" for value in jobs["research"]["permissions"].values())
    assert any("LLM_API_KEY" in step.get("env", {}) for step in jobs["research"]["steps"])
    for name, job in jobs.items():
        if name != "research":
            assert all("LLM_API_KEY" not in step.get("env", {}) for step in job["steps"])
        checkout = next(step for step in job["steps"] if step.get("uses", "").startswith("actions/checkout@"))
        assert checkout["with"]["ref"] == "${{ github.sha }}"
        assert checkout["with"]["persist-credentials"] == "false"
    publisher = "\n".join(step.get("run", "") for step in jobs["publish"]["steps"])
    assert '--head "$REVIEW_HEAD"' in publisher
    assert jobs["publish"]["permissions"]["statuses"] == "write"


def test_workflow_actions_are_pinned_in_sensitive_workflows():
    for name in (
        "check.yml",
        "issue-to-pr.yml",
        "paper-review.yml",
        "decision.yml",
        "maintenance.yml",
        "publish.yml",
        "metrics.yml",
    ):
        for job_id, job in read_workflow(name)["jobs"].items():
            if "uses" in job:
                assert job["uses"] == "./.github/workflows/publish.yml"
                continue
            steps = job["steps"]
            for i, step in enumerate(steps):
                if step.get("uses") == "./.github/actions/setup-cwm":
                    checkout = next(x for x in steps[:i] if x.get("uses", "").startswith("actions/checkout@"))
                    if name == "decision.yml":
                        assert checkout["with"]["ref"] == "${{ steps.target.outputs.sha }}"
                        assert steps[0]["id"] == "target" and "/git/ref/heads/main" in steps[0]["run"]
                    elif name not in {"check.yml", "publish.yml", "maintenance.yml"}:
                        assert checkout["with"]["ref"] in {
                            "${{ github.sha }}",
                            "${{ github.event.pull_request.base.sha }}",
                        }
                    continue
                if "uses" in step:
                    assert re.fullmatch(r"[^@]+@[a-f0-9]{40}", step["uses"]), (name, step["uses"])


def test_native_workflow_handoffs():
    for name in ("issue-to-pr.yml", "maintenance.yml", "metrics.yml"):
        jobs = read_workflow(name)["jobs"]
        if name == "issue-to-pr.yml":
            assert jobs.pop("feedback")["permissions"] == {"issues": "write"}
        reader, writer = jobs.values()
        assert "write" not in reader.get("permissions", {}).values()
        assert "CWM_APP_PRIVATE_KEY" not in str(reader)
        if name == "metrics.yml":
            assert "secrets." not in str(writer["steps"])
            assert writer["permissions"]["actions"] == "write"
            assert "gh workflow run check.yml --ref main" in writer["steps"][-1]["run"]
        else:
            assert set(writer["permissions"].values()) == {"read"}
            steps = writer["steps"]
            index = next(i for i, step in enumerate(steps) if step.get("id") == "app")
            app, submit = steps[index : index + 2]
            assert app["uses"].startswith("actions/create-github-app-token@")
            assert app["with"] == {
                "client-id": "${{ vars.CWM_APP_CLIENT_ID }}",
                "private-key": "${{ secrets.CWM_APP_PRIVATE_KEY }}",
                "permission-contents": "write",
                "permission-pull-requests": "write",
            }
            assert submit["id"] == "submit" and app.get("if") == submit.get("if")
            assert submit["env"]["GITHUB_TOKEN"] == "${{ steps.app.outputs.token }}"
            assert submit["env"]["CWM_APP_SLUG"] == "${{ steps.app.outputs.app-slug }}"
            assert str(writer).count("secrets.") == str(writer).count("steps.app.outputs.token") == 1
            assert "gh workflow run" not in str(writer["steps"])
    guard = read_workflow("paper-review.yml")["jobs"]["pending"]["if"]
    assert "workflow_run.actor.login" not in guard and "pull_request" in guard
    approval = read_workflow("decision.yml")
    assert set(approval["permissions"].values()) == {"read"}
    assert set(approval["on"]) == {"pull_request_review"}
    checks = read_workflow("check.yml")
    assert checks["jobs"]["sources"]["steps"][-1]["run"] == "pytest --live -v tests/test_live.py"
    assert "workflow_dispatch" in checks["on"]
    publish = checks["jobs"]["publish"]
    readme = checks["jobs"]["readme"]
    assert readme["needs"] == "validate"
    assert "refs/heads/main" in readme["if"] and "!= 'pull_request'" in readme["if"]
    assert readme["permissions"] == {"contents": "write"}
    assert publish["needs"] == "readme"
    assert publish["if"] == "needs.readme.outputs.revision != ''"
    assert publish["with"]["revision"] == "${{ needs.readme.outputs.revision }}"
    build = read_workflow("publish.yml")["jobs"]["build"]
    assert build["steps"][0]["with"]["ref"] == "${{ inputs.revision }}"
    assert "git rev-parse HEAD" in build["steps"][1]["run"]
    deploy = read_workflow("publish.yml")["jobs"]["deploy"]["steps"]
    assert deploy[0]["env"]["REVISION"] == "${{ inputs.revision }}"
    assert deploy[-1]["if"] == "steps.current.outputs.deploy == 'true'"
    assert set(read_workflow("publish.yml")["on"]) == {"workflow_call"}


def test_published_guides_link_to_skills(built_site):
    readme = (ROOT / "README.md").read_text()
    for content in (readme, (built_site / "llms.txt").read_text()):
        for target in (
            "quick.yml",
            "add-paper/SKILL.md",
            "review-paper/SKILL.md",
            "query-papers/SKILL.md",
        ):
            assert target in content


def test_quick_submission_requires_human_review(monkeypatch):
    from cwm.catalog.loader import load_catalog
    from cwm.intake import issue_to_pr

    monkeypatch.setattr(
        proposals, "fetch_arxiv_atom", lambda url: (ROOT / "tests/fixtures/arxiv.xml").read_bytes()
    )
    draft, notes, _ = issue_to_pr.make_draft(
        {"number": 17, "body": "### Primary source URL / arXiv ID\r\n\r\n2610.99999"}
    )
    assert "status" not in draft["verification"]
    assert "Independent review" in notes
    catalog, vocabularies = load_catalog()
    assert not proposals.proposal_errors(draft, vocabularies, catalog)
    errors = validate_catalog({"papers": [draft]}, vocabularies)
    assert any(error.code == "schema" for error in errors)


def test_locked_workflow_setup():
    setup = YAML(typ="safe", pure=True).load((ROOT / ".github/actions/setup-cwm/action.yml").read_text())
    for step in setup["runs"]["steps"]:
        if "uses" in step:
            assert re.fullmatch(r"[^@]+@[a-f0-9]{40}", step["uses"])
    script = setup["runs"]["steps"][-1]["run"]
    assert {cmd.strip() for cmd in re.findall(r"uv sync [^;]+", script)} == {
        "uv sync --locked",
        "uv sync --locked --no-dev",
        "uv sync --locked --no-dev --group agent",
        "uv sync --locked --all-groups",
    }


def test_model_dependencies_are_confined_to_research_and_generation():
    for name, heavy in [("issue-to-pr.yml", "generate"), ("paper-review.yml", "research")]:
        for job_id, job in read_workflow(name)["jobs"].items():
            if job_id == "feedback":
                assert all("uses" not in step for step in job["steps"])
                continue
            setup = next(step for step in job["steps"] if step.get("uses") == "./.github/actions/setup-cwm")
            profile = setup.get("with", {}).get("profile", "core")
            assert (profile == "agent") == (job_id == heavy)
            if job_id in ("publish", "pending"):
                assert profile == "core"
    steps = read_workflow("check.yml")["jobs"]["validate"]["steps"]
    setup = next(step for step in steps if step.get("uses") == "./.github/actions/setup-cwm")
    assert "env.DRAFT == 'true' && 'dev' || 'all'" in setup["with"]["profile"]
    deployment = read_workflow("publish.yml")
    assert deployment["permissions"] == {}
    assert deployment["jobs"]["deploy"]["permissions"] == {
        "contents": "read",
        "pages": "write",
        "id-token": "write",
    }
    assert "id-token" not in deployment["jobs"]["build"]["permissions"]


def test_checkpoint_handoff_between_runners(tmp_path):
    """Execute the workflow's shell with fixture GitHub responses and two clean runtimes."""
    import os
    import shutil

    import pytest

    from cwm.maintenance.db import connect
    from cwm.maintenance.queue import save, state

    steps = read_workflow("maintenance.yml")["jobs"]["maintain"]["steps"]
    prior = next(s for s in steps if s.get("id") == "prior")
    ready = next(s for s in steps if s.get("id") == "ready")
    restore = next(s["with"] for s in steps if s.get("uses", "").startswith("actions/download-artifact"))
    assert restore["run-id"] == "${{ steps.prior.outputs.run }}"
    assert restore["name"] == "${{ steps.prior.outputs.name }}"
    assert steps[-1]["with"]["name"] == "catalog-state"
    assert "env.TASK != 'status'" in steps[-1]["if"]
    first, second = tmp_path / "first", tmp_path / "second"
    env = dict(
        os.environ,
        RUNNER_TEMP=str(first),
        GITHUB_RUN_ATTEMPT="1",
        GITHUB_RUN_ID="100",
        TASK="initialize",
        CHECKPOINT="",
        GITHUB_OUTPUT=str(tmp_path / "output"),
        GITHUB_REPOSITORY="owner/project",
        PATH=str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"],
    )

    def shell(script):
        subprocess.run(["bash", "-ec", script], env=env, check=True, capture_output=True)

    assert "internal checkpoint" in prior["run"]
    shell(steps[0]["run"])
    shell(ready["run"])
    filename = "maintenance/maintenance.sqlite3"
    with connect(first / filename) as db, db.begin():
        save(db, "through:cs.CV", "2026-10-23")
    env.update(RUNNER_TEMP=str(second), GITHUB_RUN_ID="102", TASK="daily")
    from cwm.github import GitHub, GitHubError
    from cwm.maintenance.checkpoint import find_checkpoint

    client = GitHub("owner/project", "offline")
    run = dict(
        id=100,
        status="completed",
        path=".github/workflows/maintenance.yml",
        head_repository={"full_name": client.repository},
        head_branch="main",
        event="schedule",
    )
    jobs = [dict(name="inspect", conclusion="success"), dict(name="submit", conclusion="skipped")]
    artifacts = [dict(name="catalog-state", expired=False)]

    def get(path, params=None):
        if path.endswith("/runs"):
            if params["page"] == 1:
                return {"workflow_runs": [dict(run, id=i) for i in range(201, 101, -1)]}
            return {"workflow_runs": [dict(run, id=101), run]}
        if path.endswith("/jobs"):
            return {"jobs": jobs}
        if path.endswith("/artifacts"):
            return {"artifacts": artifacts if "/100/" in path else []}
        assert path.endswith("/100")
        return run

    client.get = get
    assert find_checkpoint(client, 102) == (100, "catalog-state")
    for name in ("maintain", "unknown"):
        jobs[0]["name"] = name
        with pytest.raises(GitHubError, match="Missing state"):
            find_checkpoint(client, 102)
    jobs[0]["name"] = "inspect"
    jobs[1]["conclusion"] = "success"
    with pytest.raises(GitHubError, match="Missing state"):
        find_checkpoint(client, 102)
    artifacts.append(dict(name="submitted-state", expired=False))
    assert find_checkpoint(client, 102, 100) == (100, "submitted-state")
    run["head_branch"] = "fork"
    with pytest.raises(GitHubError, match="Untrusted"):
        find_checkpoint(client, 102, 100)
    env["CHECKPOINT"] = "initialize"
    with pytest.raises(subprocess.CalledProcessError):
        shell(prior["run"])
    with pytest.raises(subprocess.CalledProcessError):
        shell(ready["run"])
    (second / "maintenance").mkdir(parents=True)
    shutil.copy(first / filename, second / filename)
    shell(ready["run"])
    with connect(second / filename, readonly=True) as db:
        assert state(db, "through:cs.CV") == "2026-10-23"


def test_github_credentials_are_step_scoped():
    for path in (ROOT / ".github/workflows").glob("*.yml"):
        workflow = read_workflow(path.name)
        assert "LOGFIRE_TOKEN" not in workflow.get("env", {})
        assert "GITHUB_TOKEN" not in workflow.get("env", {})
        for job in workflow["jobs"].values():
            assert "LOGFIRE_TOKEN" not in job.get("env", {})
            assert "GITHUB_TOKEN" not in job.get("env", {})
            for step in job.get("steps", []):
                env = step.get("env", {})
                assert ("LOGFIRE_TOKEN" in env) == ("LLM_API_KEY" in env)
                if "${{ github.token }}" in env.values() or "gh workflow run" in step.get("run", ""):
                    assert env["GITHUB_TOKEN"] == "${{ github.token }}"


def test_live_opt_ins_on_offline_examples(tmp_path, monkeypatch):
    # Exercise the real pytest options without any network or model fixtures.
    (tmp_path / "conftest.py").write_bytes((ROOT / "tests/conftest.py").read_bytes())
    (tmp_path / "test_example.py").write_text(
        "import pytest\n@pytest.mark.live\ndef test_public(): pass\n"
        "@pytest.mark.live\n@pytest.mark.llm\ndef test_billable(): pass\n"
    )
    monkeypatch.delenv("PYTEST_ADDOPTS", raising=False)

    def invoke(*args):
        return subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-c", str(ROOT / "pyproject.toml"), *args, str(tmp_path)],
            cwd=tmp_path,
            capture_output=True,
            text=True,
        )

    assert "2 skipped" in invoke().stdout
    assert "1 passed, 1 skipped" in invoke("--live").stdout
    assert invoke("--llm").returncode == 4
    assert "2 passed" in invoke("--live", "--llm").stdout
    monkeypatch.setenv("PYTEST_ADDOPTS", "--live --llm")
    assert invoke().returncode == 4


def test_workflow_job_modes():
    workflow = read_workflow("maintenance.yml")
    jobs = workflow["jobs"]
    task = jobs["maintain"]["env"]["TASK"]
    assert all(s["cron"] in task for s in workflow["on"]["schedule"])
    assert "|| 'unknown'" in task
    steps = jobs["maintain"]["steps"]
    assert "exit 1" in steps[0]["run"]
    prepare = next(s for s in steps if s.get("id") == "prepare")
    assert "inputs.task == 'status' && 'inspect' || 'maintain'" in jobs["maintain"]["name"]
    assert 'process --task "$TASK"' in prepare["run"]
    submit = next(s for s in jobs["submit"]["steps"] if s.get("id") == "submit")
    assert submit["env"]["TASK"] == "${{ needs.maintain.outputs.task }}"
    assert 'submit --task "$TASK"' in submit["run"]
    validate = read_workflow("check.yml")["jobs"]["validate"]
    assert "github.event.pull_request.draft && 'draft' || 'strict'" in validate["name"]


def test_actions_output_requires_one_line(tmp_path, monkeypatch):
    import pytest

    from cwm import actions

    path = tmp_path / "outputs"
    monkeypatch.setenv("GITHUB_OUTPUT", str(path))
    with pytest.raises(ValueError):
        actions.output("head", "abc\ncreate=true")
    assert not path.exists()


def test_issue_feedback_reports_failures_without_running_issue_text():
    job = read_workflow("issue-to-pr.yml")["jobs"]["feedback"]
    assert job["needs"] == ["generate", "publish"]
    assert "needs.generate.result == 'failure'" in job["if"]
    assert "needs.publish.result == 'failure'" in job["if"]
    assert "needs.generate.outputs.draft_available == 'false'" in job["if"]
    (step,) = job["steps"]
    assert step["env"]["REASON"] == "${{ needs.generate.outputs.failure_reason }}"
    assert "secrets." not in str(job) and "issue.body" not in str(job)
    for generation, publication, expected in [
        ("failure", "skipped", "Research timed out"),
        ("success", "failure", "publication failed"),
        ("success", "skipped", "Manual review required"),
        ("success", "success", "Only arXiv metadata"),
    ]:
        result = subprocess.run(
            ["bash", "-eu", "-c", 'gh() { printf "%s\\n" "$@"; }\n' + step["run"]],
            env={
                "GENERATION": generation,
                "PUBLICATION": publication,
                "REASON": "Research timed out.",
                "METADATA_NOTICE": "Only arXiv metadata" if publication == "success" else "",
                "ISSUE_NUMBER": "42",
                "GITHUB_SERVER_URL": "https://github.com",
                "GITHUB_REPOSITORY": "test/repo",
                "GITHUB_RUN_ID": "123",
            },
            check=True,
            capture_output=True,
            text=True,
        )
        assert "repos/test/repo/issues/42/comments" in result.stdout
        assert expected in result.stdout and "https://github.com/test/repo/actions/runs/123" in result.stdout


def test_main_readme_sync_pushes_only_changed_readme(tmp_path):
    import os

    script = read_workflow("check.yml")["jobs"]["readme"]["steps"][-1]["run"]
    remote = tmp_path / "remote.git"
    repo = tmp_path / "checkout"
    repo.mkdir()

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=repo, text=True).strip()

    git("init", "--bare", str(remote))
    git("init", "-b", "main")
    git("remote", "add", "origin", str(remote))
    (repo / "README.md").write_text("old")
    git("add", "README.md")
    git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-m", "initial")
    git("push", "origin", "main")
    git("checkout", "--detach")
    initial = git("rev-parse", "HEAD")
    output = tmp_path / "output"

    expected = tmp_path / "validated"
    expected.write_text("new\n")
    blob = git("hash-object", str(expected))

    def run(event, sha, validated=blob, sync_readme="false"):
        output.write_text("")
        subprocess.run(
            [
                "bash",
                "-eo",
                "pipefail",
                "-c",
                """
            gh() { git rev-parse refs/remotes/origin/main; }
            cwm() { echo new > README.md; touch unrelated; git add unrelated; }
            """
                + script,
            ],
            cwd=repo,
            env=dict(
                os.environ,
                GITHUB_EVENT_NAME=event,
                GITHUB_SHA=sha,
                GITHUB_OUTPUT=str(output),
                VALIDATED_README=validated,
                SYNC_README=sync_readme,
            ),
            check=True,
        )
        return output.read_text().strip()

    assert run("workflow_dispatch", initial) == f"revision={initial}"
    assert (repo / "README.md").read_text() == "old"
    import pytest

    with pytest.raises(subprocess.CalledProcessError):
        run("workflow_dispatch", initial, validated="different", sync_readme="true")
    assert git("rev-parse", "origin/main") == initial
    with pytest.raises(subprocess.CalledProcessError):
        run("push", initial, validated="different")
    assert git("rev-parse", "origin/main") == initial
    assert not output.read_text()
    result = run("workflow_dispatch", initial, sync_readme="true")
    updated = git("rev-parse", "origin/main")
    assert updated != initial and result == f"revision={updated}"
    assert git("diff", "--name-only", initial, updated) == "README.md"
    assert git("show", "origin/main:README.md") == "new"
    assert run("push", initial) == ""
    assert run("push", updated) == result
    assert git("rev-parse", "origin/main") == updated


def test_fork_run_recovers_only_a_numeric_pr_hint(tmp_path):
    import os

    name = read_workflow("check.yml")["run-name"]
    assert "PR #{0} base {1}" in name
    pending = read_workflow("paper-review.yml")["jobs"]["pending"]
    script = pending["steps"][-1]["run"]
    output = tmp_path / "output"
    env = dict(
        os.environ,
        EVENT="workflow_run",
        CI_ID="23",
        CI_RUN_ID="",
        PR_NUMBER="",
        CI_HEAD="b" * 40,
        GITHUB_OUTPUT=str(output),
        GITHUB_REPOSITORY="owner/library",
    )

    def run(title):
        return subprocess.run(
            ["bash", "-euc", 'cwm() { echo "$@"; }\n' + script],
            env=dict(env, CI_TITLE=title),
            check=True,
            text=True,
            capture_output=True,
        ).stdout

    assert not run("PR #1 base invalid")
    assert not run("PR #1 base " + "a" * 40 + "\npr=2")
    args = run("PR #7 base " + "a" * 40)
    assert "--pr 7" in args and "--ci-run 23" in args
    assert output.read_text() == "pr=7\n"


def test_paper_only_fast_path(tmp_path):
    import os

    steps = read_workflow("check.yml")["jobs"]["validate"]["steps"]
    paths = next(s for s in steps if s.get("id") == "paths")
    assert paths["if"] == "github.event_name == 'pull_request'"
    output = tmp_path / "result"

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path, text=True).strip()

    git("init", "-q")
    git("config", "user.email", "ci@example.org")
    git("config", "user.name", "CI")
    git("commit", "--allow-empty", "-qm", "base")
    base = git("rev-parse", "HEAD")

    def fast():
        output.write_text("")
        env = dict(os.environ, GITHUB_OUTPUT=str(output), BASE_SHA=base, PR_SHA=git("rev-parse", "HEAD"))
        subprocess.run([sys.executable, "-c", paths["run"]], env=env, cwd=tmp_path, check=True)
        return output.read_text().strip() == "papers=true"

    assert not fast()
    papers = tmp_path / "data/papers"
    papers.mkdir(parents=True)
    for filename in ("a-2.yaml", "b.yaml"):
        (papers / filename).write_text("test")
    git("add", "data")
    git("commit", "-qm", "papers")
    assert fast()
    for path in ("README.md", "data/papers/A.yaml", "data/papers/x.yaml\n", "data/papers/x.yml"):
        (tmp_path / path).write_text("test")
        git("add", "--", path)
        git("commit", "-qm", "mixed")
        assert not fast()
        git("reset", "--hard", "HEAD^")

    for step in steps:
        if any(
            key in str(step)
            for key in (
                "setup-node@",
                "playwright install",
                "npm --prefix",
                "pytest -v --reuse-site",
                "node --test",
            )
        ):
            assert "steps.paths.outputs.papers != 'true'" in step["if"]
