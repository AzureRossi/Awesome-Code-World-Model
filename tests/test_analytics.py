"""Exercise the deployed hostname offline, including query strings and blocked scripts."""

from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from cwm.catalog.loader import load_citation
from cwm.publishing.render import pages_url, upstream_repository


def test_analytics(built_site):
    base = pages_url(upstream_repository(load_citation()))
    tracker = "https://cloud.umami.is/script.js"
    home = (
        (built_site / "index.html")
        .read_text()
        .replace("<body ", '<body data-umami-id="12345678-1234-4321-8123-123456789abc" ')
    )
    stub = """
      window.events = [];
      window.umami = { track: payload => window.events.push(JSON.parse(JSON.stringify(payload))) };
    """

    def serve(route):
        url = route.request.url
        if url == tracker:
            route.fulfill(body=stub, content_type="application/javascript")
        elif url.startswith(base) and urlsplit(url).path.endswith(("/", ".js", ".css")):
            name = urlsplit(url).path.split("/")[-1]
            if not name:
                route.fulfill(body=home, content_type="text/html")
            else:
                route.fulfill(path=built_site / name)
        else:
            route.abort()

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.set_default_timeout(7000)
        page.route("**/*", serve)
        page.add_init_script("""
          Object.defineProperty(navigator, 'clipboard', { value: {
            writeText: async () => { if (window.failCopy) throw Error('blocked'); }
          }});
        """)
        page.goto(
            base + "?q=world+and+code&sort=newest#secret",
            referer="https://example.org/private?q=secret",
        )
        page.wait_for_function("window.events?.length === 1")
        page.locator("#search-clear").click()
        search = page.locator("#search")
        search.fill("private")
        search.fill("unfindableprivatesearchterm")
        search.blur()
        page.wait_for_function("window.events.length > 1")
        page.locator("#search-clear").click()
        card = page.locator(".paper-card").first
        paper = card.get_attribute("data-paper")
        link = card.locator("a[data-resource]").first
        kind = link.get_attribute("data-resource")
        link.evaluate("a => a.addEventListener('click', e => e.preventDefault())")
        link.click()
        link.click()
        card.locator("[data-detail]").first.click()
        page.evaluate("window.failCopy = true")
        page.locator("#copy-citation").click()
        page.evaluate("window.failCopy = false")
        page.locator("#copy-citation").click()
        page.locator("#detail-dialog .close-dialog").click()
        page.wait_for_function("!new URLSearchParams(location.search).has('paper')")
        toggles = page.locator(".paper-card .compare-toggle")
        toggles.nth(0).click()
        toggles.nth(1).click()
        page.locator("#compare-open").click()
        page.locator("#compare-groups").click()
        page.locator("#compare-dialog .close-dialog").click()
        if (built_site / "metrics.js").exists():
            page.locator("[data-trend-help]").click()
        page.locator('[data-mode-link="taxonomy"]').click()
        topic = page.locator("#taxonomy-tree [data-taxonomy-node]").first
        node = topic.get_attribute("data-taxonomy-node")
        topic.click()

        events = page.evaluate("window.events")
        expected = [
            (None, None),
            ("search", {"results": 0}),
            ("resource_click", {"paper": paper, "kind": kind, "first": True}),
            ("resource_click", {"paper": paper, "kind": kind, "first": False}),
            ("paper_open", {"paper": paper}),
            ("bibtex_copy", {"paper": paper}),
            ("compare_open", {"count": 2}),
        ]
        if (built_site / "metrics.js").exists():
            expected.append(("trending_interaction", None))
        expected.append(("taxonomy_open", {"node": node}))
        assert [(e.get("name"), e.get("data")) for e in events] == expected
        assert all(e["url"] == base and e["referrer"] == "https://example.org" for e in events)
        assert all(word not in str(events) for word in ("private", "secret", "newest", "world+and+code"))

        for signal, value in [("globalPrivacyControl", "true"), ("doNotTrack", "'1'")]:
            protected = browser.new_page()
            protected.route("**/*", serve)
            protected.add_init_script(f"Object.defineProperty(navigator, '{signal}', {{value: {value}}})")
            protected.goto(base)
            protected.locator(".paper-card").first.wait_for()
            assert protected.locator(f'script[src="{tracker}"]').count() == 0
            protected.close()

        page.route(tracker, lambda route: route.abort())
        page.goto(base)
        page.locator(".paper-card [data-detail]").first.click()
        page.locator("#detail-dialog[open]").wait_for()
        browser.close()
