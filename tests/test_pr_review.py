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
from cwm.catalog.format_papers import format_paper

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
        b"a: " + b"x" * (context.MAX_FILE_BYTES + 1),
    ],
)
def test_bounded_yaml_rejects_abnormal_input(content):
    with pytest.raises(context.ReviewError):
        context.bounded_yaml(content)


def test_symlink_and_mixed_PR(github):
    github.entries["e" * 40][0]["mode"] = "120000"
    snap = context.snapshot(github, 7)
    assert snap.invalid and not any("/git/blobs/" in request for request in github.requests)
    github.entries["e" * 40][0]["mode"] = "100644"
    github.files.append({"filename": "src/cwm/proposed.py", "status": "modified", "sha": "f" * 40})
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
    before["models"] = [{"id": "model-a", "role": "world_model", "name": "Old Model"}]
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
    after["summary"] = "An updated factual summary."
    assert not context.transition_errors(before, after)
    after["models"][0]["name"] = "New Model"
    errors = context.transition_errors(before, after)
    assert len(errors) == 2
    assert all("previous reviewed scope is stale after changes to models" in error for error in errors)
    assert any(error.startswith("module_coverage.models") for error in errors)
    assert any(error.startswith("module_coverage.training") for error in errors)
    for coverage in after["module_coverage"].values():
        coverage["status"] = "partial"
    assert not context.transition_errors(before, after)
    after = copy.deepcopy(before)
    after["module_coverage"]["models"]["scope"].append("official_project")
    assert not context.transition_errors(before, after)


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
    from cwm.review.gate import decision

    snap = context.snapshot(github, 7)
    snap.publication_errors = []
    snap.draft = False
    row = {
        "user": {"login": "owner", "type": "User"},
        "state": "APPROVED",
        "commit_id": HEAD,
        "submitted_at": "2026-12-22T10:00:01Z",
    }
    check = {"status": "completed", "conclusion": "success", "completed_at": "2026-12-22T10:00:00Z"}
    github.research_check = lambda _: check
    github.reviews = lambda _: [row]
    monkeypatch.setitem(automation.settings()["review"], "enabled", False)
    assert decision(github, snap)[0] == "failure"
    monkeypatch.setitem(automation.settings()["review"], "enabled", True)
    assert decision(github, snap)[0] == "success"
    for k, v in [("commit_id", BASE), ("submitted_at", check["completed_at"]), ("state", "DISMISSED")]:
        with monkeypatch.context() as m:
            m.setitem(row, k, v)
            assert decision(github, snap)[0] == "pending"
    snap.contributor = "owner"
    assert decision(github, snap)[0] == "pending"
    check["conclusion"] = "failure"
    assert decision(github, snap)[0] == "failure"


def test_check_bound_to_app_head_base_and_pr(github, monkeypatch):
    snap = context.snapshot(github, 7)
    monkeypatch.setenv("CWM_APP_ID", "53")
    check = dict(app={"id": 53}, head_sha=HEAD, external_id=f"7:{BASE}")
    github.get = lambda *args: {"check_runs": [check]}
    assert api.GitHub.research_check(github, snap) == check
    for k, v in [
        ("head_sha", BASE),
        ("app", {"id": 42}),
        ("external_id", f"8:{BASE}"),
        ("external_id", f"7:{HEAD}"),
    ]:
        with monkeypatch.context() as m:
            m.setitem(check, k, v)
            assert api.GitHub.research_check(github, snap) is None


def test_taxonomy_append_only():
    old = b"nodes: [{id: render}]"
    new = b"nodes: [{id: render, members: [{paper: worldrender, reason: Proxy}]}]"
    assert context.member_additions(old, new, {"worldrender"}) == [("worldrender", "render", "Proxy")]
    for bad in [new.replace(b"worldrender", b"other"), new.replace(b"id: render", b"id: different")]:
        with pytest.raises(ValueError):
            context.member_additions(old, bad, {"worldrender"})


def test_optional_review_notes_from_real_node(github, monkeypatch, catalog_data):
    snap = context.snapshot(github, 7)
    snap.publication_errors = []
    work = next(p for p in catalog_data[0]["papers"] if p["id"] == "worldrender")
    snap.proposals = [dict(before=None, after=work, paper_id=work["id"])]
    assert "### Taxonomy" not in review.summary(snap, review.Report())
    tree, errors = review.parse_curation(review.ROOT)
    node = tree["reverse"]["worldrender"][0]["node"]
    snap.suggestions = node
    monkeypatch.setitem(review.automation.settings()["review"], "enabled", True)
    monkeypatch.setattr(review, "get_model", lambda task: object())
    url = work["verification"]["source"]

    def researched(*args, reader, validate):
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
    with pytest.raises(context.ReviewError, match="Hourly"):
        review.check_hourly_limit(client, "2026-01-01")


@pytest.mark.parametrize("enabled", [False, True])
def test_check_to_approval_and_auto_merge(github, monkeypatch, tmp_path, enabled):
    from cwm.review import gate

    snap = context.snapshot(github, 7)
    snap.publication_errors = []
    snap.draft = False
    github.pr.update(draft=False, node_id="pr7")
    monkeypatch.setitem(automation.settings()["review"], "enabled", enabled)
    for key, value in dict(
        GITHUB_TOKEN="offline",
        CWM_APP_BOT_ID="82",
        CWM_AUTO_MERGE="true",
        GITHUB_OUTPUT=str(tmp_path / "out"),
    ).items():
        monkeypatch.setenv(key, value)
    for module in (review, gate):
        monkeypatch.setattr(module, "GitHub", lambda *_: github)
        monkeypatch.setattr(module, "snapshot", lambda *a, **kw: snap)
    monkeypatch.setattr(gate, "trusted_base_matches", lambda root, sha: sha == BASE)
    check = dict(id=1, status="in_progress")
    github.comments = lambda _: []
    github.research_check = lambda _: check
    github.reviews = lambda _: github.rows
    original = github.get

    def get(path, *args, **kw):
        if path.endswith("/runs"):
            return {"workflow_runs": []}
        if path.endswith("/branches/main"):
            return {"protected": True}
        return original(path, *args, **kw)

    github.get = get
    github.pages = lambda *args, **kw: []
    github.repository_info = lambda: dict(owner=dict(type="User", login="owner"), allow_auto_merge=True)

    def post(path, data):
        github.writes.append((path, data))
        if path == "/graphql":
            return {"data": {"enablePullRequestAutoMerge": {"clientMutationId": None}}}
        return check

    github.post = post
    github.patch = lambda path, data: check.update(data, completed_at="2026-01-01T01:01:01Z")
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
    for step in ["start", "review", "publish"]:
        review.run(step, REPOSITORY, 7, file, 1, None)
    assert check["conclusion"] == ("success" if enabled else "failure")
    gate.run(repository=REPOSITORY, locator="PR 7")
    assert github.writes[-1][1]["state"] == ("pending" if enabled else "failure")
    github.rows.append(
        dict(
            user=dict(type="User", login="owner"),
            state="APPROVED",
            commit_id=HEAD,
            submitted_at="2026-01-01T01:01:02Z",
        )
    )
    gate.run(repository=REPOSITORY, locator="PR 7")
    merges = [data["variables"]["input"] for path, data in github.writes if path == "/graphql"]
    assert merges == (
        [dict(pullRequestId="pr7", expectedHeadOid=HEAD, mergeMethod="SQUASH")] if enabled else []
    )
    assert github.writes[-1][1]["state"] == ("success" if enabled else "failure")


def test_pending_pr_checks_external_identity_even_when_filename_differs(github):
    from cwm.intake.submit import pending_pr

    pr = {"number": 7, "head": {"sha": HEAD}}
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

    def offline(*args, reader, validate):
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
