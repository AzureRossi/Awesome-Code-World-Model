import json
import urllib.error
from datetime import date
from unittest.mock import Mock

import pytest

from catalog import ROOT
import discover
import audit


@pytest.fixture
def atom():
    return discover.parse_atom((ROOT/'tests/fixtures/arxiv.xml').read_bytes())


def test_atom_versions_and_entities(atom):
    rows,total=atom
    assert rows[0]['arxiv']=='2608.25927'
    assert '&' in rows[1]['title']
    assert total==2
    with pytest.raises(ValueError):
        discover.parse_atom(b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://arxiv.org/api/errors#bad_query</id></entry></feed>')


def test_candidate_deduplication(atom,catalog_data):
    rows,_=atom
    curated=catalog_data[0]['papers']
    a,counts=discover.merge_candidates([],rows,curated,'2026-10-21')
    assert counts['already_curated']==1 and len(a)==1
    b,counts=discover.merge_candidates(a,rows,curated,'2026-10-22')
    assert a==b and counts['new']==0
    a[0].update(status='rejected',decision_reason='fixture')
    new={**rows[1],'title':'Changed title','updated':'2026-10-23'}
    b,counts=discover.merge_candidates(a,[new],curated,'2026-10-23')
    assert b[0]['status']=='rejected' and b[0]['decision_reason']=='fixture'
    assert b[0]['discovered_at']=='2026-10-21' and counts['updated']==1
    alias={**rows[1],'source_type':'github','arxiv':None,'id':'project-test',
           'url':'https://example.org/project','title':'Fixture Only Executable Worlds & Physical Reasoning'}
    b,_=discover.merge_candidates([],[rows[1],alias],[],'2026-10-21')
    assert len(b)==1 and b[0]['arxiv']=='2610.99999'
    assert alias['url'] in b[0]['related_urls']


def test_transient_http_retry():
    response=Mock()
    response.__enter__=Mock(return_value=response)
    response.__exit__=Mock()
    response.read.return_value=b'ok'
    error=urllib.error.HTTPError('https://example.org',429,'Rate limit',{},None)
    opener=Mock(side_effect=[error,response])
    assert discover.fetch('https://example.org',opener=opener,sleep=Mock())==b'ok'
    assert opener.call_count==2


def test_pagination(atom,monkeypatch):
    rows,total=atom
    monkeypatch.setattr(discover,'fetch',lambda url:url)
    results=iter([([rows[0]],total),([rows[1]],total)])
    monkeypatch.setattr(discover,'parse_atom',lambda url:next(results))
    monkeypatch.setattr(discover.time,'sleep',lambda _:None)
    assert discover.arxiv_pages('query',1)==(rows,total)


def test_fixture_cli(monkeypatch,capsys):
    monkeypatch.setattr('sys.argv',['discover.py','--fixture',str(ROOT/'tests/fixtures/arxiv.xml')])
    monkeypatch.setattr(discover,'fetch',Mock(side_effect=AssertionError('offline')))
    assert discover.main()==0
    report=json.loads(capsys.readouterr().out)
    assert report['status']=='ok' and report['counts']['already_curated']==1


def test_audit_reports_links_and_overdue_code(monkeypatch,catalog_data):
    papers=catalog_data[0]['papers']
    paper=next(p for p in papers if not any(r['kind']=='code' for r in p['resources']))
    monkeypatch.setattr(audit,'check_url',lambda url:404)
    report=audit.audit([paper],today=date(2027,3,1),workers=2)
    assert {r['status'] for r in report['links']}=={404}
    assert report['overdue_code'][0]['id']==paper['id']
    assert '404' in audit.markdown(report)
