"""Public contracts and compatibility with the pre-V2 research library."""
import copy
import csv
import io
import json
import subprocess

import pytest
from playwright.sync_api import sync_playwright

from catalog import ROOT
from render import build_site, machine_files


def test_machine_records_are_versioned_complete_and_compact(catalog_data, built_site):
    catalog, taxonomy = catalog_data
    index = json.loads((built_site/'index.json').read_text())
    assert index['schema_version'] == catalog['schema_version']
    assert index['taxonomy_version'] == taxonomy['version']
    assert index['paper_count'] == len(index['papers']) == len(catalog['papers'])
    assert index['module_coverage'] == catalog['module_coverage']
    assert all(sum(counts.values()) == index['paper_count'] for counts in index['module_coverage'].values())
    assert len({p['id'] for p in index['papers']}) == index['paper_count']
    assert json.loads((built_site/'taxonomy.json').read_text()) == taxonomy
    schema = json.loads((built_site/'schema.json').read_text())
    assert schema == json.loads((ROOT/'schema/paper.schema.json').read_text())
    assert schema['x_schema_version'] == index['schema_version']
    by_id = {p['id']: p for p in catalog['papers']}
    for entry in index['papers']:
        paper = by_id[entry['id']]
        assert 'abstract' not in entry and 'summary' not in entry
        assert entry['source'] == paper['verification']['source']
        assert entry['public_data'] == any(d.get('access')=='public' for d in paper.get('datasets', []))
        assert entry['resource_kinds'] == sorted({r['kind'] for r in paper['resources']})
        assert entry['detail_url'] == f"papers/{paper['id']}.json"
        detail = json.loads((built_site/entry['detail_url']).read_text())
        assert detail['paper'] == paper
        assert detail['schema_version'] == index['schema_version']
        assert detail['taxonomy_version'] == index['taxonomy_version']
        assert detail['page_url'] == entry['page_url'] == f"index.html?paper={paper['id']}"
        assert detail['source'] == entry['source']
    assert (built_site/'index.json').stat().st_size < (built_site/'papers.json').stat().st_size
    assert {p.stem for p in (built_site/'papers').glob('*.json')} == set(by_id)
    assert str(ROOT) not in (built_site/'index.json').read_text()


def test_direct_publish_rejects_a_draft_before_writing(catalog_data, tmp_path):
    catalog, taxonomy = copy.deepcopy(catalog_data)
    catalog['papers'][0]['verification']['status'] = 'draft'
    with pytest.raises(ValueError, match='unreviewed record'):
        build_site(catalog, taxonomy, 'owner/repo', tmp_path)
    assert not list(tmp_path.iterdir())


def test_compact_index_accepts_sparse_structured_data(catalog_data):
    catalog, taxonomy = copy.deepcopy(catalog_data)
    paper = catalog['papers'][0]
    paper['datasets'] = [{'id':'corpus', 'name':'Only the name is established'}]
    entry = machine_files(catalog,taxonomy)['index.json']['papers'][0]
    assert entry['dataset_count'] == 1
    assert entry['public_data'] is False  # The legacy existence flag.


def test_comparison_reverse_index_links_only_exact_identifiers(catalog_data):
    catalog, taxonomy = copy.deepcopy(catalog_data)
    source = next(p for p in catalog['papers'] if p['id']=='worldrender')
    target = next(p for p in catalog['papers'] if p['id']=='solarrenderer')
    # Synthetic test facts exercise the public contract; the actual paper drafts
    # are outside the repository and require reviewer approval.
    evidence = {'source':'https://example.org/version1','location':'Table 1','checked':'2026-12-19'}
    source['evaluations'] = [
        {'suite':'Example test','task':'A','evidence':evidence,'comparisons':[
            {'label':'Renderer A','reference':{'arxiv':target['arxiv']},'result_source':'rerun'},
            {'label':target['short_title']}]},
        {'suite':'Other test','task':'B','evidence':{**evidence,'location':'Table 2'},'comparisons':[
            {'label':'Renderer A v2','reference':{'doi':'10.1234/unindexed'}}]}
    ]
    machine = machine_files(catalog,taxonomy)
    reverse = machine['comparisons.json']
    assert machine['index.json']['comparison_index'] == 'comparisons.json'
    assert reverse['source_count'] == 1
    assert reverse['entries'][0]['target_id'] == target['id']
    assert 'target_id' not in reverse['entries'][1] and 'target_id' not in reverse['entries'][2]
    assert reverse['by_reference'][f"arxiv:{target['arxiv']}"] == [0]
    assert reverse['by_suite']['Other test'] == [2]
    assert reverse['entries'][2]['evaluation_evidence']['location'] == 'Table 2'
    assert all(row['source_id']==source['id'] for row in reverse['entries'])


def query_cli(built_site, command, *options):
    return subprocess.run(['node', str(ROOT/'scripts/query.cjs'), '--catalog', str(built_site/'papers.json'),
                           *options, command], capture_output=True, text=True, check=True).stdout


def test_agent_legacy_queries_and_exports(catalog_data, built_site):
    catalog, taxonomy = catalog_data
    papers = catalog['papers']
    # Match against independent predicates, with no frozen global count or order.
    cases = {
        'track:generate code:yes': lambda p: p['track']=='generation' and any(r['kind']=='code' for r in p['resources']),
        'data:yes weights:yes': lambda p: {'data','weights'} <= {r['kind'] for r in p['resources']},
        'public_data:yes': lambda p: any(d['access']=='public' for d in p.get('datasets', [])),
        'cat:a_streaming': lambda p: 'd_streaming' in p['collections'],
        'dim:interaction=closed_loop': lambda p: 'closed_loop' in p['dimensions']['interaction'],
        'https://arxiv.org/pdf/2612.11702v1.pdf#page=3': lambda p: p['id']=='worldrender',
    }
    for command, predicate in cases.items():
        response = json.loads(query_cli(built_site, command))
        ids = {p['id'] for p in response['papers']}
        assert ids == {p['id'] for p in papers if predicate(p)}, command
        assert response['count'] == len(ids)
        assert response['catalog_count'] == len(papers)
        assert response['coverage_note']
        assert all(p['verification']['source'].startswith('https://') for p in response['papers'])
        rows = csv.DictReader(io.StringIO(query_cli(built_site, command, '--format', 'csv')))
        assert {r['id'] for r in rows} == ids
        assert query_cli(built_site, command, '--format', 'bibtex').count('@misc{') == len(ids)
    paths = taxonomy['reading_paths']
    for reading_path in paths:
        response = json.loads(query_cli(built_site, '', '--path', reading_path['id'], '--ids'))
        assert response['papers'] == reading_path['papers']


def test_website_cli_and_exports_share_ids(server_url, built_site):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(accept_downloads=True)
        for command in ['public_data:yes', 'track:understand code:yes sort:oldest', 'cat:a_streaming']:
            expected = json.loads(query_cli(built_site, command, '--ids'))['papers']
            page.goto(server_url)
            page.locator('#search').fill(command)
            page.locator('#search').press('Enter')
            page.wait_for_function('(n) => document.querySelectorAll(".paper-card").length===n', arg=len(expected))
            ids = page.locator('.paper-card').evaluate_all('nodes=>nodes.map(node=>node.dataset.paper)')
            assert ids == expected
            with page.expect_download() as event:
                page.locator('#export-csv').click()
            with event.value.path().open() as stream:
                assert [r['id'] for r in csv.DictReader(stream)] == expected
        browser.close()


def test_linked_fact_query_parity(catalog_data, server_url, tmp_path):
    catalog, taxonomy = copy.deepcopy(catalog_data)
    positive, negative = catalog['papers'][:2]
    evidence = {'source':'https://example.org/v1', 'location':'Section 3', 'checked':'2026-12-19'}
    for paper in (positive, negative):
        paper['models'] = [{'id':'renderer', 'role':'renderer'}, {'id':'other', 'role':'critic'}]
        paper['module_coverage'] = {'conditioning': {'status':'partial','scope':['full_text'],'evidence':evidence}}
    positive['conditioning'] = [{'target':'renderer','signal':'depth','role':'input','stages':['inference'],
                                 'required':True,'evidence':evidence}]
    negative['conditioning'] = [{'target':'renderer','signal':'depth','role':'supervision','stages':['training']},
                                {'target':'other','signal':'depth','role':'input','stages':['inference'],'required':True}]
    (tmp_path/'papers.json').write_text(json.dumps(catalog))
    (tmp_path/'taxonomy.json').write_text(json.dumps(taxonomy))
    command = 'model_role:renderer condition_signal:depth condition_role:input condition_stage:inference condition_required:yes'
    response = json.loads(query_cli(tmp_path, command))
    assert [p['id'] for p in response['papers']] == [positive['id']]
    assert response['papers'][0]['conditioning'][0]['evidence'] == evidence
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(accept_downloads=True)
        payload = {**catalog, 'taxonomy':taxonomy}
        page.route('**/catalog.js', lambda route: route.fulfill(content_type='application/javascript',
                   body='window.CWM_CATALOG = '+json.dumps(payload)+';'))
        page.goto(server_url)
        page.locator('#search').fill(command)
        page.locator('#search').press('Enter')
        page.wait_for_function('document.querySelectorAll(".paper-card").length === 1')
        assert page.locator('.paper-card').first.get_attribute('data-paper') == positive['id']
        page.locator('#export-json').click()
        with page.expect_download() as event:
            page.locator('#export-json-confirm').click()
        exported = json.loads(event.value.path().read_text())
        assert [p['id'] for p in exported['papers']] == [positive['id']]
        assert exported['papers'][0]['conditioning'][0]['evidence'] == evidence
        browser.close()
