import json
import re
import subprocess

import pytest
from markdown_it import MarkdownIt
from ruamel.yaml import YAML

from cwm import ROOT
from cwm.catalog.loader import load_citation
from cwm.catalog.taxonomy import taxonomy_navigation
from cwm.publishing.render import (
    build_site,
    news_markdown,
    pages_url,
    readme_metadata,
    recent_paper_window,
    render_readme,
    resource_link,
    templates,
    topic_nodes,
    upstream_repository,
    view_model,
)


def test_build_is_deterministic_and_exports_all_records(catalog_data, built_site):
    c, t = catalog_data
    repository = upstream_repository(load_citation())
    view = view_model(c, t, repository)
    description = load_citation()["abstract"]
    assert description in (built_site / "index.html").read_text()
    assert description in (built_site / "llms.txt").read_text()
    assert json.loads((built_site / "papers.json").read_text())["description"] == description
    readme = render_readme(view)
    assert readme == render_readme(view_model(c, t, repository))
    from cwm.publishing import metrics

    projected = metrics.project(c, metrics.load(), history=False)
    assert json.loads((built_site / "papers.json").read_text()) == {**projected, "publication": "preview"}
    payload = (
        (built_site / "catalog.js").read_text().removeprefix("window.CWM_CATALOG = ").removesuffix(";\n")
    )
    assert json.loads(payload)["vocabularies"] == {
        **t,
        "fields": json.loads((built_site / "fields.json").read_text()),
    }
    assert json.loads(payload)["taxonomy"] == c["taxonomy"]
    taxonomy_html = json.loads(payload)["taxonomy_html"]
    assert "paper=playgen2" in taxonomy_html["nodes"]["persistent-state-rules"]
    assert "topic:" not in taxonomy_html["nodes"]["video-planning-previsualization"]
    assert json.loads((built_site / "taxonomy.json").read_text()) == c["taxonomy"]
    assert "content" in c["taxonomy"]["tabs"][0]
    assert "content_html" not in c["taxonomy"]["tabs"][0]
    source_news = YAML(typ="safe", pure=True).load((ROOT / "data/news.yaml").read_text())
    assert json.loads((built_site / "news.json").read_text()) == source_news
    assert json.loads(payload)["news"] == source_news["news"]
    dates = [entry["date"] for entry in source_news["news"]]
    assert dates == sorted(dates, reverse=True)
    for entry in source_news["news"]:
        body = news_markdown(entry["body"], pages_url(view["UPSTREAM"]))
        line = f"{entry['icon']} {body}<br>"
        assert readme.count(line) == 1
        metadata = readme.split(line, 1)[1].splitlines()[1]
        assert f"<kbd>{entry['date']}</kbd>" in metadata
    assert json.loads((built_site / "index.json").read_text())["citation"] == "CITATION.cff"
    assert (built_site / "CITATION.cff").read_bytes() == (ROOT / "CITATION.cff").read_bytes()
    assert "CITATION.cff" in (built_site / "llms.txt").read_text()
    assert f"{view['SITE_URL']}news.json" in (built_site / "llms.txt").read_text()
    assert len((built_site / "llms.txt").read_text().splitlines()) <= 100
    assert not (built_site / "papers.bib").exists()
    assert not (built_site / "papers.csv").exists()


def test_generated_navigation_and_current_page(built_site):
    doc = (built_site / "index.html").read_text()
    assert 'href="index.html" data-mode-link="paper-index">Paper Index' in doc
    assert 'href="index.html?mode=taxonomy" data-mode-link="taxonomy">Taxonomy' in doc
    for control in (
        "query-editor",
        "filter-dialog",
        "query-help",
        "paper-list",
        "month-nav",
        "detail-dialog",
        "compare-dialog",
        "taxonomy-tree",
        "export-bib",
        "export-csv",
        "agents-dialog",
        "contribute-dialog",
        "cite-dialog",
        "github-link",
    ):
        assert doc.count(f'id="{control}"') == 1
    assert re.findall(r'<script src="([^"]+)"', doc) == [
        "catalog.js",
        *(["metrics.js"] if (built_site / "metrics.js").is_file() else []),
        "browser.bundle.js",
    ]
    assert (built_site / "browser.bundle.css").is_file()
    assert not (built_site / "app.js").exists()
    assert not (built_site / "home.css").exists()


def test_recent_window_includes_seven_dates_and_keeps_same_day_together():
    papers = [
        {"id": name, "title": name, "published": day}
        for name, day in zip(
            "abcde", ["2026-01-08", "2026-01-08", "2026-01-02", "2026-01-01", None], strict=True
        )
    ]
    window = recent_paper_window(papers, min_visible=1)
    assert window["start"] == "2026-01-02"
    assert window["visible"] == papers[:2]
    assert window["more"] == papers[2:3]


def test_readme_links_every_topic(catalog_data):
    view = view_model(*catalog_data, upstream_repository(load_citation()))
    rendered = render_readme(view)
    assert "## Paper Index" not in rendered and "## Recent papers" not in rendered
    assert not re.search(r"\]\((?:#(?:paper|benchmark|dataset)-|paper:|topic:)", rendered)
    html = MarkdownIt().render(rendered)
    site = view["SITE_URL"]
    header = rendered.split("</div>", 1)[0]
    labels = view["vocabularies"]["vocabularies"]["track"]["values"]
    tracks = [p.get("track", {}).get("primary", "missing") for p in view["papers"]]
    assert f"<b>{len(tracks)} Papers &amp; Projects</b>" in header
    assert re.findall(r'<a href="([^"]+)">([^<]+)</a>', header) == [("README.zh-CN.md", "简体中文")] + [
        (f"{site}?track={key}", f"{tracks.count(key)}&nbsp;{label}")
        for key, label in {**labels, "missing": "Unclassified"}.items()
        if key in tracks
    ] + [(site, "Paper Index"), (f"{site}?mode=taxonomy", "Taxonomy")]
    taxonomy = catalog_data[0]["taxonomy"]
    for tab in taxonomy["tabs"]:
        url = f"{site}?mode=taxonomy&tab={tab['id']}"
        assert f"]({url})" in rendered
        key = "objects" if tab["id"] in ("benchmarks", "datasets") else "papers"
        for node, _ in topic_nodes(tab["nodes"]):
            assert f"]({url}&node={node['id']}) ({node['counts'][key]})" in rendered
    assert html.count("&amp;node=") == len(taxonomy_navigation(taxonomy))


def test_readme_metadata_keeps_dates_and_linked_badges_on_one_baseline():
    date = "[<kbd>Dec 2026</kbd>](https://example.org/paper)"
    badge = resource_link("Code", "https://example.org/code")
    row = MarkdownIt().render(readme_metadata(date, badge))
    assert '<a href="https://example.org/paper"><kbd>Dec 2026</kbd></a>' in row
    assert '<a href="https://example.org/code"><img src=".github/badges/code.svg"' in row
    assert 'alt="Code"' in row and 'align="absmiddle"' in row and 'height="20"' in row
    assert "<sup>" not in row and "<sub>" not in row
    assert readme_metadata(date, "") == date
    assert resource_link("Paper", "https://example.org") == "[Paper](https://example.org)"


def test_readmes_share_catalog_and_paper_lists(catalog_data):
    view = view_model(*catalog_data, upstream_repository(load_citation()))
    english = render_readme(view)
    chinese = render_readme(view, template="README.zh-CN.md.j2")
    assert '<a href="README.md">English</a>' in chinese
    assert f"论文与项目（共 {view['PAPERS']} 条）" in chinese
    assert chinese.count("<details>") == english.count("<details>")
    for pattern in (r"^- .*<br>\n  .+$", r"\?mode=taxonomy&tab=[^)]+\) \(\d+\)", r"\?track=\w+\">\d+"):
        items = re.findall(pattern, english, re.MULTILINE)
        assert items and items == re.findall(pattern, chinese, re.MULTILINE)

    # A new paper and announcement must not wait for a translation.
    paper = {"id": "example", "title": "New example", "published": "2099-01-01"}
    view["papers"] = [*view["papers"], paper]
    view["PAPERS"] += 1
    view["news"] = [{"date": "2099-01-02", "body": "New announcement."}, *view["news"]]
    for template in ("README.md.j2", "README.zh-CN.md.j2"):
        updated = render_readme(view, template=template)
        assert "New announcement." in updated
        assert f"[New example]({view['SITE_URL']}?paper=example)" in updated


def test_generated_local_links_resolve(built_site):
    from html.parser import HTMLParser
    from urllib.parse import unquote, urlsplit

    class Links(HTMLParser):
        def __init__(self):
            super().__init__()
            self.ids = []
            self.urls = []

        def handle_starttag(self, tag, attrs):
            for key, value in attrs:
                if key == "id":
                    self.ids.append(value)
                if key in ("href", "src") and value:
                    self.urls.append(value)

    pages = {}
    for page in built_site.glob("*.html"):
        parsed = Links()
        parsed.feed(page.read_text())
        assert len(parsed.ids) == len(set(parsed.ids)), page.name
        pages[page.name] = parsed
    repository = upstream_repository(load_citation())
    owner, repo = repository.split("/")
    public_host = f"{owner.lower()}.github.io"
    public_prefix = f"/{repo}/"
    for name, parsed in pages.items():
        for value in parsed.urls:
            url = urlsplit(value)
            if url.netloc == public_host and url.path.startswith(public_prefix):
                target = unquote(url.path.removeprefix(public_prefix)) or "index.html"
            elif url.scheme or url.netloc:
                continue
            else:
                target = unquote(url.path) or name
            if target == ".":
                target = "index.html"
            assert (built_site / target).exists(), (name, value)
            if url.fragment and target in pages:
                assert unquote(url.fragment) in pages[target].ids, (name, value)


def test_document_redirects_preserve_anchors_and_library_queries(built_site):
    page = (built_site / "taxonomy.html").read_text()
    assert 'location.replace("index.html?mode=taxonomy"+location.hash)' in page
    scope = (ROOT / "src/cwm/agents/scope.md").read_text()
    from cwm.agents.llm import collection_scope

    assert scope == collection_scope() == (built_site / "scope.md").read_text()
    assert json.loads((built_site / "index.json").read_text())["research_scope"] == "scope.md"
    assert (
        'location.replace("index.html"+location.search+location.hash)'
        in (built_site / "papers.html").read_text()
    )


def test_rebuild_replaces_previous_generation_without_touching_sources(tmp_path, catalog_data):
    repository = upstream_repository(load_citation())
    documents = [ROOT / "README.md", ROOT / "README.zh-CN.md"]
    before_sources = {path: path.read_bytes() for path in documents}
    out = tmp_path / "site"
    build_site(*catalog_data, repository, out)
    before = {p.relative_to(out): p.read_bytes() for p in out.rglob("*") if p.is_file()}
    (out / "obsolete.js").write_text("stale asset")
    (out / "papers/stale-record.json").write_text("{}")
    build_site(*catalog_data, repository, out)
    assert before == {p.relative_to(out): p.read_bytes() for p in out.rglob("*") if p.is_file()}
    assert before_sources == {path: path.read_bytes() for path in documents}
    unrelated = tmp_path / "notes"
    unrelated.mkdir()
    (unrelated / "note.txt").write_text("Keep user files")
    with pytest.raises(ValueError, match="empty or a previously generated site"):
        build_site(*catalog_data, repository, unrelated)
    assert (unrelated / "note.txt").read_text() == "Keep user files"


def test_check_repo_detects_stale_generated_documents_without_writing(tmp_path, monkeypatch, catalog_data):
    from cwm import build

    stale = tmp_path / "README.md"
    stale.write_text("stale")
    monkeypatch.setattr(build, "ROOT", tmp_path)
    (tmp_path / "data").mkdir()
    (tmp_path / "CITATION.cff").write_bytes((ROOT / "CITATION.cff").read_bytes())
    monkeypatch.setattr(build, "read_sources", lambda **kwargs: (*catalog_data, []))
    monkeypatch.setattr(build, "derive_catalog", lambda c: c)
    monkeypatch.setattr(build, "view_model", lambda *args, **kwargs: {})
    monkeypatch.setattr(build, "render_readme", lambda view, template: f"fresh {template}")
    source = build.load()
    with pytest.raises(ValueError, match="out of date"):
        build.sync_readme(source, check=True)
    assert stale.read_text() == "stale"
    chinese = tmp_path / "README.zh-CN.md"
    assert not chinese.exists()
    build.sync_readme(source)
    assert stale.read_text() == "fresh README.md.j2"
    assert chinese.read_text() == "fresh README.zh-CN.md.j2"
    assert build.sync_readme(source, check=True) is None
    chinese.write_text("stale")
    with pytest.raises(ValueError, match="README.zh-CN.md"):
        build.sync_readme(source, check=True)
    assert chinese.read_text() == "stale"


def test_ci_document_sync_deferral_only_for_data_changes(tmp_path, monkeypatch):
    from cwm import build

    monkeypatch.setattr(build, "ROOT", tmp_path)
    subprocess.run(["git", "init", "-q", tmp_path], check=True)

    def commit():
        subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
        subprocess.run(
            ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-qm", "test"],
            cwd=tmp_path,
            check=True,
        )

    (tmp_path / "README.md").write_text("readme")
    commit()
    base = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=tmp_path, text=True).strip()
    assert not build.data_only_revision(base)
    paper = tmp_path / "data/papers/example.yaml"
    paper.parent.mkdir(parents=True)
    paper.write_text("id: example")
    commit()
    assert build.data_only_revision(base)
    (tmp_path / "README.md").write_text("changed")
    assert not build.data_only_revision(base)
    assert not build.data_only_revision("invalid")


def test_project_attribution_is_independent_of_deployment(monkeypatch, catalog_data):
    config = load_citation()
    upstream = upstream_repository(config)
    original = "https://github.com/" + upstream
    assert upstream == "AzureRossi/Awesome-Code-World-Model"
    assert config["repository-code"] == original
    assert config["date-released"] == "2026-12-08"
    fork = "contributor/renamed-library"
    monkeypatch.setenv("GITHUB_REPOSITORY", fork)
    assert upstream_repository(config) == upstream
    canonical = render_readme(view_model(*catalog_data, upstream, citation=config))
    for repository in (upstream, fork):
        view = view_model(*catalog_data, repository, citation=config)
        assert render_readme(view) == canonical
        rendered = canonical
        assert f"{original}/issues/new?template=quick.yml" in rendered
        assert "https://azurerossi.github.io/Awesome-Code-World-Model/" in rendered
        assert "(CITATION.cff)" in rendered and "@misc{yang2026awesomecodeworldmodel," in rendered
        assert f"url = {{{original}}}" in rendered and "year = {2026}" in rendered
        home = templates().get_template("index.html.j2").render(**view)
        authors = "Zihao Yang and Chaofan Luo and Cheng Kai and Ruiqi Wu and Shifeng Liu and Shaofeng Zhang"
        assert authors in home and authors in rendered
        assert f"url = {{{original}}}" in home and "year = {2026}" in home
        assert "journal =" not in home
        assert f'id="github-star-link" class="hero-cta" href="{original}"' in home
        assert f'id="github-home-link" class="header-github" href="https://github.com/{repository}"' in home
        guide = templates().get_template("llms.txt.j2").render(**view)
        assert f"https://github.com/{repository}/issues/new?template=quick.yml" in guide
        assert original in guide
        if repository == fork:
            assert "https://contributor.github.io/renamed-library/" in guide


def test_draft_validation_never_authorizes_publication(tmp_path):
    from cwm import build

    source = build.load(allow_draft=True)
    for operation in (build.sync_readme, lambda ref: build.build_site_files(ref, tmp_path)):
        with pytest.raises(ValueError, match="strict validation"):
            operation(source)
    assert not list(tmp_path.iterdir())


def test_preview_and_published_builds(tmp_path, monkeypatch):
    from cwm.build import build_site_files, load

    sources = [ROOT / "data/news.yaml", ROOT / "data/metrics.json"]
    before = [path.read_bytes() for path in sources]
    source = load()
    preview = tmp_path / "preview"
    website = "12345678-1234-4321-8123-123456789abc"
    monkeypatch.setenv("UMAMI_WEBSITE_ID", website)
    published = tmp_path / "published"
    build_site_files(source, published, published=True)
    assert json.loads((published / "index.json").read_text())["publication"] == "published"
    build_site_files(source, preview)
    assert json.loads((preview / "index.json").read_text())["publication"] == "preview"
    assert f'data-umami-id="{website}"' in (published / "index.html").read_text()
    assert "data-umami-id" not in (preview / "index.html").read_text()
    assert (preview / "metrics.js").read_bytes() == (published / "metrics.js").read_bytes()
    assert [path.read_bytes() for path in sources] == before


@pytest.mark.parametrize("directory", ["config", "frontend"])
def test_build_rejects_source_directories(tmp_path, directory, monkeypatch):
    from cwm.publishing import render

    monkeypatch.setattr(render, "ROOT", tmp_path)
    out = tmp_path / directory / "empty"
    with pytest.raises(ValueError, match="outside repository sources"):
        build_site({}, {}, "org/repo", out)
    assert not out.exists()
