"""CommonMark rendering with repository links and a final HTML allowlist."""

import html
import posixpath
from functools import partial
from html.parser import HTMLParser
from urllib.parse import urlparse

from markdown_it import MarkdownIt

from cwm import ROOT

# The public page names are independent of repository Markdown filenames.
DOCUMENT_SOURCES = {
    "taxonomy": "docs/taxonomy.md",
    "data-guide": "docs/data-guide.md",
    "contributing": "CONTRIBUTING.md",
    "agent-review": "src/cwm/agents/review.md",
    "readme": "README.md",
    "benchmarks": "docs/benchmarks.md",
}
PUBLISHED_LINKS = {
    **{source: name + ".html" for name, source in DOCUMENT_SOURCES.items()},
    "data/vocabularies.yaml": "vocabularies.json",
    "data/taxonomy": "curation.json",
    "schema/paper.schema.yaml": "schema.json",
    "data/news.yaml": "news.json",
    "LICENSE": "LICENSE",
}


def web_link(url, source="README.md", repository=""):
    """Translate a repository-relative link for the flat generated website."""
    parsed = urlparse(url)
    if repository and parsed.scheme == "https":
        owner, name = repository.split("/")
        prefix = f"/{name}/"
        if parsed.netloc == owner.lower() + ".github.io" and parsed.path.startswith(prefix):
            relative = parsed.path.removeprefix(prefix) or "index.html"
            if ".." not in relative.split("/"):
                return (
                    relative
                    + ("?" + parsed.query if parsed.query else "")
                    + ("#" + parsed.fragment if parsed.fragment else "")
                )
    if parsed.scheme or parsed.netloc or not parsed.path:
        return url
    path = posixpath.normpath(posixpath.join(posixpath.dirname(source), parsed.path))
    if path in PUBLISHED_LINKS:
        target = PUBLISHED_LINKS[path]
    elif path.startswith("site/"):
        target = path.removeprefix("site/")
    elif repository and not path.startswith(("../", "/")) and (ROOT / path).exists():
        # Source files and skills are maintained on GitHub, not copied to Pages.
        kind = "tree" if (ROOT / path).is_dir() else "blob"
        target = f"https://github.com/{repository}/{kind}/main/{path}"
    else:
        return url
    return (
        target
        + ("?" + parsed.query if parsed.query else "")
        + ("#" + parsed.fragment if parsed.fragment else "")
    )


class SafeReadmeHTML(HTMLParser):
    """Allow GitHub README formatting while removing event attributes and unsafe URLs."""

    allowed = {
        "div",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "ul",
        "ol",
        "li",
        "em",
        "hr",
        "pre",
        "code",
        "blockquote",
        "thead",
        "th",
        "p",
        "b",
        "strong",
        "a",
        "img",
        "br",
        "table",
        "tbody",
        "tr",
        "td",
        "details",
        "summary",
    }
    attributes = {
        "align",
        "width",
        "height",
        "border",
        "cellspacing",
        "cellpadding",
        "alt",
        "id",
        "valign",
        "colspan",
    }

    def __init__(self, link=web_link):
        self.link = link
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag not in self.allowed:
            return
        if tag == "table":
            self.parts.append('<div class="table-scroll" tabindex="0">')
        safe = []
        for key, value in attrs:
            if value is None:
                continue
            if key in {"href", "src"} and safe_url(value):
                target = self.link(value)
                if safe_url(target):
                    safe.append((key, target))
            elif key in self.attributes:
                safe.append((key, value))
        self.parts.append("<" + tag + "".join(f' {k}="{html.escape(v, quote=True)}"' for k, v in safe) + ">")

    def handle_endtag(self, tag):
        if tag in self.allowed and tag not in {"img", "br", "hr"}:
            self.parts.append("</" + tag + ">")
            if tag == "table":
                self.parts.append("</div>")

    def handle_data(self, data):
        self.parts.append(html.escape(data))


def safe_readme_html(text, link=web_link):
    parser = SafeReadmeHTML(link)
    parser.feed(text)
    return "".join(parser.parts)


def safe_url(url):
    if not url or url != url.strip() or "\\" in url or url.startswith("//") or any(ord(c) < 32 for c in url):
        return False
    try:
        return urlparse(url).scheme in {"", "https", "http"}
    except ValueError:
        return False


def markdown_body(content, source="README.md", repository=""):
    link = partial(web_link, source=source, repository=repository)
    rendered = MarkdownIt("commonmark", {"html": True}).enable("table").render(content)
    return safe_readme_html(rendered, link)
