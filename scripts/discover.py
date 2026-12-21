#!/usr/bin/env python3
"""Local paper discovery with pagination, deduplication and candidate reports."""
import argparse
import hashlib
import json
import os
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from catalog import load_catalog, validate_catalog
from yaml_source import decode_yaml, read_bytes
from identifiers import identifier_index, normalize_identifier, paper_keys, publication_links

ROOT=Path(__file__).resolve().parents[1]
NS={'a':'http://www.w3.org/2005/Atom','o':'http://a9.com/-/spec/opensearch/1.1/'}
USER_AGENT='AwesomeCodeWorldModel/0.1 (research metadata discovery)'


def normalized_title(title):
    return re.sub(r'[^\w]+','',unicodedata.normalize('NFKC',title).casefold())


def canonical_arxiv(value):
    normalized = normalize_identifier(value, 'arxiv')
    return normalized[1] if normalized else None


def parse_atom(data):
    root=ET.fromstring(data)
    result=[]
    for e in root.findall('a:entry',NS):
        link=e.findtext('a:id',default='',namespaces=NS)
        arxiv=canonical_arxiv(link)
        if not arxiv:
            raise ValueError('arXiv returned an error entry or unsupported ID: '+link[:150])
        title=' '.join(e.findtext('a:title',default='',namespaces=NS).split())
        published=e.findtext('a:published',default='',namespaces=NS)
        if not title or not published:
            raise ValueError('arXiv entry is missing its title or first submission date')
        first_submission = date.fromisoformat(published[:10]).isoformat()
        publication = {'type': 'preprint', 'arxiv': arxiv, 'date': first_submission}
        updated = e.findtext('a:updated', default='', namespaces=NS)
        if updated:
            publication['updated'] = date.fromisoformat(updated[:10]).isoformat()
            if publication['updated'] < first_submission:
                raise ValueError('arXiv update predates the first submission')
        source_path = urllib.parse.unquote(urllib.parse.urlsplit(link).path)
        if version := re.search(r'(v[1-9][0-9]*)(?:\.pdf)?/?$', source_path):
            publication['version'] = version.group(1)
        result.append({'id':'arxiv-'+arxiv,'publications':[publication],'title':title,
            'authors':[a.findtext('a:name',default='',namespaces=NS) for a in e.findall('a:author',NS)],
            'published':first_submission,
            'abstract':e.findtext('a:summary',default='',namespaces=NS),
            'url':'https://arxiv.org/abs/'+arxiv,'source_type':'arxiv'})
    return result,int(root.findtext('o:totalResults',default=str(len(result)),namespaces=NS))


def suggest(item):
    text=(item['title']+' '+item.get('abstract','')).casefold()
    cues = [
        'software engineering', 'python execution', 'execution trace',
        'video-to-simulation', 'system identification', 'real2sim', 'real-to-sim', 'digital twin',
        'reconstruct', 'inverse graphics', 'video-to-code', 'image-to-code',
        'privileged', 'distillation', 'synthetic supervision', 'verifiable reward',
        'previsualization', 'code-to-video', 'blockout', 'revisit', 'appearance memory',
        'game generation', 'game creation', 'playtest', 'verification', 'benchmark', 'evaluation',
        'physical reasoning', 'solver generation', 'abductive', 'planning', 'monte carlo',
        'model-predictive', 'transition function', 'curriculum', 'agent learning',
        'renderer', 'rendering', 'proxy video', 'diffusion', 'persistent', 'gameplay',
        'programmable', 'playable', 'simulation', 'physics engine', 'physical world',
        '3d scene', 'scene program', '3d code', 'asset'
    ]
    hits = [term for term in cues if term in text]
    relevant=[term for term in ['code world','executable world','world program','coding agent','program synthesis','code generation','generative render'] if term in text]
    return {'matched_terms': sorted(set(relevant + hits)),
        'relevance_score': len(relevant)*3 + len(hits),
        'note': 'Keyword ranking identifies candidates for primary-source review. It establishes neither facts, inclusion nor taxonomy membership.'}


def merge_candidates(existing, incoming, curated, today):
    known = identifier_index(curated)['by_external']
    draft_ids = {paper['id'] for paper in curated if paper.get('verification', {}).get('status') == 'draft'}
    result = deepcopy(existing)
    by_key = {}
    by_candidate = {}
    by_id = {}

    def register(candidate):
        by_candidate[candidate.get('source_type'), candidate['id']] = candidate
        by_id[candidate['id']] = candidate
        for key in paper_keys(candidate):
            by_key.setdefault(key, set()).add(candidate['id'])

    for candidate in result:
        register(candidate)
    counts = {'new': 0, 'updated': 0, 'already_curated': 0, 'already_drafted': 0, 'duplicates': 0}

    def possible_matches(item):
        title = normalized_title(item['title'])
        url = item['url'].rstrip('/').lower()
        matches = []
        for paper in [*curated, *result]:
            if paper['id'] == item['id']:
                continue
            urls = [r['url'] for r in paper.get('resources', [])] + publication_links(paper)
            if paper.get('url'):
                urls.append(paper['url'])
            if normalized_title(paper['title']) == title or any(link.rstrip('/').lower() == url for link in urls):
                matches.append(paper['id'])
        return sorted(set(matches))

    for item in incoming:
        keys = paper_keys(item)
        known_ids = {known[key] for key in keys if key in known}
        if keys and all(key in known for key in keys) and len(known_ids) == 1:
            field = 'already_drafted' if known_ids <= draft_ids else 'already_curated'
            counts[field] += 1
            continue
        candidate_ids = set().union(*(by_key.get(key, set()) for key in keys))
        exact_source = by_candidate.get((item.get('source_type'), item['id']))
        old = by_id[next(iter(candidate_ids))] if len(candidate_ids) == 1 and not known_ids else None
        if not keys:
            old = exact_source
        if old:
            retained = set(paper_keys(old)) | set(keys)
            incoming_publication = next(iter(item.get('publications', [])), {})
            incoming_arxiv = canonical_arxiv(incoming_publication.get('arxiv'))
            old_publication = next((record for record in old.get('publications', [])
                                    if incoming_arxiv and canonical_arxiv(record.get('arxiv')) == incoming_arxiv), {})
            old_updated = old_publication.get('updated') or old.get('repository_updated', '')
            incoming_updated = incoming_publication.get('updated') or item.get('repository_updated', '')
            changed = (old_updated != incoming_updated or
                       any(old.get(k) != item.get(k) for k in ('title', 'abstract', 'authors', 'published')) or
                       any(incoming_publication.get(k) != old_publication.get(k) for k in ('date', 'version')))
            old_version = re.fullmatch(r'v([1-9][0-9]*)', old_publication.get('version', ''))
            incoming_version = re.fullmatch(r'v([1-9][0-9]*)', incoming_publication.get('version', ''))
            older_version = old_version and incoming_version and int(incoming_version[1]) < int(old_version[1])
            if changed and not older_version and incoming_updated >= old_updated and old.get('source_type') == item.get('source_type'):
                preserve = {'id','status','decision_reason','discovered_at','reviewed_at',
                            'identifiers','publications','url','related_urls'}
                old.update({key:value for key,value in item.items() if key not in preserve})
                if old_publication:
                    for field in ('date', 'updated', 'version'):
                        if field in incoming_publication:
                            old_publication[field] = incoming_publication[field]
                old['suggestion'] = suggest(item)
            else:
                changed = False
            added = retained - set(paper_keys(old))
            for key in sorted(added):
                kind, value = key.split(':', 1)
                old.setdefault('identifiers', {}).setdefault(kind, []).append(value)
            if item['url'] != old['url']:
                links = set(old.get('related_urls', [])) | {item['url']}
                if links != set(old.get('related_urls', [])):
                    old['related_urls'] = sorted(links)
                    changed = True
            register(old)
            counts['updated' if changed or added else 'duplicates'] += 1
            continue
        matches = set(possible_matches(item)) | known_ids | candidate_ids
        if exact_source:
            # A conflicting source ID is a review candidate, never an overwrite.
            review = sorted(set(exact_source.get('review_identifiers', [])) | set(keys))
            possible = sorted((set(exact_source.get('possible_matches', [])) | matches) - {exact_source['id']})
            changed = review != exact_source.get('review_identifiers', []) or possible != exact_source.get('possible_matches', [])
            exact_source.update(review_identifiers=review, possible_matches=possible)
            counts['updated' if changed else 'duplicates'] += 1
            continue
        candidate = {**item, 'status':'pending', 'discovered_at':today, 'suggestion':suggest(item)}
        if matches:
            candidate['possible_matches'] = sorted(matches)
        result.append(candidate)
        register(candidate)
        counts['new'] += 1
    result.sort(key=lambda p:(p['discovered_at'],p['id']), reverse=True)
    return result, counts


def fetch(url, retries=3, opener=urllib.request.urlopen, sleep=time.sleep):
    headers={'User-Agent':USER_AGENT,'Accept':'application/atom+xml, application/json'}
    if urllib.parse.urlparse(url).hostname=='api.github.com' and os.environ.get('GITHUB_TOKEN'):
        headers['Authorization']='Bearer '+os.environ['GITHUB_TOKEN']
    for attempt in range(retries):
        try:
            with opener(urllib.request.Request(url,headers=headers),timeout=40) as response:
                return response.read()
        except (urllib.error.URLError,TimeoutError,OSError) as error:
            if attempt==retries-1:raise
            if isinstance(error,urllib.error.HTTPError) and error.code not in {403,429,500,502,503,504}:raise
            sleep(min(30,3*2**attempt))


def atomic_json(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
    tmp.replace(path)


def arxiv_pages(query, page_size):
    rows = []
    total = None
    while total is None or len(rows) < total:
        if rows:
            time.sleep(3.1)
        url = 'https://export.arxiv.org/api/query?' + urllib.parse.urlencode({
            'search_query':query, 'start':len(rows), 'max_results':page_size,
            'sortBy':'submittedDate', 'sortOrder':'descending'})
        page, total = parse_atom(fetch(url))
        if not page:
            break
        rows.extend(page)
    return rows, total


def github_pages(query):
    rows = []
    total = None
    incomplete = False
    for page in range(1, 11):  # Search API exposes at most 1000 results.
        url = 'https://api.github.com/search/repositories?' + urllib.parse.urlencode({
            'q':query, 'per_page':100, 'page':page, 'sort':'updated'})
        result = json.loads(fetch(url))
        total = result['total_count']
        incomplete |= result.get('incomplete_results', False)
        for r in result['items']:
            rows.append({'id':'github-'+hashlib.sha256(r['full_name'].casefold().encode()).hexdigest()[:16],
                         'title':r['name'].replace('-',' '),'authors':[],'published':None,
                         'repository_updated':r['pushed_at'][:10],'abstract':r.get('description') or '',
                         'url':r['html_url'],'source_type':'github','repository_created':r['created_at'][:10]})
        if not result['items'] or len(rows) >= min(total, 1000):
            break
    return rows, total, incomplete


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--days', type=int)
    parser.add_argument('--fixture', type=Path, help='Offline arXiv Atom fixture')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--skip-github', action='store_true')
    args = parser.parse_args()
    catalog, taxonomy = load_catalog(ROOT)
    errors = validate_catalog(catalog, taxonomy, allow_draft=True)
    if errors:
        parser.error(f'Invalid catalog: {errors[0].file}: {errors[0].field}: {errors[0].message}')
    _, config = decode_yaml(read_bytes(ROOT/'data/discovery.yaml'))
    now = datetime.now(timezone.utc)
    days = args.days if args.days is not None else config['lookback_days']
    if days < 1:
        parser.error('--days must be positive')
    since = now - timedelta(days=days)
    incoming, sources = [], []

    def collect(source, query, operation):
        try:
            result = operation()
            rows, total = result[:2]
            incoming.extend(rows)
            sources.append({'source':source,'query':query,'ok':True,'returned':len(rows),
                            'total':total,'truncated':total>len(rows) or (len(result)>2 and result[2])})
        except (OSError, ValueError, ET.ParseError, KeyError) as error:
            sources.append({'source':source,'query':query,'ok':False,'error':str(error)})

    if args.fixture:
        collect('fixture', str(args.fixture), lambda:parse_atom(args.fixture.read_bytes()))
    else:
        for i, query in enumerate(config['arxiv_queries']):
            if i:
                time.sleep(3.1)
            full = f'({query}) AND submittedDate:[{since:%Y%m%d}0000 TO {now:%Y%m%d}2359]'
            collect('arxiv',full,lambda:arxiv_pages(full,config['max_results_per_query']))
        if not args.skip_github:
            for query in config['github_queries']:
                full = query+f' created:>={since:%Y-%m-%d}'
                collect('github',full,lambda:github_pages(full))
    succeeded = sum(s['ok'] for s in sources)
    candidates, counts = merge_candidates([], incoming, catalog['papers'], now.date().isoformat())
    report = {'run_at':now.isoformat(),'status':'ok' if succeeded==len(sources) else 'partial' if succeeded else 'failed',
              'sources':sources,'counts':counts,'candidates':candidates}
    if args.output:
        atomic_json(args.output, report)
    else:
        print(json.dumps(report,ensure_ascii=False,indent=2))
    return 0 if succeeded else 1


if __name__ == '__main__':
    raise SystemExit(main())
