"""Resource links shared by fresh Weekly scans and pending checkpoint entries."""

import re
from urllib.parse import urldefrag, urlsplit

from cwm.catalog.identifiers import identifier_key, paper_keys

GITHUB_NAV = {
    "contact",
    "enterprise",
    "features",
    "open-source",
    "resources",
    "security",
    "solutions",
    "topics",
}
HUB_NAV = {"blog", "collections", "docs", "inference", "join", "orgs", "papers", "settings", "tasks"}
# Project-page credits repeatedly seen in the checkpoint, not paper artifacts.
TEMPLATES = {
    "https://github.com/nerfies/nerfies.github.io",
    "https://github.com/eliahuhorwitz/academic-project-page-template",
}


def resource_key(url):
    url = urldefrag(url).url.rstrip("/")
    if re.fullmatch(r"https://github[.]com/[\w.-]+/[\w.-]+", url):
        return url.casefold().removesuffix(".git")
    return url


def release_links(text):
    links = set()
    for raw in re.findall(r'https://[^\s<>\[\]()"]+', text):
        try:
            url = urldefrag(raw.rstrip(".,;'}")).url.rstrip("/")
            parsed = urlsplit(url)
        except ValueError:
            continue
        host, path = parsed.hostname, parsed.path
        if host == "github.com":
            if not re.fullmatch(r"/[\w.-]+/[\w.-]+(?:/releases(?:/.*)?)?", path):
                continue
            if path.split("/")[1] in GITHUB_NAV or resource_key(url) in TEMPLATES:
                continue
        elif host == "huggingface.co":
            if not re.fullmatch(r"/(?:(?:datasets|spaces)/)?[\w.-]+/[\w.-]+", path):
                continue
            if path.split("/")[1] in HUB_NAV:
                continue
        elif host in {"api.github.com", "uploads.github.com"}:
            continue
        elif not (
            host in {"doi.org", "zenodo.org", "modelscope.cn"}
            or (host == "openreview.net" and path == "/forum")
            or re.search(r"dataset|weights|checkpoint|/releases/", path, re.I)
        ):
            continue
        links.add(url)
    return sorted(links)


def filter_changes(paper, changes):
    """Filter only website links. Preserve publication, access and other independent signals."""
    known = {resource_key(r["url"]) for r in paper.get("resources", [])}
    identifiers = paper_keys(paper)
    kept = {}
    for origin, values in changes.items():
        if not origin.startswith(("https://", "http://")):
            kept[origin] = values
            continue
        links = [
            url
            for url in release_links("\n".join(values))
            if resource_key(url) not in known and identifier_key(url) not in identifiers
        ]
        if links:
            kept[origin] = links
    return kept
