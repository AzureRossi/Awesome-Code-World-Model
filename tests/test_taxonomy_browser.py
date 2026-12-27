"""Check the static Markdown reader, navigation and responsive rendering."""

import json
from urllib.parse import urlencode

from playwright.sync_api import expect, sync_playwright

from cwm import ROOT
from cwm.catalog.taxonomy_markdown import render_markdown


def test_taxonomy_real_links_and_responsive_markdown(server_url, built_site, tmp_path):
    source = (built_site / "catalog.js").read_text()
    payload = json.loads(source.removeprefix("window.CWM_CATALOG = ").removesuffix(";\n"))
    member = payload["taxonomy"]["tabs"][0]["nodes"][0]["children"][0]["members"][0]
    paper = next(p for p in payload["papers"] if p["id"] == member["paper"])
    paper["publications"].insert(
        0, {"type": "conference", "venue": "Example 2026", "year": 2026, "recognition": ["Oral"]}
    )
    paper["hf_upvotes"] = {"upvotes": 0, "url": "https://example.org"}
    table = (
        "| "
        + " | ".join(f"Column {i}" for i in range(12))
        + " |\n| "
        + " | ".join("---" for _ in range(12))
        + " |\n| "
        + " | ".join("Long technical value" for _ in range(12))
        + " |"
    )
    content = (
        "# State updates\n\nFirst paragraph.\n\n## Local simulation\n\n"
        + ("Readable research prose with long-word-boundaries. " * 20)
        + "\n\n"
        + table
        + "\n\n![Project banner](banner-arm.png)\n\n[PlayGen2](paper:playgen2) · [Other topic](topic:planning-world-models)"
    )
    payload["taxonomy_html"]["nodes"]["persistent-state-rules"] = render_markdown(
        content,
        papers={p["id"] for p in payload["papers"]},
        topics={"planning-world-models": "applications"},
        site_root=ROOT / "site",
        heading_base=4,
    )
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 960})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route(
            "**/catalog.js",
            lambda route: route.fulfill(
                content_type="application/javascript",
                body="window.CWM_CATALOG = " + json.dumps(payload) + ";",
            ),
        )
        url = (
            server_url
            + "/?"
            + urlencode({"mode": "taxonomy", "tab": "generation", "node": "persistent-state-rules"})
        )
        page.goto(url)
        meta = page.locator("#node-persistent-state-rules .member-meta").first
        expect(meta.locator(".venue-tag")).to_have_text(["Example 2026", "Oral"])
        expect(meta).to_contain_text("▲ 0")
        canonical_url = page.url
        node = page.locator("#node-persistent-state-rules .node-prose")
        expect(node).to_contain_text("First paragraph.")
        for level in range(2, 7):
            heading = page.locator(f"#taxonomy-content h{level}").first
            assert "Newsreader" in heading.evaluate("el => getComputedStyle(el).fontFamily")
        expect(node.locator("h5")).to_have_text("State updates")
        expect(node.locator("h6")).to_have_text("Local simulation")
        expect(node.locator("img")).to_have_attribute("src", "banner-arm.png")
        expect(node.locator("img")).to_be_visible()
        assert node.locator("img").evaluate("el=>el.complete && el.naturalWidth>0")
        expect(node.locator("a[data-detail]")).to_have_attribute("href", "index.html?paper=playgen2")
        node.locator("a[data-detail]").click()
        expect(page.locator("#detail-dialog")).to_be_visible()
        page.go_back()
        expect(page.locator("#detail-dialog")).to_be_hidden()
        expect(node).to_be_visible()
        page.go_forward()
        expect(page.locator("#detail-dialog")).to_be_visible()
        page.locator("#detail-dialog .close-dialog").click()
        expect(node).to_be_visible()
        expect(page).to_have_url(canonical_url)
        node.locator("a[data-goto-node]").click()
        expect(page.locator("#node-planning-world-models")).to_be_visible()
        assert "tab=applications" in page.url
        page.go_back()
        expect(node).to_be_visible()
        for theme in ["light", "dark"]:
            page.emulate_media(color_scheme=theme)
            for width, height in [(1440, 960), (375, 812)]:
                page.set_viewport_size({"width": width, "height": height})
                page.goto(url)
                expect(node).to_be_visible()
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+2")
                scroll = node.locator(".taxonomy-table-scroll")
                assert scroll.evaluate("el=>el.scrollWidth>el.clientWidth")
                scroll.focus()
                expect(scroll).to_be_focused()
                node.locator("img").scroll_into_view_if_needed()
                assert node.locator("img").evaluate("el=>el.width<=el.parentElement.clientWidth+2")
                color = page.locator("body").evaluate("el=>getComputedStyle(el).backgroundColor")
                if theme == "dark":
                    assert color == "rgb(18, 24, 39)"
                page.screenshot(path=str(tmp_path / f"taxonomy-{theme}-{width}.png"))
        assert not errors
        browser.close()


def test_continuous_taxonomy_navigation(server_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1320, "height": 880})
        page.goto(server_url + "/?mode=taxonomy")
        chapters = page.locator("#taxonomy-content .taxonomy-chapter")
        expect(chapters).to_have_count(6)
        page.evaluate("document.fonts.ready")
        history_size = page.evaluate("history.length")
        for chapter in chapters.all():
            tab = chapter.get_attribute("data-chapter")
            chapter.locator("h2").evaluate("e=>e.scrollIntoView({behavior:'instant'})")
            expect(page.locator(f'[data-taxonomy-tab="{tab}"]')).to_have_attribute("aria-current", "page")
            expect(page.locator("#taxonomy-mobile")).to_have_value("tab:" + tab)
            expect(page.locator(".toc-nodes:visible")).to_have_count(1)
        assert page.evaluate("history.length") == history_size
        page.locator('[data-taxonomy-tab="generation"]').click()
        page.locator('[data-taxonomy-node="persistent-state-rules"]').click()
        expect(page.locator("#node-persistent-state-rules > header")).to_be_in_viewport()
        page.go_back()
        expect(page.locator("#chapter-generation")).to_be_in_viewport()
        page.go_forward()
        expect(page.locator("#node-persistent-state-rules > header")).to_be_in_viewport()
        page.set_viewport_size({"width": 390, "height": 844})
        page.locator("#taxonomy-mobile").select_option("generation-paired-data")
        expect(page.locator("#node-generation-paired-data > header")).to_be_in_viewport()
        page.reload()
        page.evaluate("document.fonts.ready")
        expect(page.locator("#taxonomy-mobile")).to_have_value("generation-paired-data")
        expect(page.locator("#node-generation-paired-data > header")).to_be_in_viewport()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        browser.close()


def test_taxonomy_chapter_transition_and_rapid_reselection(server_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1365, "height": 740}, reduced_motion="no-preference")
        page.goto(server_url + "/?tab=generation")
        page.evaluate("document.fonts.ready")
        # Sample the actual accordion at its midpoint without relying on frame timing.
        heights = page.evaluate("""() => {
            const old = document.querySelector('#toc-generation');
            const next = document.querySelector('#toc-applications');
            const before = old.offsetHeight;
            document.querySelector('[data-taxonomy-tab="applications"]').click();
            // The article should already be at its destination while the sidebar animates.
            const y = scrollY;
            document.querySelector('#chapter-applications').scrollIntoView({behavior:'instant'});
            const landed = y === scrollY;
            const folds = [old, next].flatMap(el => el.getAnimations())
                .filter(a => a.transitionProperty === 'grid-template-rows');
            for (const a of folds) {
                a.pause();
                a.currentTime = a.effect.getTiming().duration / 2;
            }
            const middle = [old.offsetHeight, next.offsetHeight];
            for (const a of folds) a.finish();
            return [before, ...middle, next.offsetHeight, landed];
        }""")
        assert heights[4]
        assert 0 < heights[1] < heights[0]
        assert 0 < heights[2] < heights[3]
        page.evaluate("""() => {
            for (const tab of ['datasets', 'generation', 'understanding'])
                document.querySelector('[data-taxonomy-tab="' + tab + '"]').click();
        }""")
        expect(page.locator(".toc-fold:not([inert])")).to_have_attribute("id", "toc-understanding")
        expect(page.locator("#chapter-understanding")).to_be_in_viewport()
        expect(page.locator(".toc-nodes:visible")).to_have_count(1)
        expect(page.locator("#taxonomy-mobile")).to_have_value("tab:understanding")
        page.emulate_media(reduced_motion="reduce")
        page.locator('[data-taxonomy-tab="applications"]').click()
        expect(page.locator("#chapter-applications")).to_be_in_viewport()
        assert page.locator("#taxonomy-tree").evaluate("tree => !tree.getAnimations({subtree:true}).length")
        browser.close()


def test_scroll_tracking_boundary_and_nested_marker(server_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1320, "height": 440})
        page.goto(server_url + "/?tab=generation")
        page.evaluate("document.fonts.ready")
        # Small reversals around the reading line should not reopen the previous chapter.
        tabs = page.evaluate("""async () => {
            const heading = document.querySelector('#chapter-understanding');
            const active = [];
            const tree = document.querySelector("#taxonomy-tree");
            for (const y of [140, 105, 95, 115, 125]) {
                scrollBy({top:heading.getBoundingClientRect().top - y, behavior:'instant'});
                await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
                if (tree.getAnimations({subtree:true}).length)
                    throw new Error('Scroll tracking animated the current position');
                active.push(document.querySelector('#taxonomy-tree [aria-current=page]').dataset.taxonomyTab);
            }
            return active;
        }""")
        assert tabs == ["generation", "generation", "understanding", "understanding", "generation"]
        page.locator("#node-generation-paired-data").evaluate("e => e.scrollIntoView({behavior:'instant'})")
        current = page.locator('#taxonomy-tree [data-taxonomy-node="generation-paired-data"]')
        expect(current).to_have_attribute("aria-current", "location")
        expect(current).to_be_in_viewport(ratio=1)
        page.wait_for_function(
            """() => {
            const node = document.querySelector('#taxonomy-tree [aria-current=location]');
            const marker = node.closest('.toc-nodes').querySelector('.toc-marker').getBoundingClientRect();
            const branch = node.closest('.tree-children').getBoundingClientRect();
            return Math.abs(marker.left - branch.left) < 1 &&
                Math.abs(marker.top - node.getBoundingClientRect().top - 4) < 1;
        }""",
            timeout=3000,
        )
        browser.close()


def test_fast_taxonomy_scroll_preserves_list_geometry(server_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1320, "height": 880})
        page.goto(server_url + "/?tab=understanding&node=identifiability-coverage")
        expect(page.locator("#node-identifiability-coverage > header")).to_be_in_viewport()
        section = page.locator("#node-physical-scene-simulation")
        title = section.locator(".member-card .detail-link").first
        expect(title).to_be_attached()
        page.evaluate("document.fonts.ready")
        writes = page.evaluate("""async () => {
            const replace = history.replaceState.bind(history);
            let writes = 0;
            history.replaceState = (...args) => { writes++; replace(...args); };
            for (const id of ['chapter-datasets', 'chapter-generation', 'chapter-benchmarks',
                              'node-simulation', 'chapter-understanding', 'node-physical-scene-simulation']) {
                document.getElementById(id).scrollIntoView({behavior: 'instant'});
                await new Promise(requestAnimationFrame);
            }
            history.replaceState = replace;
            return writes;
        }""")
        assert writes <= 1
        page.wait_for_function(
            "new URLSearchParams(location.search).get('node') === 'physical-scene-simulation'"
        )
        expect(title).to_be_in_viewport()
        expect(page.locator('[data-taxonomy-node="physical-scene-simulation"]')).to_have_attribute(
            "aria-current", "location"
        )
        # A large wheel step must not land inside a skipped list, even on reversal.
        article = page.locator("#taxonomy-content")
        page.mouse.move(840, 420)
        for delta in [2400, 4100, -4100, -2400]:
            y = page.evaluate("scrollY")
            page.mouse.wheel(0, delta)
            page.wait_for_function("y => Math.abs(scrollY - y) < 1", arg=y + delta)
            assert article.evaluate("""article => {
                const current = [...article.querySelectorAll('.taxonomy-title,.taxonomy-node')]
                    .findLast(el => el.getBoundingClientRect().top <= 110);
                const value = current.dataset.node || 'tab:' + current.closest('[data-chapter]').dataset.chapter;
                return document.querySelector('#taxonomy-mobile').value === value &&
                    [...article.querySelectorAll('.member-list')].every(list =>
                        getComputedStyle(list).contentVisibility === 'visible');
            }""")
        for width in (390, 1280):
            page.set_viewport_size({"width": width, "height": 755})
            assert section.evaluate("""async el => {
                el.scrollIntoView({behavior:'instant'});
                const y = el.getBoundingClientRect().top;
                await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
                return Math.abs(el.getBoundingClientRect().top - y) < 1;
            }""")
        section.evaluate("el => el.scrollIntoView({behavior: 'instant'})")
        expect(page.locator("#taxonomy-mobile")).to_have_value("physical-scene-simulation")
        # Switching views hides the article, so a resize cannot measure it until we return.
        page.locator('[data-mode-link="paper-index"]').evaluate("link => link.click()")
        expect(page.locator("#paper-list.defer-cards .paper-card").first).to_have_css(
            "content-visibility", "auto"
        )
        page.set_viewport_size({"width": 390, "height": 755})
        page.go_back()
        expect(article).to_be_visible()
        expect(section.locator(":scope > header")).to_be_in_viewport()
        expect(page.locator("#taxonomy-mobile")).to_have_value("physical-scene-simulation")
        browser.close()


def test_scroll_takes_over_from_deep_link_while_fonts_load(server_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for width in (1365, 390):
            page = browser.new_page(viewport={"width": width, "height": 755})
            pending = []
            page.route("**/*.woff2", lambda route: pending.append(route))
            page.goto(
                server_url + "/?tab=understanding&node=identifiability-coverage",
                wait_until="domcontentloaded",
            )
            expect(page.locator("#node-identifiability-coverage > header")).to_be_in_viewport()
            assert page.evaluate("document.fonts.status") == "loading"
            # Sample the DOM in the scroll event itself, before the next animation frame.
            positions = page.evaluate("""async () => {
                const positions = [];
                for (const id of ['simulation', 'identifiability-coverage', 'physical-scene-simulation']) {
                    await new Promise(resolve => {
                        window.addEventListener('scroll', () => {
                            const active = document.querySelector('#taxonomy-tree [aria-current=location]');
                            positions.push([active?.dataset.taxonomyNode, document.querySelector('#taxonomy-mobile').value]);
                            resolve();
                        }, {once:true});
                        document.getElementById('node-' + id).scrollIntoView({behavior:'instant'});
                    });
                }
                return positions;
            }""")
            assert positions == [
                [node, node]
                for node in ("simulation", "identifiability-coverage", "physical-scene-simulation")
            ]
            for request in pending:
                request.continue_()
            page.evaluate("document.fonts.ready")
            expect(page.locator("#node-physical-scene-simulation > header")).to_be_in_viewport()
            page.close()
        browser.close()


def test_taxonomy_uses_native_scrolling(server_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1420, "height": 762})
        page.goto(server_url + "/?tab=benchmarks")
        page.evaluate("document.fonts.ready")
        expect(page.locator("html")).to_have_css("scrollbar-width", "auto")
        article = page.locator("#taxonomy-content")
        assert article.evaluate("""article => [32, 2400, -4100].every(deltaY =>
            article.dispatchEvent(new WheelEvent('wheel', {bubbles:true, cancelable:true, deltaY}))
        )""")
        # Let font and resize observers settle before measuring the scroll path.
        page.evaluate("""async () => {
            await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
            window.headingReads = 0;
            for (const el of document.querySelectorAll('.taxonomy-title,.taxonomy-node')) {
                const rect = el.getBoundingClientRect.bind(el);
                el.getBoundingClientRect = () => { window.headingReads++; return rect(); };
            }
        }""")
        page.mouse.move(840, 420)
        for delta in (32, 2400, -4100):
            before = page.evaluate("scrollY")
            page.mouse.wheel(0, delta)
            page.wait_for_function("y => Math.abs(scrollY - y) < 1", arg=before + delta)
        assert page.evaluate("window.headingReads") == 0
        # Geometry must be refreshed after rewrapping, even if scrollY stays unchanged.
        page.set_viewport_size({"width": 390, "height": 762})
        page.wait_for_function("window.headingReads > 0")
        page.locator("#node-simulation").evaluate("el => el.scrollIntoView({behavior:'instant'})")
        expect(page.locator("#taxonomy-mobile")).to_have_value("simulation")
        browser.close()
