import copy
import json
import urllib.error
from datetime import date
from unittest.mock import Mock

import pytest

from catalog import ROOT, ValidationError
import discover
import audit


@pytest.fixture
def atom():
    return discover.parse_atom((ROOT/'tests/fixtures/arxiv.xml').read_bytes())


def test_atom_versions_and_entities(atom):
    rows,total=atom
    assert rows[0]['publications'][0]['arxiv']=='2608.25927'
    assert rows[0]['publications'][0]['version']=='v2'
    assert rows[1]['publications'][0]['version']=='v3'
    assert '&' in rows[1]['title']
    assert total==2
    from xml.etree import ElementTree as ET
    feed = ET.fromstring((ROOT/'tests/fixtures/arxiv.xml').read_bytes())
    assert rows[0]['abstract'] == feed.find('a:entry/a:summary', discover.NS).text
    summary = feed.find('a:entry/a:summary', discover.NS)
    summary.text = ' First paragraph.\n\nSecond paragraph with  intentional spacing. '
    assert discover.parse_atom(ET.tostring(feed))[0][0]['abstract'] == summary.text
    entry = feed.find('a:entry', discover.NS)
    entry.remove(entry.find('a:updated', discover.NS))
    assert 'updated' not in discover.parse_atom(ET.tostring(feed))[0][0]['publications'][0]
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
    new={**rows[1],'title':'Changed title','publications':[{**rows[1]['publications'][0], 'updated':'2026-10-23'}]}
    b,counts=discover.merge_candidates(a,[new],curated,'2026-10-23')
    assert b[0]['status']=='rejected' and b[0]['decision_reason']=='fixture'
    assert b[0]['discovered_at']=='2026-10-21' and counts['updated']==1
    alias={**rows[1],'source_type':'github','id':'project-test',
           'url':'https://example.org/project','title':'Fixture Only Executable Worlds & Physical Reasoning'}
    alias.pop('publications')
    b,_=discover.merge_candidates([],[rows[1],alias],[],'2026-10-21')
    assert len(b)==2
    project = next(item for item in b if item['id'] == alias['id'])
    assert rows[1]['id'] in project['possible_matches']
    assert 'publications' not in project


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
    paper=next(p for p in papers if p.get('resources_checked') and
               not any(r['kind']=='code' for r in p.get('resources',[])))
    monkeypatch.setattr(audit,'check_url',lambda url:404)
    report=audit.audit([paper],today=date(2027,3,1),workers=2)
    assert {r['status'] for r in report['links']}=={404}
    assert report['overdue_code'][0]['id']==paper['id']
    assert '404' in audit.markdown(report)
    unchecked = {key: value for key, value in paper.items() if key != 'resources_checked'}
    report = audit.audit([unchecked], today=date(2027,3,1), workers=2)
    assert not report['overdue_code']
    assert report['unchecked_code'][0]['id'] == paper['id']


def test_discovery_keeps_identity_aliases_and_conflicts_for_review(atom, catalog_data):
    rows,_ = atom
    entry = {**rows[1], 'identifiers':{'doi':['10.1234/anchor'],'openreview':['AbCd']}}
    entry.pop('publications')
    existing,_ = discover.merge_candidates([], [entry], [], '2026-10-21')
    update = {**entry, 'publications':[{'type':'preprint','arxiv':'2601.99999'}], 'identifiers':{'doi':['10.1234/anchor']}}
    merged,counts = discover.merge_candidates(existing,[update],[],'2026-10-22')
    assert counts['updated']==1
    from identifiers import paper_keys
    assert set(paper_keys(merged[0])) == {'doi:10.1234/anchor','openreview:AbCd','arxiv:2601.99999'}
    curated = catalog_data[0]['papers']
    conflict = {**entry, 'publications':[{'type':'preprint','arxiv':'2608.25927','updated':'2026-10-23'}],'title':'Different title'}
    reviewed,_ = discover.merge_candidates(merged,[conflict],curated,'2026-10-23')
    assert len(reviewed)==1
    assert reviewed[0]['title'] == entry['title']
    assert 'arxiv:2608.25927' in reviewed[0]['review_identifiers']
    assert 'code-world-model' in reviewed[0]['possible_matches']
    assert 'arxiv:2608.25927' not in paper_keys(reviewed[0])


def test_repository_timestamp_updates_candidate_without_resetting_review():
    repo = {'id':'project-fixture','source_type':'github','url':'https://example.org/project',
            'title':'Fixture Project','abstract':'Original description','repository_updated':'2026-01-01'}
    rows,_ = discover.merge_candidates([], [repo], [], '2026-01-01')
    rows[0].update(status='rejected', decision_reason='Outside scope')
    updated,counts = discover.merge_candidates(rows, [{**repo,'repository_updated':'2026-01-02'}], [], '2026-01-02')
    assert counts['updated']==1
    assert updated[0]['repository_updated']=='2026-01-02'
    assert updated[0]['status']=='rejected' and updated[0]['decision_reason']=='Outside scope'


def test_same_day_arxiv_versions_keep_latest_bibliography(atom):
    rows, _ = atom
    old = rows[1]
    pending, _ = discover.merge_candidates([], [old], [], '2026-10-21')
    latest = {**old, 'authors':['Corrected author'], 'publications':[
        {**old['publications'][0], 'version':'v4'}]}
    updated, counts = discover.merge_candidates(pending, [latest], [], '2026-10-21')
    assert counts['updated'] == 1
    assert updated[0]['publications'][0]['version'] == 'v4'
    assert updated[0]['authors'] == ['Corrected author']
    retained, counts = discover.merge_candidates(updated, [old], [], '2026-10-22')
    assert counts['duplicates'] == 1 and retained == updated


def test_discovery_reserves_draft_identity_without_counting_it_as_curated(atom):
    row = atom[0][1]
    draft = {**row, 'verification':{'status':'draft'}}
    candidates, counts = discover.merge_candidates([], [row], [draft], '2026-10-21')
    assert not candidates and counts['already_drafted'] == 1 and counts['already_curated'] == 0


def test_audit_skips_unreviewed_draft_urls(monkeypatch, catalog_data):
    paper = copy.deepcopy(catalog_data[0]['papers'][0])
    paper['verification']['status'] = 'draft'
    monkeypatch.setattr(audit, 'check_url', Mock(side_effect=AssertionError('draft URL must not be fetched')))
    report = audit.audit([paper])
    assert not report['links'] and report['paper_count'] == 0
    assert report['skipped_drafts'] == [paper['id']]


@pytest.mark.parametrize('module', [audit, discover])
def test_invalid_catalog_aborts_before_network(module, monkeypatch, catalog_data, capsys):
    catalog, taxonomy = copy.deepcopy(catalog_data)
    catalog['_errors'] = [ValidationError('data/papers/example.yaml', '', 'yaml', 'Malformed YAML', 'Repair source')]
    monkeypatch.setattr(module, 'load_catalog', lambda root: (catalog, taxonomy))
    operation = 'fetch' if module is discover else 'audit'
    monkeypatch.setattr(module, operation, Mock(side_effect=AssertionError('invalid catalog must not be used')))
    monkeypatch.setattr('sys.argv', [module.__file__])
    with pytest.raises(SystemExit) as error:
        module.main()
    assert error.value.code == 2
    assert 'Malformed YAML' in capsys.readouterr().err
