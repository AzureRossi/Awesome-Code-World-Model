"""Load the paper sources and collect schema and cross-record validation errors."""

import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

import yaml
from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]


@dataclass
class ValidationError:
    file: str
    field: str
    code: str
    message: str
    hint: str


def paper_file(identifier):
    return f"data/papers/{identifier}.yaml"


def load_catalog(root=ROOT):
    root = Path(root)
    taxonomy = json.loads((root / 'data/taxonomy.json').read_text())
    site = json.loads((root / 'data/site.json').read_text())
    tracks = {c['id']: c['track'] for c in taxonomy['categories']}
    papers, errors = [], []
    for path in sorted((root / 'data/papers').glob('*.yaml')):
        file = str(path.relative_to(root))
        try:
            # Dates are source strings, including hand-written unquoted ISO dates.
            record = yaml.safe_load(path.read_text())
        except (OSError, yaml.YAMLError) as exc:
            errors.append(ValidationError(file, '', 'yaml', str(exc), 'Repair the YAML syntax.'))
            continue
        if not isinstance(record, dict):
            errors.append(ValidationError(file, '', 'type', 'Expected a paper mapping', 'Use the paper schema.'))
            continue
        for field in ('track', 'resource_status'):
            if field in record:
                errors.append(ValidationError(file, field, 'derived', 'Derived field belongs in the generated catalog', 'Remove it from the YAML source.'))
        if record.get('id') != path.stem:
            errors.append(ValidationError(file, 'id', 'filename', 'ID must match filename', 'Rename the YAML file or correct id.'))
        # Preserve original field types for validation, and derive only from usable inputs.
        for key in ('published', 'updated', 'added', 'resources_checked'):
            if type(record.get(key)) is date:
                record[key] = record[key].isoformat()
        verification = record.get('verification')
        if isinstance(verification, dict) and type(verification.get('checked')) is date:
            verification['checked'] = verification['checked'].isoformat()
        category = record.get('category')
        if isinstance(category, str):
            record['track'] = tracks.get(category)
        resources = record.get('resources')
        if isinstance(resources, list):
            evidence = list(dict.fromkeys(r['url'] for r in resources
                if isinstance(r, dict) and r.get('kind') != 'paper' and isinstance(r.get('url'), str)))
            record['resource_status'] = {'status': 'available' if evidence else 'not_found',
                'checked': record.get('resources_checked'), 'evidence': evidence,
                'basis': record.get('resources_note', '')}
        papers.append(record)
    days = [d for p in papers for d in (p.get('added'),
        p.get('verification', {}).get('checked') if isinstance(p.get('verification'), dict) else None)
        if isinstance(d, str)]
    papers.sort(key=lambda p: (str(p.get('published') or ''), str(p.get('id') or '')), reverse=True)
    catalog = {'schema_version': 1, 'curated_at': site.get('curated_at') or max(days, default=''),
               'description': site['description'], 'papers': papers}
    if errors:
        catalog['_errors'] = errors
    return catalog, taxonomy


def secure_url(value):
    try:
        parsed = urlsplit(value)
        return parsed.scheme == 'https' and bool(parsed.hostname) and parsed.username is None and not any(c.isspace() for c in value)
    except ValueError:
        return False


def validate_catalog(catalog, taxonomy, allow_draft=False):
    errors = list(catalog.get('_errors', []))
    validator = Draft202012Validator(json.loads((ROOT / 'schema/paper.schema.json').read_text()), format_checker=FormatChecker())
    categories = {c['id']: c for c in taxonomy['categories']}
    dimensions = {d['id']: d for d in taxonomy['dimensions']}
    collections = {c['id']: c for c in taxonomy['collections']}
    sections = {s['id'] for s in taxonomy['collection_sections']}
    if len(collections) != len(taxonomy['collections']) or any(c['section'] not in sections for c in collections.values()):
        errors.append(ValidationError('data/taxonomy.json', 'collections', 'taxonomy', 'Duplicate collection or unknown section', 'Check collection IDs and sections.'))
    seen = {key: set() for key in ('id', 'arxiv', 'title')}
    for p in catalog['papers']:
        file = paper_file(p.get('id', '?'))

        def check(condition, field, code, message, hint='Correct the field using the schema and primary sources.'):
            if not condition:
                errors.append(ValidationError(file, field, code, message, hint))

        raw = {k: v for k, v in p.items() if k not in ('track', 'resource_status')}
        schema_errors = list(validator.iter_errors(raw))
        for error in schema_errors:
            check(False, '.'.join(map(str, error.absolute_path)), 'schema', error.message, 'See schema/paper.schema.json.')
        # Check independent constraints even when the same record has malformed fields.
        for field in ('id', 'arxiv', 'title'):
            value = p.get(field)
            if isinstance(value, str):
                if field == 'title':
                    value = re.sub(r'\W+', '', value.casefold())
                check(value not in seen[field], field, 'duplicate', f'Duplicate {field}: {value}')
                seen[field].add(value)
        verification = p.get('verification')
        if not allow_draft and isinstance(verification, dict):
            check(verification.get('status') != 'draft', 'verification.status', 'draft',
                  'Draft requires human review before merge', 'Verify evidence and set status to verified.')
        if schema_errors:
            continue
        check(p['category'] in categories, 'category', 'taxonomy', 'Unknown category')
        if p['category'] in categories:
            check(p.get('track') == categories[p['category']]['track'], 'track', 'taxonomy', 'Category and track disagree')
        check(p['scope'] in taxonomy['scopes'], 'scope', 'taxonomy', 'Unknown scope')
        check(set(p['dimensions']) == set(dimensions), 'dimensions', 'taxonomy', 'Expected every comparison dimension')
        for key, values in p['dimensions'].items():
            check(key in dimensions and set(values) <= set(dimensions[key]['values']), f'dimensions.{key}', 'taxonomy', 'Unknown dimension or value')
        check(all(c in categories and c != p['category'] for c in p['cross_categories']), 'cross_categories', 'taxonomy', 'Unknown or primary cross-category')
        checked = p['verification']['checked']
        for field in ('published', 'updated'):
            check(not p[field] or p[field] <= checked, field, 'date', 'Date is later than verification')
        check(bool(p['published']) == (p['date_basis'] != 'unknown'), 'date_basis', 'date', 'Date basis and publication date disagree')
        check(not p['arxiv'] or p['date_basis'] == 'arxiv_first_submission', 'date_basis', 'date', 'arXiv requires first-submission date basis')
        check(bool(p['summary'].strip()), 'summary', 'empty', 'Summary must contain text')
        check(set(p['collections']) <= set(collections), 'collections', 'taxonomy', 'Unknown collection')
        delivery = {'streaming', 'world_streaming'} & set(p.get('model', {}).get('inference_acceleration', {}).get('techniques', []))
        check(not delivery or 'd_streaming' in p['collections'], 'collections', 'delivery', 'Documented streaming delivery requires d_streaming')
        indexed = any(collections[c]['section'] == 'benchmarks' for c in p['collections'] if c in collections)
        check(indexed == bool(p['benchmarks']), 'benchmarks', 'benchmark', 'Benchmark protocols and index disagree')
        check(not p['benchmark_paper'] or bool(p['benchmarks']), 'benchmark_paper', 'benchmark', 'Benchmark paper requires a protocol')
        check(not p['dataset_paper'] or 'd_corpora' in p['collections'], 'dataset_paper', 'dataset', 'Dataset paper requires d_corpora')
        check(not p['classic'] or bool(p['classic_note'].strip()), 'classic_note', 'empty', 'Classic paper requires an explanation')
        for i, b in enumerate(p['benchmarks']):
            check(all(value.strip() for value in b.values()), f'benchmarks.{i}', 'empty', 'Benchmark fields must contain text')
            check(secure_url(b['source']), f'benchmarks.{i}.source', 'url', 'Expected safe HTTPS URL')
        links = [('verification.source', p['verification']['source'])]
        links.extend((f'resources.{i}.{key}', r[key]) for i, r in enumerate(p['resources']) for key in ('url', 'provenance'))
        links.extend((f'datasets.{i}.url', d['url']) for i, d in enumerate(p.get('datasets', [])) if d['url'])
        links.extend((f'publication.badges.{i}.url', b['url']) for i, b in enumerate(p.get('publication', {}).get('badges', [])))
        for field, value in links:
            check(secure_url(value), field, 'url', 'Expected safe HTTPS URL')
        evidence = {r['url'] for r in p['resources'] if r['kind'] != 'paper'}
        status = p.get('resource_status', {})
        check(status.get('status') == ('available' if evidence else 'not_found') and set(status.get('evidence', [])) == evidence,
              'resource_status', 'resources', 'Resource status and evidence disagree')
    ids = {p.get('id') for p in catalog['papers'] if isinstance(p.get('id'), str)}
    for path in taxonomy['reading_paths']:
        if not set(path['papers']) <= ids:
            errors.append(ValidationError('data/taxonomy.json', f"reading_paths.{path['id']}", 'reference', 'Unknown paper ID', 'Check reading path references.'))
    return errors
