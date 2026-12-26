"""Browser acceptance tests for the library and generated documents."""

import json
import re
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

from playwright.sync_api import expect, sync_playwright

from cwm.catalog.loader import derive_catalog, load_catalog

ROOT = Path(__file__).resolve().parents[1]


CATALOG, VOCABULARIES = load_catalog(ROOT)
CATALOG = derive_catalog(CATALOG)
PAPERS = CATALOG["papers"]


def contrast(a, b):
    def luminance(color):
        color = color.strip().removeprefix("#")
        rgb = [int(color[i : i + 2], 16) / 255 for i in (0, 2, 4)]
        linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb]
        return sum(v * w for v, w in zip(linear, [0.2126, 0.7152, 0.0722]))

    low, high = sorted([luminance(a), luminance(b)])
    return (high + 0.05) / (low + 0.05)


def test_paper_types_fit_toolbar(server_url):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(server_url + "/papers.html")
        segments = page.locator("#type-segments")
        expect(segments.locator("button").first).to_be_visible()
        counts = segments.locator("strong").all_text_contents()
        segments.locator('[data-segment="method"]').click()
        expect(page.locator(".paper-card")).to_have_count(
            int(segments.locator('[data-segment="method"] strong').inner_text())
        )
        assert segments.locator("strong").all_text_contents() == counts
        segments.locator('[data-segment="all"]').click()
        expect(page.locator(".paper-card")).to_have_count(int(counts[0]))
        page.evaluate("document.fonts.ready")
        for width in (1272, 1024, 768, 390, 320):
            page.set_viewport_size({"width": width, "height": 900})
            assert segments.evaluate("el => el.scrollWidth <= el.clientWidth"), width
            assert page.locator(".type-row").evaluate("el => el.scrollWidth <= el.clientWidth"), width
        browser.close()


def test_paper_action_alignment(server_url):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(reduced_motion="reduce")
        for route, container in (("/?mode=taxonomy", ".member-meta"), ("/papers.html", ".paper-card-bottom")):
            page.goto(server_url + route)
            rows = page.locator(container + " .card-links")
            expect(rows.first).to_be_visible()
            page.evaluate("document.fonts.ready")
            for width in (1280, 390, 320):
                page.set_viewport_size({"width": width, "height": 900})
                assert rows.evaluate_all("""rows => rows.every(row => {
                    const center = el => {
                        const rect = el.getBoundingClientRect();
                        return rect.top + rect.height / 2;
                    };
                    const links = row.querySelector('.icon-links');
                    const actions = row.querySelectorAll('.paper-actions button');
                    return row.scrollWidth <= row.clientWidth + 1 && actions.length === 2 &&
                        !row.querySelector('svg') && [...actions].every(button =>
                            getComputedStyle(button, '::before').maskImage !== 'none' &&
                            Math.abs(center(button) - center(links)) <= 1);
                })"""), (route, width)
        browser.close()


def test_mobile_back_to_top_yields_to_paper_actions(server_url):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844}, has_touch=True)
        page.goto(server_url)
        page.evaluate("document.fonts.ready")
        button = page.locator("#back-to-top")
        compare = page.locator('.paper-card[data-paper="3dscenebench"] .compare-toggle')
        # Approach from below so the mobile button would normally reappear.
        compare.evaluate("""async el => {
            const target = scrollY + el.getBoundingClientRect().top + el.offsetHeight / 2 - innerHeight + 28;
            scrollTo({top:target + 150,behavior:'instant'});
            await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
            scrollTo({top:target,behavior:'instant'});
        }""")
        # Wait through the idle delay before checking the overlapping edge.
        page.wait_for_timeout(250)
        expect(button).to_be_hidden()
        assert compare.evaluate("""el => {
            const rect = el.getBoundingClientRect();
            return el.contains(document.elementFromPoint(rect.right - 2, rect.top + rect.height / 2));
        }""")
        compare.tap()
        expect(compare).to_have_attribute("aria-pressed", "true")
        browser.close()


def test_table_header_clears_toolbar_at_page_end(server_url):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(server_url + "/?layout=table")
        page.evaluate("document.fonts.ready")
        table = page.locator(".research-table-scroll")
        expect(table).to_be_visible()
        for width in (1440, 1100):
            page.set_viewport_size({"width": width, "height": 900})
            page.evaluate("scrollTo({top:document.documentElement.scrollHeight,behavior:'instant'})")
            table.evaluate("el => el.scrollTo({left:el.scrollWidth,top:el.scrollHeight})")
            page.wait_for_function(
                """() => {
                const toolbar = document.querySelector('.command-toolbar').getBoundingClientRect();
                const table = document.querySelector('.research-table-scroll').getBoundingClientRect();
                const header = document.querySelector('.research-table thead th').getBoundingClientRect();
                return scrollY + innerHeight >= document.documentElement.scrollHeight - 1 &&
                    header.top >= toolbar.bottom && header.bottom < innerHeight &&
                    Math.abs(header.left - table.left) < 2;
            }""",
                timeout=3000,
            )
        browser.close()


def test_result_count_motion_only_on_change(server_url):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(reduced_motion="no-preference")
        page.goto(server_url)
        page.evaluate("""() => {
            window.countChanges = 0;
            document.addEventListener('animationstart', event => {
                if (event.animationName === 'count-change') window.countChanges++;
            });
        }""")
        page.locator('[data-segment="survey"]').click()
        page.wait_for_function("window.countChanges === 1")
        expect(page.locator("#result-count")).not_to_have_class(re.compile("count-changed"))
        page.select_option("#result-sort", "stars")
        assert not page.locator("#result-count").evaluate("el => el.getAnimations().length")
        page.emulate_media(reduced_motion="reduce")
        page.locator('[data-segment="all"]').click()
        expect(page.locator(".paper-card")).to_have_count(len(PAPERS))
        assert page.evaluate("window.countChanges") == 1
        browser.close()


def test_detail_history_preserves_underlying_results(server_url):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        for route, selector in (("/", ".paper-card"), ("/?tab=understanding", ".member-card")):
            page.goto(server_url + route)
            card = page.locator(selector).first
            toggle = card.locator(".compare-toggle")
            toggle.click()
            pressed = toggle.get_attribute("aria-pressed")
            original = card.element_handle()
            card.locator("[data-detail]").first.click()
            expect(page.locator("#detail-dialog")).to_be_visible()
            page.go_back()
            expect(page.locator("#detail-dialog")).to_be_hidden()
            assert original.evaluate("card => card.isConnected")
            expect(toggle).to_have_attribute("aria-pressed", pressed)
        browser.close()


def test_detail_reading_and_section_navigation(server_url):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(reduced_motion="reduce")
        page.goto(server_url + "/papers.html?paper=cevr")
        dialog = page.locator("#detail-dialog")
        models = dialog.locator(".model-list")
        expect(models).to_be_visible()
        expect(dialog.get_by_text("All sections", exact=True)).to_have_count(0)
        reader = dialog.locator(".reader-body")
        expect(reader.locator("[data-page][hidden]")).to_have_count(0)
        overview = dialog.locator('[data-page="Overview"]')
        summary = overview.locator(".detail-summary")
        expect(summary).to_have_css("font-weight", "400")
        expect(summary.locator("strong")).to_have_text("TLDR：")
        expect(summary.locator("strong")).to_have_css("font-weight", "700")
        expect(overview.locator("dl")).to_have_count(1)
        expect(
            overview.locator(".detail-summary + .detail-abstract + .detail-facts + .classification")
        ).to_be_visible()
        expect(overview.locator("dt").first).to_have_text("Primary track")
        dialog.get_by_role("button", name="Models", exact=True).click()
        expect(dialog.locator("#dialog-title")).not_to_be_in_viewport()
        expect(models).to_be_in_viewport()
        expect(dialog.locator(".detail-nav [aria-current]")).to_have_attribute("aria-label", "Models")
        before = reader.evaluate("e => e.scrollTop")
        expect(models).to_be_visible()
        expect(models.locator(".model-row").first).to_contain_text("Generator")
        paper = next(paper for paper in PAPERS if paper["id"] == "cevr")
        checked = paper["technical_details"]["models"][0]["evidence"]["checked"]
        expect(models.locator(".fact-evidence").first).to_have_attribute("title", "Checked " + checked)
        assert "Checked " not in dialog.inner_text()
        for model in paper["technical_details"]["models"]:
            expect(models).to_contain_text(model["name"])
        expect(dialog.locator("#paper-technical")).not_to_contain_text("scene-program")
        expect(dialog.locator(".reading-entry").first).to_contain_text(
            paper["technical_details"]["code_usage"][0]["note"]
        )
        expect(dialog.locator(".provenance")).to_be_hidden()
        search = dialog.get_by_role("searchbox")
        search.fill("memoryless")
        expect(dialog.locator("mark").first).to_be_visible()
        expect(dialog.locator(".cell-notes[open]")).to_be_visible()
        search.fill("noSuchPaperFact")
        expect(dialog.get_by_role("status")).to_contain_text("No matches")
        search.press("Escape")
        expect(models).to_be_visible()
        expect(dialog.locator(".cell-notes[open]")).to_have_count(0)
        assert abs(reader.evaluate("e => e.scrollTop") - before) < 2
        for width in (1280, 320):
            page.set_viewport_size({"width": width, "height": 800})
            for index, title in [(1, "How it works"), (0, "Overview")]:
                if width == 320:
                    dialog.get_by_role("combobox").select_option(index=index)
                else:
                    dialog.get_by_role("button", name=title, exact=True).click()
                expect(dialog.locator(f'[data-page="{title}"]')).to_be_in_viewport()
                expect(reader.locator("[data-page][hidden]")).to_have_count(0)
                assert reader.evaluate("d => d.scrollWidth <= d.clientWidth")
            reader.evaluate("e => e.scrollTop = e.scrollHeight")
            expect(dialog.locator("#paper-sources")).to_be_in_viewport()
            expect(dialog.locator(".detail-nav [aria-current]")).to_have_attribute(
                "aria-label", "Sources & BibTeX"
            )
        browser.close()


def test_command_home(server_url, tmp_path):
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(viewport={"width": 1440, "height": 1000}, reduced_motion="reduce")
        context.grant_permissions(["clipboard-read", "clipboard-write"])
        page = context.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(server_url + "/papers.html")
        expect(page.locator(".paper-card")).to_have_count(len(PAPERS))

        def search(text):
            page.locator("#search").fill(text)
            page.locator("#search").blur()
            expect(page.locator("#search")).to_have_text(text)
            page.wait_for_function(
                '(text) => (new URLSearchParams(location.search).get("q") || "") === text', arg=text.strip()
            )

        search('track.primary == "benchmark" and "dataset" in track.secondary')
        card = page.locator('.paper-card[data-paper="physimcode"]')
        expect(card.locator(".track-more")).to_have_text("Benchmark +1")
        card.locator(".track-more").focus()
        expect(card.locator(".track-tooltip")).to_have_count(0)
        card.locator(".track-more").press("Enter")
        expect(card.locator(".track-more")).to_have_attribute("aria-expanded", "true")
        expect(card.locator(".track-tooltip")).to_contain_text("Secondary: Dataset")
        card.locator(".track-more").click()
        expect(card.locator(".track-more")).to_have_attribute("aria-expanded", "false")
        expect(card.locator(".track-tooltip")).to_have_count(0)
        card.locator("[data-detail]").click()
        expect(page.locator(".detail-tracks")).to_contain_text("Secondary: Dataset")
        page.keyboard.press("Escape")
        page.wait_for_function("!new URLSearchParams(location.search).has('paper')")

        for command, predicate in [
            ("code.linked == True", lambda x: any(r["kind"] == "code" for r in x.get("resources", []))),
            ("data.linked == True", lambda x: any(r["kind"] == "data" for r in x.get("resources", []))),
            (
                "public_data == True",
                lambda x: any(
                    d.get("access") == "public" for d in x.get("technical_details", {}).get("datasets", [])
                ),
            ),
            (
                'any(d.coverage == "partial" for d in technical_details.datasets)',
                lambda x: any(
                    d.get("coverage") == "partial" for d in x.get("technical_details", {}).get("datasets", [])
                ),
            ),
            (
                "missing(technical_details.training)",
                lambda x: "training" not in x.get("technical_details", {}),
            ),
            (
                '"closed_loop" in technical_details.interaction',
                lambda x: "closed_loop" in x.get("technical_details", {}).get("interaction", []),
            ),
        ]:
            search(command)
            actual = page.locator(".paper-card").evaluate_all("els=>els.map(el=>el.dataset.paper)")
            assert set(actual) == {x["id"] for x in PAPERS if predicate(x)}, command

        search('id == "worldrender"')
        expect(page.locator(".paper-card")).to_have_count(1)
        page.locator("#search").fill("track.primary ==")
        page.locator("#search").blur()
        expect(page.locator("#query-status")).to_contain_text("Showing last valid results")
        expect(page.locator(".paper-card")).to_have_count(1)
        assert parse_qs(urlsplit(page.url).query)["q"] == ['id == "worldrender"']
        search("")
        expect(page.locator(".paper-card")).to_have_count(len(PAPERS))

        # Facets build an OR within the selected track and AND across fields.
        page.locator("#filter-open").click()
        for value in ("benchmark", "dataset"):
            page.locator(
                f'[data-facet-path="track.primary"][data-facet-value={json.dumps(json.dumps(value))}]'
            ).check()
        expect(page.locator("#facet-chips")).to_contain_text("Benchmark / Dataset")
        page.locator('[data-facet-path="code.linked"][data-facet-value="true"]').check()
        expect(page.locator("#facet-chips")).to_contain_text("Code")
        page.locator("#filter-done").click()
        visible = page.locator(".paper-card").evaluate_all("els=>els.map(e=>e.dataset.paper)")
        assert set(visible) == {
            x["id"]
            for x in PAPERS
            if x.get("track", {}).get("primary") in {"benchmark", "dataset"}
            and any(r["kind"] == "code" for r in x.get("resources", []))
        }
        page.reload()
        assert page.locator(".paper-card").evaluate_all("els=>els.map(e=>e.dataset.paper)") == visible
        page.locator("#filter-open").click()
        expect(page.locator("#facet-chips")).to_contain_text("Benchmark / Dataset")
        page.locator("#filter-done").click()
        search("")

        assert page.locator("#result-sort option:not([hidden])").evaluate_all(
            "options => options.map(option => option.value)"
        ) == ["newest", "oldest", "stars", "stars-asc", "upvotes", "upvotes-asc", "title"]
        for sort in ["oldest", "newest", "title"]:
            page.select_option("#result-sort", sort)
            records = page.locator(".paper-card").evaluate_all("els=>els.map(el=>el.dataset.paper)")
            if sort != "title":
                dates = [next(p["published"] for p in PAPERS if p["id"] == id) for id in records]
                assert [x for x in dates if x] == sorted([x for x in dates if x], reverse=sort == "newest")

        expect(page.locator("#result-entity")).to_have_count(0)
        for layout in ["table", "list"]:
            page.locator(f'[data-view="{layout}"]').click()
            expect(page.locator(f'[data-view="{layout}"]')).to_have_attribute("aria-pressed", "true")
            counts = page.locator("#month-nav [data-month-link] .tl-count").all_text_contents()
            assert sum(map(int, counts)) == page.locator("#paper-list [data-paper]").count() == len(PAPERS)
        page.locator('[data-view="list"]').click()

        page.locator('.paper-card[data-paper="worldrender"] [data-detail]').click()
        expect(page.get_by_role("region", name="Technical Details")).to_be_visible()
        page.locator(".detail-nav").get_by_role("button", name="Overview").click()
        page.locator("#detail-content .detail-abstract summary").click()
        expect(page.locator("#detail-content .abstract")).to_be_visible()
        page.locator("#copy-citation").click()
        expect(page.locator("#toast")).to_have_text("BibTeX copied.")
        page.keyboard.press("Escape")
        for id in ("worldrender", "solarrenderer"):
            page.locator(f'.paper-card[data-paper="{id}"] [data-compare]').click()
        expect(page.locator("#back-to-top")).to_have_css("bottom", "84px")
        page.locator("#compare-open").click()
        expect(page.locator("#compare-content thead th")).to_have_count(3)
        expect(page.locator(".cmp-context")).to_have_count(2)
        page.locator("#compare-groups").click()
        expect(page.locator("[data-compare-collapse][aria-expanded=true]")).to_have_count(0)
        page.locator("#compare-groups").click()
        expect(page.locator("[data-compare-collapse][aria-expanded=false]")).to_have_count(0)
        group = page.locator("[data-compare-collapse]").first
        group.click()
        expect(group).to_have_attribute("aria-expanded", "false")
        group.click()
        page.locator("#compare-differences").check()
        page.locator("#compare-hide-empty").uncheck()
        page.locator("#compare-customize-open").click()
        expect(page.locator("#customize-search")).to_be_visible()
        page.locator("#customize-search").fill("memory")
        expect(page.locator("#customize-tree .picker-leaf:visible").first).to_be_visible()
        page.locator("#customize-cancel").click()
        page.locator("#compare-dialog .close-dialog").click()
        page.locator("#compare-clear").click()

        # Both views follow the system palette, including after a reload.
        for theme in ["light", "dark"]:
            page.emulate_media(color_scheme=theme)
            page.reload()
            expect(page.locator("html")).to_have_css("color-scheme", theme)
            colors = page.evaluate(
                """() => Object.fromEntries(['ink','paper','muted','surface','brand','blue'].map(k=>[k,getComputedStyle(document.documentElement).getPropertyValue('--'+k)]))"""
            )
            for x, y in [("ink", "paper"), ("muted", "paper"), ("brand", "surface"), ("blue", "paper")]:
                assert contrast(colors[x], colors[y]) >= 4.5
            for width, height in [(1440, 1000), (768, 1024), (375, 812)]:
                page.set_viewport_size({"width": width, "height": height})
                page.evaluate("scrollTo(0,0)")
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), width
                expect(page.locator(".paper-card").first).to_be_visible()
                page.screenshot(path=str(tmp_path / f"command-home-{theme}-{width}.png"))
                page.locator("#filter-open").click()
                expect(page.locator("#filter-dialog")).to_be_visible()
                assert page.locator("#filter-dialog").evaluate("el=>el.scrollWidth<=el.clientWidth+2")
                page.screenshot(path=str(tmp_path / f"command-filters-{theme}-{width}.png"))
                page.locator("#filter-done").click()
        page.goto((ROOT / "dist/index.html").as_uri() + "?q=code%3Ayes")
        expect(page.locator(".paper-card").first).to_be_visible()
        assert "code.linked" in page.locator("#search").text_content()
        assert not errors, errors
        browser.close()


def test_agent_prompts_and_paper_copy(server_url):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(permissions=["clipboard-read", "clipboard-write"])
        page.goto(server_url)

        def copied(button):
            page.locator(button).click()
            page.wait_for_function("async () => (await navigator.clipboard.readText()).length > 0")
            return page.evaluate("navigator.clipboard.readText()")

        page.locator("#agents-open").click()
        prompt = copied("#agents-copy")
        assert all(
            name in prompt for name in ("index.json", "fields.json", "papers.json", "vocabularies.json")
        )
        page.keyboard.press("Escape")
        page.locator("#contribute-open").click()
        page.locator("#contribute-link").fill("https://example.org/paper")
        page.evaluate("navigator.clipboard.writeText('')")
        prompt = copied("#contribute-copy")
        assert (
            "https://example.org/paper" in prompt and "/blob/main/.agents/skills/add-paper/SKILL.md" in prompt
        )
        assert "authorization" in prompt
        page.keyboard.press("Escape")
        page.locator(".export-menu summary").click()
        page.evaluate("navigator.clipboard.writeText('')")
        result = copied("#results-agent")
        assert {line.split()[1].strip("`") for line in result.splitlines() if line.startswith("- ")} == {
            paper["id"] for paper in PAPERS
        }
        browser.close()


def test_library_navigation(server_url):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(server_url + "/papers.html?q=track%3Asurvey")
        expect(page.locator(".paper-card")).to_have_count(
            sum(x.get("track", {}).get("primary") == "survey" for x in PAPERS)
        )
        for name in ("contribute", "agents", "cite"):
            page.locator(f"#{name}-open").click()
            expect(page.locator(f"#{name}-dialog")).to_be_visible()
            page.keyboard.press("Escape")
        page.context.grant_permissions(["clipboard-read", "clipboard-write"])
        page.get_by_role("button", name="Copy RSS feed URL").click()
        page.wait_for_function(
            "async url => (await navigator.clipboard.readText()) === url", arg=server_url + "/feed.xml"
        )
        page.locator('[data-mode-link="taxonomy"]').click()
        expect(page.locator("#taxonomy-content")).to_be_visible()
        page.go_back()
        expect(page.locator("#search")).to_have_text('track.primary == "survey"')
        browser.close()


def test_downloads_and_resource_links(server_url):
    import csv

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(accept_downloads=True)
        for command, kind in [
            ("", None),
            ("data.linked == True", "data"),
            ("weights.linked == True", "weights"),
        ]:
            page.goto(server_url + "/?" + urlencode({"q": command}))
            expected = [
                x for x in PAPERS if kind is None or any(r["kind"] == kind for r in x.get("resources", []))
            ]
            expect(page.locator(".paper-card")).to_have_count(len(expected))
            if not page.locator("#export-bib").is_visible():
                page.locator(".export-menu summary").click()
            with page.expect_download() as event:
                page.locator("#export-bib").click()
            bibtex = event.value.path().read_text()
            assert sum(
                bibtex.count("@" + kind + "{") for kind in ("misc", "inproceedings", "article")
            ) == len(expected)
            if not page.locator("#export-csv").is_visible():
                page.locator(".export-menu summary").click()
            with page.expect_download() as event:
                page.locator("#export-csv").click()
            with event.value.path().open() as stream:
                assert {row["id"] for row in csv.DictReader(stream)} == {x["id"] for x in expected}
        page.goto(server_url + "/?" + urlencode({"q": "data.linked == True"}))
        for item in (x for x in PAPERS if any(r["kind"] == "data" for r in x.get("resources", []))):
            links = page.locator(f'[data-paper="{item["id"]}"] .icon-links a[data-resource]')
            urls = links.evaluate_all("els=>els.map(e=>e.getAttribute('href'))")
            assert len(urls) == len(set(urls))
            assert {r["url"] for r in item.get("resources", [])} <= set(urls)
            assert (
                page.locator(f'[data-paper="{item["id"]}"] .icon-links [data-resource="data"]').count() >= 1
            )
        page.locator("#filter-open").click()
        page.locator("#filter-field-search").fill("weights.linked")
        page.locator('[data-facet-path="weights.linked"][data-facet-value="true"]').check()
        page.locator("#filter-done").click()
        assert "weights.linked" in page.locator("#search").text_content()
        browser.close()


def test_curated_nodes_datasets_and_stars(server_url, built_site):
    payload = json.loads(
        (built_site / "catalog.js").read_text().removeprefix("window.CWM_CATALOG = ").removesuffix(";\n")
    )
    first, second = payload["papers"][:2]
    for paper in payload["papers"]:
        paper.pop("github_stars", None)
        paper.pop("github_star_basis", None)
    first["github_stars"] = [{"repository": "org/one", "url": "https://github.com/org/one", "stars": 0}]
    second["github_stars"] = [{"repository": "org/two", "url": "https://github.com/org/two", "stars": 42}]
    second["publications"].insert(0, {"type": "conference", "venue": "Example Venue", "year": 2026})
    second["verification"]["basis"] = "primary_metadata"
    first.setdefault("resources", []).append(
        {"kind": "hf_paper", "url": "https://huggingface.co/papers/2510.02387", "note": "HF Daily"}
    )
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        page.route(
            "**/catalog.js",
            lambda route: route.fulfill(
                content_type="application/javascript",
                body="window.CWM_CATALOG = " + json.dumps(payload) + ";",
            ),
        )
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(server_url)
        page.locator('[data-mode-link="taxonomy"]').click()
        expect(page.locator("#taxonomy-tree [data-taxonomy-tab]")).to_have_count(
            len(CATALOG["taxonomy"]["tabs"])
        )
        page.locator('[data-taxonomy-tab="datasets"]').click()
        page.locator('#taxonomy-tree [data-taxonomy-node="datasets-generation"]').click()
        page.locator('#taxonomy-tree [data-taxonomy-node="generation-paired-data"]').click()
        expect(page.locator("#taxonomy-content")).to_contain_text("Paired Proxy")
        datasets = next(tab for tab in CATALOG["taxonomy"]["tabs"] if tab["id"] == "datasets")
        generation = next(n for n in datasets["nodes"] if n["id"] == "datasets-generation")
        paired = next(n for n in generation["children"] if n["id"] == "generation-paired-data")
        paired_ids = {m["paper"] for m in paired["all_members"]}
        expect(
            page.locator('#node-generation-paired-data .member-card[data-paper="cocode-world"]')
        ).to_have_count(2)
        expect(page.locator("#taxonomy-content")).to_contain_text("WorldRender")
        page.locator('#taxonomy-content [data-node-members="generation-paired-data"]').click()
        expect(page.locator(".paper-card")).to_have_count(len(paired_ids))
        expect(page.locator('#result-sort option[value="topic"]')).to_have_js_property("hidden", False)
        expect(page.locator('.paper-card[data-paper="worldrender"]')).to_have_count(1)
        assert "entity=" not in page.url
        page.locator("#result-context button").click()
        expect(page.locator("#node-generation-paired-data > header")).to_be_in_viewport()
        page.locator('#taxonomy-content [data-node-members="generation-paired-data"]').click()
        expect(page.locator(".paper-card")).to_have_count(len(paired_ids))
        page.go_back()
        expect(page.locator("#node-generation-paired-data > header")).to_be_in_viewport()
        expect(page.locator('[data-taxonomy-tab="datasets"]')).to_have_attribute("aria-current", "page")
        page.locator('[data-mode-link="paper-index"]').click()
        page.locator('[data-view="list"]').click()
        page.locator("#search-clear").click() if page.locator("#search-clear").is_visible() else None
        expect(page.locator(".paper-card")).to_have_count(len(PAPERS))
        page.locator("#result-sort").select_option("stars")
        expect(page.locator(".paper-card").first).to_have_attribute("data-paper", second["id"])
        expect(page.locator(".paper-card").nth(1)).to_have_attribute("data-paper", first["id"])
        expect(page.locator(".paper-card").first.locator(".metric-badge.stars")).to_have_text("★ 42")
        expect(
            page.locator(".paper-card").first.locator(".venue-tag").filter(has_text="Example Venue")
        ).to_be_visible()
        page.locator(".paper-card").first.locator("[data-detail]").click()
        expect(page.locator("#detail-content .provenance")).to_contain_text("Primary bibliography reviewed")
        page.keyboard.press("Escape")
        page.locator("#filter-open").click()
        page.locator('[data-facet-path="public_data"][data-facet-value="true"]').check()
        page.locator("#filter-done").click()
        expected = {
            x["id"]
            for x in PAPERS
            if any(d.get("access") == "public" for d in x.get("technical_details", {}).get("datasets", []))
        }
        assert set(page.locator(".paper-card").evaluate_all("els=>els.map(e=>e.dataset.paper)")) == expected
        page.locator('[data-view="table"]').click()
        rows = page.locator(".research-table [data-paper]")
        assert set(rows.evaluate_all("els=>els.map(e=>e.dataset.paper)")) == expected
        rows.first.locator("[data-detail]").click()
        page.locator(".detail-nav").get_by_role("button", name="Datasets").click()
        expect(page.locator(".detail-datasets")).to_be_visible()
        page.keyboard.press("Escape")
        page.wait_for_function("!new URLSearchParams(location.search).has('paper')")
        page.goto(server_url + "/?paper=" + first["id"])
        expect(page.locator('#detail-content .at-a-glance [data-resource="hf_paper"]')).to_be_visible()
        page.locator(".detail-nav").get_by_role("button", name="Sources & BibTeX").click()
        page.locator(".detail-audit > summary").click()
        expect(
            page.locator("#detail-content .detail-facts").filter(
                has=page.get_by_role("heading", name="Resources", exact=True)
            )
        ).to_contain_text("HF Daily")
        assert not errors, errors
        browser.close()


def test_browser_query_and_export_parity(server_url, built_site):
    """Real queries and exact local/cross-paper bindings use one selection contract."""
    payload = json.loads(
        (built_site / "catalog.js").read_text().removeprefix("window.CWM_CATALOG = ").removesuffix(";\n")
    )

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route(
            "**/catalog.js",
            lambda route: route.fulfill(
                content_type="application/javascript",
                body="window.CWM_CATALOG = " + json.dumps(payload) + ";",
            ),
        )

        owner, evaluator = payload["papers"][:2]
        owner.setdefault("technical_details", {})["datasets"] = [
            {"id": "cross_public", "name": "Cross public", "access": "public"},
            {"id": "cross_private", "name": "Cross private", "access": "private"},
        ]
        evaluator.setdefault("technical_details", {})["datasets"] = [
            {"id": "local_public", "name": "Local public", "access": "public"},
            {"id": "local_private", "name": "Local private", "access": "private"},
        ]
        evaluator.setdefault("technical_details", {})["evaluations"] = [
            {
                "suite": "Query binding fixture",
                "role": "used",
                "datasets": ["local_public", "local_private"],
                "dataset_refs": [
                    {"paper": owner["id"], "dataset": "cross_public"},
                    {"paper": owner["id"], "dataset": "cross_private"},
                ],
                "evidence": {
                    "source": "https://example.org/evaluation",
                    "location": "Table 1",
                    "checked": "2026-12-21",
                },
            }
        ]
        command = '"Query binding fixture" in evaluated_benchmarks and any(d.access == "public" for d in technical_details.datasets)'
        page.goto(server_url + "/?" + urlencode({"q": command}))
        expect(page.locator(".paper-card")).to_have_count(1)
        page.locator(".export-menu summary").click()
        with page.expect_download() as download:
            page.locator("#export-json").click()
        exported = json.loads(download.value.path().read_text())
        assert "objects" not in exported
        assert [p["id"] for p in exported["papers"]] == [evaluator["id"]]
        assert (
            exported["papers"][0]["technical_details"]["evaluations"]
            == evaluator["technical_details"]["evaluations"]
        )
        assert exported["selection"]["matched_paper_count"] == 1
        assert not errors, errors
        browser.close()


def test_table_and_comparison_shareable_urls(server_url):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 950})
        page.goto(server_url + "/?layout=table&fields=date,track&cfields=date,github_stars,hf_upvotes")
        expect(page.locator(".research-table")).to_be_visible()
        page.locator("#customize-open").click()
        expect(page.locator("#customize-search")).to_be_visible()
        page.locator("#customize-cancel").click()
        page.locator('[data-view="list"]').click()
        for card in page.locator(".paper-card").all()[:2]:
            card.locator("[data-compare]").click()
        page.locator("#compare-open").click()
        page.locator("#compare-hide-empty").uncheck()
        expect(page.locator(".cmp-group")).to_have_count(1)
        expect(page.locator(".cmp-group")).to_contain_text("Resources")
        expect(page.locator(".cmp-table th[scope=row]").first).to_have_text("Published")
        ids = parse_qs(urlsplit(page.url).query)["compare"][0].split(",")
        assert len(ids) == 2
        page.reload()
        expect(page.locator("#compare-dialog")).to_be_visible()
        assert page.locator("[data-cmp-paper]").evaluate_all("els=>els.map(e=>e.dataset.cmpPaper)") == ids
        page.keyboard.press("Escape")
        page.locator("#compare-clear").click()
        expect(page.locator("#compare-tray")).to_be_hidden()
        browser.close()


def test_matching_facts_and_evidence(server_url, built_site):
    payload = json.loads(
        (built_site / "catalog.js").read_text().removeprefix("window.CWM_CATALOG = ").removesuffix(";\n")
    )
    first, second = payload["papers"][:2]
    payload["papers"] = [first, second]
    payload["taxonomy"] = {"tabs": [], "reverse": {}, "cross_direction": {}}
    evidence = {"source": "https://example.org/paper", "location": "Table 2", "checked": "2026-12-19"}
    for entry in (first, second):
        entry["technical_details"] = {}
        entry.pop("author_statements", None)
        entry.setdefault("technical_details", {})["models"] = [{"id": "renderer", "roles": ["renderer"]}]
        entry["tasks"] = ["rule_induction"]
        entry["module_coverage"] = {
            "technical_details": {"status": "partial", "scope": ["full_text"], "evidence": evidence},
            "classification": {"status": "partial", "scope": ["full_text"], "evidence": evidence},
        }
    first.setdefault("technical_details", {})["conditioning"] = [
        {
            "target": "renderer",
            "signal": "depth",
            "role": "input",
            "stages": ["inference"],
            "required": True,
            "evidence": evidence,
        }
    ]
    second.setdefault("technical_details", {})["conditioning"] = [
        {
            "target": "renderer",
            "signal": "depth",
            "role": "target",
            "stages": ["training"],
            "evidence": evidence,
        }
    ]
    first.setdefault("technical_details", {})["datasets"] = [
        {
            "id": "corpus",
            "name": "Corpus",
            "access": "private",
            "purpose": ["training"],
            "releases": [
                {
                    "subset": "evaluation",
                    "purpose": ["evaluation"],
                    "released": True,
                    "coverage": "partial",
                    "access": "public",
                    "evidence": evidence,
                }
            ],
        }
    ]
    statement = {
        "kind": "author_statement",
        "speaker": "Example author",
        "scope": "Training data",
        "claim": 'Public training data claimed, <img src="x" onerror="alert(1)">',
        "evidence": {
            "source": "https://example.org/pull/42#issuecomment-12",
            "location": "Comment 12",
            "checked": "2026-12-19",
        },
    }
    first["author_statements"] = [statement]
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route(
            "**/catalog.js",
            lambda route: route.fulfill(
                content_type="application/javascript",
                body="window.CWM_CATALOG = " + json.dumps(payload) + ";",
            ),
        )
        page.goto(
            server_url
            + "/?"
            + urlencode(
                {
                    "q": 'any(c.signal == "depth" and c.role == "input" and "inference" in c.stages and c.required == True for c in technical_details.conditioning)'
                }
            )
        )
        expect(page.locator(".paper-card")).to_have_count(1)
        expect(page.locator(".paper-card")).to_have_attribute("data-paper", first["id"])
        expect(page.locator(".matched-facts")).to_contain_text('c.signal == "depth"')
        expect(page.locator(".matched-facts a")).to_have_attribute("href", evidence["source"])
        page.locator(".paper-card [data-detail]").click()
        expect(page.locator("#detail-content .reading-entry h4").filter(has_text="Depth")).to_contain_text(
            "renderer"
        )
        expect(page.locator("#detail-content")).not_to_contain_text("0 · scene")
        expect(page.locator("#detail-content")).to_contain_text("Required")
        page.locator(".detail-nav").get_by_role("button", name="Sources & BibTeX").click()
        page.locator(".detail-audit > summary").click()
        statements = page.locator("#detail-content .detail-facts").filter(
            has=page.get_by_role("heading", name="Author statements")
        )
        expect(statements).to_contain_text(statement["claim"])
        expect(statements.locator("img")).to_have_count(0)
        expect(statements.locator("a")).to_have_attribute("href", statement["evidence"]["source"])
        page.locator(".detail-nav").get_by_role("button", name="Datasets").click()
        page.locator(".dataset-row .cell-notes summary").first.click()
        release_links = page.locator("#detail-content .dataset-row .cell-notes > p").last.locator("a")
        expect(release_links).to_have_count(1)
        expect(release_links).to_have_attribute("href", evidence["source"])
        page.keyboard.press("Escape")
        page.locator(".export-menu summary").click()
        with page.expect_download() as download:
            page.locator("#export-json").click()
        exported = json.loads(download.value.path().read_text())
        assert exported["papers"][0]["author_statements"] == [statement]
        page.goto(
            server_url
            + "/?"
            + urlencode(
                {"q": 'any("training" in r.purpose and r.access == "public" for r in dataset_releases)'}
            )
        )
        expect(page.locator(".empty-state")).to_be_visible()
        page.goto(
            server_url
            + "/?"
            + urlencode(
                {"q": 'any("evaluation" in r.purpose and r.access == "public" for r in dataset_releases)'}
            )
        )
        expect(page.locator(".paper-card")).to_have_count(1)
        expect(page.locator(".matched-facts")).to_contain_text("evaluation")
        page.goto(page.url + "&layout=table&fields=data")
        expect(page.locator(".research-table tbody tr")).to_have_count(1)
        expect(page.locator(".dataset-entry")).to_contain_text("evaluation")
        page.locator("#search-clear").click()
        page.goto(server_url + "/?" + urlencode({"q": '"rule_induction" in tasks'}))
        expect(page.locator(".paper-card")).to_have_count(2)
        page.goto(server_url + "/?" + urlencode({"q": '"Public training data claimed" in author_text'}))
        expect(page.locator(".paper-card")).to_have_count(1)
        expect(page.locator(".author-matches")).to_contain_text("Author statement")
        expect(page.locator(".author-matches a")).to_have_attribute("href", statement["evidence"]["source"])
        assert not errors, errors
        browser.close()


def test_trending_from_metrics_history(tmp_path, catalog_data, monkeypatch):
    from cwm.publishing import stars
    from cwm.publishing.render import build_site

    catalog, vocab = catalog_data
    paper = next(
        p for p in catalog["papers"] if stars.preferred_identifier(p, "arxiv") and stars.repositories(p)
    )
    repo = stars.repositories(paper)[0]
    aid = stars.preferred_identifier(paper, "arxiv")
    from cwm.publishing import metrics

    path = tmp_path / "metrics.json"

    def baseline(n):
        return {"checked_at": "2025-01-05T00:00:00Z", "changes": [["2025-01-05", n]]}

    path.write_text(json.dumps({"github": {"/".join(repo): baseline(20)}, "hf": {aid: baseline(2)}}))
    at = "2025-01-07T12:00:00+00:00"
    monkeypatch.setattr(
        stars,
        "fetch_stars",
        lambda *_: {
            repo: {
                "stars": 27,
                "checked_at": at,
                "repository": "/".join(repo),
                "url": "https://github.com/" + "/".join(repo),
            }
        },
    )
    monkeypatch.setattr(
        stars,
        "fetch_upvotes",
        lambda *_: {aid: {"upvotes": 6, "checked_at": at, "url": stars.HF_PAPERS + aid}},
    )
    metrics.refresh(catalog["papers"], None, path)
    enhanced = metrics.project(catalog, metrics.load(path))
    out = tmp_path / "site"
    build_site(enhanced, vocab, "example/library", out)
    assert "metrics_history" in enhanced
    assert "metrics_history" not in json.loads((out / "papers.json").read_text())
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto((out / "index.html").as_uri() + "?trend=week:bad")
        rail = page.locator("#highlights")
        expect(rail).to_be_visible()
        expect(rail.locator('[data-trend-mode="week"]')).to_have_attribute("aria-pressed", "true")
        help_btn = rail.locator("[data-trend-help]")
        expect(help_btn).to_have_attribute("aria-expanded", "false")
        help_btn.click()
        help_pop = rail.locator("#trend-help-popover")
        expect(help_pop).to_be_visible()
        expect(help_btn).to_have_attribute("aria-expanded", "true")
        expect(help_pop).to_contain_text("0.6")
        expect(help_pop).to_contain_text("0.4")
        expect(help_pop).to_contain_text("60%")
        expect(help_pop).to_contain_text("40%")
        for width in (320, 420, 768, 1360):
            page.set_viewport_size({"width": width, "height": 850})
            box = help_pop.bounding_box()
            assert box["x"] >= 0 and box["x"] + box["width"] <= width
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.keyboard.press("Escape")
        expect(help_pop).to_have_count(0)
        expect(help_btn).to_have_attribute("aria-expanded", "false")
        expect(help_btn).to_be_focused()
        help_btn.click()
        expect(help_pop).to_be_visible()
        rail.locator("h2").click()
        expect(help_pop).to_be_visible()
        page.locator("body").click(position={"x": 4, "y": 4})
        expect(help_pop).to_have_count(0)
        expect(rail.locator("li")).to_have_count(1)
        expect(rail).to_contain_text("+4 ▲")
        expect(rail).to_contain_text("+7 ★")
        rail.locator('[data-trend-mode="month"]').click()
        assert "trend=month" in page.url
        page.reload()
        expect(rail.locator('[data-trend-mode="month"]')).to_have_attribute("aria-pressed", "true")
        rail.locator('[data-trend-mode="any"]').click()
        for width in (320, 420, 768, 1360):
            page.set_viewport_size({"width": width, "height": 850})
            box = rail.locator("#trend-popover").bounding_box()
            assert box["x"] >= 0 and box["x"] + box["width"] <= width
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        first = rail.locator('[data-cal-day="2025-01-05"]')
        first.focus()
        first.press("Enter")
        expect(first).to_be_focused()
        rail.locator('[data-cal-day="2025-01-06"]').click()
        rail.locator("[data-trend-apply]").click()
        expect(rail.locator("li")).to_have_count(0)
        rail.locator('[data-trend-mode="week"]').click()
        rail.locator("li button").click()
        expect(page.locator("#detail-dialog")).to_be_visible()
        assert parse_qs(urlsplit(page.url).query)["paper"] == [paper["id"]]
        assert not errors
        browser.close()


def test_trending_excludes_unobserved_endpoints_and_uses_estimates(tmp_path, catalog_data):
    from collections import Counter
    from urllib.parse import urlsplit

    from cwm.publishing import metrics, stars
    from cwm.publishing.render import build_site

    catalog, vocab = catalog_data
    repos = Counter(repo for paper in catalog["papers"] for repo in stars.repositories(paper))
    candidates = []
    for paper in catalog["papers"]:
        aid = stars.preferred_identifier(paper, "arxiv")
        paper_repos = stars.repositories(paper)
        if aid and len(paper_repos) == 1 and repos[paper_repos[0]] == 1:
            repo = paper_repos[0]
            if any(
                stars.repository_id(resource["url"]) == repo
                and len(urlsplit(resource["url"]).path.strip("/").split("/")) == 2
                and resource.get("role") not in ("third_party", "upstream")
                for resource in paper["resources"]
            ):
                candidates.append((paper, "/".join(repo), aid))
        if len(candidates) == 3:
            break
    sparse, measured, hf_only = candidates

    def snapshots(first, start, end):
        return {"checked_at": "2025-01-07T12:00:00Z", "changes": [[first, start], ["2025-01-07", end]]}

    uncertain = {
        **snapshots("2025-01-04", 2, 18),
        "repository_id": 123,
        "estimate": {
            "method": "github_surviving_stars",
            "repository_id": 123,
            "created_at": "2024-12-01T00:00:00Z",
            "as_of": "2025-01-07T12:00:00Z",
            "daily": [["2025-01-05", 12], ["2025-01-06", 13], ["2025-01-07", 18]],
        },
    }
    data = metrics.Metrics.model_validate_json(
        json.dumps(
            {
                "github": {sparse[1]: snapshots("2025-01-04", 1, 100), measured[1]: uncertain},
                "hf": {
                    measured[2]: snapshots("2025-01-05", 10, 20),
                    hf_only[2]: snapshots("2025-01-05", 1, 2),
                },
            }
        )
    )
    out = tmp_path / "site"
    build_site(metrics.project(catalog, data), vocab, "example/library", out)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto((out / "index.html").as_uri())
        rail = page.locator("#highlights")
        expect(rail.locator('[data-trend-mode="week"]')).to_have_attribute("aria-pressed", "true")
        expect(rail.locator("ol li")).to_have_count(2)
        expect(rail.locator("li button").first).to_have_attribute("data-detail", measured[0]["id"])
        expect(rail).to_contain_text("+6 ★")
        expect(rail.get_by_text("+6 ★")).to_have_attribute("title", re.compile("GitHub star history"))
        expect(rail).to_contain_text("— ★")
        expect(rail.locator(".trend-note")).to_have_count(0)
        expect(rail.locator(f'li button[data-detail="{sparse[0]["id"]}"]')).to_have_count(0)
        expect(rail.locator(f'li button[data-detail="{hf_only[0]["id"]}"]')).to_contain_text("+1 ▲")
        browser.close()


def test_trending_source_dates_and_positive_ranks(tmp_path, catalog_data):
    from copy import deepcopy

    from cwm.publishing import metrics
    from cwm.publishing.render import build_site

    catalog, vocab = catalog_data
    catalog = deepcopy(catalog)
    papers = catalog["papers"][:4]
    data = {"github": {}, "hf": {}}
    # HF +40 and stars +2 beats HF +1 and stars +9 only when the HF zero is excluded.
    for index, (paper, votes, stars) in enumerate(zip(papers, [40, 1, 0, 8], [2, 9, 3, 50], strict=True)):
        aid = f"2501.{index:05d}"
        repo = f"example/repo{index}"
        paper["published"] = "2024-12-10" if index == 0 else "2025-01-06"
        paper["publications"] = [{"type": "preprint", "arxiv": aid, "date": "2025-01-06"}]
        paper["resources"] = [{"kind": "code", "role": "official", "url": f"https://github.com/{repo}"}]
        at = "2025-01-07T12:00:00Z"
        data["hf"][aid] = {"checked_at": at, "changes": [["2025-01-07", votes]]}
        data["github"][repo] = {
            "checked_at": at,
            "repository_id": index + 1,
            "created_at": "2025-01-06T00:00:00Z",
            "changes": [["2025-01-07", stars]],
        }
    data["hf"]["2501.00002"]["changes"] = [["2025-01-05", 0]]
    # A mid-period observation cannot stand in for a missing repository baseline.
    sparse = data["github"]["example/repo3"]
    del sparse["created_at"]
    sparse["changes"].insert(0, ["2025-01-06", 1])
    data["hf"]["2501.00003"]["changes"] = [["2025-01-05", 8]]
    enhanced = metrics.project(catalog, metrics.Metrics.model_validate_json(json.dumps(data)))
    out = tmp_path / "site"
    build_site(enhanced, vocab, "example/library", out)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto((out / "index.html").as_uri())
        rail = page.locator("#highlights")
        expect(rail.locator("li button").first).to_have_attribute("data-detail", papers[0]["id"])
        expect(rail).to_contain_text("+40 ▲")
        expect(rail).to_contain_text("+2 ★")
        expect(rail.get_by_text("0 ▲", exact=True)).to_be_visible()
        expect(rail.locator("li")).to_have_count(3)
        browser.close()


def test_timeline_histogram(server_url):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1320, "height": 900})
        page.goto(server_url)
        nav = page.locator("#month-nav")
        year = nav.locator(".tl-year.open").first
        expect(year).to_be_visible()
        key = year.get_attribute("data-year")
        year = nav.locator(f'[data-year="{key}"]')
        toggle = year.locator("[data-year-toggle]")
        months = year.locator("[data-month-link]")
        chart = year.locator(".tl-histogram")
        bars = chart.locator("a")
        keys = months.evaluate_all("links => links.map(link => link.dataset.monthLink)")
        expect(chart.locator(":scope > *")).to_have_count(12)
        assert bars.evaluate_all("links => links.map(link => link.dataset.monthBar)") == sorted(keys)
        sizes = nav.locator("[data-month-bar]").evaluate_all("""bars => bars.map(bar => {
            const row = bar.closest('.tl-year').querySelector('.tl-months a[href="' + bar.hash + '"]');
            return [Number(row.querySelector('.tl-count').textContent),
                    parseFloat(getComputedStyle(bar,'::before').height)];
        })""")
        peak = max(count for count, _ in sizes)
        for count, height in sizes:
            assert abs(height - (4 + 14 * (count / peak) ** 0.5)) < 0.1
        expect(months.first.locator(".tl-bar")).to_be_visible()
        width = chart.bounding_box()["width"]
        toggle.press("Enter")
        expect(toggle).to_have_attribute("aria-expanded", "false")
        expect(months.first).to_be_hidden()
        expect(chart).to_be_visible()
        assert chart.bounding_box()["width"] == width
        target = bars.first
        target.hover()
        assert target.get_attribute("aria-label") in target.evaluate(
            "el => getComputedStyle(el, '::after').content"
        )
        target.click()
        expect(toggle).to_have_attribute("aria-expanded", "true")
        expect(page.locator(target.get_attribute("href"))).to_be_in_viewport()
        expect(months.last).to_be_visible()
        expect(months.last).to_have_attribute("aria-current", "location")
        target.click()
        expect(toggle).to_have_attribute("aria-expanded", "true")
        expect(chart).to_be_visible()
        toggle.locator(".tl-label").click()
        expect(target).to_have_attribute("aria-current", "location")
        expect(months.last).to_be_hidden()
        target.click()
        expect(months.last).to_have_attribute("aria-current", "location")
        page.locator('[data-view="table"]').click()
        target.click()
        expect(months.last).to_have_attribute("aria-current", "location")
        anchor = page.locator(target.get_attribute("href"))
        expect(anchor).to_be_in_viewport()
        header = page.locator(".research-table thead th").first.bounding_box()
        assert anchor.bounding_box()["y"] >= header["y"] + header["height"] - 1
        table = page.locator(".research-table-scroll")
        table.evaluate("el => el.scrollTop = 0")
        expect(months.first).to_have_attribute("aria-current", "location")
        page.locator('[data-view="list"]').click()
        expect(months.first).to_have_attribute("aria-current", "location")
        page.select_option("#result-sort", "oldest")
        assert months.evaluate_all("links => links.map(link => link.dataset.monthLink)") == sorted(keys)
        assert bars.evaluate_all("links => links.map(link => link.dataset.monthBar)") == sorted(keys)
        page.select_option("#result-sort", "stars")
        expect(nav.locator(".tl-year")).to_have_count(0)
        expect(nav.locator(".tl-bar").first).to_be_visible()
        browser.close()
