"""Query editor interactions and responsive layout."""

from datetime import UTC, datetime, timedelta
from random import Random
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

from cwm.publishing import metrics, stars


def mock_metrics(papers):
    """Populate Trending rows independently of the saved metrics."""
    rng = Random(42)
    at = datetime.now(UTC).replace(microsecond=0)

    def sample():
        value = rng.randrange(100)
        rows = []
        for offset in reversed(range(45)):
            value += rng.randint(1, 8)
            rows.append((at.date() - timedelta(days=offset), value))
        return metrics.Series(checked_at=at, changes=rows, observed_days=[day for day, _ in rows])

    repos = sorted({"/".join(repo) for p in papers for repo in stars.repositories(p)})
    return metrics.Metrics(
        github={k: sample() for k in repos}, hf={k: sample() for k in stars.hf_ids(papers)}
    )


def url_query(page):
    return parse_qs(urlsplit(page.url).query).get("q", [""])[0]


def test_query_help_overlaps_trending(tmp_path, monkeypatch):
    from cwm.build import build_site_files, load

    source = load()
    monkeypatch.setattr(metrics, "load", lambda: mock_metrics(source.public_catalog["papers"]))
    build_site_files(source, tmp_path / "site")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for width in (1280, 390):
            page = browser.new_page(viewport={"width": width, "height": 710})
            page.goto((tmp_path / "site" / "index.html").as_uri())
            row = page.locator("#highlights li button:visible").last
            expect(row).to_be_visible()
            syntax = page.locator("#syntax-open")
            syntax.evaluate(
                "(el) => window.scrollTo({top: scrollY + el.getBoundingClientRect().bottom "
                "- innerHeight + 60, behavior: 'instant'})"
            )
            syntax.click()
            help_panel = page.locator("#query-help")
            expect(help_panel).to_have_class("query-help above")
            # Check the actual paint/hit order where the popup crosses a Trending row.
            panel_box = help_panel.bounding_box()
            row_box = row.bounding_box()
            assert panel_box and row_box
            left = max(panel_box["x"], row_box["x"])
            right = min(panel_box["x"] + panel_box["width"], row_box["x"] + row_box["width"])
            top = max(panel_box["y"], row_box["y"])
            bottom = min(panel_box["y"] + panel_box["height"], row_box["y"] + row_box["height"])
            assert left < right and top < bottom
            assert help_panel.evaluate(
                "(el, point) => el.contains(document.elementFromPoint(...point))",
                [(left + right) / 2, (top + bottom) / 2],
            )
            page.locator("#query-browse").click()
            expect(page.locator("#filter-dialog")).to_be_visible()
            page.close()
        browser.close()


def test_query_help_draft_and_completion(server_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.context.grant_permissions(["clipboard-read", "clipboard-write"])
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(server_url)
        search = page.locator("#search")
        expect(search).to_be_editable()
        search.scroll_into_view_if_needed()

        # An invalid or unfinished draft cannot replace the last valid query or URL.
        valid = "code.linked == True"
        search.fill(valid)
        page.wait_for_function("(q) => new URLSearchParams(location.search).get('q')===q", arg=valid)
        results = page.locator("#result-count").inner_text()
        search.fill("code.linked == ")
        expect(page.locator("#query-status")).to_contain_text("Showing last valid results")
        assert url_query(page) == valid
        assert page.locator("#result-count").inner_text() == results
        expect(search).to_have_attribute("aria-invalid", "true")
        expect(page.locator(".cm-tooltip-autocomplete")).to_be_visible()
        search.press("Escape")
        expect(page.locator(".cm-tooltip-autocomplete")).to_have_count(0)
        expect(search).to_have_text("code.linked == ")
        page.locator("#filter-open").click()
        expect(page.locator('[data-facet-path="code.linked"]')).to_be_checked()
        page.locator("#filter-done").click()
        expect(search).to_have_text("code.linked == ")
        assert url_query(page) == valid
        search.fill(valid)
        expect(search).to_have_attribute("aria-invalid", "false")

        # Help is nonmodal, keyboard accessible, and applying an example can be undone.
        page.locator("#syntax-open").click()
        expect(page.locator("#query-help")).to_be_visible()
        expect(page.locator("#query-examples button").first).to_be_focused()
        assert page.locator("#query-examples button").count() >= 6
        expect(page.locator("#query-saved")).to_be_hidden()
        page.keyboard.press("Escape")
        expect(page.locator("#query-help")).to_be_hidden()
        expect(page.locator("#syntax-open")).to_be_focused()
        page.locator("#syntax-open").click()
        example = page.locator("#query-examples button").first
        query = example.locator("code").inner_text()
        example.click()
        expect(search).to_have_text(query)
        expect(search).to_be_focused()
        assert url_query(page) == query
        search.press("Control+z")
        expect(search).to_have_text(valid)
        page.wait_for_function("(q) => new URLSearchParams(location.search).get('q')===q", arg=valid)

        # Mid-token completion replaces the whole identifier, preserving right-hand text.
        text = 'track.prXX == "method"'
        search.fill(text)
        for _ in range(len(text) - text.index("XX")):
            search.press("ArrowLeft")
        search.press("Control+Space")
        option = page.locator(".cm-tooltip-autocomplete [role=option]").filter(has_text="primary")
        expect(option).to_be_visible()
        option.click()
        expect(search).to_have_text('track.primary == "method"')
        page.wait_for_function(
            "new URLSearchParams(location.search).get('q')==='track.primary == \"method\"'"
        )
        page.locator(".query-field").first.hover()
        expect(page.locator(".cm-tooltip-hover")).to_contain_text("track.primary")
        page.locator("#search-clear").click()
        expect(search).to_have_text("")
        assert url_query(page) == ""

        # Paste real clipboard text; line breaks outside literals become spaces.
        pasted = 'code.linked == True\n and title != "A  B"'
        expected = 'code.linked == True and title != "A  B"'
        page.evaluate("(text) => navigator.clipboard.writeText(text)", pasted)
        modifier = "Meta" if page.evaluate("navigator.platform.startsWith('Mac')") else "Control"
        search.press(modifier + "+v")
        expect(search).to_have_text(expected)
        page.wait_for_function("(q) => new URLSearchParams(location.search).get('q')===q", arg=expected)
        page.go_back()
        expect(search).to_have_text("")
        assert url_query(page) == ""
        assert not errors
        browser.close()


def test_editor_wrap_and_ime(server_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for width in (1440, 390):
            page = browser.new_page(
                viewport={"width": width, "height": 900}, is_mobile=width < 500, has_touch=width < 500
            )
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(server_url)
            search = page.locator("#search")
            expect(search).to_be_editable()
            search.scroll_into_view_if_needed()
            box = page.locator(".command-box")
            normal = box.bounding_box()
            long_query = " and ".join(["code.linked == True"] * 55)
            search.fill(long_query)
            expect(search).to_have_text(long_query)
            # Measure after the debounced query has updated the toolbar.
            expect(page.locator("#filter-count")).to_have_text("55")
            grown = box.bounding_box()
            assert normal and grown and grown["height"] > normal["height"]
            assert grown["width"] == normal["width"]
            assert grown["height"] <= 90
            assert page.locator("#query-editor .cm-scroller").evaluate(
                "(node) => node.scrollHeight > node.clientHeight"
            )
            assert page.evaluate(
                "() => document.querySelector('.filter-open').getBoundingClientRect().left >= "
                "document.querySelector('.command-box').getBoundingClientRect().right - 1"
            )
            assert grown["width"] <= width
            page.locator("#search-clear").click()
            expect(search).to_have_text("")
            if width < 500:
                search.fill("technical_details.")
                search.press("Control+Space")
                expect(page.locator(".cm-tooltip-autocomplete")).to_be_visible()
                expect(page.locator(".cm-completionInfo")).to_be_visible()
                page.wait_for_function(
                    """() => {const list=document.querySelector('.cm-tooltip-autocomplete > ul');
                    const info=document.querySelector('.cm-completionInfo');
                    return list&&info&&info.getBoundingClientRect().top>=list.getBoundingClientRect().bottom-1
                        &&document.documentElement.scrollWidth<=innerWidth}"""
                )
                page.locator("#search-clear").click()
            page.locator("#syntax-open").click()
            expect(page.locator("#query-help")).to_be_visible()
            if width < 500:
                preset = page.locator("#query-examples button").last
                preset.scroll_into_view_if_needed()
                expect(preset).to_be_visible()
                expect(page.locator("#query-browse")).to_be_visible()
            # Clicking the footer catches stacking bugs when a paper card lies behind it.
            page.locator("#query-browse").click()
            expect(page.locator("#filter-dialog")).to_be_visible()
            page.locator("#filter-done").click()
            search.focus()
            search.evaluate(
                "(node) => node.dispatchEvent(new CompositionEvent('compositionstart', {bubbles:true}))"
            )
            search.fill("世界模型")
            page.wait_for_timeout(250)
            assert url_query(page) == ""
            search.evaluate(
                "(node) => node.dispatchEvent(new CompositionEvent('compositionend', {bubbles:true}))"
            )
            page.wait_for_function("new URLSearchParams(location.search).get('q')==='世界模型'")
            expect(search).to_have_text("世界模型")
            assert not errors
            page.close()
        browser.close()
