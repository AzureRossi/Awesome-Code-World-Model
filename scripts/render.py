"""Render deterministic documents and the static site from the catalog."""
import html
import json
import re
import shutil
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from catalog import ROOT
from yaml_source import decode_yaml, read_bytes
from facts import comparison_reference_issues, delivery_modes
from identifiers import identifier_index, preferred_title, primary_url, publication_links, reference_keys, resolve_reference
from schema import load_schema
from markdown import DOCUMENT_SOURCES, markdown_body

env = Environment(loader=FileSystemLoader(ROOT / 'templates'), undefined=StrictUndefined,
                  keep_trailing_newline=True, trim_blocks=True, lstrip_blocks=True)
def md(value):
    return value.replace('|', '\\|').replace('\n', ' ')


NAVIGATION = [('index', 'Discovery'), ('taxonomy', 'Taxonomy'), ('benchmarks', 'Benchmark Atlas'),
              ('data-guide', 'Data guide'), ('contributing', 'Contribute'), ('readme', 'README')]


def document_page(title, content, filename, repository=''):
    # Supplemental documents identify themselves in the breadcrumb, not a changing main menu.
    context_title = html.escape(title.split(' / ')[0])
    current = (f'<a class="document-current" href="{html.escape(filename, quote=True)}.html" aria-current="page">{context_title}</a>'
               if filename not in {name for name, _ in NAVIGATION} else f'<span>{context_title}</span>')
    body = markdown_body(content, DOCUMENT_SOURCES.get(filename, 'README.md'), repository)
    headings = []
    used_ids = set(re.findall(r'\bid="([^"]+)"', body))

    def heading_anchor(match):
        level, content = match.groups()
        label = html.unescape(re.sub(r'<[^>]+>', '', content))
        slug = re.sub(r'[^\w-]+', '-', label.lower()).strip('-') or 'section'
        anchor = slug
        number = 2
        while anchor in used_ids:
            anchor = f'{slug}-{number}'
            number += 1
        used_ids.add(anchor)
        if level == '2':
            headings.append((anchor, label))
        # GitHub's Markdown slugs can differ from the site's existing slugs
        # (for example, an ampersand between spaces). Support both forms.
        github_slug = re.sub(r'[^\w -]', '', label.lower()).replace(' ', '-')
        alias = ''
        if github_slug and github_slug not in used_ids:
            used_ids.add(github_slug)
            alias = f'<div id="{github_slug}"></div>'
        return alias + f'<h{level} id="{anchor}">{content}</h{level}>'

    body = re.sub(r'<h([2-6])>(.*?)</h\1>', heading_anchor, body)
    toc = ''
    if len(headings) >= 4:
        entries = ''.join(f'<a href="#{html.escape(anchor, quote=True)}">{html.escape(label)}</a>' for anchor, label in headings)
        toc = f'''<aside class="document-toc" aria-label="Table of contents">
<div class="toc-desktop"><p class="eyebrow">ON THIS PAGE</p><nav aria-label="Sections">{entries}</nav></div>
<details class="toc-mobile"><summary>On this page</summary><nav aria-label="Sections">{entries}</nav></details>
</aside>'''
    return env.get_template('document.html.j2').render(title=title, current=current, toc=toc, body=body,
        navigation=NAVIGATION, current_page=filename, GITHUB='https://github.com/'+repository if repository else 'readme.html')


env.filters['md'] = md
env.filters['primary_url'] = primary_url
env.filters['preferred_title'] = preferred_title
env.filters['publication_links'] = publication_links


def object_anchor(kind, paper_id, object_id):
    """Paper and local IDs are permanent; double hyphen separates the keys."""
    return f'{kind}-{paper_id}--{object_id}'


def curation_nodes(nodes, direction=None, depth=0):
    """Walk the canonical node order and carry inherited direction."""
    for node in nodes:
        effective_direction = node.get('direction') or direction
        yield node, effective_direction, depth
        yield from curation_nodes(node['children'], effective_direction, depth + 1)


def document_curation(curation, by_id):
    """Resolve selected objects without storing paper metadata in the curation source."""
    tabs = []
    for tab in curation['tabs']:
        nodes = []
        for node, direction, depth in curation_nodes(tab['nodes']):
            entries = []
            for member in node['members']:
                paper = by_id[member['paper']]
                anchor = f"#paper-{paper['id']}"
                title = paper['short_title']
                for kind in ('benchmark', 'dataset'):
                    if kind not in member:
                        continue
                    fact = next(row for row in paper[kind+'s'] if row['id'] == member[kind])
                    anchor = ('docs/benchmarks.md#' if kind == 'benchmark' else '#') + object_anchor(kind, paper['id'], fact['id'])
                    title = fact['name']
                entries.append({'title': title, 'link': anchor, 'reason': member['reason']})
            nodes.append({**node, 'heading': '#' * min(4+depth, 6), 'direction': direction, 'entries': entries})
        tabs.append({**tab, 'nodes': nodes})
    return tabs


def protocol_groups(papers, curation):
    """Partition protocols by their exact object membership, preserving unselected protocols."""
    directions = {}
    for tab in curation['tabs']:
        if tab['id'] != 'benchmarks':
            continue
        for node, direction, _ in curation_nodes(tab['nodes']):
            if direction not in ('generation', 'understanding'):
                continue
            for member in node['members']:
                if 'benchmark' in member:
                    directions.setdefault((member['paper'], member['benchmark']), set()).add(direction)
    groups = [
        ('Generation', {'generation'}, []),
        ('Understanding', {'understanding'}, []),
        ('Cross-direction', {'generation', 'understanding'}, []),
        ('Discovery-only protocols', set(), []),
    ]
    for paper in papers:
        for fact in paper.get('benchmarks', []):
            key = (paper['id'], fact['id'])
            selected = directions.get(key, set())
            rows = next(rows for _, supported, rows in groups if supported == selected)
            rows.append({'paper':paper, 'protocol':fact, 'anchor':object_anchor('benchmark', *key)})
    return [{'title': title, 'rows': rows} for title, _, rows in groups if rows]


def view_model(catalog, vocabularies, repository):
    papers = catalog['papers']
    curation = catalog['curation']
    site = json.loads((ROOT / 'data/site.json').read_text())
    news = decode_yaml(read_bytes(ROOT / 'data/news.yaml'))[1]['news']
    site_url = f'https://{repository.split("/")[0].lower()}.github.io/{repository.split("/")[1]}/' if repository else './'
    benchmarks = sum(len(p.get('benchmarks', [])) for p in papers)
    datasets = sum(len(p.get('datasets', [])) for p in papers)
    by_id = {p['id']: p for p in papers}
    return dict(catalog=catalog, papers=papers, vocabularies=vocabularies, curation=curation, news=news,
                citation=site['citation'], navigation=NAVIGATION, current_page='index', SITE_URL=site_url, GITHUB='https://github.com/'+repository if repository else 'readme.html',
                PAPERS=len(papers), BENCHMARKS=benchmarks, DATASETS=datasets,
                CODE=sum(any(r['kind']=='code' for r in p.get('resources', [])) for p in papers), UPDATED=catalog['curated_at'],
                STATS=f"<b>{len(papers)} papers &amp; projects</b> · <b>{benchmarks} benchmark protocols</b> · <b>{datasets} datasets</b><br>Collection updated {catalog['curated_at']}",
                recent=sorted((p for p in papers if p['published']), key=lambda p: (p['published'],p['id']), reverse=True)[:20],
                curation_tabs=document_curation(curation, by_id),
                protocol_groups=protocol_groups(papers, curation), object_anchor=object_anchor)


def render_documents(view):
    return {ROOT/'README.md':env.get_template('README.md.j2').render(**view),
            ROOT/DOCUMENT_SOURCES['benchmarks']:env.get_template('benchmarks.md.j2').render(**view)}


def linked_row(paper, fact, identities):
    """Expose source and resolved target without changing the source reference."""
    row = {key: fact[key] for key in ('label', 'reference', 'evidence', 'result_source') if key in fact}
    row['source_id'] = paper['id']
    target = resolve_reference(fact.get('reference', {}), identities['by_external'])
    if target == paper['id'] and fact.get('kind') != 'ablation':
        raise ValueError(f'External reference points to its source: {target}')
    if target and target != paper['id']:
        row['target_id'] = target
    return row


def comparison_index(papers, coverage, identities=None):
    """Index reported experimental comparisons by target, aliases and suite."""
    identities = identities if identities is not None else identifier_index(papers)
    issues = list(comparison_reference_issues(papers, identities['by_external']))
    if issues:
        raise ValueError(f'{issues[0][0]}: {issues[0][1]}: {issues[0][3]}')
    entries, by_reference, by_target, by_suite = [], {}, {}, {}
    for paper in sorted(papers, key=lambda p: p['id']):
        for evaluation in paper.get('evaluations', []):
            for comparison in evaluation.get('comparisons', []):
                row = linked_row(paper, comparison, identities)
                row.update({key: evaluation[key] for key in ('suite', 'version', 'task', 'split', 'protocol') if key in evaluation})
                row.update(kind=comparison.get('kind', 'comparison'),
                           evidence=comparison.get('evidence', evaluation['evidence']),
                           evaluation_evidence=evaluation['evidence'])
                position = len(entries)
                entries.append(row)
                if row['kind'] != 'comparison':
                    continue
                keys = set(reference_keys(comparison.get('reference', {})))
                if target := row.get('target_id'):
                    by_target.setdefault(target, []).append(position)
                    keys.update(identities['by_id'][target])
                    keys.add(f'id:{target}')
                for key in sorted(keys):
                    by_reference.setdefault(key, []).append(position)
                if 'suite' in row:
                    by_suite.setdefault(row['suite'], []).append(position)
    if not entries:
        return None
    return {'paper_count': len(papers), 'source_count': len({row['source_id'] for row in entries if row['kind'] == 'comparison'}),
            'module_coverage': coverage.get('evaluations', {}), 'entries': entries,
            'by_reference': dict(sorted(by_reference.items())), 'by_target': dict(sorted(by_target.items())),
            'by_suite': dict(sorted(by_suite.items()))}


def benchmark_usage(papers):
    """Text lookup by exact reported name, without inferring object identity."""
    usage = {}
    for paper in papers:
        for entries, field, role in ((paper.get('benchmarks', []), 'name', 'defined_by'),
                                     (paper.get('evaluations', []), 'suite', 'evaluated_by')):
            for entry in entries:
                if name := entry.get(field):
                    usage.setdefault(name, {'defined_by': set(), 'evaluated_by': set()})[role].add(paper['id'])
    return {name: {role: sorted(ids) for role, ids in groups.items()} for name, groups in sorted(usage.items())}


def research_objects(papers):
    """Expose stable compound keys and evidence-backed uses of specific objects."""
    objects = {kind: {} for kind in ('benchmarks', 'datasets')}
    for paper in papers:
        paper_id = paper['id']
        for kind, entries in objects.items():
            singular = kind[:-1]
            for row in paper.get(kind, []):
                key = (paper_id, row['id'])
                entries[key] = {'paper':paper_id, singular:row['id'], 'name':row['name'],
                    'detail_url':f'papers/{paper_id}.json',
                    'static_url': ('benchmarks.html#' if singular == 'benchmark' else 'readme.html#') + object_anchor(singular, *key)}
    for paper in papers:
        for evaluation in paper.get('evaluations', []):
            for kind, refs in (('benchmarks', [evaluation['protocol']] if 'protocol' in evaluation else []),
                               ('datasets', evaluation.get('dataset_refs', []))):
                for ref in refs:
                    target = objects[kind][(ref['paper'], ref[kind[:-1]])]
                    use = {'paper':paper['id'], 'evidence':evaluation['evidence']}
                    use.update({k:evaluation[k] for k in ('suite','version','task','split') if k in evaluation})
                    target.setdefault('evaluated_by', []).append(use)
    return {kind: list(entries.values()) for kind, entries in objects.items()}


def machine_files(catalog, vocabularies):
    """Publish a lightweight discovery index and complete records.

    The index deliberately contains no free-text abstracts. Use the bulk or
    per-paper records for exact text searches and linked-object predicates.
    """
    fields = ('id', 'title', 'short_title', 'authors', 'published',
              'date_basis', 'scope', 'dimensions')
    index, files = [], {}
    identities = identifier_index(catalog['papers'])
    for paper in catalog['papers']:
        if paper['verification']['status'] != 'verified':
            raise ValueError(f"Cannot publish unreviewed record {paper['id']}")
        identifier = paper['id']
        if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', identifier):
            raise ValueError(f'Invalid public identifier: {identifier}')
        links = {'detail_url': f'papers/{identifier}.json',
                 'page_url': f'index.html?paper={identifier}',
                 'source': paper['verification']['source']}
        entry = {k: paper[k] for k in fields if k in paper}
        entry.update(links, resource_kinds=sorted({r['kind'] for r in paper.get('resources', [])}),
                     resource_status=paper['resource_status']['status'],
                     public_data=any(d.get('access') == 'public' for d in paper.get('datasets', [])),
                     dataset_count=len(paper.get('datasets', [])),
                     benchmark_count=len(paper.get('benchmarks', [])),
                     delivery=delivery_modes(paper),
                     module_coverage=paper.get('module_coverage', {}))
        for key in ('identifiers', 'publications', 'tasks', 'author_statements', 'github_stars', 'github_star_basis', 'hf_upvotes'):
            if key in paper:
                entry[key] = paper[key]
        if 'contributions' in paper:
            entry['contributions'] = [{k: c[k] for k in ('kind', 'primary') if k in c} for c in paper['contributions']]
        index.append(entry)
        files[links['detail_url']] = {**links, 'paper': paper}
    coverage = catalog.get('module_coverage', {})
    objects = research_objects(catalog['papers'])
    files['index.json'] = {'curated_at': catalog['curated_at'],
                           'paper_count': len(index),
                           'benchmark_count': len(objects['benchmarks']),
                           'dataset_count': len(objects['datasets']),
                           'module_coverage': coverage,
                           'papers': index, 'identifiers': identities,
                           'objects': objects,
                           'curation_index': 'curation.json',
                           'vocabularies': 'vocabularies.json',
                           'schema': 'schema.json',
                           'benchmark_usage': benchmark_usage(catalog['papers'])}
    if 'community_signals' in catalog:
        files['index.json']['community_signals'] = catalog['community_signals']
    relations = [{**linked_row(paper, relation, identities), 'kind': relation['kind']}
                 for paper in sorted(catalog['papers'], key=lambda p: p['id']) for relation in paper.get('relations', [])]
    if relations:
        files['index.json']['relations'] = relations
    comparisons = comparison_index(catalog['papers'], coverage, identities)
    if comparisons:
        files['comparisons.json'] = {**comparisons, 'curated_at': catalog['curated_at']}
        files['index.json']['comparison_index'] = 'comparisons.json'
    files['vocabularies.json'] = vocabularies
    files['curation.json'] = catalog['curation']
    files['schema.json'] = load_schema()
    return files


def build_site(catalog, vocabularies, repository, out):
    # Check the publication boundary before writing any public artifact, including
    # when build_site is called directly by a downstream consumer.
    machine = machine_files(catalog, vocabularies)
    view = view_model(catalog, vocabularies, repository)
    documents = render_documents(view)
    for path, content in documents.items():
        path.write_text(content)
    shutil.copytree(ROOT/'site', out, dirs_exist_ok=True)
    home = env.get_template('index.html.j2').render(**view)
    payload = {**catalog, 'vocabularies':vocabularies, 'repository':repository, 'news':view['news']}
    files = {'index.html':home, 'papers.html':home,
             'catalog.js':'window.CWM_CATALOG = '+json.dumps(payload, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')+';\n',
             'papers.json':json.dumps(catalog, ensure_ascii=False, indent=2)+'\n',
             'news.json':json.dumps({'news': view['news']}, ensure_ascii=False, indent=2)+'\n',
             'llms.txt':env.get_template('llms.txt.j2').render(**view), '.nojekyll':'',
             'LICENSE':(ROOT/'LICENSE').read_text()}
    titles = {'taxonomy': 'Taxonomy', 'data-guide': 'Data guide', 'contributing': 'Contributing',
              'agent-review': 'Agent review prompt', 'readme': 'Repository guide', 'benchmarks': 'Benchmark Atlas'}
    for filename, source in DOCUMENT_SOURCES.items():
        files[filename+'.html'] = document_page(titles[filename], (ROOT/source).read_text(), filename, repository)

    for name, content in files.items():
        (out/name).write_text(content)
    details = out/'papers'
    details.mkdir(exist_ok=True)
    if 'comparisons.json' not in machine:
        (out/'comparisons.json').unlink(missing_ok=True)
    (out/'taxonomy.json').unlink(missing_ok=True)
    for path in details.glob('*.json'):
        if f'papers/{path.name}' not in machine:
            path.unlink()
    for name, content in machine.items():
        (out/name).write_text(json.dumps(content, ensure_ascii=False, indent=2)+'\n')
