#!/usr/bin/env python3
"""Promote an exact human-approved data proposal using trusted code only.

The original PR and its fork remain intact. A separate maintainer-controlled
PR records the immutable approved proposal and deterministic status conversion.
"""

import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from catalog import ROOT
from format_papers import format_paper, same_values, yaml_engine
from pr_context import (BOT_ID, BOT_LOGIN, LOGIN, PAPER_PATH, PROMOTION_PREFIX, SHA, GitHub,
                        ReviewError, Snapshot, authorize, bounded_yaml, original_contributor,
                        snapshot, transition_errors, trusted_base_matches, trusted_promotion)

AUDIT_PREFIX = 'CWM-Promotion: '
RELAY_WORKFLOW = '.github/workflows/paper-approval-relay.yml'
OVERRIDE_COMMAND = '/override-paper-blockers '


class StaleApproval(ReviewError):
    """Live GitHub data establishes that an earlier authorization is no longer effective."""


@dataclass(frozen=True)
class Approval:
    reviewer: str
    review_id: int
    approved_at: str
    summary_id: int
    summary_updated_at: str
    review_key: str
    review_run_id: str
    review_run_attempt: str
    review_state: str
    blockers: int
    override_reason: str


def timestamp(value):
    try:
        date = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if date.tzinfo is not None:
            return date
    except (AttributeError, ValueError, TypeError):
        pass
    raise ReviewError('Missing or invalid GitHub review timestamp')


def sha(value):
    if not isinstance(value, str) or not SHA.fullmatch(value):
        raise ReviewError('Invalid Git object SHA')
    return value


def equal_name(value, expected):
    return isinstance(value, str) and value.casefold() == expected.casefold()


def user_login(user):
    login = user.get('login', '') if isinstance(user, dict) else ''
    return (login if isinstance(login, str) and LOGIN.fullmatch(login) and user.get('type') == 'User'
            and type(user.get('id')) is int and 0 < user['id'] != BOT_ID else None)


def same_human(client, user):
    login = user_login(user)
    if not login:
        return False
    current = client.get('/users/' + quote(login, safe=''), allow_404=True)
    return equal_name(user_login(current), login) and current['id'] == user['id']


def override_text(reason):
    if reason and (len(reason) > 500 or any(ord(c) < 32 or ord(c) == 127 for c in reason)):
        raise ReviewError('Override reason must be a single line of at most 500 characters')
    return reason.strip() if reason else ''


def review_override(review):
    body = review.get('body') or ''
    reasons = [line[len(OVERRIDE_COMMAND):] for line in body.splitlines() if line.startswith(OVERRIDE_COMMAND)]
    return override_text(reasons[0]) if len(reasons) == 1 else ''


def live_revision(client, snap):
    pull = client.pull(snap.number)
    head, base = pull.get('head', {}), pull.get('base', {})
    if (pull.get('state') != 'open' or pull.get('number') != snap.number
            or head.get('sha') != snap.head_sha or base.get('sha') != snap.base_sha
            or head.get('ref') != snap.head_ref or base.get('ref') != snap.base_ref
            or not equal_name((head.get('repo') or {}).get('full_name'), snap.head_repo)
            or not equal_name((base.get('repo') or {}).get('full_name'), snap.repository)
            or not equal_name((pull.get('user') or {}).get('login'), snap.author)
            or client.repository_info().get('default_branch') != snap.base_ref):
        raise StaleApproval('PR revision, author, state, or target branch changed; review the current revision')
    contributor = original_contributor(client, pull)
    if not equal_name(contributor, snap.contributor_login):
        raise StaleApproval('The originating contributor changed')
    ref = client.get(client.repo('/git/ref/heads/' + quote(snap.base_ref, safe='/')))
    if (ref.get('object') or {}).get('sha') != snap.base_sha:
        raise StaleApproval('The default branch advanced; review against its current revision')


def verify_relay(client, snap, run_id, actor):
    """A relay is a trigger hint, never the authority for approval."""
    if type(run_id) is not int or run_id <= 0:
        raise ReviewError('Invalid relay run ID')
    run = client.get(client.repo(f'/actions/runs/{run_id}'))
    if (run.get('id') != run_id or run.get('name') != 'Paper approval relay'
            or str(run.get('path', '')).split('@', 1)[0] != RELAY_WORKFLOW
            or run.get('event') != 'pull_request_review' or run.get('status') != 'completed'
            or run.get('conclusion') != 'success'
            or not equal_name((run.get('repository') or {}).get('full_name'), snap.repository)
            or not equal_name(user_login(run.get('actor')), actor) or not same_human(client, run.get('actor'))):
        raise ReviewError('The approval relay is not a successful matching human review event')
    associated = run.get('pull_requests')
    if not isinstance(associated, list):
        raise ReviewError('Missing PR associations in approval relay')
    if associated:
        match = any(pr.get('number') == snap.number and (pr.get('head') or {}).get('sha') == snap.head_sha
                    and (pr.get('base') or {}).get('sha') == snap.base_sha for pr in associated)
    else:
        # Fork runs sometimes omit associated pull requests. Require the exact
        # immutable fork revision and independently fetch the review below.
        match = (run.get('head_sha') == snap.head_sha and run.get('head_branch') == snap.head_ref
                 and equal_name((run.get('head_repository') or {}).get('full_name'), snap.head_repo))
    if not match:
        raise ReviewError('The approval relay does not identify the current PR revision; use manual dispatch if needed')


def approval_for(client, snap, actor, review_id=None, reason=''):
    """Only a current, real review by an explicitly authorized human can promote."""
    if (not isinstance(actor, str) or not LOGIN.fullmatch(actor) or equal_name(actor,snap.author)
            or not authorize(client, actor, snap.contributor_login)):
        raise StaleApproval('Approval actor is not an authorized independent human maintainer')
    marker = client.latest_review_state(snap.number,verify=True)
    if (not marker or any(marker.get(key) != value for key, value in snap.context.items())
            or marker.get('mixed') is not False or marker.get('state') not in ('completed', 'incomplete')):
        raise StaleApproval('A current deterministic and research review summary is required before approval')
    blockers = marker.get('blockers')
    if type(blockers) is not int or blockers < 0:
        raise ReviewError('Invalid review blocker count')
    if blockers and not reason:
        raise StaleApproval('Unresolved automated review blockers require an explicit maintainer override')
    comment_time = marker.get('comment_updated_at')
    timestamp(comment_time)
    summary_id = marker.get('comment_id')
    review_key = marker.get('review_key')
    run_id,run_attempt=marker.get('run_id'),marker.get('run_attempt')
    if (type(summary_id) is not int or summary_id <= 0 or not isinstance(review_key,str)
            or not re.fullmatch(r'[a-f0-9]{64}',review_key)
            or not isinstance(run_id,str) or not re.fullmatch(r'[1-9][0-9]{0,31}',run_id)
            or not isinstance(run_attempt,str) or not re.fullmatch(r'[1-9][0-9]{0,9}',run_attempt)):
        raise ReviewError('Invalid trusted review summary identity')
    # REST lists reviews chronologically. COMMENTED/PENDING reviews have no
    # approval effect; DISMISSED reviews never revive an earlier approval.
    latest = {}
    for review in client.reviews(snap.number):
        login = user_login(review.get('user'))
        if login and review.get('state') in ('APPROVED', 'CHANGES_REQUESTED', 'DISMISSED'):
            latest[login.casefold()] = review
    selected = latest.get(actor.casefold())
    if (not selected or selected.get('state') != 'APPROVED' or selected.get('commit_id') != snap.head_sha
            or not same_human(client, selected['user'])):
        raise StaleApproval('No effective APPROVED review by the maintainer for the current head')
    selected_id = selected.get('id')
    if type(selected_id) is not int or selected_id <= 0 or (review_id is not None and selected_id != review_id):
        raise StaleApproval('The supplied review is not the current effective approval')
    if reason and review_override(selected) != reason:
        raise StaleApproval('Override reason must match a single /override-paper-blockers line in the current APPROVED review')
    requests = [review for review in latest.values() if review.get('state') == 'CHANGES_REQUESTED']
    if len(requests) > 100:
        raise ReviewError('Too many substantive reviewer objections for automatic promotion')
    for review in requests:
        if authorize(client, user_login(review.get('user')), snap.contributor_login) and same_human(client, review.get('user')):
            raise StaleApproval('An authorized maintainer has an unresolved changes-requested review')
    approved_at = selected.get('submitted_at')
    if timestamp(approved_at) <= timestamp(comment_time):
        raise StaleApproval('Approval must demonstrably follow the current review summary; approve its current head and base')
    return Approval(user_login(selected['user']), selected_id, approved_at, summary_id, comment_time,
                    review_key,run_id,run_attempt,marker['state'], blockers, reason)


def prepare_records(snap):
    """Preserve every approved source value except an explicit draft status."""
    if snap.mixed or snap.invalid or snap.promotion or snap.head_ref.startswith(PROMOTION_PREFIX):
        raise ReviewError('This PR is not eligible for automatic paper promotion')
    if snap.publication_errors:
        raise ReviewError('Complete the publication requirements reported by deterministic review before promotion')
    paths = [proposal['path'] for proposal in snap.proposals]
    if not paths or len(set(paths)) != len(paths) or set(paths) != set(snap.changed_paths):
        raise ReviewError('Only a complete set of ordinary changed paper YAML files may be promoted')
    changes, converted = {}, []
    for proposal in snap.proposals:
        path, before, after, content = (proposal[k] for k in ('path','before','after','content'))
        match = PAPER_PATH.fullmatch(path)
        if not match or match[1] != proposal['paper_id'] or after.get('id') != match[1]:
            raise ReviewError('Invalid paper path or identity in promotion')
        if transition_errors(before, after) or not same_values(bounded_yaml(content), after):
            raise ReviewError('Unapproved field transition or inconsistent source bytes')
        status = after['verification']['status']
        if status == 'draft' and (before is None or before.get('verification', {}).get('status') == 'verified'):
            record = yaml_engine().load(content.decode('utf-8'))
            record['verification']['status'] = 'verified'
            promoted = format_paper(record).encode('utf-8')
            expected = deepcopy(after)
            expected['verification']['status'] = 'verified'
            if not same_values(bounded_yaml(promoted), expected):
                raise ReviewError('Promotion changed a non-status paper field')
            changes[path] = promoted
            converted.append(match[1])
        elif status == 'verified' and before and before['verification']['status'] == 'verified':
            changes[path] = content
        else:
            raise ReviewError('Unsupported paper status transition')
    return changes, sorted(converted)


def trusted_environment():
    # Do not forward the GitHub write token, model credentials, or Python/Git
    # environment overrides to the candidate validation subprocesses.
    keys = ('PATH','HOME','LANG','LC_ALL','LC_CTYPE','TZ','TMPDIR','SYSTEMROOT','WINDIR','PLAYWRIGHT_BROWSERS_PATH')
    return {**{key: os.environ[key] for key in keys if key in os.environ},
            'PYTHONDONTWRITEBYTECODE':'1', 'PYTHONUTF8':'1', 'PYTEST_DISABLE_PLUGIN_AUTOLOAD':'1'}


def validate_candidate(snap, changes, root=ROOT):
    """Use the immutable trusted base archive and apply only bounded YAML data."""
    environment = trusted_environment()
    with tempfile.TemporaryDirectory(prefix='cwm-paper-promotion-') as directory:
        workspace = Path(directory) / 'trusted'
        workspace.mkdir()
        archive = Path(directory) / 'trusted.tar'
        with archive.open('wb') as stream:
            subprocess.run(['git', 'archive', '--format=tar', snap.base_sha], cwd=root, env=environment,
                           stdout=stream, stderr=subprocess.PIPE, check=True, timeout=90)
        with tarfile.open(archive) as source:
            source.extractall(workspace, filter='data')
        proposals = {p['path']:p for p in snap.proposals}
        for path, content in changes.items():
            target = workspace / path
            if target.is_symlink() or target.parent.resolve() != workspace.resolve() / 'data/papers':
                raise ReviewError('Unexpected paper destination in trusted archive')
            previous = proposals[path]['before']
            if ((previous is None and target.exists()) or (previous is not None and
                    (not target.is_file() or not same_values(bounded_yaml(target.read_bytes()), previous)))):
                raise ReviewError('Trusted archive paper differs from its reviewed base value')
            target.write_bytes(content)
        python = sys.executable
        commands = [
            ('Schema', [python, 'scripts/schema.py', '--check']),
            ('Formatting', [python, 'scripts/format_papers.py', '--check']),
            ('Strict catalog', [python, 'scripts/build.py', '--check-data']),
            ('Full build', [python, 'scripts/build.py', '--out', 'dist']),
            ('Generated documents', [python, 'scripts/build.py', '--check-repo']),
            *[(f'Syntax {name}', ['node','--check',name]) for name in
              ('site/identity.js','site/query.js','site/views.js','site/app.js','scripts/query.cjs')],
            ('Node tests', ['node','--test','tests/home.test.cjs']),
            ('Python tests', [python,'-m','pytest','-q']),
        ]
        for label, command in commands:
            result = subprocess.run(command, cwd=workspace, env=environment, capture_output=True, timeout=300)
            if result.returncode:
                # Render untrusted diagnostics as escaped single-line data, never as runner commands.
                detail = (result.stdout + result.stderr)[-4000:].decode('utf-8', errors='replace').replace('::','∷')
                raise ReviewError(f'{label} failed: {json.dumps(detail, ensure_ascii=True)}')
            print(f'{label}: passed')


def blob_sha(content):
    return hashlib.sha1(f'blob {len(content)}\0'.encode() + content).hexdigest()


def tree_entries(client, tree):
    response = client.get(client.repo('/git/trees/' + sha(tree)), {'recursive':'1'})
    entries = response.get('tree')
    if response.get('sha') != tree or response.get('truncated') or not isinstance(entries, list):
        raise ReviewError('Cannot verify complete Git tree')
    result = {}
    for entry in entries:
        path = entry.get('path')
        if not isinstance(path, str) or path in result:
            raise ReviewError('Malformed Git tree path')
        kind, mode = entry.get('type'), entry.get('mode')
        # Directory path and mode matter; its SHA changes with descendant blobs.
        result[path] = (kind, mode, None if kind == 'tree' else sha(entry.get('sha')))
    return result


def expected_tree(client, snap, changes):
    base = client.get(client.repo('/git/commits/' + sha(snap.base_sha)))
    if base.get('sha') != snap.base_sha:
        raise ReviewError('The base commit does not match the approved revision')
    tree = sha((base.get('tree') or {}).get('sha'))
    rows = tree_entries(client, tree)
    for path, content in changes.items():
        rows[path] = ('blob','100644',blob_sha(content))
    return tree, rows


def verify_commit(client, commit_sha, base_sha, message, entries):
    commit = client.get(client.repo('/git/commits/' + sha(commit_sha)))
    parents = commit.get('parents') or []
    if (commit.get('sha') != commit_sha or str(commit.get('message','')).rstrip('\n') != message.rstrip('\n')
            or [parent.get('sha') for parent in parents] != [base_sha]
            or tree_entries(client, sha((commit.get('tree') or {}).get('sha'))) != entries):
        raise ReviewError('Promotion branch already exists with a different tree or approval; manual review required')
    return commit


def audit_message(snap, approval, converted):
    audit = {**snap.context, 'repository':snap.repository, 'contributor':snap.contributor_login, 'pr_author':snap.author,
             'reviewer':approval.reviewer, 'review_id':approval.review_id, 'approved_at':approval.approved_at,
             'summary_id':approval.summary_id, 'summary_updated_at':approval.summary_updated_at,
             'review_key':approval.review_key,'review_run_id':approval.review_run_id,'review_run_attempt':approval.review_run_attempt,
             'review_state':approval.review_state,
             'blockers':approval.blockers, 'override_reason':approval.override_reason,
             'converted':converted, 'papers':sorted(proposal['paper_id'] for proposal in snap.proposals)}
    return f'Promote approved papers from PR #{snap.number}\n\n' + AUDIT_PREFIX + json.dumps(audit, sort_keys=True, separators=(',', ':'), ensure_ascii=True), audit


def pr_body(snap, approval, commit_sha, commit_time, audit):
    # JSON safely preserves the explicit authorization reason and audit fields
    # in a code fence. Escaping backticks prevents escaping that fence.
    encoded = json.dumps({**audit,'conversion_sha':commit_sha,'conversion_time':commit_time},indent=2,sort_keys=True,ensure_ascii=True).replace('`','\\u0060')
    return (f'This maintainer promotion carries the exact human-approved paper proposal from '
            f'#{snap.number} (`{snap.head_sha}`) onto the reviewed base `{snap.base_sha}`.\n\n'
            f'The status conversion changes only `verification.status` for submitted draft papers. '
            f'Existing verified corrections retain their submitted source values.\n\n'
            f'Approval: {approval.reviewer}, [review {approval.review_id}](https://github.com/{snap.repository}/pull/{snap.number}#pullrequestreview-{approval.review_id}).\n\n'
            'Normal required checks and branch protection apply to this promotion PR. The original review '
            'does not approve any later contributor commit. If the original approval is withdrawn, stop and review again.\n\n'
            f'### Promotion audit\n\n```json\n{encoded}\n```')


def open_promotion(client, snap, approval, changes, converted, check_current):
    """Create a content-bound branch without updating the original PR or the default branch."""
    branch = f'{PROMOTION_PREFIX}pr-{snap.number}-{snap.head_sha}-{snap.base_sha}-review-{approval.review_id}'
    ref_path = client.repo('/git/ref/heads/' + quote(branch, safe='/'))
    message, audit = audit_message(snap, approval, converted)
    base_tree, entries = expected_tree(client, snap, changes)
    ref = client.get(ref_path, allow_404=True)
    check_current()
    if ref is None:
        rows = []
        for path, content in sorted(changes.items()):
            live_revision(client,snap)
            blob = client.post(client.repo('/git/blobs'), {'content':base64.b64encode(content).decode('ascii'), 'encoding':'base64'})
            if blob.get('sha') != blob_sha(content):
                raise ReviewError('GitHub returned an unexpected paper blob SHA')
            rows.append({'path':path,'mode':'100644','type':'blob','sha':blob['sha']})
        live_revision(client,snap)
        tree = client.post(client.repo('/git/trees'), {'base_tree':base_tree,'tree':rows})
        tree_id = sha(tree.get('sha'))
        if tree_entries(client, tree_id) != entries:
            raise ReviewError('Promotion tree contains an unexpected change')
        check_current()
        commit = client.post(client.repo('/git/commits'), {'message':message,'tree':tree_id,'parents':[snap.base_sha]})
        commit_sha = sha(commit.get('sha'))
        check_current()
        try:
            ref = client.post(client.repo('/git/refs'), {'ref':'refs/heads/'+branch,'sha':commit_sha})
        except ReviewError:
            # A retry may have created the deterministic branch before the runner
            # saw the response. Validate its exact content instead of updating it.
            ref = client.get(ref_path, allow_404=True)
            if ref is None:
                raise
    if ref.get('ref') != 'refs/heads/'+branch or (ref.get('object') or {}).get('type') != 'commit':
        raise ReviewError('Unexpected promotion reference')
    commit_sha = sha(ref['object'].get('sha'))
    commit = verify_commit(client, commit_sha, snap.base_sha, message, entries)
    commit_time = (commit.get('committer') or {}).get('date')
    timestamp(commit_time)
    body = pr_body(snap, approval, commit_sha, commit_time, audit)
    owner = snap.repository.split('/', 1)[0]

    def check_ref():
        live = client.get(ref_path, allow_404=True)
        if not live or (live.get('object') or {}).get('sha') != commit_sha:
            raise ReviewError('The promotion branch changed; do not merge or publish its current head')

    def existing_pr():
        candidates = client.pages(client.repo('/pulls'), {'state':'all','head':f'{owner}:{branch}','base':snap.base_ref}, max_items=100)
        if not candidates:
            return None
        if len(candidates) != 1:
            raise ReviewError('More than one promotion PR already exists; manual review required')
        pull = candidates[0]
        if (not equal_name((pull.get('head', {}).get('repo') or {}).get('full_name'), snap.repository)
                or pull.get('head', {}).get('ref') != branch or pull.get('head', {}).get('sha') != commit_sha
                or pull.get('base', {}).get('ref') != snap.base_ref or pull.get('body') != body
                or (pull.get('user') or {}).get('login') != BOT_LOGIN or (pull.get('user') or {}).get('id') != BOT_ID
                or (pull.get('user') or {}).get('type') != 'Bot'):
            raise ReviewError('Existing promotion PR is inconsistent with this approval; manual review required')
        return pull

    check_current()
    check_ref()
    pull = existing_pr()
    if pull is None:
        check_current()
        check_ref()
        try:
            pull = client.post(client.repo('/pulls'), {'title':f'Promote approved papers from PR #{snap.number}',
                        'head':branch,'base':snap.base_ref,'body':body,'draft':False})
        except ReviewError:
            pull = existing_pr()
            if pull is None:
                raise
    if pull.get('state') == 'open':
        try:
            check_ref()
            check_current()
            inspected, inspected_audit = promotion_identity(client,pull)
            if inspected['sha'] != commit_sha or inspected_audit != audit:
                raise ReviewError('Promotion PR identity changed')
        except ReviewError as exc:
            raise ReviewError(f'Promotion PR #{pull.get("number")} must not be merged; its promotion proof needs rechecking') from exc
    return {'state':'promotion_pr' if pull.get('state')=='open' else 'promotion_closed',
            'number':pull['number'], 'branch':branch, 'conversion_sha':commit_sha}


def promotion_identity(client, pull):
    """Read a bot promotion's exact audit, without trusting it as approval."""
    if not trusted_promotion(pull,client.repository):
        raise ReviewError('PR is not a reserved same-repository bot promotion')
    head = pull.get('head') or {}
    commit_sha = sha(head.get('sha'))
    commit = client.get(client.repo('/git/commits/' + commit_sha))
    message = str(commit.get('message','')).rstrip('\n')
    if commit.get('sha') != commit_sha or len(message) > 12000 or message.count('\n'+AUDIT_PREFIX) != 1:
        raise ReviewError('Promotion commit does not contain its expected audit record')
    prefix, raw = message.split('\n\n'+AUDIT_PREFIX,1) if '\n\n'+AUDIT_PREFIX in message else ('','')
    try:
        audit = json.loads(raw)
        keys = {'repository','pr_number','head_sha','base_sha','contributor','pr_author','reviewer','review_id',
                'approved_at','summary_id','summary_updated_at','review_key','review_run_id','review_run_attempt',
                'review_state','blockers','override_reason','converted','papers'}
        if not isinstance(audit,dict) or set(audit) != keys or not equal_name(audit['repository'],client.repository):
            raise ValueError()
        if raw != json.dumps(audit,sort_keys=True,separators=(',',':'),ensure_ascii=True):
            raise ValueError()
        number = audit['pr_number']
        if (type(number) is not int or not 0 < number < 2**31 or prefix != f'Promote approved papers from PR #{number}'
                or not LOGIN.fullmatch(audit['contributor']) or not LOGIN.fullmatch(audit['reviewer'])
                or not (audit['pr_author']==BOT_LOGIN or LOGIN.fullmatch(audit['pr_author']))
                or any(type(audit[k]) is not int or audit[k] <= 0 for k in ('review_id','summary_id'))
                or type(audit['blockers']) is not int or audit['blockers']<0
                or not re.fullmatch(r'[a-f0-9]{64}',audit['review_key']) or audit['review_state'] not in ('completed','incomplete')
                or not re.fullmatch(r'[1-9][0-9]{0,31}',audit['review_run_id']) or not re.fullmatch(r'[1-9][0-9]{0,9}',audit['review_run_attempt'])
                or override_text(audit['override_reason']) != audit['override_reason']):
            raise ValueError()
        original_head, original_base = sha(audit['head_sha']), sha(audit['base_sha'])
        if head.get('ref') != f'{PROMOTION_PREFIX}pr-{number}-{original_head}-{original_base}-review-{audit["review_id"]}':
            raise ValueError()
        if [p.get('sha') for p in commit.get('parents',[])] != [original_base]:
            raise ValueError()
        for key in ('papers','converted'):
            values = audit[key]
            if (not isinstance(values,list) or not values or len(values)>100
                    or any(not isinstance(value,str) or not PAPER_PATH.fullmatch(f'data/papers/{value}.yaml') for value in values)
                    or values!=sorted(set(values))):
                raise ValueError()
        if not set(audit['converted']) <= set(audit['papers']):
            raise ValueError()
        timestamp(audit['approved_at'])
        timestamp(audit['summary_updated_at'])
        commit_time = (commit.get('committer') or {}).get('date')
        timestamp(commit_time)
    except (ValueError,TypeError,KeyError,AttributeError) as exc:
        raise ReviewError('Malformed promotion audit record') from exc
    # The body and branch identify an immutable promotion we created. An edited
    # or repurposed branch is left alone and fails the automatic proof.
    recorded = Snapshot(audit['repository'],number,original_head,original_base,'','','',audit['pr_author'],'open',True,
                        contributor=audit['contributor'])
    approval = recorded_approval(audit)
    if pull.get('body') != pr_body(recorded,approval,commit_sha,commit_time,audit):
        raise ReviewError('Promotion PR audit body does not match its commit')
    if not equal_name((pull.get('base',{}).get('repo') or {}).get('full_name'),client.repository):
        raise ReviewError('Promotion PR targets an unexpected repository')
    return commit,audit


def recorded_approval(audit):
    return Approval(audit['reviewer'],audit['review_id'],audit['approved_at'],audit['summary_id'],
                    audit['summary_updated_at'],audit['review_key'],audit['review_run_id'],audit['review_run_attempt'],
                    audit['review_state'],audit['blockers'],audit['override_reason'])


def verify_promotion_pr(client, number, root=ROOT):
    """Reconstruct the exact promoted tree and independently authenticate its original approval."""
    proposed = client.pull(number)
    commit,audit = promotion_identity(client,proposed)
    if (proposed.get('state') != 'open' or proposed.get('base',{}).get('sha') != audit['base_sha']
            or proposed.get('base',{}).get('ref') != client.repository_info().get('default_branch')):
        raise ReviewError('Promotion PR no longer has its reviewed base')
    snap = snapshot(client,audit['pr_number'],root=root)
    if (any(audit[key]!=value for key,value in snap.context.items()) or snap.author!=audit['pr_author']
            or not equal_name(snap.contributor_login,audit['contributor'])):
        raise StaleApproval('Original PR or contributor changed')
    live_revision(client,snap)
    changes,converted = prepare_records(snap)
    approval = approval_for(client,snap,audit['reviewer'],audit['review_id'],audit['override_reason'])
    if approval != recorded_approval(audit):
        raise StaleApproval('Original approval or automated review changed')
    message,expected_audit = audit_message(snap,approval,converted)
    if audit != expected_audit:
        raise ReviewError('Promotion audit is inconsistent with the reviewed source')
    _,entries = expected_tree(client,snap,changes)
    verify_commit(client,commit['sha'],snap.base_sha,message,entries)
    live_revision(client,snap)
    if approval_for(client,snap,approval.reviewer,approval.review_id,approval.override_reason) != approval:
        raise StaleApproval('Original approval changed during promotion verification')
    current = client.pull(number)
    if (current.get('state')!='open' or not trusted_promotion(current,client.repository)
            or current.get('head',{}).get('sha')!=commit['sha'] or current.get('head',{}).get('ref')!=proposed['head']['ref']
            or current.get('body')!=proposed.get('body') or current.get('base',{}).get('sha')!=audit['base_sha']
            or current.get('base',{}).get('ref')!=proposed['base']['ref']):
        raise ReviewError('Promotion PR changed during verification')
    return {'state':'promotion_verified','number':number,'conversion_sha':commit['sha']}


def stale_reason(client,audit):
    source = client.pull(audit['pr_number'])
    head,base = source.get('head',{}),source.get('base',{})
    if source.get('number')!=audit['pr_number'] or source.get('state') not in ('open','closed'):
        raise ReviewError('Invalid source PR API response')
    sha(head.get('sha'))
    sha(base.get('sha'))
    if (source.get('state')!='open' or head.get('sha')!=audit['head_sha'] or base.get('sha')!=audit['base_sha']
            or base.get('ref')!=client.repository_info().get('default_branch')):
        return 'Original PR closed or advanced'
    author = (source.get('user') or {}).get('login')
    contributor = original_contributor(client,source)
    if author!=audit['pr_author'] or not equal_name(contributor,audit['contributor']):
        return 'Original contributor changed'
    snap = Snapshot(audit['repository'],audit['pr_number'],audit['head_sha'],audit['base_sha'],
                    (head.get('repo') or {}).get('full_name',''),head.get('ref',''),base.get('ref',''),
                    author,'open',bool(source.get('draft')),contributor=contributor)
    # A changed or missing summary already invalidates the earlier approval.
    # Reconciliation can safely close an unchanged bot PR before the new
    # workflow has completed and its replacement proof becomes available.
    latest = client.latest_review_state(snap.number)
    expected = {**snap.context, 'mixed': False, 'comment_id': audit['summary_id'],
                'comment_updated_at': audit['summary_updated_at'],
                'review_key': audit['review_key'], 'run_id': audit['review_run_id'],
                'run_attempt': audit['review_run_attempt'], 'state': audit['review_state'],
                'blockers': audit['blockers']}
    if not latest or any(latest.get(key) != value for key, value in expected.items()):
        return 'Original review summary was replaced or removed'
    try:
        live_revision(client,snap)
        approval=approval_for(client,snap,audit['reviewer'],audit['review_id'],audit['override_reason'])
    except StaleApproval as exc:
        return str(exc)
    if approval!=recorded_approval(audit):
        return 'Original approval or review summary changed'
    return None


def reconcile(client, number):
    """Close only stale, unchanged bot-created promotion PRs, never an original/human PR."""
    if type(number) is not int or not 0 < number < 2**31:
        raise ReviewError('Invalid original PR number')
    prefix = f'{PROMOTION_PREFIX}pr-{number}-'
    candidates = client.pages(client.repo('/pulls'),{'state':'open'},max_items=300)
    closed=[]
    for item in candidates:
        if not trusted_promotion(item,client.repository) or not str(item.get('head',{}).get('ref','')).startswith(prefix):
            continue
        target=item.get('number')
        if type(target) is not int or not 0 < target < 2**31 or target==number:
            raise ReviewError('Unexpected promotion PR number')
        current=client.pull(target)
        if current.get('state')!='open':
            continue
        commit,audit=promotion_identity(client,current)
        if audit['pr_number']!=number:
            raise ReviewError('Reserved promotion branch refers to a different original PR')
        reason=stale_reason(client,audit)
        if reason is None:
            continue
        # Recheck the source and current promotion identity before closing. A
        # failed API call propagates instead of being treated as revoked approval.
        live=client.pull(target)
        if live.get('state')!='open':
            continue
        live_commit,live_audit=promotion_identity(client,live)
        if live_commit['sha']!=commit['sha'] or live_audit!=audit or live.get('body')!=current.get('body'):
            raise ReviewError('Promotion PR changed while reconciling; manual inspection required')
        if stale_reason(client,audit) is not None:
            client.patch(client.repo(f'/pulls/{target}'),{'state':'closed'})
            closed.append(target)
    return {'state':'reconciled','number':number,'closed':closed}


def existing_promotion(client, snap, root):
    """Reuse an already current promotion, even for another eligible reviewer."""
    prefix = f'{PROMOTION_PREFIX}pr-{snap.number}-'
    candidates = [pr for pr in client.pages(client.repo('/pulls'),{'state':'open'},max_items=300)
                  if trusted_promotion(pr,client.repository) and str(pr.get('head',{}).get('ref','')).startswith(prefix)]
    if not candidates:
        return None
    if len(candidates)!=1:
        raise ReviewError('Multiple open promotion PRs exist for this source; manual review required')
    candidate=candidates[0]
    number=candidate.get('number')
    if type(number) is not int or not 0 < number < 2**31 or number==snap.number:
        raise ReviewError('Unexpected existing promotion PR number')
    verified=verify_promotion_pr(client,number,root)
    if verified['conversion_sha']!=candidate.get('head',{}).get('sha'):
        raise ReviewError('Existing promotion changed during inspection; retry')
    return {'state':'promotion_pr','number':number,'branch':candidate['head']['ref'],
            'conversion_sha':verified['conversion_sha']}


def promote(client, number, actor, review_id=None, override_reason='', relay_run_id=None,
            *, root=ROOT, validate=validate_candidate):
    reason = override_text(override_reason)
    if relay_run_id is not None and (review_id is None or reason):
        raise ReviewError('Relay promotion requires its review ID; blocker overrides require explicit manual dispatch')
    if not isinstance(actor, str) or not LOGIN.fullmatch(actor):
        raise ReviewError('Invalid human review actor')
    snap = snapshot(client, number, root=root)
    if (snap.state != 'open' or not LOGIN.fullmatch(snap.contributor_login or '')
            or not (LOGIN.fullmatch(snap.author or '') or snap.author==BOT_LOGIN)
            or not trusted_base_matches(root, snap.base_sha)):
        raise ReviewError('Trusted checkout must match the open PR base SHA')
    changes, converted = prepare_records(snap)
    if relay_run_id is not None:
        verify_relay(client, snap, relay_run_id, actor)
    live_revision(client, snap)
    approval = approval_for(client, snap, actor, review_id, reason)
    validate(snap, changes, root)

    def check_current():
        live_revision(client, snap)
        fresh = approval_for(client, snap, actor, approval.review_id, reason)
        if fresh != approval:
            raise ReviewError('Approval or automated review changed during promotion')

    check_current()
    if not converted:
        # Human-approved corrections retain the existing verified status. No
        # generated commit or promotion PR is needed solely to restate it.
        return {'state':'approved_correction', 'number':number, 'head_sha':snap.head_sha}
    # A superseded approval can have a closed promotion from the same head.
    # Reconcile it and reuse any still-valid promotion before creating another
    # deterministic branch tied to the new effective review.
    reconcile(client,number)
    current=existing_promotion(client,snap,root)
    check_current()
    if current is not None:
        return current
    return open_promotion(client, snap, approval, changes, converted, check_current)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    action = sub.add_parser('promote')
    action.add_argument('--repository', required=True)
    action.add_argument('--pr', type=int, required=True)
    action.add_argument('--actor', required=True)
    action.add_argument('--review-id', type=int)
    action.add_argument('--override-reason', default='')
    action.add_argument('--relay-run-id', type=int)
    for mode in ('verify','reconcile'):
        command=sub.add_parser(mode)
        command.add_argument('--repository',required=True)
        command.add_argument('--pr',type=int,required=True)
    args = parser.parse_args(argv)
    try:
        client=GitHub(args.repository,os.environ.get('GITHUB_TOKEN'))
        if args.command=='verify': result=verify_promotion_pr(client,args.pr)
        elif args.command=='reconcile': result=reconcile(client,args.pr)
        else: result=promote(client,args.pr,args.actor,args.review_id,args.override_reason,args.relay_run_id)
        print(json.dumps(result, ensure_ascii=True))
        if output := os.environ.get('GITHUB_OUTPUT'):
            with open(output,'a',encoding='utf-8') as stream:
                for key in ('state','number','branch','conversion_sha'):
                    if key in result:
                        value=str(result[key])
                        if not re.fullmatch(r'[A-Za-z0-9_/-]+',value):
                            raise ReviewError('Invalid workflow output')
                        stream.write(f'{key}={value}\n')
        return 0
    except (ReviewError, OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError, AttributeError) as exc:
        # Never emit raw remote exception text with workflow control lines.
        print('Promotion stopped: ' + json.dumps(str(exc).replace('::','∷')[:5000], ensure_ascii=True), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
