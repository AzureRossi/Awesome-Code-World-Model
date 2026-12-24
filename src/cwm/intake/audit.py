"""Check indexed external link status and identify overdue code-resource reviews."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from typing import Literal

import urllib3

from cwm import ROOT
from cwm.catalog.identifiers import publication_links
from cwm.catalog.loader import read_sources
from cwm.catalog.validate import validate_records
from cwm.errors import fail
from cwm.net import public_response


def check_url(url):
    try:
        for method in ("HEAD", "GET"):
            with public_response(url, method, {"Range": "bytes=0-1023"}) as response:
                if method == "HEAD" and response.status in (403, 405, 501):
                    continue
                return response.status
    except (TimeoutError, urllib3.exceptions.TimeoutError):
        return "timeout"
    except ValueError:
        return "invalid_or_blocked"
    except (OSError, urllib3.exceptions.HTTPError):
        return "unreachable"


def evidence_urls(value):
    """Include provenance and evidence sources throughout associated research facts."""
    if isinstance(value, dict):
        for key, child in value.items():
            if key in ("source", "provenance") and isinstance(child, str):
                yield child
            else:
                yield from evidence_urls(child)
    elif isinstance(value, list):
        for child in value:
            yield from evidence_urls(child)


def audit(papers, today=None, workers=8):
    today = today or date.today()
    urls = {}
    overdue = []
    unchecked = []
    for paper in papers:
        links = {r["url"] for r in paper.get("resources", [])}
        links.update(publication_links(paper))
        links.update(evidence_urls(paper))
        for url in links:
            urls.setdefault(url, []).append(paper["id"])
        if not any(r["kind"] == "code" for r in paper.get("resources", [])):
            candidate = {
                "id": paper["id"],
                "title": paper["title"],
                "source": paper["verification"]["source"],
            }
            checked = paper.get("resources_checked")
            if not checked:
                unchecked.append(candidate)
            elif date.fromisoformat(checked) < today - timedelta(days=60):
                overdue.append({**candidate, "checked": checked})
    ordered = sorted(urls)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        statuses = list(pool.map(check_url, ordered))
    return {
        "links": [
            {"url": url, "status": status, "papers": urls[url]} for url, status in zip(ordered, statuses)
        ],
        "overdue_code": overdue,
        "unchecked_code": unchecked,
        "paper_count": len(papers),
    }


def markdown(report):
    lines = ["# Link audit", "", f"Reviewed catalog works: {report['paper_count']}."]
    lines.extend(["", "| Status | URL | Papers |", "| --- | --- | --- |"])
    lines.extend(f"| {r['status']} | {r['url']} | {', '.join(r['papers'])} |" for r in report["links"])
    lines.extend(["", "## Code links due for recheck", ""])
    lines.extend(f"- [{p['title']}]({p['source']}) — {p['checked']}" for p in report["overdue_code"])
    lines.extend(["", "## Works with code resources not yet checked", ""])
    lines.extend(f"- [{p['title']}]({p['source']})" for p in report["unchecked_code"])
    return "\n".join(lines)


def run(*, format: Literal["json", "markdown"] = "markdown"):

    catalog, vocabularies, errors = read_sources(ROOT)
    errors.extend(validate_records(catalog["papers"], vocabularies))
    if errors:
        fail(f"Invalid catalog: {errors[0].file}: {errors[0].field}: {errors[0].message}")
    report = audit(catalog["papers"])
    print(json.dumps(report, ensure_ascii=False, indent=2) if format == "json" else markdown(report))
