"""Offline checks for contributor, reviewer and reader entry points."""

import copy
import json
import re
import subprocess
import sys
from pathlib import Path

from ruamel.yaml import YAML

from cwm import ROOT
from cwm.catalog.core import validate_catalog
from cwm.intake import proposals
from cwm.intake.issue_to_pr import parse_issue, review_notes
from cwm.review.review_papers import changed_paths, changes, checklist, revision_context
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
    from cwm.review import review_papers

    monkeypatch.setattr(review_papers, "ROOT", tmp_path)

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path, text=True).strip()

    git("init", "-q")
    papers = tmp_path / "data/papers"
    papers.mkdir(parents=True)
    previous = papers / "old.yaml"
    previous.write_text("verification: {basis: primary_abstract}\n")
    git("add", ".")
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


def test_curation_review_reports_member_and_reason_changes(tmp_path, monkeypatch):
    from cwm.review import review_papers

    monkeypatch.setattr(review_papers, "ROOT", tmp_path)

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
    git("add", ".")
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
    output = "\n".join(review_papers.curation_checklist(paths, changes(base, paths)))
    assert "Changed" in output and "Updated rationale" in output and "dataset/first" in output
    assert "Added" in output and "dataset/second" in output and "@reader" not in output


def test_draft_and_strict_checks_are_separated():
    workflow = read_workflow("check.yml")
    assert "ready_for_review" in workflow["on"]["pull_request"]["types"]
    assert workflow["permissions"] == {"contents": "read"}
    steps = workflow["jobs"]["validate"]["steps"]
    runs = {step["run"]: step.get("if", "") for step in steps if "run" in step}
    assert (
        runs["cwm check --allow-draft"]
        == "github.event_name == 'pull_request' && github.event.pull_request.draft"
    )
    review = next(step for step in steps if "HEAD_SHA" in step.get("env", {}))
    assert review["env"]["DRAFT"] == "${{ github.event.pull_request.draft }}"
    assert 'if [[ "$DRAFT" == true ]]; then args+=(--allow-draft); fi' in review["run"]
    strict = [condition for command, condition in runs.items() if "cwm internal validate " in command]
    assert len(strict) == 1 and "!github.event.pull_request.draft" in strict[0]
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
    assert pending["steps"][-1]["env"]["APPROVED_CI"] == "${{ inputs.approved_ci }}"


def test_issue_generation_and_publication_have_separate_permissions():
    workflow = read_workflow("issue-to-pr.yml")
    assert workflow["permissions"] == {}
    assert workflow["concurrency"]["cancel-in-progress"] == "false"
    generate, publish = workflow["jobs"]["generate"], workflow["jobs"]["publish"]
    assert "github.event.label.name == 'to-pr'" in generate["if"]
    assert "contains(github.event.issue.labels.*.name, 'paper')" in generate["if"]
    assert all(value == "read" for value in generate["permissions"].values())
    assert publish["permissions"] == {
        "contents": "write",
        "pull-requests": "write",
        "issues": "read",
    }
    steps = {step.get("id"): step for step in generate["steps"] if step.get("id")}
    generation = steps["generate"]
    assert generation["if"] == "steps.preflight.outputs.create == 'true'"
    assert generation["env"] == {"LLM_API_KEY": "${{ secrets.LLM_API_KEY }}"}
    assert "--artifact-dir" in generation["run"]
    assert all("LLM_API_KEY" not in step.get("env", {}) for step in publish["steps"])
    scripts = "\n".join(step.get("run", "") for step in publish["steps"])
    assert "--validate-artifact" in scripts and "internal issue-preflight" in scripts
    assert '--submit "$GITHUB_REPOSITORY"' in scripts and "git push" not in scripts
    for job in (generate, publish):
        checkout = next(step for step in job["steps"] if step.get("uses", "").startswith("actions/checkout@"))
        assert checkout["with"] == {"ref": "${{ github.sha }}", "persist-credentials": "false"}


def read_workflow(name):
    return YAML(typ="base", pure=True).load(ROOT / ".github/workflows" / name)


def test_review_research_permissions_and_trusted_comment_publication():
    workflow = read_workflow("paper-review.yml")
    assert "Review PR #{0}" in workflow["run-name"]
    assert {key: job["name"] for key, job in workflow["jobs"].items()} == {
        "pending": "Prepare review",
        "research": "Verify paper claims",
        "publish": "Publish review report",
    }
    assert "github.run_attempt == 1" in workflow["jobs"]["research"]["if"]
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
        reader, writer = jobs.values()
        assert "write" not in reader.get("permissions", {}).values()
        assert not any("secrets." in str(step) for step in writer["steps"])
        if name == "metrics.yml":
            assert writer["permissions"]["actions"] == "write"
            assert "gh workflow run check.yml --ref main" in writer["steps"][-1]["run"]
        else:
            assert "actions" not in writer["permissions"]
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
    assert publish["needs"] == "validate"
    assert "refs/heads/main" in publish["if"] and "!= 'pull_request'" in publish["if"]
    assert set(read_workflow("publish.yml")["on"]) == {"workflow_call"}


def test_query_source_matches_snapshot_without_build(built_site):
    command = [sys.executable, "-B", "-m", "cwm", "query-input"]
    data = subprocess.check_output(command, cwd=ROOT)
    readme = (ROOT / "README.md").read_text()
    example = re.search(r"Search `([^`]+)`", readme)
    assert example
    args = [sys.executable, "-m", "cwm", "query", example[1], "--ids"]
    expected = json.loads(
        subprocess.check_output([*args, "--catalog", str(built_site / "papers.json")], cwd=ROOT)
    )
    assert expected["count"] > 0
    assert json.loads(subprocess.check_output([*args, "--stdin"], input=data, cwd=ROOT)) == expected
    for content in (readme, (built_site / "llms.txt").read_text()):
        for target in (
            "quick.yml",
            "add-paper/SKILL.md",
            "review-paper/SKILL.md",
            "query-papers/SKILL.md",
        ):
            assert target in content


def test_quick_submission_requires_human_review(monkeypatch):
    from cwm.catalog.core import load_catalog
    from cwm.intake import issue_to_pr

    monkeypatch.setattr(
        proposals, "fetch_arxiv_atom", lambda url: (ROOT / "tests/fixtures/arxiv.xml").read_bytes()
    )
    draft, notes = issue_to_pr.make_draft(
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
            setup = next(step for step in job["steps"] if step.get("uses") == "./.github/actions/setup-cwm")
            profile = setup.get("with", {}).get("profile", "core")
            assert (profile == "agent") == (job_id == heavy)
            if job_id in ("publish", "pending"):
                assert profile == "core"
    steps = read_workflow("check.yml")["jobs"]["validate"]["steps"]
    setup = next(step for step in steps if step.get("uses") == "./.github/actions/setup-cwm")
    assert "draft && 'dev' || 'all'" in setup["with"]["profile"]
    deployment = read_workflow("publish.yml")
    assert deployment["permissions"] == {}
    assert deployment["jobs"]["deploy"]["permissions"] == {"pages": "write", "id-token": "write"}
    assert "id-token" not in deployment["jobs"]["build"]["permissions"]


def test_checkpoint_handoff_between_runners(tmp_path):
    """Execute the workflow's shell with fixture GitHub responses and two clean runtimes."""
    import os
    import shutil
    import sqlite3

    import pytest

    from cwm.maintenance.queue import connect, save, state

    if not shutil.which("jq"):
        pytest.skip("The GitHub runner's checkpoint script requires jq")
    steps = read_workflow("maintenance.yml")["jobs"]["maintain"]["steps"]
    prior = next(s for s in steps if s.get("id") == "prior")
    ready = next(s for s in steps if s.get("id") == "ready")
    restore = next(s["with"] for s in steps if s.get("uses", "").startswith("actions/download-artifact"))
    assert restore["run-id"] == "${{ steps.prior.outputs.run }}"
    assert restore["name"] == "${{ steps.prior.outputs.name }}"
    assert steps[-1]["with"]["name"] == "catalog-state"
    assert "(env.TASK != 'status' || inputs.checkpoint == 'initialize')" in steps[-1]["if"]
    first, second = tmp_path / "first", tmp_path / "second"
    env = dict(
        os.environ,
        CWM_RUNTIME=str(first),
        GITHUB_RUN_ATTEMPT="1",
        GITHUB_RUN_ID="100",
        TASK="status",
        CHECKPOINT="initialize",
        GITHUB_OUTPUT=str(tmp_path / "output"),
        GITHUB_REPOSITORY="owner/project",
        PATH=str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"],
    )

    def shell(script):
        subprocess.run(["bash", "-ec", script], env=env, check=True, capture_output=True)

    shell(prior["run"])
    shell(ready["run"])
    filename = "maintenance.sqlite3"
    db = connect(first / filename)
    with db:
        save(db, "through:cs.CV", "2026-10-23")
    db.close()
    env.update(CWM_RUNTIME=str(second), GITHUB_RUN_ID="102", CHECKPOINT="")
    prior_script = """gh() {
        case "$2" in
        */workflows/*) echo '{"workflow_runs":[{"id":101,"status":"completed","conclusion":"failure"},{"id":100,"status":"completed","conclusion":"failure"}]}' ;;
        */runs/101/artifacts*) echo '{"artifacts":[]}' ;;
        */runs/101/jobs) jq -n --arg state "$PAID" '{jobs:[{steps:[{name:"[cwm-paid] Renamed operation",conclusion:$state}]}]}' ;;
        */runs/100/artifacts*) echo '{"artifacts":[{"name":"catalog-state","expired":false}]}' ;;
        */runs/100) echo '{"path":".github/workflows/maintenance.yml","status":"completed","head_repository":{"full_name":"owner/project"},"head_branch":"main","event":"schedule"}' ;;
        *) exit 1 ;;
        esac
    }
    """ + prior["run"]
    for state_name in ["success", "failure", "cancelled", "unknown"]:
        env["PAID"] = state_name
        with pytest.raises(subprocess.CalledProcessError):
            shell(prior_script)
    env["PAID"] = "skipped"
    shell(prior_script)
    output = tmp_path / "output"
    assert output.read_text().splitlines() == ["run=100", "name=catalog-state"]
    # Only read-only runs can skip a missing checkpoint without legacy step evidence.
    job_response = next(line for line in prior_script.splitlines() if "/101/jobs" in line)
    inspect_script = prior_script.replace(
        job_response,
        """        */runs/101/jobs) echo '{"jobs":[{"name":"inspect","conclusion":"success"},{"name":"submit","conclusion":"skipped"}]}' ;;""",
    )
    with pytest.raises(subprocess.CalledProcessError):
        shell(inspect_script.replace('"conclusion":"skipped"', '"conclusion":"success"', 1))
    for name in ("maintain", "unknown"):
        with pytest.raises(subprocess.CalledProcessError):
            shell(inspect_script.replace('"inspect"', f'"{name}"', 1))
    shell(
        inspect_script.replace(
            '"id":101,"status":"completed","conclusion":"failure"',
            '"id":101,"status":"completed","conclusion":"success"',
        )
    )
    assert output.read_text().splitlines()[-2:] == ["run=100", "name=catalog-state"]
    shell(
        prior_script.replace(
            '{"name":"catalog-state"', '{"name":"submitted-state","expired":false},{"name":"catalog-state"'
        )
    )
    assert output.read_text().splitlines()[-1] == "name=submitted-state"
    with pytest.raises(subprocess.CalledProcessError):
        shell(ready["run"])
    second.mkdir()
    shutil.copy(first / filename, second / filename)
    shell(ready["run"])
    with sqlite3.connect(second / filename) as db:
        assert state(db, "through:cs.CV") == "2026-10-23"


def test_github_credentials_are_step_scoped():
    for path in (ROOT / ".github/workflows").glob("*.yml"):
        workflow = read_workflow(path.name)
        assert "GITHUB_TOKEN" not in workflow.get("env", {})
        for job in workflow["jobs"].values():
            assert "GITHUB_TOKEN" not in job.get("env", {})
            for step in job.get("steps", []):
                env = step.get("env", {})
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
    assert (
        "inputs.task == 'status' && inputs.checkpoint != 'initialize' && 'inspect' || 'maintain'"
        in jobs["maintain"]["name"]
    )
    assert 'process --task "$TASK"' in prepare["run"]
    submit = next(s for s in jobs["submit"]["steps"] if s.get("id") == "submit")
    assert submit["env"]["TASK"] == "${{ needs.maintain.outputs.task }}"
    assert 'submit --task "$TASK"' in submit["run"]
    validate = read_workflow("check.yml")["jobs"]["validate"]
    assert "github.event.pull_request.draft && 'draft' || 'strict'" in validate["name"]
