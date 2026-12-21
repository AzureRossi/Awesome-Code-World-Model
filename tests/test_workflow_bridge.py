"""Untrusted approval relay artifacts can supply locators only."""

import hashlib
import io
import json
import stat
import zipfile

import pytest

from workflow_bridge import ARTIFACT, WORKFLOW, approval_relay, issue_preflight, parse_approval_archive


def zipped(payload, name='approval.json', mode=stat.S_IFREG):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        member = zipfile.ZipInfo(name)
        member.create_system = 3
        member.external_attr = (mode | 0o644) << 16
        archive.writestr(member, payload)
    return buffer.getvalue()


def test_archive_has_only_integer_locators_and_no_dangerous_members():
    assert parse_approval_archive(zipped('{"pr": 5, "review_id": 9}')) == (5, 9)
    for data in (
        zipped('{"pr": 5, "pr": 6, "review_id": 9}'),
        zipped('{"pr": 5, "review_id": 9, "actor": "owner"}'),
        zipped('{"pr": true, "review_id": 9}'),
        zipped('{"pr": 5, "review_id": 9}', '../approval.json'),
        zipped('{"pr": 5, "review_id": 9}', mode=stat.S_IFLNK),
        zipped('x' * 4097),
    ):
        with pytest.raises(ValueError):
            parse_approval_archive(data)


class FakeGitHub:
    def __init__(self, *, fork=True):
        self.data = zipped(json.dumps({'pr': 5, 'review_id': 9}))
        head_repo = {'id': 8 if fork else 1, 'full_name': 'fork/catalog' if fork else 'owner/catalog'}
        base_repo = {'id': 1, 'full_name': 'owner/catalog'}
        self.pr = {'number': 5, 'state': 'open', 'head': {'sha': 'a'*40, 'ref': 'new-paper', 'repo': head_repo},
                   'base': {'sha': 'b'*40, 'ref': 'main', 'repo': base_repo}, 'changed_files': 1}
        self.files = [{'filename': 'data/papers/proposed.yaml', 'status': 'added'}]
        self.run = {'id': 33, 'name': 'Paper approval relay', 'path': WORKFLOW, 'event': 'pull_request_review',
                    'status': 'completed', 'conclusion': 'success', 'run_attempt': 1, 'actor': {'type': 'User', 'login': 'Maintainer'},
                    'repository': base_repo, 'head_sha': 'a'*40, 'head_branch': 'new-paper', 'head_repository': head_repo,
                    'pull_requests': [] if fork else [self.pr]}
        self.artifacts = {'total_count': 1, 'artifacts': [{'id': 44, 'name': ARTIFACT + '-1', 'expired': False,
            'size_in_bytes': len(self.data), 'digest': 'sha256:' + hashlib.sha256(self.data).hexdigest(), 'workflow_run': {'id': 33}}]}
        self.review = {'id': 9, 'state': 'APPROVED', 'user': {'type': 'User', 'login': 'Maintainer'}, 'commit_id': 'a'*40}

    def repo(self, path):
        return path

    def get(self, path, params=None):
        if path.endswith('/artifacts'):
            return self.artifacts
        if path == '/pulls/5/reviews/9':
            return self.review
        return self.run

    def pull(self, pr):
        assert pr == 5
        return self.pr

    def pages(self, path, max_items):
        assert path == '/pulls/5/files' and max_items == 20
        return self.files

    def download(self, artifact_id):
        assert artifact_id == 44
        return self.data


@pytest.mark.parametrize('fork', [True, False])
def test_associated_relay_identifies_real_run_actor(fork):
    github = FakeGitHub(fork=fork)
    assert approval_relay(github, 'owner/catalog', 33, github.download) == {
        'eligible': 'true', 'mode': 'promote', 'pr': '5', 'review_id': '9', 'actor': 'Maintainer', 'base_sha': 'b'*40}


def test_no_approval_artifact_is_an_intentional_noop():
    github = FakeGitHub()
    github.artifacts = {'total_count': 0, 'artifacts': []}
    assert approval_relay(github, 'owner/catalog', 33, github.download) is None


@pytest.mark.parametrize('paths', [
    ['data/taxonomy/generation.yaml'],
    ['scripts/build.py'],
    ['data/papers/proposed.yaml', 'data/taxonomy/generation.yaml'],
])
def test_non_paper_only_approval_never_starts_promotion(paths):
    github = FakeGitHub()
    github.files = [{'filename': path, 'status': 'modified'} for path in paths]
    github.pr['changed_files'] = len(paths)
    result = approval_relay(github, 'owner/catalog', 33, github.download)
    assert result['eligible'] == 'false' and 'normal maintainer review' in result['reason']


@pytest.mark.parametrize('mutation', [
    lambda gh: gh.run.update(path='.github/workflows/forged.yml'),
    lambda gh: gh.run.update(actor={'type':'Bot', 'login':'github-actions[bot]'}),
    lambda gh: gh.pr['head'].update(sha='c'*40),
    lambda gh: gh.artifacts['artifacts'][0].update(digest='sha256:' + '0'*64),
    lambda gh: gh.artifacts['artifacts'][0].update(workflow_run={'id': 999}),
    lambda gh: gh.run.update(run_attempt=2),
    lambda gh: gh.run.update(head_repository={'id': 999}),
    lambda gh: gh.pr.update(state='closed'),
    lambda gh: gh.review.update(commit_id='e'*40),
    lambda gh: gh.review.update(user={'type':'User','login':'DifferentReviewer'}),
])
def test_forged_stale_or_expired_locator_fails_closed(mutation):
    github = FakeGitHub()
    mutation(github)
    with pytest.raises(ValueError):
        approval_relay(github, 'owner/catalog', 33, github.download)


@pytest.mark.parametrize('state', ['DISMISSED', 'CHANGES_REQUESTED'])
def test_revoked_or_negative_review_can_only_reconcile(state):
    github = FakeGitHub()
    github.review['state'] = state
    assert approval_relay(github, 'owner/catalog', 33, github.download)['mode'] == 'reconcile'


class BranchGitHub:
    def __init__(self, *, exists=False, stale=False, denied=False):
        self.exists, self.stale, self.denied = exists, stale, denied

    def repo(self, suffix):
        return suffix

    def permission(self, actor):
        return 'read' if self.denied else 'write'

    def get(self, path, allow_404=False):
        if path == '/users/maintainer':
            return {'type': 'User', 'login': 'Maintainer'}
        if path == '/git/ref/heads/paper/issue-23':
            assert allow_404
            if self.exists:
                return {'ref': 'refs/heads/paper/issue-23', 'object': {'type': 'commit', 'sha': 'a'*40}}
            return None
        assert path == '/git/ref/heads/main' and not allow_404
        return {'ref':'refs/heads/main', 'object': {'type':'commit', 'sha': ('c' if self.stale else 'b')*40}}


def test_issue_preflight_preserves_existing_branch_and_requires_live_base():
    assert issue_preflight(BranchGitHub(exists=True), 23, 'maintainer', 'b'*40) == {'create': 'false'}
    assert issue_preflight(BranchGitHub(), 23, 'maintainer', 'b'*40) == {'create': 'true'}
    with pytest.raises(ValueError, match='stale'):
        issue_preflight(BranchGitHub(stale=True), 23, 'maintainer', 'b'*40)
    with pytest.raises(ValueError, match='live write access'):
        issue_preflight(BranchGitHub(denied=True), 23, 'maintainer', 'b'*40)
