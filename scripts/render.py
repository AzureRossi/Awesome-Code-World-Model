"""Render deterministic documents and the static site from the catalog."""
import html
import json
import re
import shutil
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from catalog import ROOT
from markdown import markdown_body

env = Environment(loader=FileSystemLoader(ROOT / 'templates'), undefined=StrictUndefined,
                  keep_trailing_newline=True, trim_blocks=True, lstrip_blocks=True)
def md(value):
    return value.replace('|', '\\|').replace('\n', ' ')


def category_entries(papers, category_id):
    """参考清单式顺序：本类代表作置顶，其余按首次提交日期倒序；包含交叉分类。"""
    selected = [p for p in papers if p['category'] == category_id or category_id in p['cross_categories']]
    return sorted(selected, key=lambda p:(p['classic'] and p['category'] == category_id, p['published'] or '', p['id']), reverse=True)


def collection_entries(papers, collection_id):
    return sorted([p for p in papers if collection_id in p['collections']],
                  key=lambda p:(p['classic'], p['published'] or '', p['id']), reverse=True)


NAVIGATION = [('index', 'Papers'), ('benchmarks', 'Benchmarks'), ('taxonomy', 'Taxonomy'),
              ('research', 'Research notes'), ('contributing', 'Contribute'), ('readme', 'README')]


def document_page(title, content, filename, repository=''):
    # Supplemental documents identify themselves in the breadcrumb, not a changing main menu.
    context_title = html.escape(title.split(' / ')[0])
    current = (f'<a class="document-current" href="{html.escape(filename, quote=True)}.html" aria-current="page">{context_title}</a>'
               if filename not in {name for name, _ in NAVIGATION} else f'<span>{context_title}</span>')
    body = markdown_body(content)
    headings = []
    used_ids = set(re.findall(r'\bid="([^"]+)"', body))

    def heading_anchor(match):
        label = html.unescape(re.sub(r'<[^>]+>', '', match[1]))
        slug = re.sub(r'[^\w-]+', '-', label.lower()).strip('-') or 'section'
        anchor = slug
        number = 2
        while anchor in used_ids:
            anchor = f'{slug}-{number}'
            number += 1
        used_ids.add(anchor)
        headings.append((anchor, label))
        return f'<h2 id="{anchor}">{match[1]}</h2>'

    body = re.sub(r'<h2>(.*?)</h2>', heading_anchor, body)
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


def view_model(catalog, taxonomy, repository):
    papers = catalog['papers']
    site = json.loads((ROOT / 'data/site.json').read_text())
    news = json.loads((ROOT / 'data/news.json').read_text())['news']
    site_url = f'https://{repository.split("/")[0].lower()}.github.io/{repository.split("/")[1]}/' if repository else './'
    count = sum(len(p['benchmarks']) for p in papers)
    by_category = {c['id']: category_entries(papers, c['id']) for c in taxonomy['categories']}
    by_collection = {c['id']: collection_entries(papers, c['id']) for c in taxonomy['collections']}
    by_id = {p['id']: p for p in papers}

    def paper_link(p):
        return f"[{md(p['short_title'])}]({p['verification']['source']})"

    listed = set()
    benchmark_entries, suites = {}, {}
    for group in taxonomy['collections']:
        if group['section'] != 'benchmarks':
            continue
        key = group['id']
        entries = [p for p in by_collection[key] if p['benchmark_paper'] and p['id'] not in listed]
        listed.update(p['id'] for p in entries)
        benchmark_entries[key] = entries
        suites[key] = [f"[{md(b['name'])}]({b['source']})" for p in by_collection[key]
                       if not p['benchmark_paper'] for b in p['benchmarks']]
    return dict(catalog=catalog, papers=papers, taxonomy=taxonomy, news=news,
                citation=site['citation'], navigation=NAVIGATION, current_page='index', SITE_URL=site_url, GITHUB='https://github.com/'+repository if repository else 'readme.html',
                PAPERS=len(papers), BENCHMARKS=count, CATEGORY_COUNT=len(taxonomy['categories']),
                CODE=sum(any(r['kind']=='code' for r in p['resources']) for p in papers), UPDATED=catalog['curated_at'],
                STATS=f"<b>{len(papers)} papers &amp; projects</b> · <b>{count} benchmark suites</b> · <b>{len(taxonomy['dimensions'])} comparison dimensions</b><br>Collection updated {catalog['curated_at']}",
                recent=sorted((p for p in papers if p['published']), key=lambda p: (p['published'],p['id']), reverse=True)[:20],
                by_category=by_category, by_collection=by_collection, benchmark_entries=benchmark_entries, suites=suites,
                dataset_links={k:[paper_link(p) for p in v if not p['dataset_paper']] for k,v in by_collection.items()},
                collection_links={k:[paper_link(p) for p in v] for k,v in by_collection.items()},
                path_links={path['id']:[paper_link(by_id[i]) for i in path['papers']] for path in taxonomy['reading_paths']})


def render_documents(view):
    return {ROOT/'README.md':env.get_template('README.md.j2').render(**view),
            ROOT/'docs/BENCHMARKS.md':env.get_template('BENCHMARKS.md.j2').render(**view)}


def comparison_index(papers, version, coverage):
    """Reverse reported comparison facts by stable reference, never by fuzzy names."""
    identifiers = {}
    for p in papers:
        for key, value in (('arxiv', p.get('arxiv')), ('doi', p.get('doi')),
                           ('doi', p.get('publication', {}).get('doi'))):
            if value:
                identifiers.setdefault(f'{key}:{value.casefold()}', set()).add(p['id'])
    entries, by_reference, by_suite = [], {}, {}
    for p in papers:
        for evaluation in p.get('evaluations', []):
            for comparison in evaluation.get('comparisons', []):
                reference = comparison.get('reference', {})
                keys = [f'{key}:{reference[key].casefold()}' for key in ('arxiv','doi') if reference.get(key)]
                targets = set().union(*(identifiers.get(key, set()) for key in keys))
                row = {key: evaluation[key] for key in ('suite','version','task','split') if key in evaluation}
                row.update(source_id=p['id'], label=comparison['label'],
                           evidence=comparison.get('evidence', evaluation['evidence']),
                           evaluation_evidence=evaluation['evidence'])
                for key in ('reference', 'result_source'):
                    if key in comparison:
                        row[key] = comparison[key]
                if len(targets) == 1:
                    row['target_id'] = next(iter(targets))
                for key in keys:
                    by_reference.setdefault(key, []).append(len(entries))
                if 'suite' in row:
                    by_suite.setdefault(row['suite'], []).append(len(entries))
                entries.append(row)
    if not entries:
        return None
    return {**version, 'paper_count': len(papers), 'source_count': len({row['source_id'] for row in entries}),
            'module_coverage': coverage.get('evaluations', {}), 'entries': entries,
            'by_reference': by_reference, 'by_suite': by_suite}


def machine_files(catalog, taxonomy):
    """Publish a lightweight discovery index and complete, versioned records.

    The index deliberately contains no free-text abstracts. Use the bulk or
    per-paper records for exact text searches and linked-object predicates.
    """
    version = {'schema_version': catalog['schema_version'],
               'taxonomy_version': taxonomy['version']}
    fields = ('id', 'title', 'short_title', 'authors', 'arxiv', 'published',
              'date_basis', 'type', 'category', 'cross_categories', 'track',
              'scope', 'dimensions', 'collections', 'classic', 'benchmark_paper',
              'dataset_paper')
    index, files = [], {}
    for paper in catalog['papers']:
        if paper['verification']['status'] != 'verified':
            raise ValueError(f"Cannot publish unreviewed record {paper['id']}")
        identifier = paper['id']
        if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', identifier):
            raise ValueError(f'Invalid public identifier: {identifier}')
        links = {'detail_url': f'papers/{identifier}.json',
                 'page_url': f'index.html?paper={identifier}',
                 'source': paper['verification']['source']}
        entry = {k: paper[k] for k in fields}
        entry.update(links, resource_kinds=sorted({r['kind'] for r in paper['resources']}),
                     resource_status=paper['resource_status']['status'],
                     public_data=any(d.get('access') == 'public' for d in paper.get('datasets', [])),
                     dataset_count=len(paper.get('datasets', [])),
                     benchmark_count=len(paper['benchmarks']),
                     delivery=[t for t in paper.get('model', {}).get('inference_acceleration', {}).get('techniques', [])
                               if t in ('streaming', 'world_streaming')],
                     module_coverage=paper.get('module_coverage', {}))
        for key in ('doi', 'tasks', 'github_stars', 'github_star_basis', 'hf_upvotes', 'publication'):
            if key in paper:
                entry[key] = paper[key]
        if 'contributions' in paper:
            entry['contributions'] = [{k: c[k] for k in ('kind', 'primary')} for c in paper['contributions']]
        index.append(entry)
        files[links['detail_url']] = {**version, **links, 'paper': paper}
    coverage = catalog.get('module_coverage', {})
    files['index.json'] = {**version, 'curated_at': catalog['curated_at'],
                           'paper_count': len(index),
                           'module_coverage': coverage,
                           'papers': index}
    if 'community_signals' in catalog:
        files['index.json']['community_signals'] = catalog['community_signals']
    comparisons = comparison_index(catalog['papers'], version, coverage)
    if comparisons:
        files['comparisons.json'] = {**comparisons, 'curated_at': catalog['curated_at']}
        files['index.json']['comparison_index'] = 'comparisons.json'
    files['taxonomy.json'] = taxonomy
    files['schema.json'] = json.loads((ROOT/'schema/paper.schema.json').read_text())
    return files


def build_site(catalog, taxonomy, repository, out):
    # Check the publication boundary before writing any public artifact, including
    # when build_site is called directly by a downstream consumer.
    machine = machine_files(catalog, taxonomy)
    view = view_model(catalog, taxonomy, repository)
    documents = render_documents(view)
    for path, content in documents.items():
        path.write_text(content)
    shutil.copytree(ROOT/'site', out, dirs_exist_ok=True)
    for name in ('papers.bib', 'papers.csv'):
        (out/name).unlink(missing_ok=True)
    home = env.get_template('index.html.j2').render(**view)
    payload = {**catalog, 'taxonomy':taxonomy, 'repository':repository, 'news':view['news']}
    files = {'index.html':home, 'papers.html':home,
             'catalog.js':'window.CWM_CATALOG = '+json.dumps(payload, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')+';\n',
             'papers.json':json.dumps(catalog, ensure_ascii=False, indent=2)+'\n',
             'llms.txt':env.get_template('llms.txt.j2').render(**view), '.nojekyll':'',
             'LICENSE':(ROOT/'LICENSE').read_text()}
    sources = [('taxonomy','Taxonomy','docs/TAXONOMY.md'),
               ('research','Research scope and review history','docs/RESEARCH.md'),
               ('contributing','Contributing','CONTRIBUTING.md'),
               ('deployment','Deployment','docs/DEPLOYMENT.md'),
               ('crawler','Paper discovery and audits','docs/CRAWLER_HANDOFF.md'),
               ('agent-review','Agent review prompt','scripts/prompts/classify.md'),
               ('topic-review','Per-paper topic review','docs/TOPIC_REVIEW.md'),
               ('design','Design system','DESIGN.md'),
               ('frontend','Web frontend maintenance','docs/FRONTEND.md'),
               ('readme','Repository guide','README.md'),
               ('benchmarks','Benchmark Atlas','docs/BENCHMARKS.md')]
    for filename, title, source in sources:
        files[filename+'.html'] = document_page(title, (ROOT/source).read_text(), filename, repository)
    for name, content in files.items():
        (out/name).write_text(content)
    details = out/'papers'
    details.mkdir(exist_ok=True)
    if 'comparisons.json' not in machine:
        (out/'comparisons.json').unlink(missing_ok=True)
    for path in details.glob('*.json'):
        if f'papers/{path.name}' not in machine:
            path.unlink()
    for name, content in machine.items():
        (out/name).write_text(json.dumps(content, ensure_ascii=False, indent=2)+'\n')
