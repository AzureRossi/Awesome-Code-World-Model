"""Turn a submission into a draft YAML record or a manual review checklist."""

import argparse
import http.client
import ipaddress
import json
import os
import re
import socket
import tempfile
from xml.etree.ElementTree import ParseError
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlencode, urljoin, urlsplit

import yaml
from pydantic import BaseModel, Field
from pydantic_ai import Agent, UsageLimits

from catalog import ROOT, load_catalog, secure_url, validate_catalog
from discover import canonical_arxiv, fetch, normalized_title, parse_atom
from llm import get_model


class Resource(BaseModel):
    kind: Literal["paper", "project", "code", "data", "weights", "demo"]
    url: str
    provenance: str
    note: str | None = None
    id: str | None = None
    role: Literal['official', 'third_party', 'upstream', 'unknown', 'not_reported'] | None = None
    evidence: dict[str, str] | None = None
    reachability: Literal['reachable', 'unreachable', 'unknown'] | None = None
    checked: str | None = None


class Dataset(BaseModel):
    name: str
    origin: Literal["new", "existing"]
    access: Literal["public", "partial", "private", "unknown"]
    scale: str | None = None
    url: str | None = None


class Acceleration(BaseModel):
    supported: bool | None = None
    techniques: list[str] = Field(default_factory=list)
    note: str | None = None


class ModelDetails(BaseModel):
    base_models: list[str] = Field(default_factory=list)
    training_methods: list[str] = Field(default_factory=list)
    inference_acceleration: Acceleration = Field(default_factory=Acceleration)
    engines: list[str] = Field(default_factory=list)


class Badge(BaseModel):
    label: str
    url: str


class Publication(BaseModel):
    venue: str | None = None
    badges: list[Badge] = Field(default_factory=list, max_length=2)


class Benchmark(BaseModel):
    name: str
    input: str
    artifact: str
    checks: str
    caveat: str
    source: str


class PaperFactCheckResult(BaseModel):
    category: str
    cross_categories: list[str]
    scope: str
    dimensions: dict[str, list[str]]
    collections: list[str]
    benchmark_paper: bool
    dataset_paper: bool
    benchmarks: list[Benchmark]
    datasets: list[Dataset] = Field(default_factory=list)
    model: ModelDetails | None = None
    publication: Publication | None = None
    extra_resources: list[Resource] = Field(default_factory=list)
    summary: str
    evidence: list[str]
    uncertainties: list[str]
    technical: dict[str, Any] = Field(default_factory=dict)


# Technical modules are optional and follow the same source schema used in CI.
TECHNICAL_FIELDS = frozenset({
    'doi', 'institutions', 'tasks', 'contributions', 'datasets', 'components', 'models',
    'conditioning', 'code_usage', 'worlds', 'proxies', 'training', 'evaluations', 'module_coverage',
})


class PageText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hidden = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.hidden += 1
        elif tag in ('tr', 'table', 'p', 'h1', 'h2', 'h3', 'h4', 'section', 'li'):
            self.parts.append('\n')
        elif tag in ('td', 'th'):
            self.parts.append(' | ')

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def public_address(url):
    parsed = urlsplit(url)
    if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username is not None:
        raise ValueError('Only public HTTP(S) URLs are supported')
    port = parsed.port or (443 if parsed.scheme == 'https' else 80)
    addresses = socket.getaddrinfo(parsed.hostname, port, type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
        raise ValueError('Non-public address blocked')
    return parsed, port, addresses[0][4][0]


def fetch_url(url: str, find: str = '') -> str:
    """Read public webpage text (up to 16 KB), optionally near a term or table label."""
    try:
        for _ in range(5):
            parsed, port, address = public_address(url)
            connection_type = http.client.HTTPSConnection if parsed.scheme == 'https' else http.client.HTTPConnection
            connection = connection_type(parsed.hostname, port, timeout=15)
            # Connect to the validated address while retaining the hostname for HTTPS.
            connection._create_connection = lambda _address, *args: socket.create_connection((address, port), *args)
            try:
                target = parsed.path or '/'
                if parsed.query:
                    target += '?' + parsed.query
                connection.request('GET', target, headers={'User-Agent': 'AwesomeCodeWorldModel/1.0'})
                response = connection.getresponse()
                if response.status in (301, 302, 303, 307, 308) and response.getheader('Location'):
                    url = urljoin(url, response.getheader('Location'))
                    continue
                if response.status != 200:
                    return f'HTTP {response.status}'
                content_type = response.getheader('Content-Type') or ''
                if 'pdf' in content_type:
                    return 'PDF binary. Use a text source or leave the sections for manual review.'
                content = response.read(2 * 1024 * 1024).decode('utf-8', errors='replace')
                if 'html' in content_type:
                    parser = PageText()
                    parser.feed(content)
                    content = ' '.join(parser.parts)
                lines = [' '.join(line.split()) for line in content.splitlines() if line.strip()]
                content = '\n'.join(lines)
                if find:
                    index = content.casefold().find(find.casefold())
                    if index == -1:
                        return 'Search term not found in the fetched text. Other sections may be unavailable.'
                    content = content[max(0, index - 2500):]
                return content.encode('utf-8')[:16384].decode('utf-8', errors='ignore')
            finally:
                connection.close()
        return 'Too many redirects'
    except (OSError, ValueError, http.client.HTTPException) as exc:
        return f'Fetch failed: {exc}'


def search_github(query: str) -> str:
    """Search public GitHub repositories, returning at most five results."""
    url = 'https://api.github.com/search/repositories?' + urlencode({'q': query, 'per_page': 5})
    try:
        rows = json.loads(fetch(url, retries=1))['items']
        return json.dumps([{k: row.get(k) for k in ('full_name', 'html_url', 'description', 'stargazers_count')}
                           for row in rows[:5]], ensure_ascii=False)
    except (OSError, ValueError, KeyError) as exc:
        return f'GitHub search failed: {exc}'


def fact_check(metadata, form, taxonomy, model):
    prompt = (ROOT/'scripts/prompts/classify.md').read_text()
    compact = {
        'categories': {c['id']: c['question'] for c in taxonomy['categories']},
        'scopes': taxonomy['scopes'],
        'dimensions': {d['id']: d['values'] for d in taxonomy['dimensions']},
        'collections': {c['id']: c['question'] for c in taxonomy['collections']},
        'vocabularies': taxonomy.get('vocabularies', {}),
    }
    schema = json.loads((ROOT/'schema/paper.schema.json').read_text())
    technical_schema = {'properties': {key: schema['properties'][key] for key in sorted(TECHNICAL_FIELDS)},
                        '$defs': schema['$defs'], 'additionalProperties': False}
    agent = Agent(model, output_type=PaperFactCheckResult,
                  system_prompt=prompt + '\nTaxonomy:\n' + json.dumps(compact, ensure_ascii=False)
                  + '\nTechnical module schema:\n' + json.dumps(technical_schema, ensure_ascii=False),
                  tools=[fetch_url, search_github])
    return agent.run_sync(json.dumps({'arxiv_metadata': metadata, 'issue_form': form}, ensure_ascii=False),
                          usage_limits=UsageLimits(request_limit=10)).output


def parse_issue(body):
    labels = ('Primary source URL / arXiv ID', 'Primary source URL', 'TL;DR', 'Official resources',
              'Corrections or classification notes', 'Experiment table or section', 'Main contribution types',
              'Suggested category', 'What role does code play?', 'Code URL', 'Project URL', 'Data URL', 'Weights URL', 'Demo URL')
    pattern = r'^### (' + '|'.join(map(re.escape, labels)) + r')[ \t]*$'
    fields = re.split(pattern, body, flags=re.M)
    result = {}
    for name, value in zip(fields[1::2], fields[2::2]):
        value = value.strip()
        if value and value != '_No response_':
            result.setdefault(name, value)
    return result


def fenced(text):
    """Keep submitter and model text inert in the review document."""
    fence = '`' * max(3, 1 + max((len(match) for match in re.findall(r'`+', text)), default=0))
    return f'{fence}text\n{text}\n{fence}'


def inline_literal(text):
    text = ' '.join(str(text).split())
    fence = '`' * (1 + max((len(match) for match in re.findall(r'`+', text)), default=0))
    return f'{fence} {text} {fence}'


def review_notes(issue, form, evidence, uncertainties, *, draft, proposals=()):
    heading = f'Closes #{int(issue["number"])}' if draft else f'Manual review for issue #{int(issue["number"])}'
    submission = '\n'.join(f'{label}: {value}' for label, value in form.items())
    notes = [heading, '', '## Submitter context (unverified)', fenced(submission),
             '', '## Original submission', fenced(issue.get('body') or '')]
    if evidence:
        notes.extend(['', '## Proposed evidence', fenced('\n'.join(evidence))])
    if proposals:
        notes.extend(['', '## Proposed facts requiring correction', fenced('\n'.join(proposals))])
    notes.extend(['', '## Human review',
                  *['- [ ] ' + inline_literal(item) for item in uncertainties]])
    return '\n'.join(notes) + '\n'


def submitted_links(form):
    """Support previous separate URL fields and the V2 grouped resource field."""
    kinds = ('code', 'project', 'data', 'weights', 'demo')
    result = [(kind, form[kind.title() + ' URL']) for kind in kinds if form.get(kind.title() + ' URL')]
    for line in form.get('Official resources', '').splitlines():
        match = re.fullmatch(r'\s*(?:[-*]\s*)?(code|project|data|weights|demo)\s*:\s*(\S+)\s*', line, re.I)
        if match:
            result.append((match[1].lower(), match[2]))
    return result


def proposal_errors(paper, taxonomy):
    """Validate a single draft and its local references using the production validator."""
    category = next((c for c in taxonomy['categories'] if c['id'] == paper['category']), {})
    evidence = list(dict.fromkeys(r['url'] for r in paper['resources'] if r['kind'] != 'paper'))
    normalized = {**paper, 'track': category.get('track'),
                  'resource_status': {'status': 'available' if evidence else 'not_found', 'evidence': evidence}}
    local_taxonomy = {**taxonomy, 'reading_paths': []}
    return validate_catalog({'papers': [normalized]}, local_taxonomy, allow_draft=True)


def apply_proposal(paper, result, taxonomy, uncertainties, proposals):
    details = result.model_dump()
    resources = list(paper['resources'])
    for resource in details.pop('extra_resources'):
        if not all(secure_url(resource[k]) for k in ('url', 'provenance')):
            uncertainties.append(f'Review omitted resource: {resource["url"]}')
            continue
        proposed = {k: v for k, v in resource.items() if v is not None}
        existing = next((i for i, old in enumerate(resources) if old['url'] == proposed['url']), None)
        if existing is not None:
            # Replace submitter-only provenance when the Agent proposes primary evidence.
            # The submission remains in the issue review document.
            if resources[existing]['kind'] != proposed['kind']:
                uncertainties.append(f'Resource type conflict for {proposed["url"]}: submitted as {resources[existing]["kind"]}, proposed as {proposed["kind"]}. Resolve with the primary source.')
            if resources[existing]['kind'] == 'paper':
                continue
            resources[existing] = proposed
        else:
            resources.append(proposed)
    technical = details.pop('technical')
    details.pop('evidence')
    details.pop('uncertainties')
    core = {k: v for k, v in details.items() if v is not None and (k != 'datasets' or v)}
    candidate = {**paper, **core, 'resources': resources}
    errors = proposal_errors(candidate, taxonomy)
    if errors:
        uncertainties.append('Correct the proposed core classification and resources before merging.')
        uncertainties.extend(f'{error.field}: {error.message}' for error in errors)
        proposals.append(json.dumps(details, ensure_ascii=False, indent=2))
        proposals.append(json.dumps(resources, ensure_ascii=False, indent=2))
        if technical:
            proposals.append(json.dumps(technical, ensure_ascii=False, indent=2))
        return paper
    permitted = {key: value for key, value in technical.items() if key in TECHNICAL_FIELDS and value not in (None, [], {})}
    rejected = set(technical) - TECHNICAL_FIELDS
    if rejected:
        uncertainties.append('Review unsupported technical keys: ' + ', '.join(sorted(rejected)))
        proposals.append(json.dumps({key: technical[key] for key in sorted(rejected)}, ensure_ascii=False, indent=2))
    # Automated extraction is a proposal. Human reviewers may later mark a module reviewed.
    coverage = permitted.get('module_coverage')
    if isinstance(coverage, dict):
        for module in coverage.values():
            if isinstance(module, dict) and module.get('status') == 'reviewed':
                module['status'] = 'partial'
    if permitted:
        enriched = {**candidate, **permitted}
        errors = proposal_errors(enriched, taxonomy)
        if errors:
            uncertainties.append('Correct the technical-module proposal and verify each referenced object.')
            uncertainties.extend(f'{error.field}: {error.message}' for error in errors)
            proposals.append(json.dumps(permitted, ensure_ascii=False, indent=2))
        else:
            candidate = enriched
    return candidate


def make_draft(issue, root=ROOT, model=None):
    form = parse_issue(issue.get('body') or '')
    source = form.get('Primary source URL / arXiv ID', form.get('Primary source URL', ''))
    try:
        aid = canonical_arxiv(source)
    except ValueError:
        aid = None
    if not aid:
        notes = review_notes(issue, form, [], [
            'Resolve the primary source and its identity manually. Automated YAML drafting supports arXiv IDs.',
            'Check the catalog for existing identifiers and candidate titles before creating or editing a record.',
        ], draft=False)
        return None, notes
    catalog, taxonomy = load_catalog(root)
    papers = catalog['papers']
    existing = next((p for p in papers if p.get('arxiv') == aid), None)
    if existing:
        if form.get('Corrections or classification notes') or form.get('Experiment table or section'):
            notes = review_notes(issue, form, [], [
                f'Review the submitted evidence against existing record {existing["id"]} (arXiv {aid}).',
                'Prepare a targeted draft change for human review. Preserve the published facts and prior evidence.',
            ], draft=False)
            return None, notes
        raise ValueError(f'arXiv {aid} is already curated.')
    try:
        rows, _ = parse_atom(fetch('https://export.arxiv.org/api/query?' + urlencode({'id_list': aid})))
        metadata = next((row for row in rows if row['arxiv'] == aid), None)
    except (OSError, ValueError, ParseError):
        metadata = None
    if metadata is None:
        notes = review_notes(issue, form, [], [
            f'Retry primary arXiv metadata for {aid}; the automatic fetch did not return a usable record.',
            'Confirm title, authors, date and abstract before drafting YAML.',
        ], draft=False)
        return None, notes
    title_matches = [p['id'] for p in papers if normalized_title(p['title']) == normalized_title(metadata['title'])]
    identifier = 'arxiv-' + aid.replace('.', '-')
    today = date.today().isoformat()
    url = metadata['url']
    resources = [{'kind': 'paper', 'url': url, 'provenance': url}]
    issue_url = issue.get('html_url') or ''
    if not secure_url(issue_url):
        repository = json.loads((Path(root)/'data/site.json').read_text())['repository']
        issue_url = f'https://github.com/{repository}/issues/{int(issue["number"])}'
    uncertainties = ['Confirm classification, contribution type, benchmarks and resource URLs before marking verified.',
                     'Review submitted TL;DR against the original paper. Add technical modules with locatable evidence as available.']
    for match in title_matches:
        uncertainties.append(f'Check possible duplicate {match}: normalized title matches, but the stable arXiv ID differs.')
    for kind, link in submitted_links(form):
        if not secure_url(link):
            uncertainties.append(f'Review submitted {kind} link; a safe HTTPS URL is required to add it to YAML.')
            continue
        existing_resource = next((r for r in resources if r['url'] == link), None)
        if existing_resource and existing_resource['kind'] != kind:
            uncertainties.append(f'Resource type conflict for {link}: both {existing_resource["kind"]} and {kind} submitted.')
        if not existing_resource:
            resources.append({'kind': kind, 'url': link, 'provenance': issue_url,
                              'note': 'Submitted in issue; verify against the primary source.'})
    paper = {k: metadata[k] for k in ('title', 'authors', 'arxiv', 'published', 'updated', 'abstract')}
    paper.update(id=identifier, short_title=metadata['title'], date_basis='arxiv_first_submission', type='preprint',
                 summary='TODO', category='TODO', cross_categories=[], scope='TODO',
                 dimensions={d['id']: ['TODO'] for d in taxonomy['dimensions']}, collections=[], benchmarks=[],
                 benchmark_paper=False, dataset_paper=False, classic=False, classic_note='',
                 resources=resources, resources_checked=today,
                 resources_note='Draft intake date; verify all submitted resource links and release claims.',
                 verification={'status': 'draft', 'basis': 'primary_abstract', 'checked': today, 'source': url},
                 added=today, performance_note='')
    evidence = [f'{url} — {metadata["abstract"]}']
    proposals = []
    if model is not None:
        try:
            result = fact_check(metadata, form, taxonomy, model)
            evidence.extend(result.evidence)
            uncertainties.extend(result.uncertainties)
            paper = apply_proposal(paper, result, taxonomy, uncertainties, proposals)
        except Exception as exc:
            # A failed model call must not prevent an already sourced bibliography draft.
            # Exception messages can contain credentials or remote content.
            uncertainties.append(f'Automated fact check failed ({type(exc).__name__}); complete TODO fields manually.')
    else:
        uncertainties.append('Model unavailable; complete TODO fields manually.')
    return paper, review_notes(issue, form, evidence, uncertainties, draft=True, proposals=proposals)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--issue', type=Path, help='JSON containing number, title and body; defaults to ISSUE_JSON')
    parser.add_argument('--pr-body', type=Path, help='Review document path; defaults to the system temporary directory')
    args = parser.parse_args()
    issue = json.loads(args.issue.read_text() if args.issue else os.environ['ISSUE_JSON'])
    try:
        model = get_model()
    except Exception:
        model = None
    try:
        paper, notes = make_draft(issue, model=model)
    except ValueError as exc:
        paper = None
        notes = review_notes(issue, parse_issue(issue.get('body') or ''), [], [str(exc)], draft=False)
    review_path = args.pr_body
    if review_path is None:
        with tempfile.NamedTemporaryFile(prefix='cwm-paper-review-', suffix='.md', delete=False) as file:
            review_path = Path(file.name)
    review_path.write_text(notes)
    if paper:
        path = ROOT/'data/papers'/f"{paper['id']}.yaml"
        with path.open('x') as file:
            yaml.safe_dump(paper, file, allow_unicode=True, sort_keys=False)
        print(path.relative_to(ROOT))
    else:
        print('Manual review required.')
        if os.environ.get('GITHUB_STEP_SUMMARY'):
            with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as summary:
                summary.write(notes)
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
            output.write(f'draft_available={str(bool(paper)).lower()}\n')
    print(f'Review checklist: {review_path}')


if __name__ == '__main__':
    main()
