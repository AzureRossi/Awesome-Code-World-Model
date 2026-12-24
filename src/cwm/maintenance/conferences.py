"""Weekly conference leads from Paper Copilot. Only primary sources can confirm publication."""

import re
import sys
from collections import defaultdict
from datetime import date
from urllib.parse import urljoin, urlsplit

from urllib3.exceptions import HTTPError

from cwm.catalog.identifiers import identifier_key, identifier_url, publication_links
from cwm.catalog.json_source import decode_json, digest
from cwm.intake.sources import normalized_title
from cwm.maintenance.queue import save, state
from cwm.net import MAX_REDIRECTS, MAX_TEXT_BYTES, public_response, read_response

DATASET = "datasets/papercopilot/paperlists"
VENUES = {v.lower(): v for v in "ICLR ICML CVPR ICCV ECCV CoRL RSS ICRA IROS ACL EMNLP AAAI".split()}
VENUES["nips"] = "NeurIPS"
MAX_EDITION_BYTES = 128 * 1024 * 1024  # ICLR 2026 alone is over 80 MB.


def fetch(path, limit):
    """Only follow dataset redirects to the Hub or its signed CDN."""
    url = "https://huggingface.co/" + path
    for _ in range(MAX_REDIRECTS + 1):
        with public_response(url, timeout=30) as response:
            if response.status in (301, 302, 303, 307, 308) and response.headers.get("Location"):
                url = urljoin(url, response.headers["Location"])
                parts = urlsplit(url)
                if parts.scheme != "https" or not (
                    parts.netloc == "huggingface.co"
                    or re.fullmatch(r"[a-z0-9.-]+\.cdn\.hf\.co", parts.netloc)
                ):
                    raise ValueError("Unexpected dataset redirect")
                continue
            data, incomplete = read_response(response, limit + 1)
            if (
                incomplete
                or len(data) > limit
                or (path.startswith(DATASET + "/resolve/") and len(data) != limit)
            ):
                raise ValueError("Unexpected dataset size")
            return decode_json(data)
    raise ValueError("Too many dataset redirects")


def identities(paper):
    return sorted({key for url in publication_links(paper) if (key := identifier_key(url))})


def conflicts(keys, known):
    """Missing identifiers are fine. Different identifiers in a known namespace are not."""
    namespaces = {k.partition(":")[0] for k in known}
    return any(key not in known and key.partition(":")[0] in namespaces for key in keys)


def matches(rows, papers):
    """Prefer exact IDs. Title fallback must have a shared author and a unique candidate."""
    known = {p["id"]: identities(p) for p in papers}
    owners = defaultdict(set)
    for pid, keys in known.items():
        for key in keys:
            owners[key].add(pid)
    titles = defaultdict(list)
    for paper in papers:
        titles[normalized_title(paper["title"])].append(paper)
    if not isinstance(rows, list) or not rows:
        raise ValueError("Incomplete edition")
    found = defaultdict(set)
    for row in rows:
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("status"), str)
            or not isinstance(row.get("track", ""), str)
        ):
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
        if row.get("track", "").strip().casefold() not in {"main", "main track"}:
            continue
        keys = [
            key
            for field in ("openreview", "site", "doi", "arxiv", "pdf", "oa", "proceeding")
            if (key := identifier_key(row.get(field), "openreview" if field == "openreview" else None))
        ]
        ids = {pid for key in keys for pid in owners.get(key, ())}
        if not ids and not isinstance(row.get("title"), str):
            raise ValueError("Missing edition title")
        if not ids and (candidates := titles.get(normalized_title(row["title"]))):
            if not isinstance(row.get("author"), str):
                raise ValueError("Missing edition authors")
            authors = {normalized_title(a) for a in row["author"].split(";")} - {""}
            ids = {p["id"] for p in candidates if authors.intersection(map(normalized_title, p["authors"]))}
        if len(ids) == 1:
            pid = ids.pop()
            if not conflicts(keys, known[pid]):
                source = next((identifier_url(k) for k in keys if k.startswith(("openreview:", "doi:"))), "")
                found[pid].add(source)
    return {pid: next(iter(urls)) for pid, urls in found.items() if len(urls) == 1}


def unpack(lead):
    """Older SQLite queues used a single string per conference."""
    if isinstance(lead, str):
        venue, year, *source = lead.split(maxsplit=2)
        return venue, int(year), source[0] if source else ""
    return lead["venue"], lead["year"], lead.get("source", "")


def recorded(paper, venue, year, source=""):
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
        links = publication_links({"publications": [pub], "resources": paper.get("resources", [])})
        if not links:
            continue
        if key := identifier_key(source):
            if conflicts([k for url in links if (k := identifier_key(url))], {key}):
                continue
        if any(not (identifier_key(url) or "").startswith("arxiv:") for url in links):
            return True
    return False


def discover(db, papers):
    """The Hub manifest gives per-file revisions and full JSON, including Git LFS editions."""
    errors = (OSError, HTTPError, ValueError)
    try:
        manifest = fetch(f"api/{DATASET}?blobs=true", MAX_TEXT_BYTES)
        if (
            not isinstance(manifest, dict)
            or not isinstance(manifest.get("sha"), str)
            or not isinstance(manifest.get("siblings"), list)
            or not all(
                isinstance(entry, dict) and isinstance(entry.get("rfilename"), str)
                for entry in manifest["siblings"]
            )
        ):
            raise ValueError("Invalid edition manifest")
        revision = manifest["sha"]
        if not re.fullmatch("[0-9a-f]{40}", revision) or not manifest["siblings"]:
            raise ValueError("Incomplete manifest")
        files = {entry["rfilename"]: entry for entry in manifest["siblings"]}
    except errors as exc:
        print(f"Paper Copilot manifest unavailable ({type(exc).__name__})", file=sys.stderr)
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
            signatures = sorted(
                (
                    p["id"],
                    normalized_title(p["title"]),
                    sorted(map(normalized_title, p["authors"])),
                    identities(p),
                )
                for p in eligible
            )
            if not isinstance(entry.get("blobId"), str) or type(entry.get("size")) is not int:
                raise ValueError("Missing edition metadata")
            version = digest([entry["blobId"], signatures])
            if cache.get("version") != version:
                if not 0 < entry["size"] <= MAX_EDITION_BYTES:
                    raise ValueError("Unsupported edition size")
                rows = fetch(f"{DATASET}/resolve/{revision}/{path}", entry["size"])
                cache = {"version": version, "matches": matches(rows, eligible)}
                with db:
                    save(db, key, cache)
        except errors as exc:
            print(f"Paper Copilot failed to read {path} ({type(exc).__name__})", file=sys.stderr)
            failed += 1
            continue
        for paper in eligible:
            pid = paper["id"]
            source = cache["matches"].get(pid)
            if source is not None and not recorded(paper, venue, year, source):
                leads[pid].append({"venue": venue, "year": year, "source": source})
    return dict(leads), failed
