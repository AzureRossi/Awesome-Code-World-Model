"""Publish a single validated paper from trusted main, without checking out a PR."""

import os

from cwm import ROOT, automation, git_dirty, git_head
from cwm.catalog.format_papers import format_paper
from cwm.catalog.identifiers import paper_keys
from cwm.catalog.json_source import digest
from cwm.catalog.loader import decode_paper_yaml
from cwm.catalog.yaml_source import PaperDataError
from cwm.errors import CwmError
from cwm.github import GitHub, automated_title, head_paper_tree, paper_blob
from cwm.intake.proposals import InvalidProposal, validate_draft
from cwm.schema.common import PAPER_PATH


def pending_pr(client, paper, cache=None):
    """Refresh the PR list for every submission, reusing unchanged diffs in this batch."""
    path = f"data/papers/{paper['id']}.yaml"
    keys = set(paper_keys(paper))
    if cache is None:
        cache = {}
    for pr in client.open_pulls():
        number = int(pr["number"])
        revision = (number, pr["head"]["sha"])
        if revision not in cache:
            files = client.pages(client.repo(f"/pulls/{number}/files"), max_items=3000)
            paths = {f["filename"] for f in files}
            added = [f for f in files if f.get("status") == "added" and PAPER_PATH.fullmatch(f["filename"])]
            cache[revision] = paths, added, None
        paths, added, identifiers = cache[revision]
        if path in paths:
            return pr
        if not added or not keys:
            continue
        if identifiers is None:
            entries, repository, anonymous = head_paper_tree(client, pr["head"])
            identifiers = set()
            for f in added:
                entry = entries.get(f["filename"].rsplit("/", 1)[-1])
                if entry is None:
                    continue
                raw = paper_blob(client, repository, entry, f["sha"], anonymous)
                try:
                    identifiers.update(paper_keys(decode_paper_yaml(raw)))
                except PaperDataError:
                    # An invalid draft still reserves its exact path.
                    continue
            cache[revision] = paths, added, identifiers
        if keys.intersection(identifiers):
            return pr
    return None


def submit_paper(repo, paper, catalog, vocab, notes, *, issue=None, before=None, cache=None):
    if os.environ.get("CWM_APP_SLUG") != automation.settings().review.submission_app:
        raise CwmError("Submission App slug must match review.submission_app in config/automation.yaml")
    pid = paper["id"]
    path = f"data/papers/{pid}.yaml"
    if issue is not None and (type(issue) is not int or issue <= 0 or before):
        raise CwmError("Quick Issues can propose only new papers")
    draft = False
    try:
        validate_draft(catalog, vocab, paper, before)
    except ValueError as exc:
        if before is not None:
            raise InvalidProposal(str(exc)) from exc
        try:
            validate_draft(catalog, vocab, paper, None, allow_draft=True)
        except ValueError as invalid:
            raise InvalidProposal(str(invalid)) from invalid
        draft = True
    client = GitHub(repo)
    api = client.repo
    main = client.get(api("/git/ref/heads/main"))["object"]["sha"]
    if git_head(ROOT) != main or git_dirty(ROOT):
        raise CwmError("Submission requires a clean checkout matching current main")
    branch = f"paper/issue-{issue}" if issue else f"paper/intake-{pid}-{digest(paper)[:12]}"
    if existing := pending_pr(client, paper, cache):
        return existing["html_url"], False
    previous = client.get(api("/pulls"), {"state": "all", "head": repo.split("/")[0] + ":" + branch})
    if previous:
        return previous[0]["html_url"], False

    if not issue and client.get(api("/git/ref/heads/" + branch), allow_404=True) is not None:
        return f"https://github.com/{repo}/tree/{branch}", False

    # Build an immutable one-file tree, then create a new ref atomically. Never update a ref.
    if before is not None:
        title = automated_title("maintenance", f"update {paper['title']}")
    else:
        scope = "intake" if issue is not None else "discovery"
        title = automated_title(scope, f"add {paper['title']}")
    base = client.get(api("/git/commits/" + main))["tree"]["sha"]
    tree = client.post(
        api("/git/trees"),
        dict(base_tree=base, tree=[dict(path=path, mode="100644", type="blob", content=format_paper(paper))]),
    )["sha"]
    commit = client.post(api("/git/commits"), dict(message=title, parents=[main], tree=tree))
    client.post(api("/git/refs"), dict(ref="refs/heads/" + branch, sha=commit["sha"]))
    pr = client.post(api("/pulls"), dict(head=branch, base="main", draft=draft, title=title, body=notes))
    return pr["html_url"], True
