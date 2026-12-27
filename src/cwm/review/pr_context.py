"""Trusted, bounded GitHub PR data access for independent review.

Never check out a proposed revision. Git objects are fetched by their immutable
SHA, and only ordinary paper YAML files are parsed as research data.
"""

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote

from pydantic import Field

from cwm import ROOT, automation, git_head
from cwm.catalog.coverage import transition_errors
from cwm.catalog.json_source import digest
from cwm.catalog.loader import bounded_yaml, load_catalog
from cwm.catalog.taxonomy import placements
from cwm.catalog.validate import validate_catalog
from cwm.catalog.yaml_source import PaperDataError, regular_file
from cwm.github import (
    LOGIN,
    REPO,
    SHA,
    GitHubError,
    GitHubRequestError,
    head_paper_tree,
    human_writer,
    paper_blob,
    paper_tree,
)
from cwm.schema.common import PAPER_PATH, SourceModel

MAX_CHANGED_FILES = 300


def review_status_context(pr: int) -> str:
    return f"Paper review #{pr}"


def review_key(snap):
    """Bind research to its actual inputs, excluding unrelated papers and generated files."""
    paths = [".github", "src", "config", "data/taxonomy", "pyproject.toml", "uv.lock"]
    paths.extend(path for path in snap.paper_paths if PAPER_PATH.fullmatch(path))
    tree = subprocess.check_output(["git", "ls-tree", "-z", "HEAD", "--", *sorted(paths)], cwd=ROOT)
    return digest([tree.hex(), sorted(snap.paper_blobs), snap.suggestions, snap.contributor])


def latest_status(client, number, head):
    """Never fall back past a failed, pending or untrusted status."""
    statuses = client.pages(client.repo(f"/commits/{head}/statuses"))
    latest = next((s for s in statuses if s["context"] == review_status_context(number)), None)
    if latest and latest["creator"]["login"] == "github-actions[bot]":
        return latest
    return None


def revision_status(client, snap):
    latest = latest_status(client, snap.number, snap.head_sha)
    if latest:
        base = f"Base {snap.base_sha}"
        description = latest.get("description")
        # Pre-migration statuses remain valid only on their original head and base.
        if description == base or description == f"{base} inputs {review_key(snap)}":
            return latest
    return None


def current_review(client, snap):
    status = revision_status(client, snap)
    return status if status and status["state"] == "success" else None


def authorize(client, login, pr_author=None, allowlist=None):
    """Only explicitly trusted human owners/maintainers with live write access."""
    if not LOGIN.fullmatch(login or "") or login.casefold() == (pr_author or "").casefold():
        return False
    configured = automation.settings().review.maintainers if allowlist is None else allowlist
    allowed = {value.casefold() for value in configured}
    owner = client.repository_info().get("owner", {})
    if owner.get("type") == "User" and LOGIN.fullmatch(owner.get("login", "")):
        allowed.add(owner["login"].casefold())
    return login.casefold() in allowed and human_writer(client, login)


def original_contributor(client, pr):
    """Resolve the human behind an issue-generated draft, without trusting its body."""
    user = pr.get("user") or {}
    login = user.get("login", "")
    # Existing Actions-authored proposals still need independent approval.
    if user.get("type") == "Bot" and login not in {
        f"{automation.settings().review.submission_app}[bot]",
        "github-actions[bot]",
    }:
        return None
    if user.get("type") == "User" and LOGIN.fullmatch(login or ""):
        return login
    head = pr.get("head") or {}
    match = re.fullmatch(r"paper/issue-([1-9][0-9]*)", str(head.get("ref", "")))
    if (
        user.get("type") == "Bot"
        and not match
        and re.fullmatch(r"paper/intake-[a-z0-9-]+", head.get("ref", ""))
        and (head.get("repo") or {}).get("full_name", "").casefold() == client.repository.casefold()
    ):
        return login
    if (
        not match
        or user.get("type") != "Bot"
        or not isinstance(user.get("id"), int)
        or (head.get("repo") or {}).get("full_name", "").casefold() != client.repository.casefold()
    ):
        return None
    number = int(match[1])
    issue = client.get(client.repo(f"/issues/{number}"))
    author = (issue.get("user") or {}) if isinstance(issue, dict) else {}
    if (
        issue
        and issue.get("number") == number
        and "pull_request" not in issue
        and author.get("type") == "User"
        and LOGIN.fullmatch(author.get("login", ""))
        and type(author.get("id")) is int
        and author["id"] > 0
    ):
        return author["login"]
    return None


def trusted_base_matches(root, base_sha):
    if not SHA.fullmatch(base_sha or ""):
        return False
    try:
        return git_head(root) == base_sha
    except (OSError, subprocess.CalledProcessError):
        return False


class ReviewRevision(SourceModel):
    pr_number: int = Field(gt=0)
    head_sha: str = Field(pattern=SHA)
    base_sha: str = Field(pattern=SHA)


@dataclass
class Snapshot:
    repository: str
    number: int
    head_sha: str
    base_sha: str
    head_repo: str
    head_ref: str
    base_ref: str
    author: str
    state: str
    draft: bool
    mixed: bool = False
    proposals: list = field(default_factory=list)
    invalid: list = field(default_factory=list)
    paper_paths: list = field(default_factory=list)
    paper_blobs: list = field(default_factory=list)
    suggestions: str = ""
    nominations: dict = field(default_factory=dict)
    contributor: str | None = None

    @property
    def contributor_login(self):
        return self.contributor or self.author

    @property
    def context(self):
        return ReviewRevision(pr_number=self.number, head_sha=self.head_sha, base_sha=self.base_sha)


def live_base(client, branch):
    # A PR's base.sha can lag the branch tip even on an open PR.
    ref = client.get(client.repo("/git/ref/heads/" + quote(branch, safe="/")))
    sha = ref["object"]["sha"]
    if not SHA.fullmatch(sha):
        raise GitHubError("Invalid target branch revision")
    return sha


def same_revision(client, snap):
    live = client.pull(snap.number)
    return (
        live.get("state") == "open"
        and live.get("head", {}).get("sha") == snap.head_sha
        and live.get("draft") == snap.draft
        and live.get("base", {}).get("ref") == snap.base_ref
        and live_base(client, snap.base_ref) == snap.base_sha
        and (live.get("base", {}).get("repo") or {}).get("full_name", "").casefold()
        == snap.repository.casefold()
    )


def check_merge_base(client, result, head, files, root):
    modified = [item["filename"] for item in files if item["status"] == "modified"]
    if not modified:
        return
    # GitHub's PR diff is relative to its merge base. Never overwrite a
    # paper changed independently on the target branch after that base.
    suffix = f"/compare/{result.base_sha}...{result.head_sha}"
    try:
        comparison = client.get(client.repo(suffix), {"per_page": 1})
    except GitHubRequestError as exc:
        if exc.status not in (403, 404) or result.head_repo.casefold() == client.repository.casefold():
            raise
        try:
            comparison = client.get(client.repo(suffix, result.head_repo), {"per_page": 1})
        except GitHubRequestError as fork_error:
            if fork_error.status not in (403, 404) or (head.get("repo") or {}).get("private") is not False:
                raise
            comparison = client.get_public(client.repo(suffix, result.head_repo), {"per_page": 1})
    merge_base = (comparison.get("merge_base_commit") or {}).get("sha")
    if not isinstance(merge_base, str) or not SHA.fullmatch(merge_base):
        raise GitHubError("Cannot establish the PR merge base; update the branch from current main")
    if merge_base != result.base_sha:
        previous_entries = paper_tree(client, client.repository, merge_base)
        current_entries = paper_tree(client, client.repository, result.base_sha)
        for path in modified:
            previous = previous_entries.get(Path(path).name, {})
            source = root / path
            if not regular_file(source):
                result.invalid.append(f"{path}: current base paper is missing or not an ordinary file")
                continue
            current_blob = current_entries.get(source.name, {}).get("sha")
            if (
                previous.get("type") != "blob"
                or previous.get("mode") != "100644"
                or previous.get("sha") != current_blob
            ):
                result.invalid.append(
                    f"{path}: the accepted paper changed after the PR merge base; update the proposal against current main"
                )


def inspect_proposals(client, result, head, paper_files, old):
    entries, git_repo, anonymous = head_paper_tree(client, head)
    for item in paper_files:
        path = item["filename"]
        paper_id = Path(path).stem
        before = old.get(paper_id)
        try:
            if (item["status"] == "added") != (before is None):
                raise GitHubError("This paper path conflicts with the current base revision")
            content = paper_blob(
                client, git_repo, entries.get(f"{paper_id}.yaml", {}), item.get("sha"), anonymous
            )
            after = bounded_yaml(content)
            if after.get("id") != paper_id:
                raise GitHubError("Paper ID must match the permanent filename")
            result.invalid.extend(
                f"{path}: {message}" for message in transition_errors(before, after, allow_draft=result.draft)
            )
            prior = {
                (kind, owner.get("id"), row["node"]): row for kind, owner, row, _ in placements(before or {})
            }
            for kind, owner, row, _ in placements(after):
                if prior.get((kind, owner.get("id"), row["node"])) != row:
                    result.nominations.setdefault(paper_id, []).append(
                        {
                            "node": row["node"],
                            "reason": row.get("reason", "")[:500],
                            **({"object": f"{kind}/{owner['id']}"} if kind else {}),
                        }
                    )
            result.proposals.append({"paper_id": paper_id, "path": path, "before": before, "after": after})
        except (GitHubError, PaperDataError) as exc:
            result.invalid.append(f"{path}: {str(exc)[:500]}")


def snapshot(client, number, *, root=ROOT, inspect=True):
    """Use the trusted checkout for the base and API blobs for proposed YAML."""
    root = Path(root)
    pr = client.pull(number)
    head, base = pr.get("head", {}), pr.get("base", {})
    head_repo = (head.get("repo") or {}).get("full_name", "")
    base_repo = (base.get("repo") or {}).get("full_name", "")
    if (
        pr.get("number") != number
        or not SHA.fullmatch(head.get("sha", ""))
        or not SHA.fullmatch(base.get("sha", ""))
        or not REPO.fullmatch(head_repo)
        or base_repo.casefold() != client.repository.casefold()
    ):
        raise GitHubError("Invalid or inaccessible PR revision")
    result = Snapshot(
        client.repository,
        number,
        head["sha"],
        base["sha"],
        head_repo,
        head.get("ref", ""),
        base.get("ref", ""),
        (pr.get("user") or {}).get("login", ""),
        pr.get("state", ""),
        bool(pr.get("draft")),
    )
    # Only the optional nomination section is research context, never authorization.
    section = re.search(r"(?ims)^## Taxonomy[^\n]*\n(.*?)(?=^## |\Z)", pr.get("body") or "")
    result.suggestions = section[1].strip()[:2000] if section else ""
    if result.state != "open" or result.base_ref != client.repository_info().get("default_branch"):
        raise GitHubError("PR must be open and target the default branch")
    if type(pr.get("changed_files")) is not int or not 0 <= pr["changed_files"] <= MAX_CHANGED_FILES:
        raise GitHubError("PR changed-file count exceeds the safe review limit")
    files = client.pages(client.repo(f"/pulls/{number}/files"), max_items=MAX_CHANGED_FILES)
    if len(files) != pr["changed_files"]:
        raise GitHubError("PR changed-file list is incomplete")
    changed_paths = set()
    paper_files = []
    for item in files:
        path = item.get("filename", "")
        previous = item.get("previous_filename", "")
        if not isinstance(path, str) or not path or not isinstance(previous, str):
            raise GitHubError("Invalid changed-file path")
        changed_paths.add(path)
        if path.startswith("data/papers/") or previous.startswith("data/papers/"):
            paper_files.append(item)
            result.paper_paths.append(path)
            result.paper_blobs.append((path, item.get("sha"), item.get("status")))
            if not PAPER_PATH.fullmatch(path) or previous or item.get("status") not in ("added", "modified"):
                result.invalid.append(
                    "Paper removals, renames or unsupported paper paths require manual review"
                )
        else:
            result.mixed = True
    if len(changed_paths) != len(files):
        raise GitHubError("Duplicate changed-file path")
    if not result.paper_paths:
        return result
    result.base_sha = live_base(client, result.base_ref)
    result.contributor = original_contributor(client, pr)
    if not trusted_base_matches(root, result.base_sha):
        raise GitHubError("Trusted checkout is not the current PR base; rerun on the current default branch")
    if not inspect:
        return result
    if len(result.paper_paths) > automation.settings().review.max_papers:
        result.invalid.append("PR exceeds the configured automatic paper review limit")
    if result.invalid:
        return result
    check_merge_base(client, result, head, paper_files, root)
    if result.invalid:
        return result
    base_catalog, vocabularies = load_catalog(root)
    old = {paper["id"]: paper for paper in base_catalog["papers"]}
    inspect_proposals(client, result, head, paper_files, old)
    if len(result.proposals) == len(result.paper_paths):
        replacement = old | {p["paper_id"]: p["after"] for p in result.proposals}
        candidate = {**base_catalog, "papers": list(replacement.values())}
        errors = validate_catalog(candidate, vocabularies, allow_draft=result.draft)
        # Error messages can contain untrusted values. The publisher escapes all text.
        result.invalid.extend(f"{e.file}: {e.field}: {e.message}"[:1000] for e in errors[:100])
    if not same_revision(client, result):
        raise GitHubError("PR changed while its source data was inspected")
    return result
