"""Track publication leads and release links, never infer availability from reachability."""

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from cwm.agents.source_tools import SourceReader
from cwm.catalog.identifiers import paper_keys
from cwm.intake.sources import normalized_title
from cwm.maintenance.queue import enqueue, save, state


def reader():
    return SourceReader(max_calls=16, max_bytes=40 * 1024 * 1024, deadline=time.monotonic() + 120)


def publication_leads(paper, tools):
    result = json.loads(tools.search_publications(paper["title"][:295]))
    if result.get("status") != "ok":
        return None
    leads = []
    for row in json.loads(result["text"]):
        title = row.get("title") or []
        doi = row.get("DOI")
        if (
            title
            and doi
            and normalized_title(title[0]) == normalized_title(paper["title"])
            and "doi:" + doi.casefold() not in paper_keys(paper)
        ):
            leads.append("https://doi.org/" + doi)
    return sorted(set(leads))


def release_links(text):
    return sorted(
        {
            url.rstrip(".,;")
            for url in re.findall(r"https://[^\s<>\[\]()\"']+", text)
            if re.search(
                r"openreview\.net/forum|doi\.org/|github\.com/|huggingface\.co/|zenodo\.org/|modelscope\.cn/|dataset|weights|checkpoint|/releases/",
                url,
                re.I,
            )
            and not re.search(r"/(?:commit|issues|pull|stargazers|forks|actions)", url)
        }
    )


def inspect_paper(job):
    paper, previous, make_reader = job
    failed = 0
    tools = make_reader()

    current = previous.copy()
    changes = {}
    urls = [
        r["url"]
        for r in paper.get("resources", [])
        if r["kind"] in {"project", "code", "data", "weights", "docs"}
    ]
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
    for url in urls[:8]:
        hub = re.fullmatch(r"https://huggingface[.]co/(datasets/)?([\w.-]+/[\w.-]+)/?", url)
        if hub and not hub[2].startswith(("spaces/", "papers/", "collections/")):
            kind = "datasets" if hub[1] else "models"
            try:
                response = json.loads(tools.search_huggingface(hub[2], kind))
                rows = (
                    json.loads(response["text"])
                    if response.get("status") == "ok" and not response.get("limited")
                    else []
                )
                card = next((row for row in rows if isinstance(row, dict) and row.get("id") == hub[2]), None)
            except (ValueError, KeyError, TypeError):
                card = None
            if card and type(card.get("private")) is bool and card.get("gated") is not None:
                key = "access:" + url
                current[key] = {k: card[k] for k in ("private", "gated")}
                if key in previous and current[key] != previous[key]:
                    changes[key] = current[key]
            else:
                failed += 1
        match = re.fullmatch(r"https://github.com/([\w.-]+/[\w.-]+)/?", url)
        inspect = "https://api.github.com/repos/" + match[1] + "/releases/latest" if match else url
        response = json.loads(tools.fetch_url(inspect))
        if response.get("status") != "ok" and match:
            response = json.loads(tools.fetch_url(url))
        if response.get("status") != "ok":
            failed += 1
            continue
        links = release_links(response["text"])
        if url in previous:
            fresh = sorted(set(links) - set(previous[url]))
            if fresh:
                changes[url] = fresh
        current[url] = links
    return paper["id"], current, changes, failed


def updates(db, papers, limit, make_reader=reader):
    today = date.today()
    jobs = []
    for paper in papers:
        pid = paper["id"]
        last = state(db, "checked:" + pid)
        if not last or (today - date.fromisoformat(last)).days >= 7:
            jobs.append((paper, state(db, "links:" + pid, {}), make_reader))
    queued = failed = 0
    # Network reads overlap. Only the calling thread updates the checkpoint.
    with ThreadPoolExecutor(max_workers=4) as pool:
        for pid, current, changes, errors in pool.map(inspect_paper, jobs[:limit]):
            failed += errors
            with db:
                if changes:
                    queued += enqueue(
                        db,
                        "sources:" + pid,
                        {"paper": pid, "changes": changes},
                        "research",
                        "Check new official sources",
                    )
                save(db, "links:" + pid, current)
                if not errors:
                    save(db, "checked:" + pid, today.isoformat())
    return {"checked": min(limit, len(jobs)), "queued": queued, "inconclusive_sources": failed}
