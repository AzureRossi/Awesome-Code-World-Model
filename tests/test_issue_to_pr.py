import copy
from unittest.mock import Mock

import pytest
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
