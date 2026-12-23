import pytest

from cwm.intake.preflight import issue_preflight


class BranchGitHub:
    labels = ("paper", "to-pr")

    def __init__(self, *, exists=False, stale=False, denied=False):
        self.exists, self.stale, self.denied = exists, stale, denied

    def repo(self, suffix):
        return suffix

    def permission(self, actor):
        return "read" if self.denied else "write"

    def get(self, path, allow_404=False):
        if path == "/users/maintainer":
            return {"type": "User", "login": "Maintainer"}
        if path == "/issues/23":
            return {"state": "open", "labels": [{"name": name} for name in self.labels]}
        if path == "/git/ref/heads/paper/issue-23":
            assert allow_404
            if self.exists:
                return {"ref": "refs/heads/paper/issue-23", "object": {"type": "commit", "sha": "a" * 40}}
            return None
        assert path == "/git/ref/heads/main" and not allow_404
        return {
            "ref": "refs/heads/main",
            "object": {"type": "commit", "sha": ("c" if self.stale else "b") * 40},
        }


@pytest.mark.parametrize("labels", [(), ("paper",), ("to-pr",), ("bug", "to-pr"), ("enhancement", "to-pr")])
def test_issue_preflight_requires_both_live_labels(labels):
    github = BranchGitHub()
    github.labels = labels
    assert issue_preflight(github, 23, "maintainer", "b" * 40) == {"create": "false"}


def test_issue_preflight_preserves_existing_branch_and_requires_live_base():
    assert issue_preflight(BranchGitHub(exists=True), 23, "maintainer", "b" * 40) == {"create": "false"}
    assert issue_preflight(BranchGitHub(), 23, "maintainer", "b" * 40) == {"create": "true"}
    with pytest.raises(ValueError, match="stale"):
        issue_preflight(BranchGitHub(stale=True), 23, "maintainer", "b" * 40)
    with pytest.raises(ValueError, match="live write access"):
        issue_preflight(BranchGitHub(denied=True), 23, "maintainer", "b" * 40)
