"""Bounded GitHub API access for intake, review and approval checks."""

import base64
import json
import os
import re
from contextlib import closing
from itertools import count
from urllib.parse import quote, urlencode

import urllib3

from cwm.catalog.yaml_source import MAX_FILE_BYTES
from cwm.errors import CwmError
from cwm.schema.common import REPOSITORY_NAME_PATTERN

REPO = re.compile(REPOSITORY_NAME_PATTERN)
LOGIN = re.compile(r"[A-Za-z0-9-]{1,39}\Z")
SHA = re.compile(r"^[a-f0-9]{40}\Z")
MAX_API_BYTES = 8 * 1024 * 1024


def automated_title(scope: str, subject: str) -> str:
    return f"bot({scope}): {' '.join(subject.split())}"


class GitHubError(CwmError):
    """A safe operational or validation error from GitHub access."""


class GitHubRequestError(GitHubError):
    def __init__(self, method, status):
        self.status = status
        super().__init__(f"GitHub {method} failed (HTTP {status})")


def github_token():
    return os.getenv("GITHUB_TOKEN", "").strip()


class GitHub:
    """Small REST client; credentials are sent exclusively to api.github.com."""

    def __init__(self, repository=None, token=None):
        if token is None:
            token = github_token()
        if repository is not None and not REPO.fullmatch(repository):
            raise GitHubError("Invalid repository name")
        if not token:
            raise GitHubError("GitHub token is unavailable")
        self.repository = repository
        self._token = token
        self._pool = urllib3.PoolManager(timeout=25, retries=False)

    def repo(self, suffix="", repository=None):
        name = repository or self.repository
        if not name or not REPO.fullmatch(name):
            raise GitHubError("Invalid repository name")
        return "/repos/" + name + suffix

    def request(self, method, path, data=None, params=None, allow_404=False, anonymous=False):
        if (
            not path.startswith("/")
            or path.startswith("//")
            or any(c in path for c in ("?", "#", "\\", "\r", "\n"))
        ):
            raise GitHubError("Invalid API path")
        url = "https://api.github.com" + path + ("?" + urlencode(params) if params else "")
        if anonymous and method != "GET":
            raise GitHubError("Anonymous GitHub requests are read-only")
        headers = {"Accept": "application/vnd.github+json"}
        if not anonymous:
            headers["Authorization"] = "Bearer " + self._token
        try:
            with closing(
                self._pool.request(
                    method, url, headers=headers, json=data, redirect=False, preload_content=False
                )
            ) as response:
                if allow_404 and response.status == 404:
                    return None
                if not 200 <= response.status < 300:
                    raise GitHubRequestError(method, response.status)
                raw = response.read(MAX_API_BYTES + 1)
                if len(raw) > MAX_API_BYTES:
                    raise GitHubError("GitHub response exceeds the size limit")
                return json.loads(raw) if raw else None
        except (urllib3.exceptions.HTTPError, OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise GitHubError(f"GitHub {method} failed ({type(exc).__name__})") from exc

    def get(self, path, params=None, allow_404=False):
        return self.request("GET", path, params=params, allow_404=allow_404)

    def get_public(self, path, params=None):
        return self.request("GET", path, params=params, anonymous=True)

    def post(self, path, data):
        return self.request("POST", path, data=data)

    def patch(self, path, data):
        return self.request("PATCH", path, data=data)

    def iter_items(self, path, params=None, *, key=None):
        for page in count(1):
            batch = self.get(path, {**(params or {}), "per_page": 100, "page": page})
            if key and isinstance(batch, dict):
                batch = batch.get(key)
            if not isinstance(batch, list):
                raise GitHubError("Unexpected GitHub list response")
            yield from batch
            if len(batch) < 100:
                return

    def pages(self, path, params=None, max_items=1000, *, key=None):
        result = []
        for item in self.iter_items(path, params, key=key):
            if len(result) >= max_items:
                raise GitHubError("GitHub list exceeds the configured limit")
            result.append(item)
        return result

    def open_pulls(self):
        return self.iter_items(self.repo("/pulls"), {"state": "open", "base": "main"})

    def pull(self, number):
        if type(number) is not int or number <= 0:
            raise GitHubError("Invalid pull request number")
        return self.get(self.repo(f"/pulls/{number}"))

    def repository_info(self):
        return self.get(self.repo())

    def permission(self, login):
        if not LOGIN.fullmatch(login or ""):
            return None
        value = self.get(self.repo("/collaborators/" + quote(login, safe="") + "/permission"), allow_404=True)
        return value.get("permission") if isinstance(value, dict) else None

    def comments(self, number):
        return self.pages(self.repo(f"/issues/{number}/comments"), max_items=1000)

    def reviews(self, number):
        return self.pages(self.repo(f"/pulls/{number}/reviews"), max_items=1000)


def _tree(client, repository, tree_sha, anonymous=False):
    if not SHA.fullmatch(tree_sha or ""):
        raise GitHubError("Invalid Git tree SHA")
    read = client.get_public if anonymous else client.get
    response = read(client.repo("/git/trees/" + tree_sha, repository))
    if (
        response.get("sha") != tree_sha
        or response.get("truncated")
        or not isinstance(response.get("tree"), list)
    ):
        raise GitHubError("Incomplete or inconsistent Git tree")
    entries = response["tree"]
    result = {entry["path"]: entry for entry in entries}
    if len(result) != len(entries):
        raise GitHubError("Duplicate Git tree paths")
    return result


def paper_tree(client, repository, commit_sha, anonymous=False):
    if not SHA.fullmatch(commit_sha or ""):
        raise GitHubError("Invalid Git commit SHA")
    read = client.get_public if anonymous else client.get
    commit = read(client.repo("/git/commits/" + commit_sha, repository))
    if commit.get("sha") != commit_sha:
        raise GitHubError("Git commit SHA mismatch")
    entries = _tree(client, repository, (commit.get("tree") or {}).get("sha"), anonymous)
    for part in ("data", "papers"):
        directory = entries.get(part, {})
        if directory.get("type") != "tree" or directory.get("mode") != "040000":
            raise GitHubError("Paper directory is not an ordinary Git tree")
        entries = _tree(client, repository, directory.get("sha"), anonymous)
    return entries


def head_paper_tree(client, head):
    """Read immutable proposed paper paths with repository-scoped credentials."""
    repository = (head.get("repo") or {}).get("full_name", "")
    if not REPO.fullmatch(repository):
        raise GitHubError("Missing or invalid PR head repository")
    sha = head.get("sha")
    try:
        return paper_tree(client, repository, sha), repository, False
    except GitHubRequestError as exc:
        if (
            exc.status not in (403, 404)
            or not client.repository
            or repository.casefold() == client.repository.casefold()
        ):
            raise
    try:
        return paper_tree(client, client.repository, sha), client.repository, False
    except GitHubRequestError as exc:
        if exc.status not in (403, 404) or head["repo"].get("private") is not False:
            raise
    return paper_tree(client, repository, sha, True), repository, True


def paper_blob(client, repository, entry, expected_sha, anonymous=False):
    if (
        entry.get("type") != "blob"
        or entry.get("mode") != "100644"
        or entry.get("sha") != expected_sha
        or not SHA.fullmatch(expected_sha or "")
        or type(entry.get("size")) is not int
        or not 0 <= entry["size"] <= MAX_FILE_BYTES
    ):
        raise GitHubError("Paper file is not a bounded ordinary Git blob")
    read = client.get_public if anonymous else client.get
    blob = read(client.repo("/git/blobs/" + expected_sha, repository))
    if blob.get("encoding") != "base64" or not isinstance(blob.get("content"), str):
        raise GitHubError("Expected base64 Git blob content")
    try:
        content = base64.b64decode("".join(blob["content"].split()), validate=True)
    except ValueError as exc:
        raise GitHubError("Invalid Git blob encoding") from exc
    if blob.get("sha") != expected_sha:
        raise GitHubError("Git blob content does not match the requested revision")
    if len(content) != entry["size"]:
        raise GitHubError("Git blob content size mismatch")
    return content


def human_writer(client, login):
    if not LOGIN.fullmatch(login or ""):
        return False
    user = client.get("/users/" + login, allow_404=True)
    return (
        isinstance(user, dict)
        and user.get("type") == "User"
        and str(user.get("login", "")).casefold() == login.casefold()
        and client.permission(login) in ("admin", "maintain", "write")
    )
