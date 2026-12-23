"""Editorial news structure and references to catalog papers."""

import re
from typing import Annotated, Literal

from pydantic import MISSING, Field

from cwm.schema.common import PaperId, SourceDate, SourceModel, Text

NewsKind = Literal["paper", "code", "weights", "data", "benchmark", "feature", "announcement"]
LinkKind = Literal["arxiv", "paper", "code", "project", "data", "weights", "hf", "blog", "video", "docs"]
EventKind = Literal[
    "publication_updated", "code_released", "dataset_released", "weights_released", "research_updated"
]
BadgeUrl = Annotated[str, Field(pattern=re.compile(r"^(?:https?://[^\s<>]+|feed\.xml|feed\.json)(?![\s\S])"))]
PAPER_LINK = re.compile(r"\]\(paper:([a-z0-9-]+)\)")


class PaperBadge(SourceModel):
    paper: PaperId


class LinkBadge(SourceModel):
    kind: LinkKind
    url: BadgeUrl
    label: str | MISSING = MISSING


class NewsEvent(SourceModel):
    id: PaperId
    paper: PaperId
    type: EventKind


class NewsEntry(SourceModel):
    date: SourceDate
    body: Text
    icon: str | MISSING = MISSING
    kind: NewsKind | MISSING = MISSING
    links: list[PaperBadge | LinkBadge] | MISSING = MISSING
    event: NewsEvent | MISSING = MISSING


class NewsSource(SourceModel):
    news: list[NewsEntry]


def validate_news(data, paper_ids=None):
    """Validate the source once and preserve its original values and field order."""
    source = NewsSource.model_validate(data)
    events = set()
    for i, entry in enumerate(source.news, 1):
        referenced = PAPER_LINK.findall(entry.body)
        if entry.links is not MISSING:
            referenced.extend(row.paper for row in entry.links if isinstance(row, PaperBadge))
        if entry.event is not MISSING:
            referenced.append(entry.event.paper)
            if entry.event.id in events:
                raise ValueError(f"news.yaml entry {i}: duplicate paper event {entry.event.id}")
            events.add(entry.event.id)
        if missing := [pid for pid in referenced if paper_ids is not None and pid not in paper_ids]:
            raise ValueError(f"news.yaml entry {i}: unknown paper {', '.join(missing)}")
    return data["news"]
