"""Apply bibliographic facts from the trusted arXivRaw harvest, never from model output."""

import re
from datetime import date

from cwm.catalog.identifiers import identifier_key, paper_keys
from cwm.intake.sources import canonical_arxiv, changed_text


def _citation(source):
    return (
        f"https://arxiv.org/abs/{source['arxiv']}v{source['version']}",
        f"arXivRaw OAI version history, v{source['version']} dated {source['updated']}",
    )


def evidence(source):
    return " — ".join(_citation(source))


def journal_recorded(paper, source):
    """A journal-ref must match the cited venue and edition, including workshop status."""
    reference = source.get("journal", "").casefold()
    years = set(re.findall(r"(?<!\d)(?:19|20)\d{2}(?!\d)", reference))
    for pub in paper.get("publications", []):
        if pub["type"] not in {"conference", "journal", "workshop"}:
            continue
        venue = pub.get("venue", "").casefold()
        workshop = pub["type"] == "workshop" or "workshop" in venue
        if workshop != ("workshop" in reference):
            continue
        name = re.sub(r"\s*(?:19|20)\d{2}$", "", venue).strip()
        year = str(pub.get("year") or venue[len(name) :].strip())
        if years and year not in years:
            continue
        if name and re.search(rf"\b{re.escape(name)}(?=\b|{year}\b)", reference):
            return True
    return False


def revision_date(preprint):
    """Only v1 has an implicit revision date equal to the first submission."""
    if preprint.get("version") in ("v1", "1", 1):
        return preprint.get("updated") or preprint.get("date")
    return preprint.get("updated")


def redundant_v1(prior, source):
    """A missing v1 label alone does not justify a proposal."""
    return (
        "version" not in prior
        and source.get("version") == 1
        and bool(source.get("updated"))
        and (prior.get("updated") or prior.get("date")) == source["updated"]
    )


def revision(paper, source, *, received=None):
    """Return the metadata-only draft and whether separate claims need research."""
    aid = source.get("arxiv")
    if not aid or canonical_arxiv(aid) != aid or source.get("paper", paper["id"]) != paper["id"]:
        raise ValueError("Mismatched arXiv identity")
    publications = paper.get("publications", [])
    matches = [p for p in publications if p["type"] == "preprint" and p.get("arxiv") == aid]
    if len(matches) != 1:
        raise ValueError("Expected a single matching arXiv preprint")
    prior = matches[0]
    version = source.get("version")
    previous = str(prior.get("version", "")).removeprefix("v")
    if (
        type(version) is not int
        or version < 1
        or ("version" in prior and not re.fullmatch("[1-9][0-9]*", previous))
    ):
        raise ValueError("Invalid arXiv version")
    first = date.fromisoformat(source.get("published") or "").isoformat()
    updated = date.fromisoformat(source.get("updated") or "").isoformat()
    checked = received or date.today().isoformat()
    if (
        not first <= updated <= checked
        or (version == 1 and updated != first)
        or prior.get("date", first) != first
        or (paper.get("date_basis") == "arxiv_first_submission" and paper.get("published") != first)
    ):
        raise ValueError("Conflicting arXiv submission dates")
    last = revision_date(prior) or ""
    if previous:
        if version < int(previous):
            if last and updated > last:
                raise ValueError("Older arXiv version has a later date")
            return paper, False
        if version == int(previous) and last and updated != last:
            raise ValueError("Conflicting dates for the same arXiv version")
    if updated < last:
        if previous:
            raise ValueError("Newer arXiv version has an earlier date")
        return paper, False

    doi = identifier_key(source.get("doi"), "doi")
    publication = bool(
        (doi and doi not in paper_keys(paper))
        or (source.get("journal") and not journal_recorded(paper, source))
    )
    missing_abstract = bool(source.get("abstract") and not paper.get("abstract"))
    if redundant_v1(prior, source) and not (publication or missing_abstract or source.get("changes")):
        return paper, False
    if previous == str(version) and updated == last:
        # Feed rendering differences on a known version are not new revisions.
        return paper, publication or missing_abstract

    url, location = _citation(source)
    ref = dict(source=url, location=location, checked=checked)
    old = prior.get("evidence", [])
    refs = old if isinstance(old, list) else [old]
    if ref not in refs:
        refs = [*refs, ref]
    revised = dict(
        prior, version=f"v{version}", updated=updated, evidence=refs[0] if len(refs) == 1 else refs
    )
    draft = dict(paper, publications=[revised if p is prior else p for p in publications])
    verification = paper.get("verification")
    if verification and verification["checked"] < updated:
        # A metadata read cannot advance the recorded date of a previous full-text audit.
        scope = f"arXiv metadata only. Previous {verification['basis']} check on {verification['checked']} at {verification['source']}."
        if verification.get("reading_scope"):
            scope += " " + verification["reading_scope"]
        draft["verification"] = dict(
            basis="primary_metadata", checked=checked, source=url, reading_scope=scope
        )
    return draft, publication or bool(changed_text(paper, source))
