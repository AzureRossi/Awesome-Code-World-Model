"""Offline checks for incremental Paper Copilot lead discovery."""

from contextlib import closing
from unittest.mock import Mock
from urllib.request import Request

import pytest

from cwm.maintenance import editions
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
    assert editions.matches([ENTRY], [PAPER]) == match
    other = dict(PAPER, id="other", publications=[])
    assert not editions.matches([ENTRY], [PAPER, other])
    assert editions.matches([dict(ENTRY, arxiv="2401.00001v2", title="New title")], [PAPER, other]) == match
    assert not editions.matches([dict(ENTRY, author="Another Author")], [PAPER])
    assert not editions.matches(
        [dict(ENTRY, arxiv="2401.00001")], [PAPER, dict(other, publications=[{"openreview": "wBzvYh3PRA"}])]
    )
    for fields in ({"status": "Reject"}, {"status": "Withdraw"}, {"track": "ICLR Workshop"}):
        assert not editions.matches([dict(ENTRY, **fields)], [PAPER])


def test_only_changed_editions_and_catalog_identities_are_downloaded(monkeypatch):
    entry = {"rfilename": "nips/nips2024.json", "size": 1200, "blobId": "one"}
    manifest = {"sha": "a" * 40, "siblings": [entry]}
    fetch = Mock(
        side_effect=[manifest, [ENTRY], manifest, manifest, manifest, [ENTRY], manifest, ValueError()]
    )
    monkeypatch.setattr(editions, "fetch", fetch)
    expected = {"factorsim": ["NeurIPS 2024 " + ENTRY["openreview"]]}
    with closing(connect(":memory:")) as db:
        assert editions.discover(db, [PAPER]) == (expected, 0)
        assert fetch.call_args.args == (
            f"{editions.DATASET}/resolve/{manifest['sha']}/nips/nips2024.json",
            1200,
        )
        assert editions.discover(db, [PAPER]) == (expected, 0)
        pub = {
            "type": "conference",
            "venue": "NeurIPS 2024",
            "year": 2024,
            "source": "https://proceedings.neurips.cc",
        }
        assert editions.discover(db, [dict(PAPER, publications=PAPER["publications"] + [pub])]) == ({}, 0)
        assert fetch.call_count == 4
        assert editions.discover(db, [dict(PAPER, id="new")]) == ({"new": expected["factorsim"]}, 0)
        key = "edition:nips/nips2024.json"
        previous = state(db, key)
        entry["blobId"] = "two"
        assert editions.discover(db, [dict(PAPER, id="new")]) == ({}, 1)
        assert state(db, key) == previous


def test_dataset_download_bounds_and_redirects(monkeypatch):
    redirect = editions.HubRedirect()
    req = Request("https://huggingface.co/example")
    for url in ("https://127.0.0.1/data", "http://huggingface.co", "https://cdn.hf.co.example.org/test"):
        with pytest.raises(ValueError, match="redirect"):
            redirect.redirect_request(req, None, 302, "", {}, url)
    url = "https://us.aws.cdn.hf.co/data?Signature=abc"
    assert redirect.redirect_request(req, None, 302, "", {}, url).full_url == url
    entry = {"rfilename": "iclr/iclr2024.json", "size": editions.MAX_EDITION_BYTES + 1, "blobId": "two"}
    fetch = Mock(return_value={"sha": "b" * 40, "siblings": [entry]})
    monkeypatch.setattr(editions, "fetch", fetch)
    with closing(connect(":memory:")) as db:
        assert editions.discover(db, [PAPER]) == ({}, 1)
        assert state(db, "edition:iclr/iclr2024.json") is None
    fetch.assert_called_once()


def test_recorded_requires_venue_year_and_publication_link():
    pub = {"type": "conference", "venue": "ICLR", "openreview": "source"}

    def recorded(**fields):
        return editions.recorded({"publications": [dict(pub, **fields)]}, "ICLR", "2025")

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
        editions.matches([dict(ENTRY, status=None)], [PAPER])
