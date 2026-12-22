"""Render deterministic documents and the static site from the catalog."""

import html
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from cwm import ROOT
from cwm.catalog.core import load_collection
from cwm.catalog.identifiers import preferred_title, primary_url, publication_links
from cwm.catalog.yaml_source import decode_yaml, read_bytes
from cwm.publishing.feeds import feeds
from cwm.publishing.markdown import DOCUMENT_SOURCES, markdown_body
from cwm.publishing.projection import machine_files, object_anchor

env = Environment(
    loader=FileSystemLoader(ROOT / "templates"),
    undefined=StrictUndefined,
    keep_trailing_newline=True,
    trim_blocks=True,
    lstrip_blocks=True,
)


def md(value):
    return value.replace("|", "\\|").replace("\n", " ")


NAVIGATION = [
    ("index", "Discovery"),
    ("taxonomy", "Taxonomy"),
    ("benchmarks", "Benchmark Atlas"),
    ("data-guide", "Data guide"),
    ("contributing", "Contribute"),
    ("readme", "README"),
]


def document_page(title, content, filename, repository=""):
    # Supplemental documents identify themselves in the breadcrumb, not a changing main menu.
    context_title = html.escape(title.split(" / ")[0])
    current = (
        f'<a class="document-current" href="{html.escape(filename, quote=True)}.html" aria-current="page">{context_title}</a>'
        if filename not in {name for name, _ in NAVIGATION}
        else f"<span>{context_title}</span>"
    )
    body = markdown_body(content, DOCUMENT_SOURCES.get(filename, "README.md"), repository)
    headings = []
    used_ids = set(re.findall(r'\bid="([^"]+)"', body))

    def heading_anchor(match):
        level, content = match.groups()
        label = html.unescape(re.sub(r"<[^>]+>", "", content))
        slug = re.sub(r"[^\w-]+", "-", label.lower()).strip("-") or "section"
        anchor = slug
        number = 2
        while anchor in used_ids:
            anchor = f"{slug}-{number}"
            number += 1
        used_ids.add(anchor)
        if level == "2":
            headings.append((anchor, label))
        # GitHub's Markdown slugs can differ from the site's existing slugs
        # (for example, an ampersand between spaces). Support both forms.
        github_slug = re.sub(r"[^\w -]", "", label.lower()).replace(" ", "-")
        alias = ""
        if github_slug and github_slug not in used_ids:
            used_ids.add(github_slug)
            alias = f'<div id="{github_slug}"></div>'
        return alias + f'<h{level} id="{anchor}">{content}</h{level}>'

    body = re.sub(r"<h([2-6])>(.*?)</h\1>", heading_anchor, body)
    toc = ""
    if len(headings) >= 4:
        entries = "".join(
            f'<a href="#{html.escape(anchor, quote=True)}">{html.escape(label)}</a>'
            for anchor, label in headings
        )
        toc = f"""<aside class="document-toc" aria-label="Table of contents">
<div class="toc-desktop"><p class="eyebrow">ON THIS PAGE</p><nav aria-label="Sections">{entries}</nav></div>
<details class="toc-mobile"><summary>On this page</summary><nav aria-label="Sections">{entries}</nav></details>
</aside>"""
    return env.get_template("document.html.j2").render(
        title=title,
        current=current,
        toc=toc,
        body=body,
        navigation=NAVIGATION,
        current_page=filename,
        GITHUB="https://github.com/" + repository if repository else "readme.html",
    )


env.filters["md"] = md
env.filters["primary_url"] = primary_url
env.filters["preferred_title"] = preferred_title
env.filters["publication_links"] = publication_links


def curation_nodes(nodes, direction=None, depth=0):
    """Walk the canonical node order and carry inherited direction."""
    for node in nodes:
        effective_direction = node.get("direction") or direction
        yield node, effective_direction, depth
        yield from curation_nodes(node["children"], effective_direction, depth + 1)


def document_curation(curation, by_id):
    """Resolve selected objects without storing paper metadata in the curation source."""
    tabs = []
    for tab in curation["tabs"]:
        nodes = []
        for node, direction, depth in curation_nodes(tab["nodes"]):
            entries = []
            for member in node["members"]:
                paper = by_id[member["paper"]]
                anchor = f"#paper-{paper['id']}"
                title = paper["short_title"]
                for kind in ("benchmark", "dataset"):
                    if kind not in member:
                        continue
                    fact = next(row for row in paper[kind + "s"] if row["id"] == member[kind])
                    anchor = ("docs/benchmarks.md#" if kind == "benchmark" else "#") + object_anchor(
                        kind, paper["id"], fact["id"]
                    )
                    title = fact["name"]
                entries.append({"title": title, "link": anchor, "reason": member["reason"]})
            nodes.append(
                {**node, "heading": "#" * min(4 + depth, 6), "direction": direction, "entries": entries}
            )
        tabs.append({**tab, "nodes": nodes})
    return tabs


def protocol_groups(papers, curation):
    """Partition protocols by their exact object membership, preserving unselected protocols."""
    directions = {}
    for tab in curation["tabs"]:
        if tab["id"] != "benchmarks":
            continue
        for node, direction, _ in curation_nodes(tab["nodes"]):
            if direction not in ("generation", "understanding"):
                continue
            for member in node["members"]:
                if "benchmark" in member:
                    directions.setdefault((member["paper"], member["benchmark"]), set()).add(direction)
    groups = [
        ("Generation", {"generation"}, []),
        ("Understanding", {"understanding"}, []),
        ("Cross-direction", {"generation", "understanding"}, []),
        ("Discovery-only protocols", set(), []),
    ]
    for paper in papers:
        for fact in paper.get("benchmarks", []):
            key = (paper["id"], fact["id"])
            selected = directions.get(key, set())
            rows = next(rows for _, supported, rows in groups if supported == selected)
            rows.append({"paper": paper, "protocol": fact, "anchor": object_anchor("benchmark", *key)})
    return [{"title": title, "rows": rows} for title, _, rows in groups if rows]


def deployment_repository(collection, root=ROOT):
    """Use the Actions repository or local GitHub origin; archives default upstream."""
    if repository := os.getenv("GITHUB_REPOSITORY"):
        return repository
    try:
        result = subprocess.run(
            ["git", "remote", "get-url", "origin"], cwd=root, capture_output=True, text=True
        )
    except FileNotFoundError:
        return collection["upstream_repository"]
    if result.returncode == 0:
        match = re.fullmatch(
            r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)",
            result.stdout.strip().removesuffix(".git"),
        )
        if match:
            return match[1]
    return collection["upstream_repository"]


def view_model(catalog, vocabularies, repository, *, collection=None):
    papers = catalog["papers"]
    curation = catalog["curation"]
    if collection is None:
        collection = load_collection()
    upstream = collection["upstream_repository"]
    news = decode_yaml(read_bytes(ROOT / "data/news.yaml"))[1]["news"]
    site_url = (
        f"https://{repository.split('/')[0].lower()}.github.io/{repository.split('/')[1]}/"
        if repository
        else "./"
    )
    benchmarks = sum(len(p.get("benchmarks", [])) for p in papers)
    datasets = sum(len(p.get("datasets", [])) for p in papers)
    by_id = {p["id"]: p for p in papers}
    return dict(
        catalog=catalog,
        papers=papers,
        vocabularies=vocabularies,
        curation=curation,
        news=news,
        citation=collection["citation"],
        navigation=NAVIGATION,
        current_page="index",
        SITE_URL=site_url,
        GITHUB="https://github.com/" + repository if repository else "readme.html",
        REPOSITORY=repository,
        UPSTREAM=upstream,
        UPSTREAM_GITHUB="https://github.com/" + upstream,
        IS_FORK=bool(repository and repository.casefold() != upstream.casefold()),
        PAPERS=len(papers),
        BENCHMARKS=benchmarks,
        DATASETS=datasets,
        CODE=sum(any(r["kind"] == "code" for r in p.get("resources", [])) for p in papers),
        UPDATED=catalog["curated_at"],
        STATS=f"<b>{len(papers)} papers &amp; projects</b> · <b>{benchmarks} benchmark protocols</b> · <b>{datasets} datasets</b><br>Collection updated {catalog['curated_at']}",
        recent=sorted(
            (p for p in papers if p["published"]), key=lambda p: (p["published"], p["id"]), reverse=True
        )[:20],
        curation_tabs=document_curation(curation, by_id),
        protocol_groups=protocol_groups(papers, curation),
        object_anchor=object_anchor,
    )


def render_documents(view):
    return {
        ROOT / "README.md": env.get_template("README.md.j2").render(**view),
        ROOT / DOCUMENT_SOURCES["benchmarks"]: env.get_template("benchmarks.md.j2").render(**view),
    }


def build_site(catalog, vocabularies, repository, out, *, collection=None, schema=None):
    """Render a complete generation before replacing the dedicated output directory."""
    machine = machine_files(catalog, vocabularies, schema=schema)
    view = view_model(catalog, vocabularies, repository, collection=collection)
    documents = render_documents(view)
    out = Path(out).absolute()
    if out.is_symlink():
        raise ValueError(f"Output must be an ordinary directory: {out}")
    out = out.resolve()
    source_dirs = (
        "data",
        "docs",
        "schema",
        "src",
        "site",
        "templates",
        "tests",
        ".git",
        ".github",
        ".agents",
    )
    if out == ROOT or out in ROOT.parents or any(out.is_relative_to(ROOT / name) for name in source_dirs):
        raise ValueError(f"Output must be outside repository sources: {out}")
    if out.exists() and (
        not out.is_dir()
        or (
            any(out.iterdir())
            and not all(
                (out / marker).is_file()
                for marker in (".nojekyll", "catalog.js", "papers.json", "index.html")
            )
        )
    ):
        raise ValueError(f"Output must be empty or a previously generated site: {out}")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".cwm-build-") as temporary:
        temporary = Path(temporary)
        stage = temporary / "site"
        write_site(view, documents, machine, repository, stage)
        previous = temporary / "previous"
        if out.exists():
            out.rename(previous)
        try:
            stage.rename(out)
        except OSError:
            if previous.exists():
                previous.rename(out)
            raise


def write_site(view, documents, machine, repository, out):
    shutil.copytree(ROOT / "site", out, ignore=shutil.ignore_patterns("*.cjs"))
    catalog, vocabularies = view["catalog"], view["vocabularies"]
    home = env.get_template("index.html.j2").render(**view)
    payload = {
        **catalog,
        "vocabularies": vocabularies,
        "repository": repository,
        "upstream_repository": view["UPSTREAM"],
        "news": view["news"],
    }
    machine["index.json"]["feeds"] = {"rss": "feed.xml", "json": "feed.json"}
    files = {
        **feeds(view),
        "index.html": home,
        "papers.html": home,
        "catalog.js": "window.CWM_CATALOG = "
        + json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
        + ";\n",
        "papers.json": json.dumps(catalog, ensure_ascii=False, indent=2) + "\n",
        "news.json": json.dumps({"news": view["news"]}, ensure_ascii=False, indent=2) + "\n",
        "llms.txt": env.get_template("llms.txt.j2").render(**view),
        ".nojekyll": "",
        "LICENSE": (ROOT / "LICENSE").read_text(),
    }
    titles = {
        "taxonomy": "Taxonomy",
        "data-guide": "Data guide",
        "contributing": "Contributing",
        "agent-review": "Agent review prompt",
        "readme": "Repository guide",
        "benchmarks": "Benchmark Atlas",
    }
    for filename, source in DOCUMENT_SOURCES.items():
        path = ROOT / source
        content = documents[path] if path in documents else path.read_text()
        files[filename + ".html"] = document_page(titles[filename], content, filename, repository)
    for name, content in files.items():
        (out / name).write_text(content)
    (out / "papers").mkdir()
    for name, content in machine.items():
        (out / name).write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n")
