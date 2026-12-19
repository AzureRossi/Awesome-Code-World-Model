import copy
import json
from pathlib import Path

import pytest
from catalog import load_catalog, validate_catalog, ROOT


def test_curated_schema_and_cross_references(catalog_data):
    catalog, taxonomy = catalog_data
    assert len(catalog['papers']) == len(list((ROOT/'data/papers').glob('*.yaml')))
    assert not validate_catalog(catalog, taxonomy)
    site = json.loads((ROOT/'data/site.json').read_text())
    assert catalog['curated_at'] == (site.get('curated_at') or max(max(p['added'],p['verification']['checked']) for p in catalog['papers']))
    assert all((ROOT/'data/papers'/f"{p['id']}.yaml").exists() for p in catalog['papers'])


def test_collects_independent_errors(catalog_data):
    catalog, taxonomy = copy.deepcopy(catalog_data)
    a, b, c, d = catalog['papers'][:4]
    b['arxiv'] = a['arxiv']
    c['resources'][0]['url'] = 'javascript:alert(1)'
    c['verification']['status'] = 'draft'
    c['title'] = a['title']
    d['verification']['status'] = 'draft'
    errors = validate_catalog(catalog, taxonomy)
    assert {'duplicate', 'schema', 'draft'} <= {e.code for e in errors}
    assert {'duplicate', 'schema', 'draft'} <= {e.code for e in errors if e.file.endswith(c['id']+'.yaml')}
    assert all(e.file.endswith('.yaml') and e.field and e.hint for e in errors)
    assert not any(e.code == 'draft' for e in validate_catalog(catalog, taxonomy, allow_draft=True))


def test_invalid_track_resource_badge_and_benchmark(catalog_data):
    catalog, taxonomy = copy.deepcopy(catalog_data)
    p = next(p for p in catalog['papers'] if p['id'] == 'video2world')
    p['track'] = 'nonsense'
    p['collections'] = []
    p['resource_status']['status'] = 'wrong'
    fields = {e.field for e in validate_catalog(catalog,taxonomy)}
    assert {'track','benchmarks','resource_status'} <= fields
    p['benchmarks'][0]['checks'] = ''
    assert any(e.code=='schema' and 'checks' in e.field for e in validate_catalog(catalog,taxonomy))


def test_optional_research_schema(catalog_data):
    catalog, taxonomy = copy.deepcopy(catalog_data)
    p = catalog['papers'][0]
    p['datasets'] = [{'name':'Corpus','origin':'new','access':'public','scale':None,'url':'https://example.com/data'}]
    p['model'] = {'base_models':[],'training_methods':[],'inference_acceleration':{'supported':None,'techniques':[],'note':None},'engines':[]}
    p['publication'] = {'venue':None,'badges':[{'label':'Oral','url':'https://example.com/venue'}]}
    assert not validate_catalog(catalog,taxonomy)
    p['publication']['badges'] *= 3
    assert any('publication.badges' in e.field for e in validate_catalog(catalog,taxonomy))


def test_loader_reports_malformed_yaml_and_filename(tmp_path, catalog_data):
    (tmp_path/'data/papers').mkdir(parents=True)
    for name in ('taxonomy.json','site.json'):
        (tmp_path/'data'/name).write_text((ROOT/'data'/name).read_text())
    (tmp_path/'data/papers/broken.yaml').write_text('title: [')
    (tmp_path/'data/papers/wrong.yaml').write_text('id: another\ntrack: wrong\n')
    c,t = load_catalog(tmp_path)
    errors = validate_catalog(c,t)
    assert {'yaml','filename','schema','derived'} <= {e.code for e in errors}


def test_streaming_delivery_does_not_imply_interaction(catalog_data):
    records = {p['id']:p for p in catalog_data[0]['papers']}
    assert records['h3-streaming-vae']['dimensions']['interaction'] == ['none']
    assert records['h3-streaming-vae']['category'] == 'a_representation'
    assert records['h3-streaming-vae']['model']['inference_acceleration']['techniques'] == ['streaming']
    assert records['h3-streaming-vae']['model']['inference_acceleration']['supported'] is None
    assert records['streaming-cwm']['dimensions']['interaction'] == ['unknown']
    assert records['streaming-cwm']['model']['inference_acceleration']['techniques'] == ['streaming']
    assert all('delivery' not in p['dimensions'] for p in records.values())
    assert all('d_streaming' in p['collections'] for p in records.values()
               if {'streaming','world_streaming'} & set(p.get('model', {}).get('inference_acceleration', {}).get('techniques', [])))
    assert all(not {'streaming','world_streaming'} & set(p['dimensions']['interaction']) for p in records.values())


def test_curated_date_can_be_overridden(tmp_path):
    (tmp_path/'data/papers').mkdir(parents=True)
    (tmp_path/'data/taxonomy.json').write_text((ROOT/'data/taxonomy.json').read_text())
    site = json.loads((ROOT/'data/site.json').read_text())
    site['curated_at'] = '2026-12-01'
    (tmp_path/'data/site.json').write_text(json.dumps(site))
    paper = next((ROOT/'data/papers').glob('*.yaml'))
    (tmp_path/'data/papers'/paper.name).write_text(paper.read_text())
    catalog, _ = load_catalog(tmp_path)
    assert catalog['curated_at'] == '2026-12-01'


def test_each_category_has_a_representative(catalog_data):
    catalog, taxonomy = catalog_data
    for category in taxonomy['categories']:
        assert any(p['category']==category['id'] and p['classic'] for p in catalog['papers']), category['id']


def test_documented_streaming_requires_its_index(catalog_data):
    catalog, taxonomy = copy.deepcopy(catalog_data)
    paper = next(p for p in catalog['papers'] if p['id']=='h3-streaming-vae')
    paper['collections'].remove('d_streaming')
    assert any(e.code=='delivery' and e.file.endswith('h3-streaming-vae.yaml') for e in validate_catalog(catalog,taxonomy))
