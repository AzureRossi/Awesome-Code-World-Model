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
from cwm.intake.proposals import INTAKE_FIELDS
from cwm.review.review_papers import changes, checklist, revision_context


def test_issue_entry_points_and_unverified_context():
    for template in ("quick.yml",):
        fields = YAML(typ="safe", pure=True).load((ROOT / ".github/ISSUE_TEMPLATE" / template).read_text())[
            "body"
        ]
        assert [f["id"] for f in fields if f.get("validations", {}).get("required")] == ["source"]
        labels = [f["attributes"]["label"] for f in fields]
        assert labels[0] == "Primary source URL / arXiv ID"
        assert (len(labels) == 1) == (template == "quick.yml")
        issue = {"number": 42, "body": "\r\n".join(f"### {label}\r\n\r\n{label} value" for label in labels)}
        form = parse_issue(issue["body"])
        assert form == {label: label + " value" for label in labels}
        notes = review_notes(issue, [], [], draft=True)
        assert "Independent review" in notes


def test_attribution_is_separate_from_paper_facts(catalog_data):
    catalog, vocabularies = catalog_data
    paper = copy.deepcopy(catalog["papers"][0])
    assert "author_statements" in INTAKE_FIELDS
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
    (papers / "new.yaml").write_text(
        'verification: {basis: primary_metadata}\nsummary: "untrusted content"\n'
    )
    (tmp_path / "untrusted note.txt").write_text("additional change")
    result = "\n".join(checklist(changes(base), revision_context(base, base)))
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
    path = tmp_path / "data/taxonomy/datasets.yaml"
    path.parent.mkdir(parents=True)
    node = {
        "id": "paired-data",
        "title": "Paired data",
        "question": "What is paired?",
        "boundary": "Training examples",
        "direction": "generation",
        "members": [{"paper": "work", "dataset": "first", "reason": "An existing reason."}],
    }
    tree = {"id": "datasets", "title": "Datasets", "nodes": [node]}
    YAML(typ="safe").dump(tree, path)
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
    node["members"][0]["reason"] = "Updated rationale"
    node["members"].append({"paper": "work", "dataset": "second", "reason": "Example @reader"})
    YAML(typ="safe").dump(tree, path)
    output = "\n".join(review_papers.curation_checklist(base))
    assert "1 → 2 direct members" in output
    assert "Reason changed" in output and "Updated rationale" in output and "dataset:first" in output
    assert "Added" in output and "dataset:second" in output and "@reader" not in output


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
    strict = [
        condition for command, condition in runs.items() if command.startswith("cwm internal validate ")
    ]
    assert len(strict) == 1 and "!github.event.pull_request.draft" in strict[0]
    assert "pytest -v --reuse-site" in runs
    assert "--allow-draft" not in (ROOT / ".github/workflows/publish.yml").read_text()


def test_issue_generation_and_publication_have_separate_permissions():
    workflow = read_workflow("issue-to-pr.yml")
    assert workflow["permissions"] == {}
    assert workflow["concurrency"]["cancel-in-progress"] == "false"
    generate, publish = workflow["jobs"]["generate"], workflow["jobs"]["publish"]
    assert all(value == "read" for value in generate["permissions"].values())
    assert all(v == "read" for v in publish["permissions"].values())
    steps = {step.get("id"): step for step in generate["steps"] if step.get("id")}
    generation = steps["generate"]
    assert generation["if"] == "steps.preflight.outputs.create == 'true'"
    assert generation["env"] == {"LLM_API_KEY": "${{ secrets.LLM_API_KEY }}"}
    assert "GITHUB_TOKEN" not in generation["env"]
    assert "ISSUE_JSON" not in generation["env"] and "--artifact-dir" in generation["run"]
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
    assert "github.run_attempt == 1" in workflow["jobs"]["research"]["if"]
    assert workflow["permissions"] == {} and workflow["concurrency"]["cancel-in-progress"] == "false"
    assert set(workflow["on"]) == {"pull_request_target", "issue_comment", "workflow_dispatch"}
    assert {"opened", "synchronize", "reopened", "ready_for_review"} <= set(
        workflow["on"]["pull_request_target"]["types"]
    )
    jobs = workflow["jobs"]
    assert all(value == "read" for value in jobs["research"]["permissions"].values())
    assert any("REVIEW_LLM_API_KEY" in step.get("env", {}) for step in jobs["research"]["steps"])
    assert all("CWM_APP_PRIVATE_KEY" not in str(step) for step in jobs["research"]["steps"])
    for name, job in jobs.items():
        if name != "research":
            assert all("LLM_API_KEY" not in step.get("env", {}) for step in job["steps"])
        checkout = next(step for step in job["steps"] if step.get("uses", "").startswith("actions/checkout@"))
        assert checkout["with"]["ref"] == "${{ github.sha }}"
        assert checkout["with"]["persist-credentials"] == "false"
    publisher = "\n".join(step.get("run", "") for step in jobs["publish"]["steps"])
    assert "--check-id" in publisher


def test_workflow_actions_are_pinned_in_sensitive_workflows():
    for name in (
        "check.yml",
        "issue-to-pr.yml",
        "paper-review.yml",
        "decision.yml",
        "gate.yml",
        "maintenance.yml",
        "publish.yml",
    ):
        for job_id, job in read_workflow(name)["jobs"].items():
            steps = job["steps"]
            for i, step in enumerate(steps):
                if step.get("uses") == "./.github/actions/setup-cwm":
                    checkout = next(x for x in steps[:i] if x.get("uses", "").startswith("actions/checkout@"))
                    if name not in {"check.yml", "publish.yml", "maintenance.yml"}:
                        assert checkout["with"]["ref"] in {
                            "${{ github.sha }}",
                            "refs/heads/main",
                        }
                    continue
                if "uses" in step:
                    assert re.fullmatch(r"[^@]+@[a-f0-9]{40}", step["uses"]), (name, step["uses"])


def test_protected_main_publication():
    workflow = (ROOT / ".github/workflows/publish.yml").read_text()
    assert "git push" not in workflow
    assert ".protected" in workflow and "cwm/review" in workflow


def test_query_source_matches_snapshot_without_build(built_site):
    command = [sys.executable, "-B", "-m", "cwm", "query-input"]
    data = subprocess.check_output(command, cwd=ROOT)
    args = [sys.executable, "-m", "cwm", "query", "scope:core code:yes", "--ids"]
    expected = json.loads(
        subprocess.check_output([*args, "--catalog", str(built_site / "papers.json")], cwd=ROOT)
    )
    assert expected["count"] > 0
    assert json.loads(subprocess.check_output([*args, "--stdin"], input=data, cwd=ROOT)) == expected
    for name in ("readme.html", "llms.txt"):
        content = (built_site / name).read_text()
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
    assert restore["name"] == steps[-1]["with"]["name"] == "catalog-state"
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
        */runs/101/jobs) jq -n --arg state "$PAID" '{jobs:[{steps:[{name:"Screen and prepare bounded proposals",conclusion:$state}]}]}' ;;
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
    assert (tmp_path / "output").read_text().strip() == "run=100"
    with pytest.raises(subprocess.CalledProcessError):
        shell(ready["run"])
    second.mkdir()
    shutil.copy(first / filename, second / filename)
    shell(ready["run"])
    with sqlite3.connect(second / filename) as db:
        assert state(db, "through:cs.CV") == "2026-10-23"
