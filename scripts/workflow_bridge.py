"""Read a low-privilege approval relay as an untrusted locator, never as approval."""

import argparse
import hashlib
import io
import json
import os
import re
import stat
import urllib.error
import urllib.request
import zipfile
from urllib.parse import urlsplit


ARTIFACT = 'paper-approval-request'
WORKFLOW = '.github/workflows/paper-approval-relay.yml'
MAX_ARCHIVE = 32 * 1024
MAX_PAYLOAD = 4096


def positive_id(value):
    if type(value) is not int or not 0 < value < 2**63:
        raise ValueError('Expected a positive GitHub integer ID')
    return value


def unique_mapping(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON key in approval artifact')
        result[key] = value
    return result


def read_json_archive(data, filename):
    """Read exactly one bounded, regular ZIP member without extracting paths."""
    if not re.fullmatch(r'[a-z0-9-]+\.json', filename):
        raise ValueError('Expected a literal artifact member filename')
    if not data or len(data) > MAX_ARCHIVE:
        raise ValueError('Approval archive exceeds its size limit')
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries = archive.infolist()
            if len(entries) != 1 or entries[0].filename != filename:
                raise ValueError('Unexpected archive member name or count')
            entry = entries[0]
            mode = stat.S_IFMT(entry.external_attr >> 16)
            if (entry.is_dir() or mode not in (0, stat.S_IFREG) or entry.flag_bits & 1
                    or entry.file_size > MAX_PAYLOAD):
                raise ValueError('Unsafe approval artifact member')
            with archive.open(entry) as stream:
                payload = stream.read(MAX_PAYLOAD + 1)
    except (zipfile.BadZipFile, NotImplementedError, RuntimeError, OSError) as exc:
        raise ValueError('Unable to read approval archive') from exc
    if len(payload) > MAX_PAYLOAD:
        raise ValueError('Approval payload exceeds its size limit')
    return json.loads(payload, object_pairs_hook=unique_mapping)


def parse_approval_archive(data):
    record = read_json_archive(data, 'approval.json')
    if not isinstance(record, dict) or set(record) != {'pr', 'review_id'}:
        raise ValueError('Unexpected approval artifact fields')
    return positive_id(record['pr']), positive_id(record['review_id'])


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def download_archive(repository, artifact_id, token):
    """Follow GitHub's signed artifact URL once, without forwarding authorization."""
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository):
        raise ValueError('Invalid repository')
    positive_id(artifact_id)
    opener = urllib.request.build_opener(NoRedirect())
    url = f'https://api.github.com/repos/{repository}/actions/artifacts/{artifact_id}/zip'
    request = urllib.request.Request(url, headers={'Authorization': f'Bearer {token}',
        'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28'})
    try:
        with opener.open(request, timeout=15):
            raise ValueError('Expected a signed artifact download redirect')
    except urllib.error.HTTPError as error:
        if error.code != 302:
            raise ValueError('GitHub artifact download failed') from None
        location = error.headers.get('Location', '')
        error.close()
    parsed = urlsplit(location)
    host = parsed.hostname or ''
    if (parsed.scheme != 'https' or parsed.username is not None or parsed.password is not None
            or parsed.port not in (None, 443) or parsed.fragment
            or (host != 'results-receiver.actions.githubusercontent.com' and not host.endswith('.blob.core.windows.net'))
            or any(c.isspace() or ord(c) < 32 for c in location)):
        raise ValueError('Unexpected GitHub artifact storage URL')
    try:
        with opener.open(urllib.request.Request(location), timeout=20) as response:
            raw = response.read(MAX_ARCHIVE + 1)
    except (OSError, ValueError) as exc:
        # Signed storage URLs include credentials; do not print their values in logs.
        raise ValueError('Signed artifact download failed') from None
    if len(raw) > MAX_ARCHIVE:
        raise ValueError('Approval archive exceeds its size limit')
    return raw


def same_repo(left, right):
    return isinstance(left, str) and isinstance(right, str) and left.casefold() == right.casefold()


def issue_preflight(github, issue, actor, base_sha):
    """Fail closed on missing permission, stale base or an unexpected branch response."""
    positive_id(issue)
    if not re.fullmatch('[A-Za-z0-9-]{1,39}', actor or ''):
        raise ValueError('Invalid issue labeler')
    human = github.get('/users/' + actor, allow_404=True) or {}
    if human.get('type') != 'User' or not same_repo(human.get('login'), actor) or github.permission(actor) not in ('admin', 'maintain', 'write'):
        raise ValueError('A human collaborator with live write access must apply the draft label')
    branch = f'paper/issue-{issue}'
    existing = github.get(github.repo('/git/ref/heads/' + branch), allow_404=True)
    if existing is not None:
        if existing.get('ref') != 'refs/heads/' + branch or existing.get('object', {}).get('type') != 'commit':
            raise ValueError('Unexpected existing draft reference')
        return {'create': 'false'}
    main = github.get(github.repo('/git/ref/heads/main'))
    if (not re.fullmatch('[a-f0-9]{40}', base_sha or '') or main.get('ref') != 'refs/heads/main'
            or main.get('object', {}).get('type') != 'commit' or main['object'].get('sha') != base_sha):
        raise ValueError('The trusted event base is stale. Request a fresh draft against current main.')
    return {'create': 'true'}


def promotion_scope(github, repository, pr):
    """Avoid starting promotion for editorial, engineering or already-generated PRs."""
    from pr_context import PAPER_PATH, trusted_promotion
    if trusted_promotion(pr, repository):
        return 'Generated promotion PRs follow the normal human merge workflow.'
    count = pr.get('changed_files')
    if type(count) is not int or not 0 < count <= 20:
        return 'PR has no eligible paper changes or exceeds the automatic promotion limit.'
    rows = github.pages(github.repo(f"/pulls/{pr['number']}/files"), max_items=20)
    if len(rows) != count:
        raise ValueError('Cannot establish complete PR file scope')
    if not all(isinstance(row.get('filename'), str) and PAPER_PATH.fullmatch(row['filename'])
               and row.get('status') in ('added', 'modified') and not row.get('previous_filename')
               for row in rows):
        return 'Editorial, engineering, mixed or unsupported paper changes require normal maintainer review.'
    return ''


def manual_promotion(github, repository, pr_number, actor):
    positive_id(pr_number)
    if not re.fullmatch('[A-Za-z0-9-]{1,39}', actor or ''):
        raise ValueError('Invalid dispatch actor')
    pr = github.pull(pr_number)
    base = pr.get('base') or {}
    if (pr.get('number') != pr_number or pr.get('state') != 'open' or base.get('ref') != 'main'
            or not same_repo((base.get('repo') or {}).get('full_name'), repository)
            or not re.fullmatch('[a-f0-9]{40}', base.get('sha', ''))):
        raise ValueError('Manual promotion requires an open PR targeting the trusted repository main')
    if reason := promotion_scope(github, repository, pr):
        raise ValueError(reason)
    # Full approval checks are independently enforced by the promotion command.
    return {'eligible': 'true', 'mode': 'promote', 'pr': str(pr_number), 'actor': actor, 'base_sha': base['sha']}


def approval_relay(github, repository, run_id, fetch_archive):
    """Resolve a review locator from a real successful run and current PR association."""
    positive_id(run_id)
    run = github.get(github.repo(f'/actions/runs/{run_id}'))
    if (run.get('id') != run_id or run.get('event') != 'pull_request_review'
            or run.get('name') != 'Paper approval relay' or run.get('status') != 'completed'
            or run.get('conclusion') != 'success' or run.get('path', '').split('@', 1)[0] != WORKFLOW
            or not same_repo(run.get('repository', {}).get('full_name'), repository)):
        raise ValueError('Unexpected approval relay workflow run')
    actors = run.get('actor') or {}
    actor = actors.get('login')
    if actors.get('type') != 'User' or not isinstance(actor, str) or not re.fullmatch('[A-Za-z0-9-]{1,39}', actor):
        raise ValueError('Approval relay did not originate from a human account')
    artifact_name = f'{ARTIFACT}-{positive_id(run.get("run_attempt"))}'
    result = github.get(github.repo(f'/actions/runs/{run_id}/artifacts'), params={'name': artifact_name, 'per_page': 2})
    artifacts = result.get('artifacts')
    if result.get('total_count') == 0 and artifacts == []:
        return None  # Non-approval review events intentionally emit no artifact.
    if (result.get('total_count') != 1 or not isinstance(artifacts, list) or len(artifacts) != 1
            or artifacts[0].get('name') != artifact_name or artifacts[0].get('expired') is not False):
        raise ValueError('Missing or ambiguous approval relay artifact')
    artifact = artifacts[0]
    if not 0 < positive_id(artifact.get('size_in_bytes')) <= MAX_ARCHIVE:
        raise ValueError('Approval artifact exceeds its size limit')
    if artifact.get('workflow_run') and artifact['workflow_run'].get('id') != run_id:
        raise ValueError('Approval artifact belongs to a different run')
    data = fetch_archive(positive_id(artifact.get('id')))
    digest = artifact.get('digest')
    if digest is not None and digest != 'sha256:' + hashlib.sha256(data).hexdigest():
        raise ValueError('Approval artifact digest differs from GitHub metadata')
    pr_number, review_id = parse_approval_archive(data)
    pr = github.pull(pr_number)
    head, base = pr.get('head') or {}, pr.get('base') or {}
    if (pr.get('number') != pr_number or pr.get('state') != 'open' or base.get('ref') != 'main'
            or not same_repo((base.get('repo') or {}).get('full_name'), repository)):
        raise ValueError('Approval artifact does not refer to an open catalog PR')
    if not re.fullmatch('[a-f0-9]{40}', head.get('sha', '')) or not re.fullmatch('[a-f0-9]{40}', base.get('sha', '')):
        raise ValueError('Missing current PR revisions')
    related = run.get('pull_requests')
    if not isinstance(related, list):
        raise ValueError('Missing approval relay PR associations')
    if related:
        matched = any(item.get('number') == pr_number
                      and item.get('head', {}).get('sha') == head['sha']
                      and item.get('base', {}).get('sha') == base['sha']
                      and item.get('base', {}).get('repo', {}).get('id') == (base.get('repo') or {}).get('id')
                      and item.get('head', {}).get('repo', {}).get('id') == (head.get('repo') or {}).get('id')
                      for item in related)
    else:
        # GitHub can return an empty association list for fork-originated runs.
        # Fail closed if the API cannot establish the exact source revision.
        head_repo = head.get('repo') or {}
        run_head = run.get('head_repository') or {}
        matched = (run.get('head_sha') == head['sha'] and run.get('head_branch') == head.get('ref')
                   and bool(head_repo.get('id')) and run_head.get('id') == head_repo.get('id'))
    if not matched:
        raise ValueError('Approval relay is stale or not associated with this PR. Run trusted manual promotion if needed.')
    review = github.get(github.repo(f'/pulls/{pr_number}/reviews/{review_id}'))
    if review.get('id') != review_id:
        raise ValueError('Approval locator does not identify a real review')
    if review.get('state') == 'APPROVED':
        reviewer = review.get('user') or {}
        if (reviewer.get('type') != 'User' or not same_repo(reviewer.get('login'), actor)
                or review.get('commit_id') != head['sha']):
            raise ValueError('Relay approval is stale or has a different human reviewer')
        if reason := promotion_scope(github, repository, pr):
            return {'eligible': 'false', 'reason': reason}
        mode = 'promote'
    elif review.get('state') in ('DISMISSED', 'CHANGES_REQUESTED'):
        mode = 'reconcile'
    else:
        return None
    return {'eligible': 'true', 'mode': mode, 'pr': str(pr_number), 'review_id': str(review_id), 'actor': actor, 'base_sha': base['sha']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['approval-relay', 'manual-promotion', 'issue-preflight'])
    parser.add_argument('--repository', required=True)
    parser.add_argument('--run-id', type=int)
    parser.add_argument('--pr', type=int)
    parser.add_argument('--issue', type=int)
    parser.add_argument('--actor')
    parser.add_argument('--base-sha')
    args = parser.parse_args()
    from pr_context import GitHub
    token = os.environ['GITHUB_TOKEN']
    github = GitHub(args.repository, token)
    try:
        if args.command == 'approval-relay':
            outputs = approval_relay(github, args.repository, args.run_id,
                                     lambda artifact: download_archive(args.repository, artifact, token))
        elif args.command == 'manual-promotion':
            outputs = manual_promotion(github, args.repository, args.pr, args.actor)
        else:
            outputs = issue_preflight(github, args.issue, args.actor, args.base_sha)
    except ValueError as exc:
        parser.exit(1, f'{exc}\n')
    if outputs is None:
        outputs = {'eligible': 'false'}
        print('No approval request artifact. No promotion requested.')
    if outputs.get('reason'):
        print(outputs.pop('reason'))
    if outputs.get('create') == 'false':
        print(f'Draft branch paper/issue-{args.issue} already exists. Review its current contents; they have been preserved.')
    with open(os.environ['GITHUB_OUTPUT'], 'a') as stream:
        for key, value in outputs.items():
            stream.write(f'{key}={value}\n')


if __name__ == '__main__':
    main()
