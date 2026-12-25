import io
import json
from datetime import UTC, datetime
from unittest.mock import Mock

from cwm.publishing import metrics, stars


def collect(catalog, tmp_path):
    path = tmp_path / "metrics.json"
    path.write_text('{"github":{},"hf":{}}')
    metrics.refresh(catalog["papers"], "test", path)
    return metrics.project(catalog, metrics.load(path))


def reply(data, status=200):
    result = io.BytesIO(data)
    result.headers = {}
    result.status = status
    return result


def test_batch_request_deduplicates_and_preserves_unknown(monkeypatch, tmp_path):
    papers = [
        {
            "id": "a",
            "resources": [
                {"url": "https://github.com/Owner/Repo/tree/main"},
                {"url": "https://github.com/owner/repo"},
            ],
        },
        {"id": "b", "resources": [{"url": "https://github.com/owner/other"}]},
        {"id": "c", "resources": [{"url": "https://example.org/code"}]},
        {"id": "d", "resources": [{"url": "https://github.com/owner/secret"}]},
    ]
    response = {
        "data": {
            "r0": None,
            "r1": {
                "nameWithOwner": "Owner/Repo",
                "databaseId": 15,
                "createdAt": "2024-02-01T01:00:00Z",
                "url": "https://github.com/Owner/Repo",
                "stargazerCount": 0,
                "isPrivate": False,
            },
            "r2": {
                "nameWithOwner": "owner/secret",
                "url": "https://github.com/owner/secret",
                "stargazerCount": 10,
                "isPrivate": True,
            },
        }
    }
    opener = Mock(return_value=reply(json.dumps(response).encode()))
    monkeypatch.setattr(stars.urllib3.PoolManager, "request", opener)
    catalog = {"papers": papers}
    enriched = collect(catalog, tmp_path)
    assert opener.call_count == 1
    assert not opener.call_args.kwargs["redirect"]
    query = opener.call_args.kwargs["json"]["query"]
    assert query.count("repository(") == 3
    assert "createdAt" in query
    saved = metrics.load(tmp_path / "metrics.json").github["Owner/Repo"]
    assert saved.created_at == datetime(2024, 2, 1, 1, tzinfo=UTC)
    row = enriched["papers"][0]["github_stars"][0]
    assert row == {
        "repository": "Owner/Repo",
        "url": "https://github.com/Owner/Repo",
        "stars": 0,
        "source": stars.GITHUB_API,
        "checked_at": row["checked_at"],
        "role": "unknown",
    }
    assert datetime.fromisoformat(row["checked_at"]) <= datetime.now(UTC)
    assert enriched["papers"][0]["github_star_basis"] == "associated"
    assert "github_stars" not in enriched["papers"][1]
    assert "github_stars" not in enriched["papers"][2]
    assert "github_stars" not in enriched["papers"][3]
    assert "github_stars" not in papers[0]


def test_missing_token_never_requests(monkeypatch):
    opener = Mock()
    monkeypatch.setattr(stars.urllib3.PoolManager, "request", opener)
    assert not stars.fetch_stars([{"resources": [{"url": "https://github.com/owner/repo"}]}], None)
    opener.assert_not_called()


def test_repository_roles_and_hf_identity(monkeypatch, tmp_path):
    catalog = {
        "papers": [
            {
                "id": "a",
                "publications": [{"type": "preprint", "arxiv": "2510.02387"}],
                "resources": [
                    {"kind": "code", "url": "https://github.com/org/code", "role": "official"},
                    {"kind": "code", "url": "https://github.com/third-party/repo", "role": "third_party"},
                    {"kind": "data", "url": "https://github.com/org/data", "role": "official"},
                    {"kind": "hf_paper", "url": stars.HF_PAPERS + "2510.02387"},
                ],
            },
            {"id": "b", "publications": [{"type": "preprint", "arxiv": "2510.02388"}], "resources": []},
        ]
    }
    assert stars.repository_roles(catalog["papers"][0]) == {
        ("org", "code"): "official",
        ("third-party", "repo"): "third_party",
        ("org", "data"): "unknown",
    }
    monkeypatch.setattr(stars, "fetch_stars", Mock(return_value={}))

    def open_response(url, **kwargs):
        aid = url.rsplit("/", 1)[1]
        if aid == "2510.02388":
            return reply(b"", 404)
        return reply(json.dumps({"id": "2510.02387", "upvotes": 0, "rank": 1}).encode())

    opener = Mock(side_effect=open_response)
    monkeypatch.setattr(stars, "public_response", opener)
    result = collect(catalog, tmp_path)["papers"]
    assert result[0]["github_star_basis"] == "official"
    assert result[0]["hf_upvotes"]["upvotes"] == 0
    assert "rank" not in result[0]["hf_upvotes"]
    assert "hf_upvotes" not in result[1]
    assert opener.call_count == 2
    opener.side_effect = lambda *args, **kwargs: reply(
        json.dumps({"id": "2510.02389", "upvotes": 9}).encode()
    )
    assert not stars.fetch_upvotes(catalog["papers"])


def test_metrics_fallback_and_private_invalidation(tmp_path, monkeypatch):
    paper = {
        "id": "a",
        "publications": [{"type": "preprint", "arxiv": "2510.02387"}],
        "resources": [
            {"kind": "code", "url": "https://github.com/org/code", "role": "official"},
            {"kind": "hf_paper", "url": stars.HF_PAPERS + "2510.02387"},
        ],
    }
    catalog = {"papers": [paper]}
    stamp = "2025-01-03T00:00:00+00:00"
    path = tmp_path / "metrics.json"
    github = {
        "repository": "org/code",
        "url": "https://github.com/org/code",
        "stars": 21,
        "source": stars.GITHUB_API,
        "checked_at": stamp,
    }
    hf = {
        "arxiv": paper["publications"][0]["arxiv"],
        "upvotes": 11,
        "url": stars.HF_PAPERS + paper["publications"][0]["arxiv"],
        "source": stars.HF_API + paper["publications"][0]["arxiv"],
        "checked_at": stamp,
    }
    import pytest

    path.write_text(
        json.dumps(
            {
                "github": {"org/code": {"changes": [["2025-01-03", 21]], "checked_at": stamp}},
                "hf": {"2510.02387": {"changes": [["2025-01-03", 11]], "checked_at": stamp}},
            }
        )
    )
    opener = Mock(side_effect=lambda *a, **kw: reply(b"", 429))
    monkeypatch.setattr(stars.urllib3.PoolManager, "request", opener)
    monkeypatch.setattr(stars, "public_response", opener)
    with pytest.raises(ValueError, match="No successful"):
        metrics.refresh(catalog["papers"], "test", path)
    result = metrics.project(catalog, metrics.load(path))["papers"][0]
    assert result["github_stars"][0] == {**github, "role": "official"}
    assert result["hf_upvotes"] == hf
    monkeypatch.setattr(stars, "fetch_stars", Mock(return_value={("org", "code"): None}))
    metrics.refresh(catalog["papers"], "test", path)
    result = metrics.project(catalog, metrics.load(path))["papers"][0]
    assert "github_stars" not in result
    assert result["github_star_basis"] == "official"
    assert not metrics.load(path).github


def test_malformed_metrics_and_api_results(tmp_path, monkeypatch):
    import pytest

    path = tmp_path / "metrics.json"
    for key, count in [("owner/repo", True), ("owner/repo", -1), ("bad?", 1)]:
        path.write_text(
            json.dumps(
                {
                    "github": {
                        key: {"changes": [["2025-01-01", count]], "checked_at": "2025-01-01T00:00:00Z"}
                    },
                    "hf": {},
                }
            )
        )
        with pytest.raises(ValueError):
            metrics.load(path)
    opener = Mock(
        return_value=reply(
            json.dumps(
                {
                    "data": {
                        "r0": {
                            "nameWithOwner": "wrong/identity",
                            "url": "https://github.com/wrong/identity",
                            "stargazerCount": 17,
                            "isPrivate": False,
                        }
                    }
                }
            ).encode()
        )
    )
    monkeypatch.setattr(stars.urllib3.PoolManager, "request", opener)
    assert not stars.fetch_stars([{"resources": [{"url": "https://github.com/owner/repo"}]}], "token")


def test_hf_throttle_and_unavailable_service_stop_bounded_refresh(monkeypatch):
    papers = [
        {"publications": [{"type": "preprint", "arxiv": f"2510.{i:05d}"}], "resources": []} for i in range(30)
    ]
    for error in (lambda *a, **kw: reply(b"", 429), TimeoutError()):
        opener = Mock(side_effect=error)
        monkeypatch.setattr(stars, "public_response", opener)
        assert not stars.fetch_upvotes(papers)
        assert 0 < opener.call_count <= 4


def test_history_tracks_real_observations_only(tmp_path, monkeypatch):
    import pytest

    path = tmp_path / "metrics.json"
    path.write_text('{"github":{},"hf":{}}')
    catalog = {
        "papers": [
            {
                "id": "example",
                "resources": [{"kind": "code", "role": "official", "url": "https://github.com/org/code"}],
            }
        ]
    }

    def refresh(day, count):
        row = {
            "repository": "org/code",
            "url": "https://github.com/org/code",
            "checked_at": f"2025-01-{day:02}T00:00:00+00:00",
            "source": stars.GITHUB_API,
            "stars": count,
        }
        monkeypatch.setattr(
            stars, "fetch_stars", lambda *_: {("org", "code"): row} if count is not None else {}
        )
        metrics.refresh(catalog["papers"], "test", path)
        return metrics.project(catalog, metrics.load(path))

    refresh(1, 10)
    refresh(2, 15)
    refresh(2, 10)
    assert refresh(3, 10)["metrics_history"]["last"] == "2025-01-03"
    before = path.read_bytes()
    with pytest.raises(ValueError):
        refresh(4, None)
    fallback = metrics.project(catalog, metrics.load(path))
    assert path.read_bytes() == before
    assert fallback["papers"][0]["github_stars"][0]["stars"] == 10
    history = refresh(5, 18)["metrics_history"]["papers"]["example"]["stars"]
    assert history["changes"] == [
        ("2025-01-01", 10),
        ("2025-01-05", 18),
    ]
    assert history["observed_days"] == [
        "2025-01-01",
        "2025-01-02",
        "2025-01-03",
        "2025-01-05",
    ]
    path.write_text("corrupt")
    with pytest.raises(ValueError):
        refresh(6, 20)
    assert path.read_text() == "corrupt"


def test_metrics_reject_duplicate_repositories_at_both_boundaries(tmp_path):
    import pytest

    series = {"checked_at": "2025-01-01T00:00:00Z", "changes": [["2025-01-01", 5]]}
    data = {"github": {"owner/repo": series, "Owner/Repo": series}, "hf": {}}
    with pytest.raises(ValueError, match="Duplicate GitHub repository"):
        metrics.Metrics.model_validate_json(json.dumps(data))
    path = tmp_path / "metrics.json"
    payload = json.dumps(series)
    path.write_text('{"github":{"owner/repo":' + payload + ',"owner/repo":' + payload + '},"hf":{}}')
    with pytest.raises(ValueError, match="Duplicate JSON object key"):
        metrics.load(path)


def test_estimate_is_separate_and_repository_identity_change_discards_old_history(tmp_path, monkeypatch):
    path = tmp_path / "metrics.json"
    seed = {
        "checked_at": "2025-01-07T12:00:00Z",
        "changes": [["2025-01-04", 10], ["2025-01-07", 18]],
        "observed_days": ["2025-01-04", "2025-01-07"],
        "repository_id": 15,
        "estimate": {
            "method": "github_surviving_stars",
            "repository_id": 15,
            "created_at": "2024-12-01T00:00:00Z",
            "as_of": "2025-01-07T12:00:00Z",
            "daily": [["2025-01-05", 12], ["2025-01-06", 13], ["2025-01-07", 18]],
        },
    }
    path.write_text(json.dumps({"github": {"org/code": seed}, "hf": {}}))
    catalog = {"papers": [{"id": "example", "resources": [{"url": "https://github.com/org/code"}]}]}
    before = metrics.project(catalog, metrics.load(path))
    history = before["metrics_history"]["papers"]["example"]["stars"]
    assert history["observed_days"] == ["2025-01-04", "2025-01-07"]
    assert history["estimate"]["method"] == "github_surviving_stars"
    assert history["created_on"] == "2024-12-01"
    assert history["estimate"]["daily"][0] == ["2025-01-05", 12]
    monkeypatch.setattr(stars, "fetch_upvotes", lambda *_: {})
    monkeypatch.setattr(
        stars,
        "fetch_stars",
        lambda *_: {
            ("org", "code"): {
                "repository": "org/code",
                "repository_id": 20,
                "checked_at": "2025-01-08T00:00:00Z",
                "stars": 7,
            }
        },
    )
    metrics.refresh(catalog["papers"], None, path)
    result = metrics.load(path).github["org/code"]
    assert result.repository_id == 20
    assert result.estimate is None
    assert [d.isoformat() for d in result.observed_days] == ["2025-01-08"]
    assert [n for _, n in result.changes] == [7]


def test_trending_repository_attribution(tmp_path):
    series = {"checked_at": "2025-01-07T00:00:00Z", "changes": [["2025-01-05", 4], ["2025-01-07", 7]]}
    data = metrics.Metrics.model_validate_json(
        json.dumps(
            {
                "github": {repo: series for repo in ("org/direct", "org/shared", "org/parent")},
                "hf": {},
            }
        )
    )
    catalog = {
        "papers": [
            {"id": "direct", "resources": [{"url": "https://github.com/org/direct"}]},
            {"id": "one", "resources": [{"url": "https://github.com/org/shared"}]},
            {"id": "two", "resources": [{"url": "https://github.com/org/shared"}]},
            {"id": "subdir", "resources": [{"url": "https://github.com/org/parent/tree/main/paper"}]},
        ]
    }
    projected = metrics.project(catalog, data)
    assert all(paper["github_stars"] for paper in projected["papers"])
    assert set(projected["metrics_history"]["papers"]) == {"direct"}


def test_star_batches_survive_http_errors(monkeypatch, capsys):
    papers = [{"resources": [{"url": f"https://github.com/org/r{i:03}"} for i in range(51)]}]
    row = {
        "nameWithOwner": "org/r050",
        "isPrivate": False,
        "url": "https://github.com/org/r050",
        "stargazerCount": 7,
    }
    request = Mock(side_effect=[reply(b"", 503), reply(json.dumps({"data": {"r0": row}}).encode())])
    monkeypatch.setattr(stars.urllib3.PoolManager, "request", request)
    assert stars.fetch_stars(papers, "offline")[("org", "r050")]["stars"] == 7
    assert request.call_count == 2
    assert "HTTP 503" in capsys.readouterr().err
