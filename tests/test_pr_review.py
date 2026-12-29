"""Offline security and review-publisher regressions for the trusted PR flow."""

import base64
import copy
from unittest.mock import Mock

import pytest

import cwm.review.pr_context as context
import cwm.review.pr_review as review
from cwm import automation
from cwm import github as api
from cwm.catalog.coverage import transition_errors
from cwm.catalog.format_papers import format_paper
from cwm.catalog.loader import bounded_yaml
from cwm.catalog.yaml_source import MAX_FILE_BYTES, PaperDataError

BASE = "a" * 40
HEAD = "b" * 40
REPOSITORY = "owner/library"
FORK = "contributor/library"
PAPER = "fixture-auto-review"
IN_SCOPE = dict(decision="in_scope", reason="Replays actions against explicit scene state.")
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
    main = BASE

    def __init__(self, content=None):
        self.content = content if content is not None else format_paper(draft_record()).encode()
        self.sha = "9" * 40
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
        if path == self.repo("/git/ref/heads/main"):
            return {"object": {"sha": self.main}}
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
    policy = automation.settings()
    monkeypatch.setattr(
        automation,
        "settings",
        lambda: policy.model_copy(update={"review": policy.review.model_copy(update={"maintainers": []})}),
    )
    return FakeGitHub()


def test_wrong_blob_revision_is_rejected(github, monkeypatch):
    get = github.get

    def wrong_revision(path, **kwargs):
        data = get(path, **kwargs)
        if "/git/blobs/" in path:
            data["sha"] = "0" * 40
        return data

    monkeypatch.setattr(github, "get", wrong_revision)
    snap = context.snapshot(github, 7)
    assert snap.invalid and not snap.proposals


def test_fork_snapshot_only_fetches_immutable_git_objects(github):
    snap = context.snapshot(github, 7)
    assert (
        snap.head_repo == FORK
        and snap.proposals[0]["after"] == draft_record()
        and snap.proposals[0]["before"] is None
    )
    assert not snap.invalid and not snap.mixed
    assert all(
        path == github.repo("/git/ref/heads/main") or path.startswith("/repos/" + FORK + "/git/")
        for path in github.requests
    )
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
        "technical_details": {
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
        for key in ("technical_details",)
    }
    after = copy.deepcopy(before)
    after["tldr"] = "An updated factual summary."
    assert not transition_errors(before, after)
    unrelated = copy.deepcopy(before)
    unrelated["technical_details"]["models"].append({"id": "model-b", "name": "Unrelated"})
    assert len(transition_errors(before, unrelated)) == 1
    after["technical_details"]["models"][0]["name"] = "New Model"
    errors = transition_errors(before, after)
    assert len(errors) == 1
    assert all(
        "previous reviewed scope is stale after changes to technical_details.models" in error
        for error in errors
    )
    assert any(error.startswith("module_coverage.technical_details") for error in errors)
    for coverage in after["module_coverage"].values():
        coverage["status"] = "partial"
    assert not transition_errors(before, after)
    after = copy.deepcopy(before)
    after["module_coverage"]["technical_details"]["scope"].append("official_project")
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
    original = github.get
    monkeypatch.setattr(
        github,
        "get",
        lambda path, *args, **kwargs: (
            {"merge_base_commit": {"sha": "2" * 40}}
            if "/compare/" in path
            else original(path, *args, **kwargs)
        ),
    )
    monkeypatch.setattr(
        context,
        "paper_tree",
        lambda client, repo, sha: {
            "worldrender.yaml": {
                "type": "blob",
                "mode": "100644",
                "sha": "1" * 40 if sha == "2" * 40 else "3" * 40,
            }
        },
    )
    snap = context.snapshot(github, 7)
    assert any("accepted paper changed" in err for err in snap.invalid)
    assert not snap.proposals


@pytest.fixture
def approval_catalog(monkeypatch):
    monkeypatch.setattr(context, "load_catalog", lambda _: ({"papers": []}, {}))
    validate = Mock(return_value=[])
    monkeypatch.setattr(context, "validate_catalog", validate)
    return validate


def test_current_independent_approval(github, monkeypatch, capsys, approval_catalog):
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
        context="Paper review #7",
        state="success",
        description=f"Base {BASE} inputs {context.review_key(context.snapshot(github, 7, inspect=False))}",
        created_at="2026-12-22T10:00:00Z",
        creator=dict(login="github-actions[bot]"),
    )
    github.reviews = lambda _: [row]
    pages = github.pages
    link = dict(number=7, head=dict(sha=HEAD), base=dict(sha=BASE))
    run = dict(id=123, conclusion="success", pull_requests=[link])
    job = dict(name="strict", conclusion="success")

    def responses(path, params=None, **kw):
        if path.endswith(f"/{HEAD}/statuses"):
            return [check]
        if path.endswith("/check.yml/runs"):
            assert params == {"event": "pull_request", "head_sha": HEAD}
            return [run]
        if path.endswith("/runs/123/jobs"):
            return [job]
        return pages(path, **kw)

    github.pages = responses
    approval.run(repository=REPOSITORY, pr=7)
    assert "Ready to merge manually" in capsys.readouterr().out
    with monkeypatch.context() as m:
        m.setattr(github, "main", "3" * 40)
        m.setattr(context, "trusted_base_matches", lambda root, sha: sha == github.main)
        approval.run(repository=REPOSITORY, pr=7)
        assert github.main in capsys.readouterr().out
        assert not approval.automatic_ci(github, context.snapshot(github, 7, inspect=False), 123)
        m.setitem(github.pr, "body", "## Taxonomy\nNew nomination")
        with pytest.raises(api.GitHubError, match="automated paper review"):
            approval.run(repository=REPOSITORY, pr=7)
    with monkeypatch.context() as m:
        m.setattr(approval_catalog, "return_value", [Mock(file=PATH, field="id", message="duplicate")])
        with pytest.raises(api.GitHubError, match="catalog"):
            approval.run(repository=REPOSITORY, pr=7)
    for item, k, v in [
        (run, "pull_requests", []),
        (run, "conclusion", "failure"),
        (job, "conclusion", "skipped"),
        (job, "name", "draft"),
        (job, "name", "validate"),
        (link["base"], "sha", "invalid"),
        (link["head"], "sha", BASE),
        (check, "context", "cwm/research #7"),
        (row, "commit_id", BASE),
        (row, "submitted_at", check["created_at"]),
        (row, "state", "DISMISSED"),
        (check, "context", "Paper review #8"),
        (check, "state", "pending"),
        (check, "description", f"Base {HEAD}"),
        (check, "description", f"Base {BASE}"),
        (check, "creator", dict(login="owner")),
        (github.pr["user"], "login", "owner"),
    ]:
        with monkeypatch.context() as m:
            m.setitem(item, k, v)
            with pytest.raises(api.GitHubError):
                approval.run(repository=REPOSITORY, pr=7)
    github.pr["user"] = dict(login=f"{automation.settings().review.submission_app}[bot]", type="Bot", id=1)
    github.pr["head"].update(ref="paper/intake-example", repo=dict(full_name=REPOSITORY))
    check["description"] = (
        f"Base {BASE} inputs {context.review_key(context.snapshot(github, 7, inspect=False))}"
    )
    approval.run(repository=REPOSITORY, pr=7)
    github.pr["head"].update(ref="paper/issue-17", repo=dict(full_name=REPOSITORY))
    get = github.get
    github.get = lambda path, **kw: (
        dict(number=17, user=dict(login="owner", id=2, type="User"))
        if path.endswith("/issues/17")
        else get(path, **kw)
    )
    assert context.original_contributor(github, github.pr) == "owner"
    with pytest.raises(api.GitHubError):
        approval.run(repository=REPOSITORY, pr=7)


def test_submission_rejects_unexpected_app(monkeypatch):
    from cwm.errors import CwmError
    from cwm.intake import submit

    monkeypatch.setenv("CWM_APP_SLUG", "other-app")
    with pytest.raises(CwmError, match="submission_app"):
        submit.submit_paper(REPOSITORY, {}, {}, {}, "notes")


def test_maintenance_branch_requires_the_same_repository_app(github):
    bot = f"{automation.settings().review.submission_app}[bot]"
    github.pr["user"] = dict(login=bot, type="Bot", id=1)
    head = github.pr["head"]
    head.update(ref="paper/intake-worldrender-abc123456789", repo=dict(full_name=REPOSITORY))
    assert context.original_contributor(github, github.pr) == bot
    github.pr["user"]["login"] = "github-actions[bot]"
    assert context.original_contributor(github, github.pr) is None
    github.pr["user"]["login"] = bot
    head["repo"]["full_name"] = FORK
    assert context.original_contributor(github, github.pr) is None


def test_taxonomy_placements_are_paper_owned(catalog_data):
    from cwm.catalog.taxonomy import placements

    paper = next(p for p in catalog_data[0]["papers"] if p["id"] == "worldrender")
    assert any(kind == "dataset" and owner["id"] and row["node"] for kind, owner, row, _ in placements(paper))
    assert not transition_errors(paper, {**paper, "taxonomy": ["proxy-conditioned-rendering"]})


def test_optional_review_notes_from_real_node(github, monkeypatch, catalog_data):
    snap = context.snapshot(github, 7)
    work = next(p for p in catalog_data[0]["papers"] if p["id"] == "worldrender")
    snap.proposals = [dict(before=None, after=work, paper_id=work["id"])]
    assert "### Taxonomy" not in review.summary(snap, review.Report())
    tree, errors = review.parse_taxonomy(review.ROOT, catalog_data[0]["papers"])
    node = tree["reverse"]["worldrender"][0]["node"]
    snap.suggestions = node
    policy = automation.settings()
    monkeypatch.setattr(
        automation,
        "settings",
        lambda: policy.model_copy(update={"review": policy.review.model_copy(update={"enabled": True})}),
    )
    monkeypatch.setattr(review, "get_model", lambda task: object())
    url = work["verification"]["source"]

    def researched(*args, reader, validate, taxonomy, input_limit, usage=None):
        assert input_limit == policy.review.max_input_tokens
        assert "content" not in args[2]["taxonomy"][node]
        from cwm.catalog.taxonomy import taxonomy_context

        assert taxonomy_context(taxonomy, node)["node"]["content"]
        reader.inspected_urls.add(url)
        report = review.Report(
            evidence=[dict(paper_id=work["id"], url=url, location="abstract", scope=IN_SCOPE)],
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

    snap.suggestions = ""
    snap.nominations = {work["id"]: [{"node": node}]}
    snap.proposals.append(dict(before=None, after={"id": "second"}, paper_id="second"))
    notes = review.Report(
        incomplete=["Pending"],
        taxonomy=[
            dict(node=node, paper_id=paper_id, decision="suggest", reason="Consider")
            for paper_id in (work["id"], "second")
        ],
    )
    monkeypatch.setattr(review, "research", lambda *args, **kwargs: notes)
    assert [n.paper_id for n in review.assess(snap).taxonomy] == ["second"]


def test_hourly_limit_ignores_discussion_and_skipped_jobs():
    client = Mock()
    client.repo = lambda path: path
    rows = (
        [dict(display_title="Discussion", conclusion="skipped")] * 30
        + [dict(display_title="Review paper changes in PR #8", conclusion="skipped")] * 10
        + [dict(display_title="Arbitrary new title", conclusion="failure")] * 6
        + [dict(display_title="Review paper changes in PR #7", conclusion="success")] * 6
    )
    client.pages.return_value = rows
    review.check_hourly_limit(client, "2026-01-01", 12)
    assert client.pages.call_count == 1
    client.get.assert_not_called()
    rows.append(rows[-1])
    with pytest.raises(context.GitHubError, match="Hourly"):
        review.check_hourly_limit(client, "2026-01-01", 12)


@pytest.mark.parametrize("enabled", [False, True])
def test_research_and_publication(github, monkeypatch, tmp_path, enabled):
    snap = context.snapshot(github, 7)
    snap.draft = github.pr["draft"] = False
    policy = automation.settings()
    monkeypatch.setattr(
        automation,
        "settings",
        lambda: policy.model_copy(update={"review": policy.review.model_copy(update={"enabled": enabled})}),
    )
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
            lambda s, *, config=None: review.Report(
                evidence=[
                    dict(
                        paper_id=PAPER,
                        url=draft_record()["verification"]["source"],
                        location="section 1",
                        scope=IN_SCOPE,
                    )
                ]
            ),
        )
    file = tmp_path / "review.json"
    with pytest.raises(api.GitHubError, match="PR changed after CI"):
        review.start(repository=REPOSITORY, pr=7, head=BASE, ci_run=123)
    assert not github.writes
    review.start(repository=REPOSITORY, pr=7, actor="owner")
    review.assess_revision(repository=REPOSITORY, pr=7, head=HEAD, file=file)
    review.publish(repository=REPOSITORY, pr=7, head=HEAD, file=file)
    assert (tmp_path / "out").read_text().strip() == f"head={HEAD}"
    assert github.writes[0][1]["context"] == "Paper review #7"
    assert "## Automated paper review" in github.writes[1][1]["body"]
    expected_scope = "🟢 In scope" if enabled else "Scope not assessed"
    assert expected_scope in github.writes[1][1]["body"]
    assert github.writes[0][1]["state"] == "pending"
    assert github.writes[1][0].endswith("/issues/7/comments")
    assert github.writes[-1] == (
        github.repo("/statuses/" + HEAD),
        dict(
            context="Paper review #7",
            state="success" if enabled else "failure",
            description=f"Base {BASE}" + (f" inputs {context.review_key(snap)}" if enabled else ""),
        ),
    )
    snap.base_sha = "a" * 40 if BASE != "a" * 40 else "b" * 40
    with pytest.raises(api.GitHubError, match="no longer matches"):
        review.publish(repository=REPOSITORY, pr=7, head=HEAD, file=file)
    with pytest.raises(api.GitHubError, match="PR changed"):
        review.publish(repository=REPOSITORY, pr=7, head=BASE, file=file)
    assert len(github.writes) == 3


def test_pending_pr_checks_external_identity_even_when_filename_differs(github):
    from cwm.intake.submit import pending_pr

    pr = {"number": 7, "head": {"sha": HEAD, "repo": {"full_name": FORK}}}
    github.open_pulls = lambda: [pr]
    assert pending_pr(github, dict(draft_record(), id="another-title")) == pr


@pytest.mark.parametrize("missing_entry", [False, True])
def test_pending_draft_reserves_path_and_caches_files_even_when_unreadable(github, missing_entry):
    from cwm.intake.submit import pending_pr

    pr = github.pr
    github.open_pulls = lambda: [pr]
    github.pages = Mock(wraps=github.pages)
    github.content = b"id: ["
    entry = github.entries["e" * 40]
    entry[0]["size"] = len(github.content)
    if missing_entry:
        entry.clear()
    cache = {}
    assert pending_pr(github, draft_record(), cache) == pr
    assert not any("/git/" in url for url in github.requests)
    assert pending_pr(github, dict(draft_record(), id="another"), cache) is None
    assert pending_pr(github, draft_record(), cache) == pr
    github.pages.assert_called_once()


def test_review_limit_stops_before_blob_fetch(github):
    github.pr["draft"] = False
    github.files = [
        dict(github.files[0], filename=f"data/papers/p-{i}.yaml")
        for i in range(automation.settings().review.max_papers + 1)
    ]
    snap = review.current_snapshot(github, 7, HEAD)
    assert any("review limit" in error for error in snap.invalid)
    assert not any("/git/blobs/" in url for url in github.requests)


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
        mixed=False,
        nominations={},
        suggestions="",
    )
    urls = [p["verification"]["source"] for p in works]
    assert len(set(urls)) == 2
    citations = [
        dict(paper_id=p["id"], url=url, location="Abstract", scope=IN_SCOPE) for p, url in zip(works, urls)
    ]
    monkeypatch.setattr(review, "get_model", lambda task: object())

    def offline(*args, reader, validate, taxonomy, input_limit, usage=None):
        def inspect(url):
            reader.inspected_urls.add(url)

        inspect(urls[0])
        with pytest.raises(ValueError, match="missing ID"):
            validate(review.Report(evidence=citations[:1]))
        with pytest.raises(ValueError, match="primary source"):
            validate(review.Report(evidence=[citations[0], dict(citations[1], url=urls[0])]))
        report = review.Report(evidence=citations)
        with pytest.raises(ValueError, match="inspected"):
            validate(report)
        inspect(urls[1])
        with pytest.raises(ValueError, match="scope decision"):
            validate(review.Report(evidence=[citations[0], dict(citations[1], scope=None)]))
        with pytest.raises(ValueError, match="exactly one"):
            validate(review.Report(evidence=citations + citations[:1]))
        validate(report)
        return report

    monkeypatch.setattr(review, "research", offline)
    assert len(review.assess(snap).evidence) == 2


@pytest.mark.parametrize(
    "case", ["issue", "maintenance", "update", "draft", "maintenance-draft", "duplicate"]
)
def test_automated_pr_draft_and_duplicate_handling(case, catalog_data, tmp_path, monkeypatch):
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
    monkeypatch.setenv("GITHUB_TOKEN", "offline")
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.setenv("CWM_APP_SLUG", automation.settings().review.submission_app)
    monkeypatch.setattr(submit, "git_head", lambda root: BASE)
    monkeypatch.setattr(submit, "git_dirty", lambda root: False)
    client = Mock()
    client.repo.side_effect = lambda path: path
    client.open_pulls.return_value = []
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
        prefix = {
            "issue": "bot(intake): add",
            "draft": "bot(intake): add",
            "maintenance": "bot(discovery): add",
            "maintenance-draft": "bot(discovery): add",
            "update": "bot(maintenance): update",
        }[case]
        expected = f"{prefix} {paper['title']}"
        assert client.post.call_args_list[1].args[1]["message"] == expected
        assert client.post.call_args.args[1]["title"] == expected
        assert client.post.call_args.args[1]["draft"] == case.endswith("draft")
    else:
        client.post.assert_not_called()
    # CI owns review triggering. The submitter never overwrites a single PR output.
    assert not output.exists()


def test_review_artifact_requires_exact_revision_and_closed_fields():
    from cwm.catalog.json_source import decode_json

    record = {
        "inputs": "f" * 64,
        "revision": {"pr_number": 1, "head_sha": HEAD, "base_sha": BASE},
        "report": {},
    }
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


def test_live_main_supersedes_cached_pr_base(github, monkeypatch):
    github.pr["base"]["sha"] = "1" * 40
    snap = context.snapshot(github, 7)
    assert snap.base_sha == BASE and context.same_revision(github, snap)
    github.main = "2" * 40
    assert not context.same_revision(github, snap)
    with pytest.raises(api.GitHubError, match="Trusted checkout"):
        context.snapshot(github, 7, inspect=False)
    monkeypatch.setattr(context, "trusted_base_matches", lambda root, sha: sha == github.main)
    assert context.snapshot(github, 7, inspect=False).base_sha == github.main


@pytest.mark.parametrize(
    "decision,label,verdict",
    [
        ("in_scope", "In scope", "passed"),
        ("out_of_scope", "Out of scope", "changes"),
        ("uncertain", "Scope uncertain", "incomplete"),
        (None, "Scope not assessed", "incomplete"),
    ],
)
def test_scope_visible_before_fact_checks(decision, label, verdict):
    from types import SimpleNamespace

    snap = SimpleNamespace(
        head_sha=HEAD,
        base_sha=BASE,
        invalid=[],
        proposals=[dict(paper_id=key, before=None, after={}) for key in ("first", "second")],
    )
    evidence = [
        dict(paper_id="first", url="https://example.org/a", location="Methods", scope=IN_SCOPE),
        dict(
            paper_id="second",
            url="https://example.org/b",
            location="Section 3",
            scope=dict(decision=decision, reason="Check @team\n## Heading") if decision else None,
        ),
    ]
    report = review.Report(evidence=evidence)
    text = review.summary(snap, report)
    assert report.verdict == verdict
    assert text.index("Collection scope") < text.index(label) < text.index("P0 ")
    assert "first" in text and "second" in text and "🟢 In scope" in text
    assert ("P0 1" in text) == (decision == "out_of_scope")
    if decision:
        assert text.count("Check ＠team") == 1
        assert "evidence 2" in text and "Section 3" in text and "@team" not in text
    assert "Scope not assessed" in review.summary(snap, review.Report(incomplete=["Timeout"]))


def test_feedback_closes_required_edits_and_limits_optional_work(github):
    snap = context.snapshot(github, 7)
    evidence = [
        dict(paper_id="worldbind", url="https://worldbind.github.io/", location="Method", scope=IN_SCOPE)
    ]
    first = review.Report(blockers=["Remove unsupported Blender engine attribution"], evidence=evidence)
    previous = review.summary(snap, first)
    assert "Changes required" in previous and "P1 1" in previous
    followup = review.summary(
        snap, review.Report(evidence=evidence), previous.replace("Changes required", "New wording")
    )
    assert "Resolved" in followup and "No required edits" in followup and "Blender" not in followup
    optional = review.Report(
        evidence=[
            dict(
                paper_id="holodeck",
                url="https://arxiv.org/html/2312.09067",
                location="Table 2",
                scope=IN_SCOPE,
            )
        ],
        corrections=["Clarify the Random baseline"],
    )
    assert optional.verdict == "passed"
    assert "Review passed" in review.summary(snap, optional)
    assert "P2 1" in review.summary(snap, optional)
    with pytest.raises(ValueError):
        review.Report(corrections=["optional"] * 4)
    assert review.Report(critical=["Duplicate"], evidence=evidence).verdict == "changes"
    assert review.Report(incomplete=["Missing full text"], evidence=evidence).verdict == "incomplete"
    assert review.Report().verdict == "incomplete"


def test_duplicate_ci_skips_existing_status_but_maintainer_can_retry(github, monkeypatch, tmp_path):
    github.pr["draft"] = False
    snap = context.snapshot(github, 7, inspect=False)
    monkeypatch.setenv("GITHUB_TOKEN", "offline")
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "result"))
    monkeypatch.setattr(review, "GitHub", lambda *_: github)
    monkeypatch.setattr(review, "snapshot", lambda *a, **kw: snap)
    passed = dict(
        context="Paper review #7",
        creator=dict(login="github-actions[bot]"),
        state="success",
        description=f"Base {BASE}",
    )
    rows = [passed]
    github.pages = lambda *_: rows
    github.post = Mock()
    monkeypatch.setattr(review, "automatic_ci", lambda *_: True)
    rows.insert(0, dict(passed, description=f"Base {'3' * 40} inputs {context.review_key(snap)}"))
    review.start(repository=REPOSITORY, pr=7, head=HEAD, ci_run=123)
    for state in ("success", "pending", "failure"):
        description = f"Base {BASE}" + (f" inputs {context.review_key(snap)}" if state == "success" else "")
        rows.insert(0, dict(passed, state=state, description=description))
        review.start(repository=REPOSITORY, pr=7, head=HEAD, ci_run=123)
    with pytest.raises(api.GitHubError, match="Maintainer required"):
        review.start(repository=REPOSITORY, pr=7, head=HEAD)
    github.post.assert_not_called()
    review.start(repository=REPOSITORY, pr=7, actor="owner")
    github.post.assert_called_once()


def test_open_pull_pagination_streams_past_one_thousand():
    client = api.GitHub(REPOSITORY, "offline")
    client.get = Mock(side_effect=[list(range(100)) for _ in range(10)] + [[1001]])
    assert list(client.open_pulls())[-1] == 1001
    assert client.get.call_args.args[1] == {"page": 11, "per_page": 100, "base": "main", "state": "open"}


def test_unknown_review_command_never_writes(github, monkeypatch):
    monkeypatch.setattr(review, "GitHub", lambda *_: github)
    from cwm.cli import app

    with pytest.raises(SystemExit):
        app(["internal", "pr-review", "publsh", "--repository", REPOSITORY, "--pr", "7"])
    assert not github.requests and not github.writes


def test_fork_ci_requires_exact_run_and_authorized_second_attempt(github, monkeypatch):
    from cwm.review.approval import automatic_ci, strict_ci_passed

    github.pr["draft"] = False
    snap = context.snapshot(github, 7, inspect=False)
    run = dict(
        id=42,
        head_repository={"full_name": FORK},
        head_sha=HEAD,
        head_branch=snap.head_ref,
        display_title=f"PR #7 base {BASE}",
        pull_requests=[],
        run_attempt=1,
        conclusion="success",
        triggering_actor={"login": "maintainer"},
    )
    runs = [run]
    job = {"name": "strict", "conclusion": "success"}
    github.pages = lambda path, *a, **kw: runs if path.endswith("/runs") else [job]
    assert automatic_ci(github, snap, 42)
    assert not automatic_ci(github, snap, 43)
    with monkeypatch.context() as m:
        m.setattr(snap, "base_sha", "3" * 40)
        assert strict_ci_passed(github, snap)
        assert not automatic_ci(github, snap, 42)
        for title in (f"PR #8 base {BASE}", "PR #7 base invalid", f"PR #7 base {BASE} extra"):
            m.setitem(run, "display_title", title)
            assert not strict_ci_passed(github, snap)
    runs.insert(0, dict(run, id=43, conclusion="failure"))
    assert not automatic_ci(github, snap, 42)
    runs.pop(0)
    first = {"conclusion": "action_required"}
    get = github.get
    github.get = lambda path, **kw: first if path.endswith("/42/attempts/1") else get(path, **kw)
    run["run_attempt"] = 2
    assert automatic_ci(github, snap, 42)
    for row, field, value in [
        (first, "conclusion", "failure"),
        (job, "name", "draft"),
        (job, "conclusion", "skipped"),
        (run, "run_attempt", 3),
        (run, "triggering_actor", {"login": "contributor"}),
        (run, "head_repository", {"full_name": REPOSITORY}),
        (run, "head_sha", BASE),
        (run, "head_branch", "other"),
        (run, "display_title", f"PR #8 base {BASE}"),
        (run, "display_title", f"PR #7 base {HEAD}"),
        (run, "pull_requests", [dict(number=8)]),
    ]:
        with monkeypatch.context() as m:
            m.setitem(row, field, value)
            assert not automatic_ci(github, snap, 42)
    snap.mixed = True
    assert not automatic_ci(github, snap, 42)


def test_reuse_requires_unchanged_inputs_and_fresh_catalog(github, monkeypatch, tmp_path):
    import subprocess

    github.pr["draft"] = False
    snap = context.snapshot(github, 7, inspect=False)
    monkeypatch.setattr(context, "ROOT", tmp_path)

    def git(*args):
        subprocess.run(
            ["git", "-c", "user.name=Tester", "-c", "user.email=test@example.org", *args],
            cwd=tmp_path,
            check=True,
            capture_output=True,
        )

    git("init")

    def commit(path, value):
        file = tmp_path / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(value)
        git("add", path)
        git("commit", "-m", "test")

    commit("data/taxonomy/topic.yaml", "original")
    key = context.review_key(snap)
    old_head, old_base = "1" * 40, "2" * 40
    prior = dict(
        context="Paper review #7",
        creator={"login": "github-actions[bot]"},
        state="success",
        description=f"Base {old_base} inputs {key}",
    )
    previous = copy.deepcopy(snap)
    previous.head_sha, previous.base_sha = old_head, old_base
    report = review.Report(
        evidence=[
            dict(paper_id=PAPER, url="https://arxiv.org/abs/2610.99999", location="abstract", scope=IN_SCOPE)
        ]
    )
    comment = dict(user=prior["creator"], body=review.summary(previous, report))
    github.comments = lambda _: [comment]
    github.post = Mock()
    github.pages = lambda path: [prior] if path.endswith(f"/{old_head}/statuses") else []
    checked = copy.deepcopy(snap)
    monkeypatch.setattr(review, "current_snapshot", lambda *_: checked)
    commit("src/cwm/review/approval.py", "approval only")
    assert context.review_key(snap) == key
    commit("src/cwm/agents/scope.md", "changed scope")
    assert context.review_key(snap) != key
    git("revert", "--no-edit", "HEAD")
    commit("data/papers/unrelated.yaml", "new paper")
    assert context.review_key(snap) == key
    assert review.reuse_research(github, snap)
    github.post.assert_called_once_with(
        github.repo(f"/statuses/{HEAD}"),
        dict(context="Paper review #7", state="success", description=f"Base {BASE} inputs {key}"),
    )
    github.post.reset_mock()
    with monkeypatch.context() as m:
        m.setattr(checked, "invalid", ["duplicate DOI"])
        assert not review.reuse_research(github, snap)
    for field, value in [
        ("suggestions", "different"),
        ("paper_blobs", [(PATH, BASE, "added")]),
        ("contributor", "other"),
        ("mixed", True),
    ]:
        with monkeypatch.context() as m:
            m.setattr(snap, field, value)
            assert not review.reuse_research(github, snap)
    for field, value in [
        ("state", "failure"),
        ("creator", {"login": "other"}),
        ("description", f"Base {old_base}"),
    ]:
        with monkeypatch.context() as m:
            m.setitem(prior, field, value)
            assert not review.reuse_research(github, snap)
    commit(PATH, "new base version")
    assert not review.reuse_research(github, snap)
    git("revert", "--no-edit", "HEAD")
    assert context.review_key(snap) == key
    commit("data/taxonomy/topic.yaml", "changed policy")
    assert not review.reuse_research(github, snap)
    github.post.assert_not_called()


def test_review_queue_is_read_only(github, monkeypatch, capsys, approval_catalog):
    import json

    from cwm.review import approval

    github.pr["draft"] = False
    github.open_pulls = lambda: [github.pr]
    github.reviews = lambda _: []
    monkeypatch.setattr(approval, "GitHub", lambda _: github)
    monkeypatch.setattr(approval, "strict_ci_passed", lambda *_: True)
    status = {"state": "success", "created_at": "2026-12-22T10:00:00Z"}
    monkeypatch.setattr(approval, "revision_status", lambda *_: status)

    def row():
        approval.review_queue(repository=REPOSITORY)
        return json.loads(capsys.readouterr().out)[0]

    assert row()["state"] == "awaiting-approval"
    assert row()["head"] == HEAD
    approval_catalog.assert_called()
    github.reviews = lambda _: [dict(user={"login": "owner", "type": "User"}, state="CHANGES_REQUESTED")]
    assert row()["state"] == "changes-requested"
    status["state"] = "failure"
    assert row()["state"] == "check-review"
    monkeypatch.setattr(approval, "strict_ci_passed", lambda *_: False)
    assert row()["state"] == "check-ci"
    github.pr["draft"] = True
    assert row()["state"] == "draft"


@pytest.mark.parametrize("trigger", ["tools", "tokens", "requests", "deadline", "parallel", "timeout"])
def test_review_budget_and_cached_prefix(monkeypatch, trigger):
    import json
    from types import SimpleNamespace

    import httpx
    import openai
    from pydantic_ai import RunUsage

    monkeypatch.setattr(review, "parse_taxonomy", lambda root: ({}, []))
    snap = SimpleNamespace(
        proposals=[dict(before=None, after=draft_record(), paper_id=PAPER)],
        invalid=[],
        mixed=False,
        nominations={},
        suggestions="",
    )
    config = automation.settings().review
    requests = []
    usage = RunUsage()
    if trigger in ("tools", "parallel"):
        usage.tool_calls = config.max_tool_calls - 7
    elif trigger == "tokens":
        usage.input_tokens = int(config.max_input_tokens * 0.7) - 1
    elif trigger == "requests":
        usage.requests = 11  # One tool round, one report and three validation retries.
    elif trigger in ("deadline", "timeout"):
        config = config.model_copy(update={"timeout_seconds": 30 if trigger == "deadline" else 0})

    valid_at = 5 if trigger == "requests" else 3

    def respond(request):
        requests.append(json.loads(request.content))
        n = len(requests)
        if n == 1 and trigger != "deadline":
            name, args = "read_taxonomy", {"node_id": "unknown"}
        else:
            name = "final_result"
            args = (
                {"incomplete": [f"{PAPER} lacks evidence"]} if n == valid_at or trigger == "deadline" else {}
            )
        output = [
            dict(
                type="function_call",
                id=f"fc_{n}_{i}",
                call_id=f"call_{n}_{i}",
                name=name,
                arguments=json.dumps(args),
                status="completed",
            )
            for i in range(8 if trigger == "parallel" else 1)
        ]
        return httpx.Response(
            200,
            json=dict(
                id=f"resp_{n}",
                created_at=1,
                model=requests[-1]["model"],
                object="response",
                status="completed",
                output=output,
                usage=dict(input_tokens=20, output_tokens=10, total_tokens=30),
            ),
        )

    client = openai.AsyncOpenAI(
        api_key="offline", http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond))
    )
    monkeypatch.setattr(openai, "AsyncOpenAI", lambda **kwargs: client)
    monkeypatch.setenv("LLM_API_KEY", "offline")
    report = review.assess(snap, usage=usage, config=config)
    assert report.verdict == "incomplete"
    if trigger == "parallel":
        assert len(requests) == 1 and "tool calls" in report.incomplete[0]
        return
    if trigger == "timeout":
        assert not requests and "timed out" in report.incomplete[0]
        return
    if trigger != "deadline":
        assert len(requests) == valid_at
        assert requests[0]["max_output_tokens"] == 4000
        assert requests[0]["tool_choice"] == "required"
        assert "incomplete" in str(requests[2]["input"][-1])
    for previous, current in zip(requests, requests[1:]):
        assert current["instructions"] == previous["instructions"]
        assert current["tools"] == previous["tools"]
        assert current["input"][: len(previous["input"])] == previous["input"]
    for request in requests[0 if trigger == "deadline" else 1 :]:
        assert request["tool_choice"] == {"type": "function", "name": "final_result"}
        assert request["max_output_tokens"] == 8000
