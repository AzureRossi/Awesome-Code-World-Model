"""Track publication leads and release links, never infer availability from reachability."""

import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from functools import partial
from urllib.parse import urlsplit

from cwm.agents.source_tools import SourceReader
from cwm.catalog.identifiers import identifier_key, paper_keys
from cwm.github import GitHub, github_token
from cwm.intake.sources import changed_text, normalized_title
from cwm.maintenance import arxiv_revisions, conferences
from cwm.maintenance.activity import activity_url, inspect_activity
from cwm.maintenance.queue import MAX_WORKERS, enqueue, save, state
from cwm.maintenance.release_links import filter_changes, release_links, resource_key


def reader(max_calls=16):
    return SourceReader(max_calls=max_calls, max_bytes=40 * 1024 * 1024, deadline=time.monotonic() + 120)


def publication_leads(paper, tools):
    result = json.loads(tools.search_publications(paper["title"][:295]))
    if result.get("status") != "ok" or result.get("limited"):
        return None
    leads = []
    known = set(paper_keys(paper))
    for row in json.loads(result["text"]):
        title = row.get("title") or []
        doi = row.get("DOI")
        if (
            title
            and doi
            and normalized_title(title[0]) == normalized_title(paper["title"])
            and "doi:" + doi.casefold() not in known
        ):
            leads.append("https://doi.org/" + doi)
    return sorted(set(leads))


def inspect_paper(job, *, github=None):
    paper, previous, make_reader = job
    failed = 0
    current = previous.copy()
    changes = {}
    urls = list(
        dict.fromkeys(
            r["url"]
            for r in paper.get("resources", [])
            if r["kind"] in {"project", "code", "data", "weights", "docs", "demo"}
        )
    )
    tools = make_reader() if make_reader else reader(max_calls=max(16, len(urls) + 1))
    try:
        publications = publication_leads(paper, tools)
    except (ValueError, KeyError, TypeError):
        publications = None
    if publications is None:
        failed += 1
    elif publications:
        current["publication"] = publications
        if previous.get("publication") != publications:
            changes["publication"] = publications
    signals, activity, errors = inspect_activity(urls, previous, github)
    current.update(signals)
    failed += errors
    if activity:
        changes["activity"] = activity
    for url in urls:
        if urlsplit(url).hostname in {"github.com", "huggingface.co"}:
            continue
        try:
            response = json.loads(tools.fetch_url(url))
        except (ValueError, KeyError, TypeError):
            response = {}
        if response.get("status") != "ok" or response.get("limited") or "text" not in response:
            failed += 1
            continue
        links = release_links(response["text"])
        known = {resource_key(link) for link in previous.get(url, [])}
        fresh = sorted(link for link in links if resource_key(link) not in known)
        if fresh:
            changes[url] = fresh
        current[url] = links
    return paper["id"], current, filter_changes(paper, changes), failed


def preserve_followup(db, key, source, result, pr):
    """Keep an independently retryable manual task without disturbing a submitted PR."""
    if "paper" not in source or not ("changes" in source or "arxiv" in source):
        return False
    leads = result.get("leads")
    if leads is None:
        # Legacy checkpoints stored the trigger and draft but no disposition.
        leads = classify_updates(source, {}, result.get("draft", {}))
    if not leads["unresolved"]:
        return False
    followup = "followup:" + key
    if db.execute("SELECT 1 FROM work WHERE id=?", (followup,)).fetchone():
        return False
    enqueue(db, followup, source, "manual", "Unresolved maintenance leads")
    db.execute(
        "UPDATE work SET result=? WHERE id=?", (json.dumps({"leads": leads, "prior_pr": pr}), followup)
    )
    return True


def updates(db, papers, limit, make_reader=None):
    if not state(db, "migrated:submitted_leads"):
        with db:
            for row in db.execute(
                "SELECT id,source,result,pr FROM work WHERE stage='submitted' AND json_extract(source,'$.paper') IS NOT NULL AND json_extract(result,'$.leads') IS NULL"
            ).fetchall():
                preserve_followup(
                    db, row["id"], json.loads(row["source"]), json.loads(row["result"] or "{}"), row["pr"]
                )
            save(db, "migrated:submitted_leads", True)
    today = date.today()

    def due(key):
        last = state(db, key)
        return not last or (today - date.fromisoformat(last)).days >= 7

    jobs = []
    for paper in papers:
        pid = paper["id"]
        if due("checked:" + pid):
            jobs.append((paper, state(db, "links:" + pid, {}), make_reader))
    jobs = jobs[:limit]
    # Edition files have their own cache and can retry independently of resource checks.
    scan_conferences = bool(papers) and due("checked:editions:manifest")
    conference_leads, failures = conferences.discover(db, papers) if scan_conferences else ({}, 0)
    queued, failed = 0, failures

    def persist(pid, current, changes):
        leads = conference_leads.pop(pid, [])
        if leads:
            known = {conferences.unpack(item) for item in current.get("conference", [])}
            fresh = [item for item in leads if conferences.unpack(item) not in known]
            if fresh:
                changes["conference"] = fresh
                current.setdefault("conference", []).extend(fresh)
        save(db, "links:" + pid, current)
        return bool(changes) and enqueue(
            db, "sources:" + pid, {"paper": pid, "changes": changes}, "research", "Check new official sources"
        )

    github = GitHub(token=token) if (token := github_token()) else None
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        for pid, current, changes, errors in pool.map(partial(inspect_paper, github=github), jobs):
            failed += errors
            with db:
                queued += persist(pid, current, changes)
                if not errors:
                    save(db, "checked:" + pid, today.isoformat())
    with db:
        for pid in list(conference_leads):
            queued += persist(pid, state(db, "links:" + pid, {}), {})
        if scan_conferences and not failures:
            save(db, "checked:editions:manifest", today.isoformat())
    return {"checked": len(jobs), "queued": queued, "inconclusive_sources": failed}


def resource_facts(paper, url):
    key = resource_key(url)
    resources = [r for r in paper.get("resources", []) if resource_key(r["url"]) == key]
    ids = {r["id"] for r in resources}
    releases = {}
    for component in paper.get("components", []):
        release = component.get("release", {})
        if release and release.get("resource", component.get("resource")) in ids:
            releases[component["id"]] = {k: v for k, v in release.items() if k not in {"evidence", "note"}}
    return [(r.get("role"), r.get("reachability")) for r in resources], releases


def classify_updates(source, before, draft):
    """Account for the observed signals using actual field changes, never the model verdict."""
    applied, unresolved = [], []

    def record(label, changed):
        (applied if changed else unresolved).append(label)

    keys = set(paper_keys(draft)) - set(paper_keys(before))
    links = {resource_key(r["url"]) for r in draft.get("resources", [])} - {
        resource_key(r["url"]) for r in before.get("resources", [])
    }
    for origin, values in source.get("changes", {}).items():
        if origin == "activity":
            for lead in values:
                url = activity_url(lead)
                if resource_facts(before, url) != resource_facts(draft, url) or any(
                    resource_key(r["url"]) in links and r.get("provenance") == url
                    for r in draft.get("resources", [])
                ):
                    applied.append(lead)
            continue
        if origin.startswith("access:"):
            # A Hub access flag alone cannot establish a release.
            record(f"{origin} {json.dumps(values, sort_keys=True)}", False)
            continue
        for url in values:
            if origin == "conference":
                edition = conferences.unpack(url)
                record(
                    url, conferences.recorded(draft, *edition) and not conferences.recorded(before, *edition)
                )
            elif origin == "publication":
                record(url, identifier_key(url) in keys)
            elif identifier_key(url):
                record(url, identifier_key(url) in keys or resource_key(url) in links)
            else:
                record(f"{origin} → {url}", resource_key(url) in links)
    if aid := source.get("arxiv"):

        def preprint(paper):
            return next((p for p in paper.get("publications", []) if p.get("arxiv") == aid), {})

        prior, proposed = preprint(before), preprint(draft)
        version = str(source["version"])
        if (
            str(prior.get("version", "")).removeprefix("v") != version
            or prior.get("updated") != source.get("updated")
            or changed_text(before, source)
        ):
            record(
                f"arXiv:{aid}v{version}",
                str(proposed.get("version", "")).removeprefix("v") == version
                and (
                    not source.get("updated")
                    or proposed.get("updated", proposed.get("date")) == source["updated"]
                )
                and not changed_text(draft, source),
            )
        if source.get("doi") and (doi := identifier_key(source["doi"], "doi")) not in paper_keys(before):
            record(source["doi"], doi in keys)
        if source.get("journal") and not arxiv_revisions.journal_recorded(before, source):
            record(source["journal"], arxiv_revisions.journal_recorded(draft, source))
    return {"applied": applied, "unresolved": unresolved}
