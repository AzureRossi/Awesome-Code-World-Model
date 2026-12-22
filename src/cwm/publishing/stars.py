"""Refresh public community snapshots independently of the source paper records."""

import json
import re
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import UTC, datetime
from itertools import batched
from pathlib import Path
from urllib.parse import urlsplit

import urllib3

from cwm.catalog.identifiers import preferred_identifier

GITHUB_API = "https://api.github.com/graphql"
HF_API = "https://huggingface.co/api/papers/"
HF_PAPERS = "https://huggingface.co/papers/"


def checked_at():
    return datetime.now(UTC).isoformat(timespec="seconds")


def repository_id(url):
    try:
        parsed = urlsplit(url)
        if parsed.port not in (None, 443):
            return None
    except ValueError:
        return None
    parts = parsed.path.strip("/").split("/")
    if (
        parsed.scheme != "https"
        or parsed.hostname != "github.com"
        or parsed.username is not None
        or len(parts) < 2
    ):
        return None
    owner, name = parts[:2]
    name = name.removesuffix(".git")
    if re.fullmatch(r"[A-Za-z0-9-]+", owner) and re.fullmatch(r"[A-Za-z0-9_.-]+", name):
        return owner.lower(), name.lower()
    return None


def repository_roles(paper):
    """Official implementation ownership requires explicit source-record evidence."""
    roles = {}
    for resource in paper.get("resources", []):
        repo = repository_id(resource["url"])
        if repo is None:
            continue
        role = resource.get("role", "unknown")
        if role == "official" and resource.get("kind") != "code":
            role = "unknown"
        roles.setdefault(repo, set()).add(role)
    result = {}
    for repo, values in roles.items():
        known = values & {"official", "third_party", "upstream"}
        result[repo] = next(iter(known)) if len(known) == 1 else "unknown"
    return result


def repositories(paper):
    return sorted(repository_roles(paper))


def fetch_stars(papers, token):
    repos = sorted({repo for paper in papers for repo in repositories(paper)})
    if not token or not repos:
        return {}
    aliases = [f"r{i}" for i in range(len(repos))]
    fields = [
        f"{alias}:repository(owner:{json.dumps(owner)},name:{json.dumps(name)})"
        "{nameWithOwner url stargazerCount isPrivate}"
        for alias, (owner, name) in zip(aliases, repos)
    ]
    try:
        with closing(
            urllib3.request(
                "POST",
                GITHUB_API,
                json={"query": "query { " + " ".join(fields) + " }"},
                headers={"Authorization": "Bearer " + token},
                timeout=35,
                redirect=False,
                retries=False,
                preload_content=False,
            )
        ) as response:
            if response.status != 200:
                return {}
            payload = json.loads(response.read(8 * 1024 * 1024))
        data = payload.get("data", {}) if isinstance(payload, dict) else {}
        if not isinstance(data, dict):
            return {}
    except (OSError, ValueError, urllib3.exceptions.HTTPError) as exc:
        print(f"GitHub stars unavailable ({type(exc).__name__}).", file=sys.stderr)
        return {}
    result = {}
    timestamp = checked_at()
    for alias, repo in zip(aliases, repos):
        row = data.get(alias)
        if not isinstance(row, dict):
            continue
        name, url, count = row.get("nameWithOwner"), row.get("url"), row.get("stargazerCount")
        correct_identity = isinstance(name, str) and name.casefold() == "/".join(repo)
        if correct_identity and row.get("isPrivate") is True:
            # An explicitly private repository must not be included in the public output.
            result[repo] = None
            continue
        if (
            row.get("isPrivate") is False
            and correct_identity
            and isinstance(url, str)
            and url.casefold() == "https://github.com/" + "/".join(repo)
            and valid_count(count)
        ):
            result[repo] = {
                "repository": name,
                "url": url,
                "stars": count,
                "checked_at": timestamp,
                "source": GITHUB_API,
            }
    print(
        f"GitHub stars: {sum(row is not None for row in result.values())}/{len(repos)} repositories resolved.",
        file=sys.stderr,
    )
    return result


def valid_count(value):
    return type(value) is int and value >= 0


def valid_timestamp(value):
    try:
        timestamp = datetime.fromisoformat(value)
        return timestamp.tzinfo is not None and timestamp <= datetime.now(UTC)
    except (TypeError, ValueError):
        return False


def hf_ids(papers):
    """Use stable paper identifiers, checking explicit HF links and recent IDs first."""
    result, priority = set(), set()
    for paper in papers:
        aid = preferred_identifier(paper, "arxiv")
        if not aid or not re.fullmatch(r"\d{4}\.\d{4,5}", aid):
            continue
        result.add(aid)
        links = [resource["url"] for resource in paper.get("resources", [])]
        if any(url.rstrip("/") == HF_PAPERS + aid for url in links):
            priority.add(aid)
    return sorted(priority, reverse=True) + sorted(result - priority, reverse=True)


def fetch_upvote(aid):
    source = HF_API + aid
    try:
        with closing(
            urllib3.request("GET", source, timeout=8, redirect=False, retries=False, preload_content=False)
        ) as response:
            if response.status in (401, 403, 429):
                return aid, None, "blocked"
            if response.status != 200:
                return aid, None, "missing" if response.status == 404 else "failed"
            row = json.loads(response.read(1024 * 1024))
    except (OSError, ValueError, urllib3.exceptions.HTTPError):
        return aid, None, "failed"
    if isinstance(row, dict) and row.get("id") == aid and valid_count(row.get("upvotes")):
        return (
            aid,
            {
                "arxiv": aid,
                "upvotes": row["upvotes"],
                "url": HF_PAPERS + aid,
                "source": source,
                "checked_at": checked_at(),
            },
            "ok",
        )
    return aid, None, "missing"


def fetch_upvotes(papers):
    """Read paper-level counts by exact identity, with small batches and early failure exit."""
    result = {}
    identifiers = hf_ids(papers)
    batch_size = 4
    attempted = 0
    # Anonymous Hub API quotas can vary. Stop on throttling and on an unavailable service.
    # https://huggingface.co/docs/hub/rate-limits
    with ThreadPoolExecutor(max_workers=batch_size) as pool:
        for group in batched(identifiers, batch_size):
            batch = list(pool.map(fetch_upvote, group))
            attempted += len(batch)
            for aid, row, status in batch:
                if status == "ok":
                    result[aid] = row
            statuses = {status for _, _, status in batch}
            if "blocked" in statuses or statuses == {"failed"}:
                print(
                    "Hugging Face refresh paused after blocked or failed requests; retaining dated snapshots.",
                    file=sys.stderr,
                )
                break
    print(
        f"Hugging Face upvotes: {len(result)} resolved, {attempted}/{len(identifiers)} arXiv IDs checked.",
        file=sys.stderr,
    )
    return result


def load_cache(path):
    """Accept only dated, source-identified public snapshots from the supported format."""
    if not path:
        return {}, {}
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return {}, {}
    if not isinstance(data, dict):
        return {}, {}
    github, hf = {}, {}
    raw = data.get("github", {})
    if isinstance(raw, dict):
        for key, row in raw.items():
            if not isinstance(row, dict):
                continue
            url = row.get("url")
            name = row.get("repository")
            repo = repository_id(url) if isinstance(url, str) else None
            if (
                repo
                and key == "/".join(repo)
                and isinstance(name, str)
                and name.casefold() == key
                and url.casefold() == "https://github.com/" + key
                and row.get("source") == GITHUB_API
                and valid_count(row.get("stars"))
                and valid_timestamp(row.get("checked_at"))
            ):
                github[repo] = {k: row[k] for k in ("repository", "url", "stars", "source", "checked_at")}
    raw = data.get("hf", {})
    if isinstance(raw, dict):
        for aid, row in raw.items():
            if (
                isinstance(row, dict)
                and re.fullmatch(r"\d{4}\.\d{4,5}", aid)
                and row.get("arxiv") == aid
                and row.get("source") == HF_API + aid
                and row.get("url") == HF_PAPERS + aid
                and valid_count(row.get("upvotes"))
                and valid_timestamp(row.get("checked_at"))
            ):
                hf[aid] = {k: row[k] for k in ("arxiv", "url", "upvotes", "source", "checked_at")}
    return github, hf


def save_cache(path, github, hf):
    if not path:
        return
    path = Path(path)
    tmp = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {"github": {"/".join(repo): row for repo, row in github.items()}, "hf": hf}
        with tempfile.NamedTemporaryFile(
            mode="w", prefix=path.name + ".", suffix=".tmp", dir=path.parent, delete=False
        ) as file:
            tmp = Path(file.name)
            json.dump(data, file, ensure_ascii=False, sort_keys=True, indent=2)
            file.write("\n")
        tmp.replace(path)
    except OSError as exc:
        print(f"Community cache could not be saved ({type(exc).__name__}).", file=sys.stderr)
    finally:
        if tmp is not None:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass


def enrich_stars(catalog, token, cache_path=None, include_hf=False):
    counts, upvotes = load_cache(cache_path)
    for repo, row in fetch_stars(catalog["papers"], token).items():
        if row is None:
            counts.pop(repo, None)
        else:
            counts[repo] = row
    if include_hf:
        upvotes.update(fetch_upvotes(catalog["papers"]))
    active = {repo for paper in catalog["papers"] for repo in repositories(paper)}
    counts = {repo: row for repo, row in counts.items() if repo in active}
    identifiers = set(hf_ids(catalog["papers"]))
    upvotes = {aid: row for aid, row in upvotes.items() if aid in identifiers}
    save_cache(cache_path, counts, upvotes)
    papers = []
    for paper in catalog["papers"]:
        roles = repository_roles(paper)
        matches = [{**counts[repo], "role": role} for repo, role in roles.items() if repo in counts]
        result = dict(paper)
        if "official" in roles.values():
            result["github_star_basis"] = "official"
        elif "unknown" in roles.values():
            result["github_star_basis"] = "associated"
        if matches:
            result["github_stars"] = sorted(matches, key=lambda r: (-r["stars"], r["repository"]))
        aid = preferred_identifier(paper, "arxiv")
        if include_hf and aid in upvotes:
            result["hf_upvotes"] = upvotes[aid]
        papers.append(result)
    signals = {
        "github": {"eligible_repositories": len(active), "snapshots": len(counts)},
    }
    if include_hf:
        signals["hf_upvotes"] = {"eligible_arxiv_ids": len(identifiers), "snapshots": len(upvotes)}
    return {**catalog, "papers": papers, "community_signals": signals}
