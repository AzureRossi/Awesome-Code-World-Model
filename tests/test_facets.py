"""Real-browser coverage for draft faceted search and precise linked queries."""

import json
from urllib.parse import parse_qs, urlencode, urlsplit

from playwright.sync_api import expect, sync_playwright


def query(page):
    return parse_qs(urlsplit(page.url).query).get("q", [""])[0]


def choose(page, path, value):
    return page.locator(
        f"[data-facet-path={json.dumps(path)}][data-facet-value={json.dumps(json.dumps(value))}]"
    )


def test_faceted_draft_counts_and_scroll_stability(server_url, built_site):
    papers = json.loads((built_site / "papers.json").read_text())["papers"]
    code_ids = {p["id"] for p in papers if any(r["kind"] == "code" for r in p.get("resources", []))}
    tracks = {"benchmark", "dataset"}
    expected = {p["id"] for p in papers if p.get("track", {}).get("primary") in tracks}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for width, height in [(1440, 960), (390, 844)]:
            page = browser.new_page(viewport={"width": width, "height": height}, reduced_motion="reduce")
            page.goto(server_url)
            page.locator("#filter-open").click()
            expect(page.locator("#filter-done")).to_have_text(f"Show {len(papers)} papers")
            code = choose(page, "code.linked", True)
            expect(code.locator("..").locator(".facet-count")).to_have_text(str(len(code_ids)))
            y = code.bounding_box()["y"]
            code.check()
            expect(page.locator("#filter-done")).to_have_text(f"Show {len(code_ids)} papers")
            assert abs(code.bounding_box()["y"] - y) <= 1
            assert query(page) == ""
            page.locator("#filter-cancel").click()
            page.locator("#filter-open").click()
            expect(code).not_to_be_checked()
            expect(page.locator('[data-filter-category="Verification"]')).to_be_visible()
            choose(page, "track.primary", "benchmark").check()
            choose(page, "track.primary", "dataset").check()
            expect(page.locator("#filter-done")).to_have_text(f"Show {len(expected)} papers")
            code.check()
            expect(page.locator("#filter-done")).to_have_text(f"Show {len(expected & code_ids)} papers")
            page.locator("#filter-done").click()
            assert {
                p for p in page.locator(".paper-card").evaluate_all("els=>els.map(e=>e.dataset.paper)")
            } == expected & code_ids
            page.locator("#filter-open").click()
            expect(code).to_be_checked()
            page.locator("#filter-field-search").fill("weights.linked")
            weights = choose(page, "weights.linked", True)
            weights.check()
            expect(page.locator("#filter-field-search")).to_have_value("weights.linked")
            page.locator("#filter-cancel").click()
            assert "weights.linked" not in query(page)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            page.close()
        browser.close()


def test_complex_query_keeps_independent_bindings_and_restores_simple_facets(server_url):
    command = '"world" in search_text and published >= "2026-01-01" and published <= "2026-12-31" and code.linked == True'
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.goto(server_url + "/?" + urlencode({"q": command}))
        page.locator("#filter-open").click()
        expect(choose(page, "code.linked", True)).to_be_checked()
        expect(page.locator("#facet-chips")).to_contain_text("Query expression")
        page.locator("#filter-field-search").fill("published")
        expect(page.locator('[data-facet-path="published"][data-facet-range="min"]')).to_have_value(
            "2026-01-01"
        )
        expect(page.locator('[data-facet-path="published"][data-facet-range="max"]')).to_have_value(
            "2026-12-31"
        )
        page.locator("#filter-cancel").click()
        assert query(page) == command
        page.locator("#filter-open").click()
        choose(page, "code.linked", True).uncheck()
        page.locator("#filter-done").click()
        assert '"world" in search_text' in query(page) and "code.linked" not in query(page)
        assert 'published >= "2026-01-01"' in query(page)
        page.close()
        browser.close()


def test_selected_filters_and_range_validation(server_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto(server_url)
        page.locator("#filter-open").click()
        expect(page.locator("#facet-chips")).to_be_hidden()
        expect(page.locator("#filter-dialog [data-quick-query]")).to_have_count(0)
        choose(page, "code.linked", True).check()
        choose(page, "weights.linked", True).check()
        expect(page.locator("#facet-chips [data-facet-edit]")).to_have_count(2)
        page.locator('[data-facet-edit="weights.linked"]').click()
        expect(choose(page, "weights.linked", True)).to_be_focused()
        page.locator('[data-facet-remove="weights.linked"]').click()
        expect(choose(page, "weights.linked", True)).not_to_be_checked()
        page.locator("#filter-clear").click()
        expect(page.locator("#facet-chips")).to_be_hidden()
        page.locator("#filter-field-search").fill("published")
        page.locator('[data-facet-path="published"][data-facet-range="min"]').fill("2026-05-01")
        end = page.locator('[data-facet-path="published"][data-facet-range="max"]')
        end.fill("2026-04-01")
        expect(page.locator("#filter-done")).to_be_disabled()
        end.fill("2026-06-01")
        expect(page.locator("#filter-done")).to_be_enabled()
        page.locator("#filter-cancel").click()
        assert query(page) == ""
        browser.close()


def test_filter_discovery_and_tag_help(server_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for width in (1280, 390):
            page = browser.new_page(viewport={"width": width, "height": 850}, has_touch=width == 390)
            page.goto(server_url)
            page.locator("#filter-open").click()
            expect(page.locator("#filter-dialog select, #facet-presets")).to_have_count(0)
            page.locator('[data-filter-category="World Modeling"]').click()
            states = page.locator('[data-module="technical_details.world_states"]')
            expect(page.locator(".facet-module > h4")).to_have_text(
                ["World states", "Simulation", "Reconstruction"]
            )
            expect(page.locator("#facet-body details")).to_have_count(0)
            expect(states.locator(".facet-field").first).to_be_visible()
            search = page.locator("#filter-field-search")
            for text in ("note", "contributions"):
                search.fill(text)
                expect(page.locator("#facet-body")).to_contain_text("No matching filters")
            search.fill("robotics")
            expect(page.locator('[data-field-path="domains"]')).to_contain_text("Embodied / robotics")
            page.locator('[data-filter-category="Classification"]').click()
            tasks = page.locator('[data-field-path="tasks"]')
            tasks.locator("input").first.focus()
            page.keyboard.press("Shift+Tab")
            expect(page.locator("#filter-dialog-help")).to_contain_text(
                "scene reconstruction or video generation"
            )
            page.keyboard.press("Escape")
            expect(page.locator("#filter-dialog-help")).to_be_hidden()
            tasks.locator(".facet-more").click()
            assert tasks.locator("input:visible").count() > 6
            assert tasks.evaluate("el => getComputedStyle(el).overflowY") == "visible"
            page.locator("#filter-cancel").click()
            page.locator("#customize-open").click()
            row = page.locator('[data-picker-leaf="domain"]')
            checked = row.locator("input").is_checked()
            if width == 390:
                row.locator("button").tap()
            else:
                row.locator("label").hover()
            expect(page.locator("#customize-dialog-help")).to_contain_text("Where the work applies")
            assert row.locator("input").is_checked() == checked
            page.close()
        browser.close()


def test_technical_facets_bind_rows_and_retain_negative_values(server_url, built_site):
    payload = json.loads(
        (built_site / "catalog.js").read_text().removeprefix("window.CWM_CATALOG = ").removesuffix(";\n")
    )
    papers = payload["papers"][:2]
    payload["papers"] = papers
    payload["curation"] = {"tabs": [], "reverse": {}, "cross_direction": {}}
    for paper in papers:
        paper["technical_details"] = {
            "world_states": [
                {
                    "id": "world",
                    "persistence": [
                        {"scope": "observation_view", "offscreen_evolves": True},
                        {"scope": "active_region", "offscreen_evolves": False},
                    ],
                }
            ],
            "video_generation": {"configurations": [{"id": "preview", "frame_rate": 12.5}]},
        }
    papers[1]["technical_details"]["world_states"][0]["persistence"][0]["offscreen_evolves"] = False
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.route(
            "**/catalog.js",
            lambda route: route.fulfill(
                content_type="application/javascript",
                body="window.CWM_CATALOG = " + json.dumps(payload) + ";",
            ),
        )
        page.goto(server_url)
        page.locator("#filter-open").click()
        search = page.locator("#filter-field-search")
        search.fill("world_persistence.scope")
        view = choose(page, "world_persistence.scope", "observation_view")
        view.check()
        expect(page.locator("#filter-done")).to_have_text("Show 2 papers")
        search.fill("world_persistence.offscreen_evolves")
        negative = choose(page, "world_persistence.offscreen_evolves", False)
        negative.check()
        expect(page.locator("#filter-done")).to_have_text("Show 1 paper")
        search.fill("frame_rate")
        minimum = page.locator(
            '[data-facet-path="technical_details.video_generation.configurations.frame_rate"][data-facet-range="min"]'
        )
        minimum.fill("12.5")
        expect(page.locator("#filter-done")).to_have_text("Show 1 paper")
        page.locator("#filter-done").click()
        expect(page.locator(".paper-card")).to_have_count(1)
        expect(page.locator(".paper-card")).to_have_attribute("data-paper", papers[1]["id"])
        assert "any(" in query(page) and "x.offscreen_evolves == False" in query(page)
        page.locator("#filter-open").click()
        search.fill("world_persistence.offscreen_evolves")
        expect(negative).to_be_checked()
        page.locator("#filter-cancel").click()
        browser.close()
