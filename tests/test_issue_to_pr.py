import copy
from unittest.mock import Mock

import pytest
import yaml
from pydantic_ai.models.test import TestModel
from pydantic import ValidationError

from catalog import ROOT, validate_catalog
import issue_to_pr as issue
from llm import get_model


@pytest.fixture
def submission(monkeypatch):
    monkeypatch.setattr(issue,'fetch',Mock(return_value=(ROOT/'tests/fixtures/arxiv.xml').read_bytes()))
    return {'number':42,'title':'A paper','body':'### Primary source URL / arXiv ID\n\nhttps://arxiv.org/pdf/2610.99999v2.pdf#page=1\n\n### Code URL\n\nhttps://example.com/code\n\n### Main contribution types\n\nMethod'}


def test_no_api_key_is_draft(submission, monkeypatch):
    monkeypatch.delenv('LLM_API_KEY',raising=False)
    assert get_model() is None
    paper,notes=issue.make_draft(submission,model=get_model())
    assert paper['verification']['status']=='draft'
    assert paper['arxiv']=='2610.99999'
    assert paper['category']=='TODO'
    assert any(r['kind']=='code' for r in paper['resources'])
    assert 'Closes #42' in notes and 'TODO' in notes
    assert 'Main contribution types: Method' in notes


def test_duplicate_stops_before_network(submission, monkeypatch):
    submission['body']=submission['body'].replace('2610.99999v2','2608.25927v1')
    with pytest.raises(ValueError,match='already curated'):
        issue.make_draft(submission)
    issue.fetch.assert_not_called()


def test_fact_check_testmodel(submission, catalog_data, monkeypatch):
    c,t=copy.deepcopy(catalog_data)
    sample=c['papers'][0]
    result={k:sample[k] for k in ('category','cross_categories','scope','dimensions','collections','benchmark_paper','dataset_paper','benchmarks','summary')}
    result.update(evidence=['Source excerpt'],uncertainties=['Confirm scope'])
    fetch=Mock(return_value='page text')
    search=Mock(return_value='[]')
    def fetch_url(url: str) -> str:
        return fetch(url)
    def search_github(query: str) -> str:
        return search(query)
    monkeypatch.setattr(issue,'fetch_url',fetch_url)
    monkeypatch.setattr(issue,'search_github',search_github)
    model=TestModel(call_tools='all',custom_output_args=result)
    paper,notes=issue.make_draft(submission,model=model)
    assert fetch.call_count==search.call_count==1
    assert paper['title']!='A paper' and paper['arxiv']=='2610.99999'
    assert paper['verification']['status']=='draft' and 'Confirm scope' in notes
    # A draft with a complete proposal must fail only the publication gate.
    paper['track']=next(x['track'] for x in t['categories'] if x['id']==paper['category'])
    paper['resource_status']={'status':'available','evidence':['https://example.com/code']}
    c['papers'].append(paper)
    assert {e.code for e in validate_catalog(c,t)}=={'draft'}
    assert not validate_catalog(c,t,allow_draft=True)


def test_invalid_fact_check_output():
    with pytest.raises(ValidationError):
        issue.PaperFactCheckResult.model_validate({'category':'g_scene'})


@pytest.mark.parametrize('url',['file:///etc/passwd','http://127.0.0.1','http://[::1]','http://169.254.169.254'])
def test_fetch_blocks_nonpublic_urls(url):
    assert 'Fetch failed' in issue.fetch_url(url)


def test_v2_form_requires_only_a_source_and_preserves_context(submission):
    form = yaml.safe_load((ROOT/'.github/ISSUE_TEMPLATE/paper.yml').read_text())
    assert [field['id'] for field in form['body'] if field.get('validations', {}).get('required')] == ['source']
    submission['body'] = '''### Primary source URL / arXiv ID

2610.99999

### TL;DR

Proposed method summary.

### Official resources

Code: https://example.org/code
Data: https://example.org/data
Project: http://example.org/unsafe

### Corrections or classification notes

Authored by contributor.
### Some nested heading
`text`

### Experiment table or section

Table 2
'''
    paper, notes = issue.make_draft(submission)
    assert paper['verification']['status'] == 'draft'
    assert paper['summary'] == 'TODO'
    assert {r['kind'] for r in paper['resources']} == {'paper', 'code', 'data'}
    assert all('github.com/' in r['provenance'] for r in paper['resources'] if r['kind'] != 'paper')
    assert submission['body'] in notes
    assert 'Table 2' in notes and 'Proposed method summary' in notes and 'safe HTTPS' in notes


def test_manual_queue_on_non_arxiv_and_metadata_failure(submission, monkeypatch):
    original = submission['body']
    submission['body'] = original.replace('https://arxiv.org/pdf/2610.99999v2.pdf#page=1', 'https://publisher.example/paper')
    paper, notes = issue.make_draft(submission)
    assert paper is None and 'Manual review' in notes and 'publisher.example' in notes
    assert 'Closes #' not in notes
    issue.fetch.assert_not_called()
    submission['body'] = original
    monkeypatch.setattr(issue, 'fetch', Mock(side_effect=TimeoutError()))
    paper, notes = issue.make_draft(submission)
    assert paper is None and 'Retry primary arXiv metadata' in notes


def test_existing_id_with_proposed_correction_goes_to_manual_review(submission):
    submission['body'] = submission['body'].replace('2610.99999v2', '2608.25927v1')
    submission['body'] += '\n\n### Corrections or classification notes\n\nReview code ownership.'
    paper, notes = issue.make_draft(submission)
    assert paper is None and 'existing record code-world-model' in notes
    assert 'Review code ownership' in notes
    issue.fetch.assert_not_called()


def test_title_match_is_a_review_candidate(submission, catalog_data, monkeypatch):
    rows, total = issue.parse_atom((ROOT/'tests/fixtures/arxiv.xml').read_bytes())
    existing = catalog_data[0]['papers'][0]
    next(row for row in rows if row['arxiv'] == '2610.99999')['title'] = existing['title'].upper()
    monkeypatch.setattr(issue, 'parse_atom', Mock(return_value=(rows, total)))
    paper, notes = issue.make_draft(submission)
    assert paper['arxiv'] == '2610.99999' and 'possible duplicate ' + existing['id'] in notes


def test_model_failure_keeps_known_bibliography_without_exposing_error(submission, monkeypatch):
    monkeypatch.setattr(issue, 'fact_check', Mock(side_effect=RuntimeError('secret=do-not-print')))
    paper, notes = issue.make_draft(submission, model='fake')
    assert paper['verification']['status'] == 'draft' and paper['category'] == 'TODO'
    assert 'Automated fact check failed' in notes
    assert 'secret=do-not-print' not in notes


@pytest.mark.parametrize('valid', [True, False])
def test_technical_proposals_validate_without_changing_core_identity(submission, catalog_data, monkeypatch, valid):
    sample = catalog_data[0]['papers'][0]
    result = {k: sample[k] for k in ('category','cross_categories','scope','dimensions','collections',
                                    'benchmark_paper','dataset_paper','benchmarks','summary')}
    evidence = {'source': 'https://arxiv.org/html/2610.99999v2', 'location': 'Section 3', 'checked': '2026-10-01'}
    result.update(evidence=['Source excerpt'], uncertainties=['Confirm scope'], technical={
        'models': [{'id': 'renderer', 'role': 'renderer', 'evidence': evidence}],
        'conditioning': [{'target': 'renderer' if valid else 'missing', 'signal': 'depth', 'role': 'input',
                          'stages': ['inference'], 'evidence': evidence}],
        'module_coverage': {'conditioning': {'status': 'reviewed', 'scope': ['full_text'], 'evidence': evidence}},
        'verification': {'status': 'verified'},
    })
    monkeypatch.setattr(issue, 'fact_check', Mock(return_value=issue.PaperFactCheckResult.model_validate(result)))
    paper, notes = issue.make_draft(submission, model='fake')
    assert paper['verification']['status'] == 'draft' and paper['category'] == sample['category']
    assert 'unsupported technical keys: verification' in notes
    if valid:
        assert paper['conditioning'][0]['signal'] == 'depth'
        assert paper['module_coverage']['conditioning']['status'] == 'partial'
    else:
        assert 'conditioning' not in paper
        assert 'technical-module proposal' in notes and 'missing' in notes
