"""Trusted, bounded GitHub PR data access shared by review and promotion.

Never check out a proposed revision. Git objects are fetched by their immutable
SHA, and only ordinary paper YAML files are parsed as research data.
"""

import base64
import binascii
import hashlib
import json
import os
import re
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from catalog import (ROOT, MAX_FILE_BYTES, PaperDataError, decode_paper_yaml, load_catalog,
                     resource_status, validate_catalog)
from format_papers import format_paper, yaml_engine

REPO = re.compile(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z')
LOGIN = re.compile(r'[A-Za-z0-9-]{1,39}\Z')
SHA = re.compile(r'[a-f0-9]{40}\Z')
PAPER_PATH = re.compile(r'data/papers/([a-z0-9]+(?:-[a-z0-9]+)*)\.yaml\Z')
MAX_API_BYTES = 8 * 1024 * 1024
MAX_CHANGED_FILES = 300
BOT_LOGIN = 'github-actions[bot]'
BOT_ID = 41898282
PROMOTION_PREFIX = 'paper-promotion/'
MARKER = '<!-- cwm-paper-review:'
MARKER_RE = re.compile(r'^<!-- cwm-paper-review:([A-Za-z0-9_-]+) -->\n')
STATES = {'pending', 'validation_failed', 'completed', 'incomplete'}


class ReviewError(ValueError):
    """A safe operational or validation error for a PR review."""


class GitHubRequestError(ReviewError):
    def __init__(self, method, status):
        self.status = status
        super().__init__(f'GitHub {method} failed (HTTP {status})')


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class GitHub:
    """Small REST client; credentials are sent exclusively to api.github.com."""

    def __init__(self, repository, token):
        if not isinstance(repository, str) or not REPO.fullmatch(repository):
            raise ReviewError('Invalid repository name')
        if not token:
            raise ReviewError('GitHub token is unavailable')
        self.repository = repository
        self._token = token
        self._opener = build_opener(NoRedirect())
        self._verified_proofs = set()

    def repo(self, suffix='', repository=None):
        name = repository or self.repository
        if not REPO.fullmatch(name):
            raise ReviewError('Invalid repository name')
        return '/repos/' + name + suffix

    def request(self, method, path, data=None, params=None, allow_404=False, anonymous=False):
        if not path.startswith('/') or path.startswith('//') or any(c in path for c in ('?', '#', '\\', '\r', '\n')):
            raise ReviewError('Invalid API path')
        url = 'https://api.github.com' + path + ('?' + urlencode(params) if params else '')
        if anonymous and method != 'GET':
            raise ReviewError('Anonymous GitHub requests are read-only')
        headers = {'Accept': 'application/vnd.github+json',
                   'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'AwesomeCodeWorldModel-review'}
        if not anonymous:
            headers['Authorization'] = 'Bearer ' + self._token
        body = None if data is None else json.dumps(data, ensure_ascii=False, allow_nan=False).encode('utf-8')
        if body is not None:
            headers['Content-Type'] = 'application/json'
        try:
            with self._opener.open(Request(url, data=body, headers=headers, method=method), timeout=25) as response:
                raw = response.read(MAX_API_BYTES + 1)
                if len(raw) > MAX_API_BYTES:
                    raise ReviewError('GitHub response exceeds the size limit')
                return json.loads(raw) if raw else None
        except HTTPError as exc:
            if allow_404 and exc.code == 404:
                return None
            raise GitHubRequestError(method, exc.code) from None
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ReviewError(f'GitHub {method} failed ({type(exc).__name__})') from None

    def get(self, path, params=None, allow_404=False):
        return self.request('GET', path, params=params, allow_404=allow_404)

    def get_public(self, path, params=None):
        return self.request('GET', path, params=params, anonymous=True)

    def post(self, path, data):
        return self.request('POST', path, data=data)

    def patch(self, path, data):
        return self.request('PATCH', path, data=data)

    def pages(self, path, params=None, max_items=1000):
        result = []
        for page in range(1, (max_items // 100) + 2):
            batch = self.get(path, {**(params or {}), 'per_page': 100, 'page': page})
            if not isinstance(batch, list):
                raise ReviewError('Unexpected GitHub list response')
            result.extend(batch)
            if len(result) > max_items:
                raise ReviewError('GitHub list exceeds the configured limit')
            if len(batch) < 100:
                return result
        raise ReviewError('GitHub pagination limit reached')

    def pull(self, number):
        if type(number) is not int or not 0 < number < 2**31:
            raise ReviewError('Invalid pull request number')
        return self.get(self.repo(f'/pulls/{number}'))

    def repository_info(self):
        return self.get(self.repo())

    def permission(self, login):
        if not LOGIN.fullmatch(login or ''):
            return None
        value = self.get(self.repo('/collaborators/' + quote(login, safe='') + '/permission'), allow_404=True)
        return value.get('permission') if isinstance(value, dict) else None

    def comments(self, number):
        return self.pages(self.repo(f'/issues/{number}/comments'), max_items=1000)

    def reviews(self, number):
        return self.pages(self.repo(f'/pulls/{number}/reviews'), max_items=1000)

    def latest_review_state(self, number, verify=False):
        comment = review_comment(self.comments(number), number)
        if comment is None:
            return None
        state = decode_marker(comment['body'])
        proof = comment_proof(self.repository, comment, state)
        if verify:
            self.verify_review_proof(proof)
        return {**state, 'comment_id': comment['id'], 'comment_updated_at': comment['updated_at']}

    def verify_review_proof(self, proof):
        """Authenticate the exact summary against a trusted workflow's immutable artifact."""
        state = proof['marker']
        key = hashlib.sha256(json.dumps(proof, sort_keys=True, ensure_ascii=True).encode()).hexdigest()
        if key in self._verified_proofs:
            return
        try:
            reviewed = datetime.fromisoformat(state['reviewed_at'].replace('Z','+00:00'))
            age = datetime.now(timezone.utc) - reviewed
        except (ValueError, TypeError):
            raise ReviewError('Invalid review publication timestamp') from None
        if not timedelta(minutes=-1) <= age <= timedelta(days=7):
            raise ReviewError('Automated review is stale; request an updated review before approval')
        if not re.fullmatch(r'[1-9][0-9]*', state['run_id']):
            raise ReviewError('Review summary has no trusted workflow run')
        run_id = int(state['run_id'])
        run = self.get(self.repo(f'/actions/runs/{run_id}'))
        default_branch = self.repository_info().get('default_branch')
        if (run.get('id') != run_id or run.get('name') != 'Automated paper review'
                or str(run.get('path','')).split('@',1)[0] != '.github/workflows/paper-review.yml'
                or run.get('event') not in ('pull_request_target','issue_comment','workflow_dispatch')
                or run.get('status') != 'completed' or run.get('conclusion') not in ('success','failure')
                or (run.get('repository') or {}).get('full_name','').casefold() != self.repository.casefold()
                or (run.get('head_repository') or {}).get('full_name','').casefold() != self.repository.casefold()
                or run.get('head_branch') != default_branch or run.get('head_sha') != state['base_sha']):
            raise ReviewError('Review publication is not a completed trusted default-branch workflow; retry after publication finishes')
        name = 'paper-review-proof-' + state['run_attempt']
        response = self.get(self.repo(f'/actions/runs/{run_id}/artifacts'), {'name':name,'per_page':2})
        artifacts = response.get('artifacts') or []
        if response.get('total_count') != 1 or len(artifacts) != 1:
            raise ReviewError('Missing or ambiguous review publication proof')
        artifact = artifacts[0]
        if (artifact.get('name') != name or artifact.get('expired') is not False
                or type(artifact.get('id')) is not int or artifact['id'] <= 0
                or type(artifact.get('size_in_bytes')) is not int or not 0 < artifact['size_in_bytes'] <= 32*1024
                or (artifact.get('workflow_run') and artifact['workflow_run'].get('id') != run_id)):
            raise ReviewError('Invalid review publication artifact')
        from workflow_bridge import download_archive, read_json_archive
        data = download_archive(self.repository, artifact['id'], self._token)
        if artifact.get('digest') and artifact['digest'] != 'sha256:' + hashlib.sha256(data).hexdigest():
            raise ReviewError('Review publication proof digest mismatch')
        published = read_json_archive(data, 'review-proof.json')
        if json.dumps(published,sort_keys=True,ensure_ascii=True) != json.dumps(proof,sort_keys=True,ensure_ascii=True):
            raise ReviewError('Live review summary differs from its trusted publication proof')
        self._verified_proofs.add(key)


def authorize(client, login, pr_author=None, allowlist=None):
    """Only explicitly trusted human owners/maintainers with live write access."""
    if not LOGIN.fullmatch(login or '') or login.casefold() == (pr_author or '').casefold():
        return False
    configured = os.getenv('PAPER_REVIEW_MAINTAINERS', '') if allowlist is None else allowlist
    if isinstance(configured, str):
        allowed = {value.strip().casefold() for value in configured.split(',') if value.strip()}
    else:
        allowed = {value.casefold() for value in configured}
    owner = client.repository_info().get('owner', {})
    if owner.get('type') == 'User' and LOGIN.fullmatch(owner.get('login', '')):
        allowed.add(owner['login'].casefold())
    if login.casefold() not in allowed:
        return False
    user = client.get('/users/' + quote(login, safe=''), allow_404=True)
    return (isinstance(user, dict) and user.get('type') == 'User' and
            str(user.get('login', '')).casefold() == login.casefold() and
            client.permission(login) in ('admin', 'maintain', 'write'))


def trusted_promotion(pr, repository):
    user = pr.get('user') or {}
    head = pr.get('head') or {}
    return (user.get('login') == BOT_LOGIN and user.get('id') == BOT_ID and user.get('type') == 'Bot'
            and (head.get('repo') or {}).get('full_name', '').casefold() == repository.casefold()
            and str(head.get('ref', '')).startswith(PROMOTION_PREFIX))


def original_contributor(client, pr):
    """Resolve the human behind an issue-generated draft, without trusting its body."""
    user = pr.get('user') or {}
    login = user.get('login', '')
    if user.get('type') == 'User' and LOGIN.fullmatch(login or ''):
        return login
    head = pr.get('head') or {}
    match = re.fullmatch(r'paper/issue-([1-9][0-9]*)', str(head.get('ref','')))
    if (not match or user.get('type') != 'Bot' or user.get('login') != BOT_LOGIN or user.get('id') != BOT_ID
            or (head.get('repo') or {}).get('full_name','').casefold() != client.repository.casefold()):
        return None
    number = int(match[1])
    issue = client.get(client.repo(f'/issues/{number}'))
    author = (issue.get('user') or {}) if isinstance(issue, dict) else {}
    if (issue and issue.get('number') == number and 'pull_request' not in issue and author.get('type') == 'User'
            and LOGIN.fullmatch(author.get('login','')) and type(author.get('id')) is int and author['id'] > 0):
        return author['login']
    return None


def trusted_base_matches(root, base_sha):
    if not SHA.fullmatch(base_sha or ''):
        return False
    try:
        return subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip() == base_sha
    except (OSError, subprocess.CalledProcessError):
        return False


def bounded_yaml(content):
    """Reject recursive/expanded YAML, excessive depth, duplicate keys and unsafe tags."""
    try:
        record = decode_paper_yaml(content)
        text = content.decode('utf-8')
        if 'resource_status' in record:
            raise ReviewError('Derived fields cannot occur in paper source YAML')
        canonical = format_paper(yaml_engine().load(text))
        if canonical != text:
            raise ReviewError('Paper YAML is not formatted; run scripts/format_papers.py --write')
        return record
    except (PaperDataError, UnicodeError, RecursionError, TypeError, ValueError) as exc:
        if isinstance(exc, ReviewError):
            raise
        raise ReviewError(f'Invalid paper YAML ({type(exc).__name__})') from None
    except Exception as exc:
        # ruamel.yaml has its own parser exceptions; keep untrusted text out of logs.
        raise ReviewError(f'Paper formatting failed ({type(exc).__name__})') from None


def transition_errors(before, after):
    """Changes that a contributor cannot grant through the paper YAML."""
    if after is None:
        return ['Paper deletion requires manual review']
    before = before or {}
    errors = []
    previous_status = (before.get('verification') or {}).get('status')
    status = (after.get('verification') or {}).get('status')
    if status == 'verified' and previous_status != 'verified':
        errors.append('verification.status: only trusted approval promotion may introduce verified status')
    previous = before.get('module_coverage') or {}
    for name, module in (after.get('module_coverage') or {}).items():
        if isinstance(module, dict) and module.get('status') == 'reviewed' and module != previous.get(name):
            errors.append(f'module_coverage.{name}: a contributor cannot grant reviewed status')
    return errors


def _tree(client, repository, tree_sha, anonymous=False):
    if not SHA.fullmatch(tree_sha or ''):
        raise ReviewError('Invalid Git tree SHA')
    read = client.get_public if anonymous else client.get
    response = read(client.repo('/git/trees/' + tree_sha, repository))
    if response.get('sha') != tree_sha or response.get('truncated') or not isinstance(response.get('tree'), list):
        raise ReviewError('Incomplete or inconsistent Git tree')
    entries = response['tree']
    result = {entry['path']: entry for entry in entries}
    if len(result) != len(entries):
        raise ReviewError('Duplicate Git tree paths')
    return result


def paper_tree(client, repository, commit_sha, anonymous=False):
    read = client.get_public if anonymous else client.get
    commit = read(client.repo('/git/commits/' + commit_sha, repository))
    if commit.get('sha') != commit_sha:
        raise ReviewError('Git commit SHA mismatch')
    entries = _tree(client, repository, (commit.get('tree') or {}).get('sha'), anonymous)
    for part in ('data', 'papers'):
        directory = entries.get(part, {})
        if directory.get('type') != 'tree' or directory.get('mode') != '040000':
            raise ReviewError('Paper directory is not an ordinary Git tree')
        entries = _tree(client, repository, directory.get('sha'), anonymous)
    return entries


def paper_blob(client, repository, entry, expected_sha, anonymous=False):
    if (entry.get('type') != 'blob' or entry.get('mode') != '100644' or entry.get('sha') != expected_sha
            or not SHA.fullmatch(expected_sha or '') or type(entry.get('size')) is not int
            or not 0 <= entry['size'] <= MAX_FILE_BYTES):
        raise ReviewError('Paper file is not a bounded ordinary Git blob')
    read = client.get_public if anonymous else client.get
    blob = read(client.repo('/git/blobs/' + expected_sha, repository))
    if blob.get('encoding') != 'base64' or blob.get('sha') != expected_sha or blob.get('size') != entry['size']:
        raise ReviewError('Inconsistent Git blob response')
    try:
        content = base64.b64decode(''.join(blob['content'].split()), validate=True)
    except (binascii.Error, KeyError, TypeError, AttributeError, ValueError):
        raise ReviewError('Invalid Git blob encoding') from None
    digest = hashlib.sha1(f'blob {len(content)}\0'.encode() + content).hexdigest()
    if len(content) != entry['size'] or digest != expected_sha:
        raise ReviewError('Git blob content SHA or size mismatch')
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
    promotion: bool = False
    taxonomy: dict = field(default_factory=dict)
    contributor: str | None = None
    publication_errors: list = field(default_factory=list)

    @property
    def contributor_login(self):
        return self.contributor or self.author

    @property
    def context(self):
        return {'pr_number': self.number, 'head_sha': self.head_sha, 'base_sha': self.base_sha}


def _same_revision(client, snap):
    live = client.pull(snap.number)
    return (live.get('state') == 'open' and live.get('head', {}).get('sha') == snap.head_sha
            and live.get('base', {}).get('sha') == snap.base_sha
            and (live.get('base', {}).get('repo') or {}).get('full_name', '').casefold() == snap.repository.casefold())


def snapshot(client, number, *, max_papers=20, root=ROOT, inspect=True):
    """Use the trusted checkout for the base and API blobs for proposed YAML."""
    root = Path(root)
    pr = client.pull(number)
    head, base = pr.get('head', {}), pr.get('base', {})
    head_repo = (head.get('repo') or {}).get('full_name', '')
    base_repo = (base.get('repo') or {}).get('full_name', '')
    if (pr.get('number') != number or not SHA.fullmatch(head.get('sha', '')) or not SHA.fullmatch(base.get('sha', ''))
            or not REPO.fullmatch(head_repo) or base_repo.casefold() != client.repository.casefold()):
        raise ReviewError('Invalid or inaccessible PR revision')
    result = Snapshot(client.repository, number, head['sha'], base['sha'], head_repo, head.get('ref', ''),
                      base.get('ref', ''), (pr.get('user') or {}).get('login', ''), pr.get('state', ''), bool(pr.get('draft')))
    result.promotion = trusted_promotion(pr, client.repository)
    if result.state != 'open' or result.base_ref != client.repository_info().get('default_branch'):
        raise ReviewError('PR must be open and target the default branch')
    if type(pr.get('changed_files')) is not int or not 0 <= pr['changed_files'] <= MAX_CHANGED_FILES:
        raise ReviewError('PR changed-file count exceeds the safe review limit')
    files = client.pages(client.repo(f'/pulls/{number}/files'), max_items=MAX_CHANGED_FILES)
    if len(files) != pr['changed_files']:
        raise ReviewError('PR changed-file list is incomplete')
    for item in files:
        path = item.get('filename', '')
        previous = item.get('previous_filename', '')
        if not isinstance(path, str) or not path or not isinstance(previous, str):
            raise ReviewError('Invalid changed-file path')
        result.changed_paths.append(path)
        if path.startswith('data/papers/') or previous.startswith('data/papers/'):
            result.paper_paths.append(path)
            if not PAPER_PATH.fullmatch(path) or previous or item.get('status') not in ('added', 'modified'):
                result.invalid.append('Paper removals, renames or unsupported paper paths require manual review')
        else:
            result.mixed = True
    if len(set(result.changed_paths)) != len(files):
        raise ReviewError('Duplicate changed-file path')
    if not result.paper_paths or result.promotion or not inspect:
        return result
    result.contributor = original_contributor(client, pr)
    if not trusted_base_matches(root, result.base_sha):
        raise ReviewError('Trusted checkout is not the current PR base; rerun on the current default branch')
    if len(result.paper_paths) > max_papers:
        result.invalid.append('PR exceeds the configured automatic paper review limit')
    if result.invalid:
        return result
    base_catalog, taxonomy = load_catalog(root)
    result.taxonomy = taxonomy
    old = {paper['id']: paper for paper in base_catalog['papers']}
    replacement = dict(old)
    modified = [item for item in files if PAPER_PATH.fullmatch(item['filename']) and item['status'] == 'modified']
    if modified:
        # GitHub's PR diff is relative to its merge base. Never overwrite a
        # paper changed independently on the target branch after that base.
        suffix = f'/compare/{result.base_sha}...{result.head_sha}'
        try:
            comparison = client.get(client.repo(suffix), {'per_page':1})
        except GitHubRequestError as exc:
            if exc.status not in (403,404) or head_repo.casefold() == client.repository.casefold():
                raise
            try:
                comparison = client.get(client.repo(suffix, head_repo), {'per_page':1})
            except GitHubRequestError as fork_error:
                if fork_error.status not in (403,404) or (head.get('repo') or {}).get('private') is not False:
                    raise
                comparison = client.get_public(client.repo(suffix, head_repo), {'per_page':1})
        merge_base = (comparison.get('merge_base_commit') or {}).get('sha')
        if not isinstance(merge_base, str) or not SHA.fullmatch(merge_base):
            raise ReviewError('Cannot establish the PR merge base; update the branch from current main')
        if merge_base != result.base_sha:
            previous_entries = paper_tree(client, client.repository, merge_base)
            for item in modified:
                path = item['filename']
                previous = previous_entries.get(Path(path).name, {})
                source = root / path
                if not source.is_file() or source.is_symlink():
                    result.invalid.append(f'{path}: current base paper is missing or not an ordinary file')
                    continue
                content = source.read_bytes()
                current_blob = hashlib.sha1(f'blob {len(content)}\0'.encode()+content).hexdigest()
                if previous.get('type') != 'blob' or previous.get('mode') != '100644' or previous.get('sha') != current_blob:
                    result.invalid.append(f'{path}: the accepted paper changed after the PR merge base; update the proposal against current main')
            if result.invalid:
                return result
    # A repository-scoped installation token may not have access to the fork.
    # Try the exact Git object via the base repository, then public API reads of
    # a confirmed-public fork without forwarding the installation credential.
    git_repo, anonymous = head_repo, False
    try:
        entries = paper_tree(client, git_repo, result.head_sha)
    except GitHubRequestError as exc:
        if exc.status not in (403,404) or head_repo.casefold() == client.repository.casefold():
            raise
        git_repo = client.repository
        try:
            entries = paper_tree(client, git_repo, result.head_sha)
        except GitHubRequestError as base_error:
            if base_error.status not in (403,404) or (head.get('repo') or {}).get('private') is not False:
                raise
            git_repo, anonymous = head_repo, True
            entries = paper_tree(client, git_repo, result.head_sha, anonymous)
    for item in files:
        path = item['filename']
        match = PAPER_PATH.fullmatch(path)
        if not match:
            continue
        paper_id = match[1]
        base_record = old.get(paper_id)
        before = {k: v for k, v in base_record.items() if k != 'resource_status'} if base_record is not None else None
        try:
            if (item['status'] == 'added') != (before is None):
                raise ReviewError('This paper path conflicts with the current base revision')
            content = paper_blob(client, git_repo, entries.get(f'{paper_id}.yaml', {}), item.get('sha'), anonymous)
            after = bounded_yaml(content)
            if after.get('id') != paper_id:
                raise ReviewError('Paper ID must match the permanent filename')
            result.invalid.extend(f'{path}: {message}' for message in transition_errors(before, after))
            derived = {**after, 'resource_status':resource_status(after)}
            replacement[paper_id] = derived
            result.proposals.append({'paper_id':paper_id, 'path':path, 'before':before, 'after':after, 'content':content})
        except ReviewError as exc:
            result.invalid.append(f'{path}: {str(exc)[:500]}')
        except (TypeError, KeyError, AttributeError):
            result.invalid.append(f'{path}: invalid or inaccessible paper YAML, identity, or Git blob')
    if len(result.proposals) == len(result.paper_paths):
        errors = validate_catalog({**base_catalog, 'papers':list(replacement.values())}, taxonomy, allow_draft=True)
        # Error messages can contain untrusted values. The publisher escapes all text.
        result.invalid.extend(f'{e.file}: {e.field}: {e.message}'[:1000] for e in errors[:100])
        if not result.invalid:
            # Preview the strict catalog in memory. A valid partial draft can
            # still lack fields needed for approval and publication.
            prospective = dict(replacement)
            for proposal in result.proposals:
                paper = prospective[proposal['paper_id']]
                prospective[proposal['paper_id']] = {
                    **paper, 'verification': {**paper['verification'], 'status': 'verified'}
                }
            errors = validate_catalog({**base_catalog, 'papers': list(prospective.values())}, taxonomy)
            result.publication_errors.extend(f'{e.file}: {e.field}: {e.message}'[:1000] for e in errors[:100])
    if not _same_revision(client, result):
        raise ReviewError('PR changed while its source data was inspected')
    return result


def marker(state):
    encoded = base64.urlsafe_b64encode(json.dumps(state, separators=(',', ':'), ensure_ascii=True).encode()).decode().rstrip('=')
    return MARKER + encoded + ' -->\n'


def decode_marker(body):
    if not isinstance(body, str):
        return None
    match = MARKER_RE.match(body)
    if not match or len(match[1]) > 4096:
        return None
    try:
        payload = json.loads(base64.urlsafe_b64decode(match[1] + '=' * (-len(match[1]) % 4)))
        required = {'pr_number','head_sha','base_sha','state','blockers','mixed','reviewed_at','review_key','run_id','run_attempt'}
        if (not isinstance(payload, dict) or set(payload) != required
                or type(payload['pr_number']) is not int or not 0 < payload['pr_number'] < 2**31
                or not all(isinstance(payload[k], str) and SHA.fullmatch(payload[k]) for k in ('head_sha','base_sha'))
                or payload['state'] not in STATES or type(payload['blockers']) is not int or not 0 <= payload['blockers'] <= 10000
                or type(payload['mixed']) is not bool or not isinstance(payload['reviewed_at'], str)
                or len(payload['reviewed_at']) > 40 or not isinstance(payload['review_key'], str)
                or not re.fullmatch(r'[a-f0-9]{64}', payload['review_key'])
                or not isinstance(payload['run_id'], str) or not re.fullmatch(r'[0-9]{0,32}', payload['run_id'])
                or not isinstance(payload['run_attempt'], str) or not re.fullmatch(r'[1-9][0-9]{0,7}', payload['run_attempt'])):
            return None
        return payload
    except (ValueError, TypeError, KeyError, binascii.Error):
        return None


def review_comment(comments, number=None):
    """Recognize only the summary authored by GitHub Actions' authenticated bot."""
    candidates = [comment for comment in comments if (comment.get('user') or {}).get('login') == BOT_LOGIN
                  and (comment.get('user') or {}).get('id') == BOT_ID
                  and (comment.get('user') or {}).get('type') == 'Bot'
                  and type(comment.get('id')) is int and decode_marker(comment.get('body')) is not None]
    if number is not None:
        candidates = [comment for comment in candidates if decode_marker(comment['body'])['pr_number'] == number]
    return max(candidates, key=lambda comment: (comment.get('updated_at', ''), comment['id']), default=None)


def comment_proof(repository, comment, state):
    """Authenticate the actual displayed comment, not just its hidden metadata."""
    return {'repository':repository,'comment_id':comment['id'],'comment_updated_at':comment['updated_at'],
            'body_sha256':hashlib.sha256(comment['body'].encode('utf-8')).hexdigest(),'marker':state}
