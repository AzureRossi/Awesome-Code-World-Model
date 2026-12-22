"""Trusted, bounded GitHub PR data access for independent review.

Never check out a proposed revision. Git objects are fetched by their immutable
SHA, and only ordinary paper YAML files are parsed as research data.
"""

import base64
import binascii
import hashlib
import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote

from cwm import ROOT
from cwm.catalog.core import decode_paper_yaml, load_catalog, validate_catalog
from cwm.catalog.coverage import MODULE_FIELDS, changed_module_fields
from cwm.catalog.format_papers import format_paper, same_values, yaml_engine
from cwm.catalog.yaml_source import MAX_FILE_BYTES, PaperDataError
from cwm.github import LOGIN, REPO, GitHubRequestError, ReviewError

SHA = re.compile(r"[a-f0-9]{40}\Z")
PAPER_PATH = re.compile(r"data/papers/([a-z0-9]+(?:-[a-z0-9]+)*)\.yaml\Z")
MAX_CHANGED_FILES = 300
TAXONOMY_PATH = re.compile(r"data/taxonomy/[a-z-]+\.yaml\Z")


def authorize(client, login, pr_author=None, allowlist=None):
    """Only explicitly trusted human owners/maintainers with live write access."""
    if not LOGIN.fullmatch(login or "") or login.casefold() == (pr_author or "").casefold():
        return False
    from cwm import automation

    configured = automation.settings()["review"]["maintainers"] if allowlist is None else allowlist
    allowed = {value.casefold() for value in configured}
    owner = client.repository_info().get("owner", {})
    if owner.get("type") == "User" and LOGIN.fullmatch(owner.get("login", "")):
        allowed.add(owner["login"].casefold())
    if login.casefold() not in allowed:
        return False
    user = client.get("/users/" + quote(login, safe=""), allow_404=True)
    return (
        isinstance(user, dict)
        and user.get("type") == "User"
        and str(user.get("login", "")).casefold() == login.casefold()
        and client.permission(login) in ("admin", "maintain", "write")
    )


def original_contributor(client, pr):
    """Resolve the human behind an issue-generated draft, without trusting its body."""
    user = pr.get("user") or {}
    login = user.get("login", "")
    if user.get("type") == "Bot" and str(user.get("id")) != os.getenv("CWM_APP_BOT_ID"):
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
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip() == base_sha
    except (OSError, subprocess.CalledProcessError):
        return False


def bounded_yaml(content):
    """Reject recursive/expanded YAML, excessive depth, duplicate keys and unsafe tags."""
    try:
        record = decode_paper_yaml(content)
        text = content.decode("utf-8")
        if "resource_status" in record:
            raise ReviewError("Derived fields cannot occur in paper source YAML")
        canonical = format_paper(yaml_engine().load(text))
        if canonical != text:
            raise ReviewError("Paper YAML is not formatted; run uv run cwm format --write")
        return record
    except (PaperDataError, UnicodeError, RecursionError, TypeError, ValueError) as exc:
        if isinstance(exc, ReviewError):
            raise
        raise ReviewError(f"Invalid paper YAML ({type(exc).__name__})") from None
    except Exception as exc:
        # ruamel.yaml has its own parser exceptions; keep untrusted text out of logs.
        raise ReviewError(f"Paper formatting failed ({type(exc).__name__})") from None


def member_additions(old, new, paper_ids):
    """A paper PR may append its own entries, never rewrite the reading list."""
    from cwm.catalog.yaml_source import decode_yaml

    before, after = (decode_yaml(x)[1] for x in (old, new))
    additions = []

    def strip(nodes, previous):
        for node, prior in zip(nodes, previous, strict=True):
            members = node.get("members", [])
            size = len(prior.get("members", []))
            for member in members[size:]:
                if member["paper"] not in paper_ids:
                    raise ValueError("Unrelated member")
                additions.append((member["paper"], node["id"], member["reason"]))
            if "members" in prior:
                node["members"] = members[:size]
            else:
                node.pop("members", None)
            strip(node.get("children", []), prior.get("children", []))

    strip(after["nodes"], before["nodes"])
    if not additions or not same_values(after, before):
        raise ValueError("Separate editorial change")
    return additions


def transition_errors(before, after):
    """Changes that a contributor cannot grant through the paper YAML."""
    if after is None:
        return ["Paper deletion requires manual review"]
    before = before or {}
    errors = []
    previous = before.get("module_coverage") or {}
    for name, module in (after.get("module_coverage") or {}).items():
        if not isinstance(module, dict) or module.get("status") != "reviewed":
            continue
        if (
            same_values(module, previous.get(name))
            and name in MODULE_FIELDS
            and (changed := changed_module_fields(before, after, name))
        ):
            errors.append(
                f"module_coverage.{name}: previous reviewed scope is stale after changes to {', '.join(changed)}; submit partial for fresh confirmation"
            )
    return errors


def _tree(client, repository, tree_sha, anonymous=False):
    if not SHA.fullmatch(tree_sha or ""):
        raise ReviewError("Invalid Git tree SHA")
    read = client.get_public if anonymous else client.get
    response = read(client.repo("/git/trees/" + tree_sha, repository))
    if (
        response.get("sha") != tree_sha
        or response.get("truncated")
        or not isinstance(response.get("tree"), list)
    ):
        raise ReviewError("Incomplete or inconsistent Git tree")
    entries = response["tree"]
    result = {entry["path"]: entry for entry in entries}
    if len(result) != len(entries):
        raise ReviewError("Duplicate Git tree paths")
    return result


def paper_tree(client, repository, commit_sha, anonymous=False, directory="papers"):
    read = client.get_public if anonymous else client.get
    commit = read(client.repo("/git/commits/" + commit_sha, repository))
    if commit.get("sha") != commit_sha:
        raise ReviewError("Git commit SHA mismatch")
    entries = _tree(client, repository, (commit.get("tree") or {}).get("sha"), anonymous)
    for part in ("data", directory):
        directory = entries.get(part, {})
        if directory.get("type") != "tree" or directory.get("mode") != "040000":
            raise ReviewError("Paper directory is not an ordinary Git tree")
        entries = _tree(client, repository, directory.get("sha"), anonymous)
    return entries


def paper_blob(client, repository, entry, expected_sha, anonymous=False):
    if (
        entry.get("type") != "blob"
        or entry.get("mode") != "100644"
        or entry.get("sha") != expected_sha
        or not SHA.fullmatch(expected_sha or "")
        or type(entry.get("size")) is not int
        or not 0 <= entry["size"] <= MAX_FILE_BYTES
    ):
        raise ReviewError("Paper file is not a bounded ordinary Git blob")
    read = client.get_public if anonymous else client.get
    blob = read(client.repo("/git/blobs/" + expected_sha, repository))
    if (
        blob.get("encoding") != "base64"
        or blob.get("sha") != expected_sha
        or blob.get("size") != entry["size"]
    ):
        raise ReviewError("Inconsistent Git blob response")
    try:
        content = base64.b64decode("".join(blob["content"].split()), validate=True)
    except (binascii.Error, KeyError, TypeError, AttributeError, ValueError):
        raise ReviewError("Invalid Git blob encoding") from None
    digest = hashlib.sha1(f"blob {len(content)}\0".encode() + content).hexdigest()
    if len(content) != entry["size"] or digest != expected_sha:
        raise ReviewError("Git blob content SHA or size mismatch")
    return content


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
    changed_paths: list = field(default_factory=list)
    proposals: list = field(default_factory=list)
    invalid: list = field(default_factory=list)
    paper_paths: list = field(default_factory=list)
    suggestions: str = ""
    nominations: dict = field(default_factory=dict)
    vocabularies: dict = field(default_factory=dict)
    contributor: str | None = None
    publication_errors: list = field(default_factory=list)

    @property
    def contributor_login(self):
        return self.contributor or self.author

    @property
    def context(self):
        return {"pr_number": self.number, "head_sha": self.head_sha, "base_sha": self.base_sha}


def _same_revision(client, snap):
    live = client.pull(snap.number)
    return (
        live.get("state") == "open"
        and live.get("head", {}).get("sha") == snap.head_sha
        and live.get("base", {}).get("sha") == snap.base_sha
        and (live.get("base", {}).get("repo") or {}).get("full_name", "").casefold()
        == snap.repository.casefold()
    )


def snapshot(client, number, *, max_papers=20, root=ROOT, inspect=True):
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
        raise ReviewError("Invalid or inaccessible PR revision")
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
        raise ReviewError("PR must be open and target the default branch")
    if type(pr.get("changed_files")) is not int or not 0 <= pr["changed_files"] <= MAX_CHANGED_FILES:
        raise ReviewError("PR changed-file count exceeds the safe review limit")
    files = client.pages(client.repo(f"/pulls/{number}/files"), max_items=MAX_CHANGED_FILES)
    if len(files) != pr["changed_files"]:
        raise ReviewError("PR changed-file list is incomplete")
    for item in files:
        path = item.get("filename", "")
        previous = item.get("previous_filename", "")
        if not isinstance(path, str) or not path or not isinstance(previous, str):
            raise ReviewError("Invalid changed-file path")
        result.changed_paths.append(path)
        if path.startswith("data/papers/") or previous.startswith("data/papers/"):
            result.paper_paths.append(path)
            if not PAPER_PATH.fullmatch(path) or previous or item.get("status") not in ("added", "modified"):
                result.invalid.append(
                    "Paper removals, renames or unsupported paper paths require manual review"
                )
        elif not (TAXONOMY_PATH.fullmatch(path) and item.get("status") == "modified" and not previous):
            result.mixed = True
    if len(set(result.changed_paths)) != len(files):
        raise ReviewError("Duplicate changed-file path")
    if not result.paper_paths or not inspect:
        return result
    result.contributor = original_contributor(client, pr)
    if not trusted_base_matches(root, result.base_sha):
        raise ReviewError("Trusted checkout is not the current PR base; rerun on the current default branch")
    if len(result.paper_paths) > max_papers:
        result.invalid.append("PR exceeds the configured automatic paper review limit")
    if result.invalid:
        return result
    base_catalog, vocabularies = load_catalog(root)
    result.vocabularies = vocabularies
    old = {paper["id"]: paper for paper in base_catalog["papers"]}
    replacement = dict(old)
    modified = [
        item for item in files if PAPER_PATH.fullmatch(item["filename"]) and item["status"] == "modified"
    ]
    if modified:
        # GitHub's PR diff is relative to its merge base. Never overwrite a
        # paper changed independently on the target branch after that base.
        suffix = f"/compare/{result.base_sha}...{result.head_sha}"
        try:
            comparison = client.get(client.repo(suffix), {"per_page": 1})
        except GitHubRequestError as exc:
            if exc.status not in (403, 404) or head_repo.casefold() == client.repository.casefold():
                raise
            try:
                comparison = client.get(client.repo(suffix, head_repo), {"per_page": 1})
            except GitHubRequestError as fork_error:
                if (
                    fork_error.status not in (403, 404)
                    or (head.get("repo") or {}).get("private") is not False
                ):
                    raise
                comparison = client.get_public(client.repo(suffix, head_repo), {"per_page": 1})
        merge_base = (comparison.get("merge_base_commit") or {}).get("sha")
        if not isinstance(merge_base, str) or not SHA.fullmatch(merge_base):
            raise ReviewError("Cannot establish the PR merge base; update the branch from current main")
        if merge_base != result.base_sha:
            previous_entries = paper_tree(client, client.repository, merge_base)
            for item in modified:
                path = item["filename"]
                previous = previous_entries.get(Path(path).name, {})
                source = root / path
                if not source.is_file() or source.is_symlink():
                    result.invalid.append(f"{path}: current base paper is missing or not an ordinary file")
                    continue
                content = source.read_bytes()
                current_blob = hashlib.sha1(f"blob {len(content)}\0".encode() + content).hexdigest()
                if (
                    previous.get("type") != "blob"
                    or previous.get("mode") != "100644"
                    or previous.get("sha") != current_blob
                ):
                    result.invalid.append(
                        f"{path}: the accepted paper changed after the PR merge base; update the proposal against current main"
                    )
            if result.invalid:
                return result
    # A repository-scoped installation token may not have access to the fork.
    # Try the exact Git object via the base repository, then public API reads of
    # a confirmed-public fork without forwarding the installation credential.
    git_repo, anonymous = head_repo, False
    try:
        entries = paper_tree(client, git_repo, result.head_sha)
    except GitHubRequestError as exc:
        if exc.status not in (403, 404) or head_repo.casefold() == client.repository.casefold():
            raise
        git_repo = client.repository
        try:
            entries = paper_tree(client, git_repo, result.head_sha)
        except GitHubRequestError as base_error:
            if base_error.status not in (403, 404) or (head.get("repo") or {}).get("private") is not False:
                raise
            git_repo, anonymous = head_repo, True
            entries = paper_tree(client, git_repo, result.head_sha, anonymous)
    tabs = [i for i in files if TAXONOMY_PATH.fullmatch(i["filename"])]
    if tabs and not result.mixed:
        tree = paper_tree(client, git_repo, result.head_sha, anonymous, "taxonomy")
        for item in tabs:
            path = item["filename"]
            content = paper_blob(client, git_repo, tree.get(Path(path).name, {}), item.get("sha"), anonymous)
            try:
                for pid, node, reason in member_additions(
                    (root / path).read_bytes(), content, {Path(p).stem for p in result.paper_paths}
                ):
                    result.nominations.setdefault(pid, {})[node] = reason[:500]
            except (ValueError, KeyError, TypeError, RecursionError, AttributeError):
                result.invalid.append(
                    "Only append members for submitted papers to existing nodes. Review tree edits separately."
                )
    for item in files:
        path = item["filename"]
        match = PAPER_PATH.fullmatch(path)
        if not match:
            continue
        paper_id = match[1]
        base_record = old.get(paper_id)
        before = base_record
        try:
            if (item["status"] == "added") != (before is None):
                raise ReviewError("This paper path conflicts with the current base revision")
            content = paper_blob(
                client, git_repo, entries.get(f"{paper_id}.yaml", {}), item.get("sha"), anonymous
            )
            after = bounded_yaml(content)
            if after.get("id") != paper_id:
                raise ReviewError("Paper ID must match the permanent filename")
            result.invalid.extend(f"{path}: {message}" for message in transition_errors(before, after))
            replacement[paper_id] = after
            result.proposals.append(
                {"paper_id": paper_id, "path": path, "before": before, "after": after, "content": content}
            )
        except ReviewError as exc:
            result.invalid.append(f"{path}: {str(exc)[:500]}")
        except (TypeError, KeyError, AttributeError):
            result.invalid.append(f"{path}: invalid or inaccessible paper YAML, identity, or Git blob")
    if len(result.proposals) == len(result.paper_paths):
        errors = validate_catalog(
            {**base_catalog, "papers": list(replacement.values())}, vocabularies, allow_draft=True
        )
        # Error messages can contain untrusted values. The publisher escapes all text.
        result.invalid.extend(f"{e.file}: {e.field}: {e.message}"[:1000] for e in errors[:100])
        if not result.invalid:
            # Preview the strict catalog in memory. A valid partial draft can
            # still lack fields needed for approval and publication.
            errors = validate_catalog({**base_catalog, "papers": list(replacement.values())}, vocabularies)
            result.publication_errors.extend(f"{e.file}: {e.field}: {e.message}"[:1000] for e in errors[:100])
    if not _same_revision(client, result):
        raise ReviewError("PR changed while its source data was inspected")
    return result
