"""Publish a single validated paper from trusted main, without checking out a PR."""

import json
import os
import subprocess

from cwm import ROOT
from cwm.catalog.core import decode_paper_yaml, validate_catalog
from cwm.catalog.format_papers import format_paper
from cwm.catalog.identifiers import paper_keys
from cwm.github import GitHub
from cwm.intake.proposals import InvalidProposal, validate_draft
from cwm.maintenance.queue import digest, move
from cwm.review.pr_context import PAPER_PATH, paper_blob, paper_tree


def pending_pr(client, paper):
    """Check every open proposal by path and stable external IDs, including author PRs."""
    path = f"data/papers/{paper['id']}.yaml"
    keys = set(paper_keys(paper))
    for pr in client.pages(client.repo("/pulls"), {"state": "open", "base": "main"}):
        files = client.pages(client.repo(f"/pulls/{int(pr['number'])}/files"), max_items=3000)
        if any(f["filename"] == path for f in files):
            return pr
        added = [f for f in files if f.get("status") == "added" and PAPER_PATH.fullmatch(f["filename"])]
        if added and keys:
            entries = paper_tree(client, client.repository, pr["head"]["sha"])
            for f in added:
                entry = entries[f["filename"].split("/")[-1]]
                raw = paper_blob(client, client.repository, entry, f["sha"])
                if keys.intersection(paper_keys(decode_paper_yaml(raw))):
                    return pr
    return None


def submit_paper(repo, paper, catalog, vocab, notes, *, issue=None, before=None):
    pid = paper["id"]
    path = f"data/papers/{pid}.yaml"
    if issue is not None and (type(issue) is not int or issue <= 0 or before):
        raise ValueError("Quick Issues can propose only new papers")
    draft = bool(issue and validate_catalog({**catalog, "papers": [*catalog["papers"], paper]}, vocab))
    try:
        validate_draft(catalog, vocab, paper, before, allow_draft=draft)
    except ValueError as exc:
        raise InvalidProposal(str(exc)) from exc
    client = GitHub(repo, os.environ["GH_TOKEN"])
    api = client.repo
    main = client.get(api("/git/ref/heads/main"))["object"]["sha"]
    if subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip() != main or subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT):
        raise ValueError("Submission requires a clean checkout matching current main")
    branch = f"paper/issue-{issue}" if issue else f"paper/intake-{pid}-{digest(paper)[:12]}"
    if existing := pending_pr(client, paper):
        return existing["html_url"], False
    previous = client.get(api("/pulls"), {"state": "all", "head": repo.split("/")[0] + ":" + branch})
    if previous:
        return previous[0]["html_url"], False

    if not issue and client.get(api("/git/ref/heads/" + branch), allow_404=True) is not None:
        return f"https://github.com/{repo}/tree/{branch}", False

    # Build an immutable one-file tree, then create a new ref atomically. Never update a ref.
    title = f"Paper for issue #{issue}" if issue else f"Catalog proposal for {pid}"
    base = client.get(api("/git/commits/" + main))["tree"]["sha"]
    tree = client.post(
        api("/git/trees"),
        dict(base_tree=base, tree=[dict(path=path, mode="100644", type="blob", content=format_paper(paper))]),
    )["sha"]
    commit = client.post(api("/git/commits"), dict(message=title, parents=[main], tree=tree))
    client.post(api("/git/refs"), dict(ref="refs/heads/" + branch, sha=commit["sha"]))
    pr = client.post(api("/pulls"), dict(head=branch, base="main", draft=draft, title=title, body=notes))
    return pr["html_url"], True


def open_pr(db, row, catalog, vocab, repo):
    result = json.loads(row["result"])
    draft = result["draft"]
    before = next((p for p in catalog["papers"] if p["id"] == draft["id"]), None)
    if (digest(before) if before else None) != result["source_digest"]:
        with db:
            move(db, row["id"], "manual", "Formal record changed; reconcile before submission", result)
        return False
    notes = json.dumps({k: result[k] for k in ("evidence", "uncertainties")}, ensure_ascii=True)
    try:
        url, created = submit_paper(
            repo,
            draft,
            catalog,
            vocab,
            "Automated proposal. Inspect evidence and scope.\n\n    " + notes[:12000],
            before=before,
        )
    except InvalidProposal as exc:
        with db:
            move(db, row["id"], "manual", f"Catalog conflict: {exc}", result)
        return False
    with db:
        if created:
            db.execute("UPDATE work SET pr=? WHERE id=?", (url, row["id"]))
        move(db, row["id"], "submitted" if created else "manual", url, result)
    return created


def submit_ready(db, catalog, vocab, repo, limit):
    """Count actual PRs. A conflicting proposal must not strand later work."""
    created = 0
    for row in db.execute("SELECT * FROM work WHERE stage='ready' ORDER BY received,id").fetchall():
        if open_pr(db, row, catalog, vocab, repo):
            created += 1
            if created >= limit:
                break
    return created
