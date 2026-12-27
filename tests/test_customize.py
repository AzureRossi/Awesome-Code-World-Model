"""Card/Table/Compare preferences and responsive field selection."""

import json
from urllib.parse import parse_qs, urlencode, urlsplit

from playwright.sync_api import expect, sync_playwright

DEFAULT_COLUMNS = ["paper", "date", "track", "venue", "github_stars", "hf_upvotes", "links"]
COMPARE_IDS = ["auraworld", "3dscenebench", "narcissus"]


def fields(page):
    return page.locator(".research-table thead th").evaluate_all("els=>els.map(e=>e.dataset.field)")


def preferences(page):
    return page.evaluate("JSON.parse(localStorage.getItem('cwm-display'))")


def compare_width(page):
    return page.locator(".cmp-scroll").evaluate(
        """el=>({available:el.clientWidth,table:el.querySelector('table').getBoundingClientRect().width,
                  scroll:el.scrollWidth})"""
    )


def test_card_and_table_customize_preferences(server_url, catalog_data):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 950})
        page.context.grant_permissions(["clipboard-read", "clipboard-write"])
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(server_url)
        card = page.locator(".paper-card:has(.card-tag:nth-child(4))").first
        paper_id = card.get_attribute("data-paper")
        card = page.locator(f'.paper-card[data-paper="{paper_id}"]')
        tags = card.locator(".card-tag:visible")
        assert 1 <= tags.count() <= 3
        more = card.locator(".tag-more")
        expect(more).to_be_visible()
        more.press("Enter")
        expect(more).to_have_attribute("aria-expanded", "true")
        assert tags.count() > 3
        more.press("Enter")
        assert tags.count() <= 3

        # Draft edits do not change the underlying cards, query, or selection.
        page.locator("#customize-open").click()
        expect(page.locator("#customize-title")).to_have_text("Customize tags")
        defaults = page.locator("#customize-selected li[data-field-id]").evaluate_all(
            "els=>els.map(e=>e.dataset.fieldId)"
        )
        assert defaults == ["domain", "code_role"]
        domain = page.locator('[data-picker-leaf="domain"]')
        papers = catalog_data[0]["papers"]
        covered = sum(bool(p.get("domains")) for p in papers)
        expect(page.locator(".paper-card")).to_have_count(len(papers))
        expect(domain.locator(".picker-count")).to_have_text(f"{covered}/{len(papers)}")
        group = domain.locator("xpath=ancestor::section[contains(@class,'picker-branch')][1]")
        select_all = group.locator(":scope > .picker-group-row [data-picker-group]")
        assert select_all.evaluate("e=>e.indeterminate")
        select_all.check()
        assert group.locator("[data-field-toggle]").evaluate_all("els=>els.every(e=>e.checked)")
        select_all.uncheck()
        assert group.locator("[data-field-toggle]").evaluate_all("els=>els.every(e=>!e.checked)")
        page.locator("#customize-search").fill("no-such-field")
        expect(page.locator(".picker-empty")).to_be_visible()
        page.locator("#customize-clear").click()
        expect(page.locator("#customize-count")).to_have_text("0")
        page.locator("#customize-reset").click()
        expect(page.locator("#customize-search")).to_have_value("")
        page.locator('[data-field-up="code_role"]').click()
        expect(page.locator('[data-field-down="code_role"]')).to_be_focused()
        page.locator('[data-field-hide="domain"]').click()
        assert card.locator(".card-tag").count() > 0
        page.keyboard.press("Escape")
        expect(page.locator("#customize-dialog")).to_be_hidden()
        expect(page.locator("#customize-open")).to_be_focused()
        page.locator("#customize-open").click()
        expect(page.locator('[data-field-hide="domain"]')).to_be_visible()
        page.locator('[data-field-hide="domain"]').click()
        page.locator('[data-field-hide="code_role"]').click()
        page.locator("#customize-apply").click()
        expect(page.locator(".card-tags")).to_have_count(0)
        expect(card.locator(".card-links")).to_be_visible()
        assert preferences(page)["tags"] == []
        assert parse_qs(urlsplit(page.url).query, keep_blank_values=True)["tags"] == [""]
        page.reload()
        expect(page.locator(".card-tags")).to_have_count(0)

        page.locator('[data-view="table"]').click()
        expect(page.locator(".research-table")).to_be_visible()
        assert fields(page) == DEFAULT_COLUMNS
        assert page.locator(".research-table-scroll").evaluate(
            "e=>Math.abs(e.clientWidth-e.querySelector('table').getBoundingClientRect().width)<=2"
        )
        expect(page.locator(".research-table th[draggable]")).to_have_count(0)
        expect(page.locator(".research-table thead .column-sort")).to_have_count(3)
        stars = page.locator('th[data-field="github_stars"]')
        stars.locator("button").click()
        expect(page.locator("#result-sort")).to_have_value("stars")
        stars.locator("button").press("Enter")
        expect(stars).to_have_attribute("aria-sort", "ascending")
        expect(page.locator("#result-sort")).to_have_value("stars-asc")
        stars.locator("button").click()
        expect(stars).to_have_attribute("aria-sort", "descending")
        ordered = page.locator(".research-table tbody tr[data-paper]").evaluate_all(
            "els=>els.map(e=>e.dataset.paper)"
        )
        page.locator("#customize-open").click()
        page.locator('[data-field-id="links"]').drag_to(
            page.locator('[data-field-id="date"]'), target_position={"x": 8, "y": 15}
        )
        expect(page.locator("#customize-selected li").first).to_have_attribute("data-field-id", "links")
        page.locator("#customize-reset").click()
        page.locator('[data-field-up="links"]').click()
        page.locator("#customize-search").fill("TL;DR")
        page.locator('[data-field-toggle="tldr"]').check()
        page.locator("#customize-apply").click()
        assert fields(page)[-3:] == ["links", "hf_upvotes", "tldr"]
        assert (
            page.locator(".research-table tbody tr[data-paper]").evaluate_all(
                "els=>els.map(e=>e.dataset.paper)"
            )
            == ordered
        )
        page.reload()
        assert fields(page)[-3:] == ["links", "hf_upvotes", "tldr"]
        page.locator(".export-menu summary").click()
        page.locator("#results-share").click()
        expect(page.locator("#toast")).to_have_text("Link copied.")
        shared = page.evaluate("navigator.clipboard.readText()")
        receiver = browser.new_page(viewport={"width": 1440, "height": 950})
        receiver.goto(shared)
        expect(receiver.locator(".research-table")).to_be_visible()
        assert fields(receiver)[-3:] == ["links", "hf_upvotes", "tldr"]
        receiver.locator('[data-view="list"]').click()
        expect(receiver.locator(".card-tags")).to_have_count(0)
        receiver.locator('[data-view="table"]').click()
        expect(receiver.locator("#column-count")).to_have_text(f"{len(fields(receiver))} columns")
        receiver.locator("#reset-columns").click()
        assert fields(receiver) == DEFAULT_COLUMNS
        expect(receiver.locator("#reset-columns")).to_be_hidden()
        receiver.close()
        page.locator("#customize-open").click()
        page.locator("#customize-reset").click()
        assert fields(page)[-1] == "tldr"
        page.locator("#customize-apply").click()
        assert fields(page) == DEFAULT_COLUMNS
        assert preferences(page)["tags"] == []
        page.locator('[data-view="list"]').click()
        expect(page.locator(".card-tags")).to_have_count(0)
        before = preferences(page)
        legacy = {
            "query": "code.linked == True",
            "layout": "table",
            "entity": "datasets",
            "sort": "oldest",
            "display": {"fields": ["tldr"], "compareFields": ["date"], "tags": ["tasks"]},
        }
        page.evaluate("preset=>localStorage.setItem('cwm-search-preset', JSON.stringify(preset))", legacy)
        page.locator("#syntax-open").click()
        page.locator("#query-saved button").click()
        expect(page.locator('[data-view="list"]')).to_have_attribute("aria-pressed", "true")
        assert parse_qs(urlsplit(page.url).query)["q"] == [legacy["query"]]
        assert "entity" not in parse_qs(urlsplit(page.url).query)
        expect(page.locator("#result-sort")).to_have_value("stars")
        assert preferences(page) == before
        assert preferences(page)["fields"] == DEFAULT_COLUMNS[1:]
        assert preferences(page)["tags"] == []
        assert not errors
        browser.close()


def test_compare_width_and_draft_tree(server_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 950})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(server_url + "/?" + urlencode({"compare": ",".join(COMPARE_IDS)}))
        expect(page.locator("#compare-dialog")).to_be_visible()
        width = compare_width(page)
        assert abs(width["available"] - width["table"]) <= 2
        assert width["scroll"] <= width["available"] + 2

        page.locator("#compare-customize-open").click()
        panel = page.locator("#customize-dialog")
        expect(panel).to_be_visible()
        assert 760 <= panel.bounding_box()["width"] <= 880
        search = page.locator("#customize-search")
        search.fill("memory")
        leaf = page.locator('[data-field-toggle="technical_details.memory.content"]')
        expect(leaf).to_be_visible()
        branch = leaf.locator("xpath=ancestor::section[contains(@class,'picker-branch')][1]")
        group = branch.locator(":scope > .picker-group-row [data-picker-group]")
        leaf.scroll_into_view_if_needed()
        leaf.evaluate("(e)=>window.originalLeaf=e")
        start = leaf.bounding_box()["y"]
        leaf.uncheck()
        expect(leaf).to_be_focused()
        assert leaf.evaluate("(e)=>window.originalLeaf===e")
        assert abs(leaf.bounding_box()["y"] - start) <= 1
        leaf.check()
        assert leaf.evaluate("(e)=>window.originalLeaf===e")
        assert abs(leaf.bounding_box()["y"] - start) <= 1

        # Group selection includes all displayed fields.
        search.fill("")
        page.locator('[data-picker-category="Model Architecture"]').click()
        expect(page.locator("#customize-tree [aria-expanded]")).to_have_count(0)
        parent = branch
        parent_check = parent.locator(":scope > .picker-group-row [data-picker-group]")
        parent_check.check()
        assert parent.locator("[data-field-toggle]").evaluate_all("els=>els.every(e=>e.checked)")
        parent_check.uncheck()
        assert parent.locator("[data-field-toggle]").evaluate_all("els=>els.every(e=>!e.checked)")

        # A search-scoped group acts only on matching descendants, then clearing
        # search restores the category and partial selection.
        search.fill("memory.content")
        expect(leaf).to_be_visible()
        group = leaf.locator("xpath=ancestor::section[contains(@class,'picker-branch')][1]").locator(
            ":scope > .picker-group-row [data-picker-group]"
        )
        group.check()
        assert leaf.is_checked()
        search.fill("")
        expect(leaf).to_be_visible()
        assert parent_check.evaluate("e=>e.indeterminate")
        page.locator('[data-field-hide="technical_details.memory.content"]').click()
        assert not parent_check.is_checked()
        page.locator("#customize-cancel").click()
        expect(page.locator("#compare-customize-open")).to_be_focused()
        page.locator("#compare-customize-open").click()
        expect(page.locator('[data-field-hide="technical_details.memory.content"]')).to_be_visible()
        page.locator('[data-field-hide="technical_details.memory.content"]').click()
        page.locator("#customize-apply").click()
        assert "technical_details.memory.content" not in preferences(page)["compareFields"]
        assert preferences(page)["tags"] == ["domain", "code_role"]
        assert preferences(page)["fields"] == DEFAULT_COLUMNS[1:]

        # Selection changes and manual widths retain the adaptive table geometry.
        page.locator('.cmp-remove[data-compare="narcissus"]').click()
        width = compare_width(page)
        assert abs(width["available"] - width["table"]) <= 2
        handle = page.locator('[data-resize="auraworld"]')
        rect = handle.bounding_box()
        page.mouse.move(rect["x"] + rect["width"] / 2, rect["y"] + rect["height"] / 2)
        page.mouse.down()
        page.mouse.move(rect["x"] + rect["width"] / 2 + 65, rect["y"] + rect["height"] / 2)
        page.mouse.up()
        expect(page.locator("#compare-auto-widths")).to_be_visible()
        page.locator("#compare-auto-widths").click()
        width = compare_width(page)
        assert abs(width["available"] - width["table"]) <= 2

        page.set_viewport_size({"width": 390, "height": 850})
        width = compare_width(page)
        assert width["table"] > width["available"]
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.locator(".cmp-scroll").evaluate("e=>e.scrollLeft=150")
        assert page.locator(".cmp-scroll").evaluate("e=>e.scrollLeft") > 0
        page.locator("#compare-customize-open").click()
        expect(panel).to_be_visible()
        expect(page.locator('[data-customize-pane="selected"]')).to_be_visible()
        page.locator("#customize-tree").evaluate("e=>e.scrollTop=220")
        tree_top = page.locator("#customize-tree").evaluate("e=>e.scrollTop")
        page.locator('[data-customize-pane="selected"]').click()
        expect(page.locator("#customize-selected")).to_be_visible()
        page.locator('[data-customize-pane="fields"]').click()
        assert page.locator("#customize-tree").evaluate("e=>e.scrollTop") == tree_top
        page.keyboard.press("Escape")
        expect(page.locator("#compare-dialog")).to_be_visible()
        expect(page.locator("#compare-customize-open")).to_be_focused()
        assert not errors
        browser.close()


def test_table_missing_zero_and_title_fallback(server_url, built_site):
    payload = json.loads(
        (built_site / "catalog.js").read_text().removeprefix("window.CWM_CATALOG = ").removesuffix(";\n")
    )
    first, second = payload["papers"][:2]
    first.pop("short_title", None)
    first["title"] = "An unusually long full paper title " * 8
    for publication in first["publications"]:
        publication.pop("title", None)
    first["github_stars"] = [
        {"role": "official", "repository": "org/zero", "url": "https://github.com/org/zero", "stars": 0}
    ]
    first.pop("hf_upvotes", None)
    second.pop("github_stars", None)
    second["hf_upvotes"] = {"upvotes": 0, "url": "https://huggingface.co/papers/fixture"}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 950})
        page.route(
            "**/catalog.js",
            lambda route: route.fulfill(
                content_type="application/javascript",
                body="window.CWM_CATALOG = " + json.dumps(payload) + ";",
            ),
        )
        page.goto(server_url + "/?layout=table")
        first_row = page.locator(f'tr[data-paper="{first["id"]}"]')
        second_row = page.locator(f'tr[data-paper="{second["id"]}"]')
        expect(first_row.locator('[data-field="github_stars"]')).to_have_text("0")
        expect(first_row.locator('[data-field="hf_upvotes"]')).to_have_text("—")
        expect(second_row.locator('[data-field="github_stars"]')).to_have_text("—")
        expect(second_row.locator('[data-field="hf_upvotes"]')).to_have_text("0")
        expect(first_row.locator(".detail-link")).to_contain_text("An unusually long full paper title")
        assert first_row.locator(".detail-link").evaluate("e=>getComputedStyle(e).webkitLineClamp") == "2"
        page.set_viewport_size({"width": 390, "height": 850})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        scroll = page.locator(".research-table-scroll")
        scroll.evaluate("e=>e.scrollLeft=230")
        assert scroll.evaluate("e=>e.scrollLeft") > 0
        browser.close()


def test_customized_table_columns_are_reachable(server_url):
    extra = [
        ("tldr", "TL;DR"),
        ("abstract", "abstract"),
        ("model_roles", "models"),
        ("data", "Datasets"),
        ("technical_details.memory.mechanism", "memory"),
        ("technical_details.models.note", "note"),
        ("technical_details.training.stages.data.note", "note"),
        ("technical_details.evaluations.comparisons.note", "note"),
        ("components.note", "note"),
        ("technical_details.training.note", "note"),
    ]
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for width in (1440, 390):
            page = browser.new_page(
                viewport={"width": width, "height": 900}, is_mobile=width < 500, has_touch=width < 500
            )
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(server_url + "/?layout=table")
            rail = page.locator(".research-table-xscroll")
            scroller = page.locator(".research-table-scroll")
            if width == 1440:
                expect(rail).to_be_hidden()
            else:
                expect(rail).to_be_visible()

            page.locator("#customize-open").click()
            options = page.locator("#customize-tree .picker-leaf:visible")
            # Measure both rows in the same frame while the dialog animates.
            first, second = options.evaluate_all(
                "els => els.slice(0, 2).map(el => el.getBoundingClientRect().y)"
            )
            assert (abs(first - second) <= 1) == (width == 1440)
            for field, search in extra:
                page.locator("#customize-search").fill(search)
                page.locator(f'[data-field-toggle="{field}"]').check()
            for field, _ in extra[-5:]:
                expect(page.locator(f'[data-field-id="{field}"] .picker-name')).to_have_text(field)
            page.locator("#customize-apply").click()

            assert fields(page) == DEFAULT_COLUMNS + [field for field, _ in extra]
            for field, _ in extra[-5:]:
                header = page.locator(f'th[data-field="{field}"]')
                expect(header).to_have_attribute("title", field)
                label = header.locator(".th-label").inner_text()
                assert label and "." not in label and "_" not in label
            expect(rail).to_be_visible()
            assert scroller.evaluate("e=>e.scrollWidth > e.clientWidth")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            # Applying a new field reveals it rather than leaving all additions off screen.
            first_added = page.locator('th[data-field="tldr"]')
            assert scroller.evaluate("e=>e.scrollLeft") > 0
            assert first_added.evaluate(
                """e=>{const scroller=e.closest('.research-table-scroll'), r=e.getBoundingClientRect(),
                    fixed=scroller.querySelector('thead th').getBoundingClientRect(), end=scroller.getBoundingClientRect().right;
                    return r.left < end && r.right > fixed.right}"""
            )

            # Native range keyboard motion reaches the last selected field and keeps
            # the frozen first column visible. The table can still scroll normally.
            fixed = page.locator('.research-table th[data-field="paper"]')
            fixed_x = fixed.bounding_box()["x"]
            rail.press("End")
            page.wait_for_function(
                """()=>{const e=document.querySelector('.research-table-scroll');return Math.abs(e.scrollLeft-(e.scrollWidth-e.clientWidth))<=1}"""
            )
            assert abs(fixed.bounding_box()["x"] - fixed_x) <= 1
            last_header = page.locator('th[data-field="technical_details.training.note"]')
            assert last_header.evaluate(
                """e=>{const r=e.getBoundingClientRect(),scroll=e.closest('.research-table-scroll').getBoundingClientRect();return r.right<=scroll.right+1&&r.left<scroll.right}"""
            )
            rail.press("Home")
            page.wait_for_function("document.querySelector('.research-table-scroll').scrollLeft===0")
            scroller.hover()
            page.mouse.wheel(750, 0)
            page.wait_for_function("document.querySelector('.research-table-scroll').scrollLeft>0")
            assert abs(float(rail.input_value()) - scroller.evaluate("e=>e.scrollLeft")) <= 1

            page.reload()
            assert fields(page) == DEFAULT_COLUMNS + [field for field, _ in extra]
            expect(rail).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert not errors
            page.close()
        browser.close()


def test_detail_specialized_records_keep_remaining_facts(server_url, built_site):
    payload = json.loads(
        (built_site / "catalog.js").read_text().removeprefix("window.CWM_CATALOG = ").removesuffix(";\n")
    )
    first = payload["papers"][0]
    evidence = {
        "source": "https://example.org/fixture",
        "location": "Table 2",
        "checked": "2026-12-19",
        "note": "Measure-specific evidence context",
    }
    technical = first.setdefault("technical_details", {})
    technical["datasets"] = [
        {
            "id": "fixture-corpus",
            "name": "Fixture corpus",
            "access": "public",
            "license": "Fixture licence",
            "modalities": ["video"],
            "annotations": ["Fixture segmentation"],
            "paired_with": ["fixture-paired"],
            "exclusions": ["Fixture exclusion"],
            "note": "Dataset-specific note",
            "scale": [
                {
                    "qualifier": "exact",
                    "value": 12,
                    "unit": "samples",
                    "purpose": "training",
                    "evidence": evidence,
                }
            ],
            "releases": [
                {
                    "subset": "Evaluation subset",
                    "released": True,
                    "coverage": "partial",
                    "access": "public",
                    "released_on": "2026-12-01",
                    "purpose": ["evaluation"],
                    "note": "Release-specific note",
                }
            ],
        },
        {"id": "fixture-paired", "name": "Paired observations"},
    ]
    technical["benchmarks"] = [
        {
            "id": "fixture-protocol",
            "name": "Fixture protocol",
            "input": "Fixture input",
            "artifact": "Fixture artifact",
            "checks": "Fixture checks",
            "caveat": "Fixture caveat",
            "source": evidence["source"],
            "note": "Protocol-specific note",
        }
    ]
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
        page.goto(server_url + "/?" + urlencode({"paper": first["id"]}))
        detail = page.locator("#detail-dialog")
        expect(detail).to_be_visible()
        dataset = detail.locator(".detail-datasets .dataset-row").first
        dataset.locator(".cell-notes summary").click()
        details = dataset.locator(".fact-block").filter(has_text="Dataset-specific note").first
        expect(details).to_be_visible()
        for fact in (
            "Fixture licence",
            "Fixture segmentation",
            "fixture-paired",
            "Fixture exclusion",
            "Dataset-specific note",
        ):
            expect(details).to_contain_text(fact)
        expect(details.locator(".fact-evidence")).to_have_attribute("href", evidence["source"])
        expect(details).to_contain_text(evidence["note"])
        release = dataset.locator(".fact-block").filter(has_text="Release-specific note").first
        expect(release).to_be_visible()
        expect(release).to_contain_text("2026-12-01")
        expect(release).to_contain_text("Release-specific note")
        protocol = detail.locator(".detail-benchmarks .fact-block").first
        expect(protocol).to_be_visible()
        expect(protocol).to_contain_text("Protocol-specific note")
        expect(protocol).not_to_contain_text("fixture-protocol")
        expect(detail.locator(".detail-benchmarks")).to_contain_text("Fixture protocol")
        browser.close()


def test_card_topic_overflow_discloses_unique_destinations(server_url, built_site):
    public = json.loads((built_site / "papers.json").read_text())
    memberships = public["taxonomy"]["reverse"]["3dscenebench"]
    destinations = list(dict.fromkeys((member["tab"], member["node"]) for member in memberships))
    assert len(destinations) > 1
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for width in (1440, 390):
            page = browser.new_page(viewport={"width": width, "height": 900}, reduced_motion="reduce")
            page.goto(server_url)
            card = page.locator('.paper-card[data-paper="3dscenebench"]')
            summary = card.locator(".curated-more summary")
            choices = card.locator(".curated-topic-list")
            expect(summary.locator(".curated-more-count")).to_have_text(f"+{len(destinations) - 1}")
            expect(choices).to_be_hidden()
            original = page.url
            summary.click()
            expect(choices).to_be_visible()
            assert page.url == original
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert card.locator(".curated-topics [data-goto-node]").evaluate_all(
                "els=>els.map(el=>[el.dataset.gotoTab,el.dataset.gotoNode])"
            ) == [list(destination) for destination in destinations]
            summary.click()
            expect(choices).to_be_hidden()
            summary.press("Enter")
            expect(choices).to_be_visible()
            summary.press("Space")
            expect(choices).to_be_hidden()
            summary.click()
            choices.locator("button").first.click()
            expect(page.locator("#taxonomy-content")).to_be_visible()
            tab, node = destinations[1]
            params = parse_qs(urlsplit(page.url).query)
            assert params["tab"] == [tab] and params["node"] == [node]
            page.close()
        browser.close()


def test_table_expansion_replaces_preview(server_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for width in (1280, 390):
            page = browser.new_page(viewport={"width": width, "height": 800})
            page.goto(server_url + "/?layout=table&fields=authors,data")
            row = page.locator('tr[data-paper="holodeck"]')
            authors = row.locator('td[data-field="authors"]')
            toggle = authors.locator("summary")
            height = toggle.bounding_box()["height"]
            toggle.click()
            assert authors.inner_text().count("Yue Yang") == 1
            expect(authors).to_contain_text("Christopher Clark")
            assert toggle.bounding_box()["height"] > height
            assert row.locator("th").evaluate("el => getComputedStyle(el).verticalAlign") == "top"
            toggle.press("Enter")
            assert toggle.bounding_box()["height"] == height
            rich = page.locator(".matrix-cell-rich").first
            rich.locator(":scope > summary").click()
            expect(rich.locator(".matrix-cell-preview").first).to_be_hidden()
            expect(rich.locator(":scope > div")).to_be_visible()
            page.close()
        browser.close()


def test_compare_preserves_interleaved_fields_and_empty_reasons(server_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 920})
        url = server_url + "/?compare=" + ",".join(COMPARE_IDS) + "&cfields="
        page.goto(url + "date,authors,tldr")
        expect(page.locator("#compare-dialog")).to_be_visible()
        expect(page.locator(".cmp-table th[draggable]")).to_have_count(0)
        page.locator("#compare-hide-empty").uncheck()
        page.locator("#compare-customize-open").click()
        page.locator('[data-field-up="tldr"]').click()
        page.locator("#customize-apply").click()
        expect(page.locator(".cmp-table tbody th[scope=row]")).to_have_text(["Published", "TL;DR", "Authors"])
        assert parse_qs(urlsplit(page.url).query)["cfields"] == ["date,tldr,authors"]
        page.reload()
        page.locator("#compare-hide-empty").uncheck()
        expect(page.locator(".cmp-table tbody th[scope=row]")).to_have_text(["Published", "TL;DR", "Authors"])
        page.goto(url)
        expect(page.locator(".cmp-table tbody")).to_have_text("Choose fields in Customize.")
        page.goto(url + "technical_details.memory.mechanism")
        expect(page.locator(".cmp-table tbody")).to_have_text("No data recorded for these fields.")
        page.goto(url + "verification.basis")
        page.locator("#compare-differences").check()
        expect(page.locator(".cmp-table tbody")).to_have_text("No differences in the selected fields.")
        browser.close()


def test_world_state_reading_and_contextual_help(server_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1300, "height": 900})
        page.goto(server_url + "/papers.html?compare=drivemirror,auraworld&cfields=world_states")
        dialog = page.locator("#compare-dialog")
        expect(dialog).to_be_visible()
        text = dialog.inner_text()
        for slug in ("benchmark-scene", "policy-test-scene", "task-world", "Id:", "Checked "):
            assert slug not in text
        expect(dialog.locator("tbody td").first.locator("article")).to_have_count(2)
        expect(dialog.locator("tbody td").last).to_contain_text("Continues to evolve")
        scope = dialog.locator('[data-info="technical_details.world_states.scope"]').first
        tip = dialog.get_by_role("tooltip")
        scope.hover()
        expect(tip).to_contain_text("Which scene")
        page.mouse.move(1, 1)
        expect(tip).to_be_hidden()
        persistence = dialog.locator('[data-info="technical_details.world_states.persistence.scope"]').first
        page.keyboard.press("Tab")
        persistence.focus()
        expect(tip).to_contain_text("Boundary outside")
        page.keyboard.press("Escape")
        expect(tip).to_be_hidden()
        expect(dialog).to_be_visible()
        browser.close()
