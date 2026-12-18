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


def document_page(title, content, filename):
    navigation = [('index', 'Home'), ('papers', 'Papers'), ('taxonomy', 'Taxonomy'), ('research', 'Research notes'), ('contributing', 'Contribute'), ('readme', 'Repository guide')]
    links = ''.join(
        f'<a href="{name}.html"'
        + (' aria-current="page"' if name == filename else '')
        + (' id="source-link" class="source-link"' if name == 'readme' else ' class="nav-secondary"' if name not in {'index', 'papers'} else '')
        + f'>{label}</a>'
        for name, label in navigation
    )
    # Supplemental documents identify themselves in the breadcrumb, not a changing main menu.
    context_title = html.escape(title.split(' / ')[0])
    current = (f'<a class="document-current" href="{html.escape(filename, quote=True)}.html" aria-current="page">{context_title}</a>'
               if filename not in {name for name, _ in navigation} else f'<span>{context_title}</span>')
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
    return env.get_template('document.html.j2').render(title=title, links=links, current=current, toc=toc, body=body)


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
                citation=site['citation'], SITE_URL=site_url, GITHUB='https://github.com/'+repository if repository else 'readme.html',
                PAPERS=len(papers), BENCHMARKS=count, CATEGORY_COUNT=len(taxonomy['categories']),
                CODE=sum(any(r['kind']=='code' for r in p['resources']) for p in papers), UPDATED=catalog['curated_at'],
                STATS=f"<b>{len(papers)} papers &amp; projects</b> · <b>{count} benchmark suites</b> · <b>{len(taxonomy['dimensions'])} comparison dimensions</b><br>Collection updated {catalog['curated_at']}",
                recent=sorted((p for p in papers if p['published']), key=lambda p: (p['published'],p['id']), reverse=True)[:20],
                by_category=by_category, by_collection=by_collection, benchmark_entries=benchmark_entries, suites=suites,
                dataset_links={k:[paper_link(p) for p in v if not p['dataset_paper']] for k,v in by_collection.items()},
                collection_links={k:[paper_link(p) for p in v] for k,v in by_collection.items()},
                path_links={path['id']:[paper_link(by_id[i]) for i in path['papers']] for path in taxonomy['reading_paths']})


def render_documents(catalog, taxonomy, repository):
    view = view_model(catalog, taxonomy, repository)
    return {ROOT/'README.md':env.get_template('README.md.j2').render(**view),
            ROOT/'docs/BENCHMARKS.md':env.get_template('BENCHMARKS.md.j2').render(**view)}


def build_site(catalog, taxonomy, repository, out):
    view = view_model(catalog, taxonomy, repository)
    documents = render_documents(catalog, taxonomy, repository)
    for path, content in documents.items():
        path.write_text(content)
    shutil.copytree(ROOT/'site', out, dirs_exist_ok=True)
    home = env.get_template('index.html.j2').render(**view)
    payload = {**catalog, 'taxonomy':taxonomy, 'repository':repository, 'news':view['news']}
    files = {'index.html':home, 'papers.html':home,
             'catalog.js':'window.CWM_CATALOG = '+json.dumps(payload, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')+';\n',
             'papers.json':json.dumps(catalog, ensure_ascii=False, indent=2)+'\n',
             'llms.txt':env.get_template('llms.txt.j2').render(**view), '.nojekyll':'',
             'LICENSE':(ROOT/'LICENSE').read_text()}
    sources = [('taxonomy','Taxonomy / 分类说明','docs/TAXONOMY.md'),
               ('research','Research scope / 核验记录','docs/RESEARCH.md'),
               ('contributing','Contributing / 参与维护','CONTRIBUTING.md'),
               ('deployment','Deployment / 部署','docs/DEPLOYMENT.md'),
               ('crawler','Crawler / 爬虫交接','docs/CRAWLER_HANDOFF.md'),
               ('agent-review','Agent review prompt','scripts/prompts/classify.md'),
               ('topic-review','Per-paper topic review','docs/TOPIC_REVIEW.md'),
               ('design','Design system / 设计规范','DESIGN.md'),
               ('frontend','Web frontend maintenance / 前端维护','docs/FRONTEND.md'),
               ('readme','Repository guide','README.md'),
               ('benchmarks','Benchmark Atlas / 基准索引','docs/BENCHMARKS.md')]
    for filename, title, source in sources:
        files[filename+'.html'] = document_page(title, (ROOT/source).read_text(), filename)
    for name, content in files.items():
        (out/name).write_text(content)
