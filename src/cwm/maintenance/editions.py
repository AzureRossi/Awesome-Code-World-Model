"""Weekly conference leads from Paper Copilot. Only primary sources can confirm publication."""

import re
from collections import defaultdict
from datetime import date
from http.client import HTTPException
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener

from cwm.agents.source_tools import MAX_TEXT_BYTES, source_proxies
from cwm.catalog.identifiers import identifier_key, identifier_url, paper_keys
from cwm.catalog.json_source import decode_json, digest
from cwm.intake.sources import normalized_title
from cwm.maintenance.queue import save, state

DATASET = "datasets/papercopilot/paperlists"
VENUES = {v.lower(): v for v in "ICLR ICML CVPR ICCV ECCV CoRL RSS ICRA IROS ACL EMNLP AAAI".split()}
VENUES["nips"] = "NeurIPS"
MAX_EDITION_BYTES = 128 * 1024 * 1024  # ICLR 2026 alone is over 80 MB.


class HubRedirect(HTTPRedirectHandler):
    """The dataset resolver can redirect to signed CDN URLs for Git LFS objects."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parts = urlsplit(newurl)
        if parts.scheme != "https" or not (
            parts.netloc == "huggingface.co" or re.fullmatch(r"[a-z0-9.-]+\.cdn\.hf\.co", parts.netloc)
        ):
            raise ValueError("Unexpected dataset redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(path, limit):
    proxies = source_proxies()
    opener = build_opener(ProxyHandler({"https": proxies["https"]} if proxies else {}), HubRedirect)
    with opener.open("https://huggingface.co/" + path, timeout=30) as response:
        data = response.read(limit + 1)
    if len(data) > limit or (path.startswith(DATASET + "/resolve/") and len(data) != limit):
        raise ValueError("Unexpected dataset size")
    return decode_json(data)


def matches(rows, papers):
    """Prefer exact IDs. Title fallback must have a shared author and a unique candidate."""
    owners = {key: p["id"] for p in papers for key in paper_keys(p)}
    titles = defaultdict(list)
    for paper in papers:
        titles[normalized_title(paper["title"])].append(paper)
    if not isinstance(rows, list) or not rows:
        raise ValueError("Incomplete edition")
    found = {}
    for row in rows:
        if not isinstance(row.get("status"), str):
            raise ValueError("Missing decision status")
        if row["status"].strip().casefold() not in {
            "accept",
            "accepted",
            "poster",
            "oral",
            "spotlight",
            "highlight",
        }:
            continue
        if "workshop" in row.get("track", "").casefold():
            continue
        keys = [
            key
            for field in ("openreview", "site", "doi", "arxiv", "pdf")
            if (key := identifier_key(row.get(field), "openreview" if field == "openreview" else None))
        ]
        ids = {owners[key] for key in keys if key in owners}
        if not ids and (candidates := titles.get(normalized_title(row["title"]))):
            authors = {normalized_title(a) for a in row["author"].split(";")} - {""}
            ids = {p["id"] for p in candidates if authors.intersection(map(normalized_title, p["authors"]))}
        if len(ids) == 1:
            found[ids.pop()] = next(
                (identifier_url(k) for k in keys if k.startswith(("openreview:", "doi:"))), ""
            )
    return found


def recorded(paper, venue, year):
    """An identifier alone cannot establish acceptance at a specific edition."""
    year = str(year)
    name = re.compile(rf"\b{re.escape(venue)}(?=\b|{year}\b)", re.I)
    for pub in paper.get("publications", []):
        label = pub.get("venue", "")
        if pub["type"] != "conference" or not name.search(label) or "workshop" in label.casefold():
            continue
        same_year = (
            str(pub.get("year")) == year if pub.get("year") else re.search(rf"(?<!\d){year}(?!\d)", label)
        )
        if not same_year:
            continue
        if any(pub.get(field) for field in ("source", "resource", "openreview", "doi")):
            return True
    return False


def discover(db, papers):
    """The Hub manifest gives per-file revisions and full JSON, including Git LFS editions."""
    errors = (OSError, HTTPException, ValueError, KeyError, TypeError, AttributeError, RecursionError)
    try:
        manifest = fetch(f"api/{DATASET}?blobs=true", MAX_TEXT_BYTES)
        revision = manifest["sha"]
        if not re.fullmatch("[0-9a-f]{40}", revision) or not manifest["siblings"]:
            raise ValueError("Incomplete manifest")
        files = {entry["rfilename"]: entry for entry in manifest["siblings"]}
    except errors:
        return {}, 1
    leads = defaultdict(list)
    failed = 0
    today = date.today().year
    earliest = min((int(p["published"][:4]) for p in papers if p.get("published")), default=today)
    for path, entry in sorted(files.items()):
        m = re.fullmatch(r"([a-z]+)/\1(\d{4})\.json", path)
        if not m or not (venue := VENUES.get(m[1])) or not earliest <= (year := int(m[2])) <= today:
            continue
        eligible = [p for p in papers if not p.get("published") or int(p["published"][:4]) <= year]
        if not eligible:
            continue
        key = "edition:" + path
        cache = state(db, key, {})
        try:
            version = digest(
                [entry["blobId"], [(p["id"], p["title"], p["authors"], paper_keys(p)) for p in eligible]]
            )
            if cache.get("version") != version:
                if not 0 < entry["size"] <= MAX_EDITION_BYTES:
                    raise ValueError("Unsupported edition size")
                rows = fetch(f"{DATASET}/resolve/{revision}/{path}", entry["size"])
                cache = {"version": version, "matches": matches(rows, eligible)}
                with db:
                    save(db, key, cache)
        except errors:
            failed += 1
            continue
        for paper in eligible:
            pid = paper["id"]
            if pid in cache["matches"] and not recorded(paper, venue, year):
                leads[pid].append(f"{venue} {year} {cache['matches'][pid]}".strip())
    return dict(leads), failed
