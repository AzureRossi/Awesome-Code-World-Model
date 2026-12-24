"""Offline security and review-publisher regressions for the trusted PR flow."""

import base64
import copy
import hashlib
from unittest.mock import Mock

import pytest

import cwm.review.pr_context as context
import cwm.review.pr_review as review
from cwm import automation
from cwm import github as api
from cwm.catalog.core import bounded_yaml
from cwm.catalog.coverage import transition_errors
from cwm.catalog.format_papers import format_paper
from cwm.catalog.yaml_source import MAX_FILE_BYTES, PaperDataError

BASE = "a" * 40
HEAD = "b" * 40
REPOSITORY = "owner/library"
FORK = "contributor/library"
PAPER = "fixture-auto-review"
PATH = f"data/papers/{PAPER}.yaml"


def draft_record():
    return {
        "id": PAPER,
        "title": "Synthetic Review Fixture",
        "short_title": "Fixture",
        "authors": ["Test Author"],
        "publications": [{"type": "preprint", "arxiv": "2610.99999", "date": "2026-10-20"}],
        "published": "2026-10-20",
        "date_basis": "arxiv_first_submission",
        "added": "2026-12-19",
        "verification": {
            "basis": "primary_abstract",
            "source": "https://arxiv.org/abs/2610.99999",
            "checked": "2026-12-19",
        },
    }


class FakeGitHub:
    repository = REPOSITORY

    def __init__(self, content=None):
        self.content = content if content is not None else format_paper(draft_record()).encode()
        self.sha = hashlib.sha1(f"blob {len(self.content)}\0".encode() + self.content).hexdigest()
        self.files = [{"filename": PATH, "status": "added", "sha": self.sha}]
        self.pr = {
            "number": 7,
            "state": "open",
            "draft": True,
            "user": {"login": "contributor", "id": 55, "type": "User"},
            "head": {"sha": HEAD, "ref": "submission", "repo": {"full_name": FORK}},
            "base": {"sha": BASE, "ref": "main", "repo": {"full_name": REPOSITORY}},
        }
        self.entries = {
            "c" * 40: [{"path": "data", "type": "tree", "mode": "040000", "sha": "d" * 40}],
            "d" * 40: [{"path": "papers", "type": "tree", "mode": "040000", "sha": "e" * 40}],
            "e" * 40: [
                {
                    "path": PAPER + ".yaml",
                    "type": "blob",
                    "mode": "100644",
                    "sha": self.sha,
                    "size": len(self.content),
                }
            ],
        }
        self.rows = []
        self.requests = []
        self.writes = []

    def repo(self, suffix="", repository=None):
        return "/repos/" + (repository or self.repository) + suffix

    def pull(self, number):
        assert number == 7
        return {**copy.deepcopy(self.pr), "changed_files": len(self.files)}

    def repository_info(self):
        return {"default_branch": "main", "owner": {"login": "owner", "type": "User"}}

    def permission(self, login):
        return "write" if login in ("owner", "maintainer") else "read"

    def get(self, path, params=None, allow_404=False):
        self.requests.append(path)
        if path.startswith("/users/"):
            return {"login": path.split("/")[-1], "type": "User"}
        if "/git/commits/" in path:
            return {"sha": HEAD, "tree": {"sha": "c" * 40}}
        if "/git/trees/" in path:
            sha = path.split("/")[-1]
            return {"sha": sha, "tree": self.entries[sha], "truncated": False}
        if "/git/blobs/" in path:
            return {
                "sha": self.sha,
                "size": len(self.content),
                "encoding": "base64",
                "content": base64.b64encode(self.content).decode(),
            }
        raise AssertionError(path)

    def pages(self, path, params=None, max_items=1000):
        assert path.endswith("/files")
        return copy.deepcopy(self.files)


@pytest.fixture
def github(monkeypatch):
    monkeypatch.setattr(context, "trusted_base_matches", lambda root, sha: sha == BASE)
    monkeypatch.setenv("GITHUB_RUN_ID", "123")
    monkeypatch.setitem(automation.settings()["review"], "maintainers", [])
    return FakeGitHub()


def test_fork_snapshot_only_fetches_immutable_git_objects(github):
    snap = context.snapshot(github, 7)
    assert (
        snap.head_repo == FORK
        and snap.proposals[0]["after"] == draft_record()
        and snap.proposals[0]["before"] is None
    )
    assert not snap.invalid and not snap.mixed
    assert all(path.startswith("/repos/" + FORK + "/git/") for path in github.requests)
    assert any(path.endswith("/git/commits/" + HEAD) for path in github.requests)
    assert any(path.endswith("/git/blobs/" + github.sha) for path in github.requests)


@pytest.mark.parametrize(
    "content",
    [
        b"a: &a [*a]\n",
        b"a: 1\na: 2\n",
        b"x: !!python/object/apply:os.system [id]\n",
        b"a: " + b"x" * (MAX_FILE_BYTES + 1),
    ],
)
def test_bounded_yaml_rejects_abnormal_input(content):
    with pytest.raises(PaperDataError):
        bounded_yaml(content)


def test_symlink_and_mixed_PR(github):
    github.entries["e" * 40][0]["mode"] = "120000"
    snap = context.snapshot(github, 7)
    assert snap.invalid and not any("/git/blobs/" in request for request in github.requests)
    github.entries["e" * 40][0]["mode"] = "100644"
    github.files.append({"filename": "src/cwm/schema/paper.py", "status": "modified", "sha": "f" * 40})
    snap = context.snapshot(github, 7)
    assert snap.mixed and not snap.invalid
    assert all("/src/cwm/" not in path for path in github.requests)


def test_requested_module_is_listed_for_human_confirmation(github, monkeypatch):
    raw = draft_record()
    raw["module_coverage"] = {
        "models": {
            "status": "reviewed",
            "scope": ["full_text"],
            "evidence": {
                "source": "https://arxiv.org/html/2610.99999",
                "location": "Section 3",
                "checked": "2026-12-19",
            },
        }
    }
    client = FakeGitHub(format_paper(raw).encode())
    snap = context.snapshot(client, 7)
    assert "Confirm before approval" in review.summary(snap, review.Report())


def test_reviewed_coverage_survives_unrelated_edits_but_not_stale_facts():
    before = draft_record()
    before.setdefault("technical_details", {})["models"] = [
        {"id": "model-a", "roles": ["world_model"], "name": "Old Model"}
    ]
    before["technical_details"]["training"] = {"stages": [{"id": "stage", "models": ["model-a"]}]}
    before["module_coverage"] = {
        key: {
            "status": "reviewed",
            "scope": ["full_text"],
            "evidence": {
                "source": "https://arxiv.org/html/2610.99999",
                "location": "Section 3",
                "checked": "2026-12-19",
            },
        }
        for key in ("models", "training")
    }
    after = copy.deepcopy(before)
    after["tldr"] = "An updated factual summary."
    assert not transition_errors(before, after)
    unrelated = copy.deepcopy(before)
    unrelated["technical_details"]["models"].append({"id": "model-b", "name": "Unrelated"})
    assert len(transition_errors(before, unrelated)) == 1
    after["technical_details"]["models"][0]["name"] = "New Model"
    errors = transition_errors(before, after)
    assert len(errors) == 2
    assert all(
        "previous reviewed scope is stale after changes to technical_details.models" in error
        for error in errors
    )
    assert any(error.startswith("module_coverage.models") for error in errors)
    assert any(error.startswith("module_coverage.training") for error in errors)
    for coverage in after["module_coverage"].values():
        coverage["status"] = "partial"
    assert not transition_errors(before, after)
    after = copy.deepcopy(before)
    after["module_coverage"]["models"]["scope"].append("official_project")
    assert not transition_errors(before, after)


def test_fork_uses_public_read_without_forwarding_base_token(github, monkeypatch):
    original = github.get

    def denied(path, params=None, allow_404=False):
        if "/git/commits/" in path:
            raise api.GitHubRequestError("GET", 403)
        return original(path, params, allow_404)

    github.pr["head"]["repo"]["private"] = False
    monkeypatch.setattr(github, "get", denied)
    monkeypatch.setattr(
        github,
        "get_public",
        Mock(side_effect=lambda path, params=None: original(path, params)),
        raising=False,
    )
    snap = context.snapshot(github, 7)
    assert snap.proposals[0]["after"] == draft_record()
    assert github.get_public.called
    assert all(
        args.args[0].startswith("/repos/" + FORK + "/git/") for args in github.get_public.call_args_list
    )


def test_modified_record_cannot_overwrite_independent_base_change(github, monkeypatch):
    path = "data/papers/worldrender.yaml"
    # No proposed head data is needed when the merge-base blob differs from
    # the current accepted paper. Fail before making model/source calls.
    github.files = [{"filename": path, "status": "modified", "sha": "f" * 40}]
    github.entries["e" * 40] = [
        {"path": "worldrender.yaml", "type": "blob", "mode": "100644", "sha": "1" * 40, "size": 999}
    ]
    original = github.get

    def lookup(path, params=None, allow_404=False):
        if "/compare/" in path:
            return {"merge_base_commit": {"sha": "2" * 40}}
        if path.endswith("/git/commits/" + "2" * 40):
            return {"sha": "2" * 40, "tree": {"sha": "c" * 40}}
        return original(path, params, allow_404)

    monkeypatch.setattr(github, "get", lookup)
    snap = context.snapshot(github, 7)
    assert any("accepted paper changed" in err for err in snap.invalid)
    assert not snap.proposals


def test_current_independent_approval(github, monkeypatch):
    from cwm.review import approval

    monkeypatch.setenv("GITHUB_TOKEN", "offline")
    monkeypatch.setattr(approval, "GitHub", lambda *_: github)
    github.pr["draft"] = False
    row = dict(
        user=dict(login="owner", type="User"),
        state="APPROVED",
        commit_id=HEAD,
        submitted_at="2026-12-22T10:00:01Z",
    )
    check = dict(
        context="cwm/research #7",
        state="success",
        description=f"Base {BASE}",
        created_at="2026-12-22T10:00:00Z",
        creator=dict(login="github-actions[bot]"),
    )
    github.reviews = lambda _: [row]
    pages = github.pages
    github.pages = lambda path, **kw: [check] if path.endswith(f"/{HEAD}/statuses") else pages(path, **kw)
    approval.run(repository=REPOSITORY, pr=7)
    for item, k, v in [
        (row, "commit_id", BASE),
        (row, "submitted_at", check["created_at"]),
        (row, "state", "DISMISSED"),
        (check, "context", "cwm/research #8"),
        (check, "state", "pending"),
        (check, "description", f"Base {HEAD}"),
        (check, "creator", dict(login="owner")),
        (github.pr["user"], "login", "owner"),
    ]:
        with monkeypatch.context() as m:
            m.setitem(item, k, v)
            with pytest.raises(api.GitHubError):
                approval.run(repository=REPOSITORY, pr=7)
    github.pr["user"] = dict(login="github-actions[bot]", type="Bot", id=1)
    github.pr["head"].update(ref="paper/issue-17", repo=dict(full_name=REPOSITORY))
    get = github.get
    github.get = lambda path, **kw: (
        dict(number=17, user=dict(login="owner", id=2, type="User"))
        if path.endswith("/issues/17")
        else get(path, **kw)
    )
    with pytest.raises(api.GitHubError):
        approval.run(repository=REPOSITORY, pr=7)


def test_maintenance_branch_requires_a_same_repository_bot(github):
    github.pr["user"] = dict(login="github-actions[bot]", type="Bot", id=1)
    head = github.pr["head"]
    head.update(ref="paper/intake-worldrender-abc123456789", repo=dict(full_name=REPOSITORY))
    assert context.original_contributor(github, github.pr) == "github-actions[bot]"
    head["repo"]["full_name"] = FORK
    assert context.original_contributor(github, github.pr) is None


def test_taxonomy_placements_are_paper_owned(catalog_data):
    from cwm.catalog.curation import placements

    paper = next(p for p in catalog_data[0]["papers"] if p["id"] == "worldrender")
    assert any(kind == "dataset" and owner["id"] and row["node"] for kind, owner, row, _ in placements(paper))
    assert not transition_errors(paper, {**paper, "taxonomy": ["proxy-conditioned-rendering"]})


def test_optional_review_notes_from_real_node(github, monkeypatch, catalog_data):
    snap = context.snapshot(github, 7)
    snap.publication_errors = []
    work = next(p for p in catalog_data[0]["papers"] if p["id"] == "worldrender")
    snap.proposals = [dict(before=None, after=work, paper_id=work["id"])]
    assert "### Taxonomy" not in review.summary(snap, review.Report())
    tree, errors = review.parse_curation(review.ROOT, catalog_data[0]["papers"])
    node = tree["reverse"]["worldrender"][0]["node"]
    snap.suggestions = node
    monkeypatch.setitem(review.automation.settings()["review"], "enabled", True)
    monkeypatch.setattr(review, "get_model", lambda task: object())
    url = work["verification"]["source"]

    def researched(*args, reader, validate, taxonomy, usage=None):
        assert "content" not in args[2]["taxonomy"][node]
        from cwm.catalog.curation import taxonomy_context

        assert taxonomy_context(taxonomy, node)["node"]["content"]
        reader.observations.append(dict(url=url, requested_url=url))
        report = review.Report(
            evidence=[dict(paper_id=work["id"], url=url, location="abstract")],
            taxonomy=[
                dict(node=node, decision="agree", reason="Supported"),
                dict(node="invalid", decision="suggest", reason="Ignore"),
            ],
        )

        validate(report)
        return report

    monkeypatch.setattr(review, "research", researched)
    report = review.assess(snap)
    text = review.summary(snap, report)
    assert "✅" in text and "Ignore" not in text and not report.blockers


def test_hourly_limit_ignores_discussion_and_skipped_jobs():
    client = Mock()
    client.repo = lambda path: path
    rows = (
        [dict(display_title="Discussion", conclusion="success")] * 30
        + [dict(display_title="PR 8", conclusion="skipped")] * 10
        + [dict(display_title="PR 7", conclusion="success")] * 12
    )
    client.pages.return_value = rows
    review.check_hourly_limit(client, "2026-01-01")
    assert client.pages.call_count == 1
    client.get.assert_not_called()
    rows.append(rows[-1])
    with pytest.raises(context.GitHubError, match="Hourly"):
        review.check_hourly_limit(client, "2026-01-01")


@pytest.mark.parametrize("enabled", [False, True])
def test_research_and_publication(github, monkeypatch, tmp_path, enabled):
    snap = context.snapshot(github, 7)
    snap.publication_errors = []
    snap.draft = False
    monkeypatch.setitem(automation.settings()["review"], "enabled", enabled)
    monkeypatch.setenv("GITHUB_TOKEN", "offline")
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "out"))
    monkeypatch.setattr(review, "GitHub", lambda *_: github)
    monkeypatch.setattr(review, "snapshot", lambda *a, **kw: snap)
    github.comments = lambda _: []
    github.pages = lambda *args, **kw: []
    github.post = lambda path, data: github.writes.append((path, data))
    if enabled:
        monkeypatch.setattr(
            review,
            "assess",
            lambda s: review.Report(
                evidence=[
                    dict(paper_id=PAPER, url=draft_record()["verification"]["source"], location="section 1")
                ]
            ),
        )
    file = tmp_path / "review.json"
    with pytest.raises(api.GitHubError, match="PR changed after CI"):
        review.run("start", REPOSITORY, 7, file, BASE, None)
    assert not github.writes
    for step in ["start", "review", "publish"]:
        review.run(step, REPOSITORY, 7, file, HEAD, None)
    assert (tmp_path / "out").read_text().strip() == f"head={HEAD}"
    assert github.writes[0][1]["state"] == "pending"
    assert github.writes[1][0].endswith("/issues/7/comments")
    assert github.writes[-1] == (
        github.repo("/statuses/" + HEAD),
        dict(
            context="cwm/research #7", state="success" if enabled else "failure", description=f"Base {BASE}"
        ),
    )
    snap.base_sha = "a" * 40 if BASE != "a" * 40 else "b" * 40
    with pytest.raises(api.GitHubError, match="no longer matches"):
        review.run("publish", REPOSITORY, 7, file, HEAD, None)
    with pytest.raises(api.GitHubError, match="PR changed"):
        review.run("publish", REPOSITORY, 7, file, BASE, None)
    assert len(github.writes) == 3


def test_pending_pr_checks_external_identity_even_when_filename_differs(github):
    from cwm.intake.submit import pending_pr

    pr = {"number": 7, "head": {"sha": HEAD, "repo": {"full_name": FORK}}}
    github.pages = lambda path, *args, **kwargs: github.files if path.endswith("/files") else [pr]
    assert pending_pr(github, dict(draft_record(), id="another-title")) == pr


def test_github_transport_is_bounded_and_redirects_are_rejected():
    client = api.GitHub(REPOSITORY, "isolated")
    client._pool = Mock()
    response = client._pool.request.return_value
    response.status = 302
    with pytest.raises(api.GitHubRequestError):
        client.get("/repos/owner/library")
    assert not client._pool.request.call_args.kwargs["redirect"]
    response.status = 200
    response.read.return_value = b"{}"
    assert client.get_public("/repos/owner/fork") == {}
    assert "Authorization" not in client._pool.request.call_args.kwargs["headers"]
    response.read.assert_called_with(api.MAX_API_BYTES + 1)
    response.status = 404
    assert client.get("/repos/owner/library", allow_404=True) is None


def test_each_changed_paper_requires_its_own_inspected_source(catalog_data, monkeypatch):
    from types import SimpleNamespace

    works = catalog_data[0]["papers"][:2]
    snap = SimpleNamespace(
        proposals=[dict(before=None, after=p, paper_id=p["id"]) for p in works],
        invalid=[],
        publication_errors=[],
        mixed=False,
        nominations={},
        suggestions="",
    )
    urls = [p["verification"]["source"] for p in works]
    assert len(set(urls)) == 2
    citations = [dict(paper_id=p["id"], url=url, location="Abstract") for p, url in zip(works, urls)]
    monkeypatch.setattr(review, "get_model", lambda task: object())

    def offline(*args, reader, validate, taxonomy, usage=None):
        def inspect(url):
            reader.observations.append(dict(url=url, requested_url=url))

        inspect(urls[0])
        with pytest.raises(ValueError, match="missing ID"):
            validate(review.Report(evidence=citations[:1]))
        with pytest.raises(ValueError, match="missing ID"):
            validate(review.Report(evidence=[citations[0], dict(citations[1], url=urls[0])]))
        report = review.Report(evidence=citations)
        with pytest.raises(ValueError, match="inspected"):
            validate(report)
        inspect(urls[1])
        validate(report)
        return report

    monkeypatch.setattr(review, "research", offline)
    assert len(review.assess(snap).evidence) == 2


@pytest.mark.parametrize(
    "case", ["issue", "maintenance", "update", "draft", "maintenance-draft", "duplicate"]
)
def test_only_new_ready_proposals_dispatch_review(case, catalog_data, tmp_path, monkeypatch):
    from cwm.intake import submit

    catalog, vocab = catalog_data
    paper = (
        draft_record()
        if case.endswith("draft")
        else next(p for p in catalog["papers"] if p["id"] == "worldrender")
    )
    from cwm.schema.details import REPORTED_FIELDS

    paper = copy.deepcopy(paper)
    for field in REPORTED_FIELDS:
        paper.get("technical_details", {}).pop(field, None)
    catalog = {**catalog, "papers": [p for p in catalog["papers"] if p["id"] != paper["id"]]}
    output = tmp_path / "output"
    monkeypatch.setenv("GH_TOKEN", "offline")
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    git = Mock()
    git.check_output.side_effect = [BASE, ""]
    monkeypatch.setattr(submit, "subprocess", git)
    client = Mock()
    client.repo.side_effect = lambda path: path
    client.pages.return_value = []
    pr = {"number": 17, "html_url": "https://example.org/pr/17"}
    client.get.side_effect = [
        {"object": {"sha": BASE}},
        [pr] if case == "duplicate" else [],
        *([None] if case in {"maintenance", "update", "maintenance-draft"} else []),
        {"tree": {"sha": BASE}},
    ]
    client.post.side_effect = [{"sha": HEAD}, {"sha": HEAD}, {}, pr]
    monkeypatch.setattr(submit, "GitHub", lambda *_: client)
    url, created = submit.submit_paper(
        REPOSITORY,
        paper,
        catalog,
        vocab,
        "notes",
        issue=None if case in {"maintenance", "update", "maintenance-draft"} else 3,
        before=paper if case == "update" else None,
    )
    assert url == pr["html_url"]
    assert created == (case != "duplicate")
    if created:
        action = "Update" if case == "update" else "Add"
        assert client.post.call_args.args[1]["title"] == f"{action} {paper['title']}"
        assert client.post.call_args.args[1]["draft"] == case.endswith("draft")
    else:
        client.post.assert_not_called()
    if case in {"issue", "maintenance", "update"}:
        assert output.read_text() == "pr=17\n"
    else:
        assert not output.exists()


def test_review_artifact_requires_exact_revision_and_closed_fields():
    from cwm.catalog.json_source import decode_json

    record = {"revision": {"pr_number": 1, "head_sha": HEAD, "base_sha": BASE}, "report": {}}
    result = review.ReviewArtifact.model_validate(record)
    assert result.revision.pr_number == 1
    for invalid in (
        {**record, "revision": {**record["revision"], "pr_number": True}},
        {**record, "revision": {**record["revision"], "head_sha": "invalid"}},
        {**record, "revision": {**record["revision"], "unrelated": 1}},
        {**record, "unrelated": 1},
    ):
        with pytest.raises(ValueError):
            review.ReviewArtifact.model_validate(invalid)
    with pytest.raises(ValueError, match="Duplicate JSON object key"):
        decode_json(b'{"report":{"blockers":["error"],"blockers":[]}}')
