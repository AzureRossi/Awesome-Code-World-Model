"""Offline checks for incremental Paper Copilot lead discovery."""

from contextlib import closing
from unittest.mock import Mock

import pytest

from cwm.maintenance import conferences
from cwm.maintenance.queue import connect, state

PAPER = {
    "id": "factorsim",
    "title": "FactorSim: Generative Simulation via Factorized Representation",
    "authors": ["Fan-Yun Sun", "Harini S I"],
    "published": "2024-01-20",
    "publications": [{"type": "preprint", "arxiv": "2401.00001"}],
}
ENTRY = {
    "status": "Poster",
    "track": "main",
    "title": "FactorSim – Generative Simulation via Factorized Representation",
    "author": "Fan-Yun Sun;Harini S I",
    "openreview": "https://openreview.net/forum?id=wBzvYh3PRA",
}


def test_match_by_identifier_then_unambiguous_title_and_author():
    match = {"factorsim": ENTRY["openreview"]}
    assert conferences.matches([ENTRY], [PAPER]) == match
    other = dict(PAPER, id="other", publications=[])
    assert not conferences.matches([ENTRY], [PAPER, other])
    assert (
        conferences.matches([dict(ENTRY, arxiv="2401.00001v2", title="New title")], [PAPER, other]) == match
    )
    assert not conferences.matches([dict(ENTRY, author="Another Author")], [PAPER])
    assert not conferences.matches(
        [dict(ENTRY, arxiv="2401.00001")], [PAPER, dict(other, publications=[{"openreview": "wBzvYh3PRA"}])]
    )
    for fields in ({"status": "Reject"}, {"status": "Withdraw"}, {"track": "ICLR Workshop"}):
        assert not conferences.matches([dict(ENTRY, **fields)], [PAPER])


def test_only_changed_editions_and_catalog_identities_are_downloaded(monkeypatch):
    entry = {"rfilename": "nips/nips2024.json", "size": 1200, "blobId": "one"}
    manifest = {"sha": "a" * 40, "siblings": [entry]}
    fetch = Mock(
        side_effect=[manifest, [ENTRY], manifest, manifest, manifest, [ENTRY], manifest, ValueError()]
    )
    monkeypatch.setattr(conferences, "fetch", fetch)
    expected = {"factorsim": [{"venue": "NeurIPS", "year": 2024, "source": ENTRY["openreview"]}]}
    with closing(connect(":memory:")) as db:
        assert conferences.discover(db, [PAPER]) == (expected, 0)
        assert fetch.call_args.args == (
            f"{conferences.DATASET}/resolve/{manifest['sha']}/nips/nips2024.json",
            1200,
        )
        assert conferences.discover(db, [PAPER]) == (expected, 0)
        pub = {
            "type": "conference",
            "venue": "NeurIPS 2024",
            "year": 2024,
            "source": "https://proceedings.neurips.cc",
        }
        assert conferences.discover(db, [dict(PAPER, publications=PAPER["publications"] + [pub])]) == ({}, 0)
        assert fetch.call_count == 4
        assert conferences.discover(db, [dict(PAPER, id="new")]) == ({"new": expected["factorsim"]}, 0)
        key = "edition:nips/nips2024.json"
        previous = state(db, key)
        entry["blobId"] = "two"
        assert conferences.discover(db, [dict(PAPER, id="new")]) == ({}, 1)
        assert state(db, key) == previous


def test_dataset_download_bounds_and_redirects(monkeypatch):
    from contextlib import nullcontext

    def redirect(url):
        return nullcontext(Mock(status=302, headers={"Location": url}))

    def reply():
        return nullcontext(Mock(status=200, headers={}, read=Mock(return_value=b"[]")))

    request = Mock()
    monkeypatch.setattr(conferences, "public_response", request)
    for url in ("https://127.0.0.1/data", "http://huggingface.co", "https://cdn.hf.co.example.org/test"):
        request.return_value = redirect(url)
        with pytest.raises(ValueError, match="redirect"):
            conferences.fetch("api/test", 10)
    url = "https://us.aws.cdn.hf.co/data?Signature=abc"
    request.side_effect = [redirect(url), reply(), reply(), reply()]
    assert conferences.fetch("api/test", 2) == []
    request.assert_called_with(url, timeout=30)
    for limit in (1, 3):
        with pytest.raises(ValueError, match="size"):
            conferences.fetch(conferences.DATASET + "/resolve/test", limit)
    entry = {"rfilename": "iclr/iclr2024.json", "size": conferences.MAX_EDITION_BYTES + 1, "blobId": "two"}
    fetch = Mock(return_value={"sha": "b" * 40, "siblings": [entry]})
    monkeypatch.setattr(conferences, "fetch", fetch)
    with closing(connect(":memory:")) as db:
        assert conferences.discover(db, [PAPER]) == ({}, 1)
        assert state(db, "edition:iclr/iclr2024.json") is None
    fetch.assert_called_once()


def test_recorded_requires_venue_year_and_publication_link():
    pub = {"type": "conference", "venue": "ICLR", "openreview": "source"}

    def recorded(**fields):
        return conferences.recorded({"publications": [dict(pub, **fields)]}, "ICLR", "2025")

    assert recorded(year=2025)
    assert recorded(venue="ICLR2025 (Poster)")
    assert recorded(venue="2025 Main Conference (ICLR)")
    assert not recorded()
    assert not recorded(year=2024)
    assert not recorded(year=2025, venue="ICLR Workshop")
    assert not recorded(year=2025, type="workshop")
    assert not recorded(year=2025, openreview="")


def test_bad_status_is_not_treated_as_a_successful_empty_edition():
    with pytest.raises(ValueError, match="status"):
        conferences.matches([dict(ENTRY, status=None)], [PAPER])


def test_title_or_one_matching_id_cannot_override_conflicting_ids():
    assert not conferences.matches([dict(ENTRY, arxiv="2401.00002")], [PAPER])
    conflict = dict(PAPER, identifiers={"openreview": ["other"]})
    assert not conferences.matches([ENTRY], [conflict])
    assert not conferences.matches([dict(ENTRY, arxiv="2401.00001")], [conflict])
    pub = {"type": "conference", "source": ENTRY["openreview"]}
    linked = dict(PAPER, publications=[pub])
    assert conferences.matches([dict(ENTRY, title="New title")], [linked])
    assert not conferences.matches([dict(ENTRY, openreview="other")], [linked])
    assert not conferences.matches([dict(ENTRY, track="Journal")], [PAPER])
    assert not conferences.matches([ENTRY, dict(ENTRY, openreview="second")], [PAPER])


def test_recorded_source_conflicts_and_legacy_lead():
    lead = dict(venue="NeurIPS", year=2024, source=ENTRY["openreview"])
    assert conferences.unpack(lead) == conferences.unpack("NeurIPS 2024 " + ENTRY["openreview"])
    assert conferences.unpack("NeurIPS 2024") == ("NeurIPS", 2024, "")

    def recorded(**changes):
        pub = dict(type="conference", venue="NeurIPS", year=2024, **changes)
        return conferences.recorded({"publications": [pub]}, *conferences.unpack(lead))

    assert recorded(openreview="wBzvYh3PRA")
    assert recorded(identifiers={"openreview": ["wBzvYh3PRA"]})
    assert recorded(source="https://proceedings.neurips.cc/paper/2024/test")
    assert not recorded(openreview="other")
    assert not recorded(source="https://openreview.net/forum?id=other")
    assert not recorded(source="https://arxiv.org/abs/2401.00001")


def test_catalog_order_does_not_invalidate_cache_and_diagnostics_do_not_leak(monkeypatch, capsys):
    entry = {"rfilename": "nips/nips2024.json", "size": 1200, "blobId": "one"}
    manifest = {"sha": "a" * 40, "siblings": [entry]}
    fetch = Mock(side_effect=[manifest, [ENTRY], manifest, manifest, OSError("private signed URL")])
    monkeypatch.setattr(conferences, "fetch", fetch)
    other = dict(PAPER, id="other", title="Another title", publications=[])
    with closing(connect(":memory:")) as db:
        leads = conferences.discover(db, [PAPER, other])
        assert leads == conferences.discover(
            db, [other, dict(PAPER, authors=list(reversed(PAPER["authors"])))]
        )
        assert fetch.call_count == 3
        entry["blobId"] = "two"
        assert conferences.discover(db, [PAPER, other]) == ({}, 1)
    message = capsys.readouterr().err
    assert "nips2024.json" in message and "OSError" in message and "private" not in message


def test_dataset_proxy_bypass(monkeypatch):
    from urllib.parse import urlsplit

    from cwm import net

    monkeypatch.setattr(net, "public_address", lambda url: (urlsplit(url), 443, "1.1.1.1"))
    monkeypatch.setattr(
        net, "source_proxies", lambda: {"https": "http://localhost:7890", "no": "huggingface.co"}
    )
    direct = Mock(side_effect=TimeoutError)
    monkeypatch.setattr(net.urllib3, "PoolManager", direct)
    monkeypatch.setattr(net.urllib3, "ProxyManager", Mock(side_effect=AssertionError))
    with pytest.raises(TimeoutError):
        conferences.fetch("offline", 10)
    direct.assert_called_once()
