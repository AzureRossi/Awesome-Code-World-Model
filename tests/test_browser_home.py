"""Browser acceptance tests for the library and generated documents."""
import json
import os
import tempfile
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(os.environ.get('CWM_TEST_RESULTS', tempfile.gettempdir() + '/cwm-test-results'))
from catalog import load_catalog
PAPERS = load_catalog(ROOT)[0]['papers']
TAXONOMY = json.loads((ROOT / 'data/taxonomy.json').read_text(encoding='utf-8'))


def contrast(a, b):
    def luminance(color):
        color = color.strip().removeprefix('#')
        rgb = [int(color[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in rgb]
        return sum(v * w for v, w in zip(linear, [.2126, .7152, .0722]))
    low, high = sorted([luminance(a), luminance(b)])
    return (high + .05) / (low + .05)


def test_command_home(server_url):
    BASE = server_url
    errors = []
    OUT.mkdir(exist_ok=True)
    with sync_playwright() as p:
        options = {'channel': os.environ['CWM_BROWSER']} if os.environ.get('CWM_BROWSER') else {}
        if os.environ.get('CWM_BROWSER_PATH'): options['executable_path'] = os.environ['CWM_BROWSER_PATH']
        browser = p.chromium.launch(**options)
        context = browser.new_context(viewport={'width': 1440, 'height': 1000}, reduced_motion='reduce', color_scheme='light')
        context.grant_permissions(['clipboard-read', 'clipboard-write'])
        page = context.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(BASE + "/papers.html")
        expect(page.locator('.paper-card')).to_have_count(len(PAPERS))

        def search(text):
            page.locator('#search').fill(text)
            page.keyboard.press('Enter') if ':' not in text else page.locator('#search').blur()
            expect(page.locator('#search')).to_have_value(text)
            page.wait_for_function('(text) => (new URLSearchParams(location.search).get("q") || "") === text', arg=text.strip())

        def reset():
            search('')
            page.locator('[data-view="list"]').click()
            expect(page.locator('.paper-card')).to_have_count(len(PAPERS))

        for command, expected in [
            ('code:yes', [x for x in PAPERS if any(r['kind'] == 'code' for r in x['resources'])]),
            ('data:yes', [x for x in PAPERS if any(r['kind'] == 'data' for r in x['resources'])]),
            ('public_data:yes', [x for x in PAPERS if any(d['access']=='public' for d in x.get('datasets', []))]),
            ('data:no', [x for x in PAPERS if not any(r['kind'] == 'data' for r in x['resources'])]),
            ('weights:yes', [x for x in PAPERS if any(r['kind'] == 'weights' for r in x['resources'])]),
            ('weights:no', [x for x in PAPERS if not any(r['kind'] == 'weights' for r in x['resources'])]),
            ('code:no', [x for x in PAPERS if not any(r['kind'] == 'code' for r in x['resources'])]),
            ('classic:yes', [x for x in PAPERS if x['classic']]),
            ('resource:not_found', [x for x in PAPERS if x['resource_status']['status'] == 'not_found']),
            ('resource:available', [x for x in PAPERS if x['resource_status']['status'] == 'available']),
            ('track:understand code:yes classic:yes', [x for x in PAPERS if x['track'] == 'understanding' and x['classic'] and any(r['kind'] == 'code' for r in x['resources'])]),
            ('scope:foundation', [x for x in PAPERS if x['scope'] == 'foundation']),
            ('month:unknown', [x for x in PAPERS if not x['published']]),
            ('collection:benchmarks', [x for x in PAPERS if x['benchmarks']]),
        ]:
            search(command)
            actual = page.locator('.paper-card').evaluate_all('els => els.map(el => el.dataset.paper)')
            assert set(actual) == {x['id'] for x in expected}, command

        paper = next(x for x in PAPERS if x.get('arxiv'))
        link = f"https://arxiv.org/pdf/{paper['arxiv']}v2.pdf#page=3"
        search(link)
        expect(page.locator('.paper-card')).to_have_count(1)
        expect(page.locator('.paper-card')).to_have_attribute('data-paper', paper['id'])
        page.reload()
        expect(page.locator('#search')).to_have_value(link)
        expect(page.locator('.paper-card')).to_have_count(1)
        opposite = 'no' if any(r['kind'] == 'code' for r in paper['resources']) else 'yes'
        search(f'{link} code:{opposite}')
        expect(page.locator('.paper-card')).to_have_count(0)
        page.locator('[data-home-remove="code"]').click()
        expect(page.locator('.paper-card')).to_have_count(1)
        page.locator('[data-home-remove="arxiv"]').click()
        expect(page.locator('.paper-card')).to_have_count(len(PAPERS))

        for d in TAXONOMY['dimensions']:
            value = next(iter(d['values']))
            search(f'dim:{d["id"]}={value}')
            actual = page.locator('.paper-card').evaluate_all('els => els.map(el => el.dataset.paper)')
            assert set(actual) == {x['id'] for x in PAPERS if value in x['dimensions'][d['id']]}
        for c in TAXONOMY['categories']:
            search(f'cat:{c["id"]}')
            actual = page.locator('.paper-card').evaluate_all('els => els.map(el => el.dataset.paper)')
            assert set(actual) == {x['id'] for x in PAPERS if x['category'] == c['id'] or c['id'] in x['cross_categories']}

        reset()
        page.keyboard.press('/')
        expect(page.locator('#search')).to_be_focused()
        page.locator('#search').fill('track:')
        expect(page.locator('#completions')).to_be_visible()
        page.keyboard.press('ArrowDown')
        page.keyboard.press('Enter')
        expect(page.locator('#search')).to_have_value('track:understand ')
        expect(page.locator('.understand-chip')).to_have_attribute('aria-pressed', 'true')
        page.keyboard.press('Escape')
        expect(page.locator('.paper-card')).to_have_count(len(PAPERS))
        page.locator('#search').fill('code:')
        page.keyboard.press('Tab')
        expect(page.locator('#search')).to_have_value('code:yes ')
        page.keyboard.press('Escape')
        page.locator('.generate-chip').click()
        expect(page.locator('#search')).to_have_value('track:generate')
        page.locator('.understand-chip').click()
        expect(page.locator('#search')).to_have_value('track:understand')
        page.go_back()
        expect(page.locator('#search')).to_have_value('track:generate')
        page.go_forward()
        expect(page.locator('#search')).to_have_value('track:understand')
        page.reload()
        expect(page.locator('.understand-chip')).to_have_attribute('aria-pressed', 'true')

        reset()
        page.locator('.world-signature [data-signature]').first.click()
        assert 'dim:representation=' in page.locator('#search').input_value()
        reset()
        for sort in ['oldest', 'newest', 'title']:
            search('sort:' + sort)
            actual = page.locator('.paper-card').evaluate_all('els => els.map(el => el.dataset.paper)')
            records = [next(x for x in PAPERS if x['id'] == identifier) for identifier in actual]
            if sort != 'title':
                dates = [x['published'] for x in records if x['published']]
                assert dates == sorted(dates, reverse=sort == 'newest')
                assert records[-1]['published'] is None
            else:
                assert page.evaluate('''() => {const titles=[...document.querySelectorAll('.world-heading h3 a')].map(x=>x.textContent); return titles.every((x,i)=>i===0||titles[i-1].localeCompare(x)<=0)}''')

        reset()
        for view in ['categories', 'benchmarks', 'datasets', 'matrix', 'timeline', 'list']:
            page.locator(f'[data-view="{view}"]').click()
            expect(page.locator(f'[data-view="{view}"]')).to_have_attribute('aria-pressed', 'true')
            if view == 'categories': assert page.locator('.category-block').count() == len(TAXONOMY['categories'])
            if view == 'benchmarks': assert page.locator('[data-benchmark]').count() == sum(len(x['benchmarks']) for x in PAPERS)
            if view == 'datasets': assert page.locator('[data-dataset]').count() >= sum(len(x.get('datasets', [])) for x in PAPERS)
            if view == 'matrix': assert page.locator('tbody tr').count() == len(PAPERS)
            if view == 'timeline': assert page.locator('.timeline-heading').count() > 10
            if view in ['list', 'timeline']: expect(page.locator('.paper-card')).to_have_count(len(PAPERS))
            assert page.locator('#month-nav a').count() > 0
            page.locator('#month-nav a').nth(2).click()
            assert abs(page.locator('.command-toolbar').bounding_box()['y']) < 1
            assert page.locator('#month-nav [aria-current]').count() == 1
            page.evaluate('scrollTo(0,0)')

        first = page.locator('.paper-card').first
        first.hover()
        first.locator('[data-detail]').click()
        expect(page.locator('#detail-dialog')).to_be_visible()
        assert page.locator('#detail-content .dimensions-grid > div').count() == len(TAXONOMY['dimensions'])
        page.locator('#detail-content details summary').click()
        expect(page.locator('#detail-content .abstract')).to_be_visible()
        page.locator('#copy-citation').click()
        expect(page.locator('#toast')).to_have_text('BibTeX copied.')
        assert page.evaluate('navigator.clipboard.readText()').startswith('@misc{')
        page.keyboard.press('Escape')
        expect(page.locator('#detail-dialog')).not_to_be_visible()
        for card in page.locator('.paper-card').all()[:2]:
            card.hover()
            card.locator('[data-compare]').click()
        expect(page.locator('#compare-tray')).to_be_visible()
        page.locator('#compare-open').click()
        expect(page.locator('#compare-dialog')).to_be_visible()
        assert page.locator('#compare-content thead th').count() == 3
        page.keyboard.press('Escape')
        page.locator('#compare-clear').click()
        expect(page.locator('#compare-tray')).not_to_be_visible()

        # Arbitrary text is escaped even in highlights and validation messages.
        search('<img src=x onerror=alert(1)>')
        assert page.locator('#paper-list img').count() == 0
        expect(page.locator('.empty-state')).to_be_visible()
        reset()

        for theme in ['light', 'dark']:
            page.evaluate('theme => localStorage.setItem("cwm-theme",theme)', theme)
            page.reload()
            # 站点只提供浅色主题，旧的深色偏好应被忽略。
            assert page.locator('html').get_attribute('data-theme') == 'light', theme
            colors = page.evaluate('''() => Object.fromEntries(['ink','paper','muted','surface','green','blue',
                'on-green','light-green','surface-soft','warning','warning-soft'].map(key =>
                [key,getComputedStyle(document.documentElement).getPropertyValue('--'+key)]))''')
            for a, b in [('ink','paper'),('muted','paper'),('muted','surface'),('green','surface'),
                         ('blue','paper'),('on-green','green'),('green','light-green'),
                         ('muted','surface-soft'),('warning','warning-soft')]:
                assert contrast(colors[a], colors[b]) >= 4.5, (theme, a, b)
            for width, height in [(1440,1000), (768,1024), (375,812)]:
                page.set_viewport_size({'width':width,'height':height})
                page.evaluate('scrollTo(0,0)')
                page.evaluate('document.fonts.ready')
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'), (theme,width)
                assert page.locator('.paper-card').first.bounding_box()['y'] < height - 100
                assert page.locator('.commit-log').is_visible() == (width >= 1100)
                page.screenshot(path=str(OUT / f'command-home-{theme}-{width}.png'))
                page.locator('#filter-open').click()
                expect(page.locator('#filter-dialog')).to_be_visible()
                page.select_option('#scope', 'foundation')
                assert 'scope:foundation' in page.locator('#search').input_value()
                page.screenshot(path=str(OUT / f'command-filters-{theme}-{width}.png'))
                page.locator('#filter-done').click()
                reset()
                for view in ['matrix','benchmarks','datasets','categories','timeline','list']:
                    page.locator(f'[data-view="{view}"]').click()
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'), (width,view)
                    page.evaluate('scrollTo(0,0)')
            page.set_viewport_size({'width':1440,'height':1000})

        page.keyboard.press('Control+k')
        expect(page.locator('#search')).to_be_focused()
        search('harmony')
        expect(page.locator('[data-paper="harmony"]')).to_be_visible()
        assert page.locator('mark').count() > 0
        page.goto((ROOT / 'dist/index.html').as_uri() + '?q=track%3Agenerate%20code%3Ayes')
        expect(page.locator('.paper-card').first).to_be_visible()
        assert page.locator('.paper-card').count() > 0
        page.locator('.understand-chip').click()
        assert 'track:understand' in parse_qs(urlsplit(page.url).query)['q'][0]
        page.goto(BASE + '/index.html?paper=harmony')
        expect(page.locator('#detail-dialog')).to_be_visible()
        page.evaluate("Object.defineProperty(navigator, 'clipboard', {value:undefined, configurable:true})")
        page.locator('#copy-citation').click()
        expect(page.locator('#toast')).to_have_text('BibTeX copied.')
        assert page.locator('textarea').count() == 0
        page.keyboard.press('Escape')
        expect(page.locator('#detail-dialog')).not_to_be_visible()
        page.wait_for_function('!new URLSearchParams(location.search).has("paper")')
        page.reload()
        expect(page.locator('#detail-dialog')).not_to_be_visible()
        page.goto(BASE + '/papers.html')
        expect(page.locator('.paper-card')).to_have_count(len(PAPERS))
        page.locator('[data-view="matrix"]').click()
        assert page.locator('tbody tr').count() == len(PAPERS)
        assert not errors, errors
        browser.close()
    print('Command-home checks passed: query grammar, taxonomy filters, six views, history, autocomplete, dialogs, clipboard, compare, themes, file://, 1440/768/375px.')


def test_collection_and_documents(server_url):
    BASE = server_url
    OUT.mkdir(exist_ok=True)
    errors, failed, checks = [], [], []
    with sync_playwright() as p:
        options = {'executable_path': os.environ['CWM_BROWSER_PATH']} if os.environ.get('CWM_BROWSER_PATH') else {}
        browser = p.chromium.launch(**options)
        context = browser.new_context(reduced_motion='reduce', color_scheme='light')
        page = context.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('response', lambda r: failed.append(r.url) if r.status >= 400 and r.url.startswith(BASE) else None)
        for width, height in [(1440,1000), (1024,768), (768,1024), (390,844), (320,720)]:
            page.set_viewport_size({'width':width, 'height':height})
            page.goto(BASE)
            expect(page.locator('.paper-card')).to_have_count(len(PAPERS))
            expect(page.locator('h1')).to_have_text('Awesome Code World Model')
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), width
            for link in page.locator('.collection-links a').all():
                expect(link).to_be_visible()
            expect(page.locator('video, .hero, #hero-title')).to_have_count(0)
            # 快速分类必须与数据一致，切换方向后清除分类。
            category = TAXONOMY['categories'][0]['id']
            page.select_option('#quick-category', category)
            expected = {x['id'] for x in PAPERS if x['category']==category or category in x['cross_categories']}
            actual = set(page.locator('.paper-card').evaluate_all('els => els.map(e=>e.dataset.paper)'))
            assert actual == expected
            page.locator('.understand-chip').click()
            expect(page.locator('#quick-category')).to_have_value('all')
            page.locator('[data-reset]').first.click()
            expect(page.locator('.paper-card')).to_have_count(len(PAPERS))
            page.evaluate('scrollTo(0,0)')
            page.screenshot(path=str(OUT/f'collection-{width}.png'))
            checks.append(f'{width}px: layout, visible navigation, category and direction filters')
        page.goto(BASE+'/papers.html')
        expect(page.locator('.paper-card')).to_have_count(len(PAPERS))
        page.goto(BASE+'/index.html?paper=harmony')
        expect(page.locator('#detail-dialog')).to_be_visible()
        page.goto(BASE+'/index.html?q=track%3Agenerate%20code%3Ayes')
        assert 0 < page.locator('.paper-card').count() < len(PAPERS)
        page.goto(BASE+'/index.html#benchmark-entry')
        expect(page.locator('[data-view="benchmarks"]')).to_have_attribute('aria-pressed','true')
        page.goto(BASE+'/papers.html?path=learning')
        expect(page.locator('#result-context')).to_be_visible()
        page.locator('#result-context a').click()
        expect(page.locator('#reading-guide')).to_be_attached()
        checks.append('both entry points, legacy query, detail, benchmark and reading-path links')
        for width in [1440,390,320]:
            page.set_viewport_size({'width':width,'height':900})
            for theme in ['light','dark']:
                page.goto(BASE)
                page.evaluate('(theme)=>localStorage.setItem("cwm-theme",theme)',theme)
                page.reload()
                expect(page.locator('.paper-card')).to_have_count(len(PAPERS))
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), (width,theme)
                for doc in ['readme','taxonomy','benchmarks','design','contributing','frontend']:
                    page.goto(BASE+'/'+doc+'.html')
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), (doc,width,theme)
            checks.append(f'collection and documents {width}px: light/dark, no overflow')
        nojs = browser.new_context(java_script_enabled=False,viewport={'width':390,'height':844})
        static = nojs.new_page();static.goto(BASE)
        expect(static.locator('noscript a[href="readme.html"]')).to_be_visible()
        static.locator('noscript a[href="readme.html"]').click()
        expect(static.locator('.prose')).to_contain_text('Code World Model')
        for entry in ['index.html','papers.html']:
            page.goto((ROOT/'dist'/entry).as_uri())
            expect(page.locator('.paper-card')).to_have_count(len(PAPERS))
        checks.append('no-JavaScript static collection and file:// entries')
        assert not errors, errors
        assert not failed, failed
        browser.close()
    (OUT/'collection-qa.json').write_text(json.dumps({'status':'passed','checks':checks,'page_errors':errors,'failed_local_requests':failed},ensure_ascii=False,indent=2))
    print('清单版浏览器验收通过：'+'；'.join(checks))


def test_downloads_and_resource_links(server_url):
    import csv
    with sync_playwright() as p:
        browser=p.chromium.launch()
        page=browser.new_page(accept_downloads=True)
        for command, kind in [('', None), ('data:yes','data'), ('weights:yes','weights')]:
            page.goto(server_url+'/?q='+command)
            expected=[x for x in PAPERS if kind is None or any(r['kind']==kind for r in x['resources'])]
            expect(page.locator('.paper-card')).to_have_count(len(expected))
            with page.expect_download() as event:
                page.locator('#export-bib').click()
            assert event.value.path().read_text().count('@misc{')==len(expected)
            with page.expect_download() as event:
                page.locator('#export-csv').click()
            with event.value.path().open() as stream:
                assert {row['id'] for row in csv.DictReader(stream)}=={x['id'] for x in expected}
        page.goto(server_url+'/?q=data:yes')
        for item in (x for x in PAPERS if any(r['kind']=='data' for r in x['resources'])):
            links=page.locator(f'[data-paper="{item["id"]}"] .world-resources a[data-resource]')
            assert links.count()==len(item['resources'])
            assert page.locator(f'[data-paper="{item["id"]}"] .world-resources [data-resource="data"]').count()>=1
        page.locator('#filter-open').click()
        page.select_option('#weights','yes')
        assert 'weights:yes' in page.locator('#search').input_value()
        browser.close()


def test_phase2_reading_paths_datasets_and_stars(server_url, built_site):
    payload = json.loads((built_site/'catalog.js').read_text().removeprefix('window.CWM_CATALOG = ').removesuffix(';\n'))
    first, second = payload['papers'][:2]
    first['github_stars'] = [{'repository':'org/one','url':'https://github.com/org/one','stars':0}]
    second['github_stars'] = [{'repository':'org/two','url':'https://github.com/org/two','stars':42}]
    second['publication']={'venue':'Example Venue','badges':[]}
    with sync_playwright() as p:
        browser=p.chromium.launch()
        page=browser.new_page(viewport={'width':1440,'height':1000})
        page.route('**/catalog.js',lambda route:route.fulfill(content_type='application/javascript',
                   body='window.CWM_CATALOG = '+json.dumps(payload)+';'))
        errors=[]
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.goto(server_url)
        expect(page.locator('#reading-paths button')).to_have_count(len(TAXONOMY['reading_paths']))
        path=TAXONOMY['reading_paths'][0]
        button=page.locator(f'[data-command="path"][data-value="{path["id"]}"]')
        button.click()
        expect(button).to_have_attribute('aria-pressed','true')
        assert set(page.locator('.paper-card').evaluate_all('els=>els.map(e=>e.dataset.paper)'))==set(path['papers'])
        button.click()
        expect(page.locator('.paper-card')).to_have_count(len(PAPERS))
        page.locator('#result-sort').select_option('stars')
        expect(page.locator('.paper-card').first).to_have_attribute('data-paper',second['id'])
        expect(page.locator('.paper-card').nth(1)).to_have_attribute('data-paper',first['id'])
        expect(page.locator('.paper-card').first.locator('.star-badge')).to_have_text('★ 42')
        expect(page.locator('.paper-card').first.locator('.impact-badge').filter(has_text='Example Venue')).to_be_visible()
        page.locator('[data-command="public_data"][data-value="yes"]').click()
        expected={x['id'] for x in PAPERS if any(d['access']=='public' for d in x.get('datasets',[]))}
        assert set(page.locator('.paper-card').evaluate_all('els=>els.map(e=>e.dataset.paper)'))==expected
        page.locator('[data-view="datasets"]').click()
        assert set(page.locator('[data-dataset]').evaluate_all('els=>els.map(e=>e.dataset.dataset)'))==expected
        assert {x.lower() for x in page.locator('.dataset-table tbody .dataset-access').all_text_contents()}=={'public'}
        page.locator('[data-dataset]').first.locator('[data-detail]').click()
        expect(page.locator('.detail-datasets')).to_be_visible()
        page.keyboard.press('Escape')
        page.goto(server_url+'/?paper=cwm-meta')
        expect(page.locator('#detail-content .impact-badge').filter(has_text='HF Daily')).to_be_visible()
        assert not errors,errors
        browser.close()


def test_v2_display_configuration_and_association_views(server_url):
    """Field preferences, selection and query state survive independent operations."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(viewport={'width':1440,'height':1000}, accept_downloads=True)
        context.grant_permissions(['clipboard-read', 'clipboard-write'])
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.goto(server_url)
        expect(page.locator('#display-guide')).to_be_visible()
        page.locator('#guide-skip').click()
        expect(page.locator('#display-guide')).to_be_hidden()
        page.locator('#search').fill('data:yes')
        page.locator('#search').blur()
        ids = page.locator('.paper-card').evaluate_all('rows=>rows.map(row=>row.dataset.paper)')
        assert ids and len(ids)<len(PAPERS)
        page.locator('.paper-card').first.locator('[data-compare]').click()
        page.locator('#view-preset').select_option('datasets')
        expect(page.locator('[data-view="matrix"]')).to_have_attribute('aria-pressed','true')
        expect(page.locator('#search')).to_have_value('data:yes')
        assert page.locator('.research-table tbody tr').evaluate_all('rows=>rows.map(row=>row.dataset.paper)') == ids
        expect(page.locator('.research-table tbody tr').first.locator('[data-compare]')).to_have_attribute('aria-pressed','true')
        expect(page.locator('.research-table thead th[data-field="data"]')).to_contain_text('Scale')
        assert page.locator('.research-table thead th[data-field="scale"]').count()==0
        page.locator('#display-open').click()
        page.locator('#display-fields input[value="summary"]').check()
        page.locator('#display-density').select_option('compact')
        page.locator('#display-done').click()
        expect(page.locator('.research-table th[data-field="summary"]')).to_be_visible()
        assert page.locator('body').get_attribute('data-density')=='compact'
        page.locator('#display-open').click()
        with page.expect_download() as download:
            page.locator('#display-export').click()
        config=json.loads(download.value.path().read_text())
        assert config['version']==1 and config['view']=='table' and 'summary' in config['fields']
        assert 'query' not in config and 'data:yes' not in str(config)
        bad={'name':'unsupported.json','mimeType':'application/json','buffer':b'{"version":99,"view":"list","fields":[]}'}
        page.locator('#display-file').set_input_files(bad)
        expect(page.locator('#display-status')).to_contain_text('Cannot load')
        expect(page.locator('#display-fields input[value="summary"]')).to_be_checked()
        good={'name':'valid.json','mimeType':'application/json','buffer':b'{"version":1,"view":"table","fields":["data","scale"],"sort":"size"}'}
        page.locator('#display-file').set_input_files(good)
        expect(page.locator('#display-status')).to_have_text('View loaded.')
        page.locator('#display-done').click()
        expect(page.locator('#search')).to_have_value('data:yes sort:dataset_count')
        expect(page.locator('#compare-count')).to_contain_text('1 / 4 selected')
        page.set_viewport_size({'width':320,'height':720})
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        table=page.locator('.research-table-scroll')
        assert table.evaluate('e=>e.scrollWidth>e.clientWidth')
        page.locator('[data-view="list"]').click()
        expect(page.locator('.paper-card').first).to_be_visible()
        expect(page.locator('#compare-count')).to_contain_text('1 / 4 selected')
        page.locator('#search').fill('impossible-query-123456')
        page.locator('#search').blur()
        expect(page.locator('#compare-count')).to_contain_text('1 hidden')
        page.locator('#search').fill('data:yes')
        page.locator('#search').blur()
        page.locator('#save-search').click()
        shared=page.evaluate('navigator.clipboard.readText()')
        assert 'data%3Ayes' in shared and 'sort%3Adataset_count' in shared
        page.locator('#export-json').click()
        with page.expect_download() as download:
            page.locator('#export-json-confirm').click()
        export=json.loads(download.value.path().read_text())
        assert not 'query' in export['selection']
        assert {r['id'] for r in export['papers']}==set(ids)
        page.reload()
        expect(page.locator('#display-guide')).to_be_hidden()
        assert page.locator('.paper-card').count()==len(ids)
        month=next(p['published'][:7] for p in PAPERS if p['published'])
        page.goto(server_url+'/?view=list&q=sort:newest#commit-'+month)
        expect(page.locator('#commit-'+month)).to_be_attached()
        page.wait_for_function('window.scrollY > 0')
        assert not errors,errors
        locked=browser.new_context(viewport={'width':390,'height':844})
        locked.add_init_script("Object.defineProperty(window,'localStorage',{get(){throw Error('blocked')}})")
        locked_page=locked.new_page()
        locked_page.goto(server_url)
        expect(locked_page.locator('.paper-card')).to_have_count(len(PAPERS))
        locked_page.locator('#guide-skip').click()
        locked_page.locator('#view-preset').select_option('mechanisms')
        expect(locked_page.locator('.research-table tbody tr')).to_have_count(len(PAPERS))
        assert locked_page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        browser.close()


def test_v2_matching_facts_and_evidence(server_url, built_site):
    payload=json.loads((built_site/'catalog.js').read_text().removeprefix('window.CWM_CATALOG = ').removesuffix(';\n'))
    first, second=payload['papers'][:2]
    evidence={'source':'https://example.org/paper','location':'Table 2','checked':'2026-12-19'}
    for entry in (first,second):
        entry['models']=[{'id':'renderer','role':'renderer'}]
        entry['tasks']=['rule_induction']
        entry['module_coverage']={'conditioning':{'status':'partial','evidence':evidence},'classification':{'status':'partial','evidence':evidence}}
    first['conditioning']=[{'target':'renderer','signal':'depth','role':'input','stages':['inference'],'required':True,'evidence':evidence}]
    second['conditioning']=[{'target':'renderer','signal':'depth','role':'target','stages':['training'],'evidence':evidence}]
    first['datasets']=[{'id':'corpus','name':'Corpus','access':'private','purpose':['training'],'releases':[
        {'subset':'evaluation','purpose':['evaluation'],'released':True,'coverage':'partial','access':'public','evidence':evidence}]}]
    with sync_playwright() as p:
        browser=p.chromium.launch()
        page=browser.new_page()
        errors=[]
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.route('**/catalog.js',lambda route:route.fulfill(content_type='application/javascript',body='window.CWM_CATALOG = '+json.dumps(payload)+';'))
        page.goto(server_url+'/?q=condition_signal:depth%20condition_role:input%20condition_stage:inference%20condition_required:yes')
        expect(page.locator('.paper-card')).to_have_count(1)
        expect(page.locator('.paper-card')).to_have_attribute('data-paper',first['id'])
        expect(page.locator('.matched-facts')).to_contain_text('renderer · depth · input · inference · required')
        expect(page.locator('.matched-facts a')).to_have_attribute('href',evidence['source'])
        page.locator('.paper-card [data-detail]').click()
        expect(page.locator('#detail-content')).to_contain_text('Condition input & targets')
        expect(page.locator('#detail-content')).to_contain_text('Required')
        release_links = page.locator('#detail-content .detail-datasets .fact-group > p').last.locator('a')
        expect(release_links).to_have_count(1)
        expect(release_links).to_have_attribute('href', evidence['source'])
        page.keyboard.press('Escape')
        page.goto(server_url+'/?q=dataset_purpose:training%20dataset_release_access:public')
        expect(page.locator('.empty-state')).to_be_visible()
        expect(page.locator('#query-status')).to_contain_text('Module review coverage')
        page.goto(server_url+'/?q=dataset_purpose:evaluation%20dataset_release_access:public')
        expect(page.locator('.paper-card')).to_have_count(1)
        expect(page.locator('.matched-facts')).to_contain_text('evaluation')
        page.locator('#view-preset').select_option('datasets')
        expect(page.locator('.research-table tbody tr')).to_have_count(1)
        expect(page.locator('.dataset-entry')).to_contain_text('evaluation')
        page.locator('#search-clear').click()
        page.locator('[data-view="tasks"]').click()
        expect(page.locator('.category-block')).to_have_count(1)
        expect(page.locator('.category-block')).to_contain_text('Rule induction')
        assert not errors,errors
        browser.close()
