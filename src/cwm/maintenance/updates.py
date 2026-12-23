"""Track publication leads and release links, never infer availability from reachability."""

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from urllib.parse import urldefrag, urlsplit

from cwm.agents.source_tools import SourceReader
from cwm.catalog.identifiers import paper_keys
from cwm.intake.sources import normalized_title
from cwm.maintenance.queue import enqueue, save, state


def reader(max_calls=16):
    return SourceReader(max_calls=max_calls, max_bytes=40 * 1024 * 1024, deadline=time.monotonic() + 120)


def publication_leads(paper, tools):
    result = json.loads(tools.search_publications(paper["title"][:295]))
    if result.get("status") != "ok" or result.get("limited"):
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


def resource_key(url):
    return urldefrag(url).url.rstrip("/")


def release_links(text):
    links = set()
    for raw in re.findall(r'https://[^\s<>\[\]()"]+', text):
        try:
            url = resource_key(raw.rstrip(".,;'"))
            parsed = urlsplit(url)
        except ValueError:
            continue
        host, path = parsed.hostname, parsed.path
        if host == "github.com":
            if not re.fullmatch(r"/[\w.-]+/[\w.-]+(?:/releases(?:/.*)?)?", path):
                continue
        elif host == "huggingface.co":
            if not re.fullmatch(r"/(?:(?:datasets|spaces)/)?[\w.-]+/[\w.-]+", path):
                continue
            if path.split("/")[1] in {"papers", "docs", "blog", "collections", "settings", "orgs", "join"}:
                continue
        elif not (
            host in {"doi.org", "zenodo.org", "modelscope.cn"}
            or (host == "openreview.net" and path == "/forum")
            or re.search(r"dataset|weights|checkpoint|/releases/", path, re.I)
        ):
            continue
        links.add(url)
    return sorted(links)


def inspect_paper(job):
    paper, previous, make_reader = job
    failed = 0
    current = previous.copy()
    changes = {}
    urls = list(
        dict.fromkeys(
            r["url"]
            for r in paper.get("resources", [])
            if r["kind"] in {"project", "code", "data", "weights", "docs"}
        )
    )
    # A GitHub fallback or a Hub access lookup can require a second read.
    tools = make_reader() if make_reader else reader(max_calls=max(16, 2 * len(urls) + 1))
    recorded = {resource_key(r["url"]) for r in paper.get("resources", [])}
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
    for url in urls:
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
        try:
            response = json.loads(tools.fetch_url(inspect))
            if (response.get("status") != "ok" or response.get("limited")) and match:
                response = json.loads(tools.fetch_url(url))
        except (ValueError, KeyError, TypeError):
            response = {}
        if response.get("status") != "ok" or response.get("limited") or "text" not in response:
            failed += 1
            continue
        links = release_links(response["text"])
        known = recorded | {resource_key(link) for link in previous.get(url, [])}
        fresh = sorted(link for link in links if resource_key(link) not in known)
        if fresh:
            changes[url] = fresh
        current[url] = links
    return paper["id"], current, changes, failed


def updates(db, papers, limit, make_reader=None):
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
