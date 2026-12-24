"""Shared text rendering for local checklists and PR comments."""

import html
import re


def markdown_literal(value):
    text = " ".join(str(value).split())[:600].replace("@", "＠")
    text = html.escape(text).replace("::", "∷")
    fence = "`" * (1 + max((len(match) for match in re.findall(r"`+", text)), default=0))
    return f"{fence} {text} {fence}"
