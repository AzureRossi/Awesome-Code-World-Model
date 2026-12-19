import json
import re
from collections import Counter

from catalog import ROOT
from markdown import inline_markdown, markdown_body, safe_readme_html
from render import build_site, document_page, env, render_documents, view_model


def test_build_is_deterministic_and_exports_all_records(catalog_data, built_site):
    c,t = catalog_data
    repository = json.loads((ROOT/'data/site.json').read_text())['repository']
    docs = render_documents(view_model(c,t,repository))
    assert docs == render_documents(view_model(c,t,repository))
    assert all(path.read_text()==content for path,content in docs.items())
    assert json.loads((built_site/'papers.json').read_text()) == c
    payload = (built_site/'catalog.js').read_text().removeprefix('window.CWM_CATALOG = ').removesuffix(';\n')
    assert json.loads(payload)['taxonomy'] == t
    assert (built_site/'llms.txt').exists()
    assert len((built_site/'llms.txt').read_text().splitlines()) <= 100
    assert not (built_site/'papers.bib').exists()
    assert not (built_site/'papers.csv').exists()


def test_generated_navigation_and_current_page(built_site):
    expected=[('index.html','Papers'),('benchmarks.html','Benchmarks'),('taxonomy.html','Taxonomy'),
              ('research.html','Research notes'),('contributing.html','Contribute'),('readme.html','README')]
    for path in built_site.glob('*.html'):
        doc = path.read_text()
        navigation = re.search(r'<nav class="[^"]+" aria-label="Main navigation">(.*?)</nav>',doc,re.S).group(1)
        actual = re.findall(r'<a[^>]*href="([^"]+)"[^>]*>([^<]+)</a>',navigation)
        assert actual[:-1] == expected
        assert actual[-1][1] == 'GitHub'
        assert doc.count('aria-current="page"') == 1
        assert '<html lang="en"' in doc
        if path.stem in ('index','papers'):
            assert 'href="index.html" aria-current="page"' in doc
            assert 'id="quick-category"' in doc
            assert '{{' not in doc
            footer = doc.split('<footer',1)[1]
            for target in ['taxonomy.html','research.html','contributing.html']:
                assert f'href="{target}"' in footer
            for button in ['export-bib','export-csv','github-link']:
                assert f'id="{button}"' in footer
            for control in ['search','filter-dialog','completions','paper-list','month-nav','detail-dialog','compare-dialog','reading-paths']:
                assert f'id="{control}"' in doc
            assert re.findall(r'<script src="([^"]+)"',doc) == ['catalog.js','app.js']
        else:
            assert f'href="{path.name}" aria-current="page"' in doc
    assert 'href="taxonomy.html">the topic guide' in (built_site/'topic-review.html').read_text()
    assert 'href="frontend.html"' in (built_site/'contributing.html').read_text()


def test_long_documents_have_unique_linked_section_anchors():
    doc = document_page('Example','# Title\n\n## Same\n\n## Same\n\n## Third\n\n## Fourth\n','example')
    for anchor in ['same','same-2','third','fourth']:
        assert doc.count(f'id="{anchor}"') == 1
        assert doc.count(f'href="#{anchor}"') == 2
    assert 'class="toc-mobile"' in doc
    assert 'class="document-toc"' not in document_page('Short','## One heading\n','short')


def test_readme_keeps_every_primary_entry_and_navigation(catalog_data, built_site):
    rendered = (ROOT/'README.md').read_text()
    papers = catalog_data[0]['papers']
    entry = env.get_template('entry.md.j2').module.entry
    primary = rendered.split('<a id="code-world-model"></a>',1)[1]
    for p in papers:
        expected = 1+int(p['benchmark_paper'])+int(p['dataset_paper'])+(0 if p['classic'] else len(p['cross_categories']))
        assert primary.count(entry(p)+'\n') == expected, p['id']
        if p['classic']:
            assert primary.count(entry(p,star=False)+'\n') == len(p['cross_categories'])
    body = markdown_body(rendered)
    anchors = re.findall(r'id="([a-z0-9-]+)"',body)
    assert len(anchors)==len(set(anchors))
    assert set(re.findall(r'href="#([a-z0-9-]+)"',body))<=set(anchors)
    assert body.count('<details>')==body.count('</details>')
    assert '<summary>Earlier collection updates</summary>' in body
    assert 'SimCode4D' in (ROOT/'docs/BENCHMARKS.md').read_text()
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
    assert rendered.startswith('<strong>')
    assert '<a href="https://arxiv.org/abs/2608.25927">' in rendered
    rendered = safe_readme_html('<div onclick="bad()"><img src="site/banner.svg" onerror="bad()"><a href="javascript:bad()">bad</a></div>')
    assert not any(x in rendered for x in ('onclick','onerror','javascript:'))
    assert 'src="banner.svg"' in rendered


def test_generated_local_links_resolve(built_site):
    from html.parser import HTMLParser
    from urllib.parse import urlsplit

    class Links(HTMLParser):
        def handle_starttag(self, tag, attrs):
            for key, value in attrs:
                if key in ('href', 'src') and value:
                    url = urlsplit(value)
                    if not url.scheme and not url.netloc and url.path:
                        assert (built_site/url.path).exists(), (page.name, value)

    for page in built_site.glob('*.html'):
        Links().feed(page.read_text())


def test_rebuild_removes_obsolete_static_exports(tmp_path, catalog_data):
    for filename in ('papers.bib', 'papers.csv'):
        (tmp_path/filename).write_text('stale')
    repository = json.loads((ROOT/'data/site.json').read_text())['repository']
    build_site(*catalog_data, repository, tmp_path)
    assert not (tmp_path/'papers.bib').exists()
    assert not (tmp_path/'papers.csv').exists()
