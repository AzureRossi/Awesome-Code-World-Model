"""Exact, namespaced work identifiers and permanent catalog IDs."""

import hashlib
import re
import unicodedata
from urllib.parse import parse_qs, quote, unquote

from cwm.catalog import CatalogIssue, paper_file

KINDS = ("arxiv", "doi", "openreview")
ARXIV = re.compile(
    r"([0-9]{4}\.[0-9]{4,5}|[a-z][a-z0-9.-]*/[0-9]{7})(?:v[1-9][0-9]*)?", re.IGNORECASE | re.ASCII
)
DOI = re.compile(r"10\.[0-9]{4,9}/[^\s\x00-\x1f\x7f]+", re.IGNORECASE)
OPENREVIEW = re.compile(r"[A-Za-z0-9_-]+")
URL = re.compile(
    r"(https?)://([a-z0-9.-]+)(?::([0-9]+))?(/[^?#]*)?(?:\?([^#]*))?(?:#.*)?", re.IGNORECASE | re.ASCII
)


def normalize_identifier(value, kind=None):
    """Return (namespace, canonical value), or None for an unrecognized identifier."""
    if not isinstance(value, str):
        return None
    value = value.strip()
    prefix, separator, rest = value.partition(":")
    if separator and prefix.lower() in KINDS:
        if kind and kind != prefix.lower():
            return None
        kind, value = prefix.lower(), rest.strip()
    if any(character.isspace() or ord(character) < 32 for character in value):
        return None
    if value.lower().startswith(("http:", "https:")):
        match = URL.fullmatch(value)
        if not match or "\\" in value:
            return None
        scheme, host, port, path, query = match.groups()
        host, path = host.lower(), path or "/"
        if port is not None and port.lstrip("0") != ("443" if scheme.lower() == "https" else "80"):
            return None
        if re.search(r"%(?![0-9a-fA-F]{2})", path):
            return None
        try:
            if any(unquote(part, errors="strict") in (".", "..") for part in path.split("/")):
                return None
            if host in ("arxiv.org", "www.arxiv.org", "export.arxiv.org") and kind in (None, "arxiv"):
                match = re.fullmatch(
                    r"/(?:abs|pdf|html)/(.+?)/?", unquote(path, errors="strict"), re.IGNORECASE
                )
                if not match:
                    return None
                kind, value = "arxiv", re.sub(r"\.pdf$", "", match[1], flags=re.IGNORECASE)
            elif host in ("doi.org", "dx.doi.org", "www.doi.org") and kind in (None, "doi"):
                kind, value = "doi", unquote(path[1:], errors="strict")
            elif host in ("openreview.net", "www.openreview.net") and kind in (None, "openreview"):
                if path.removesuffix("/") not in ("/forum", "/pdf", "/attachment", "/revisions"):
                    return None
                ids = parse_qs(query or "", keep_blank_values=True).get("id", [])
                if len(ids) != 1:
                    return None
                kind, value = "openreview", ids[0]
            else:
                return None
        except (ValueError, UnicodeError):
            return None
    if any(character.isspace() or ord(character) < 32 for character in value):
        return None
    if kind in (None, "arxiv") and (match := ARXIV.fullmatch(value)):
        return "arxiv", match[1].lower()
    if kind in (None, "doi") and DOI.fullmatch(value):
        return "doi", value.lower()
    if kind == "openreview" and OPENREVIEW.fullmatch(value):
        return "openreview", value
    return None


def identifier_key(value, kind=None):
    normalized = normalize_identifier(value, kind)
    return ":".join(normalized) if normalized else None


def identifier_url(key):
    kind, value = key.split(":", 1)
    if kind == "arxiv":
        return "https://arxiv.org/abs/" + quote(value, safe="/")
    if kind == "doi":
        if any(part in (".", "..") for part in value.split("/")):
            prefix, suffix = value.split("/", 1)
            return "https://doi.org/" + prefix + "/" + quote(suffix, safe="")
        return "https://doi.org/" + quote(value, safe="/")
    if kind == "openreview":
        return "https://openreview.net/forum?id=" + quote(value, safe="")
    return ""


def identifier_fields(record, path=""):
    """Walk explicit identity fields, without inferring identity from resource links."""
    if not isinstance(record, dict):
        return
    identifiers = record.get("identifiers")
    identifiers = identifiers if isinstance(identifiers, dict) else {}
    for kind in KINDS:
        if record.get(kind) is not None:
            yield kind, record[kind], f"{path}{kind}"
        values = identifiers.get(kind, [])
        if isinstance(values, list):
            for i, value in enumerate(values):
                yield kind, value, f"{path}identifiers.{kind}.{i}"


def paper_identifier_fields(paper):
    yield from identifier_fields({"identifiers": paper.get("identifiers")})
    publications = paper.get("publications", [])
    if isinstance(publications, list):
        for i, publication in enumerate(publications):
            yield from identifier_fields(publication, f"publications.{i}.")


def paper_keys(paper):
    return sorted(
        {key for kind, value, _ in paper_identifier_fields(paper) if (key := identifier_key(value, kind))}
    )


def reference_keys(reference):
    return sorted(
        {key for kind, value, _ in identifier_fields(reference) if (key := identifier_key(value, kind))}
    )


def collect_identifiers(papers):
    """Collect maps and diagnostics together; ambiguous keys never resolve."""

    def issue(identifier, field, code, message):
        return CatalogIssue(
            paper_file(identifier), field, code, message, "Review the stable work identifiers."
        )

    owners, by_id, citation_keys, issues = {}, {}, {}, []
    for paper in sorted(papers, key=lambda p: p["id"]):
        identifier = paper["id"]
        if identifier in by_id:
            issues.append(issue(identifier, "id", "duplicate", f"Duplicate paper ID: {identifier}"))
        citation = identifier.replace("-", "")
        previous = citation_keys.setdefault(citation, identifier)
        if previous != identifier:
            issues.append(
                issue(identifier, "id", "citation_key", f"BibTeX key collides with {previous}: {citation}")
            )
        keys = set()
        for kind, value, field in paper_identifier_fields(paper):
            key = identifier_key(value, kind)
            if not key:
                issues.append(issue(identifier, field, "identifier", f"Invalid {kind} identifier: {value}"))
                continue
            if key in keys:
                issues.append(issue(identifier, field, "duplicate", f"Repeated work identifier: {key}"))
            keys.add(key)
            records = owners.setdefault(key, {})
            records.setdefault(identifier, field)
        by_id[identifier] = sorted(keys)
    by_external = {}
    for key, records in sorted(owners.items()):
        if len(records) == 1:
            by_external[key] = next(iter(records))
        else:
            for identifier, field in records.items():
                issues.append(
                    issue(
                        identifier,
                        field,
                        "duplicate",
                        f"Duplicate external identifier {key}: {', '.join(records)}",
                    )
                )
    return {"by_external": by_external, "by_id": by_id}, issues


def identifier_index(papers):
    index, issues = collect_identifiers(papers)
    if issues:
        raise ValueError(issues[0].message)
    return index


def resolve_reference(reference, by_external):
    targets = {by_external[key] for key in reference_keys(reference) if key in by_external}
    if len(targets) > 1:
        raise ValueError("Reference identifiers identify different indexed papers")
    return next(iter(targets), None)


def preferred_publication(paper):
    publications = paper.get("publications", [])
    return publications[0] if publications else {}


def preferred_identifier(paper, kind):
    for publication in paper.get("publications", []):
        for namespace, value, _ in identifier_fields(publication):
            if namespace == kind and (normalized := normalize_identifier(value, kind)):
                return normalized[1]
    for value in paper.get("identifiers", {}).get(kind, []):
        if normalized := normalize_identifier(value, kind):
            return normalized[1]
    return None


def publication_url(record, resources=()):
    keys = [key for kind, value, _ in identifier_fields(record) if (key := identifier_key(value, kind))]
    for kind in ("doi", "openreview", "arxiv"):
        for key in keys:
            if key.startswith(kind + ":"):
                return identifier_url(key)
    if record.get("source"):
        return record["source"]
    return next(
        (r["url"] for r in resources if r.get("id") == record.get("resource") and record.get("resource")), ""
    )


def primary_url(paper):
    resources = paper.get("resources", [])
    preferred = publication_url(preferred_publication(paper), resources)
    if preferred:
        return preferred
    return next(
        (resource["url"] for resource in resources if resource["kind"] == "paper"),
        paper["verification"]["source"],
    )


def publication_links(paper):
    """All citation entry points, with URL identity deduplicated."""
    links = []
    resources = paper.get("resources", [])
    for publication in paper.get("publications", []):
        url = publication_url(publication, resources)
        if url:
            links.append(url)
        if publication.get("source"):
            links.append(publication["source"])
    links.extend(identifier_url(key) for key in paper_keys(paper))
    return list(dict.fromkeys(links))


def new_paper_id(short_title, title, keys, occupied):
    """Allocate a readable permanent slug, using a stable identifier for collisions."""

    def slug(text):
        ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
        return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")

    abbreviation = short_title or title.split(":", 1)[0]
    candidate = slug(abbreviation)
    if len(candidate) > 50 or len(candidate.split("-")) > 5:
        candidate = ""
    stable = ""
    if keys:
        kind, value = sorted(keys)[0].split(":", 1)
        suffix = slug(value)
        stable = f"{kind}-{suffix}"
        if not suffix or len(stable) > 60:
            stable = kind + "-" + hashlib.sha256(value.encode()).hexdigest()[:12]
    fallback = "-".join(slug(title).split("-")[:5])[:50].strip("-")
    base = candidate or stable or fallback or "paper-" + hashlib.sha256(title.encode()).hexdigest()[:12]
    used = {identifier.replace("-", "") for identifier in occupied}
    if base.replace("-", "") not in used:
        return base
    if stable and stable != base and f"{base}-{stable}".replace("-", "") not in used:
        return f"{base}-{stable}"
    number = 2
    while f"{base}-{number}".replace("-", "") in used:
        number += 1
    return f"{base}-{number}"
