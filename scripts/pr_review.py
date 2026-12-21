"""Run trusted research review and publish its bounded, non-approving summary.

The research job has only read permissions. The comment job uses this same
trusted code, normalizes the JSON artifact, and re-fetches live PR metadata.
"""

import argparse
import hashlib
import hmac
import html
import json
import os
import re
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from pr_context import (ROOT, BOT_ID, BOT_LOGIN, GitHub, ReviewError, SHA, REPO, authorize,
                        comment_proof, decode_marker, marker, review_comment, snapshot)
from research_review import CATEGORIES, ReviewSettings, review_papers, validate_review_result

MAX_ARTIFACT = 512 * 1024
MAX_COMMENT = 58_000
COOLDOWN_SECONDS = 90
MAX_RECENT_AUTOMATIC_RUNS = 12


@dataclass(frozen=True)
class Published:
    comment_id: int
    updated_at: str
    body_sha256: str


class Envelope(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    repository: str = Field(pattern=r'^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$')
    pr_number: int = Field(gt=0, lt=2**31)
    head_sha: str | None = Field(default=None, pattern=r'^[a-f0-9]{40}$')
    base_sha: str | None = Field(default=None, pattern=r'^[a-f0-9]{40}$')
    run_id: str = Field(max_length=32)
    state: Literal['skip','completed','incomplete','validation_failed']
    mixed: bool = False
    paper_ids: list[str] = Field(default_factory=list, max_length=20)
    messages: list[str] = Field(default_factory=list, max_length=100)
    research: dict | None = None
    generated_at: str = Field(max_length=40)


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def parse_envelope(value):
    envelope = Envelope.model_validate(value).model_dump()
    if not REPO.fullmatch(envelope['repository']):
        raise ReviewError('Invalid review artifact repository')
    if envelope['state'] == 'validation_failed' and envelope['research'] is not None:
        raise ReviewError('Validation failure cannot contain a completed research review')
    if envelope['state'] != 'skip' and (not envelope['head_sha'] or not envelope['base_sha']):
        raise ReviewError('Review artifact lacks a revision')
    if len(set(envelope['paper_ids'])) != len(envelope['paper_ids']) or any(
            not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', key) for key in envelope['paper_ids']):
        raise ReviewError('Review artifact has invalid paper identities')
    if any(len(text) > 1500 for text in envelope['messages']):
        raise ReviewError('Review artifact contains oversized messages')
    if envelope['research'] is not None:
        record = validate_review_result(envelope['research'])
        if any(record[key] != envelope[key] for key in ('pr_number','head_sha','base_sha')):
            raise ReviewError('Review artifact context mismatch')
        reported = {paper['paper_id'] for paper in record['papers']}
        if len(reported) != len(record['papers']) or not reported <= set(envelope['paper_ids']):
            raise ReviewError('Review artifact reports unexpected papers')
        if envelope['state'] == 'completed' and (reported != set(envelope['paper_ids']) or
                any(p['recommended_decision'] == 'Review incomplete' for p in record['papers'])):
            raise ReviewError('Completed review artifact lacks full review results')
        envelope['research'] = record
    elif envelope['state'] == 'completed':
        raise ReviewError('Completed review lacks research results')
    return envelope


def _force_allowed(client, snap, trigger, actor, force=False):
    if trigger in ('pull_request_target', 'automatic'):
        return not force
    if trigger == 'issue-draft' and not force and actor == BOT_LOGIN:
        # Issue-to-draft explicitly dispatches review because GITHUB_TOKEN PR
        # events are not a reliable way to start an ordinary workflow.
        pr = client.pull(snap.number)
        user = pr.get('user') or {}
        return (user.get('login') == BOT_LOGIN and user.get('id') == BOT_ID and user.get('type') == 'Bot'
                and snap.draft and snap.head_repo.casefold() == client.repository.casefold()
                and re.fullmatch(r'paper/issue-[1-9][0-9]*', snap.head_ref) is not None)
    if trigger in ('issue_comment', 'workflow_dispatch'):
        return authorize(client, actor)
    return False


def _envelope(client, number, snap=None, *, state, messages=(), research=None):
    return parse_envelope({'repository':client.repository,'pr_number':number,
        'head_sha':snap.head_sha if snap else None,'base_sha':snap.base_sha if snap else None,
        'mixed':snap.mixed if snap else False,
        'paper_ids':[p['paper_id'] for p in snap.proposals] if snap else [],
        'run_id':os.getenv('GITHUB_RUN_ID',''), 'state':state,
        'messages':[str(message)[:1500] for message in list(messages)[:100]],
        'research':research, 'generated_at':now()})


def _header(client, number):
    return snapshot(client, number, inspect=False)


def _cooldown_signature(payload, api_key):
    message=json.dumps(payload,sort_keys=True,separators=(',',':')).encode()
    return hmac.new(api_key.encode(),b'cwm-paper-review-cooldown\0'+message,hashlib.sha256).hexdigest()


def _cooldown(cache_dir, snap, force, api_key):
    """Best-effort paid-call spacing in the trusted per-PR cache."""
    if cache_dir is None:
        return False
    directory = Path(cache_dir)
    if directory.is_symlink():
        raise ReviewError('Review cache must not be a symbolic link')
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / 'last-attempt.json'
    current = datetime.now(timezone.utc)
    if path.is_file() and not path.is_symlink() and path.stat().st_size < 1024:
        try:
            record = json.loads(path.read_text())
            prior=record['payload']
            if (set(prior)=={'head_sha','time'} and SHA.fullmatch(prior['head_sha'])
                    and hmac.compare_digest(record['signature'],_cooldown_signature(prior,api_key))):
                elapsed = (current - datetime.fromisoformat(prior['time'])).total_seconds()
                if not force and 0 <= elapsed < COOLDOWN_SECONDS:
                    return True
        except (OSError, ValueError, TypeError, KeyError):
            pass
    with tempfile.NamedTemporaryFile(mode='w', dir=directory, delete=False, encoding='utf-8') as file:
        payload={'head_sha':snap.head_sha,'time':current.isoformat()}
        json.dump({'payload':payload,'signature':_cooldown_signature(payload,api_key)},file)
        temporary = Path(file.name)
    temporary.replace(path)
    return False


def _automatic_budget(client):
    """Conservative repository-wide paid-run guard using trusted workflow starts."""
    since = (datetime.now(timezone.utc)-timedelta(hours=1)).isoformat(timespec='seconds').replace('+00:00','Z')
    try:
        runs = client.get(client.repo('/actions/workflows/paper-review.yml/runs'),
                          {'created':'>='+since,'per_page':1})
        count = runs.get('total_count')
        return type(count) is int and 0 <= count <= MAX_RECENT_AUTOMATIC_RUNS
    except (ReviewError, AttributeError, TypeError):
        return False


def _defer_paid_review(client, number, snap, message):
    prior = client.latest_review_state(number)
    if (prior and prior['head_sha'] == snap.head_sha and prior['base_sha'] == snap.base_sha
            and prior['state'] in ('completed','incomplete','validation_failed')):
        return _envelope(client, number, state='skip', messages=[message])
    return _envelope(client, number, snap,state='incomplete',messages=[message])


def run_review(client, number, trigger, actor, *, force=False, cache_dir=None, settings=None, root=ROOT):
    settings = settings or ReviewSettings.from_env()
    try:
        header = _header(client, number)
    except ReviewError as exc:
        return _envelope(client, number, state='skip', messages=[str(exc)])
    if not header.paper_paths or header.promotion:
        return _envelope(client, number, state='skip', messages=['No submitted paper changes requiring research review.'])
    if not _force_allowed(client, header, trigger, actor, force):
        return _envelope(client, number, state='skip', messages=['Review request is not authorized.'])
    try:
        snap = snapshot(client, number, max_papers=20, root=root)
    except ReviewError as exc:
        return _envelope(client, number, header, state='incomplete', messages=[str(exc)])
    if snap.invalid:
        return _envelope(client, number, snap, state='validation_failed', messages=snap.invalid)
    if snap.publication_errors:
        return _envelope(client, number, snap, state='incomplete', messages=[
            'Draft validation passed. Complete the following publication requirements before requesting approval.',
            *snap.publication_errors,
        ])
    if len(snap.proposals) > settings.max_papers:
        return _envelope(client, number, snap, state='incomplete', messages=['Deterministic checks passed; the configured automatic research review paper limit was exceeded. Complete human review or adjust the review limit.'])
    if not snap.proposals:
        return _envelope(client, number, snap, state='incomplete', messages=['No safely accessible paper proposals.'])
    if settings.enabled and settings.api_key and settings.model and settings.base_url and not force:
        if not _automatic_budget(client):
            return _defer_paid_review(client,number,snap,'Automatic review budget reached or unavailable. An authorized maintainer can request review.')
        if _cooldown(cache_dir, snap, force, settings.api_key):
            return _defer_paid_review(client,number,snap,'Automatic review cooldown. An authorized maintainer can force a new review.')
    elif settings.enabled and settings.api_key and settings.model and settings.base_url:
        _cooldown(cache_dir,snap,True,settings.api_key)
    try:
        proposals = [{key:p[key] for key in ('paper_id','before','after')} for p in snap.proposals]
        research = validate_review_result(review_papers(proposals, context=snap.context, taxonomy=snap.taxonomy,
                                                         settings=settings, cache_dir=cache_dir, force=force))
    except Exception as exc:
        return _envelope(client, number, snap, state='incomplete',
                         messages=[f'Research review failed ({type(exc).__name__}). Complete a human review.'])
    state = 'incomplete' if (len(research['papers']) != len(snap.proposals) or
                             any(p['recommended_decision'] == 'Review incomplete' for p in research['papers'])) else 'completed'
    return _envelope(client, number, snap, state=state, research=research)


def safe_text(value, limit=800):
    """Display untrusted text literally. No Markdown links, mentions, tags or directives."""
    if not isinstance(value, str):
        value = json.dumps(value, ensure_ascii=False, sort_keys=True) if value is not None else ''
    # Flatten controls and visually preserve the text without triggering user mentions or issue references.
    value = ' '.join(value.replace('@', '＠').replace('#','＃').split())[:limit]
    value = ''.join(c for c in value if ord(c) >= 32 and ord(c) != 127 and c not in '\u202a\u202b\u202d\u202e\u2066\u2067\u2068\u2069')
    # Code spans make bracketed text, URLs and markdown delimiters inert; break literal backticks.
    return '`' + value.replace('`', 'ˋ').replace('|', '│').replace('<','‹').replace('>','›') + '`' if value else '—'


def _semantic_key(envelope):
    research = envelope.get('research')
    if research is not None:
        research = {**research, 'papers':[{k:v for k,v in p.items() if k not in ('cached','reviewed_at')} for p in research['papers']]}
        research.pop('reviewed_at', None)
        research.pop('generated_at', None)
    base = {k:v for k,v in envelope.items() if k not in ('run_id','generated_at','research')}
    base['research'] = research
    return hashlib.sha256(json.dumps(base, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _state(envelope):
    papers = (envelope.get('research') or {}).get('papers', [])
    blockers = sum(f['severity'] == 'BLOCKER' for p in papers for f in p['findings'])
    return {'pr_number':envelope['pr_number'], 'head_sha':envelope['head_sha'], 'base_sha':envelope['base_sha'],
            'state':envelope['state'], 'blockers':blockers, 'mixed':envelope['mixed'],
            'reviewed_at':envelope['generated_at'], 'review_key':_semantic_key(envelope), 'run_id':envelope['run_id'], 'run_attempt':os.getenv('GITHUB_RUN_ATTEMPT','1')}


def render_summary(envelope):
    state = _state(envelope)
    papers = (envelope.get('research') or {}).get('papers', [])
    decisions = {p['recommended_decision'] for p in papers}
    title = ('🔴 Validation failed' if state['state'] == 'validation_failed' else
             '🔴 Request changes' if state['blockers'] or 'Request changes' in decisions else
             '🟡 Review incomplete' if state['state'] == 'incomplete' else
             '🟡 Needs clarification' if 'Needs clarification' in decisions else '🟢 Ready for human review')
    blocks = [marker(state) + '## Automated Paper Review', title,
              f"Reviewed head: `{state['head_sha']}`\n\nReviewed base: `{state['base_sha']}`",
              f"Papers: {len(envelope['paper_ids'])} · Blocking findings: {state['blockers']}"]
    if state['mixed']:
        blocks.append('Mixed paper and engineering changes require manual handling. Automatic verification promotion is unavailable.')
    if envelope['messages']:
        rows = ['### Deterministic checks / review limitations']
        rows.extend('- ' + safe_text(message, 1200) for message in envelope['messages'][:20])
        if len(envelope['messages']) > 20:
            rows.append(f'- {len(envelope["messages"])-20} additional messages are recorded in the workflow result.')
        blocks.append('\n'.join(rows))
    if papers:
        # Prioritize blocking findings for the whole PR before any optional details.
        findings = [(p,f) for p in papers for f in p['findings'] if f['severity'] == 'BLOCKER']
        if findings:
            blocks.append('### Blocking issues')
            for paper, finding in findings[:25]:
                blocks.append(f"- **{safe_text(paper['paper_id'])} / {safe_text(finding['field_path'])}**: {safe_text(finding['problem'])}\n"
                              f"  - Source: {safe_text(finding['source_url'])} {safe_text(finding['source_location'])}\n"
                              f"  - Suggested correction: {safe_text(finding['suggested_correction'])}")
            if len(findings) > 25:
                blocks.append(f'{len(findings)-25} further blocking findings are recorded in the workflow result.')
        for severity, heading in (('WARNING', 'Questions and unresolved issues'), ('SUGGESTION', 'Optional improvements')):
            items = [(paper, finding) for paper in papers for finding in paper['findings'] if finding['severity'] == severity]
            if items:
                blocks.append('### ' + heading)
                for paper, finding in items[:12]:
                    blocks.append(f"- {safe_text(paper['paper_id'])} / {safe_text(finding['field_path'])}: {safe_text(finding['problem'])} · {safe_text(finding['suggested_correction'])}")
        statuses = {'Checked':'✅ Checked','Needs clarification':'⚠️ Needs clarification','Incorrect':'❌ Incorrect',
                    'Incomplete':'⚠️ Incomplete','Not applicable':'Not applicable','Unchanged':'Unchanged'}
        for paper in papers:
            lines = [f"<details>\n<summary>{html.escape(paper['paper_id'])} — {html.escape(paper['recommended_decision'])}</summary>\n",
                     '| Check | Result | Note |\n| --- | --- | --- |']
            for check in paper['review_scope']:
                lines.append(f"| {check['category']} | {statuses[check['status']]} | {safe_text(check['note'],400)} |")
            lines.append('\n**Sources inspected**')
            lines.extend(f"- {safe_text(source['url'])} · {safe_text(source['location'])}" for source in paper['sources_inspected'])
            if not paper['sources_inspected']:
                lines.append('No sources confirmed by this review.')
            if paper['coverage_limitations']:
                lines.append('\n**Review coverage limitations**')
                lines.extend('- ' + safe_text(item) for item in paper['coverage_limitations'])
            lines.append('')
            for finding in paper['findings'][:18]:
                lines.append(f"- **{finding['severity']}** {safe_text(finding['field_path'])}: {safe_text(finding['problem'])}\n"
                             f"  - Submitted: {safe_text(finding['submitted_value'], 500)}\n"
                             f"  - Evidence: {safe_text(finding['supporting_evidence'])} {safe_text(finding['source_url'])} {safe_text(finding['source_location'])}\n"
                             f"  - Correction: {safe_text(finding['suggested_correction'])}")
            if len(paper['findings']) > 18:
                lines.append('Additional findings are recorded in the workflow result.')
            lines.append('</details>')
            blocks.append('\n'.join(lines))
    footer = ('### Recommendation\nRead the sources and resolve blocking findings. Only an authorized human maintainer may '
              'approve the current revision. This automated comment is advisory. A changed head or base requires a new review.')
    # Bound output without cutting a Markdown element or the trusted marker.
    accepted = []
    size = len(footer.encode()) + 100
    for block in blocks:
        length = len(block.encode()) + 2
        if size + length > MAX_COMMENT:
            accepted.append('Additional review details are recorded in the workflow result.')
            break
        accepted.append(block)
        size += length
    return '\n\n'.join([*accepted, footer]) + '\n'


def _upsert(client, number, body, *, allow_same=False):
    desired = decode_marker(body)
    live = client.pull(number)
    if (live.get('state') != 'open' or live.get('head', {}).get('sha') != desired['head_sha']
            or live.get('base', {}).get('sha') != desired['base_sha']):
        return False
    previous = review_comment(client.comments(number), number)
    if previous:
        old = decode_marker(previous['body'])
        same_revision = all(old[key] == desired[key] for key in ('head_sha','base_sha'))
        if old['blockers'] > desired['blockers'] and desired['state'] != 'completed':
            # A timeout, disabled model, or pending refresh cannot establish that
            # a previously reported blocker was resolved. Preserve the gate even
            # across a changed revision until complete research or human override.
            desired['blockers'] = old['blockers']
            desired['review_key'] = hashlib.sha256((desired['review_key'] + ':carried:' + str(old['blockers'])).encode()).hexdigest()
            remaining = body.split(' -->\n',1)[1]
            remaining = re.sub(r'Blocking findings: \d+', f"Blocking findings: {desired['blockers']}", remaining, count=1)
            body = marker(desired) + remaining + ('\nPreviously identified blocking findings remain unresolved. '
                   'An incomplete or pending review cannot establish their resolution.\n')
        if same_revision and old['review_key'] == desired['review_key'] and old['state'] == desired['state']:
            try:
                age = datetime.now(timezone.utc) - datetime.fromisoformat(old['reviewed_at'].replace('Z','+00:00'))
                if timedelta(minutes=-1) <= age < timedelta(days=7):
                    return False
            except (ValueError, TypeError):
                pass
        if same_revision and desired['state'] == 'pending' and old['state'] != 'pending' and not allow_same:
            return False
    # Check again after the comment lookup. A newer revision will have its own
    # pending/final summary and cannot inherit this SHA-bound result.
    live = client.pull(number)
    if (live.get('state') != 'open' or live.get('head', {}).get('sha') != desired['head_sha']
            or live.get('base', {}).get('sha') != desired['base_sha']):
        return False
    if previous:
        written = client.patch(client.repo(f'/issues/comments/{previous["id"]}'), {'body':body})
    else:
        written = client.post(client.repo(f'/issues/{number}/comments'), {'body':body})
    # The publisher must attest exactly what it wrote, not a bot comment that
    # appeared before/after this run (even one with the same marker).
    if (not isinstance(written,dict) or written.get('body') != body
            or type(written.get('id')) is not int or not isinstance(written.get('updated_at'),str)
            or (previous and previous['id'] != written['id'])):
        raise ReviewError('GitHub comment write response does not match the rendered review')
    return Published(written['id'],written['updated_at'],hashlib.sha256(body.encode()).hexdigest())


def mark_pending(client, number, trigger, actor, force=False):
    try:
        header = _header(client, number)
    except ReviewError:
        return False
    if not header.paper_paths or header.promotion or not _force_allowed(client, header, trigger, actor, force):
        return False
    context = {'pr_number':number,'head_sha':header.head_sha,'base_sha':header.base_sha,'state':'pending',
               'blockers':0,'mixed':header.mixed,'reviewed_at':now(),'run_id':os.getenv('GITHUB_RUN_ID',''),'run_attempt':os.getenv('GITHUB_RUN_ATTEMPT','1'),
               'review_key':hashlib.sha256((header.head_sha+header.base_sha+'pending'+os.getenv('GITHUB_RUN_ID','')).encode()).hexdigest()}
    body = marker(context) + f"## Automated Paper Review\n\n⏳ Review pending for `{header.head_sha}`.\n\nPrevious results for a different revision are stale."
    return _upsert(client,number,body,allow_same=force)


def publish(client, number, value):
    envelope = parse_envelope(value)
    if envelope['repository'].casefold() != client.repository.casefold() or envelope['pr_number'] != number:
        raise ReviewError('Review artifact repository or PR mismatch')
    if os.getenv('GITHUB_RUN_ID') and envelope['run_id'] != os.getenv('GITHUB_RUN_ID'):
        raise ReviewError('Review artifact did not originate from this workflow run')
    if envelope['state'] == 'skip':
        return False
    live = _header(client, number)
    if (not live.paper_paths or live.promotion or live.head_sha != envelope['head_sha']
            or live.base_sha != envelope['base_sha'] or live.mixed != envelope['mixed']):
        return False
    current_ids = {Path(path).stem for path in live.paper_paths}
    if not set(envelope['paper_ids']) <= current_ids:
        raise ReviewError('Review artifact includes papers outside the live PR')
    return _upsert(client, number, render_summary(envelope))


def publish_failure(client, number):
    state = client.latest_review_state(number)
    run_id = os.getenv('GITHUB_RUN_ID','')
    if not run_id or not state or state['state'] != 'pending' or state['run_id'] != run_id:
        return False
    try:
        live = _header(client, number)
    except ReviewError:
        return False
    if live.head_sha != state['head_sha'] or live.base_sha != state['base_sha']:
        return False
    envelope = _envelope(client, number, live, state='incomplete',
                         messages=['The automatic review job failed or timed out. Request a new review or complete a human review.'])
    return publish(client, number, envelope)


def write_proof(client, number, path, written):
    if path is None or not isinstance(written,Published):
        return
    comment = review_comment(client.comments(number),number)
    if comment is None:
        return
    state = decode_marker(comment['body'])
    if (state['state'] == 'pending' or state['run_id'] != os.getenv('GITHUB_RUN_ID','')
            or state['run_attempt'] != os.getenv('GITHUB_RUN_ATTEMPT','1')):
        return
    live = client.pull(number)
    if live.get('state') != 'open' or live.get('head',{}).get('sha') != state['head_sha'] or live.get('base',{}).get('sha') != state['base_sha']:
        return
    proof = comment_proof(client.repository,comment,state)
    if (proof['comment_id'] != written.comment_id or proof['comment_updated_at'] != written.updated_at
            or proof['body_sha256'] != written.body_sha256):
        raise ReviewError('Review comment changed before publication proof was written')
    path.write_text(json.dumps(proof,ensure_ascii=True,sort_keys=True)+'\n',encoding='utf-8')


def read_artifact(path):
    path = Path(path)
    if not path.is_file() or path.is_symlink() or path.stat().st_size > MAX_ARTIFACT:
        raise ReviewError('Missing, unsafe or oversized review artifact')
    from workflow_bridge import unique_mapping
    return json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique_mapping)


def report_change(written):
    if output := os.getenv('GITHUB_OUTPUT'):
        with open(output, 'a', encoding='utf-8') as stream:
            stream.write(f"changed={'true' if written else 'false'}\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('review','mark-pending','publish','publish-failure'))
    parser.add_argument('--repository', required=True)
    parser.add_argument('--pr', required=True, type=int)
    parser.add_argument('--trigger', default='automatic')
    parser.add_argument('--actor', default='')
    parser.add_argument('--force', action='store_true')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--input', type=Path)
    parser.add_argument('--cache-dir', type=Path)
    parser.add_argument('--proof', type=Path)
    args = parser.parse_args()
    try:
        client = GitHub(args.repository, os.getenv('GITHUB_TOKEN'))
        if args.command == 'review':
            if not args.output:
                parser.error('--output is required for review')
            result = run_review(client,args.pr,args.trigger,args.actor,force=args.force,cache_dir=args.cache_dir)
            serialized = json.dumps(result,ensure_ascii=False,allow_nan=False)
            if len(serialized.encode()) > MAX_ARTIFACT:
                result = {**result,'research':None,'state':'incomplete','messages':['Review result exceeds the artifact limit. Complete a human review.']}
                serialized = json.dumps(parse_envelope(result),ensure_ascii=False)
            args.output.write_text(serialized+'\n',encoding='utf-8')
            print('Review status:', result['state'])
            if result['state'] == 'skip':
                # Even when no comment is appropriate (for example, an
                # oversized diff or a failed PR metadata lookup), surface the
                # bounded operational reason in the workflow log.
                print('Review skipped:', json.dumps(result['messages'], ensure_ascii=True).replace('::', '∷'))
        elif args.command == 'mark-pending':
            written = mark_pending(client,args.pr,args.trigger,args.actor,args.force)
            print('Pending summary updated:', bool(written))
            report_change(written)
        elif args.command == 'publish-failure':
            written=publish_failure(client,args.pr)
            print('Incomplete review summary updated:',bool(written))
            report_change(written)
            write_proof(client,args.pr,args.proof,written)
        else:
            if not args.input:
                parser.error('--input is required for publication')
            written=publish(client,args.pr,read_artifact(args.input))
            print('Review summary updated:',bool(written))
            report_change(written)
            write_proof(client,args.pr,args.proof,written)
    except (ReviewError, ValidationError, OSError, ValueError) as exc:
        # Do not copy API responses, model exceptions or untrusted content into workflow logs.
        print(f'Paper review failed ({type(exc).__name__}). Check the trusted workflow configuration.',file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
