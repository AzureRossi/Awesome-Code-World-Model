"""清单与文档的浏览器验收；先启动静态服务。"""
import json
import os
from pathlib import Path
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE = os.environ.get('CWM_TEST_URL', 'http://127.0.0.1:8000').rstrip('/')
OUT = ROOT / 'test-results'
PAPERS = json.loads((ROOT/'data/papers.json').read_text())['papers']
TAXONOMY = json.loads((ROOT/'data/taxonomy.json').read_text())


def run():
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
            page.goto((ROOT/'site'/entry).as_uri())
            expect(page.locator('.paper-card')).to_have_count(len(PAPERS))
        checks.append('no-JavaScript static collection and file:// entries')
        assert not errors, errors
        assert not failed, failed
        browser.close()
    (OUT/'collection-qa.json').write_text(json.dumps({'status':'passed','checks':checks,'page_errors':errors,'failed_local_requests':failed},ensure_ascii=False,indent=2))
    print('清单版浏览器验收通过：'+'；'.join(checks))


if __name__ == '__main__': run()
