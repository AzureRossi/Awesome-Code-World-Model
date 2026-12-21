import json
import re
import yaml

from catalog import ROOT
from markdown import inline_markdown, markdown_body, safe_readme_html
from render import build_site, curation_nodes, document_page, env, object_anchor, render_documents, view_model


def test_build_is_deterministic_and_exports_all_records(catalog_data, built_site):
    c,t = catalog_data
    repository = json.loads((ROOT/'data/site.json').read_text())['repository']
    view = view_model(c,t,repository)
    docs = render_documents(view)
    assert docs == render_documents(view_model(c,t,repository))
    assert all(path.read_text()==content for path,content in docs.items())
    assert json.loads((built_site/'papers.json').read_text()) == c
    payload = (built_site/'catalog.js').read_text().removeprefix('window.CWM_CATALOG = ').removesuffix(';\n')
    assert json.loads(payload)['vocabularies'] == t
    assert json.loads(payload)['curation'] == c['curation']
    source_news = yaml.safe_load((ROOT/'data/news.yaml').read_text())
    assert json.loads((built_site/'news.json').read_text()) == source_news
    assert json.loads(payload)['news'] == source_news['news']
    dates = [entry['date'] for entry in source_news['news']]
    assert dates == sorted(dates, reverse=True)
    for entry in source_news['news']:
        line = f"{entry['icon']} **[{entry['date']}] {entry['title']}** — {entry['body']}"
        assert docs[ROOT/'README.md'].count(line) == 1
    assert (built_site/'llms.txt').exists()
    assert f"{view['SITE_URL']}news.json" in (built_site/'llms.txt').read_text()
    assert len((built_site/'llms.txt').read_text().splitlines()) <= 100
    assert not (built_site/'papers.bib').exists()
    assert not (built_site/'papers.csv').exists()


def test_generated_navigation_and_current_page(built_site):
    expected=[('index.html','Discovery'),('index.html?mode=taxonomy','Taxonomy'),('benchmarks.html','Benchmark Atlas'),
              ('data-guide.html','Data guide'),('contributing.html','Contribute'),('readme.html','README')]
    for path in built_site.glob('*.html'):
        doc = path.read_text()
        navigation = re.search(r'<nav class="[^"]+" aria-label="Main navigation">(.*?)</nav>',doc,re.S).group(1)
        actual = re.findall(r'<a[^>]*href="([^"]+)"[^>]*>([^<]+)</a>',navigation)
        links = list(expected)
        if path.stem == 'taxonomy':
            links[1] = ('taxonomy.html', 'Taxonomy')
        assert actual[:-1] == links
        assert actual[-1][1] == 'GitHub'
        assert doc.count('aria-current="page"') == 1
        assert '<html lang="en"' in doc
        if path.stem in ('index','papers'):
            assert 'href="index.html" aria-current="page"' in doc
            assert 'id="taxonomy-tree"' in doc
            assert '{{' not in doc
            footer = doc.split('<footer',1)[1]
            for target in ['taxonomy.html','data-guide.html','contributing.html']:
                assert f'href="{target}"' in footer
            for button in ['export-bib','export-csv','github-link']:
                assert f'id="{button}"' in footer
            for control in ['search','filter-dialog','completions','paper-list','month-nav','detail-dialog','compare-dialog','taxonomy-tree']:
                assert f'id="{control}"' in doc
            assert re.findall(r'<script src="([^"]+)"',doc) == ['catalog.js','identity.js','query.js','views.js','app.js']
        else:
            assert f'href="{path.name}" aria-current="page"' in doc
    assert 'id="maintenance"' in (built_site/'contributing.html').read_text()
    assert {p.stem for p in built_site.glob('*.html')} == {'index','papers','taxonomy','benchmarks','data-guide','contributing','agent-review','readme'}


def test_long_documents_have_unique_linked_section_anchors():
    doc = document_page('Example','# Title\n\n## Same\n\n## Same\n\n## Third\n\n## Fourth\n','example')
    for anchor in ['same','same-2','third','fourth']:
        assert doc.count(f'id="{anchor}"') == 1
        assert doc.count(f'href="#{anchor}"') == 2
    assert 'class="toc-mobile"' in doc
    assert 'class="document-toc"' not in document_page('Short','## One heading\n','short')


def test_static_discovery_keeps_every_record_and_curated_members(catalog_data, built_site):
    rendered = (ROOT/'README.md').read_text()
    papers = catalog_data[0]['papers']
    entry = env.get_template('entry.md.j2').module.entry
    discovery = rendered.split('<a id="discovery"></a>',1)[1]
    for p in papers:
        assert discovery.count(f'<a id="paper-{p["id"]}"></a>') == 1
        assert f'{entry(p)} · [Record]' in discovery
        for d in p.get('datasets', []):
            assert discovery.count(f'<a id="{object_anchor("dataset", p["id"], d["id"])}"></a>') == 1
    curation = catalog_data[0]['curation']
    assert {p['id'] for p in papers} - set(curation['reverse'])
    for tab in curation['tabs']:
        for node, _, _ in curation_nodes(tab['nodes']):
            assert rendered.count(f'<a id="node-{node["id"]}"></a>') == 1
            for member in node['members']:
                kind = next((key for key in ('benchmark','dataset') if key in member), None)
                anchor = f'paper-{member["paper"]}' if kind is None else object_anchor(kind, member['paper'], member[kind])
                assert f'#{anchor})' in rendered
    body = markdown_body(rendered)
    anchors = re.findall(r'id="([a-z0-9-]+)"',body)
    assert len(anchors)==len(set(anchors))
    assert set(re.findall(r'href="#([a-z0-9-]+)"',body))<=set(anchors)
    assert body.count('<details>')==body.count('</details>')
    assert '<summary>Earlier collection updates</summary>' in body
    assert {path.name for path in (ROOT/'docs').iterdir()} == {'taxonomy.md', 'data-guide.md', 'benchmarks.md'}
    protocols = sum(len(p.get('benchmarks', [])) for p in papers)
    benchmarks = (ROOT/'docs/benchmarks.md').read_text()
    rows = sum(line.startswith('| <a id="benchmark-') for line in benchmarks.splitlines())
    assert f'{protocols} protocols' in benchmarks
    assert rows == protocols
    assert {object_anchor('benchmark', p['id'], b['id']) for p in papers for b in p.get('benchmarks', [])} == set(re.findall(r'<a id="(benchmark-[^"]+)"></a>', benchmarks))
    assert 'SimCode4D' in (ROOT/'docs/benchmarks.md').read_text()
    assert 'CombatStateBench' in rendered


def test_dates_and_safe_markup(catalog_data):
    papers = {p['id']:p for p in catalog_data[0]['papers']}
    entry = env.get_template('entry.md.j2').module.entry
    assert papers['streaming-cwm']['published'] is None
    assert entry(papers['streaming-cwm']).startswith('[Date TBC]')
    for identifier, published in [('harmony','2026-09-22'),('vibeworlding','2026-08-15')]:
        p=papers[identifier]
        assert p['published']==published
        assert entry(p,recent=True,update_date='2026-10-21').startswith('[2026-10-21]')
        assert entry(p).startswith('['+published[:7]+']')
        assert entry(p,recent=True).startswith('['+published+']')
    rendered = inline_markdown(entry(papers['code-world-model']))
    assert '<a href="https://arxiv.org/abs/2608.25927">' in rendered
    rendered = safe_readme_html('<div onclick="bad()"><img src="site/banner.svg" onerror="bad()"><a href="javascript:bad()">bad</a></div>')
    assert not any(x in rendered for x in ('onclick','onerror','javascript:'))
    assert 'src="banner.svg"' in rendered


def test_generated_local_links_resolve(built_site):
    from html.parser import HTMLParser
    from urllib.parse import unquote, urlsplit

    class Links(HTMLParser):
        def __init__(self):
            super().__init__()
            self.ids = []
            self.urls = []

        def handle_starttag(self, tag, attrs):
            for key, value in attrs:
                if key == 'id':
                    self.ids.append(value)
                if key in ('href', 'src') and value:
                    self.urls.append(value)

    pages = {}
    for page in built_site.glob('*.html'):
        parsed = Links()
        parsed.feed(page.read_text())
        assert len(parsed.ids) == len(set(parsed.ids)), page.name
        pages[page.name] = parsed
    repository = json.loads((ROOT/'data/site.json').read_text())['repository']
    owner, repo = repository.split('/')
    public_host = f'{owner.lower()}.github.io'
    public_prefix = f'/{repo}/'
    for name, parsed in pages.items():
        for value in parsed.urls:
            url = urlsplit(value)
            if url.netloc == public_host and url.path.startswith(public_prefix):
                target = unquote(url.path.removeprefix(public_prefix)) or 'index.html'
            elif url.scheme or url.netloc:
                continue
            else:
                target = unquote(url.path) or name
            if target == '.':
                target = 'index.html'
            assert (built_site/target).exists(), (name, value)
            if url.fragment and target in pages:
                assert unquote(url.fragment) in pages[target].ids, (name, value)


def test_document_links_and_section_anchors(built_site):
    guide = (built_site/'data-guide.html').read_text()
    contributing = (built_site/'contributing.html').read_text()
    repository = json.loads((ROOT/'data/site.json').read_text())['repository']
    assert 'href="vocabularies.json"' in guide
    assert 'href="curation.json"' in guide
    assert 'href="schema.json"' in guide
    assert 'href="benchmarks.html"' in guide
    assert 'href="contributing.html#development-and-tests"' in guide
    assert f'href="https://github.com/{repository}/tree/main/schema"' in guide
    assert f'href="https://github.com/{repository}/blob/main/.agents/skills/add-paper/SKILL.md"' in contributing
    readme = (built_site/'readme.html').read_text()
    assert 'href="papers/worldrender.json"' in readme
    assert 'href="index.html?mode=taxonomy' in readme
    for filename, anchors in {
        'taxonomy': ['1-two-directions-by-research-objective'],
        'benchmarks': ['interpret-protocol-use'],
    }.items():
        page = (built_site/f'{filename}.html').read_text()
        for anchor in anchors:
            assert f'id="{anchor}"' in page, (filename, anchor)


def test_rebuild_updates_generated_details_and_preserves_unrelated_files(tmp_path, catalog_data):
    unrelated = tmp_path/'unrelated.txt'
    unrelated.write_text('Keep user files')
    details = tmp_path/'papers'
    details.mkdir()
    (details/'stale-record.json').write_text('{}')
    repository = json.loads((ROOT/'data/site.json').read_text())['repository']
    build_site(*catalog_data, repository, tmp_path)
    assert not (details/'stale-record.json').exists()
    before = {p.relative_to(tmp_path): p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    build_site(*catalog_data, repository, tmp_path)
    assert before == {p.relative_to(tmp_path): p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    assert unrelated.read_text() == 'Keep user files'
