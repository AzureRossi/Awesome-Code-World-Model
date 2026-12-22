import io
import json
from datetime import UTC, datetime
from unittest.mock import Mock

from cwm.publishing import stars


def reply(data, status=200):
    result = io.BytesIO(data)
    result.status = status
    return result


def test_batch_request_deduplicates_and_preserves_unknown(monkeypatch):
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
    monkeypatch.setattr(stars.urllib3, "request", opener)
    catalog = {"papers": papers}
    enriched = stars.enrich_stars(catalog, "test")
    assert opener.call_count == 1
    assert not opener.call_args.kwargs["redirect"]
    query = opener.call_args.kwargs["json"]["query"]
    assert query.count("repository(") == 3
    row = enriched["papers"][0]["github_stars"][0]
    assert row == {
        "repository": "Owner/Repo",
        "url": "https://github.com/Owner/Repo",
        "stars": 0,
        "source": stars.GITHUB_API,
        "checked_at": row["checked_at"],
        "role": "unknown",
    }
    assert stars.valid_timestamp(row["checked_at"])
    assert enriched["papers"][0]["github_star_basis"] == "associated"
    assert "github_stars" not in enriched["papers"][1]
    assert "github_stars" not in enriched["papers"][2]
    assert "github_stars" not in enriched["papers"][3]
    assert "github_stars" not in papers[0]


def test_missing_token_never_requests(monkeypatch):
    opener = Mock()
    monkeypatch.setattr(stars.urllib3, "request", opener)
    assert not stars.fetch_stars([{"resources": [{"url": "https://github.com/owner/repo"}]}], None)
    opener.assert_not_called()


def test_repository_roles_and_hf_identity(monkeypatch):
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

    def open_response(method, url, **kwargs):
        aid = url.rsplit("/", 1)[1]
        if aid == "2510.02388":
            return reply(b"", 404)
        return reply(json.dumps({"id": "2510.02387", "upvotes": 0, "rank": 1}).encode())

    opener = Mock(side_effect=open_response)
    monkeypatch.setattr(stars.urllib3, "request", opener)
    result = stars.enrich_stars(catalog, None, include_hf=True)["papers"]
    assert result[0]["github_star_basis"] == "official"
    assert result[0]["hf_upvotes"]["upvotes"] == 0
    assert "rank" not in result[0]["hf_upvotes"]
    assert "hf_upvotes" not in result[1]
    assert opener.call_count == 2
    opener.side_effect = lambda *args, **kwargs: reply(
        json.dumps({"id": "2510.02389", "upvotes": 9}).encode()
    )
    assert not stars.fetch_upvotes(catalog["papers"])


def test_cached_signal_fallback_and_private_invalidation(tmp_path, monkeypatch):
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
    cache = tmp_path / "signal-cache.json"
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
    stars.save_cache(cache, {("org", "code"): github}, {paper["publications"][0]["arxiv"]: hf})
    opener = Mock(side_effect=lambda *a, **kw: reply(b"", 429))
    monkeypatch.setattr(stars.urllib3, "request", opener)
    result = stars.enrich_stars(catalog, "test", cache, include_hf=True)["papers"][0]
    assert result["github_stars"][0] == {**github, "role": "official"}
    assert result["hf_upvotes"] == hf
    # Explicit private response invalidates the cached public snapshot. A failed request retains the dated row.
    monkeypatch.setattr(stars, "fetch_stars", Mock(return_value={("org", "code"): None}))
    result = stars.enrich_stars(catalog, "test", cache)["papers"][0]
    assert "github_stars" not in result
    assert result["github_star_basis"] == "official"
    assert not stars.load_cache(cache)[0]


def test_malformed_cache_and_api_results_are_ignored(tmp_path, monkeypatch):
    path = tmp_path / "cache.json"
    path.write_text(json.dumps({"github": {"owner/repo": {"url": "https://[malformed"}}, "hf": ["bad"]}))
    assert stars.load_cache(path) == ({}, {})
    stamp = datetime.now(UTC).isoformat(timespec="seconds")
    path.write_text(
        json.dumps(
            {
                "github": {
                    "owner/repo": {
                        "url": "https://github.com/owner/repo",
                        "repository": "owner/repo",
                        "stars": True,
                        "checked_at": stamp,
                        "source": stars.GITHUB_API,
                    }
                },
                "hf": {},
            }
        )
    )
    assert stars.load_cache(path) == ({}, {})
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
    monkeypatch.setattr(stars.urllib3, "request", opener)
    assert not stars.fetch_stars([{"resources": [{"url": "https://github.com/owner/repo"}]}], "token")


def test_hf_throttle_and_unavailable_service_stop_bounded_refresh(monkeypatch):
    papers = [
        {"publications": [{"type": "preprint", "arxiv": f"2510.{i:05d}"}], "resources": []} for i in range(30)
    ]
    for error in (lambda *a, **kw: reply(b"", 429), TimeoutError()):
        opener = Mock(side_effect=error)
        monkeypatch.setattr(stars.urllib3, "request", opener)
        assert not stars.fetch_upvotes(papers)
        assert 0 < opener.call_count <= 4
