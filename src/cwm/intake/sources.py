"""Shared metadata parsing and incremental harvest transport."""

import re
import unicodedata
import urllib.parse
import xml.etree.ElementTree as ET
from contextlib import closing
from datetime import date

import urllib3

from cwm.catalog.identifiers import normalize_identifier

NS = {"a": "http://www.w3.org/2005/Atom", "o": "http://a9.com/-/spec/opensearch/1.1/"}


def normalized_title(title):
    return re.sub(r"[^\w]+", "", unicodedata.normalize("NFKC", title).casefold())


def canonical_arxiv(value):
    normalized = normalize_identifier(value, "arxiv")
    return normalized[1] if normalized else None


def parse_atom(data):
    root = ET.fromstring(data)
    result = []
    for e in root.findall("a:entry", NS):
        link = e.findtext("a:id", default="", namespaces=NS)
        arxiv = canonical_arxiv(link)
        if not arxiv:
            raise ValueError("arXiv returned an error entry or unsupported ID: " + link[:150])
        title = " ".join(e.findtext("a:title", default="", namespaces=NS).split())
        published = e.findtext("a:published", default="", namespaces=NS)
        if not title or not published:
            raise ValueError("arXiv entry is missing its title or first submission date")
        first_submission = date.fromisoformat(published[:10]).isoformat()
        publication = {"type": "preprint", "arxiv": arxiv, "date": first_submission}
        updated = e.findtext("a:updated", default="", namespaces=NS)
        if updated:
            publication["updated"] = date.fromisoformat(updated[:10]).isoformat()
            if publication["updated"] < first_submission:
                raise ValueError("arXiv update predates the first submission")
        source_path = urllib.parse.unquote(urllib.parse.urlsplit(link).path)
        if version := re.search(r"(v[1-9][0-9]*)(?:\.pdf)?/?$", source_path):
            publication["version"] = version.group(1)
        result.append(
            {
                "id": "arxiv-" + arxiv,
                "publications": [publication],
                "title": title,
                "authors": [
                    a.findtext("a:name", default="", namespaces=NS) for a in e.findall("a:author", NS)
                ],
                "published": first_submission,
                "abstract": e.findtext("a:summary", default="", namespaces=NS),
                "url": "https://arxiv.org/abs/" + arxiv,
                "categories": [c.get("term") for c in e.findall("a:category", NS) if c.get("term")],
                "source_type": "arxiv",
            }
        )
    return result, int(root.findtext("o:totalResults", default=str(len(result)), namespaces=NS))


def fetch(url):
    """Read the fixed arXiv feed. Untrusted research URLs use SourceReader."""
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc != "oaipmh.arxiv.org" or parsed.path != "/oai":
        raise ValueError("Expected the fixed arXiv OAI feed")
    try:
        with closing(
            urllib3.request(
                "GET",
                url,
                timeout=40,
                redirect=False,
                preload_content=False,
                retries=urllib3.Retry(
                    total=2, backoff_factor=3, retry_after_max=300, status_forcelist={429, 500, 502, 503, 504}
                ),
            )
        ) as response:
            if response.status != 200:
                raise OSError(f"arXiv returned HTTP {response.status}")
            limit = 32 * 1024 * 1024
            data = response.read(limit + 1)
            if len(data) > limit:
                raise OSError("arXiv OAI response exceeds the size limit")
            return data
    except urllib3.exceptions.HTTPError as exc:
        raise OSError("arXiv unavailable") from exc
