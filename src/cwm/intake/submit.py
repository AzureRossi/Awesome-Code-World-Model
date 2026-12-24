"""Publish a single validated paper from trusted main, without checking out a PR."""

import os
import subprocess

from cwm import ROOT
from cwm.catalog.core import decode_paper_yaml
from cwm.catalog.format_papers import format_paper
from cwm.catalog.identifiers import paper_keys
from cwm.catalog.json_source import digest
from cwm.github import PAPER_PATH, GitHub, automated_title, head_paper_tree, paper_blob
from cwm.intake.proposals import InvalidProposal, validate_draft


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
            if path in paths:
                return pr
            added = [f for f in files if f.get("status") == "added" and PAPER_PATH.fullmatch(f["filename"])]
            identifiers = set()
            if added:
                entries, repository, anonymous = head_paper_tree(client, pr["head"])
                for f in added:
                    entry = entries[f["filename"].split("/")[-1]]
                    raw = paper_blob(client, repository, entry, f["sha"], anonymous)
                    identifiers.update(paper_keys(decode_paper_yaml(raw)))
            cache[revision] = paths, identifiers
        paths, identifiers = cache[revision]
        if path in paths or keys.intersection(identifiers):
            return pr
    return None


def submit_paper(repo, paper, catalog, vocab, notes, *, issue=None, before=None, cache=None):
    pid = paper["id"]
    path = f"data/papers/{pid}.yaml"
    if issue is not None and (type(issue) is not int or issue <= 0 or before):
        raise ValueError("Quick Issues can propose only new papers")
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
    client = GitHub(repo, os.environ["GITHUB_TOKEN"])
    api = client.repo
    main = client.get(api("/git/ref/heads/main"))["object"]["sha"]
    if subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip() != main or subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT):
        raise ValueError("Submission requires a clean checkout matching current main")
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
