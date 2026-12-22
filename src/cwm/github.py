"""Bounded GitHub API access for intake, review and approval checks."""

import json
import os
import re
from contextlib import closing
from urllib.parse import quote, urlencode

import urllib3

REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z")
LOGIN = re.compile(r"[A-Za-z0-9-]{1,39}\Z")
MAX_API_BYTES = 8 * 1024 * 1024


class ReviewError(ValueError):
    """A safe operational or validation error for a PR review."""


class GitHubRequestError(ReviewError):
    def __init__(self, method, status):
        self.status = status
        super().__init__(f"GitHub {method} failed (HTTP {status})")


class GitHub:
    """Small REST client; credentials are sent exclusively to api.github.com."""

    def __init__(self, repository, token):
        if not isinstance(repository, str) or not REPO.fullmatch(repository):
            raise ReviewError("Invalid repository name")
        if not token:
            raise ReviewError("GitHub token is unavailable")
        self.repository = repository
        self._token = token
        self._pool = urllib3.PoolManager(timeout=25, retries=False)

    def repo(self, suffix="", repository=None):
        name = repository or self.repository
        if not REPO.fullmatch(name):
            raise ReviewError("Invalid repository name")
        return "/repos/" + name + suffix

    def request(self, method, path, data=None, params=None, allow_404=False, anonymous=False):
        if (
            not path.startswith("/")
            or path.startswith("//")
            or any(c in path for c in ("?", "#", "\\", "\r", "\n"))
        ):
            raise ReviewError("Invalid API path")
        url = "https://api.github.com" + path + ("?" + urlencode(params) if params else "")
        if anonymous and method != "GET":
            raise ReviewError("Anonymous GitHub requests are read-only")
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
                    raise ReviewError("GitHub response exceeds the size limit")
                return json.loads(raw) if raw else None
        except (urllib3.exceptions.HTTPError, OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ReviewError(f"GitHub {method} failed ({type(exc).__name__})") from None

    def get(self, path, params=None, allow_404=False):
        return self.request("GET", path, params=params, allow_404=allow_404)

    def get_public(self, path, params=None):
        return self.request("GET", path, params=params, anonymous=True)

    def post(self, path, data):
        return self.request("POST", path, data=data)

    def patch(self, path, data):
        return self.request("PATCH", path, data=data)

    def pages(self, path, params=None, max_items=1000, *, key=None):
        result = []
        for page in range(1, (max_items // 100) + 2):
            batch = self.get(path, {**(params or {}), "per_page": 100, "page": page})
            if key and isinstance(batch, dict):
                batch = batch.get(key)
            if not isinstance(batch, list):
                raise ReviewError("Unexpected GitHub list response")
            result.extend(batch)
            if len(result) > max_items:
                raise ReviewError("GitHub list exceeds the configured limit")
            if len(batch) < 100:
                return result
        raise ReviewError("GitHub pagination limit reached")

    def pull(self, number):
        if type(number) is not int or not 0 < number < 2**31:
            raise ReviewError("Invalid pull request number")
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

    def research_check(self, snap):
        rows = self.get(
            self.repo(f"/commits/{snap.head_sha}/check-runs"),
            {"check_name": "cwm/research", "app_id": os.environ["CWM_APP_ID"], "filter": "latest"},
        )["check_runs"]
        for check in rows:
            if (
                str(check["app"]["id"]) == os.environ["CWM_APP_ID"]
                and check["head_sha"] == snap.head_sha
                and check["external_id"] == f"{snap.number}:{snap.base_sha}"
            ):
                return check
        return None
