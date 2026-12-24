"""Bounded public research-source reads for model tools.

The child process runs this trusted module, with a stripped environment. A
wall-clock deadline also covers DNS, redirects and PDF parsing. It receives no
model or GitHub credentials.
"""

import json
import re
import subprocess
import sys
import time
from contextlib import contextmanager
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from threading import Lock
from urllib.parse import urlencode, urljoin, urlsplit

import urllib3

from cwm.net import (
    MAX_RESPONSE_BYTES,
    MAX_TEXT_BYTES,
    SourceError,
    download,
    public_response,
    read_response,
    source_proxies,
    source_url,
)

MAX_OUTPUT_BYTES = 12_000
MAX_PDF_PAGES = 80
_ARXIV_LOCK = Lock()
_next_arxiv = 0.0


class PageText(HTMLParser):
    def __init__(self, base_url):
        super().__init__()
        self.base_url = base_url
        self.hidden = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "template"):
            self.hidden += 1
        elif tag in ("p", "tr", "table", "h1", "h2", "h3", "h4", "section", "li"):
            self.parts.append("\n")
        elif tag in ("td", "th"):
            self.parts.append(" | ")
        elif tag == "a" and not self.hidden:
            href = dict(attrs).get("href")
            if href:
                try:
                    url = urljoin(self.base_url, href)
                    source_url(url)
                    self.parts.append(f" [Link: {url}] ")
                except ValueError:
                    pass

    def handle_endtag(self, tag):
        if tag in ("script", "style", "template"):
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def extract_pdf(data, find, offset=0):
    from pypdf import PdfReader

    reader = PdfReader(BytesIO(data))
    pages = []
    total = 0
    for i, page in enumerate(reader.pages[:MAX_PDF_PAGES], 1):
        text = (page.extract_text() or "")[:60_000]
        total += len(text)
        pages.append(f"\n[PDF page {i}]\n{text}")
        if total >= 200_000 or not find and total >= offset + 18_000:
            break
    return "\n".join(pages), len(pages) < len(reader.pages)


def output_text(text, find, offset=0):
    lines = [" ".join(line.split()) for line in text.splitlines() if line.strip()]
    text = "\n".join(lines)
    if find:
        position = text.casefold().find(find.casefold())
        if position < 0:
            raise SourceError("Search term not found in fetched source")
        text = text[max(0, position - 2000) :]
    encoded = text[offset:].encode("utf-8")
    if not encoded:
        raise SourceError("No readable source text")
    return encoded[:MAX_OUTPUT_BYTES].decode("utf-8", errors="ignore"), len(encoded) > MAX_OUTPUT_BYTES


def worker(request):
    operation, limit = request["operation"], request["limit"]
    query = request.get("query", "")
    if operation == "search_github":
        url = "https://api.github.com/search/repositories?" + urlencode({"q": query, "per_page": 5})
    elif operation == "search_publications":
        url = "https://api.crossref.org/works?" + urlencode({"query.bibliographic": query, "rows": 5})
    elif operation in ("search_models", "search_datasets"):
        url = (
            "https://huggingface.co/api/"
            + operation.removeprefix("search_")
            + "?"
            + urlencode({"search": query, "limit": 5})
        )
    elif operation == "inspect":
        url = request["url"]
    else:
        raise SourceError("Unsupported research tool")
    final_url, data, content_type, pdf, truncated = download(url, limit)
    result = {
        "status": "ok",
        "requested_url": url,
        "url": final_url,
        "bytes": len(data),
        "limited": truncated,
    }
    if operation.startswith("search_"):
        if truncated:
            raise SourceError("Incomplete search response")
        raw = json.loads(data)
        if operation == "search_github":
            rows, fields = raw["items"], ("full_name", "html_url", "description")
        elif operation == "search_publications":
            rows, fields = (
                raw["message"]["items"],
                ("title", "author", "DOI", "URL", "container-title", "type", "published"),
            )
        else:
            rows, fields = raw, ("id", "author", "private", "gated")
        text = json.dumps(
            [{field: row.get(field) for field in fields} for row in rows[:5]], ensure_ascii=False
        )
        result["text"], limited = output_text(text, "")
        result["limited"] |= limited
        return result
    find = request.get("find", "")
    offset = request.get("offset", 0)
    if pdf:
        if truncated:
            raise SourceError("PDF exceeds the download budget")
        text, limited = extract_pdf(data, find, offset)
        result["limited"] |= limited
    else:
        text = data.decode("utf-8", errors="replace")
        if "html" in content_type:
            parser = PageText(final_url)
            parser.feed(text)
            text = " ".join(parser.parts)
    result["text"], limited = output_text(text, find, offset)
    if limited:
        result["next_offset"] = offset + len(result["text"])
    result["limited"] |= limited
    result["location"] = f"Text near: {find}" if find else "PDF opening pages" if pdf else "Page text"
    return result


def run_child(request, timeout):
    host = urlsplit(request.get("url", "")).hostname
    if host not in {"arxiv.org", "www.arxiv.org", "export.arxiv.org"}:
        return _run_child(request, timeout)
    with arxiv_slot(timeout) as remaining:
        return _run_child(request, remaining)


@contextmanager
def arxiv_slot(timeout):
    global _next_arxiv
    # Atom and paper reads share a single connection slot within their existing deadlines.
    deadline = time.monotonic() + timeout
    if not _ARXIV_LOCK.acquire(timeout=timeout):
        raise subprocess.TimeoutExpired("arXiv", timeout)
    try:
        if _next_arxiv >= deadline:
            raise subprocess.TimeoutExpired("arXiv", timeout)
        delay = _next_arxiv - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        now = time.monotonic()
        if now >= deadline:
            raise subprocess.TimeoutExpired("arXiv", timeout)
        _next_arxiv = now + 3.2
        yield deadline - now
    finally:
        _ARXIV_LOCK.release()


def _run_child(request, timeout):
    env = {"LANG": "C.UTF-8"}
    env.update({f"{key}_proxy": value for key, value in source_proxies().items()})
    result = subprocess.run(
        [sys.executable, "-I", str(Path(__file__).resolve()), "--worker"],
        input=json.dumps(request),
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        timeout=timeout,
        env=env,
        check=True,
    )
    return json.loads(result.stdout)


def fetch_arxiv_atom(url):
    """Read deterministic arXiv intake metadata, without credentialed redirects."""
    parsed = source_url(url)
    if parsed.hostname != "export.arxiv.org" or parsed.path != "/api/query":
        raise SourceError("Unsupported arXiv metadata endpoint")
    try:
        with arxiv_slot(20) as remaining:
            timeout = urllib3.Timeout(total=remaining, connect=10, read=10)
            with public_response(url, timeout=timeout) as response:
                data, incomplete = read_response(response, MAX_TEXT_BYTES + 1)
                if incomplete or len(data) > MAX_TEXT_BYTES:
                    raise SourceError("Incomplete Atom response")
                return data
    except (ValueError, OSError, urllib3.exceptions.HTTPError, subprocess.TimeoutExpired) as exc:
        raise ValueError(f"arXiv metadata unavailable ({failure_reason(exc)})") from exc


def failure_reason(exc):
    """Expose actionable categories without forwarding URLs or arbitrary library errors."""
    if isinstance(exc, (TimeoutError, urllib3.exceptions.TimeoutError, subprocess.TimeoutExpired)):
        return "timeout"
    if isinstance(exc, json.JSONDecodeError):
        return "invalid JSON"
    if isinstance(exc, (OSError, urllib3.exceptions.HTTPError)):
        return "network error"
    if isinstance(exc, SourceError):
        return str(exc)
    if isinstance(exc, ValueError):
        return "invalid source or response"
    return "source unavailable"


def inspected_evidence(lines, urls):
    """Each citation must name an exact source observed in this session."""
    return bool(lines) and all(
        (links := re.findall(r"https://[^\s<>]+", line)) and all(link.rstrip(".,;") in urls for link in links)
        for line in lines
    )


class SourceReader:
    """Per-review shared budget, with per-paper inspection observations."""

    def __init__(self, *, max_calls, max_bytes, deadline, transport=None):
        self.max_calls = max_calls
        self.remaining_bytes = max_bytes
        self.deadline = deadline
        self.calls = 0
        self.inspected_urls = set()
        self.failures = 0
        self._transport = transport or run_child
        self._lock = Lock()

    def _call(self, operation, **parameters):
        # Serialize tool execution so parallel requests cannot exceed one budget.
        with self._lock:
            remaining_time = self.deadline - time.monotonic()
            if self.calls >= self.max_calls or self.remaining_bytes <= 0 or remaining_time <= 0:
                self.failures += 1
                return {"status": "unavailable", "reason": "Research source budget exhausted"}
            self.calls += 1
            limit = min(
                self.remaining_bytes,
                MAX_RESPONSE_BYTES if operation == "inspect" else MAX_TEXT_BYTES,
            )
            self.remaining_bytes -= limit
            try:
                if "url" in parameters:
                    source_url(parameters["url"])
                for key in ("find", "query"):
                    if key in parameters and (
                        not isinstance(parameters[key], str)
                        or len(parameters[key]) > 300
                        or any(ord(c) < 32 for c in parameters[key])
                    ):
                        raise SourceError("Invalid tool query")
                result = self._transport(
                    {"operation": operation, "limit": limit, **parameters}, min(18, remaining_time)
                )
                if result["status"] == "unavailable":
                    self.failures += 1
                    return {"status": "unavailable", "reason": result.get("reason", "source unavailable")}
                if (
                    result["status"] != "ok"
                    or type(result["bytes"]) is not int
                    or not 0 <= result["bytes"] <= limit
                ):
                    raise SourceError("Source read failed")
                source_url(result["url"])
            except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as exc:
                # Failed workers may already have consumed their full allocation.
                self.failures += 1
                return {"status": "unavailable", "reason": failure_reason(exc)}
            self.remaining_bytes += limit - result["bytes"]
            if operation == "inspect":
                self.inspected_urls.update((parameters["url"], result["url"]))
            return result

    def fetch_url(self, url: str, find: str = "", offset: int = 0) -> str:
        """Read untrusted HTTPS text near a term. Continue with next_offset and the same URL and find."""
        if not 0 <= offset <= MAX_TEXT_BYTES:
            return json.dumps({"status": "invalid", "reason": "Invalid offset"})
        return self._tool("inspect", url=url, find=find, offset=offset)

    def search_github(self, query: str) -> str:
        """Search up to five public repository candidates; inspect the actual repository afterward."""
        return self._tool("search_github", query=query)

    def search_publications(self, title: str) -> str:
        """Find publication candidates from Crossref; inspect the actual publisher afterward."""
        return self._tool("search_publications", query=title)

    def search_huggingface(self, query: str, kind: str) -> str:
        """Search model or dataset cards, then inspect each relevant card."""
        if kind not in ("models", "datasets"):
            return json.dumps({"status": "invalid", "reason": "Use models or datasets as the search kind."})
        return self._tool("search_" + kind, query=query)

    def _tool(self, operation, **parameters):
        result = self._call(operation, **parameters)
        return json.dumps(
            {k: v for k, v in result.items() if k not in ("bytes", "requested_url")},
            ensure_ascii=False,
        )


def worker_main():
    # Restrict decompression/parser memory and CPU as an additional safeguard.
    try:
        import resource

        resource.setrlimit(resource.RLIMIT_CPU, (12, 13))
        if sys.platform.startswith("linux"):
            resource.setrlimit(resource.RLIMIT_AS, (768 * 1024 * 1024, 768 * 1024 * 1024))
    except (ImportError, OSError, ValueError):
        pass
    try:
        request = json.loads(sys.stdin.read(10_000))
        print(json.dumps(worker(request), ensure_ascii=False))
    except (ValueError, OSError, urllib3.exceptions.HTTPError, subprocess.TimeoutExpired) as exc:
        print(json.dumps({"status": "unavailable", "reason": failure_reason(exc)}))


if __name__ == "__main__":
    if sys.argv[1:] != ["--worker"]:
        sys.exit(2)
    worker_main()
