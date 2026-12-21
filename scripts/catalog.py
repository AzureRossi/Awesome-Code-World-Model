"""Load the paper sources and collect schema and cross-record validation errors."""

import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from jsonschema import Draft202012Validator, FormatChecker
from schema import load_schema
from yaml_source import MAX_FILE_BYTES, PaperDataError, PaperLoader, decode_yaml, read_bytes
from curation import parse_curation, reference_issues
from facts import comparison_reference_issues, coverage_counts, taxonomy_issues, validate_facts
from identifiers import collect_identifiers, paper_keys, publication_links, identifier_fields, identifier_key, identifier_url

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


def normalize_dates(value, key=None):
    """Normalize explicitly typed YAML dates, including dates in new evidence objects."""
    if type(value) is date and key in ('published', 'updated', 'added', 'resources_checked', 'checked', 'released_on', 'date'):
        return value.isoformat()
    if isinstance(value, list):
        return [normalize_dates(item) for item in value]
    if isinstance(value, dict):
        return {field: normalize_dates(item, field) for field, item in value.items()}
    return value


def decode_paper_yaml(content):
    """Parse a bounded paper mapping and ensure JSON-compatible source values."""
    _, record = decode_yaml(content)
    record = normalize_dates(record)
    if not isinstance(record, dict):
        raise PaperDataError('Expected a paper mapping')
    try:
        json.dumps(record, allow_nan=False)
    except (TypeError, ValueError, RecursionError) as exc:
        raise PaperDataError('Paper values must be JSON-compatible') from exc
    return record


def resource_status(record):
    evidence = list(dict.fromkeys(r['url'] for r in record.get('resources', [])
        if isinstance(r, dict) and r.get('kind') not in ('paper', 'hf_paper') and isinstance(r.get('url'), str)))
    checked = record.get('resources_checked')
    return {'status': 'available' if evidence else 'not_found' if checked else 'unknown',
            'checked': checked, 'evidence': evidence, 'basis': record.get('resources_note', '')}


def load_catalog(root=ROOT):
    root = Path(root)
    if (root / 'data').is_symlink() or not (root / 'data').is_dir():
        raise PaperDataError('data: expected an ordinary data directory')
    errors = []
    try:
        _, taxonomy = decode_yaml(read_bytes(root / 'data/vocabularies.yaml'))
    except (OSError, PaperDataError) as exc:
        errors.append(ValidationError('data/vocabularies.yaml', '', 'yaml', str(exc), 'Repair the vocabulary source.'))
        taxonomy = {}
    site = json.loads((root / 'data/site.json').read_text())
    papers = []
    directory = root / 'data/papers'
    if directory.is_symlink() or not directory.is_dir():
        errors.append(ValidationError('data/papers', '', 'filename', 'Expected an ordinary paper source directory', 'Restore the paper directory.'))
        paths = []
    else:
        paths = sorted(directory.iterdir())
    for path in paths:
        file = str(path.relative_to(root))
        if path.is_symlink() or not path.is_file() or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*\.yaml', path.name):
            errors.append(ValidationError(file, '', 'filename', 'Expected an ordinary permanent paper YAML file', 'Use data/papers/<id>.yaml.'))
            continue
        try:
            # Dates are source strings, including hand-written unquoted ISO dates.
            record = decode_paper_yaml(read_bytes(path))
        except (OSError, PaperDataError) as exc:
            errors.append(ValidationError(file, '', 'yaml', str(exc), 'Repair the YAML syntax.'))
            continue
        for field in ('resource_status',):
            if field in record:
                errors.append(ValidationError(file, field, 'derived', 'Derived field belongs in the generated catalog', 'Remove it from the YAML source.'))
        if record.get('id') != path.stem:
            errors.append(ValidationError(file, 'id', 'filename', 'ID must match filename', 'Correct the ID to match the permanent filename.'))
        resources = record.get('resources', [])
        if isinstance(resources, list):
            record['resource_status'] = resource_status(record)
        papers.append(record)
    days = [d for p in papers for d in (p.get('added'),
        p.get('verification', {}).get('checked') if isinstance(p.get('verification'), dict) else None)
        if isinstance(d, str)]
    papers.sort(key=lambda p: (str(p.get('published') or ''), str(p.get('id') or '')), reverse=True)
    curation, issues = parse_curation(root, PaperLoader)
    errors.extend(ValidationError(*issue, 'Correct the editorial taxonomy source.') for issue in issues)
    catalog = {'curated_at': site.get('curated_at') or max(days, default=''),
               'description': site['description'], 'module_coverage': coverage_counts(papers), 'papers': papers,
               'curation': curation}
    if errors:
        catalog['_errors'] = errors
    return catalog, taxonomy


def secure_url(value):
    try:
        parsed = urlsplit(value)
        return (parsed.scheme == 'https' and bool(parsed.hostname) and parsed.username is None
                and '\\' not in value and not any(c.isspace() or ord(c) < 32 for c in value)
                and (parsed.port is None or parsed.port > 0))
    except ValueError:
        return False


def validate_catalog(catalog, taxonomy, allow_draft=False):
    errors = list(catalog.get('_errors', []))
    validator = Draft202012Validator(load_schema(), format_checker=FormatChecker())
    taxonomy_errors = list(taxonomy_issues(taxonomy))
    for field, code, message in taxonomy_errors:
        errors.append(ValidationError('data/vocabularies.yaml', field, code, message, 'Check the vocabulary and task group definitions.'))
    dimensions = {d['id']: d for d in taxonomy['dimensions']} if not taxonomy_errors else {}
    seen_ids = set()
    valid_records = []
    for p in catalog['papers']:
        file = paper_file(p.get('id', '?'))

        def check(condition, field, code, message, hint='Correct the field using the schema and primary sources.'):
            if not condition:
                errors.append(ValidationError(file, field, code, message, hint))

        raw = {k: v for k, v in p.items() if k != 'resource_status'}
        schema_errors = list(validator.iter_errors(raw))
        for error in schema_errors:
            check(False, '.'.join(map(str, error.absolute_path)), 'schema', error.message, 'See schema/paper.schema.yaml and its modules.')
        verification = p.get('verification')
        identifier = p.get('id')
        if isinstance(identifier, str):
            check(identifier not in seen_ids, 'id', 'duplicate', f'Duplicate id: {identifier}')
            seen_ids.add(identifier)
        if not allow_draft and isinstance(verification, dict):
            check(verification.get('status') != 'draft', 'verification.status', 'draft',
                  'Draft requires human review before merge', 'Approve the reviewed draft through the trusted promotion workflow.')
        if schema_errors:
            continue
        valid_records.append(p)
        if not taxonomy_errors and 'scope' in p:
            check(p['scope'] in taxonomy['scopes'], 'scope', 'taxonomy', 'Unknown scope')
        if not taxonomy_errors and 'dimensions' in p:
            for key, values in p['dimensions'].items():
                check(key in dimensions and set(values) <= set(dimensions[key]['values']), f'dimensions.{key}', 'taxonomy', 'Unknown dimension or value')
        checked = verification['checked']
        work_keys = set(paper_keys(p))
        check(not p['published'] or p['published'] <= checked, 'published', 'date', 'Date is later than verification')
        check(bool(p['published']) == (p['date_basis'] != 'unknown'), 'date_basis', 'date', 'Date basis and publication date disagree')
        check(p['date_basis'] != 'arxiv_first_submission' or any(key.startswith('arxiv:') for key in work_keys),
              'date_basis', 'date', 'An arXiv first-submission date requires an arXiv identifier')
        if verification['status'] == 'verified' and any(key.startswith('arxiv:') for key in work_keys):
            check(bool(p.get('publications')), 'publications', 'identity', 'A paper with an arXiv identity must have a publication record')
        if 'summary' in p:
            check(bool(p['summary'].strip()), 'summary', 'empty', 'Summary must contain text')
        benchmarks = p.get('benchmarks', [])
        for i, b in enumerate(benchmarks):
            check(all(value.strip() for value in b.values()), f'benchmarks.{i}', 'empty', 'Benchmark fields must contain text')
            check(secure_url(b['source']), f'benchmarks.{i}.source', 'url', 'Expected safe HTTPS URL')
        resources = p.get('resources', [])
        links = [('verification.source', verification['source'])]
        links.extend((f'resources.{i}.{key}', r[key]) for i, r in enumerate(resources) for key in ('url', 'provenance'))
        resources_by_id = {r['id']: r for r in resources}
        resource_urls = [r['url'] for r in resources]
        for i, record in enumerate(p.get('publications', [])):
            path = f'publications.{i}'
            publication_keys = {key for kind, value, _ in identifier_fields(record)
                                if (key := identifier_key(value, kind))}
            for field in ('source', 'provenance'):
                if record.get(field):
                    links.append((f'{path}.{field}', record[field]))
            if record.get('source'):
                source_key = identifier_key(record['source'])
                check(not source_key or source_key in publication_keys, f'{path}.source', 'identity',
                      'Record the stable publication identifier explicitly')
                derived = {identifier_url(key) for key in publication_keys}
                check(record['source'] not in derived, f'{path}.source', 'duplicate', 'Derive canonical publication URLs from their identifiers')
                check(record['source'] not in resource_urls, f'{path}.source', 'duplicate', 'Reference an existing resource by ID')
            if record.get('resource'):
                resource = resources_by_id.get(record['resource'])
                check(resource is not None, f'{path}.resource', 'reference', 'Unknown publication resource ID')
                if resource:
                    resource_key = identifier_key(resource['url'])
                    check(not resource_key or resource_key in publication_keys, f'{path}.resource', 'identity',
                          'Record the stable publication identifier explicitly')
            publication_date = record.get('date')
            if publication_date:
                check(publication_date <= checked, f'{path}.date', 'date', 'Publication date is later than verification')
                if p['published']:
                    check(publication_date >= p['published'], f'{path}.date', 'date', 'Publication predates the first public release')
            if record.get('updated'):
                check(record['updated'] <= checked, f'{path}.updated', 'date', 'Update date is later than verification')
                check(not publication_date or record['updated'] >= publication_date, f'{path}.updated', 'date', 'Update date predates publication')
                if not publication_date:
                    check(not p['published'] or record['updated'] >= p['published'], f'{path}.updated', 'date',
                          'Update date predates the first public release')
            if any(key.startswith('arxiv:') for key in publication_keys) and p['date_basis'] == 'arxiv_first_submission' and record['type'] == 'preprint' and publication_date:
                check(publication_date == p['published'], f'{path}.date', 'date', 'arXiv first submission and first public date disagree')
        for field, value in links:
            check(secure_url(value), field, 'url', 'Expected safe HTTPS URL')
        check(len(resource_urls) == len(set(resource_urls)), 'resources', 'duplicate', 'Register each resource URL once per paper')
        # A canonical citation URL is derived from the publication. An alternate PDF or independently sourced page is retained.
        citation_urls = set(publication_links(p))
        for i, resource in enumerate(resources):
            if resource['kind'] == 'paper':
                key = identifier_key(resource['url'])
                check(not key or key in work_keys, f'resources.{i}.url', 'identity',
                      'Record the stable publication identifier explicitly')
                if resource['url'] in citation_urls:
                    referenced = any(pub.get('resource') == resource['id'] for pub in p.get('publications', []))
                    check(referenced, f'resources.{i}.url', 'duplicate', 'Use the publication link instead of duplicating it in resources')
        if 'resource_status' in p:
            check(p['resource_status'] == resource_status(p), 'resource_status', 'resources', 'Resource status and evidence disagree')
        if not taxonomy_errors:
            validate_facts(p, taxonomy, check, secure_url)
    identity, identity_issues = collect_identifiers([p for p in catalog['papers'] if isinstance(p.get('id'), str)])
    for identifier, field, code, message in identity_issues:
        if field != 'id' or code != 'duplicate':  # Duplicate IDs were checked independently of schema validity.
            errors.append(ValidationError(paper_file(identifier), field, code, message, 'Review the stable work identifiers.'))
    for identifier, field, code, message in comparison_reference_issues(valid_records, identity['by_external']):
        errors.append(ValidationError(paper_file(identifier), field, code, message, 'Check the method citation in the same evaluation context.'))
    for identifier, field, code, message in evaluation_reference_issues(valid_records):
        errors.append(ValidationError(paper_file(identifier), field, code, message, 'Use an exact documented work and object ID.'))
    if 'curation' in catalog:
        for file, field, code, message in reference_issues(catalog['curation'], catalog['papers'], allow_draft):
            errors.append(ValidationError(file, field, code, message, 'Review the curated member against the paper source.'))
    return errors


def evaluation_reference_issues(papers):
    targets = {p['id']: p for p in papers}
    for paper in papers:
        for i, evaluation in enumerate(paper.get('evaluations', [])):
            groups = [('benchmark', [evaluation['protocol']] if 'protocol' in evaluation else []),
                      ('dataset', evaluation.get('dataset_refs', []))]
            for kind, references in groups:
                for reference in references:
                    target = targets.get(reference['paper'], {})
                    if not any(obj['id'] == reference[kind] for obj in target.get(kind + 's', [])):
                        yield paper['id'], f'evaluations.{i}', 'reference', f"Unknown {kind} {reference[kind]} on {reference['paper']}"
                    if kind == 'dataset' and reference['paper'] == paper['id'] and reference[kind] in evaluation.get('datasets', []):
                        yield paper['id'], f'evaluations.{i}.dataset_refs', 'duplicate', 'Do not repeat a local evaluation dataset as a cross-work reference'
