"""Incremental arXiv Raw OAI harvest. Commit each complete category window independently."""

import re
import time
from datetime import UTC, date, datetime, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import urlencode
from xml.etree import ElementTree as ET

from cwm.catalog.identifiers import identifier_index
from cwm.intake.sources import canonical_arxiv, fetch, normalized_title
from cwm.maintenance.queue import enqueue, save, state


def raw_page(data):
    root = ET.fromstring(data)
    error = root.find("{*}error")
    if error is not None and error.get("code") == "noRecordsMatch":
        return [], None
    page = root.find("{*}ListRecords")
    if error is not None or page is None:
        raise ValueError("Incomplete OAI response")
    rows = []
    for record in page.findall("{*}record"):
        header = record.find("{*}header")
        if header is None:
            raise ValueError("Missing OAI header")
        if header.get("status") == "deleted":
            continue
        doc = record.find("{*}metadata/{*}arXivRaw")
        if doc is None:
            raise ValueError("Missing arXivRaw record")

        def field(name):
            return " ".join(doc.findtext("{*}" + name, "").split())

        aid = canonical_arxiv(field("id"))
        versions = doc.findall("{*}version")
        if not aid or not field("title") or not versions:
            raise ValueError("Incomplete arXiv identity")

        def stamp(v):
            return parsedate_to_datetime(v.findtext("{*}date", "")).date().isoformat()

        version = versions[-1].get("version", "")
        if not re.fullmatch("v[1-9][0-9]*", version):
            raise ValueError("Invalid arXiv version")
        rows.append(
            dict(
                arxiv=aid,
                version=int(version[1:]),
                published=stamp(versions[0]),
                updated=stamp(versions[-1]),
                categories=sorted(field("categories").split()),
                title=field("title"),
                abstract=field("abstract"),
                doi=field("doi"),
                journal=field("journal-ref"),
            )
        )
    if not rows and not page.findall("{*}record"):
        raise ValueError("Empty OAI page")
    return rows, page.findtext("{*}resumptionToken", "").strip() or None


def harvest(category, start, end):
    params = {
        "metadataPrefix": "arXivRaw",
        "set": "cs:" + category.replace(".", ":"),
        "from": str(start),
        "until": str(end),
    }
    seen = set()
    while True:
        time.sleep(3.2)
        url = "https://oaipmh.arxiv.org/oai?" + urlencode({"verb": "ListRecords", **params})
        rows, token = raw_page(fetch(url))
        yield from rows
        if not token:
            return
        if token in seen:
            raise ValueError("Repeated OAI token")
        seen.add(token)
        params = {"resumptionToken": token}


def sync(db, papers, config, days=None, reader=harvest):
    today = datetime.now(UTC).date()
    index = identifier_index(papers)["by_external"]
    records = {p["id"]: p for p in papers}
    titles = {normalized_title(p["title"]) for p in papers}
    report = {}
    for cat in config["categories"]:
        cursor = "through:" + cat
        last = state(db, cursor)
        start = today - timedelta(days=days or config["lookback_days"])
        if last:
            overlap = date.fromisoformat(last) - timedelta(days=1)
            start = min(start, overlap) if days else overlap
        count = 0
        try:
            while start <= today:
                end = min(start + timedelta(days=6), today)
                # No cursor or queue mutation on a truncated window.
                rows = list(reader(cat, start, end))
                with db:
                    for row in rows:
                        aid = row["arxiv"]
                        pid = index.get("arxiv:" + aid)
                        if pid:
                            paper = records[pid]
                            pub = next(
                                (v for v in paper.get("publications", []) if v.get("arxiv") == aid), {}
                            )
                            version = re.fullmatch(r"v?([0-9]+)", str(pub.get("version", "")))
                            previous = int(version[1]) if version else 1
                            if (
                                row["version"] > previous
                                or row["doi"]
                                and "doi:" + row["doi"].casefold() not in index
                                or row["journal"]
                                and not any(
                                    v.get("type") != "preprint" for v in paper.get("publications", [])
                                )
                            ):
                                count += enqueue(
                                    db, "revision:" + aid, {**row, "paper": pid}, "research", "arXiv change"
                                )
                            continue
                        if (
                            not row["abstract"]
                            or normalized_title(row["title"]) in titles
                            or (row["doi"] and "doi:" + row["doi"].casefold() in index)
                        ):
                            count += enqueue(db, aid, row, "manual", "Missing abstract or possible duplicate")
                        else:
                            count += enqueue(db, aid, row, "initial")
                    save(db, cursor, max(str(end), last or ""))
                start = end + timedelta(days=1)
            report[cat] = {"queued": count, "through": state(db, cursor)}
        except (OSError, ValueError, ET.ParseError, TypeError, KeyError) as exc:
            report[cat] = {"queued": count, "through": state(db, cursor), "error": type(exc).__name__}
    return report
