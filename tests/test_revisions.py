"""Trusted OAI bibliography changes and the boundary with model research."""

from copy import deepcopy

import pytest

from cwm.intake.sources import changed_text
from cwm.maintenance.arxiv_revisions import evidence, revision

AID = "2401.01234"
FIRST = "2024-01-04"
UPDATED = "2024-02-01"
RECEIVED = "2024-02-02"
PAPER = {
    "id": "example",
    "title": "Study: Details",
    "abstract": "An example with $π_{0.5}$.",
    "published": FIRST,
    "date_basis": "arxiv_first_submission",
    "publications": [
        {"type": "preprint", "arxiv": AID, "date": FIRST, "updated": FIRST},
        {"type": "conference", "venue": "CVPR 2024"},
    ],
    "verification": {
        "basis": "full_text",
        "source": f"https://arxiv.org/pdf/{AID}v1",
        "reading_scope": "Section 2",
        "checked": FIRST,
    },
}
SOURCE = {
    "paper": "example",
    "arxiv": AID,
    "version": 2,
    "published": FIRST,
    "updated": UPDATED,
    "title": "Study:Details",
    "abstract": r"An \textbf{example} with $\pi_{0.5}$",
}


def test_verified_metadata_preserves_history_and_does_not_claim_full_reread():
    paper = deepcopy(PAPER)
    ref = {"source": paper["verification"]["source"], "location": "p.1", "checked": FIRST}
    paper["publications"][0]["evidence"] = ref
    prior = deepcopy(paper)
    draft, research = revision(paper, SOURCE, received=RECEIVED)
    assert not research and paper == prior
    preprint, conference = draft["publications"]
    assert draft["published"] == preprint["date"] == FIRST
    assert preprint["version"] == "v2" and preprint["updated"] == UPDATED
    assert conference == paper["publications"][1]
    old, current = preprint["evidence"]
    assert old == ref and current["checked"] == RECEIVED
    assert current["source"].endswith(AID + "v2") and current["source"] in evidence(SOURCE)
    check = draft["verification"]
    assert check["basis"] == "primary_metadata" and check["checked"] == RECEIVED
    assert "Section 2" in check["reading_scope"] and FIRST in check["reading_scope"]
    assert revision(draft, SOURCE) == (draft, False)


def test_known_and_missing_versions_on_same_day():
    initial = dict(SOURCE, updated=FIRST, version=1)
    v1, research = revision(PAPER, dict(initial, journal="New Journal (2024)"))
    assert research and v1["publications"][0]["version"] == "v1"
    v2, research = revision(v1, dict(initial, version=2))
    assert not research and v2["publications"][0]["version"] == "v2"
    assert revision(v2, initial) == (v2, False)
    assert v2["verification"] == PAPER["verification"]
    del v2["publications"][0]["updated"]
    restored, research = revision(v2, dict(initial, version=2))
    assert not research and restored["publications"][0]["updated"] == FIRST


@pytest.mark.parametrize(
    "override",
    [
        {"arxiv": "2401.00001"},
        {"paper": "other"},
        {"version": 0},
        {"published": "2024-01-02"},
        {"updated": "2023-12-01"},
        {"updated": "2024-03-01"},
    ],
)
def test_conflicts_do_not_generate_a_draft(override):
    with pytest.raises(ValueError):
        revision(PAPER, {**SOURCE, **override}, received=RECEIVED)


def test_outdated_or_inconsistent_checkpoint_cannot_roll_back_dates():
    current, _ = revision(PAPER, SOURCE)
    with pytest.raises(ValueError):
        revision(current, dict(SOURCE, version=3, updated=FIRST))
    with pytest.raises(ValueError):
        revision(current, dict(SOURCE, updated=FIRST))
    del current["publications"][0]["version"]
    assert revision(current, dict(SOURCE, updated=FIRST)) == (current, False)


def test_research_only_for_material_differences():
    assert not changed_text(PAPER, SOURCE)
    changed = dict(SOURCE, abstract="New measurements", title="New study")
    assert changed_text(PAPER, changed) == {"title", "abstract"}
    draft, research = revision(PAPER, changed)
    assert research and draft["abstract"] == PAPER["abstract"] and draft["title"] == PAPER["title"]
    assert revision(draft, dict(SOURCE, doi="10.1234/new")) == (draft, True)


def test_journal_ref_requires_the_specific_publication():
    paper, _ = revision(PAPER, SOURCE)
    source = dict(SOURCE, journal="Proceedings of NeurIPS 2024")
    paper["publications"].append({"type": "workshop", "venue": "NeurIPS", "year": 2024})
    assert revision(paper, source) == (paper, True)
    paper["publications"].append({"type": "conference", "venue": "NeurIPS Workshop 2024"})
    assert revision(paper, source) == (paper, True)
    paper["publications"].append({"type": "conference", "venue": "NeurIPS", "year": 2023})
    assert revision(paper, source) == (paper, True)
    paper["publications"][-1]["year"] = 2024
    assert revision(paper, source) == (paper, False)
    assert revision(paper, dict(SOURCE, journal="2024 IEEE/CVF Conference (CVPR)")) == (paper, False)
    assert revision(paper, dict(SOURCE, journal="New Journal (2024)")) == (paper, True)


def test_journal_ref_does_not_match_embedded_acronym():
    paper, _ = revision(PAPER, SOURCE)
    paper["publications"].append({"type": "conference", "venue": "ACL 2024"})
    assert revision(paper, dict(SOURCE, journal="NAACL 2024")) == (paper, True)


def test_known_v1_date_is_implicit_but_new_leads_still_get_research():
    from cwm.maintenance.updates import classify_updates

    paper = deepcopy(PAPER)
    preprint = paper["publications"][0]
    preprint["version"] = "v1"
    del preprint["updated"]
    source = dict(SOURCE, version=1, updated=FIRST)
    assert revision(paper, source) == (paper, False)
    assert classify_updates(source, paper, paper) == {"applied": [], "unresolved": []}
    assert revision(paper, dict(source, abstract="Different feed rendering")) == (paper, False)
    assert revision(paper, dict(source, doi="10.1234/new")) == (paper, True)
    del paper["abstract"]
    assert revision(paper, source) == (paper, True)
    assert classify_updates(source, paper, dict(paper, abstract=source["abstract"]))["applied"]


@pytest.mark.parametrize("dates", [{"date": FIRST}, {"updated": FIRST}, {"date": FIRST, "updated": FIRST}])
def test_v1_waits_for_a_substantive_signal(dates):
    from cwm.maintenance.updates import classify_updates

    paper = deepcopy(PAPER)
    paper["publications"][0] = dict(type="preprint", arxiv=AID, **dates)
    source = dict(SOURCE, version=1, updated=FIRST)
    assert revision(paper, source) == (paper, False)
    assert classify_updates(source, paper, paper) == {"applied": [], "unresolved": []}
    for field in ({"doi": "10.1234/new"}, {"journal": "New Journal (2024)"}):
        signal = dict(source, **field)
        draft, research = revision(paper, signal)
        assert research and draft["publications"][0]["version"] == "v1"
        assert draft["publications"][0]["evidence"]["source"].endswith("v1")
        assert not classify_updates(signal, paper, draft)["applied"]
    assert revision(paper, dict(source, version=2))[0]["publications"][0]["version"] == "v2"
    del paper["abstract"]
    draft, research = revision(paper, source)
    assert research and draft["publications"][0]["version"] == "v1"
    assert classify_updates(source, paper, dict(draft, abstract=source["abstract"]))["applied"]
