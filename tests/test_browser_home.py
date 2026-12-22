"""Browser acceptance tests for the library and generated documents."""

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

from playwright.sync_api import expect, sync_playwright

from cwm.catalog.core import derive_catalog, load_catalog

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(os.environ.get("CWM_TEST_RESULTS", tempfile.gettempdir() + "/cwm-test-results"))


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


def test_command_home(server_url):
    BASE = server_url
    errors = []
    OUT.mkdir(exist_ok=True)
    with sync_playwright() as p:
        options = {"channel": os.environ["CWM_BROWSER"]} if os.environ.get("CWM_BROWSER") else {}
        if os.environ.get("CWM_BROWSER_PATH"):
            options["executable_path"] = os.environ["CWM_BROWSER_PATH"]
        browser = p.chromium.launch(**options)
        context = browser.new_context(
            viewport={"width": 1440, "height": 1000}, reduced_motion="reduce", color_scheme="light"
        )
        context.grant_permissions(["clipboard-read", "clipboard-write"])
        page = context.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(BASE + "/papers.html")
        expect(page.locator(".paper-card")).to_have_count(len(PAPERS))

        def search(text):
            page.locator("#search").fill(text)
            page.keyboard.press("Enter") if ":" not in text else page.locator("#search").blur()
            expect(page.locator("#search")).to_have_value(text)
            page.wait_for_function(
                '(text) => (new URLSearchParams(location.search).get("q") || "") === text', arg=text.strip()
            )

        search("track:benchmark secondary_track:dataset")
        card = page.locator('.paper-card[data-paper="physimcode"]')
        expect(card.locator(".track-badge")).to_have_text("Benchmark")
        card.locator("[data-detail]").click()
        expect(page.locator(".detail-tracks")).to_contain_text("Secondary: Dataset")
        expect(page.locator(".detail-facts ol li")).to_have_count(2)
        page.keyboard.press("Escape")
        search("")

        def reset():
            search("")
            page.locator('[data-entity="papers"]').click()
            page.locator('[data-view="list"]').click()
            expect(page.locator(".paper-card")).to_have_count(len(PAPERS))

        for command, expected in [
            ("code:yes", [x for x in PAPERS if any(r["kind"] == "code" for r in x.get("resources", []))]),
            ("data:yes", [x for x in PAPERS if any(r["kind"] == "data" for r in x.get("resources", []))]),
            (
                "delivery:missing",
                [
                    x
                    for x in PAPERS
                    if not x.get("model_overview", {}).get("delivery")
                    and not any(m.get("delivery") for m in x.get("models", []))
                ],
            ),
            (
                "delivery:world_expansion",
                [
                    x
                    for x in PAPERS
                    if "world_expansion" in x.get("model_overview", {}).get("delivery", [])
                    or any("world_expansion" in m.get("delivery", []) for m in x.get("models", []))
                ],
            ),
            (
                "dataset_coverage:partial",
                [x for x in PAPERS if any(d.get("coverage") == "partial" for d in x.get("datasets", []))],
            ),
            (
                "public_data:yes",
                [x for x in PAPERS if any(d.get("access") == "public" for d in x.get("datasets", []))],
            ),
            ("data:no", [x for x in PAPERS if not any(r["kind"] == "data" for r in x.get("resources", []))]),
            (
                "weights:yes",
                [x for x in PAPERS if any(r["kind"] == "weights" for r in x.get("resources", []))],
            ),
            (
                "weights:no",
                [x for x in PAPERS if not any(r["kind"] == "weights" for r in x.get("resources", []))],
            ),
            ("code:no", [x for x in PAPERS if not any(r["kind"] == "code" for r in x.get("resources", []))]),
            ("resource:not_found", [x for x in PAPERS if x["resource_status"]["status"] == "not_found"]),
            ("resource:available", [x for x in PAPERS if x["resource_status"]["status"] == "available"]),
            (
                "scope:core code:yes",
                [
                    x
                    for x in PAPERS
                    if x["scope"] == "core" and any(r["kind"] == "code" for r in x.get("resources", []))
                ],
            ),
            ("scope:foundation", [x for x in PAPERS if x["scope"] == "foundation"]),
            ("month:unknown", [x for x in PAPERS if not x["published"]]),
        ]:
            search(command)
            actual = page.locator(".paper-card").evaluate_all("els => els.map(el => el.dataset.paper)")
            assert set(actual) == {x["id"] for x in expected}, command

        search("dataset_coverage:partial")
        page.locator('[data-entity="datasets"]').click()
        page.locator('[data-view="table"]').click()
        partial = [d for paper in PAPERS for d in paper.get("datasets", []) if d.get("coverage") == "partial"]
        expect(page.locator(".dataset-table tbody tr")).to_have_count(len(partial))
        access_labels = VOCABULARIES["vocabularies"]["dataset_access"]["values"]
        expected_access = [
            "Unconfirmed"
            if d.get("access") == "unknown"
            else access_labels.get(d.get("access"), "Not recorded")
            for d in partial
        ]
        assert sorted(page.locator(".dataset-table tbody .dataset-access").all_text_contents()) == sorted(
            expected_access
        )
        assert page.locator(".dataset-table tbody tr td:nth-child(4)").all_text_contents() == [
            "Partial"
        ] * len(partial)
        page.locator('[data-dataset="3dscenebench"] [data-detail]').click()
        expect(page.locator("#detail-content .detail-datasets")).to_contain_text(
            "Subset of 3DSceneBench (full benchmark)"
        )
        page.keyboard.press("Escape")
        page.locator('[data-entity="papers"]').click()
        page.locator('[data-view="list"]').click()

        paper = next(
            x for x in PAPERS if any("arxiv" in publication for publication in x.get("publications", []))
        )
        arxiv = next(publication["arxiv"] for publication in paper["publications"] if "arxiv" in publication)
        link = f"https://arxiv.org/pdf/{arxiv}v2.pdf#page=3"
        search(link)
        expect(page.locator(".paper-card")).to_have_count(1)
        expect(page.locator(".paper-card")).to_have_attribute("data-paper", paper["id"])
        page.reload(wait_until="domcontentloaded")
        expect(page.locator("#search")).to_have_value(link)
        expect(page.locator(".paper-card")).to_have_count(1)
        opposite = "no" if any(r["kind"] == "code" for r in paper.get("resources", [])) else "yes"
        search(f"{link} code:{opposite}")
        expect(page.locator(".paper-card")).to_have_count(0)
        page.locator('[data-home-remove="code"]').click()
        expect(page.locator(".paper-card")).to_have_count(1)
        page.locator('[data-home-remove="arxiv"]').click()
        expect(page.locator(".paper-card")).to_have_count(len(PAPERS))

        for d in VOCABULARIES["dimensions"]:
            value = next(iter(d["values"]))
            search(f"dim:{d['id']}={value}")
            actual = page.locator(".paper-card").evaluate_all("els => els.map(el => el.dataset.paper)")
            assert set(actual) == {
                x["id"] for x in PAPERS if value in x.get("dimensions", {}).get(d["id"], [])
            }
        for scope in VOCABULARIES["scopes"]:
            search(f"scope:{scope}")
            actual = page.locator(".paper-card").evaluate_all("els => els.map(el => el.dataset.paper)")
            assert set(actual) == {x["id"] for x in PAPERS if x["scope"] == scope}

        reset()
        page.keyboard.press("/")
        expect(page.locator("#search")).to_be_focused()
        page.locator("#search").fill("scope:")
        expect(page.locator("#completions")).to_be_visible()
        page.keyboard.press("ArrowDown")
        page.keyboard.press("Enter")
        expect(page.locator("#search")).to_have_value("scope:foundation ")
        expect(page.locator("#quick-scope")).to_have_value("foundation")
        page.keyboard.press("Escape")
        expect(page.locator(".paper-card")).to_have_count(len(PAPERS))
        page.locator("#search").fill("code:")
        page.keyboard.press("Tab")
        expect(page.locator("#search")).to_have_value("code:yes ")
        page.keyboard.press("Escape")
        page.select_option("#quick-scope", "core")
        expect(page.locator("#search")).to_have_value("scope:core")
        page.select_option("#quick-scope", "foundation")
        expect(page.locator("#search")).to_have_value("scope:foundation")
        page.go_back()
        expect(page.locator("#search")).to_have_value("scope:core")
        page.go_forward()
        expect(page.locator("#search")).to_have_value("scope:foundation")
        page.reload(wait_until="domcontentloaded")
        expect(page.locator("#quick-scope")).to_have_value("foundation")

        reset()
        page.locator(".world-signature [data-signature]").first.click()
        assert "dim:representation=" in page.locator("#search").input_value()
        reset()
        for sort in ["oldest", "newest", "title"]:
            search("sort:" + sort)
            actual = page.locator(".paper-card").evaluate_all("els => els.map(el => el.dataset.paper)")
            records = [next(x for x in PAPERS if x["id"] == identifier) for identifier in actual]
            if sort != "title":
                dates = [x["published"] for x in records if x["published"]]
                assert dates == sorted(dates, reverse=sort == "newest")
                assert records[-1]["published"] is None
            else:
                assert page.evaluate(
                    """() => {const titles=[...document.querySelectorAll('.world-heading h3 a')].map(x=>x.textContent); return titles.every((x,i)=>i===0||titles[i-1].localeCompare(x)<=0)}"""
                )

        reset()
        for entity in ["papers", "benchmarks", "datasets"]:
            page.locator(f'[data-entity="{entity}"]').click()
            expect(page.locator(f'[data-entity="{entity}"]')).to_have_attribute("aria-pressed", "true")
            for layout in ["list", "table"]:
                page.locator(f'[data-view="{layout}"]').click()
                expect(page.locator(f'[data-view="{layout}"]')).to_have_attribute("aria-pressed", "true")
                if entity == "benchmarks":
                    assert page.locator("[data-benchmark]").count() == sum(
                        len(x.get("benchmarks", [])) for x in PAPERS
                    )
                if entity == "datasets":
                    assert page.locator("[data-dataset]").count() >= sum(
                        len(x.get("datasets", [])) for x in PAPERS
                    )
                if entity == "papers" and layout == "table":
                    assert page.locator("tbody tr").count() == len(PAPERS)
                assert page.locator("#month-nav a").count() > 0
                page.locator("#month-nav a").nth(2).click()
                assert page.locator("#month-nav [aria-current]").count() == 1
                page.evaluate("scrollTo(0,0)")
        reset()

        # Newly approved records may sort first and legitimately have no abstract.
        abstract_paper = next(
            paper
            for paper in PAPERS
            if paper.get("abstract")
            and paper.get("publications")
            and paper["publications"][0]["type"] == "preprint"
        )
        card = page.locator(f'.paper-card[data-paper="{abstract_paper["id"]}"]')
        card.hover()
        card.locator("[data-detail]").click()
        expect(page.locator("#detail-dialog")).to_be_visible()
        assert page.locator("#detail-content .dimensions-grid > div").count() == len(
            VOCABULARIES["dimensions"]
        )
        page.locator("#detail-content details summary").click()
        expect(page.locator("#detail-content .abstract")).to_be_visible()
        page.locator("#copy-citation").click()
        expect(page.locator("#toast")).to_have_text("BibTeX copied.")
        assert page.evaluate("navigator.clipboard.readText()").startswith("@misc{")
        page.keyboard.press("Escape")
        expect(page.locator("#detail-dialog")).not_to_be_visible()
        for card in page.locator(".paper-card").all()[:2]:
            card.hover()
            card.locator("[data-compare]").click()
        expect(page.locator("#compare-tray")).to_be_visible()
        page.locator("#compare-open").click()
        expect(page.locator("#compare-dialog")).to_be_visible()
        assert page.locator("#compare-content thead th").count() == 3
        page.keyboard.press("Escape")
        page.locator("#compare-clear").click()
        expect(page.locator("#compare-tray")).not_to_be_visible()

        # Arbitrary text is escaped even in highlights and validation messages.
        search("<img src=x onerror=alert(1)>")
        assert page.locator("#paper-list img").count() == 0
        expect(page.locator(".empty-state")).to_be_visible()
        reset()

        for theme in ["light", "dark"]:
            page.emulate_media(color_scheme=theme)
            page.reload(wait_until="domcontentloaded")
            # The site maintains its light palette across browser color preferences.
            assert page.locator("html").get_attribute("data-theme") == "light", theme
            colors = page.evaluate("""() => Object.fromEntries(['ink','paper','muted','surface','green','blue',
                'on-green','light-green','surface-soft','warning','warning-soft'].map(key =>
                [key,getComputedStyle(document.documentElement).getPropertyValue('--'+key)]))""")
            for a, b in [
                ("ink", "paper"),
                ("muted", "paper"),
                ("muted", "surface"),
                ("green", "surface"),
                ("blue", "paper"),
                ("on-green", "green"),
                ("green", "light-green"),
                ("muted", "surface-soft"),
                ("warning", "warning-soft"),
            ]:
                assert contrast(colors[a], colors[b]) >= 4.5, (theme, a, b)
            for width, height in [(1440, 1000), (768, 1024), (375, 812)]:
                page.set_viewport_size({"width": width, "height": height})
                page.evaluate("scrollTo(0,0)")
                page.evaluate("document.fonts.ready")
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (theme, width)
                assert page.locator(".paper-card").first.bounding_box()["y"] < height
                assert page.locator(".commit-log").is_visible() == (width >= 1100)
                page.screenshot(path=str(OUT / f"command-home-{theme}-{width}.png"))
                page.locator("#filter-open").click()
                expect(page.locator("#filter-dialog")).to_be_visible()
                page.select_option("#scope", "foundation")
                assert "scope:foundation" in page.locator("#search").input_value()
                page.screenshot(path=str(OUT / f"command-filters-{theme}-{width}.png"))
                page.locator("#filter-done").click()
                reset()
                for entity in ["benchmarks", "datasets", "papers"]:
                    page.locator(f'[data-entity="{entity}"]').click()
                    for view in ["table", "list"]:
                        page.locator(f'[data-view="{view}"]').click()
                        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
                            width,
                            entity,
                            view,
                        )
                        page.evaluate("scrollTo(0,0)")

            page.set_viewport_size({"width": 1440, "height": 1000})

        page.keyboard.press("Control+k")
        expect(page.locator("#search")).to_be_focused()
        search("harmony")
        expect(page.locator('[data-paper="harmony"]')).to_be_visible()
        assert page.locator("mark").count() > 0
        page.goto((ROOT / "dist/index.html").as_uri() + "?q=scope%3Acore%20code%3Ayes")
        expect(page.locator(".paper-card").first).to_be_visible()
        assert page.locator(".paper-card").count() > 0
        page.select_option("#quick-scope", "foundation")
        assert "scope:foundation" in parse_qs(urlsplit(page.url).query)["q"][0]
        page.goto(BASE + "/index.html?paper=harmony")
        expect(page.locator("#detail-dialog")).to_be_visible()
        page.evaluate("Object.defineProperty(navigator, 'clipboard', {value:undefined, configurable:true})")
        page.locator("#copy-citation").click()
        expect(page.locator("#toast")).to_have_text("BibTeX copied.")
        assert page.locator("textarea").count() == 0
        page.keyboard.press("Escape")
        expect(page.locator("#detail-dialog")).not_to_be_visible()
        page.wait_for_function('!new URLSearchParams(location.search).has("paper")')
        page.reload(wait_until="domcontentloaded")
        expect(page.locator("#detail-dialog")).not_to_be_visible()
        page.goto(BASE + "/papers.html")
        expect(page.locator(".paper-card")).to_have_count(len(PAPERS))
        page.locator('[data-view="table"]').click()
        assert page.locator("tbody tr").count() == len(PAPERS)
        assert not errors, errors
        browser.close()
    print(
        "Command-home checks passed: query grammar, vocabulary filters, three entity types and two layouts, history, autocomplete, dialogs, clipboard, compare, themes, file://, 1440/768/375px."
    )


def test_collection_and_documents(server_url):
    BASE = server_url
    OUT.mkdir(exist_ok=True)
    errors, failed, checks = [], [], []
    with sync_playwright() as p:
        options = (
            {"executable_path": os.environ["CWM_BROWSER_PATH"]} if os.environ.get("CWM_BROWSER_PATH") else {}
        )
        browser = p.chromium.launch(**options)
        context = browser.new_context(reduced_motion="reduce", color_scheme="light")
        # Static documentation includes optional remote badges; layout QA uses local assets only.
        context.route(re.compile(r"^https?://(?!127\.0\.0\.1:)"), lambda route: route.abort())
        page = context.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on(
            "response", lambda r: failed.append(r.url) if r.status >= 400 and r.url.startswith(BASE) else None
        )
        for width, height in [(1440, 1000), (1024, 768), (768, 1024), (390, 844), (320, 720)]:
            page.set_viewport_size({"width": width, "height": height})
            page.goto(BASE, wait_until="domcontentloaded")
            expect(page.locator(".paper-card")).to_have_count(len(PAPERS))
            expect(page.locator("h1")).to_have_text("Awesome Code World Model")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
            for link in page.locator(".collection-links a").all():
                expect(link).to_be_visible()
            expect(page.locator("video, .hero, #hero-title")).to_have_count(0)
            # Scope controls must match the data.
            scope = next(iter(VOCABULARIES["scopes"]))
            page.select_option("#quick-scope", scope)
            expected = {x["id"] for x in PAPERS if x["scope"] == scope}
            actual = set(page.locator(".paper-card").evaluate_all("els => els.map(e=>e.dataset.paper)"))
            assert actual == expected
            page.select_option("#quick-scope", "foundation")
            expect(page.locator("#quick-scope")).to_have_value("foundation")
            page.locator("[data-reset]").first.click()
            expect(page.locator(".paper-card")).to_have_count(len(PAPERS))
            page.evaluate("scrollTo(0,0)")
            page.screenshot(path=str(OUT / f"collection-{width}.png"))
            checks.append(f"{width}px: layout, visible navigation, scope filters")
        page.goto(BASE + "/papers.html")
        expect(page.locator(".paper-card")).to_have_count(len(PAPERS))
        page.goto(BASE + "/index.html?paper=harmony")
        expect(page.locator("#detail-dialog")).to_be_visible()
        page.goto(BASE + "/index.html?q=scope%3Acore%20code%3Ayes")
        assert 0 < page.locator(".paper-card").count() < len(PAPERS)
        page.goto(BASE + "/index.html?entity=benchmarks&layout=table")
        expect(page.locator('[data-entity="benchmarks"]')).to_have_attribute("aria-pressed", "true")
        page.goto(BASE + "/papers.html?entity=datasets&layout=table&q=node:worldrender-main-training-data")
        expect(page.locator("#result-context")).to_be_visible()
        expect(page.locator("[data-dataset]")).to_have_count(1)
        expect(page.locator("[data-dataset]")).to_have_attribute(
            "data-object", "dataset-worldrender-main-training-dataset"
        )
        page.locator("#result-context button").click()
        expect(page.locator("#taxonomy-content")).to_contain_text("WorldRender")
        checks.append("both entry points, exact query, detail, benchmark and curated-reading links")
        for width in [1440, 390, 320]:
            page.set_viewport_size({"width": width, "height": 900})
            for theme in ["light", "dark"]:
                page.goto(BASE, wait_until="domcontentloaded")
                page.emulate_media(color_scheme=theme)
                page.reload(wait_until="domcontentloaded")
                expect(page.locator(".paper-card")).to_have_count(len(PAPERS))
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width, theme)
                for doc in ["readme", "taxonomy", "benchmarks", "data-guide", "contributing", "agent-review"]:
                    page.goto(BASE + "/" + doc + ".html", wait_until="domcontentloaded")
                    page.wait_for_function("document.querySelector('link[rel=stylesheet]').sheet !== null")
                    page.evaluate("document.fonts.ready")
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (
                        doc,
                        width,
                        theme,
                    )
            checks.append(f"collection and documents {width}px: light/dark, no overflow")
        nojs = browser.new_context(java_script_enabled=False, viewport={"width": 390, "height": 844})
        nojs.route(re.compile(r"^https?://(?!127\.0\.0\.1:)"), lambda route: route.abort())
        static = nojs.new_page()
        static.goto(BASE)
        expect(static.locator('noscript a[href="readme.html"]')).to_be_visible()
        static.locator('noscript a[href="readme.html"]').click()
        expect(static.locator(".prose")).to_contain_text("Code World Model")
        # Current documentation and its file:// links work without JavaScript.
        static.goto((ROOT / "dist" / "data-guide.html").as_uri())
        expect(static.locator("h1")).to_have_text("Data guide")
        static.locator('.document-links a[href="benchmarks.html"]').click()
        expect(static.locator("h1")).to_have_text("Benchmark Atlas")
        for entry in ["index.html", "papers.html"]:
            page.goto((ROOT / "dist" / entry).as_uri())
            expect(page.locator(".paper-card")).to_have_count(len(PAPERS))
        checks.append("no-JavaScript static collection, document navigation and file:// entries")
        assert not errors, errors
        assert not failed, failed
        browser.close()
    (OUT / "collection-qa.json").write_text(
        json.dumps(
            {"status": "passed", "checks": checks, "page_errors": errors, "failed_local_requests": failed},
            ensure_ascii=False,
            indent=2,
        )
    )
    print("Library browser checks passed: " + "; ".join(checks))


def test_downloads_and_resource_links(server_url):
    import csv

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(accept_downloads=True)
        for command, kind in [("", None), ("data:yes", "data"), ("weights:yes", "weights")]:
            page.goto(server_url + "/?q=" + command)
            expected = [
                x for x in PAPERS if kind is None or any(r["kind"] == kind for r in x.get("resources", []))
            ]
            expect(page.locator(".paper-card")).to_have_count(len(expected))
            with page.expect_download() as event:
                page.locator("#export-bib").click()
            bibtex = event.value.path().read_text()
            assert sum(
                bibtex.count("@" + kind + "{") for kind in ("misc", "inproceedings", "article")
            ) == len(expected)
            with page.expect_download() as event:
                page.locator("#export-csv").click()
            with event.value.path().open() as stream:
                assert {row["id"] for row in csv.DictReader(stream)} == {x["id"] for x in expected}
        page.goto(server_url + "/?q=data:yes")
        for item in (x for x in PAPERS if any(r["kind"] == "data" for r in x.get("resources", []))):
            links = page.locator(f'[data-paper="{item["id"]}"] .world-resources a[data-resource]')
            urls = links.evaluate_all("els=>els.map(e=>e.getAttribute('href'))")
            assert len(urls) == len(set(urls))
            assert {r["url"] for r in item.get("resources", [])} <= set(urls)
            assert (
                page.locator(f'[data-paper="{item["id"]}"] .world-resources [data-resource="data"]').count()
                >= 1
            )
        page.locator("#filter-open").click()
        page.select_option("#weights", "yes")
        assert "weights:yes" in page.locator("#search").input_value()
        browser.close()


def test_curated_nodes_datasets_and_stars(server_url, built_site):
    payload = json.loads(
        (built_site / "catalog.js").read_text().removeprefix("window.CWM_CATALOG = ").removesuffix(";\n")
    )
    first, second = payload["papers"][:2]
    first["github_stars"] = [{"repository": "org/one", "url": "https://github.com/org/one", "stars": 0}]
    second["github_stars"] = [{"repository": "org/two", "url": "https://github.com/org/two", "stars": 42}]
    second["publications"].insert(0, {"type": "conference", "venue": "Example Venue", "year": 2026})
    second["verification"]["basis"] = "primary_metadata"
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
        page.locator('[data-mode="taxonomy"]').click()
        expect(page.locator("#taxonomy-tabs button")).to_have_count(len(CATALOG["curation"]["tabs"]))
        page.locator('[data-taxonomy-tab="datasets"]').click()
        page.locator('#taxonomy-tree [data-taxonomy-node="datasets-generation"]').click()
        page.locator('#taxonomy-tree [data-taxonomy-node="generation-paired-data"]').click()
        expect(page.locator("#taxonomy-content")).to_contain_text("Paired Proxy")
        page.locator('#taxonomy-tree [data-taxonomy-node="worldrender-main-training-data"]').click()
        expect(page.locator("#taxonomy-content")).to_contain_text("WorldRender")
        page.locator('#taxonomy-content [data-node-members="worldrender-main-training-data"]').click()
        expect(page.locator("[data-dataset]")).to_have_count(1)
        expect(page.locator("[data-dataset]")).to_have_attribute(
            "data-object", "dataset-worldrender-main-training-dataset"
        )
        page.locator("#result-context button").click()
        expect(page.locator("#taxonomy-content")).to_contain_text("WorldRender")
        page.locator('#taxonomy-content [data-node-members="worldrender-main-training-data"]').click()
        expect(page.locator("[data-dataset]")).to_have_count(1)
        page.go_back()
        expect(page.locator("#taxonomy-content")).to_contain_text("WorldRender")
        expect(page.locator('[data-taxonomy-tab="datasets"]')).to_have_attribute("aria-pressed", "true")
        page.locator('[data-mode="discovery"]').click()
        page.locator('[data-entity="papers"]').click()
        page.locator('[data-view="list"]').click()
        page.locator('[data-home-remove="node"]').click() if page.locator(
            '[data-home-remove="node"]'
        ).count() else None
        expect(page.locator(".paper-card")).to_have_count(len(PAPERS))
        page.locator("#result-sort").select_option("stars")
        expect(page.locator(".paper-card").first).to_have_attribute("data-paper", second["id"])
        expect(page.locator(".paper-card").nth(1)).to_have_attribute("data-paper", first["id"])
        expect(page.locator(".paper-card").first.locator(".star-badge")).to_have_text("★ 42")
        expect(
            page.locator(".paper-card").first.locator(".impact-badge").filter(has_text="Example Venue")
        ).to_be_visible()
        page.locator(".paper-card").first.locator("[data-detail]").click()
        expect(page.locator("#detail-content .provenance")).to_contain_text("Primary bibliography reviewed")
        page.keyboard.press("Escape")
        page.locator('[data-command="public_data"][data-value="yes"]').click()
        expected = {
            x["id"] for x in PAPERS if any(d.get("access") == "public" for d in x.get("datasets", []))
        }
        assert set(page.locator(".paper-card").evaluate_all("els=>els.map(e=>e.dataset.paper)")) == expected
        page.locator('[data-entity="datasets"]').click()
        page.locator('[data-view="table"]').click()
        assert (
            set(page.locator("[data-dataset]").evaluate_all("els=>els.map(e=>e.dataset.dataset)")) == expected
        )
        assert {
            x.lower() for x in page.locator(".dataset-table tbody .dataset-access").all_text_contents()
        } == {"public"}
        page.locator("[data-dataset]").first.locator("[data-detail]").click()
        expect(page.locator(".detail-datasets")).to_be_visible()
        page.keyboard.press("Escape")
        page.goto(server_url + "/?paper=cwm-meta")
        expect(page.locator('#detail-content .link-group [data-resource="hf_paper"]')).to_be_visible()
        expect(page.locator("#detail-content .detail-facts").filter(has_text="Resources")).to_contain_text(
            "HF Daily"
        )
        assert not errors, errors
        browser.close()


def test_cli_browser_query_and_export_parity(server_url, built_site):
    """Real queries and exact local/cross-paper bindings use one selection contract."""
    payload = json.loads(
        (built_site / "catalog.js").read_text().removeprefix("window.CWM_CATALOG = ").removesuffix(";\n")
    )

    def cli(command, entity):
        result = subprocess.run(
            [sys.executable, "-m", "cwm", "query", "--stdin", "--entity", entity, command],
            input=json.dumps({"catalog": payload, "vocabularies": payload["vocabularies"]}),
            capture_output=True,
            text=True,
            check=True,
        )
        return json.loads(result.stdout)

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

        def check(command, entity):
            result = cli(command, entity)
            page.goto(
                server_url
                + "/?"
                + urlencode(
                    {"q": command, "entity": entity, "layout": "table" if entity != "papers" else "list"}
                )
            )
            if entity == "papers":
                rows = page.locator(".paper-card[data-paper]")
                expect(rows).to_have_count(len(result["papers"]))
                assert rows.evaluate_all("els=>els.map(e=>e.dataset.paper)") == [
                    paper["id"] for paper in result["papers"]
                ]
            else:
                kind = entity[:-1]
                rows = page.locator(f"[data-{kind}][data-object]")
                expect(rows).to_have_count(len(result["objects"]))
                assert rows.evaluate_all(
                    "(els,kind)=>els.map(e=>[e.dataset[kind],e.dataset.object])", kind
                ) == [[o["paper"], o["id"]] for o in result["objects"]]
            return result

        check("scope:core code:yes sort:newest", "papers")
        check("node:generation-paired-data dataset_access:public", "datasets")
        check("sort:title", "benchmarks")

        owner, evaluator = payload["papers"][:2]
        owner["datasets"] = [
            {"id": "cross_public", "name": "Cross public", "access": "public"},
            {"id": "cross_private", "name": "Cross private", "access": "private"},
        ]
        evaluator["datasets"] = [
            {"id": "local_public", "name": "Local public", "access": "public"},
            {"id": "local_private", "name": "Local private", "access": "private"},
        ]
        evaluator["evaluations"] = [
            {
                "suite": "Query binding fixture",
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
        result = check('evaluation_suite:"Query binding fixture" evaluation_data:public', "datasets")
        assert {o["id"] for o in result["objects"]} == {"cross_public", "local_public"}
        page.locator("#export-json").click()
        with page.expect_download() as download:
            page.locator("#export-json-confirm").click()
        exported = json.loads(download.value.path().read_text())
        assert exported["objects"] == result["objects"]
        for field in (
            "count",
            "paper_count",
            "linked_resources",
            "linked_resource_papers",
            "matched_paper_count",
        ):
            assert exported["selection"][field] == result[field]
        assert not errors, errors
        browser.close()


def test_v2_display_configuration_and_association_views(server_url):
    """Field preferences, selection and query state survive independent operations."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(viewport={"width": 1440, "height": 1000}, accept_downloads=True)
        context.grant_permissions(["clipboard-read", "clipboard-write"])
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(server_url)
        expect(page.locator("#display-guide")).to_be_visible()
        page.locator("#guide-skip").click()
        expect(page.locator("#display-guide")).to_be_hidden()
        page.locator("#search").fill("data:yes")
        page.locator("#search").blur()
        ids = page.locator(".paper-card").evaluate_all("rows=>rows.map(row=>row.dataset.paper)")
        assert ids and len(ids) < len(PAPERS)
        page.locator(".paper-card").first.locator("[data-compare]").click()
        page.locator("#view-preset").select_option("datasets")
        expect(page.locator('[data-view="table"]')).to_have_attribute("aria-pressed", "true")
        expect(page.locator("#search")).to_have_value("data:yes")
        assert (
            page.locator(".research-table tbody tr").evaluate_all("rows=>rows.map(row=>row.dataset.paper)")
            == ids
        )
        expect(page.locator(".research-table tbody tr").first.locator("[data-compare]")).to_have_attribute(
            "aria-pressed", "true"
        )
        expect(page.locator('.research-table thead th[data-field="data"]')).to_contain_text("Scale")
        assert page.locator('.research-table thead th[data-field="scale"]').count() == 0
        page.locator("#display-open").click()
        page.locator('#display-fields input[value="summary"]').check()
        page.locator("#display-density").select_option("compact")
        page.locator("#display-done").click()
        expect(page.locator('.research-table th[data-field="summary"]')).to_be_visible()
        assert page.locator("body").get_attribute("data-density") == "compact"
        page.locator("#display-open").click()
        with page.expect_download() as download:
            page.locator("#display-export").click()
        config = json.loads(download.value.path().read_text())
        assert "version" not in config and config["view"] == "table" and "summary" in config["fields"]
        assert "query" not in config and "data:yes" not in str(config)
        bad = {
            "name": "unsupported.json",
            "mimeType": "application/json",
            "buffer": b'{"view":"unsupported","fields":[]}',
        }
        page.locator("#display-file").set_input_files(bad)
        expect(page.locator("#display-status")).to_contain_text("Cannot load")
        expect(page.locator('#display-fields input[value="summary"]')).to_be_checked()
        good = {
            "name": "valid.json",
            "mimeType": "application/json",
            "buffer": b'{"view":"table","fields":["data","scale"],"sort":"dataset_count"}',
        }
        page.locator("#display-file").set_input_files(good)
        expect(page.locator("#display-status")).to_have_text("View loaded.")
        page.locator("#display-done").click()
        expect(page.locator("#search")).to_have_value("data:yes sort:dataset_count")
        expect(page.locator("#compare-count")).to_contain_text("1 / 4 selected")
        page.set_viewport_size({"width": 320, "height": 720})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        table = page.locator(".research-table-scroll")
        assert table.evaluate("e=>e.scrollWidth>e.clientWidth")
        page.locator('[data-view="list"]').click()
        expect(page.locator(".paper-card").first).to_be_visible()
        expect(page.locator("#compare-count")).to_contain_text("1 / 4 selected")
        page.locator("#search").fill("impossible-query-123456")
        page.locator("#search").blur()
        expect(page.locator("#compare-count")).to_contain_text("1 hidden")
        page.locator("#search").fill("data:yes")
        page.locator("#search").blur()
        page.locator("#search-presets-open").click()
        with page.expect_download() as downloaded:
            page.locator("#search-preset-export").click()
        search_config = json.loads(downloaded.value.path().read_text())
        assert search_config["query"] == "data:yes" and search_config["entity"] == "papers"
        page.locator("#search-preset-file").set_input_files(
            {
                "name": "restore-search.json",
                "mimeType": "application/json",
                "buffer": json.dumps(search_config).encode(),
            }
        )
        expect(page.locator("#search-presets-dialog")).to_be_hidden()
        expect(page.locator("#search")).to_have_value("data:yes")
        page.locator("#save-search").click()
        shared = page.evaluate("navigator.clipboard.readText()")
        assert "data%3Ayes" in shared and "sort%3Adataset_count" in shared
        page.locator("#export-json").click()
        with page.expect_download() as download:
            page.locator("#export-json-confirm").click()
        export = json.loads(download.value.path().read_text())
        assert "query" not in export["selection"]
        assert {r["id"] for r in export["papers"]} == set(ids)
        assert export["curated_at"] == CATALOG["curated_at"]
        assert export["catalog_count"] == len(PAPERS)
        assert export["module_coverage"] == CATALOG["module_coverage"]
        assert export["selection"]["count"] == len(ids)
        page.reload(wait_until="domcontentloaded")
        expect(page.locator("#display-guide")).to_be_hidden()
        assert page.locator(".paper-card").count() == len(ids)
        month = next(p["published"][:7] for p in PAPERS if p["published"])
        page.goto(server_url + "/?layout=list&q=sort:newest#commit-" + month)
        expect(page.locator("#commit-" + month)).to_be_attached()
        page.wait_for_function("window.scrollY > 0")
        assert not errors, errors
        locked = browser.new_context(viewport={"width": 390, "height": 844})
        locked.add_init_script("Object.defineProperty(window,'localStorage',{get(){throw Error('blocked')}})")
        locked_page = locked.new_page()
        locked_page.goto(server_url)
        expect(locked_page.locator(".paper-card")).to_have_count(len(PAPERS))
        locked_page.locator("#guide-skip").click()
        locked_page.locator("#view-preset").select_option("mechanisms")
        expect(locked_page.locator(".research-table tbody tr")).to_have_count(len(PAPERS))
        assert locked_page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        browser.close()


def test_v2_matching_facts_and_evidence(server_url, built_site):
    payload = json.loads(
        (built_site / "catalog.js").read_text().removeprefix("window.CWM_CATALOG = ").removesuffix(";\n")
    )
    first, second = payload["papers"][:2]
    evidence = {"source": "https://example.org/paper", "location": "Table 2", "checked": "2026-12-19"}
    for entry in (first, second):
        entry["models"] = [{"id": "renderer", "role": "renderer"}]
        entry["tasks"] = ["rule_induction"]
        entry["module_coverage"] = {
            "conditioning": {"status": "partial", "evidence": evidence},
            "classification": {"status": "partial", "evidence": evidence},
        }
    first["conditioning"] = [
        {
            "target": "renderer",
            "signal": "depth",
            "role": "input",
            "stages": ["inference"],
            "required": True,
            "evidence": evidence,
        }
    ]
    second["conditioning"] = [
        {
            "target": "renderer",
            "signal": "depth",
            "role": "target",
            "stages": ["training"],
            "evidence": evidence,
        }
    ]
    first["datasets"] = [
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
            + "/?q=condition_signal:depth%20condition_role:input%20condition_stage:inference%20condition_required:yes"
        )
        expect(page.locator(".paper-card")).to_have_count(1)
        expect(page.locator(".paper-card")).to_have_attribute("data-paper", first["id"])
        expect(page.locator(".matched-facts")).to_contain_text(
            "renderer · depth · input · inference · required"
        )
        expect(page.locator(".matched-facts a")).to_have_attribute("href", evidence["source"])
        page.locator(".paper-card [data-detail]").click()
        expect(page.locator("#detail-content")).to_contain_text("Condition input & targets")
        expect(page.locator("#detail-content")).to_contain_text("Required")
        statements = page.locator("#detail-content .detail-facts").filter(
            has=page.get_by_role("heading", name="Author statements · not independently verified")
        )
        expect(statements).to_contain_text(statement["claim"])
        expect(statements.locator("img")).to_have_count(0)
        expect(statements.locator("a")).to_have_attribute("href", statement["evidence"]["source"])
        release_links = page.locator("#detail-content .detail-datasets .fact-group > p").last.locator("a")
        expect(release_links).to_have_count(1)
        expect(release_links).to_have_attribute("href", evidence["source"])
        page.keyboard.press("Escape")
        page.locator("#export-json").click()
        with page.expect_download() as download:
            page.locator("#export-json-confirm").click()
        exported = json.loads(download.value.path().read_text())
        assert exported["papers"][0]["author_statements"] == [statement]
        page.goto(server_url + "/?q=dataset_release_purpose:training%20dataset_release_access:public")
        expect(page.locator(".empty-state")).to_be_visible()
        expect(page.locator("#query-status")).to_contain_text("Module review coverage")
        page.goto(server_url + "/?q=dataset_purpose:evaluation%20dataset_release_access:public")
        expect(page.locator(".paper-card")).to_have_count(1)
        expect(page.locator(".matched-facts")).to_contain_text("evaluation")
        page.locator("#view-preset").select_option("datasets")
        expect(page.locator(".research-table tbody tr")).to_have_count(1)
        expect(page.locator(".dataset-entry")).to_contain_text("evaluation")
        page.locator("#search-clear").click()
        page.goto(server_url + "/?q=task:rule_induction&layout=list")
        expect(page.locator(".paper-card")).to_have_count(2)
        page.goto(server_url + "/?q=author_term:%22Public%20training%20data%20claimed%22&layout=list")
        expect(page.locator(".paper-card")).to_have_count(1)
        expect(page.locator(".author-matches")).to_contain_text("Author statement")
        expect(page.locator(".author-matches a")).to_have_attribute("href", statement["evidence"]["source"])
        assert not errors, errors
        browser.close()
