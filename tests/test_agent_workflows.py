"""Offline checks for contributor, reviewer and reader entry points."""

import copy
import json
import re
import subprocess
import sys

import yaml

from catalog import ROOT, validate_catalog
from issue_to_pr import INTAKE_FIELDS, parse_issue, review_notes
from review_papers import changes, checklist, revision_context


def test_issue_entry_points_and_unverified_context():
    for template in ('paper.yml', 'quick.yml'):
        fields = yaml.safe_load((ROOT / '.github/ISSUE_TEMPLATE' / template).read_text())['body']
        assert [f['id'] for f in fields if f.get('validations', {}).get('required')] == ['source']
        labels = [f['attributes']['label'] for f in fields]
        assert labels[0] == 'Primary source URL / arXiv ID'
        assert (len(labels) == 1) == (template == 'quick.yml')
        issue = {'number': 42, 'body': '\r\n'.join(f'### {label}\r\n\r\n{label} value' for label in labels)}
        form = parse_issue(issue['body'])
        assert form == {label: label + ' value' for label in labels}
        notes = review_notes(issue, form, [], [], draft=True)
        assert 'Independent review' in notes
        assert ('author_statement' in notes) == (template == 'paper.yml')


def test_attribution_is_separate_from_paper_facts(catalog_data):
    catalog, taxonomy = catalog_data
    paper = copy.deepcopy(catalog['papers'][0])
    assert 'author_statements' in INTAKE_FIELDS
    paper['author_statements'] = [{
        'kind': 'author_statement', 'speaker': 'Example author', 'claim': 'A release is planned.',
        'scope': 'Training', 'evidence': {'source': 'https://example.org/issue/1',
                                         'location': 'Comment 1', 'checked': '2026-12-19'}}]
    one = {'papers': [paper]}
    rules = taxonomy
    assert not validate_catalog(one, rules)
    statement = paper['author_statements'][0]
    del statement['evidence']
    assert any('author_statements' in e.field for e in validate_catalog(one, rules))


def test_review_diff_includes_untracked_and_omits_untrusted_text(tmp_path, monkeypatch):
    import review_papers
    monkeypatch.setattr(review_papers, 'ROOT', tmp_path)
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=tmp_path, text=True).strip()
    git('init', '-q')
    papers = tmp_path / 'data/papers'
    papers.mkdir(parents=True)
    previous = papers / 'old.yaml'
    previous.write_text('verification: {status: verified}\n')
    git('add', '.')
    git('-c', 'user.name=Test', '-c', 'user.email=test@example.org', '-c', 'commit.gpgsign=false',
        'commit', '--quiet', '-m', 'fixture')
    base = git('rev-parse', 'HEAD')
    previous.write_text('verification: {status: verified}\ndatasets: []\n')
    (papers / 'new.yaml').write_text('verification: {status: draft}\nsummary: "untrusted content"\n')
    (tmp_path / 'untrusted note.txt').write_text('additional change')
    result = '\n'.join(checklist(changes(base), revision_context(base, base)))
    assert 'Draft.' in result and 'Correction.' in result and 'subset access' in result
    assert 'untrusted content' not in result
    assert f'Base revision: `{base}`' in result and f'Proposed PR head: `{base}`' in result
    assert 'working tree contains changes' in result
    assert 'Paper YAML paths changed: 2. Other paths changed: 1.' in result
    assert 'untrusted note.txt' not in result


def test_curation_review_reports_member_and_reason_changes(tmp_path, monkeypatch):
    import review_papers
    monkeypatch.setattr(review_papers, 'ROOT', tmp_path)
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=tmp_path, text=True).strip()
    git('init', '-q')
    path = tmp_path / 'data/taxonomy/datasets.yaml'
    path.parent.mkdir(parents=True)
    node = {'id': 'paired-data', 'title': 'Paired data', 'question': 'What is paired?',
            'boundary': 'Training examples', 'direction': 'generation',
            'members': [{'paper': 'work', 'dataset': 'first', 'reason': 'An existing reason.'}]}
    tree = {'id': 'datasets', 'title': 'Datasets', 'nodes': [node]}
    path.write_text(yaml.safe_dump(tree))
    git('add', '.')
    git('-c', 'user.name=Test', '-c', 'user.email=test@example.org', '-c', 'commit.gpgsign=false',
        'commit', '--quiet', '-m', 'fixture')
    base = git('rev-parse', 'HEAD')
    node['members'][0]['reason'] = 'Updated rationale'
    node['members'].append({'paper': 'work', 'dataset': 'second', 'reason': 'Example @reader'})
    path.write_text(yaml.safe_dump(tree))
    output = '\n'.join(review_papers.curation_checklist(base))
    assert '1 → 2 direct members' in output
    assert 'Reason changed' in output and 'Updated rationale' in output and 'dataset:first' in output
    assert 'Added' in output and 'dataset:second' in output and '@reader' not in output


def test_draft_and_strict_checks_are_separated():
    workflow = yaml.load((ROOT / '.github/workflows/check.yml').read_text(), Loader=yaml.BaseLoader)
    assert 'ready_for_review' in workflow['on']['pull_request']['types']
    assert workflow['permissions'] == {'contents': 'read'}
    steps = workflow['jobs']['validate']['steps']
    runs = {step['run']: step.get('if', '') for step in steps if 'run' in step}
    assert runs['python scripts/build.py --check-data --allow-draft'] == "github.event_name == 'pull_request'"
    for command in ('python scripts/build.py --check-data', 'python scripts/build.py --out dist'):
        assert '!github.event.pull_request.draft' in runs[command]
    assert '--allow-draft' not in (ROOT / '.github/workflows/publish.yml').read_text()


def test_issue_generation_and_publication_have_separate_permissions():
    workflow = yaml.load((ROOT / '.github/workflows/issue-to-pr.yml').read_text(), Loader=yaml.BaseLoader)
    assert workflow['permissions'] == {}
    assert workflow['concurrency']['cancel-in-progress'] == 'false'
    generate, publish = workflow['jobs']['generate'], workflow['jobs']['publish']
    assert all(value == 'read' for value in generate['permissions'].values())
    assert publish['permissions']['contents'] == 'write'
    assert publish['permissions']['pull-requests'] == 'write'
    steps = {step.get('id'): step for step in generate['steps'] if step.get('id')}
    generation = steps['generate']
    assert generation['if'] == "steps.preflight.outputs.create == 'true'"
    assert 'GITHUB_TOKEN' not in generation['env']
    assert 'ISSUE_JSON' not in generation['env'] and '--artifact-dir' in generation['run']
    assert all('LLM_API_KEY' not in step.get('env', {}) for step in publish['steps'])
    scripts = '\n'.join(step.get('run', '') for step in publish['steps'])
    assert '--validate-artifact' in scripts and 'workflow_bridge.py issue-preflight' in scripts
    assert '--force-with-lease="refs/heads/$branch:"' in scripts and 'paper-review.yml' in scripts
    for job in (generate, publish):
        checkout = next(step for step in job['steps'] if step.get('uses', '').startswith('actions/checkout@'))
        assert checkout['with'] == {'ref': '${{ github.sha }}', 'persist-credentials': 'false'}


def read_workflow(name):
    return yaml.load((ROOT/'.github/workflows'/name).read_text(), Loader=yaml.BaseLoader)


def test_review_research_permissions_and_trusted_comment_publication():
    workflow = read_workflow('paper-review.yml')
    assert workflow['permissions'] == {} and workflow['concurrency']['cancel-in-progress'] == 'false'
    assert set(workflow['on']) == {'pull_request_target', 'issue_comment', 'workflow_dispatch'}
    assert {'opened', 'synchronize', 'reopened', 'ready_for_review'} <= set(workflow['on']['pull_request_target']['types'])
    jobs = workflow['jobs']
    assert all(value == 'read' for value in jobs['research']['permissions'].values())
    assert jobs['publish']['permissions']['pull-requests'] == 'write'
    assert jobs['publish']['permissions']['contents'] == 'read'
    for name, job in jobs.items():
        if name != 'research':
            assert all('REVIEW_LLM_API_KEY' not in step.get('env', {}) for step in job['steps'])
        checkout = next(step for step in job['steps'] if step.get('uses', '').startswith('actions/checkout@'))
        assert checkout['with']['ref'] == '${{ github.sha }}'
        assert checkout['with']['persist-credentials'] == 'false'
    publisher = '\n'.join(step.get('run', '') for step in jobs['publish']['steps'])
    assert 'publish-failure' in publisher and '--proof' in publisher


def test_approval_relay_has_no_secrets_and_trusted_promotion_revalidates():
    relay = read_workflow('paper-approval-relay.yml')
    assert relay['permissions'] == {} and set(relay['on']) == {'pull_request_review'}
    assert all(not step.get('uses', '').startswith('actions/checkout@') for step in relay['jobs']['relay']['steps'])
    promotion = read_workflow('paper-promotion.yml')
    assert set(promotion['on']) == {'workflow_run', 'workflow_dispatch'}
    assert promotion['permissions'] == {}
    locator, promote = promotion['jobs']['locate'], promotion['jobs']['promote']
    assert all(value == 'read' for value in locator['permissions'].values())
    assert all(not step.get('uses', '').startswith('actions/download-artifact@') for step in locator['steps'])
    checkout = next(step for step in promote['steps'] if step.get('uses', '').startswith('actions/checkout@'))
    assert checkout['with']['ref'] == '${{ needs.locate.outputs.base_sha }}'
    assert promote['permissions']['contents'] == 'write'
    assert all('LLM_API_KEY' not in str(step.get('env', {})) for step in promote['steps'])
    runs = '\n'.join(step.get('run', '') for step in promote['steps'])
    assert 'promote_papers.py promote' in runs and 'workflow run check.yml' in runs
    strict = read_workflow('check.yml')
    assert strict['on']['workflow_dispatch']['inputs']['promotion_pr']['required'] == 'true'
    proof = strict['jobs']['verify-promotion']
    assert all(value == 'read' for value in proof['permissions'].values())
    assert strict['jobs']['validate']['needs'] == 'verify-promotion'
    assert '--check-transitions' in '\n'.join(step.get('run', '') for step in strict['jobs']['validate']['steps'])


def test_reconciliation_runs_when_current_review_summary_is_replaced():
    workflow = read_workflow('paper-review.yml')
    pending = workflow['jobs']['reconcile']
    published = workflow['jobs']['reconcile-summary']
    assert pending['needs'] == 'pending' and "needs.pending.outputs.changed == 'true'" in pending['if']
    assert published['needs'] == 'publish' and "needs.publish.outputs.changed == 'true'" in published['if']
    for job in (pending, published):
        assert 'paper-promotion-' in job['concurrency']['group']
        assert job['permissions']['contents'] == 'read'
        assert all('REVIEW_LLM_API_KEY' not in step.get('env', {}) for step in job['steps'])


def test_workflow_actions_are_pinned_in_sensitive_workflows():
    for name in ('check.yml', 'issue-to-pr.yml', 'paper-review.yml', 'paper-approval-relay.yml', 'paper-promotion.yml', 'publish.yml'):
        for job in read_workflow(name)['jobs'].values():
            for step in job['steps']:
                if 'uses' in step:
                    assert re.fullmatch(r'[^@]+@[a-f0-9]{40}', step['uses']), (name, step['uses'])


def test_protected_main_docs_sync_failure_does_not_block_site_deployment():
    workflow = read_workflow('publish.yml')
    steps = workflow['jobs']['build']['steps']
    sync = next(step for step in steps if step.get('id') == 'docs-sync')
    assert 'if git push; then' in sync['run'] and 'pending=true' in sync['run']
    assert 'git add README.md docs/benchmarks.md' in sync['run']
    fallback = next(step for step in steps if step.get('name') == 'Retain generated docs for a protected-main sync PR')
    assert fallback['continue-on-error'] == 'true' and fallback['if'] == "steps.docs-sync.outputs.pending == 'true'"
    assert fallback['with']['path'].splitlines() == ['README.md', 'docs/benchmarks.md']
    assert workflow['jobs']['deploy']['needs'] == 'build'


def test_query_source_matches_snapshot_without_build(built_site):
    command = [sys.executable, '-B', 'scripts/build.py', '--query-input']
    data = subprocess.check_output(command, cwd=ROOT)
    args = ['node', 'scripts/query.cjs', 'scope:core code:yes', '--ids']
    expected = json.loads(subprocess.check_output(args, cwd=ROOT))
    assert expected['count'] > 0
    assert json.loads(subprocess.check_output([*args, '--stdin'], input=data, cwd=ROOT)) == expected
    for name in ('readme.html', 'llms.txt'):
        content = (built_site / name).read_text()
        for target in ('quick.yml', 'paper.yml', 'add-paper/SKILL.md', 'review-paper/SKILL.md', 'query-papers/SKILL.md'):
            assert target in content


def test_quick_submission_requires_human_review(monkeypatch):
    import issue_to_pr
    from catalog import load_catalog
    monkeypatch.setattr(issue_to_pr, 'fetch', lambda url: (ROOT / 'tests/fixtures/arxiv.xml').read_bytes())
    draft, notes = issue_to_pr.make_draft({'number': 17, 'body': '### Primary source URL / arXiv ID\r\n\r\n2610.99999'})
    assert draft['verification']['status'] == 'draft'
    assert 'Independent review' in notes
    _, taxonomy = load_catalog()
    assert not issue_to_pr.proposal_errors(draft, taxonomy)
    errors = validate_catalog({'papers': [draft]}, taxonomy)
    assert any(error.code == 'draft' for error in errors)


def test_structured_submission_cannot_approve_itself(monkeypatch):
    import issue_to_pr
    monkeypatch.setattr(issue_to_pr, 'fetch', lambda url: (ROOT / 'tests/fixtures/arxiv.xml').read_bytes())
    def propose(*args):
        return issue_to_pr.PaperFactCheckResult(
            facts={'author_statements': [{'claim': 'Unsupported'}], 'verification': {'status': 'verified'}},
            evidence=['Example source'])
    monkeypatch.setattr(issue_to_pr, 'fact_check', propose)
    draft, notes = issue_to_pr.make_draft({
        'number': 18, 'body': '### Primary source URL / arXiv ID\n2610.99999\n### Author statements\nPending access'
    }, model='fake')
    assert draft['verification']['status'] == 'draft' and 'author_statements' not in draft
    assert 'Pending access' in notes and 'protected proposal keys' in notes
