import json
import re
import subprocess

import pytest
from ruamel.yaml import YAML

from cwm import ROOT
from cwm.catalog.core import load_collection
from cwm.publishing.markdown import markdown_body, safe_readme_html
from cwm.publishing.projection import object_anchor
from cwm.publishing.render import (
    build_site,
    curation_nodes,
    deployment_repository,
    document_page,
    env,
    render_documents,
    view_model,
)


def test_build_is_deterministic_and_exports_all_records(catalog_data, built_site):
    c, t = catalog_data
    repository = deployment_repository(load_collection())
    view = view_model(c, t, repository)
    description = load_collection()["description"]
    assert description in (built_site / "index.html").read_text()
    assert description in (built_site / "llms.txt").read_text()
    assert json.loads((built_site / "papers.json").read_text())["description"] == description
    docs = render_documents(view)
    assert docs == render_documents(view_model(c, t, repository))
    for filename, path in (("readme", ROOT / "README.md"), ("benchmarks", ROOT / "docs/benchmarks.md")):
        assert (built_site / f"{filename}.html").read_text() == document_page(
            "Repository guide" if filename == "readme" else "Benchmark Atlas",
            docs[path],
            filename,
            repository,
        )
    assert json.loads((built_site / "papers.json").read_text()) == {**c, "publication": "preview"}
    payload = (
        (built_site / "catalog.js").read_text().removeprefix("window.CWM_CATALOG = ").removesuffix(";\n")
    )
    assert json.loads(payload)["vocabularies"] == t
    assert json.loads(payload)["curation"] == c["curation"]
    source_news = YAML(typ="safe", pure=True).load((ROOT / "data/news.yaml").read_text())
    assert json.loads((built_site / "news.json").read_text()) == source_news
    assert json.loads(payload)["news"] == source_news["news"]
    dates = [entry["date"] for entry in source_news["news"]]
    assert dates == sorted(dates, reverse=True)
    for entry in source_news["news"]:
        line = f"{entry['icon']} **[{entry['date']}] {entry['title']}** — {entry['body']}"
        assert docs[ROOT / "README.md"].count(line) == 1
    assert (built_site / "llms.txt").exists()
    assert f"{view['SITE_URL']}news.json" in (built_site / "llms.txt").read_text()
    assert len((built_site / "llms.txt").read_text().splitlines()) <= 100
    assert not (built_site / "papers.bib").exists()
    assert not (built_site / "papers.csv").exists()


def test_generated_navigation_and_current_page(built_site):
    expected = [
        ("index.html", "Discovery"),
        ("index.html?mode=taxonomy", "Taxonomy"),
        ("benchmarks.html", "Benchmark Atlas"),
        ("data-guide.html", "Data guide"),
        ("contributing.html", "Contribute"),
        ("readme.html", "README"),
    ]
    for path in built_site.glob("*.html"):
        doc = path.read_text()
        navigation = re.search(
            r'<nav class="[^"]+" aria-label="Main navigation">(.*?)</nav>', doc, re.DOTALL
        ).group(1)
        actual = re.findall(r'<a[^>]*href="([^"]+)"[^>]*>([^<]+)</a>', navigation)
        links = list(expected)
        if path.stem == "taxonomy":
            links[1] = ("taxonomy.html", "Taxonomy")
        assert actual[:-1] == links
        assert actual[-1][1] == "GitHub"
        assert doc.count('aria-current="page"') == 1
        assert '<html lang="en"' in doc
        if path.stem in ("index", "papers"):
            assert 'href="index.html" aria-current="page"' in doc
            assert 'id="taxonomy-tree"' in doc
            assert "{{" not in doc
            footer = doc.split("<footer", 1)[1]
            for target in ["taxonomy.html", "data-guide.html", "contributing.html"]:
                assert f'href="{target}"' in footer
            for button in ["export-bib", "export-csv", "github-link"]:
                assert f'id="{button}"' in footer
            for control in [
                "search",
                "filter-dialog",
                "completions",
                "paper-list",
                "month-nav",
                "detail-dialog",
                "compare-dialog",
                "taxonomy-tree",
            ]:
                assert f'id="{control}"' in doc
            assert re.findall(r'<script src="([^"]+)"', doc) == [
                "catalog.js",
                "identity.js",
                "query.js",
                "query-export.js",
                "search-ui.js",
                "views.js",
                "app.js",
            ]
        else:
            assert f'href="{path.name}" aria-current="page"' in doc
    assert 'id="maintenance"' in (built_site / "contributing.html").read_text()
    assert {p.stem for p in built_site.glob("*.html")} == {
        "index",
        "papers",
        "taxonomy",
        "benchmarks",
        "data-guide",
        "contributing",
        "agent-review",
        "readme",
    }


def test_long_documents_have_unique_linked_section_anchors():
    doc = document_page("Example", "# Title\n\n## Same\n\n## Same\n\n## Third\n\n## Fourth\n", "example")
    for anchor in ["same", "same-2", "third", "fourth"]:
        assert doc.count(f'id="{anchor}"') == 1
        assert doc.count(f'href="#{anchor}"') == 2
    assert 'class="toc-mobile"' in doc
    assert 'class="document-toc"' not in document_page("Short", "## One heading\n", "short")


def test_static_discovery_keeps_every_record_and_curated_members(catalog_data, built_site):
    repository = deployment_repository(load_collection())
    documents = render_documents(view_model(*catalog_data, repository))
    rendered = documents[ROOT / "README.md"]
    papers = catalog_data[0]["papers"]
    entry = env.get_template("entry.md.j2").module.entry
    discovery = rendered.split('<a id="discovery"></a>', 1)[1]
    for p in papers:
        assert discovery.count(f'<a id="paper-{p["id"]}"></a>') == 1
        assert f"{entry(p)} · [Record]" in discovery
        for d in p.get("datasets", []):
            assert discovery.count(f'<a id="{object_anchor("dataset", p["id"], d["id"])}"></a>') == 1
    curation = catalog_data[0]["curation"]
    assert {p["id"] for p in papers} - set(curation["reverse"])
    for tab in curation["tabs"]:
        for node, _, _ in curation_nodes(tab["nodes"]):
            assert rendered.count(f'<a id="node-{node["id"]}"></a>') == 1
            for member in node["members"]:
                kind = next((key for key in ("benchmark", "dataset") if key in member), None)
                anchor = (
                    f"paper-{member['paper']}"
                    if kind is None
                    else object_anchor(kind, member["paper"], member[kind])
                )
                assert f"#{anchor})" in rendered
    body = markdown_body(rendered)
    anchors = re.findall(r'id="([a-z0-9-]+)"', body)
    assert len(anchors) == len(set(anchors))
    assert set(re.findall(r'href="#([a-z0-9-]+)"', body)) <= set(anchors)
    assert body.count("<details>") == body.count("</details>")
    assert "<summary>Earlier collection updates</summary>" in body
    assert {path.name for path in (ROOT / "docs").iterdir()} == {
        "taxonomy.md",
        "data-guide.md",
        "benchmarks.md",
    }
    protocols = sum(len(p.get("benchmarks", [])) for p in papers)
    benchmarks = documents[ROOT / "docs/benchmarks.md"]
    rows = sum(line.startswith('| <a id="benchmark-') for line in benchmarks.splitlines())
    assert f"{protocols} protocols" in benchmarks
    assert rows == protocols
    assert {
        object_anchor("benchmark", p["id"], b["id"]) for p in papers for b in p.get("benchmarks", [])
    } == set(re.findall(r'<a id="(benchmark-[^"]+)"></a>', benchmarks))
    assert "SimCode4D" in benchmarks
    assert "CombatStateBench" in rendered


def test_dates_and_safe_markup(catalog_data):
    papers = {p["id"]: p for p in catalog_data[0]["papers"]}
    entry = env.get_template("entry.md.j2").module.entry
    assert papers["streaming-cwm"]["published"] is None
    assert entry(papers["streaming-cwm"]).startswith("[Date TBC]")
    for identifier, published in [("harmony", "2026-09-22"), ("vibeworlding", "2026-08-15")]:
        p = papers[identifier]
        assert p["published"] == published
        assert entry(p, recent=True, update_date="2026-10-21").startswith("[2026-10-21]")
        assert entry(p).startswith("[" + published[:7] + "]")
        assert entry(p, recent=True).startswith("[" + published + "]")
    rendered = markdown_body(entry(papers["code-world-model"]))
    assert '<a href="https://arxiv.org/abs/2608.25927">' in rendered
    rendered = safe_readme_html(
        '<div onclick="bad()"><img src="site/banner.svg" onerror="bad()"><a href="javascript:bad()">bad</a></div>'
    )
    assert not any(x in rendered for x in ("onclick", "onerror", "javascript:"))
    assert 'src="banner.svg"' in rendered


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
    repository = deployment_repository(load_collection())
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


def test_document_links_and_section_anchors(built_site):
    guide = (built_site / "data-guide.html").read_text()
    contributing = (built_site / "contributing.html").read_text()
    repository = deployment_repository(load_collection())
    assert 'href="vocabularies.json"' in guide
    assert 'href="curation.json"' in guide
    assert 'href="schema.json"' in guide
    assert 'href="benchmarks.html"' in guide
    assert 'href="contributing.html#development-and-tests"' in guide
    assert f'href="https://github.com/{repository}/tree/main/schema"' in guide
    assert (
        f'href="https://github.com/{repository}/blob/main/.agents/skills/add-paper/SKILL.md"' in contributing
    )
    readme = (built_site / "readme.html").read_text()
    assert 'href="papers/worldrender.json"' in readme
    assert 'href="index.html?mode=taxonomy' in readme
    for filename, anchors in {
        "taxonomy": ["1-two-directions-by-research-objective"],
        "benchmarks": ["interpret-protocol-use"],
    }.items():
        page = (built_site / f"{filename}.html").read_text()
        for anchor in anchors:
            assert f'id="{anchor}"' in page, (filename, anchor)


def test_rebuild_replaces_previous_generation_without_touching_sources(tmp_path, catalog_data):
    repository = deployment_repository(load_collection())
    documents = [ROOT / "README.md", ROOT / "docs/benchmarks.md"]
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
    (tmp_path / "data/collection.yaml").write_bytes((ROOT / "data/collection.yaml").read_bytes())
    monkeypatch.setattr(build, "load_catalog", lambda **kwargs: catalog_data)
    monkeypatch.setattr(build, "derive_catalog", lambda c: c)
    monkeypatch.setattr(build, "view_model", lambda *args, **kwargs: {})
    monkeypatch.setattr(build, "render_documents", lambda view: {stale: "fresh"})
    source = build.load()
    with pytest.raises(ValueError, match="out of date"):
        build.check_documents(source)
    assert stale.read_text() == "stale"
    build.sync_documents(source)
    assert stale.read_text() == "fresh"
    assert build.check_documents(source) is None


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


def test_project_attribution_is_independent_of_deployment(tmp_path, monkeypatch, catalog_data):
    config = load_collection()
    upstream = config["upstream_repository"]
    original = "https://github.com/" + upstream
    assert upstream == "AzureRossi/Awesome-Code-World-Model"
    assert "url" not in config["citation"]
    assert (
        config["citation"]["author"]
        == "Zihao Yang and Cheng Kai and Chaofan Luo and Shifeng Liu and Shaofeng Zhang"
    )
    fork = "contributor/Awesome-Code-World-Model"
    monkeypatch.setenv("GITHUB_REPOSITORY", fork)
    assert deployment_repository(config, root=tmp_path) == fork
    monkeypatch.delenv("GITHUB_REPOSITORY")
    assert deployment_repository(config, root=tmp_path) == upstream
    subprocess.run(["git", "init", "-q", tmp_path], check=True)
    subprocess.run(
        ["git", "remote", "add", "origin", "git@github.com:" + fork + ".git"], cwd=tmp_path, check=True
    )
    assert deployment_repository(config, root=tmp_path) == fork
    for repository in (upstream, fork):
        view = view_model(*catalog_data, repository, collection=config)
        assert view["IS_FORK"] == (repository != upstream)
        rendered = render_documents(view)[ROOT / "README.md"]
        assert f'Original project: <a href="{original}">' in rendered
        assert f"https://github.com/{repository}/issues/new?template=quick.yml" in rendered
        assert config["citation"]["author"] in rendered
        assert f"url = {{{original}}}" in rendered
        home = env.get_template("index.html.j2").render(**view)
        assert ("Contributor-maintained fork" in home) == (repository != upstream)
        assert f'id="github-star-link" class="hero-cta" href="{original}"' in home
        assert f'id="github-home-link" class="github-link" href="https://github.com/{repository}"' in home
        guide = env.get_template("llms.txt.j2").render(**view)
        assert f"https://github.com/{repository}/issues/new?template=quick.yml" in guide
        assert original in guide


def test_draft_validation_never_authorizes_publication(tmp_path):
    from cwm import build

    source = build.load(allow_draft=True)
    for operation in (build.sync_documents, lambda ref: build.publish(ref, tmp_path)):
        with pytest.raises(ValueError, match="strict validation"):
            operation(source)
    assert not list(tmp_path.iterdir())


def test_commonmark_links_tables_and_final_allowlist():
    body = markdown_body(
        """1. [Guide](docs/data-guide.md#scope)
   - **Nested** and `inline`

| Name | Value |
| --- | --- |
| Example | 42 |

<div onclick="x"><a href="jav&#x61;script:bad()">broken</a></div>

[other](//untrusted.example/path)
"""
    )
    assert '<a href="data-guide.html#scope">' in body and "<strong>Nested</strong>" in body
    assert '<div class="table-scroll" tabindex="0"><table>' in body and "<td>42</td>" in body
    assert "onclick" not in body and "javascript:" not in body and 'href="//' not in body
