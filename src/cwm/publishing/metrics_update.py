"""Write exactly one GitHub file using optimistic concurrency on main."""

import base64
import subprocess
import time

from cwm import ROOT, actions, git_head
from cwm.catalog.yaml_source import regular_file
from cwm.github import GitHub, GitHubError, GitHubRequestError, automated_title
from cwm.publishing import metrics

FILE = metrics.PATH.relative_to(ROOT).as_posix()


def submit(client, sha, root=ROOT):
    path = root / FILE

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, text=True).strip()

    if (
        git_head(root) != sha
        or not regular_file(path)
        or not git("ls-tree", sha, "--", FILE).startswith("100644 blob ")
    ):
        raise GitHubError("Expected the trusted main checkout and a regular metrics file")
    metrics.load(path)
    old = git("rev-parse", f"{sha}:{FILE}")
    new = git("hash-object", "--", FILE)
    if old == new:
        return
    endpoint = client.repo("/contents/" + FILE)
    payload = {
        "message": automated_title("metrics", "refresh community statistics"),
        "sha": old,
        "content": base64.b64encode(path.read_bytes()).decode(),
    }

    def write(branch):
        client.request("PUT", endpoint, {**payload, "branch": branch})

    # The blob SHA allows unrelated main changes and rejects concurrent metric edits.
    for attempt in range(2):
        try:
            write("main")
            return True
        except GitHubError as exc:
            if isinstance(exc, GitHubRequestError) and exc.status in {401, 403}:
                raise
            if isinstance(exc, GitHubRequestError) and exc.status == 409:
                break
            if not attempt:
                time.sleep(2)
    # A timeout can follow a successful commit.
    if client.get(endpoint, {"ref": "main"})["sha"] == new:
        return True

    pulls = client.repo("/pulls")
    for pr in client.open_pulls():
        if (
            pr["head"]["repo"]
            and pr["head"]["repo"]["full_name"] == client.repository
            and pr["head"]["ref"].startswith("automation/metrics-")
        ):
            actions.warning("Resolve the pending metrics PR before retrying: " + pr["html_url"])
            return
    branch = "automation/metrics-" + new[:16]
    ref = client.repo("/git/refs")
    client.post(ref, {"ref": "refs/heads/" + branch, "sha": sha})
    write(branch)
    pr = client.post(
        pulls,
        {
            "base": "main",
            "head": branch,
            "title": payload["message"],
            "body": "Direct update unavailable. Review the metrics history and merge after CI.",
        },
    )
    print(pr["html_url"])


def run(*, repository: str, sha: str, ref: str):
    if ref != "refs/heads/main":
        raise GitHubError("Only main may submit metrics")
    if submit(GitHub(repository), sha):
        actions.output("updated", True)
