"""Render deterministic documents and the static site from the catalog."""

import html
import json
import os
import re
import shutil
import tempfile
from collections import Counter
from datetime import date, timedelta
from functools import cache
from pathlib import Path
from urllib.parse import urljoin

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from cwm import ROOT
from cwm.catalog.identifiers import identifier_url, preferred_identifier
from cwm.catalog.loader import load_citation
from cwm.catalog.records import technical
from cwm.catalog.taxonomy_markdown import rendered_content
from cwm.catalog.yaml_source import load_yaml
from cwm.errors import CwmError
from cwm.publishing.export import build_json_indexes
from cwm.publishing.feeds import feeds
from cwm.publishing.news import PAPER_LINK, validate_news

NEWS_LINK_LABELS = {
    "arxiv": "arXiv",
    "paper": "Paper",
    "code": "Code",
    "project": "Project",
    "data": "Data",
    "weights": "Weights",
    "hf": "HF paper",
    "blog": "Blog",
    "video": "Video",
    "docs": "Docs",
}


MONTH_LABELS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
RESOURCE_LINK_ORDER = (
    ("code", "Code"),
    ("project", "Project"),
    ("data", "Data"),
    ("weights", "Weights"),
    ("demo", "Demo"),
    ("blog", "Blog"),
    ("docs", "Docs"),
)


def topic_nodes(nodes, depth=0):
    for node in nodes:
        yield node, depth
        yield from topic_nodes(node["children"], depth + 1)


def sort_papers_desc(papers):
    dated = [p for p in papers if p.get("published")]
    undated = [p for p in papers if not p.get("published")]
    dated.sort(key=lambda p: (p["title"].lower(), p["id"]))
    dated.sort(key=lambda p: str(p["published"]), reverse=True)
    undated.sort(key=lambda p: (p["title"].lower(), p["id"]))
    return dated + undated


def recent_paper_window(papers, days=7, min_visible=6):
    """Split papers within `days` of the latest published date without cutting a day in half."""
    dated = sort_papers_desc([p for p in papers if p.get("published")])
    if not dated:
        return {"visible": [], "more": [], "start": "", "end": "", "days": days}
    latest = date.fromisoformat(str(dated[0]["published"])[:10])
    cutoff = latest - timedelta(days=days - 1)
    window = [p for p in dated if date.fromisoformat(str(p["published"])[:10]) >= cutoff]
    visible = []
    idx = 0
    while idx < len(window) and len(visible) < min_visible:
        day = str(window[idx]["published"])[:10]
        while idx < len(window) and str(window[idx]["published"])[:10] == day:
            visible.append(window[idx])
            idx += 1
    return {
        "visible": visible,
        "more": window[idx:],
        "start": cutoff.isoformat(),
        "end": latest.isoformat(),
        "days": days,
    }


def node_papers(node, papers_by_id):
    seen = set()
    items = []
    for member in node.get("all_members", []):
        paper_id = member["paper"]
        if paper_id not in seen and paper_id in papers_by_id:
            seen.add(paper_id)
            items.append(papers_by_id[paper_id])
    return sort_papers_desc(items)


def paper_primary_url(paper):
    publications = paper.get("publications") or []
    for field in ("arxiv", "doi", "openreview"):
        if value := preferred_identifier(paper, field):
            return identifier_url(f"{field}:{value}")
    for pub in publications:
        source = pub.get("source")
        if isinstance(source, str) and source.startswith(("https://", "http://")):
            return source
    return None


def paper_links(paper):
    links = []
    seen_urls = set()
    primary = paper_primary_url(paper)
    if primary:
        links.append(("Paper", primary))
        seen_urls.add(primary)
    resources = paper.get("resources") or []
    # Prefer official resources when multiple entries share a kind.
    ordered_resources = sorted(resources, key=lambda r: 0 if r.get("role") == "official" else 1)
    by_kind = {}
    for res in ordered_resources:
        kind = res.get("kind")
        url = res.get("url")
        if kind and url and kind not in by_kind and url not in seen_urls:
            by_kind[kind] = url
            seen_urls.add(url)
    for kind, label in RESOURCE_LINK_ORDER:
        if kind in by_kind:
            links.append((label, by_kind[kind]))
    return links


def readme_paper_item(paper, site_url):
    published = paper.get("published")
    title = " ".join(paper["title"].split())
    index = f"{site_url}?paper={paper['id']}"
    links = dict(paper_links(paper))
    # Keep the reading line separate from the date and resource controls.
    primary = links.pop("Paper", None)
    title = html.escape(title, quote=False).replace("[", r"\[").replace("]", r"\]")
    name, separator, subtitle = title.partition(": ")
    if separator:
        name = f"**{name}**"
    heading = f"[{name}]({primary or index}){separator}{subtitle}"
    stamp = "Date TBC"
    if published:
        day = date.fromisoformat(str(published))
        stamp = f"{MONTH_LABELS[day.month - 1]} {day.year}"
    metadata = f"<kbd>{stamp}</kbd>"
    if primary:
        metadata = f'[{metadata}]({index} "Paper Index · {published or stamp}")'
    resources = " ".join(resource_link(label, url) for label, url in links.items())
    metadata = readme_metadata(metadata, resources)
    return f"- {heading}<br>\n  {metadata}"


def upstream_repository(citation):
    return citation["repository-code"].removeprefix("https://github.com/")


def pages_url(repository):
    owner, name = repository.split("/")
    return f"https://{owner.lower()}.github.io/{name}/"


def view_model(catalog, vocabularies, repository, *, citation=None):
    papers = catalog["papers"]
    if citation is None:
        citation = load_citation()
    upstream = upstream_repository(citation)
    news = validate_news(load_yaml(ROOT / "data/news.yaml"), papers)
    benchmarks = sum(len(technical(p).get("benchmarks", [])) for p in papers)
    datasets = sum(len(technical(p).get("datasets", [])) for p in papers)
    return dict(
        catalog=catalog,
        papers=papers,
        vocabularies=vocabularies,
        news=news,
        citation=citation,
        authors=" and ".join(f"{a['given-names']} {a['family-names']}" for a in citation["authors"]),
        year=str(citation["date-released"])[:4],
        SITE_URL=pages_url(repository) if repository else "./",
        GITHUB="https://github.com/" + repository if repository else "readme.html",
        UPSTREAM=upstream,
        UPSTREAM_GITHUB=citation["repository-code"],
        PAPERS=len(papers),
        BENCHMARKS=benchmarks,
        DATASETS=datasets,
        UPDATED=catalog["curated_at"],
    )


def render_readme(view):
    """The tracked README always belongs to the upstream project, even on fork CI."""
    view = {**view, "SITE_URL": pages_url(view["UPSTREAM"]), "GITHUB": view["UPSTREAM_GITHUB"]}
    papers_by_id = {p["id"]: p for p in view["papers"]}
    # Match the unfiltered Paper Index segments, including papers without a primary track.
    labels = view["vocabularies"]["vocabularies"]["track"]["values"]
    counts = Counter(paper.get("track", {}).get("primary", "missing") for paper in view["papers"])
    tracks = [
        (key, label, counts[key])
        for key, label in {**labels, "missing": "Unclassified"}.items()
        if counts[key]
    ]
    return (
        templates()
        .get_template("README.md.j2")
        .render(
            **view,
            tracks=tracks,
            resource_badges=RESOURCE_BADGES.values(),
            papers_by_id=papers_by_id,
            topic_nodes=topic_nodes,
            recent_window=recent_paper_window(view["papers"], days=7, min_visible=6),
            node_papers=node_papers,
            readme_paper_item=readme_paper_item,
        )
    )


def build_site(catalog, vocabularies, repository, out, *, citation=None):
    """Render a complete generation before replacing the dedicated output directory."""
    out = Path(out).absolute()
    if out.is_symlink():
        raise CwmError(f"Output must be an ordinary directory: {out}")
    out = out.resolve()
    source_dirs = (
        "data",
        "config",
        "frontend",
        "src",
        "site",
        "templates",
        "tests",
        ".git",
        ".github",
        ".agents",
    )
    if out == ROOT or out in ROOT.parents or any(out.is_relative_to(ROOT / name) for name in source_dirs):
        raise CwmError(f"Output must be outside repository sources: {out}")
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
        raise CwmError(f"Output must be empty or a previously generated site: {out}")
    out.parent.mkdir(parents=True, exist_ok=True)
    machine = build_json_indexes(catalog, vocabularies)
    view = view_model(catalog, vocabularies, repository, citation=citation)
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".cwm-build-") as temporary:
        temporary = Path(temporary)
        stage = temporary / "site"
        write_site(view, machine, repository, stage)
        previous = temporary / "previous"
        if out.exists():
            out.rename(previous)
        try:
            stage.rename(out)
        except OSError:
            if previous.exists():
                previous.rename(out)
            raise


RESOURCE_BADGES = {
    **{label: kind for kind, label in RESOURCE_LINK_ORDER},
    "GitHub": "github",
    "arXiv": "arxiv",
    "HF paper": "hf",
}


def resource_link(label, url):
    badge = RESOURCE_BADGES.get(label)
    text = f"![{label}][badge-{badge}]" if badge else label
    return f"[{text}]({url})"


def readme_metadata(date_label, resources):
    if not resources:
        return date_label
    return f"<sup>{date_label}</sup> &nbsp;<sub>{resources}</sub>"


def news_links(entry, site_url):
    rows = []
    for row in entry.get("links", []):
        if "paper" in row:
            rows.append(f"[Paper]({site_url}?paper={row['paper']})")
        else:
            label = row.get("label") or NEWS_LINK_LABELS[row["kind"]]
            rows.append(resource_link(label, urljoin(site_url, row["url"])))
    return " ".join(rows)


def news_markdown(text, site_url):
    """Resolve in-site paper links for Markdown outputs such as the README."""
    return PAPER_LINK.sub(lambda m: f"]({site_url}?paper={m.group(1)})", text or "")


@cache
def templates():
    env = Environment(
        loader=FileSystemLoader(ROOT / "templates"),
        undefined=StrictUndefined,
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters["news_markdown"] = news_markdown
    env.filters["news_links"] = news_links
    env.filters["readme_metadata"] = readme_metadata
    return env


def redirect_page(title, target, keep_query=False):
    """A minimal page that forwards an old URL, preserving its anchor."""
    url = json.dumps(target)
    suffix = "location.search+location.hash" if keep_query else "location.hash"
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        f'<meta http-equiv="refresh" content="0; url={html.escape(target, quote=True)}">'
        f"<title>{html.escape(title)}</title>"
        f"<script>location.replace({url}+{suffix})</script></head>"
        f'<body><p><a href="{html.escape(target, quote=True)}">{html.escape(title)}</a></p></body></html>\n'
    )


def write_site(view, machine, repository, out):
    def source_files(_directory, names):
        return [
            name
            for name in names
            if name == "package.json"
            or name.endswith((".js", ".css", ".cjs"))
            and not name.endswith((".bundle.js", ".bundle.css"))
        ]

    shutil.copytree(ROOT / "site", out, ignore=source_files)
    catalog, vocabularies = dict(view["catalog"]), view["vocabularies"]
    # Metrics history is large and only Trending needs it, so it ships separately.
    history = catalog.pop("metrics_history", None)
    website_id = (
        os.getenv("UMAMI_WEBSITE_ID", "").strip() if catalog.get("publication") == "published" else ""
    )
    if website_id and not re.fullmatch(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", website_id):
        raise CwmError("UMAMI_WEBSITE_ID must be a UUID")
    home = (
        templates()
        .get_template("index.html.j2")
        .render(**view, has_history=bool(history), umami_id=website_id)
    )
    payload = {
        **catalog,
        "vocabularies": {**vocabularies, "fields": machine["fields.json"]},
        "repository": repository,
        "upstream_repository": view["UPSTREAM"],
        "news": view["news"],
        "taxonomy_html": rendered_content(catalog["taxonomy"], catalog["papers"], ROOT / "site"),
    }
    machine = {
        **machine,
        "index.json": {
            **machine["index.json"],
            "feeds": {"rss": "feed.xml", "json": "feed.json"},
            "citation": "CITATION.cff",
        },
    }
    files = {
        "CITATION.cff": (ROOT / "CITATION.cff").read_text(),
        **feeds(view),
        "index.html": home,
        "catalog.js": "window.CWM_CATALOG = "
        + json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
        + ";\n",
        "papers.json": json.dumps(catalog, ensure_ascii=False, indent=2) + "\n",
        **(
            {
                "metrics.js": "window.CWM_METRICS = "
                + json.dumps(history, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
                + ";\n"
            }
            if history
            else {}
        ),
        "news.json": json.dumps({"news": view["news"]}, ensure_ascii=False, indent=2) + "\n",
        "scope.md": (ROOT / "src/cwm/agents/scope.md").read_text(),
        "llms.txt": templates().get_template("llms.txt.j2").render(**view),
        ".nojekyll": "",
        "LICENSE": (ROOT / "LICENSE").read_text(),
    }
    github = "https://github.com/" + (repository or view["UPSTREAM"]) + "/blob/main/"
    files["taxonomy.html"] = redirect_page("Taxonomy", "index.html?mode=taxonomy")
    files["data-guide.html"] = redirect_page("Research scope", github + "src/cwm/agents/scope.md")
    files["readme.html"] = redirect_page("README", github + "README.md")
    files["contributing.html"] = redirect_page("Contributing", github + "CONTRIBUTING.md")
    files["agent-review.html"] = redirect_page("Review", github + "src/cwm/agents/review.md")
    files["papers.html"] = redirect_page("Paper Index", "index.html", keep_query=True)
    for name, content in files.items():
        (out / name).write_text(content)
    (out / "papers").mkdir()
    for name, content in machine.items():
        (out / name).write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n")
