"""Validate editorial Markdown and render it with static, site-relative links."""

import re
from pathlib import PurePosixPath
from urllib.parse import unquote, urlencode, urlsplit

from markdown_it import MarkdownIt

from cwm.schema.common import secure_url

LOCAL_ID = re.compile(r"[a-z0-9]+(?:[_-][a-z0-9]+)*")
PAPER_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".avif"}


def topic_tabs(curation):
    def visit(nodes, tab):
        for node in nodes:
            yield node["id"], tab
            yield from visit(node["children"], tab)

    return dict(pair for tab in curation.get("tabs", []) for pair in visit(tab["nodes"], tab["id"]))


def image_path(target, site_root):
    url = urlsplit(target)
    path = unquote(url.path)
    relative = PurePosixPath(path)
    if (
        url.scheme
        or url.netloc
        or url.query
        or url.fragment
        or relative.is_absolute()
        or "\\" in path
        or ".." in relative.parts
        or relative.suffix.lower() not in IMAGE_TYPES
    ):
        raise ValueError(f"Use a site-relative local image: {target}")
    if site_root is not None:
        file = site_root.joinpath(*relative.parts)
        if not file.is_file() or any(
            site_root.joinpath(*relative.parts[:n]).is_symlink() for n in range(1, len(relative.parts) + 1)
        ):
            raise ValueError(f"Unknown local site image: {target}")
    return target


def render_markdown(content, *, papers, topics, site_root=None, heading_base=3):
    """Render safe tokens only. An absent paper index means syntax checks alone."""
    md = MarkdownIt("commonmark", {"html": False}).enable(["table", "strikethrough"])
    # Let the parser recognize all link tokens so invalid targets receive precise
    # diagnostics. No link token is rendered until the policy below accepts it.
    md.validateLink = lambda _url: True

    # A focusable scroll container keeps a wide editorial table usable on phones.
    def table_open(tokens, index, options, env):
        return (
            '<div class="taxonomy-table-scroll" role="region" aria-label="Scrollable table" tabindex="0">'
            + md.renderer.renderToken(tokens, index, options, env)
        )

    def table_close(tokens, index, options, env):
        return md.renderer.renderToken(tokens, index, options, env) + "</div>"

    md.renderer.rules["table_open"] = table_open
    md.renderer.rules["table_close"] = table_close
    tokens = md.parse(content)

    def transform(rows):
        for token in rows:
            if token.type in ("heading_open", "heading_close"):
                token.tag = f"h{min(6, heading_base + int(token.tag[1:]))}"
            if token.type == "link_open":
                target = token.attrGet("href")
                if target.startswith("paper:"):
                    identifier = target.removeprefix("paper:")
                    if not PAPER_ID.fullmatch(identifier) or papers is not None and identifier not in papers:
                        raise ValueError(f"Unknown paper reference: {target}")
                    token.attrSet("href", "index.html?" + urlencode({"paper": identifier}))
                    token.attrSet("data-detail", identifier)
                elif target.startswith("topic:"):
                    identifier = target.removeprefix("topic:")
                    if not LOCAL_ID.fullmatch(identifier) or identifier not in topics:
                        raise ValueError(f"Unknown topic reference: {target}")
                    tab = topics[identifier]
                    token.attrSet(
                        "href",
                        "index.html?" + urlencode({"mode": "taxonomy", "tab": tab, "node": identifier}),
                    )
                    token.attrSet("data-goto-tab", tab)
                    token.attrSet("data-goto-node", identifier)
                elif secure_url(target):
                    token.attrSet("target", "_blank")
                    token.attrSet("rel", "noopener noreferrer")
                else:
                    raise ValueError(f"Unsafe or unsupported Markdown link: {target}")
            elif token.type == "image":
                token.attrSet("src", image_path(token.attrGet("src"), site_root))
                token.attrSet("loading", "lazy")
            if token.children:
                transform(token.children)

    transform(tokens)
    return md.renderer.render(tokens, md.options, {})


def rendered_content(curation, papers, site_root):
    """Browser-only HTML keyed by stable source IDs; machine records remain Markdown."""
    topics = topic_tabs(curation)
    paper_ids = {p["id"] for p in papers}
    rendered = {"tabs": {}, "nodes": {}}

    def render(item, kind, level):
        if content := item.get("content"):
            rendered[kind][item["id"]] = render_markdown(
                content,
                papers=paper_ids,
                topics=topics,
                site_root=site_root,
                heading_base=level,
            )

    def visit(nodes, level):
        for node in nodes:
            render(node, "nodes", level)
            visit(node["children"], min(5, level + 1))

    for tab in curation.get("tabs", []):
        render(tab, "tabs", 2)
        visit(tab["nodes"], 3)
    return rendered
