"""Select a trusted checkpoint without crossing a possible paid run."""

from cwm import actions
from cwm.github import GitHub, GitHubError


def find_checkpoint(client, current, checkpoint=None):
    api = client.repo("/actions")
    if checkpoint is not None:
        if not 0 < checkpoint < current:
            raise GitHubError("Expected a previous maintenance run ID")
        runs = [client.get(f"{api}/runs/{checkpoint}")]
    else:
        runs = client.iter_items(
            f"{api}/workflows/maintenance.yml/runs",
            {"branch": "main", "status": "completed"},
            key="workflow_runs",
        )
    for run in runs:
        number = run["id"]
        if checkpoint is None and (number >= current or run.get("conclusion") == "skipped"):
            continue
        if (
            checkpoint is not None
            and number != checkpoint
            or run.get("path") != ".github/workflows/maintenance.yml"
            or run.get("status") != "completed"
            or (run.get("head_repository") or {}).get("full_name") != client.repository
            or run.get("head_branch") != "main"
            or run.get("event") not in {"schedule", "workflow_dispatch"}
        ):
            raise GitHubError("Untrusted maintenance checkpoint")
        path = f"{api}/runs/{number}"
        artifacts = {
            a["name"]
            for a in client.iter_items(path + "/artifacts", key="artifacts")
            if a.get("expired") is False
        }
        for name in ("submitted-state", "catalog-state"):
            if name in artifacts:
                return number, name
        if checkpoint is None:
            jobs = [
                j["name"]
                for j in client.iter_items(path + "/jobs", key="jobs")
                if j.get("conclusion") != "skipped"
            ]
            if jobs == ["inspect"]:
                continue
        raise GitHubError(f"Missing state for run {number}. Inspect prior progress before recovery.")
    raise GitHubError("Initialize the queue or specify a checkpoint")


def run(*, repository: str, current: int, checkpoint: int | None = None):
    number, name = find_checkpoint(GitHub(repository), current, checkpoint)
    actions.output("run", number)
    actions.output("name", name)
