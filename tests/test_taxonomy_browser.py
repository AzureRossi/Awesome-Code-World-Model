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
        + "\n\n![Project banner](banner.png)\n\n[PlayGen2](paper:playgen2) · [Other topic](topic:planning-world-models)"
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
        expect(node.locator("img")).to_have_attribute("src", "banner.png")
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
        page.locator("#taxonomy-mobile").select_option("worldrender-main-training-data")
        expect(page.locator("#node-worldrender-main-training-data > header")).to_be_in_viewport()
        page.reload()
        page.evaluate("document.fonts.ready")
        expect(page.locator("#taxonomy-mobile")).to_have_value("worldrender-main-training-data")
        expect(page.locator("#node-worldrender-main-training-data > header")).to_be_in_viewport()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        browser.close()


def test_fast_taxonomy_scroll_keeps_member_cards_rendered(server_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1320, "height": 880})
        page.goto(server_url + "/?mode=taxonomy")
        section = page.locator("#node-physical-scene-simulation")
        title = section.locator(".member-card .detail-link").first
        expect(title).to_be_attached()
        page.evaluate("document.fonts.ready")
        page.evaluate("""async () => {
            for (const id of ['chapter-datasets', 'chapter-generation', 'chapter-benchmarks',
                              'node-simulation', 'chapter-understanding', 'node-physical-scene-simulation']) {
                document.getElementById(id).scrollIntoView({behavior: 'instant'});
                await new Promise(requestAnimationFrame);
            }
        }""")
        expect(title).to_be_in_viewport()
        expect(page.locator('[data-taxonomy-node="physical-scene-simulation"]')).to_have_attribute(
            "aria-current", "location"
        )
        cards = page.locator("#taxonomy-content .member-card")
        assert cards.count() >= 30
        assert cards.evaluate_all("""cards => cards.every(card =>
            getComputedStyle(card).contentVisibility === 'visible' && !card.style.containIntrinsicHeight
        )""")
        page.locator('[data-mode-link="paper-index"]').click()
        expect(page.locator("#paper-list.defer-cards .paper-card").first).to_have_css(
            "content-visibility", "auto"
        )
        browser.close()
